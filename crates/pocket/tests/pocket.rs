//! The calls of a pocket: what each answers, where the pocket stands afterwards, and what is refused.
#![expect(
    clippy::tests_outside_test_module,
    reason = "an integration test file is its own test module"
)]

use pocket::{
    HeldView, Mark, NewRecord, Place, PocketCreated, PocketFate, PublishOutcome, RankMemoryKind,
    Refusal, ShedReason,
};

type Payload = &'static str;
type Pocket = pocket::Pocket<Payload, &'static str>;

fn record(key: &str, rank: i64, payload: Payload) -> NewRecord<Payload> {
    NewRecord::new(key.to_owned(), rank, payload)
}

/// Creates a pocket at `next_number` with the record `key` at rank 1.
fn create(next_number: i64, key: &str) -> Result<PocketCreated<Payload, &'static str>, Refusal> {
    Pocket::create(
        "pocket".to_owned(),
        next_number,
        record(key, 1, "first"),
        None,
    )
}

/// The key and the payload of each record that a pull handed out.
fn handed_out(records: &[HeldView<Payload>]) -> Vec<(&str, Payload)> {
    let fields = records.iter().map(|view| (view.key.as_str(), view.payload));
    fields.collect()
}

#[derive(Debug, PartialEq, Eq)]
enum State {
    Queued,
    Held,
    Idle,
    Parked,
}

/// The one state that a pocket is in, with its position.
fn state(pocket: &Pocket) -> (State, Option<i64>) {
    let states = [
        (State::Queued, pocket.is_queued()),
        (State::Held, pocket.is_held()),
        (State::Idle, pocket.is_idle()),
        (State::Parked, pocket.is_parked()),
    ];
    let mut states = states.into_iter().filter(|(_, is)| *is);
    let state = states.next().map(|(state, _)| state);
    assert!(states.next().is_none(), "a pocket is in one state");
    assert!(state.is_some(), "a pocket is in a state");
    (state.unwrap_or(State::Idle), pocket.position())
}

/// Everything that a pocket shows.
fn shown(pocket: &Pocket) -> impl PartialEq + std::fmt::Debug + use<> {
    let payloads: Vec<_> = pocket.payloads().copied().collect();
    let notes: Vec<_> = pocket.notes().copied().collect();
    let remembered = pocket.remembered_key_count();
    (
        state(pocket),
        payloads,
        notes,
        pocket.held_records(),
        remembered,
    )
}

/// A pocket with the record "k" at rank 1, out of line: idle, parked without a record, or parked
/// with one. The numbers below 2 are used.
fn out_of_line(place: Place, acked: bool) -> Result<Pocket, Refusal> {
    let mut pocket = create(0, "k")?.pocket;
    pocket.pull(1)?;
    if acked {
        pocket.ack("k")?;
    }
    pocket.end_hold(place)?;
    Ok(pocket)
}

#[test]
fn a_new_pocket_stands_at_the_number_offered() -> Result<(), Refusal> {
    let created = create(7, "k")?;
    assert_eq!(created.used, 2);
    let pocket = created.pocket;
    assert_eq!((pocket.key(), pocket.position()), ("pocket", Some(7)));
    assert_eq!((pocket.len(), pocket.is_empty()), (1, false));
    assert!(pocket.contains_key("k") && !pocket.contains_key("pocket"));
    Ok(())
}

#[test]
fn a_create_needs_the_number_after_the_one_offered() -> Result<(), Refusal> {
    let last = create(i64::MAX, "k").err();
    assert_eq!(last, Some(Refusal::NumberOutOfRange));
    let before_last = create(i64::MAX - 1, "k")?.pocket;
    assert_eq!(before_last.position(), Some(i64::MAX - 1));
    Ok(())
}

#[test]
fn a_publish_in_line_uses_a_number_only_for_a_new_place() -> Result<(), Refusal> {
    let mut pocket = create(0, "k")?.pocket;
    let higher = pocket.publish(record("k", 3, "higher"), 2)?;
    assert_eq!(
        (higher.outcome, higher.used),
        (PublishOutcome::Superseded, 0)
    );
    assert_eq!(higher.shed.map(|shed| shed.payload), Some("first"));
    let lower = pocket.publish(record("k", 2, "lower"), 2)?;
    assert_eq!((lower.outcome, lower.used), (PublishOutcome::Stale, 0));
    assert_eq!(lower.shed.map(|shed| shed.payload), Some("lower"));
    let equal = pocket.publish(record("k", 3, "equal"), 2);
    assert_eq!(equal, Err(Refusal::EqualRank));
    let other = pocket.publish(record("other", 1, "other"), 2)?;
    assert_eq!((other.outcome, other.used), (PublishOutcome::NewKey, 1));
    assert_eq!(other.shed, None);
    assert_eq!((pocket.position(), pocket.len()), (Some(0), 2));
    Ok(())
}

