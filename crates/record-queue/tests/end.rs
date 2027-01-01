//! Ending a held set, what becomes of its records, and which held sets are refused.
#![expect(
    clippy::tests_outside_test_module,
    reason = "an integration test file is its own test module"
)]

use std::panic::{AssertUnwindSafe, catch_unwind};
use std::rc::Rc;

use record_queue::{HeldSet, HeldView, Mark, RecordQueue, Refusal, ShedReason};

type Queue = RecordQueue<i64, &'static str>;

/// Publishes each `(key, rank, arrival)`, and returns the payloads this sheds. A version's payload
/// is its arrival.
fn publish(queue: &mut Queue, versions: &[(&str, i64, i64)]) -> Vec<i64> {
    let mut shed = Vec::new();
    for &(key, rank, arrival) in versions {
        let result = queue.publish(key.to_owned(), rank, arrival, arrival);
        assert!(result.is_ok(), "{key:?} at {rank}");
        shed.extend(result.ok().and_then(|result| result.shed));
    }
    shed.into_iter().map(|shed| shed.payload).collect()
}

/// Pulls every queued record.
fn pull(queue: &mut Queue) -> Option<HeldSet> {
    assert!(queue.pull(None).is_ok(), "no held set is open");
    queue.open_held_set()
}

type Shown = (
    Option<HeldSet>,
    Vec<HeldView<i64>>,
    Vec<i64>,
    Vec<&'static str>,
);

/// What a queue shows: its open held set, its held records, and every payload and note it stores.
fn shown(queue: &Queue) -> Shown {
    let payloads = queue.payloads().copied().collect();
    let notes = queue.notes().copied().collect();
    (queue.open_held_set(), queue.held_records(), payloads, notes)
}

/// Checks that each call that takes a held set refuses this one, and changes nothing.
fn assert_refused(queue: &mut Queue, held_set: &HeldSet, refusal: Refusal) {
    let before = shown(queue);
    assert_eq!(queue.end(held_set), Err(refusal));
    assert_eq!(shown(queue), before);
    assert_eq!(queue.pull_more(held_set, None), Err(refusal));
    assert_eq!(shown(queue), before);
    for key in ["acked", "nacked", "unsettled", "queued", "never published"] {
        assert_eq!(queue.ack(held_set, key), Err(refusal), "{key}");
        assert_eq!(shown(queue), before, "{key}");
        assert_eq!(
            queue.nack(held_set, key, Some("late")),
            Err(refusal),
            "{key}"
        );
        assert_eq!(shown(queue), before, "{key}");
    }
}

/// Holds a record with each mark, and stores one that is not held.
fn mark_each(queue: &mut Queue) -> Option<HeldSet> {
    publish(
        queue,
        &[("acked", 1, 0), ("nacked", 1, 1), ("unsettled", 1, 2)],
    );
    let held_set = pull(queue)?;
    assert_eq!(queue.ack(&held_set, "acked"), Ok(()));
    assert_eq!(queue.nack(&held_set, "nacked", Some("bad")), Ok(()));
    publish(queue, &[("unsettled", 2, 3), ("queued", 1, 4)]);
    Some(held_set)
}

#[test]
fn an_ended_held_set_is_refused_and_a_later_one_stays_open() {
    let mut queue = Queue::new();
    publish(&mut queue, &[("a", 1, 0)]);
    let ended = pull(&mut queue).expect("a held set");
    queue.end(&ended).expect("the set is open");
    assert_refused(&mut queue, &ended, Refusal::HeldSetEnded);

    let later = mark_each(&mut queue).expect("a held set");
    assert_refused(&mut queue, &ended, Refusal::HeldSetEnded);
    assert_eq!(queue.end(&later).expect("the set is open").len(), 2);
}

