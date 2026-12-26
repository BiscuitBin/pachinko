//! The `Consuming` surface: pull, ack, nack, renew, release and the lease read.

use uuid::Uuid;

use super::checked::{CONFIG, Checked, LEASE_TTL, SHED_TTL, advance};
use super::invariants::granted_at;
use crate::queue::{Config, PocketFate, PullOutcome, Refusal, TickReport};

/// A queue with one pocket, `a`, holding `k1`, `k2` and `k3`.
fn three_records(config: Config) -> Checked {
    let queue = Checked::new(config);
    for record_key in ["k1", "k2", "k3"] {
        queue.publish("a", record_key, 1).unwrap();
    }
    queue
}

fn not_held(pocket_key: &str, record_key: &str) -> Refusal {
    Refusal::RecordNotHeld {
        pocket_key: pocket_key.to_owned(),
        record_key: record_key.to_owned(),
    }
}

fn expires_at(queue: &Checked, consumer_id: &str) -> u64 {
    queue.queue.lease(consumer_id).unwrap().expires_at
}

#[tokio::test(start_paused = true)]
async fn pull_claims_front_pocket_under_a_lease_that_excludes_other_consumers() {
    let queue = three_records(CONFIG);
    queue.publish("b", "k1", 1).unwrap();
    let PullOutcome::Batch(batch) = queue.pull("c1", 2) else {
        panic!("no batch");
    };
    assert_eq!(batch.pocket_key, "a");
    assert_eq!(batch.expires_at, queue.latest() + LEASE_TTL);
    assert_eq!(granted_at(batch.lease_id), queue.latest());
    // ExclusivePocket: the rest of `a` is not handed to anyone else.
    assert_eq!(queue.batch("c2", 10).1, "b: k1@1");
    assert_eq!(queue.pull("c3", 10), PullOutcome::NoPocketAvailable);
}

#[tokio::test(start_paused = true)]
async fn pull_within_lease_hands_out_the_next_oldest_and_extends_the_lease() {
    let queue = three_records(CONFIG);
    let (lease, batch) = queue.batch("c1", 1);
    assert_eq!(batch, "a: k1@1");
    advance(500).await;
    assert_eq!(queue.batch("c1", 1), (lease, "a: k2@1".to_owned()));
    assert_eq!(expires_at(&queue, "c1"), queue.latest() + LEASE_TTL);

    // Extended by an empty batch too, and by a limit below 1.
    queue.batch("c1", 1);
    for limit in [10, 0, -1, i64::MIN] {
        advance(500).await;
        assert_eq!(queue.batch("c1", limit), (lease, "a:".to_owned()));
        assert_eq!(expires_at(&queue, "c1"), queue.latest() + LEASE_TTL);
    }
}

#[tokio::test(start_paused = true)]
async fn oldest_first_never_more_than_the_limit_or_max_pull_batch() {
    let queue = three_records(Config {
        max_pull_batch: 2,
        ..CONFIG
    });
    assert_eq!(queue.batch("c1", i64::MAX).1, "a: k1@1 k2@1");
    assert_eq!(queue.batch("c1", 1).1, "a: k3@1");
}

#[tokio::test(start_paused = true)]
async fn pull_finds_no_pocket() {
    let queue = Checked::new(CONFIG);
    assert_eq!(queue.pull("c1", 1), PullOutcome::NoPocketAvailable);
}

#[tokio::test(start_paused = true)]
async fn pull_claims_nothing_for_a_limit_below_one_whatever_is_queued() {
    let queue = Checked::new(CONFIG);
    assert_eq!(queue.pull("c1", 0), PullOutcome::NothingClaimed);
    queue.publish("a", "k1", 1).unwrap();
    assert_eq!(queue.pull("c1", 0), PullOutcome::NothingClaimed);
    assert_eq!(queue.pull("c1", -1), PullOutcome::NothingClaimed);
    assert_eq!(queue.batch("c2", 1).1, "a: k1@1");
}

#[tokio::test(start_paused = true)]
async fn hold_record_shows_it_in_the_lease_read_until_the_lease_ends() {
    let queue = three_records(CONFIG);
    assert_eq!(queue.queue.lease("c1"), None);
    let (lease, _) = queue.batch("c1", 2);
    queue.nack("c1", lease, "a", "k2").unwrap();
    // HeldRecordsOldestFirst, HeldSetStableUntilLeaseEnds.
    assert_eq!(queue.held("c1"), "k1@1 unsettled, k2@1 nacked");
    queue.ack("c1", lease, "a", "k1").unwrap();
    queue.batch("c1", 1);
    assert_eq!(queue.held("c1"), "k1@1 acked, k2@1 nacked, k3@1 unsettled");
    queue.release("c1", lease).unwrap();
    assert_eq!(queue.queue.lease("c1"), None);
}

