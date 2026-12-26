//! Random sequences of messages. `Checked` checks the invariants after each, and the walk checks
//! that no version is lost (`EveryDropIsVisible`, `NothingLostWhileHeld`).

use proptest::collection::vec;
use proptest::prelude::*;
use tokio::runtime::Builder;
use uuid::Uuid;

use super::checked::{Checked, advance};
use crate::queue::{Config, Mark, PullOutcome};

const POCKETS: [&str; 3] = ["a", "a/b", "c"];
const RECORDS: [&str; 3] = ["k1", "k2", "k3"];
const CONSUMERS: [&str; 3] = ["c1", "c2", "c3"];

#[derive(Clone, Debug)]
enum Message {
    Publish(usize, usize, i64),
    Pull(usize, i64),
    /// Of a consumer, under one of the last leases granted.
    Ack(usize, usize, usize, usize),
    Nack(usize, usize, usize, usize),
    Renew(usize, usize),
    Release(usize, usize),
    Advance(u64),
    Tick,
}

fn message() -> impl Strategy<Value = Message> {
    let settle = || (0..3_usize, 0..3_usize, 0..3_usize, 0..3_usize);
    prop_oneof![
        6 => (0..3_usize, 0..3_usize, 0..8_i64).prop_map(|(p, k, rank)| Message::Publish(p, k, rank)),
        5 => (0..3_usize, -1..4_i64).prop_map(|(c, limit)| Message::Pull(c, limit)),
        5 => settle().prop_map(|(c, lease, p, k)| Message::Ack(c, lease, p, k)),
        5 => settle().prop_map(|(c, lease, p, k)| Message::Nack(c, lease, p, k)),
        1 => (0..3_usize, 0..3_usize).prop_map(|(c, lease)| Message::Renew(c, lease)),
        2 => (0..3_usize, 0..3_usize).prop_map(|(c, lease)| Message::Release(c, lease)),
        3 => (0..4_u64).prop_map(Message::Advance),
        2 => Just(Message::Tick),
    ]
}

fn config() -> impl Strategy<Value = Config> {
    (0..4_i64, 1..4_i64, 1..4_i64, 0..6_i64, 0..6_i64).prop_map(
        |(lease_ttl_ms, max_consecutive_expiries, max_pull_batch, superseded, dead)| Config {
            lease_ttl_ms,
            max_consecutive_expiries,
            max_pull_batch,
            superseded_ttl_ms: superseded,
            dead_letter_ttl_ms: dead,
        },
    )
}

/// Drives the queue and counts where every accepted version has gone.
struct Walk {
    queue: Checked,
    /// Every lease granted, newest last.
    leases: Vec<Uuid>,
    accepted: usize,
    consumed: usize,
    decayed: usize,
}

impl Walk {
    fn lease(&self, back: usize) -> Uuid {
        let index = self.leases.len().checked_sub(back + 1);
        index.map_or(Uuid::nil(), |index| self.leases[index])
    }

    /// The acked records of the leases an action is about to end.
    fn acked(&self, ends: impl Fn(Uuid) -> bool) -> usize {
        let views = CONSUMERS.iter().filter_map(|id| self.queue.queue.lease(id));
        let records = views
            .filter(|view| ends(view.lease_id))
            .flat_map(|view| view.records);
        records.filter(|(_, mark)| *mark == Mark::Acked).count()
    }

    async fn apply(&mut self, message: Message) {
        match message {
            Message::Publish(p, k, rank) => {
                let answer = self.queue.publish(POCKETS[p], RECORDS[k], rank);
                self.accepted += usize::from(answer.is_ok());
            }
            Message::Pull(c, limit) => {
                if let PullOutcome::Batch(batch) = self.queue.pull(CONSUMERS[c], limit)
                    && !self.leases.contains(&batch.lease_id)
                {
                    self.leases.push(batch.lease_id);
                }
            }
            Message::Ack(c, lease, p, k) => {
                let lease = self.lease(lease);
                drop(self.queue.ack(CONSUMERS[c], lease, POCKETS[p], RECORDS[k]));
            }
            Message::Nack(c, lease, p, k) => {
                let lease = self.lease(lease);
                drop(self.queue.nack(CONSUMERS[c], lease, POCKETS[p], RECORDS[k]));
            }
            Message::Renew(c, lease) => drop(self.queue.renew(CONSUMERS[c], self.lease(lease))),
            Message::Release(c, lease) => self.release(CONSUMERS[c], self.lease(lease)),
            Message::Advance(ms) => advance(ms).await,
            Message::Tick => self.tick(),
        }
        assert_eq!(self.accepted, self.consumed + self.decayed + self.kept());
    }

    fn release(&mut self, consumer_id: &str, lease_id: Uuid) {
        let acked = self.acked(|ending| ending == lease_id);
        if self.queue.release(consumer_id, lease_id).is_ok() {
            self.consumed += acked;
        }
    }

    fn tick(&mut self) {
        let latest = self.queue.queue.state().clock.at();
        let views = CONSUMERS.iter().filter_map(|id| self.queue.queue.lease(id));
        let due: Vec<_> = views.filter(|view| view.expires_at <= latest).collect();
        self.consumed += self.acked(|lease| due.iter().any(|view| view.lease_id == lease));
        let report = self.queue.tick();
        assert_eq!(report.lapsed.len(), due.len());
        self.decayed += report.superseded + report.dead_letters;
    }

    /// The versions the queue still has: queued, held, deferred or shed.
    fn kept(&self) -> usize {
        let state = self.queue.queue.state();
        let pockets = state.pockets.values().map(|pocket| {
            let held = pocket.held.values();
            let deferred = held.filter(|held| held.deferred.is_some()).count();
            pocket.queued.len() + pocket.held.len() + deferred
        });
        pockets.sum::<usize>() + state.shed.superseded.len() + state.shed.dead_letters.len()
    }
}

proptest! {
    #[test]
    fn invariants_hold_after_every_message(
        config in config(),
        messages in vec(message(), 1..120),
    ) {
        let runtime = Builder::new_current_thread().enable_time().start_paused(true).build();
        runtime.unwrap().block_on(async {
            let mut walk = Walk {
                queue: Checked::new(config),
                leases: Vec::new(),
                accepted: 0,
                consumed: 0,
                decayed: 0,
            };
            for message in messages {
                walk.apply(message).await;
            }
        });
    }
}