#[test]
fn a_held_set_of_another_queue_is_refused_before_whether_it_ended() {
    let mut original = Queue::new();
    let held_set = mark_each(&mut original).expect("a held set");

    // A clone's open set has the same generation as the original's.
    let mut clone = original.clone();
    let before = (shown(&original), shown(&clone));
    assert_refused(&mut clone, &held_set, Refusal::WrongQueue);
    assert_eq!((shown(&original), shown(&clone)), before);

    let own = clone.open_held_set().expect("the clone's set is open");
    assert_eq!(clone.end(&own).expect("the set is open").len(), 2);
    assert_eq!(shown(&original), before.0);

    // The other queue's set has ended, while this queue holds something and then nothing.
    let after = shown(&clone);
    assert_refused(&mut original, &own, Refusal::WrongQueue);
    assert_eq!((shown(&original), shown(&clone)), (before.0, after));
    original.end(&held_set).expect("the set is open");
    let before = (shown(&original), shown(&clone));
    assert_refused(&mut clone, &held_set, Refusal::WrongQueue);
    assert_eq!((shown(&original), shown(&clone)), before);
}

#[test]
fn its_mark_and_a_waiting_version_decide_what_becomes_of_a_held_version() {
    use ShedReason::{Nacked, Superseded};
    let superseded = Some((Superseded, None));
    let nacked = Some((Nacked, Some("bad")));
    // The mark, whether newer versions wait, why the held version is shed, and what is stored
    // after the end, in order. A version is its key and its payload.
    let cases = [
        (
            Mark::Unsettled,
            false,
            None,
            &[("a", 0), ("b", 1), ("c", 3)][..],
        ),
        (
            Mark::Unsettled,
            true,
            superseded,
            &[("a", 4), ("b", 1), ("c", 3)],
        ),
        (Mark::Acked, false, None, &[("b", 1), ("c", 3)]),
        (Mark::Acked, true, None, &[("b", 1), ("a", 4), ("c", 3)]),
        (Mark::Nacked, false, nacked, &[("b", 1), ("c", 3)]),
        (Mark::Nacked, true, nacked, &[("b", 1), ("a", 4), ("c", 3)]),
    ];
    for (mark, newer, reason, stored) in cases {
        let mut queue = Queue::new();
        publish(&mut queue, &[("a", 1, 0)]);
        let held_set = pull(&mut queue).expect("a held set");
        match mark {
            Mark::Acked => queue.ack(&held_set, "a").expect("a is held"),
            Mark::Nacked => queue.nack(&held_set, "a", Some("bad")).expect("a is held"),
            _ => {}
        }
        // The newer versions arrive after the mark, and the first one's arrival is their position.
        let mut versions = vec![("b", 1, 1), ("a", 2, 2), ("c", 1, 3), ("a", 3, 4)];
        versions.retain(|(key, ..)| newer || *key != "a");
        let replaced = if newer { vec![2] } else { vec![] };
        assert_eq!(publish(&mut queue, &versions), replaced);

        let shed = queue.end(&held_set).expect("the set is open");
        let shed: Vec<_> = shed
            .into_iter()
            .map(|shed| (shed.key, shed.rank, shed.payload, (shed.reason, shed.note)))
            .collect();
        let expected = reason.map(|reason| ("a".to_owned(), 1, 0, reason));
        assert_eq!(shed, Vec::from_iter(expected), "{mark:?}, newer: {newer}");
        pull(&mut queue).expect("a held set");
        let held = queue.held_records();
        let held = held.iter().map(|view| (view.key.as_str(), view.payload));
        let held: Vec<_> = held.collect();
        assert_eq!(held, stored, "{mark:?}, newer: {newer}");
    }
}