#[tokio::test(start_paused = true)]
async fn ack_marks_record_and_ack_repeats_extends_the_lease_only() {
    let queue = three_records(CONFIG);
    let (lease, _) = queue.batch("c1", 1);
    for _ in 0..2 {
        advance(500).await;
        let expires_at = queue.ack("c1", lease, "a", "k1").unwrap();
        assert_eq!(expires_at, queue.latest() + LEASE_TTL);
        assert_eq!(queue.held("c1"), "k1@1 acked");
    }
}

#[tokio::test(start_paused = true)]
async fn nack_marks_record_and_nack_repeats_keeps_the_first_nacks_time() {
    for deferred in [false, true] {
        let queue = three_records(CONFIG);
        let (lease, _) = queue.batch("c1", 1);
        if deferred {
            queue.publish("a", "k1", 2).unwrap();
        }
        queue.nack("c1", lease, "a", "k1").unwrap();
        let nacked_at = queue.latest();
        advance(500).await;
        let expires_at = queue.nack("c1", lease, "a", "k1").unwrap();
        assert_eq!(expires_at, nacked_at + 500 + LEASE_TTL);

        advance(100).await;
        queue.release("c1", lease).unwrap();
        let state = queue.queue.state();
        let letter = state.shed.dead_letters.front().unwrap();
        assert_eq!(letter.nacked_at, nacked_at, "deferred: {deferred}");
        // Kept for the dead-letter TTL from the lease's end, not from the nack.
        assert_eq!(letter.expires_at, nacked_at + 600 + SHED_TTL);
    }
}

#[tokio::test(start_paused = true)]
async fn an_ack_or_a_nack_resets_the_count_of_lapses() {
    for nack in [false, true] {
        let queue = three_records(CONFIG);
        for _ in 0..2 {
            queue.batch("c1", 1);
            queue.lapse().await;
        }
        let (lease, _) = queue.batch("c1", 1);
        if nack {
            queue.nack("c1", lease, "a", "k1").unwrap();
        } else {
            queue.ack("c1", lease, "a", "k1").unwrap();
        }
        // Without the mark this third lapse in a row would park the pocket.
        queue.lapse().await;
        assert_eq!(queue.batch("c1", 1).1, "a: k2@1");
    }
}

#[tokio::test(start_paused = true)]
async fn renew_extends_the_lease() {
    let queue = three_records(CONFIG);
    let (lease, _) = queue.batch("c1", 1);
    advance(900).await;
    let expires_at = queue.renew("c1", lease).unwrap();
    assert_eq!(expires_at, queue.latest() + LEASE_TTL);
    advance(900).await;
    assert_eq!(queue.tick(), TickReport::default());
}

#[tokio::test(start_paused = true)]
async fn lease_action_refusals_come_in_their_order() {
    let queue = three_records(CONFIG);
    queue.publish("b", "k1", 1).unwrap();
    let (lease, _) = queue.batch("c1", 1);
    let unknown = Uuid::from_u128(1);

    let not_active = Refusal::LeaseNotActive(unknown);
    assert_eq!(queue.ack("c1", unknown, "?", "?"), Err(not_active.clone()));
    assert_eq!(queue.nack("c1", unknown, "?", "?"), Err(not_active.clone()));
    assert_eq!(queue.renew("c1", unknown), Err(not_active.clone()));
    assert_eq!(queue.release("c1", unknown), Err(not_active));

    let not_yours = Refusal::LeaseNotYours(lease);
    assert_eq!(queue.ack("c2", lease, "", ""), Err(not_yours.clone()));
    assert_eq!(queue.nack("c2", lease, "", ""), Err(not_yours.clone()));
    assert_eq!(queue.renew("c2", lease), Err(not_yours.clone()));
    assert_eq!(queue.release("c2", lease), Err(not_yours));

    // Queued, unknown, and held but named by another pocket.
    for (pocket_key, record_key) in [("a", "k2"), ("a", "../?"), ("b", "k1")] {
        let refused = Err(not_held(pocket_key, record_key));
        assert_eq!(queue.ack("c1", lease, pocket_key, record_key), refused);
        assert_eq!(queue.nack("c1", lease, pocket_key, record_key), refused);
    }

    queue.batch("c1", 1);
    let conflict = |record_key: &str| {
        Err(Refusal::MarkConflict {
            pocket_key: "a".to_owned(),
            record_key: record_key.to_owned(),
        })
    };
    queue.ack("c1", lease, "a", "k1").unwrap();
    queue.nack("c1", lease, "a", "k2").unwrap();
    assert_eq!(queue.nack("c1", lease, "a", "k1"), conflict("k1"));
    assert_eq!(queue.ack("c1", lease, "a", "k2"), conflict("k2"));
}

