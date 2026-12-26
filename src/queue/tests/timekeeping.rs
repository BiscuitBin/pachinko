//! The `Timekeeping` surface: lapse, decay and the queue's time.

use super::checked::{CONFIG, Checked, LEASE_TTL, SHED_TTL, advance};
use crate::queue::{Config, PullOutcome, TickReport};

#[tokio::test(start_paused = true)]
async fn lease_lapses_at_the_first_tick_at_or_after_expires_at_and_not_before() {
    let queue = Checked::new(CONFIG);
    queue.publish("a", "k1", 1).unwrap();
    let (lease, _) = queue.batch("c1", 1);
    advance(LEASE_TTL - 1).await;
    assert_eq!(queue.tick(), TickReport::default());
    advance(1).await;
    // Only a tick lapses a lease: until it comes, a late action succeeds.
    assert!(queue.renew("c1", lease).is_ok());
    assert_eq!(queue.tick(), TickReport::default());
    advance(LEASE_TTL).await;
    assert_eq!(queue.tick().lapsed, [lease]);
    assert!(queue.renew("c1", lease).is_err());
}

#[tokio::test(start_paused = true)]
async fn lease_expiry_keeps_pocket_at_front() {
    let queue = Checked::new(CONFIG);
    queue.publish("a", "k1", 1).unwrap();
    queue.publish("a", "k2", 1).unwrap();
    queue.publish("b", "k1", 1).unwrap();
    queue.batch("c1", 1);
    queue.lapse().await;
    // ExpiryRecoversWithinTtl: the held record is pullable again at once.
    assert_eq!(queue.batch("c2", 10).1, "a: k1@1 k2@1");
}

#[tokio::test(start_paused = true)]
async fn lease_expiry_parks_pocket_at_the_limit() {
    let queue = Checked::new(CONFIG);
    queue.publish("a", "k1", 1).unwrap();
    for _ in 0..3 {
        // A renew and a pull leave the count alone.
        let (lease, _) = queue.batch("c1", 1);
        queue.renew("c1", lease).unwrap();
        queue.batch("c1", 1);
        queue.lapse().await;
    }
    assert_eq!(queue.pull("c1", 1), PullOutcome::NoPocketAvailable);
    advance(SHED_TTL).await;
    queue.tick();
    assert_eq!(queue.pull("c1", 1), PullOutcome::NoPocketAvailable);
}

#[tokio::test(start_paused = true)]
async fn lease_expiry_idles_empty_pocket_below_the_limit_and_parks_it_at_the_limit() {
    for (max_consecutive_expiries, status) in [(3, "Idle"), (1, "Parked")] {
        let queue = Checked::new(Config {
            max_consecutive_expiries,
            ..CONFIG
        });
        queue.publish("a", "k1", 1).unwrap();
        let (lease, _) = queue.batch("c1", 1);
        queue.nack("c1", lease, "a", "k1").unwrap();
        queue.lapse().await;
        assert_eq!(queue.dead_letters(), ["a/k1@1 c1"]);
        let state = queue.queue.state();
        let pocket = state.pockets.get("a").unwrap();
        assert_eq!(format!("{:?}", pocket.status), status);
        assert_eq!(pocket.consecutive_expiries, 1);
    }
}

#[tokio::test(start_paused = true)]
async fn superseded_record_decays_and_dead_letter_decays_at_the_end_of_their_ttl() {
    let queue = Checked::new(Config {
        superseded_ttl_ms: 200,
        dead_letter_ttl_ms: 300,
        ..CONFIG
    });
    queue.publish("a", "k1", 2).unwrap();
    queue.publish("a", "k1", 1).unwrap();
    let (lease, _) = queue.batch("c1", 1);
    queue.nack("c1", lease, "a", "k1").unwrap();
    queue.release("c1", lease).unwrap();

    let report = |superseded, dead_letters| TickReport {
        lapsed: Vec::new(),
        superseded,
        dead_letters,
    };
    advance(199).await;
    assert_eq!(queue.tick(), report(0, 0));
    advance(1).await;
    assert_eq!(queue.tick(), report(1, 0));
    advance(100).await;
    assert_eq!(queue.tick(), report(0, 1));
}