#[test]
fn a_record_in_line_can_take_the_last_number() -> Result<(), Refusal> {
    for limit in [0, 1] {
        let mut pocket = create(0, "k")?.pocket;
        pocket.pull(limit)?;
        assert_eq!(pocket.is_held(), limit == 1);
        assert_eq!(pocket.publish(record("other", 1, "x"), i64::MAX)?.used, 1);
    }
    Ok(())
}

#[test]
fn a_record_takes_the_number_that_the_specification_gives_it() -> Result<(), Refusal> {
    // Used numbers are offered on purpose, because rising ones cannot show an error of one. At the
    // number 1, each record goes around "m" by its key only if "m" took 1 too.
    let mut pocket = create(0, "m")?.pocket;
    pocket.publish(record("z", 1, "after"), 1)?;
    pocket.publish(record("a", 1, "before"), 1)?;
    let order = [("a", "before"), ("m", "first"), ("z", "after")];
    assert_eq!(handed_out(&pocket.pull(3)?), order);
    Ok(())
}

#[test]
fn the_first_record_handed_out_opens_the_hold() -> Result<(), Refusal> {
    let mut pocket = create(0, "b")?.pocket;
    pocket.publish(record("a", 1, "second"), 2)?;
    for limit in [0, -1, i64::MIN] {
        assert_eq!(pocket.pull(limit)?, []);
        assert!(pocket.is_queued() && !pocket.is_held());
    }
    assert_eq!(handed_out(&pocket.pull(1)?), [("b", "first")]);
    assert!(pocket.is_held() && !pocket.is_queued());
    assert_eq!(pocket.pull(0)?, []);
    assert!(pocket.is_held());
    // A later pull returns only what it adds.
    assert_eq!(handed_out(&pocket.pull(i64::MAX)?), [("a", "second")]);
    assert_eq!(pocket.pull(1)?, []);
    let held = [("b", "first"), ("a", "second")];
    assert_eq!(handed_out(&pocket.held_records()), held);
    assert_eq!(pocket.position(), Some(0));
    Ok(())
}

#[test]
fn the_first_version_to_wait_behind_a_held_one_uses_a_number() -> Result<(), Refusal> {
    let mut pocket = create(0, "k")?.pocket;
    pocket.pull(1)?;
    let first = pocket.publish(record("k", 2, "waits"), 2)?;
    assert_eq!((first.outcome, first.used), (PublishOutcome::Superseded, 1));
    assert_eq!(first.shed, None);
    let second = pocket.publish(record("k", 3, "replaces it"), 3)?;
    assert_eq!(
        (second.outcome, second.used),
        (PublishOutcome::Superseded, 0)
    );
    assert_eq!(second.shed.map(|shed| shed.payload), Some("waits"));
    assert_eq!(handed_out(&pocket.held_records()), [("k", "first")]);
    assert_eq!(pocket.position(), Some(0));
    Ok(())
}

#[test]
fn a_mark_needs_an_open_hold_then_the_record_then_no_other_mark() -> Result<(), Refusal> {
    let mut pocket = create(0, "acked")?.pocket;
    pocket.publish(record("nacked", 1, "x"), 2)?;
    pocket.publish(record("queued", 1, "x"), 3)?;
    for key in ["acked", "nobody"] {
        assert_eq!(pocket.ack(key), Err(Refusal::NotHeld));
        assert_eq!(pocket.nack(key, None), Err(Refusal::NotHeld));
    }
    pocket.pull(2)?;
    for key in ["queued", "nobody"] {
        assert_eq!(pocket.ack(key), Err(Refusal::RecordNotHeld));
        assert_eq!(pocket.nack(key, None), Err(Refusal::RecordNotHeld));
    }
    // A repeat changes nothing, so the first note stands.
    for note in ["note", "another"] {
        pocket.ack("acked")?;
        pocket.nack("nacked", Some(note))?;
    }
    assert_eq!(pocket.ack("nacked"), Err(Refusal::MarkConflict));
    assert_eq!(pocket.nack("acked", None), Err(Refusal::MarkConflict));
    let marks: Vec<_> = pocket.held_records().iter().map(|view| view.mark).collect();
    assert_eq!(marks, [Mark::Acked, Mark::Nacked]);
    assert!(pocket.notes().eq(&["note"]));
    Ok(())
}