#[tokio::test(start_paused = true)]
async fn actions_name_their_lease_and_never_land_on_a_successor() {
    let queue = three_records(CONFIG);
    let (old, _) = queue.batch("c1", 1);
    queue.release("c1", old).unwrap();
    let (new, batch) = queue.batch("c1", 1);
    assert_eq!(batch, "a: k1@1");

    let refused = Refusal::LeaseNotActive(old);
    assert_eq!(queue.ack("c1", old, "a", "k1"), Err(refused.clone()));
    assert_eq!(queue.release("c1", old), Err(refused));
    assert!(queue.ack("c1", new, "a", "k1").is_ok());
}

#[tokio::test(start_paused = true)]
async fn consumer_id_accepted_on_first_use_and_two_that_share_one_share_its_lease() {
    let queue = three_records(CONFIG);
    let (lease, _) = queue.batch("shared", 1);
    assert_eq!(queue.batch("shared", 1), (lease, "a: k2@1".to_owned()));
    assert!(queue.ack("shared", lease, "a", "k1").is_ok());
    // An id never sent before is judged by the lease it names.
    let refused = Refusal::LeaseNotYours(lease);
    assert_eq!(queue.renew("new", lease), Err(refused));
}

#[tokio::test(start_paused = true)]
async fn release_requeues_pocket_at_the_back() {
    let queue = three_records(CONFIG);
    queue.publish("b", "k1", 1).unwrap();
    let (lease, _) = queue.batch("c1", 1);
    assert_eq!(queue.release("c1", lease), Ok(PocketFate::Queued));
    assert_eq!(queue.batch("c1", 10).1, "b: k1@1");
    assert_eq!(queue.batch("c2", 10).1, "a: k1@1 k2@1 k3@1");
}

#[tokio::test(start_paused = true)]
async fn release_resets_the_count_of_lapses() {
    let queue = three_records(CONFIG);
    for _ in 0..2 {
        queue.batch("c1", 1);
        queue.lapse().await;
    }
    let (lease, _) = queue.batch("c1", 1);
    queue.release("c1", lease).unwrap();
    queue.batch("c1", 1);
    queue.lapse().await;
    assert_eq!(queue.batch("c1", 1).1, "a: k1@1");
}

#[tokio::test(start_paused = true)]
async fn release_idles_empty_pocket_but_not_one_with_a_deferred_version() {
    let queue = Checked::new(CONFIG);
    queue.publish("a", "k1", 1).unwrap();
    let (lease, _) = queue.batch("c1", 1);
    queue.ack("c1", lease, "a", "k1").unwrap();
    queue.publish("a", "k1", 2).unwrap();
    assert_eq!(queue.release("c1", lease), Ok(PocketFate::Queued));

    let (lease, batch) = queue.batch("c1", 1);
    assert_eq!(batch, "a: k1@2");
    queue.nack("c1", lease, "a", "k1").unwrap();
    assert_eq!(queue.release("c1", lease), Ok(PocketFate::Idle));
}

#[tokio::test(start_paused = true)]
async fn held_records_oldest_first_when_a_lease_ends() {
    let queue = Checked::new(CONFIG);
    for record_key in ["k3", "k1", "k2"] {
        queue.publish("a", record_key, 1).unwrap();
    }
    let (lease, _) = queue.batch("c1", 10);
    for record_key in ["k1", "k2", "k3"] {
        queue.nack("c1", lease, "a", record_key).unwrap();
    }
    queue.release("c1", lease).unwrap();
    assert_eq!(
        queue.dead_letters(),
        ["a/k3@1 c1", "a/k1@1 c1", "a/k2@1 c1"]
    );
}

#[tokio::test(start_paused = true)]
async fn lease_ids_never_reused_and_rising_within_one_millisecond() {
    let queue = three_records(CONFIG);
    // `Checked` holds every id it sees above the last.
    for _ in 0..1_000 {
        let (lease, _) = queue.batch("c1", 1);
        queue.release("c1", lease).unwrap();
    }
}
