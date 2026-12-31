//! Ending a held set, what becomes of its unsettled records, and which held sets are refused.
#![expect(
    clippy::tests_outside_test_module,
    reason = "an integration test file is its own test module"
)]

use record_queue::{HeldSet, HeldView, RecordQueue, Refusal, ShedReason};

/// Publishes each `(key, rank, arrival)`. A version's payload is its arrival.
fn publish(queue: &mut RecordQueue<i64>, versions: &[(&str, i64, i64)]) {
    for &(key, rank, arrival) in versions {
        let result = queue.publish(key.to_owned(), rank, arrival, arrival);
        assert!(result.is_ok(), "{key:?} at {rank}");
    }
}

/// Pulls every queued record.
fn pull(queue: &mut RecordQueue<i64>) -> Option<HeldSet> {
    assert!(queue.pull(None).is_ok(), "no held set is open");
    queue.open_held_set()
}

/// What a queue shows: its open held set, its held records and every payload it stores.
fn shown(queue: &RecordQueue<i64>) -> (Option<HeldSet>, Vec<HeldView<i64>>, Vec<i64>) {
    let payloads = queue.payloads().copied().collect();
    (queue.open_held_set(), queue.held_records(), payloads)
}

/// Checks that each call that takes a held set refuses this one.
fn assert_refused(queue: &mut RecordQueue<i64>, held_set: &HeldSet, refusal: Refusal) {
    assert_eq!(queue.end(held_set), Err(refusal));
    assert_eq!(queue.pull_more(held_set, None), Err(refusal));
}

#[test]
fn an_ended_held_set_is_refused_and_a_later_one_stays_open() {
    let mut queue = RecordQueue::new();
    publish(&mut queue, &[("a", 1, 0)]);
    let ended = pull(&mut queue).expect("a held set");
    queue.end(&ended).expect("the set is open");
    assert_refused(&mut queue, &ended, Refusal::HeldSetEnded);
    assert_eq!(shown(&queue), (None, vec![], vec![0]));

    let later = pull(&mut queue).expect("a held set");
    publish(&mut queue, &[("a", 2, 1), ("b", 1, 2)]);
    let before = shown(&queue);
    assert_refused(&mut queue, &ended, Refusal::HeldSetEnded);
    assert_eq!(shown(&queue), before);
    assert_eq!(queue.end(&later).expect("the set is open").len(), 1);
}

#[test]
fn a_held_set_of_another_queue_is_refused_before_whether_it_ended() {
    let mut original = RecordQueue::new();
    publish(&mut original, &[("a", 1, 0)]);
    let held_set = pull(&mut original).expect("a held set");
    publish(&mut original, &[("a", 2, 1), ("b", 1, 2)]);

    // A clone's open set has the same generation as the original's.
    let mut clone = original.clone();
    let before = (shown(&original), shown(&clone));
    assert_refused(&mut clone, &held_set, Refusal::WrongQueue);
    assert_eq!((shown(&original), shown(&clone)), before);

    let own = clone.open_held_set().expect("the clone's set is open");
    assert_eq!(clone.end(&own).expect("the set is open").len(), 1);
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
fn an_unsettled_held_version_is_shed_and_the_newer_one_takes_its_old_position() {
    let mut queue = RecordQueue::new();
    publish(&mut queue, &[("b", 1, 0)]);
    let held_set = pull(&mut queue).expect("a held set");
    publish(&mut queue, &[("a", 1, 1), ("b", 2, 2), ("b", 3, 3)]);
    let shed = queue.end(&held_set).expect("the set is open");
    assert_eq!(shed.len(), 1);
    let shed = &shed[0];
    assert_eq!((shed.key.as_str(), shed.rank, shed.payload), ("b", 1, 0));
    assert_eq!((shed.reason, shed.note), (ShedReason::Superseded, None));
    pull(&mut queue).expect("a held set");
    let held = queue.held_records();
    let held: Vec<_> = held
        .iter()
        .map(|view| (view.key.as_str(), view.rank, view.payload))
        .collect();
    assert_eq!(held, [("b", 3, 3), ("a", 1, 1)]);
}

#[test]
fn versions_are_shed_by_position_and_then_by_key() {
    let mut queue = RecordQueue::new();
    let records = [
        ("d", 1, 5),
        ("a", 1, 5),
        ("c", 1, -1),
        ("b", 1, 7),
        ("e", 1, 0),
    ];
    publish(&mut queue, &records);
    let held_set = pull(&mut queue).expect("a held set");
    // Nothing waits behind "e". The arrivals of the newer versions do not count.
    let newer = [("b", 2, 8), ("a", 2, 9), ("d", 2, -9), ("c", 2, 10)];
    publish(&mut queue, &newer);
    let shed = queue.end(&held_set).expect("the set is open");
    let shed: Vec<_> = shed
        .iter()
        .map(|shed| (shed.key.as_str(), shed.rank))
        .collect();
    assert_eq!(shed, [("c", 1), ("a", 1), ("d", 1), ("b", 1)]);
}

#[test]
fn records_from_two_pulls_are_shown_and_shed_by_position() {
    let mut queue = RecordQueue::new();
    publish(&mut queue, &[("a", 1, 5)]);
    let held_set = pull(&mut queue).expect("a held set");
    publish(&mut queue, &[("b", 1, -1)]);
    let more = queue.pull_more(&held_set, None).expect("the set is open");
    assert_eq!(more.len(), 1);
    publish(&mut queue, &[("a", 2, 6), ("b", 2, 7)]);
    let held = queue.held_records();
    assert!(held.iter().map(|view| view.key.as_str()).eq(["b", "a"]));
    let shed = queue.end(&held_set).expect("the set is open");
    assert!(shed.iter().map(|shed| shed.key.as_str()).eq(["b", "a"]));
}
