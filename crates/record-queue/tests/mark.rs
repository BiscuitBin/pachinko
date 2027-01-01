//! Marking held records with an ack or a nack.
#![expect(
    clippy::tests_outside_test_module,
    reason = "an integration test file is its own test module"
)]

use record_queue::{HeldSet, Mark, RecordQueue, Refusal};

type Queue = RecordQueue<i64, &'static str>;

/// A queue that holds "a" and "b", and stores "queued" without holding it.
fn holding() -> Option<(Queue, HeldSet)> {
    let mut queue = Queue::new();
    for (arrival, key) in (0..).zip(["a", "b", "queued"]) {
        let result = queue.publish(key.to_owned(), 1, arrival, arrival);
        assert!(result.is_ok(), "{key:?} is new");
    }
    assert!(queue.pull(Some(2)).is_ok(), "no held set is open");
    let held_set = queue.open_held_set()?;
    Some((queue, held_set))
}

/// The mark of each held record, by position, and every stored note.
fn marks(queue: &Queue) -> (Vec<Mark>, Vec<&'static str>) {
    let marks = queue.held_records().iter().map(|view| view.mark).collect();
    (marks, queue.notes().copied().collect())
}

#[test]
fn an_ack_stands() {
    let (mut queue, held_set) = holding().expect("a held set");
    let acked = (vec![Mark::Acked, Mark::Unsettled], vec![]);
    for _ in 0..2 {
        assert_eq!(queue.ack(&held_set, "a"), Ok(()));
        assert_eq!(marks(&queue), acked);
    }
    let nack = queue.nack(&held_set, "a", Some("late"));
    assert_eq!(nack, Err(Refusal::MarkConflict));
    assert_eq!(marks(&queue), acked);
}

#[test]
fn a_nack_stands_with_its_first_note_even_if_that_was_none() {
    for first in [Some("first"), None] {
        let (mut queue, held_set) = holding().expect("a held set");
        let nacked = (
            vec![Mark::Nacked, Mark::Unsettled],
            first.into_iter().collect(),
        );
        for note in [first, Some("second"), None] {
            assert_eq!(queue.nack(&held_set, "a", note), Ok(()));
            assert_eq!(marks(&queue), nacked);
        }
        assert_eq!(queue.ack(&held_set, "a"), Err(Refusal::MarkConflict));
        assert_eq!(marks(&queue), nacked);
    }
}

#[test]
fn a_key_that_is_not_held_cannot_be_marked() {
    let (mut queue, held_set) = holding().expect("a held set");
    for key in ["queued", "never published"] {
        assert_eq!(queue.ack(&held_set, key), Err(Refusal::RecordNotHeld));
        let nack = queue.nack(&held_set, key, Some("note"));
        assert_eq!(nack, Err(Refusal::RecordNotHeld));
        assert_eq!(marks(&queue), (vec![Mark::Unsettled; 2], vec![]));
    }
}
