//! What a pocket looks like after the payload of an acked version panics at the end of a hold.
#![expect(
    clippy::tests_outside_test_module,
    reason = "an integration test file is its own test module"
)]

use std::panic::{AssertUnwindSafe, catch_unwind};

use pocket::{NewRecord, Place, Pocket, PublishOutcome, Refusal};

/// Panics on drop if it is the original. A pull hands out copies, which do not.
struct Payload {
    original: bool,
}

impl Clone for Payload {
    fn clone(&self) -> Self {
        Self { original: false }
    }
}

impl Drop for Payload {
    fn drop(&mut self) {
        assert!(!self.original, "the original was dropped");
    }
}

fn record(key: &str, rank: i64, original: bool) -> NewRecord<Payload> {
    NewRecord::new(key.to_owned(), rank, Payload { original })
}

/// A held pocket at 0 whose record "acked" is acked at rank 5. If `other`, it also holds "other".
fn about_to_panic(other: bool) -> Result<Pocket<Payload>, Refusal> {
    let acked = record("acked", 5, true);
    let mut pocket = Pocket::create("pocket".to_owned(), 0, acked, None)?.pocket;
    if other {
        pocket.publish(record("other", 1, false), 2)?;
    }
    pocket.pull(2)?;
    pocket.ack("acked")?;
    Ok(pocket)
}

#[test]
fn a_panicking_drop_costs_the_answer_and_nothing_else() -> Result<(), Refusal> {
    // The position, and whether the pocket is queued, held, idle and parked.
    for (place, other, expected) in [
        (Place::Keep, true, (Some(0), [true, false, false, false])),
        (Place::Move(9), true, (Some(9), [true, false, false, false])),
        (Place::Park, true, (None, [false, false, false, true])),
        (Place::Keep, false, (None, [false, false, true, false])),
        (Place::Move(9), false, (None, [false, false, true, false])),
        (Place::Park, false, (None, [false, false, false, true])),
    ] {
        let case = format!("{place:?}, another record: {other}");
        let mut pocket = about_to_panic(other)?;
        let ended = catch_unwind(AssertUnwindSafe(|| pocket.end_hold(place).is_ok()));
        let panic = ended.expect_err(&case);
        let message = panic.downcast_ref::<&str>();
        assert_eq!(message, Some(&"the original was dropped"), "{case}");
        let states = [
            pocket.is_queued(),
            pocket.is_held(),
            pocket.is_idle(),
            pocket.is_parked(),
        ];
        assert_eq!((pocket.position(), states), expected, "{case}");
        assert!(!pocket.contains_key("acked"), "{case}");
        assert_eq!(pocket.contains_key("other"), other, "{case}");
        // The pocket remembers that "acked" left at rank 5.
        assert_eq!(pocket.remembered_key_count(), 1, "{case}");
        let equal = pocket.publish(record("acked", 5, false), 10);
        assert_eq!(equal.err(), Some(Refusal::EqualRank), "{case}");
        let lower = pocket.publish(record("acked", 4, false), 10)?;
        assert_eq!(lower.outcome, PublishOutcome::Stale, "{case}");
    }
    Ok(())
}
