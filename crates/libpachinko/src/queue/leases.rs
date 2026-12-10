//! The lease registry: the active leases by id and an index of them by
//! `(expires_at, grant_seq, id)`.
//!
//! An ended lease leaves both, so the registry holds exactly the active leases and
//! a tick reads the `by_expiry` prefix that is due, never the whole.
//! Two leases that share an `expires_at` lapse in grant order regardless of
//! lease id (`TickAppliesInOrder`), and extending a lease preserves its
//! grant sequence.

use std::collections::btree_map::Entry;
use std::collections::{BTreeMap, BTreeSet};

use super::types::{Lease, LeaseStatus};
use crate::error::LeaseActionError;
use crate::ids::{ConsumerId, LeaseId, PocketKey};
use crate::timestamp::Timestamp;

/// The caller's inputs for granting a new active lease.
#[derive(Clone, Debug)]
pub(super) struct Grant {
    pub(super) pocket_key: PocketKey,
    pub(super) consumer_id: ConsumerId,
    pub(super) granted_at: Timestamp,
    pub(super) expires_at: Timestamp,
}

/// One active lease.
#[derive(Clone, Debug)]
pub(super) struct Active {
    pub(super) pocket_key: PocketKey,
    pub(super) consumer_id: ConsumerId,
    pub(super) granted_at: Timestamp,
    pub(super) expires_at: Timestamp,
    grant_seq: u128,
}

/// What [`Leases::due`] found.
#[derive(Debug, Default)]
pub(super) struct Due {
    /// The due leases, earliest `expires_at` first, then grant order.
    pub(super) ids: Vec<LeaseId>,
    /// The index entries the walk read, the one that stopped it included.
    pub(super) examined: usize,
}

/// The active leases by id, indexed by expiry and grant sequence.
#[derive(Clone, Debug, Default)]
pub(super) struct Leases {
    active: BTreeMap<LeaseId, Active>,
    by_expiry: BTreeSet<(Timestamp, u128, LeaseId)>,
    next_grant_seq: u128,
}

impl Leases {
    /// Whether `id` names an active lease.
    pub(super) fn is_active(&self, id: LeaseId) -> bool {
        self.active.contains_key(&id)
    }

    /// Reserves the next monotonic grant sequence before any claim mutation,
    /// rebasing active sequences in their current order if `u128::MAX` is
    /// reached so active grant order can never wrap or tie.
    pub(super) fn reserve_grant_seq(&mut self) -> u128 {
        if let Some(next) = self.next_grant_seq.checked_add(1) {
            let seq = self.next_grant_seq;
            self.next_grant_seq = next;
            seq
        } else {
            self.rebase_grant_sequences();
            let seq = self.next_grant_seq;
            self.next_grant_seq = seq.saturating_add(1);
            seq
        }
    }

    /// Re-numbers active leases `0..active.len()` in existing grant order.
    fn rebase_grant_sequences(&mut self) {
        let mut ordered: Vec<(u128, LeaseId, Timestamp)> = self
            .active
            .iter()
            .map(|(&id, active)| (active.grant_seq, id, active.expires_at))
            .collect();
        ordered.sort_by_key(|&(seq, _, _)| seq);
        self.by_expiry.clear();
        let mut seq = 0_u128;
        for (_, id, expires_at) in ordered {
            if let Some(active) = self.active.get_mut(&id) {
                active.grant_seq = seq;
            }
            self.by_expiry.insert((expires_at, seq, id));
            seq = seq.saturating_add(1);
        }
        self.next_grant_seq = seq;
    }

    /// Inserts a newly granted lease with a previously reserved `grant_seq`.
    pub(super) fn insert_granted(&mut self, id: LeaseId, grant_seq: u128, grant: Grant) {
        self.by_expiry.insert((grant.expires_at, grant_seq, id));
        self.active.insert(
            id,
            Active {
                pocket_key: grant.pocket_key,
                consumer_id: grant.consumer_id,
                granted_at: grant.granted_at,
                expires_at: grant.expires_at,
                grant_seq,
            },
        );
    }

    /// Registers a new active lease under `id` with a fresh grant sequence.
    #[cfg(test)]
    pub(super) fn grant(&mut self, id: LeaseId, grant: Grant) {
        let seq = self.reserve_grant_seq();
        self.insert_granted(id, seq, grant);
    }

    /// The active lease `id`.
    pub(super) fn get(&self, id: LeaseId) -> Option<&Active> {
        self.active.get(&id)
    }

    /// Moves the active lease's expiry to `expires_at`, in both indexes while
    /// preserving its grant sequence; returns its pocket key.
    pub(super) fn extend(&mut self, id: LeaseId, expires_at: Timestamp) -> Option<PocketKey> {
        let lease = self.active.get_mut(&id)?;
        self.by_expiry
            .remove(&(lease.expires_at, lease.grant_seq, id));
        self.by_expiry.insert((expires_at, lease.grant_seq, id));
        lease.expires_at = expires_at;
        Some(lease.pocket_key.clone())
    }

