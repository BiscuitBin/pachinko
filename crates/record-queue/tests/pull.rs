//! Pulling records into a held set, and publishing while one is open.
#![expect(
    clippy::tests_outside_test_module,
    reason = "an integration test file is its own test module"
)]

use std::panic::{AssertUnwindSafe, catch_unwind};

use record_queue::{
    HeldSet, HeldView, PublishOutcome, PullOutcome, RecordQueue, Refusal, ShedReason,
};

/// A queue of `(key, arrival)` records, each at rank 1 with its arrival as the payload.
fn queue(records: &[(&str, i64)]) -> RecordQueue<i64> {
    let mut queue = RecordQueue::new();
    for &(key, arrival) in records {
        let result = queue.publish(key.to_owned(), 1, arrival, arrival);
        assert!(result.is_ok(), "{key:?} is new");
    }
    queue
}

/// The handle and the records of a pull that opened a held set.
fn pull(queue: &mut RecordQueue<i64>, limit: Option<i64>) -> Option<(HeldSet, Vec<HeldView<i64>>)> {
    match queue.pull(limit) {
        Ok(PullOutcome::Held { held_set, records }) => Some((held_set, records)),
        _ => None,
    }
}

fn keys<P>(views: &[HeldView<P>]) -> Vec<&str> {
    views.iter().map(|view| view.key.as_str()).collect()
}

#[test]
fn records_go_by_position_then_by_code_point() {
    // U+FF5E sorts before U+1F600 by code point and after it by UTF-16 code unit.
    let records = [
        ("\u{1f600}", 0),
        ("\u{ff5e}", 0),
        ("b", 0),
        ("B", 0),
        ("first", i64::MIN),
        ("second", -1),
        ("last", i64::MAX),
    ];
    let mut queue = queue(&records);
    let (_, records) = pull(&mut queue, None).expect("a held set");
    let order = ["first", "second", "B", "b", "\u{ff5e}", "\u{1f600}", "last"];
    assert_eq!(keys(&records), order);
    assert_eq!(keys(&queue.held_records()), order);
}

#[test]
fn a_limit_takes_that_many_records_and_the_rest_stay_queued() {
    let records = [("c", 0), ("b", 1), ("a", 2)];
    let cases = [
        (None, 3),
        (Some(1), 1),
        (Some(2), 2),
        (Some(4), 3),
        (Some(i64::MAX), 3),
    ];
    for (limit, count) in cases {
        let mut queue = queue(&records);
        let (_, views) = pull(&mut queue, limit).expect("a held set");
        assert_eq!(keys(&views), ["c", "b", "a"][..count], "limit {limit:?}");
        assert_eq!(queue.held_records(), views, "limit {limit:?}");
        assert_eq!(queue.len(), 3);
    }
}

#[test]
fn a_pull_that_can_hold_nothing_opens_no_held_set() {
    for (records, limit) in [
        (&[("a", 0)][..], Some(0)),
        (&[("a", 0)], Some(-1)),
        (&[("a", 0)], Some(i64::MIN)),
        (&[], None),
        (&[], Some(1)),
    ] {
        let mut queue = queue(records);
        assert_eq!(queue.pull(limit), Ok(PullOutcome::NothingHeld));
        assert_eq!(queue.open_held_set(), None);
        assert_eq!(queue.held_records(), []);
        // The next pull is not refused.
        queue.publish("z".to_owned(), 1, 9, 9).expect("a new key");
        assert_eq!(
            pull(&mut queue, None).expect("a held set").1.len(),
            records.len() + 1
        );
    }
}

#[test]
fn a_pull_while_a_held_set_is_open_is_refused_whatever_the_limit() {
    for records in [&[("a", 0)][..], &[("a", 0), ("b", 1)]] {
        let mut queue = queue(records);
        let (held_set, views) = pull(&mut queue, Some(1)).expect("a held set");
        for limit in [None, Some(1), Some(0), Some(i64::MIN)] {
            assert_eq!(queue.pull(limit), Err(Refusal::AlreadyHeld));
            assert_eq!(queue.open_held_set().as_ref(), Some(&held_set));
            assert_eq!(queue.held_records(), views);
        }
    }
}

