//! The two shed queues, `SupersededRecord` and `DeadLetter`, and their decay.

use std::collections::VecDeque;
use std::sync::Arc;

use super::record::Version;
use super::{Config, Lease};

/// Why a version was shed.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub(super) enum Reason {
    Superseded,
    Stale,
}

/// A version no consumer acked or nacked that lost a supersede or arrived stale.
#[derive(Debug)]
#[cfg_attr(
    not(test),
    expect(
        dead_code,
        reason = "who reads it is the specification's open question 2"
    )
)]
pub(super) struct SupersededRecord {
    pub(super) pocket_key: String,
    pub(super) version: Arc<Version>,
    pub(super) reason: Reason,
    pub(super) shed_at: u64,
    pub(super) expires_at: u64,
}

/// A nacked version, created when the lease it was nacked under ends.
#[derive(Debug)]
#[cfg_attr(
    not(test),
    expect(
        dead_code,
        reason = "who reads it is the specification's open question 2"
    )
)]
pub(super) struct DeadLetter {
    pub(super) pocket_key: String,
    pub(super) version: Arc<Version>,
    pub(super) nacked_by: String,
    pub(super) nacked_at: u64,
    pub(super) expires_at: u64,
}

/// Each queue is in the order its entries were created. That is also the order they expire in,
/// because the queue's time never decreases and each queue has one TTL.
#[derive(Debug)]
pub(super) struct Shed {
    superseded_ttl_ms: i64,
    dead_letter_ttl_ms: i64,
    pub(super) superseded: VecDeque<SupersededRecord>,
    pub(super) dead_letters: VecDeque<DeadLetter>,
}

impl Shed {
    pub(super) const fn new(config: &Config) -> Self {
        Self {
            superseded_ttl_ms: config.superseded_ttl_ms,
            dead_letter_ttl_ms: config.dead_letter_ttl_ms,
            superseded: VecDeque::new(),
            dead_letters: VecDeque::new(),
        }
    }

    pub(super) fn supersede(
        &mut self,
        pocket_key: &str,
        version: Arc<Version>,
        reason: Reason,
        shed_at: u64,
    ) {
        self.superseded.push_back(SupersededRecord {
            pocket_key: pocket_key.to_owned(),
            version,
            reason,
            shed_at,
            expires_at: shed_at.saturating_add_signed(self.superseded_ttl_ms),
        });
    }

    pub(super) fn dead_letter(
        &mut self,
        lease: &Lease,
        version: Arc<Version>,
        nacked_at: u64,
        ended_at: u64,
    ) {
        self.dead_letters.push_back(DeadLetter {
            pocket_key: lease.pocket_key.clone(),
            version,
            nacked_by: lease.consumer_id.clone(),
            nacked_at,
            expires_at: ended_at.saturating_add_signed(self.dead_letter_ttl_ms),
        });
    }

    /// `SupersededRecordDecays`: removes the superseded records due at `at` and counts them.
    pub(super) fn decay_superseded(&mut self, at: u64) -> usize {
        let due = self
            .superseded
            .partition_point(|entry| entry.expires_at <= at);
        self.superseded.drain(..due).count()
    }

    /// `DeadLetterDecays`: removes the dead letters due at `at` and counts them.
    pub(super) fn decay_dead_letters(&mut self, at: u64) -> usize {
        let due = self
            .dead_letters
            .partition_point(|entry| entry.expires_at <= at);
        self.dead_letters.drain(..due).count()
    }
}