#[test]
fn versions_are_shed_by_position_and_then_by_key_whatever_the_reason() {
    use ShedReason::{Nacked, Superseded};
    let mut queue = Queue::new();
    let records = [
        ("d", 1, 5),
        ("a", 1, 5),
        ("A", 1, 5),
        ("c", 1, -1),
        ("b", 1, 7),
        ("f", 1, 6),
        ("e", 1, 0),
    ];
    publish(&mut queue, &records);
    let held_set = pull(&mut queue).expect("a held set");
    assert_eq!(queue.nack(&held_set, "e", None), Ok(()));
    assert_eq!(queue.nack(&held_set, "d", Some("bad")), Ok(()));
    assert_eq!(queue.nack(&held_set, "A", None), Ok(()));
    assert_eq!(queue.ack(&held_set, "f"), Ok(()));
    // Nothing waits behind "e" or "A". The arrivals of the newer versions do not count.
    let newer = [
        ("b", 2, 8),
        ("a", 2, 9),
        ("d", 2, -9),
        ("c", 2, 10),
        ("f", 2, -8),
    ];
    publish(&mut queue, &newer);
    let shed = queue.end(&held_set).expect("the set is open");
    let shed: Vec<_> = shed
        .iter()
        .map(|shed| (shed.key.as_str(), shed.payload, shed.reason, shed.note))
        .collect();
    assert_eq!(
        shed,
        [
            ("c", -1, Superseded, None),
            ("e", 0, Nacked, None),
            ("A", 5, Nacked, None),
            ("a", 5, Superseded, None),
            ("d", 5, Nacked, Some("bad")),
            ("b", 7, Superseded, None),
        ]
    );
}

#[test]
fn a_consumed_payload_that_panics_when_dropped_leaves_the_queue_right() {
    #[derive(Debug)]
    struct Payload {
        panics: bool,
        alive: Rc<()>,
    }
    impl Clone for Payload {
        fn clone(&self) -> Self {
            Self {
                panics: false,
                alive: Rc::clone(&self.alive),
            }
        }
    }
    impl Drop for Payload {
        fn drop(&mut self) {
            assert!(!self.panics, "this payload cannot be dropped");
        }
    }
    // Nothing waits behind "left", so its key leaves.
    for panicking in ["acked", "left"] {
        let count = Rc::new(());
        let mut queue: RecordQueue<Payload> = RecordQueue::new();
        let publish = |queue: &mut RecordQueue<Payload>, key: &str, rank, panics| {
            let alive = Rc::clone(&count);
            let result = queue.publish(key.to_owned(), rank, rank, Payload { panics, alive });
            result.expect("a higher rank");
        };
        for key in ["acked", "left", "nacked", "superseded", "unsettled"] {
            publish(&mut queue, key, 1, key == panicking);
        }
        queue.pull(None).expect("no held set is open");
        let held_set = queue.open_held_set().expect("a held set");
        queue.ack(&held_set, "acked").expect("it is held");
        queue.ack(&held_set, "left").expect("it is held");
        queue.nack(&held_set, "nacked", None).expect("it is held");
        publish(&mut queue, "acked", 2, false);
        publish(&mut queue, "superseded", 2, false);
        catch_unwind(AssertUnwindSafe(|| queue.end(&held_set))).expect_err("the drop panics");
        assert_eq!(queue.open_held_set(), None);
        assert!(queue.held_records().is_empty());
        // "left" and "nacked".
        assert_eq!(queue.remembered_key_count(), 2);
        // `count` and the three payloads that are queued. The shed ones are not leaked.
        assert_eq!(Rc::strong_count(&count), 4);
        queue.pull(None).expect("the held set has ended");
        let held = queue.held_records();
        let held = held.iter().map(|view| (view.key.as_str(), view.rank));
        assert!(held.eq([("superseded", 2), ("unsettled", 1), ("acked", 2)]));
    }
}

#[test]
fn records_from_two_pulls_are_shown_and_shed_by_position() {
    let mut queue = Queue::new();
    publish(&mut queue, &[("a", 1, 5)]);
    let held_set = pull(&mut queue).expect("a held set");
    publish(&mut queue, &[("b", 1, -1)]);
    drop(queue.pull_more(&held_set, None).expect("the set is open"));
    publish(&mut queue, &[("a", 2, 6), ("b", 2, 7)]);
    let held = queue.held_records();
    assert!(held.iter().map(|view| view.key.as_str()).eq(["b", "a"]));
    let shed = queue.end(&held_set).expect("the set is open");
    assert!(shed.iter().map(|shed| shed.key.as_str()).eq(["b", "a"]));
}