#[test]
fn the_end_of_a_hold_places_the_pocket() -> Result<(), Refusal> {
    use PocketFate as Fate;
    for (place, records_left, fate, expected) in [
        (Place::Keep, true, Fate::Queued, (State::Queued, Some(0))),
        (Place::Move(5), true, Fate::Queued, (State::Queued, Some(5))),
        (Place::Keep, false, Fate::Idle, (State::Idle, None)),
        (Place::Move(5), false, Fate::Idle, (State::Idle, None)),
        (Place::Park, true, Fate::Parked, (State::Parked, None)),
        (Place::Park, false, Fate::Parked, (State::Parked, None)),
    ] {
        let mut pocket = create(0, "k")?.pocket;
        assert_eq!(state(&pocket), (State::Queued, Some(0)));
        pocket.pull(1)?;
        assert_eq!(state(&pocket), (State::Held, Some(0)));
        if !records_left {
            pocket.ack("k")?;
        }
        let ended = pocket.end_hold(place)?;
        assert_eq!((ended.fate, ended.shed), (fate, vec![]), "{place:?}");
        assert_eq!(state(&pocket), expected, "{place:?}");
        assert_eq!(pocket.contains_key("k"), records_left, "{place:?}");
    }
    Ok(())
}

#[test]
fn a_marked_record_with_a_newer_version_is_a_record_left() -> Result<(), Refusal> {
    let mut pocket = create(0, "k")?.pocket;
    pocket.pull(1)?;
    pocket.ack("k")?;
    pocket.publish(record("k", 2, "newer"), 2)?;
    assert_eq!(pocket.end_hold(Place::Keep)?.fate, PocketFate::Queued);
    assert_eq!(state(&pocket), (State::Queued, Some(0)));
    assert_eq!(handed_out(&pocket.pull(1)?), [("k", "newer")]);
    Ok(())
}

#[test]
fn the_end_of_a_hold_sheds_oldest_first() -> Result<(), Refusal> {
    let mut pocket = create(0, "c")?.pocket;
    pocket.publish(record("b", 1, "b1"), 2)?;
    pocket.publish(record("a", 1, "a1"), 3)?;
    pocket.pull(3)?;
    pocket.nack("a", Some("bad"))?;
    pocket.publish(record("b", 2, "b2"), 4)?;
    pocket.nack("c", None)?;
    let shed = pocket.end_hold(Place::Keep)?.shed;
    let shed = shed
        .into_iter()
        .map(|shed| (shed.payload, shed.reason, shed.note));
    assert!(shed.eq([
        ("first", ShedReason::Nacked, None),
        ("b1", ShedReason::Superseded, None),
        ("a1", ShedReason::Nacked, Some("bad")),
    ]));
    Ok(())
}

#[test]
fn a_call_that_does_not_fit_the_state_is_refused_and_changes_nothing() -> Result<(), Refusal> {
    let queued = create(0, "k")?.pocket;
    let pockets = [
        (queued, None),
        (
            out_of_line(Place::Keep, true)?,
            Some(Refusal::PocketNotClaimable),
        ),
        (
            out_of_line(Place::Park, true)?,
            Some(Refusal::PocketNotClaimable),
        ),
        (
            out_of_line(Place::Park, false)?,
            Some(Refusal::PocketNotClaimable),
        ),
    ];
    for (mut pocket, pull_refusal) in pockets {
        let before = shown(&pocket);
        for limit in [0, 1] {
            if let Some(refusal) = pull_refusal {
                assert_eq!(pocket.pull(limit), Err(refusal));
            }
        }
        assert_eq!(pocket.ack("k"), Err(Refusal::NotHeld));
        assert_eq!(pocket.nack("k", Some("x")), Err(Refusal::NotHeld));
        for place in [Place::Keep, Place::Move(9), Place::Park] {
            assert_eq!(pocket.end_hold(place), Err(Refusal::NotHeld));
        }
        assert_eq!(shown(&pocket), before);
    }
    Ok(())
}

