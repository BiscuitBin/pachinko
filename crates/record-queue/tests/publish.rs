//! Publishing and inspecting a record queue through its public interface.
#![expect(
    clippy::tests_outside_test_module,
    reason = "an integration test file is its own test module"
)]

use proptest::prelude::*;
use proptest::test_runner::RngSeed;
use record_queue::{PublishOutcome, PublishResult, RecordQueue, Refusal, ShedReason};

const KEYS: [&str; 4] = ["", "a", "\u{e9}", "e\u{301}"];

type Shed = (String, i64, usize, ShedReason, Option<()>);
type Answer = Result<(PublishOutcome, Option<Shed>), Refusal>;

fn answer(result: Result<PublishResult<usize>, Refusal>) -> Answer {
    let result = result?;
    let shed = result.shed;
    let shed = shed.map(|shed| (shed.key, shed.rank, shed.payload, shed.reason, shed.note));
    Ok((result.outcome, shed))
}

/// A record as the specification describes it.
struct Record {
    key: &'static str,
    rank: i64,
    payload: usize,
}

/// Publishes each `(key, rank, arrival)` with its index as the payload. Checks each answer and
/// the queue after it against the publish rules, and returns the rules that fired.
fn run(steps: &[(&'static str, i64, i64)]) -> Vec<&'static str> {
    let mut queue: RecordQueue<usize> = RecordQueue::new();
    let mut records: Vec<Record> = Vec::new();
    let mut fired = Vec::new();
    for (payload, &(key, rank, arrival)) in steps.iter().enumerate() {
        let actual = answer(queue.publish(key.to_owned(), rank, arrival, payload));
        let record = records.iter_mut().find(|record| record.key == key);
        // Each rule's `requires` clauses. Every stored record is queued in these tests.
        let stored = record.as_ref().map(|record| record.rank);
        let holds = [
            ("PublishNewKey", stored.is_none()),
            ("Supersede", stored.is_some_and(|stored| rank > stored)),
            (
                "DropStalePublish",
                stored.is_some_and(|stored| rank < stored),
            ),
            (
                "RefusePublishEqualRank",
                stored.is_some_and(|stored| rank == stored),
            ),
        ];
        let enabled: Vec<_> = holds.iter().filter(|(_, holds)| *holds).collect();
        assert_eq!(enabled.len(), 1, "one rule fires, not {enabled:?}");
        let rule = enabled[0].0;
        // The same rule's `ensures` clauses.
        let shed = |rank, payload, reason| Some((key.to_owned(), rank, payload, reason, None));
        let expected = match (rule, record) {
            ("Supersede", Some(record)) => {
                let shed = shed(record.rank, record.payload, ShedReason::Superseded);
                (record.rank, record.payload) = (rank, payload);
                Ok((PublishOutcome::Superseded, shed))
            }
            ("DropStalePublish", _) => Ok((
                PublishOutcome::Stale,
                shed(rank, payload, ShedReason::Stale),
            )),
            ("RefusePublishEqualRank", _) => Err(Refusal::EqualRank),
            _ => {
                records.push(Record { key, rank, payload });
                Ok((PublishOutcome::NewKey, None))
            }
        };
        assert_eq!(actual, expected, "step {payload}");
        assert_matches_model(&queue, &records);
        fired.push(rule);
    }
    fired
}

fn assert_matches_model(queue: &RecordQueue<usize>, records: &[Record]) {
    assert_eq!(queue.len(), records.len());
    assert_eq!(queue.is_empty(), records.is_empty());
    let mut keys: Vec<_> = queue.keys().collect();
    let mut expected_keys: Vec<_> = records.iter().map(|record| record.key).collect();
    keys.sort_unstable();
    expected_keys.sort_unstable();
    assert_eq!(keys, expected_keys);
    let mut payloads: Vec<_> = queue.payloads().copied().collect();
    let mut expected_payloads: Vec<_> = records.iter().map(|record| record.payload).collect();
    payloads.sort_unstable();
    expected_payloads.sort_unstable();
    assert_eq!(payloads, expected_payloads);
    for key in ["never published", "k1"].iter().chain(&KEYS) {
        let expected = records.iter().any(|record| record.key == *key);
        assert_eq!(queue.contains_key(key), expected, "{key:?}");
    }
    for record in records {
        // The highest rank sheds any lower stored version, and is refused by an equal one.
        let key = record.key.to_owned();
        let probe = answer(queue.clone().publish(key.clone(), i64::MAX, 0, 0));
        let shed = (
            key,
            record.rank,
            record.payload,
            ShedReason::Superseded,
            None,
        );
        let expected = if record.rank == i64::MAX {
            Err(Refusal::EqualRank)
        } else {
            Ok((PublishOutcome::Superseded, Some(shed)))
        };
        assert_eq!(probe, expected);
    }
}

#[test]
fn a_new_queue_is_empty() {
    assert_matches_model(&RecordQueue::new(), &[]);
    assert_matches_model(&RecordQueue::default(), &[]);
}

#[test]
fn each_answer_carries_the_version_it_sheds() {
    let mut queue = RecordQueue::new();
    let mut publish = |rank, payload| answer(queue.publish("k1".to_owned(), rank, 0, payload));
    let shed = |rank, payload, reason| Some(("k1".to_owned(), rank, payload, reason, None));
    assert_eq!(publish(1, 10), Ok((PublishOutcome::NewKey, None)));
    assert_eq!(
        publish(3, 30),
        Ok((
            PublishOutcome::Superseded,
            shed(1, 10, ShedReason::Superseded)
        ))
    );
    assert_eq!(
        publish(2, 20),
        Ok((PublishOutcome::Stale, shed(2, 20, ShedReason::Stale)))
    );
    assert_eq!(publish(3, 31), Err(Refusal::EqualRank));
}

#[test]
fn ranks_compare_as_signed_64_bit_integers() {
    let ranks = [i64::MIN, -1, 0, i64::MAX, i64::MAX, 0, -1, i64::MIN];
    let [new, higher, equal, lower] = [
        "PublishNewKey",
        "Supersede",
        "RefusePublishEqualRank",
        "DropStalePublish",
    ];
    assert_eq!(
        run(&ranks.map(|rank| ("k1", rank, 0))),
        [new, higher, higher, higher, equal, lower, lower, lower]
    );
}

#[test]
fn keys_that_look_alike_or_are_empty_have_their_own_records() {
    let steps = ["", "\u{e9}", "e\u{301}"].map(|key| (key, 1, 0));
    assert_eq!(run(&steps), ["PublishNewKey"; 3]);
}

proptest! {
    #![proptest_config(ProptestConfig {
        cases: 256,
        failure_persistence: None,
        rng_seed: RngSeed::Fixed(93),
        ..ProptestConfig::default()
    })]

    #[test]
    fn any_sequence_follows_the_publish_rules(
        steps in prop::collection::vec(
            (
                prop::sample::select(&KEYS),
                prop::sample::select(vec![i64::MIN, -1, 0, 1, i64::MAX]),
                any::<i64>(),
            ),
            0..32,
        )
    ) {
        run(&steps);
    }
}