    /// The fencing guards, in rule order: the lease is active
    /// ([`LeaseActionError::LeaseNotActive`], which an ended lease and one that
    /// never existed share), then it is `consumer_id`'s
    /// ([`LeaseActionError::LeaseNotYours`]). Returns its pocket key.
    pub(super) fn check(
        &self,
        id: LeaseId,
        consumer_id: &ConsumerId,
    ) -> Result<PocketKey, LeaseActionError> {
        let lease = self
            .active
            .get(&id)
            .ok_or(LeaseActionError::LeaseNotActive(id))?;
        if &lease.consumer_id != consumer_id {
            return Err(LeaseActionError::LeaseNotYours(id));
        }
        Ok(lease.pocket_key.clone())
    }

    /// Validates fencing (`LeaseNotActive`, then `LeaseNotYours`), calls `at`
    /// only after both guards hold, removes the lease from both indexes, and
    /// returns it as released beside `ended_at`.
    pub(super) fn release_with(
        &mut self,
        id: LeaseId,
        consumer_id: &ConsumerId,
        at: impl FnOnce() -> Timestamp,
    ) -> Result<(Lease, Timestamp), LeaseActionError> {
        let Entry::Occupied(entry) = self.active.entry(id) else {
            return Err(LeaseActionError::LeaseNotActive(id));
        };
        if &entry.get().consumer_id != consumer_id {
            return Err(LeaseActionError::LeaseNotYours(id));
        }
        let ended_at = at();
        let lease = entry.remove();
        self.by_expiry
            .remove(&(lease.expires_at, lease.grant_seq, id));
        Ok((
            Lease {
                id,
                pocket_key: lease.pocket_key,
                consumer_id: lease.consumer_id,
                status: LeaseStatus::Released { ended_at },
                granted_at: lease.granted_at,
                expires_at: lease.expires_at,
            },
            ended_at,
        ))
    }

    /// Ends the active lease `id` with `status`, released by a release or expired
    /// by a lapse: it leaves both indexes and is returned as it ended, its
    /// `expires_at` untouched.
    pub(super) fn end(&mut self, id: LeaseId, status: LeaseStatus) -> Option<Lease> {
        let lease = self.active.remove(&id)?;
        self.by_expiry
            .remove(&(lease.expires_at, lease.grant_seq, id));
        Some(Lease {
            id,
            pocket_key: lease.pocket_key,
            consumer_id: lease.consumer_id,
            status,
            granted_at: lease.granted_at,
            expires_at: lease.expires_at,
        })
    }

    /// The leases due at `now`: the `by_expiry` prefix with `expires_at <= now`,
    /// earliest `expires_at` first and ties in grant order. The walk stops at
    /// the first later entry, so it reads the due entries and at most one more,
    /// never the whole index; `examined` counts what it read.
    pub(super) fn due(&self, now: Timestamp) -> Due {
        let mut due = Due::default();
        for &(expires_at, _, id) in &self.by_expiry {
            due.examined += 1;
            if expires_at > now {
                break;
            }
            due.ids.push(id);
        }
        due
    }

    /// The expiry index, in due order `(expires_at, grant_seq)`.
    #[cfg(test)]
    pub(super) fn by_expiry(&self) -> Vec<(Timestamp, LeaseId)> {
        self.by_expiry.iter().map(|&(at, _, id)| (at, id)).collect()
    }

    /// Every active lease, by id.
    #[cfg(feature = "testing")]
    pub(super) fn all(&self) -> impl Iterator<Item = (&LeaseId, &Active)> {
        self.active.iter()
    }
}

#[cfg(test)]
mod tests {
    use super::{Grant, Leases};
    use crate::error::LeaseActionError;
    use crate::ids::{ConsumerId, LeaseId, PocketKey};
    use crate::queue::types::LeaseStatus;
    use crate::timestamp::Timestamp;

    fn lease(pocket: &str, expires_at: u64) -> Grant {
        Grant {
            pocket_key: PocketKey::new(pocket),
            consumer_id: ConsumerId::new("c"),
            granted_at: Timestamp::from_millis(0),
            expires_at: Timestamp::from_millis(expires_at),
        }
    }

    #[test]
    fn two_leases_sharing_an_expiry_keep_their_own_entries() {
        let mut leases = Leases::default();
        let (one, two) = (LeaseId::from_u128(1), LeaseId::from_u128(2));
        leases.grant(one, lease("a", 10));
        leases.grant(two, lease("b", 10));
        assert_eq!(leases.by_expiry.len(), 2);
        assert_eq!(
            leases.extend(one, Timestamp::from_millis(20)),
            Some(PocketKey::new("a"))
        );
        assert_eq!(
            leases.by_expiry(),
            [
                (Timestamp::from_millis(10), two),
                (Timestamp::from_millis(20), one)
            ]
        );
        assert_eq!(leases.get(two).map(|l| l.pocket_key.as_str()), Some("b"));
        assert_eq!(
            leases.extend(LeaseId::from_u128(3), Timestamp::from_millis(1)),
            None
        );
    }