#[tokio::test(start_paused = true)]
async fn tick_drains_what_its_own_lapses_shed() {
    let queue = Checked::new(Config {
        superseded_ttl_ms: 0,
        dead_letter_ttl_ms: 0,
        ..CONFIG
    });
    queue.publish("a", "k1", 1).unwrap();
    queue.publish("a", "k2", 1).unwrap();
    let (lease, _) = queue.batch("c1", 10);
    queue.publish("a", "k1", 2).unwrap();
    queue.nack("c1", lease, "a", "k2").unwrap();
    let report = TickReport {
        lapsed: vec![lease],
        superseded: 1,
        dead_letters: 1,
    };
    assert_eq!(queue.lapse().await, report);
}

#[tokio::test(start_paused = true)]
async fn tick_applies_in_order_earliest_expiry_first_and_then_in_grant_order() {
    let queue = Checked::new(CONFIG);
    let consumers = ["c1", "c2", "c3", "c4"];
    let leases = consumers.map(|consumer_id| {
        queue.publish(consumer_id, "k1", 1).unwrap();
        let (lease, _) = queue.batch(consumer_id, 1);
        queue.nack(consumer_id, lease, consumer_id, "k1").unwrap();
        lease
    });
    // `c1` expires last; the other three share one `expires_at`, renewed in another order.
    advance(10).await;
    for index in [3, 1, 2] {
        queue.renew(consumers[index], leases[index]).unwrap();
    }
    advance(10).await;
    queue.renew("c1", leases[0]).unwrap();

    let report = queue.lapse().await;
    assert_eq!(report.lapsed, [leases[1], leases[2], leases[3], leases[0]]);
    // The entries of an earlier lapse are created before those of a later one.
    assert_eq!(
        queue.dead_letters(),
        ["c2/k1@1 c2", "c3/k1@1 c3", "c4/k1@1 c4", "c1/k1@1 c1"]
    );
}

#[tokio::test(start_paused = true)]
async fn a_zero_lease_ttl_lapses_at_the_next_tick() {
    let queue = Checked::new(Config {
        lease_ttl_ms: 0,
        ..CONFIG
    });
    queue.publish("a", "k1", 1).unwrap();
    let (lease, _) = queue.batch("c1", 1);
    queue.ack("c1", lease, "a", "k1").unwrap();
    assert_eq!(queue.tick().lapsed, [lease]);
}

#[tokio::test(start_paused = true)]
async fn tick_moves_time_on_with_nothing_due() {
    let queue = Checked::new(CONFIG);
    queue.tick();
    let latest = queue.latest();
    advance(5).await;
    queue.tick();
    assert_eq!(queue.latest(), latest + 5);
}

#[tokio::test(start_paused = true)]
async fn time_never_decreases_and_a_reading_behind_the_latest_time_is_held_at_it() {
    let queue = Checked::new(CONFIG);
    queue.publish("a", "k1", 1).unwrap();
    queue.tick();
    let ahead = queue.latest() + 5_000;
    queue.queue.state().clock.set_latest(ahead);

    let (lease, _) = queue.batch("c1", 1);
    assert_eq!(queue.renew("c1", lease), Ok(ahead + LEASE_TTL));
    assert_eq!(queue.latest(), ahead);
}

#[tokio::test(start_paused = true)]
async fn only_an_accepted_action_that_reads_the_clock_moves_time_on() {
    let queue = Checked::new(CONFIG);
    // Neither publish stamps anything, so neither uses its reading.
    queue.publish("a", "k1", 2).unwrap();
    queue.publish("a", "k2", 1).unwrap();
    assert_eq!(queue.latest(), 0);
    queue.publish("a", "k1", 1).unwrap();
    assert!(queue.latest() > 0);

    // Nor does a publish that waits behind a held version.
    queue.batch("c1", 1);
    let latest = queue.latest();
    advance(5).await;
    queue.publish("a", "k1", 3).unwrap();
    assert_eq!(queue.latest(), latest);
}