#[test]
fn pulling_more_returns_only_the_new_records_and_keeps_the_set_open() {
    let mut queue = queue(&[("a", 0), ("b", 1), ("c", 2)]);
    let (held_set, _) = pull(&mut queue, Some(1)).expect("a held set");
    let steps = [
        (Some(0), &[][..]),
        (Some(-1), &[]),
        (Some(i64::MIN), &[]),
        (Some(1), &["b"]),
        (None, &["c"]),
        // Nothing is queued now.
        (None, &[]),
        (Some(1), &[]),
        (Some(0), &[]),
        (Some(i64::MIN), &[]),
    ];
    for (limit, expected) in steps {
        let more = queue.pull_more(&held_set, limit).expect("the set is open");
        assert_eq!(keys(&more), expected, "limit {limit:?}");
        assert_eq!(queue.open_held_set().as_ref(), Some(&held_set));
        assert_eq!(queue.pull(limit), Err(Refusal::AlreadyHeld));
    }
    assert_eq!(keys(&queue.held_records()), ["a", "b", "c"]);
}

#[test]
fn a_held_set_belongs_to_the_queue_that_opened_it() {
    let mut first = queue(&[("a", 0)]);
    let mut unpulled = first.clone();
    let mut second = queue(&[("a", 0)]);
    let (held_set, views) = pull(&mut first, None).expect("a held set");
    assert_eq!(first.open_held_set().as_ref(), Some(&held_set));
    assert_ne!(pull(&mut second, None).expect("a held set").0, held_set);
    assert_ne!(pull(&mut unpulled, None).expect("a held set").0, held_set);

    let clone = first.clone();
    let cloned_set = clone.open_held_set().expect("the clone's set is open");
    assert_ne!(cloned_set, held_set);
    assert_eq!(clone.open_held_set(), Some(cloned_set));
    assert_eq!(clone.held_records(), views);
}

#[test]
fn a_newer_version_waits_behind_the_held_one_and_ranks_are_judged_against_it() {
    use PublishOutcome::{Stale, Superseded};
    let mut queue = queue(&[("a", 0)]);
    let (_, views) = pull(&mut queue, None).expect("a held set");
    // The rank, the outcome and what is shed. A version's payload is its rank times ten.
    let steps = [
        (0, Ok((Stale, Some((0, 0, ShedReason::Stale))))),
        (1, Err(Refusal::EqualRank)),
        (3, Ok((Superseded, None))),
        (1, Ok((Stale, Some((1, 10, ShedReason::Stale))))),
        (2, Ok((Stale, Some((2, 20, ShedReason::Stale))))),
        (3, Err(Refusal::EqualRank)),
        (5, Ok((Superseded, Some((3, 30, ShedReason::Superseded))))),
        (4, Ok((Stale, Some((4, 40, ShedReason::Stale))))),
    ];
    for (arrival, (rank, expected)) in (1..).zip(steps) {
        let answer = queue
            .publish("a".to_owned(), rank, arrival, rank * 10)
            .map(|result| {
                let shed = result
                    .shed
                    .map(|shed| (shed.rank, shed.payload, shed.reason));
                (result.outcome, shed)
            });
        assert_eq!(answer, expected, "rank {rank}");
        assert_eq!(queue.held_records(), views, "rank {rank}");
    }
    let mut payloads: Vec<_> = queue.payloads().copied().collect();
    payloads.sort_unstable();
    assert_eq!(payloads, [0, 50]);
}

#[test]
fn a_pull_whose_payload_panics_when_cloned_changes_no_record() {
    #[derive(Debug)]
    struct Payload {
        panics: bool,
    }
    impl Clone for Payload {
        fn clone(&self) -> Self {
            assert!(!self.panics, "this payload cannot be cloned");
            Self {
                panics: self.panics,
            }
        }
    }
    let mut queue: RecordQueue<Payload> = RecordQueue::new();
    for (arrival, (key, panics)) in (0..).zip([("a", false), ("b", false), ("c", true)]) {
        let result = queue.publish(key.to_owned(), 1, arrival, Payload { panics });
        result.expect("a new key");
    }
    catch_unwind(AssertUnwindSafe(|| queue.pull(None))).expect_err("the last clone panics");
    assert_eq!(queue.open_held_set(), None);
    assert!(queue.held_records().is_empty());

    queue.pull(Some(1)).expect("no held set is open");
    assert_eq!(keys(&queue.held_records()), ["a"]);
    let held_set = queue.open_held_set().expect("a held set");
    catch_unwind(AssertUnwindSafe(|| queue.pull_more(&held_set, None)))
        .expect_err("the last clone panics");
    assert_eq!(queue.open_held_set().as_ref(), Some(&held_set));
    assert_eq!(keys(&queue.held_records()), ["a"]);
    let more = queue.pull_more(&held_set, Some(1));
    assert_eq!(keys(&more.expect("the set is open")), ["b"]);
}