    #[test]
    fn equal_expiry_due_order_follows_grant_order_not_id_or_extension_order() {
        let mut leases = Leases::default();
        let (first_large, second_small) = (LeaseId::from_u128(20), LeaseId::from_u128(10));
        leases.grant(first_large, lease("a", 10));
        leases.grant(second_small, lease("b", 10));
        assert_eq!(
            leases.due(Timestamp::from_millis(10)).ids,
            [first_large, second_small]
        );

        // Extend in reverse order to the same expiry: grant order stands.
        leases.extend(second_small, Timestamp::from_millis(25));
        leases.extend(first_large, Timestamp::from_millis(25));
        assert_eq!(
            leases.due(Timestamp::from_millis(25)).ids,
            [first_large, second_small]
        );
    }

    #[test]
    fn reserving_a_grant_sequence_at_u128_max_rebases_without_wrapping_or_tying() {
        let mut leases = Leases::default();
        let (first, second, third) = (
            LeaseId::from_u128(50),
            LeaseId::from_u128(30),
            LeaseId::from_u128(10),
        );
        leases.next_grant_seq = u128::MAX - 2;
        leases.grant(first, lease("a", 10));
        leases.grant(second, lease("b", 10));
        assert_eq!(leases.next_grant_seq, u128::MAX);

        // Next grant hits u128::MAX, rebases active leases in order, then allocates cleanly.
        leases.grant(third, lease("c", 10));
        assert_eq!(leases.next_grant_seq, 3);
        assert_eq!(
            leases.due(Timestamp::from_millis(10)).ids,
            [first, second, third]
        );
    }

    #[test]
    fn check_and_release_with_report_not_active_before_not_yours() {
        let mut leases = Leases::default();
        let (one, gone) = (LeaseId::from_u128(1), LeaseId::from_u128(2));
        leases.grant(one, lease("a", 10));
        let (mine, theirs) = (ConsumerId::new("c"), ConsumerId::new("d"));
        assert_eq!(leases.check(one, &mine), Ok(PocketKey::new("a")));
        assert_eq!(
            leases.check(one, &theirs),
            Err(LeaseActionError::LeaseNotYours(one))
        );
        assert_eq!(
            leases.check(gone, &theirs),
            Err(LeaseActionError::LeaseNotActive(gone))
        );

        let mut called = false;
        assert_eq!(
            leases.release_with(gone, &mine, || {
                called = true;
                Timestamp::from_millis(99)
            }),
            Err(LeaseActionError::LeaseNotActive(gone))
        );
        assert!(!called);
        assert_eq!(
            leases.release_with(one, &theirs, || {
                called = true;
                Timestamp::from_millis(99)
            }),
            Err(LeaseActionError::LeaseNotYours(one))
        );
        assert!(!called);
        let (released, ended_at) = leases
            .release_with(one, &mine, || Timestamp::from_millis(7))
            .unwrap();
        assert_eq!(ended_at, Timestamp::from_millis(7));
        assert_eq!(
            released.status,
            LeaseStatus::Released {
                ended_at: Timestamp::from_millis(7)
            }
        );
        assert!(!leases.is_active(one));
    }

    #[test]
    fn an_ended_lease_leaves_both_indexes_and_keeps_its_expiry() {
        let mut leases = Leases::default();
        let (one, two) = (LeaseId::from_u128(1), LeaseId::from_u128(2));
        leases.grant(one, lease("a", 10));
        leases.grant(two, lease("b", 10));
        let released = LeaseStatus::Released {
            ended_at: Timestamp::from_millis(4),
        };
        let ended = leases.end(one, released).unwrap();
        assert_eq!(ended.status, released);
        assert_eq!(ended.expires_at, Timestamp::from_millis(10));
        assert!(!leases.is_active(one));
        assert_eq!(leases.by_expiry(), [(Timestamp::from_millis(10), two)]);
        assert_eq!(leases.end(one, released), None);
        assert_eq!(
            leases.check(one, &ConsumerId::new("c")),
            Err(LeaseActionError::LeaseNotActive(one))
        );
    }

    #[test]
    fn due_reads_the_due_prefix_and_the_entry_that_stops_it() {
        let mut leases = Leases::default();
        let ids: Vec<_> = (1..=4).map(LeaseId::from_u128).collect();
        for (id, expires_at) in ids.iter().zip([10, 10, 20, 30]) {
            leases.grant(*id, lease("a", expires_at));
        }
        let due = leases.due(Timestamp::from_millis(9));
        assert_eq!((due.ids.len(), due.examined), (0, 1));
        let due = leases.due(Timestamp::from_millis(20));
        assert_eq!(due.ids, ids[..3]);
        assert_eq!(due.examined, 4);
        let due = leases.due(Timestamp::from_millis(30));
        assert_eq!((due.ids.len(), due.examined), (4, 4));
    }
}
