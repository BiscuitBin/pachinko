//! The specification's invariants over the queue's state. Those not named here cannot be broken:
//! map keys make leases, pockets and records unique (`UniqueLeaseId`, `OnePocketPerKey`,
//! `OneRecordPerKeyPerPocket`), a rank is an `i64` (`RecordRankInRange`, `HeldRankInRange`,
//! `SupersededRankInRange`, `DeadLetterRankInRange`), `Mark::Nacked` carries its time
//! (`NackedHasItsTime`, `OnlyNackedHasNackTime`), `Held::deferred` carries its position
//! (`DeferredHasArrivalPosition`, `OnlyDeferredHasArrivalPosition`, `HeldCopiesAgree`), and an
//! ended lease is forgotten (`EndedAfterGrant`, `EndedNotAfterLatest`).

use std::collections::BTreeSet;

use uuid::Uuid;

use crate::queue::pocket::{Held, Pocket, Status};
use crate::queue::record::valid_record_name;
use crate::queue::{Lease, Mark, State};

impl State {
    pub(super) fn check_invariants(&self) {
        self.check_config();
        self.check_pockets();
        self.check_leases();
        self.check_positions();
        self.check_shed();
    }

    fn check_config(&self) {
        let config = self.config;
        assert!(config.max_consecutive_expiries >= 1, "ExpiryLimitPositive");
        assert!(config.max_pull_batch >= 1, "PullBatchPositive");
        assert!(config.lease_ttl_ms >= 0, "LeaseTtlNonNegative");
        assert!(config.superseded_ttl_ms >= 0, "SupersededTtlNonNegative");
        assert!(config.dead_letter_ttl_ms >= 0, "DeadLetterTtlNonNegative");
    }

    fn check_pockets(&self) {
        let queued: BTreeSet<_> = self.order.values().collect();
        assert_eq!(queued.len(), self.order.len(), "a pocket is queued once");
        for (key, pocket) in &self.pockets {
            assert!(valid_record_name(key, "x"), "PocketKeyValid");
            assert_eq!(queued.contains(key), pocket.status == Status::Queued);
            if pocket.status == Status::Queued {
                assert!(!pocket.queued.is_empty(), "no lease on an empty pocket");
            }
            if pocket.status == Status::Idle {
                assert!(pocket.is_empty(), "IdleHasNoRecords");
            }
            if pocket.status != Status::Leased {
                assert!(pocket.held.is_empty(), "OutstandingOnlyWhileLeased");
            }
            assert!(
                pocket.consecutive_expiries <= self.config.max_consecutive_expiries,
                "ExpiriesWithinLimit"
            );
            check_records(key, pocket);
            for held in pocket.held.values() {
                self.check_held(pocket, held);
            }
        }
    }

    fn check_held(&self, pocket: &Pocket, held: &Held) {
        if let Some(deferred) = &held.deferred {
            assert!(
                held.version.rank < deferred.version.rank,
                "HeldVersionNotNewer"
            );
            assert_eq!(held.version.record_key, deferred.version.record_key);
        }
        if held.mark != Mark::Unsettled {
            assert_eq!(pocket.consecutive_expiries, 0, "MarkedPocketHasNoExpiries");
        }
        if let Mark::Nacked(nacked_at) = held.mark {
            assert!(nacked_at <= self.clock.latest(), "HeldNackNotAfterLatest");
        }
    }

    fn check_leases(&self) {
        let leases = || self.leases.values();
        let pockets: BTreeSet<_> = leases().map(|lease| &lease.pocket_key).collect();
        assert_eq!(pockets.len(), self.leases.len(), "OneActiveLeasePerPocket");
        let consumers: BTreeSet<_> = leases().map(|lease| &lease.consumer_id).collect();
        assert_eq!(
            consumers.len(),
            self.leases.len(),
            "OneActiveLeasePerConsumer"
        );
        let in_lease = self
            .pockets
            .iter()
            .filter(|(_, pocket)| pocket.status == Status::Leased);
        assert_eq!(
            in_lease.map(|(key, _)| key).collect::<BTreeSet<_>>(),
            pockets,
            "LeasedHasOneActiveLease, UnleasedHasNoActiveLease"
        );
        for (lease_id, Lease { expires_at, .. }) in &self.leases {
            let granted_at = granted_at(*lease_id);
            assert!(granted_at <= *expires_at, "GrantedBeforeExpiry");
            assert!(granted_at <= self.clock.latest(), "GrantedNotAfterLatest");
        }
    }

    /// One counter gives every position, so no two of any kind are equal.
    fn check_positions(&self) {
        let mut positions: Vec<u64> = self.order.keys().copied().collect();
        positions.extend(self.leases.values().map(|lease| lease.pocket_position));
        for pocket in self.pockets.values() {
            positions.extend(pocket.positions.values());
            for (position, held) in &pocket.held {
                let arrival = held.deferred.as_ref().map(|deferred| deferred.position);
                assert!(
                    arrival.is_none_or(|arrival| arrival > *position),
                    "DeferredArrivedAfterHeld"
                );
                positions.extend(arrival);
            }
        }
        assert!(
            positions
                .iter()
                .all(|position| *position < self.next_position.0),
            "PocketPositionsBelowNext, RecordPositionsBelowNext, ArrivalPositionsBelowNext"
        );
        let distinct: BTreeSet<_> = positions.iter().collect();
        assert_eq!(
            distinct.len(),
            positions.len(),
            "UniquePocketPosition, UniqueRecordPosition, ArrivalPositionUnoccupied, \
             UniqueArrivalPosition"
        );
    }

    fn check_shed(&self) {
        let latest = self.clock.latest();
        for entry in &self.shed.superseded {
            assert!(
                valid_record_name(&entry.pocket_key, &entry.version.record_key),
                "SupersededRecordNameValid"
            );
            assert!(entry.shed_at <= entry.expires_at, "ShedBeforeExpiry");
            assert!(entry.shed_at <= latest, "ShedNotAfterLatest");
        }
        for letter in &self.shed.dead_letters {
            assert!(
                valid_record_name(&letter.pocket_key, &letter.version.record_key),
                "DeadLetterRecordNameValid"
            );
            assert!(letter.nacked_at <= letter.expires_at, "NackedBeforeExpiry");
            assert!(letter.nacked_at <= latest, "DeadLetterNackNotAfterLatest");
        }
        let superseded = self.shed.superseded.iter().map(|entry| entry.expires_at);
        assert!(superseded.is_sorted(), "decay reads from the front");
        let dead_letters = self
            .shed
            .dead_letters
            .iter()
            .map(|letter| letter.expires_at);
        assert!(dead_letters.is_sorted(), "decay reads from the front");
    }
}

/// Every record is queued or held, once, where its key says.
fn check_records(pocket_key: &str, pocket: &Pocket) {
    let queued = pocket.queued.iter();
    let held = pocket.held.iter();
    let stored: Vec<_> = queued
        .chain(held.map(|(position, held)| (position, &held.version)))
        .collect();
    assert_eq!(stored.len(), pocket.positions.len());
    for (position, version) in stored {
        let key = &version.record_key;
        assert!(valid_record_name(pocket_key, key), "RecordNameValid");
        assert_eq!(pocket.positions.get(key), Some(position));
    }
}

/// The time a lease was granted, which its id is stamped with.
pub(super) fn granted_at(lease_id: Uuid) -> u64 {
    let (seconds, nanos) = lease_id.get_timestamp().unwrap().to_unix();
    seconds * 1000 + u64::from(nanos) / 1_000_000
}