#[test]
fn a_pocket_remembers_the_rank_of_every_key_by_default() -> Result<(), Refusal> {
    for rank_memory in [None, Some(RankMemoryKind::EveryKey)] {
        let first = record("k", 1, "first");
        let mut pocket = Pocket::create("pocket".to_owned(), 0, first, rank_memory)?.pocket;
        pocket.pull(1)?;
        pocket.ack("k")?;
        assert_eq!(pocket.remembered_key_count(), 0);
        pocket.end_hold(Place::Keep)?;
        assert_eq!(pocket.remembered_key_count(), 1);
    }
    Ok(())
}

#[test]
fn a_new_record_revives_a_pocket_at_the_number_after_its_own() -> Result<(), Refusal> {
    for (place, acked) in [
        (Place::Keep, true),
        (Place::Park, true),
        (Place::Park, false),
    ] {
        let mut pocket = out_of_line(place, acked)?;
        let published = pocket.publish(record("new", 1, "x"), 2)?;
        assert_eq!(published.outcome, PublishOutcome::NewKey);
        assert_eq!((published.revived, published.used), (true, 2));
        assert_eq!(state(&pocket), (State::Queued, Some(3)));
        // As in the test of the first record: these two go around "new" only if it took 2.
        pocket.publish(record("z", 1, "x"), 2)?;
        pocket.publish(record("a", 1, "x"), 2)?;
        let records = pocket.pull(4)?;
        let keys: Vec<_> = records.iter().map(|view| view.key.as_str()).collect();
        assert!(keys.ends_with(&["a", "new", "z"]), "{keys:?}");
    }
    Ok(())
}

/// A parked pocket with "k1" at 4 and "k2" at 5. The next number is 6.
fn parked_with_two() -> Result<Pocket, Refusal> {
    let mut pocket = create(3, "k1")?.pocket;
    pocket.publish(record("k2", 1, "second"), 5)?;
    pocket.pull(1)?;
    pocket.end_hold(Place::Park)?;
    assert_eq!((state(&pocket), pocket.len()), ((State::Parked, None), 2));
    Ok(pocket)
}

#[test]
fn a_new_record_joins_those_that_wait_in_a_parked_pocket() -> Result<(), Refusal> {
    let mut pocket = parked_with_two()?;
    let published = pocket.publish(record("k3", 1, "third"), 6)?;
    assert_eq!((published.revived, published.used), (true, 2));
    assert_eq!(state(&pocket), (State::Queued, Some(7)));
    let records = [("k1", "first"), ("k2", "second"), ("k3", "third")];
    assert_eq!(handed_out(&pocket.pull(3)?), records);
    Ok(())
}

#[test]
fn a_record_superseded_in_a_parked_pocket_keeps_its_place() -> Result<(), Refusal> {
    let mut pocket = parked_with_two()?;
    let published = pocket.publish(record("k1", 2, "newer"), 6)?;
    assert_eq!(published.outcome, PublishOutcome::Superseded);
    assert_eq!(published.shed.map(|shed| shed.payload), Some("first"));
    assert_eq!((published.revived, published.used), (true, 1));
    assert_eq!(state(&pocket), (State::Queued, Some(6)));
    let records = [("k1", "newer"), ("k2", "second")];
    assert_eq!(handed_out(&pocket.pull(2)?), records);
    Ok(())
}

#[test]
fn a_stale_or_refused_publish_revives_nothing() -> Result<(), Refusal> {
    for (place, acked) in [
        (Place::Keep, true),
        (Place::Park, true),
        (Place::Park, false),
    ] {
        let mut pocket = out_of_line(place, acked)?;
        let before = shown(&pocket);
        let stale = pocket.publish(record("k", 0, "x"), 2)?;
        assert_eq!(stale.outcome, PublishOutcome::Stale);
        assert_eq!((stale.revived, stale.used), (false, 0));
        let equal = pocket.publish(record("k", 1, "x"), 2);
        assert_eq!(equal, Err(Refusal::EqualRank));
        // The last number comes before the rank, whatever the record would need.
        for rank in [0, 1, 2] {
            let last = pocket.publish(record("k", rank, "x"), i64::MAX);
            assert_eq!(last, Err(Refusal::NumberOutOfRange));
        }
        assert_eq!(shown(&pocket), before);
        pocket.publish(record("new", 1, "x"), i64::MAX - 1)?;
        assert_eq!(state(&pocket), (State::Queued, Some(i64::MAX)));
    }
    Ok(())
}
