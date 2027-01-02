//! A pocket checked against a model of its specification after every step.
//!
//! A record queue of its own stands for the rules that the specification imports, because that
//! crate checks them against a model. What the pocket adds is worked out here from its rules.
#![expect(
    clippy::tests_outside_test_module,
    reason = "an integration test file is its own test module"
)]

use std::collections::BTreeSet;

use pocket::{HeldView, Mark, NewRecord, Place, Pocket, PocketFate, PublishOutcome, Refusal};
use proptest::prelude::*;
use proptest::test_runner::RngSeed;
use record_queue::{PullOutcome, RecordQueue};

const KEYS: [&str; 3] = ["a", "b", "c"];

type Answer = Result<record_queue::PublishResult<usize, usize>, record_queue::Refusal>;

#[derive(Clone, Copy, Debug)]
enum Step {
    /// The key and the rank. The payload is the step's index, and the number the next free one.
    Publish(&'static str, i64),
    /// The same, but with the last number if the pocket is out of line. In line, the pocket would
    /// take it, and no number would be left for the steps that follow.
    PublishLast(&'static str, i64),
    Pull(i64),
    Ack(&'static str),
    /// Nacks a key, with the step's index as the note or with none.
    Nack(&'static str, bool),
    Keep,
    /// Moves to the next free number.
    Move,
    Park,
}

/// The one rule whose `requires` clauses all hold.
fn only_rule(rules: &[(&'static str, bool)]) -> &'static str {
    let enabled: Vec<_> = rules.iter().filter(|(_, holds)| *holds).collect();
    assert_eq!(enabled.len(), 1, "one rule fires, not {enabled:?}");
    enabled[0].0
}

const fn of_record_queue(refusal: record_queue::Refusal) -> Option<Refusal> {
    match refusal {
        record_queue::Refusal::EqualRank => Some(Refusal::EqualRank),
        record_queue::Refusal::RecordNotHeld => Some(Refusal::RecordNotHeld),
        record_queue::Refusal::MarkConflict => Some(Refusal::MarkConflict),
        _ => None,
    }
}

/// A pocket, and what the rules say it stores.
struct Model {
    pocket: Pocket<usize, usize>,
    record_queue: RecordQueue<usize, usize>,
    position: Option<i64>,
    parked: bool,
    /// The held keys with a newer version deferred behind them.
    deferred: BTreeSet<&'static str>,
    /// The counter of the board.
    next_number: i64,
}

impl Model {
    /// `CreatePocket`, at the number 0.
    fn new(key: &'static str, rank: i64, payload: usize) -> Result<Self, Refusal> {
        let record = NewRecord::new(key.to_owned(), rank, payload);
        let created = Pocket::create("pocket".to_owned(), 0, record, None)?;
        assert_eq!(created.used, 2);
        let mut record_queue = RecordQueue::new();
        let published = record_queue.publish(key.to_owned(), rank, 1, payload);
        assert!(published.is_ok());
        Ok(Self {
            pocket: created.pocket,
            record_queue,
            position: Some(0),
            parked: false,
            deferred: BTreeSet::new(),
            next_number: 2,
        })
    }

    fn is_held(&self) -> bool {
        self.record_queue.open_held_set().is_some()
    }

    fn is_queued(&self) -> bool {
        !self.parked && !self.is_held() && !self.record_queue.is_empty()
    }

    fn is_idle(&self) -> bool {
        !self.parked && self.record_queue.is_empty()
    }

    /// The rule that a publish fires, by what the record queue answers to it.
    fn publish_rule(&self, is_last: bool, answer: &Answer) -> &'static str {
        let in_line = self.position.is_some();
        let refused = answer.is_err();
        let stale = matches!(answer, Ok(answer) if answer.outcome == PublishOutcome::Stale);
        only_rule(&[
            (
                "PublishKeepsPlace",
                !refused && (in_line || (!is_last && stale)),
            ),
            (
                "PublishRevivesPocket",
                !in_line && !is_last && !refused && !stale,
            ),
            ("RefusePublishNumberOutOfRange", !in_line && is_last),
            (
                "PublishRefusedByRecordQueue",
                (in_line || !is_last) && refused,
            ),
        ])
    }

    /// Publishes, checks the answer, and returns the rule that fired.
    fn publish(
        &mut self,
        key: &'static str,
        rank: i64,
        last: bool,
        payload: usize,
    ) -> &'static str {
        let is_last = last && self.position.is_none();
        let number = if is_last { i64::MAX } else { self.next_number };
        let record = NewRecord::new(key.to_owned(), rank, payload);
        let actual = self.pocket.publish(record, number);
        let mut after = self.record_queue.clone();
        let answer = after.publish(key.to_owned(), rank, number, payload);
        let rule = self.publish_rule(is_last, &answer);
        let (Ok(answer), false) = (answer, is_last) else {
            let refusal = if is_last {
                Refusal::NumberOutOfRange
            } else {
                Refusal::EqualRank
            };
            assert_eq!(actual, Err(refusal));
            return rule;
        };
        // The table in the specification.
        let deferred = (answer.outcome, &answer.shed) == (PublishOutcome::Superseded, &None);
        let record_used = i64::from(answer.outcome == PublishOutcome::NewKey || deferred);
        let revived = rule == "PublishRevivesPocket";
        let used = record_used + i64::from(revived);
        let actual = actual.map(|it| (it.outcome, it.shed, it.revived, i64::from(it.used)));
        assert_eq!(actual, Ok((answer.outcome, answer.shed, revived, used)));
        self.record_queue = after;
        if deferred {
            self.deferred.insert(key);
        }
        if revived {
            self.position = Some(number + record_used);
            self.parked = false;
        }
        self.next_number += used;
        rule
    }

    /// Pulls, checks the answer, and returns the rule that fired.
    fn pull(&mut self, limit: i64) -> &'static str {
        let actual = self.pocket.pull(limit);
        let rule = only_rule(&[
            ("PullOpensHold", self.is_queued()),
            ("PullAddsToHold", self.is_held()),
            ("RefusePullNotClaimable", self.is_idle() || self.parked),
        ]);
        let expected = match (rule, self.record_queue.open_held_set()) {
            ("PullOpensHold", _) => Ok(pull_all(&mut self.record_queue, limit)),
            ("PullAddsToHold", Some(held_set)) => {
                let more = self.record_queue.pull_more(&held_set, Some(limit));
                Ok(more.unwrap_or_default())
            }
            _ => Err(Refusal::PocketNotClaimable),
        };
        assert_eq!(actual, expected);
        rule
    }

    /// Acks or nacks a key, checks the answer, and returns the rule that fired.
    fn mark(&mut self, key: &str, mark: Mark, note: Option<usize>) -> &'static str {
        let held_set = self.record_queue.open_held_set();
        let acks = mark == Mark::Acked;
        let actual = if acks {
            self.pocket.ack(key)
        } else {
            self.pocket.nack(key, note)
        };
        let rule = only_rule(&[
            ("AckHeldRecord", acks && self.is_held()),
            ("NackHeldRecord", !acks && self.is_held()),
            ("RefuseAckWithoutHold", acks && !self.is_held()),
            ("RefuseNackWithoutHold", !acks && !self.is_held()),
        ]);
        let expected = match held_set {
            None => Err(Some(Refusal::NotHeld)),
            Some(held_set) if acks => self
                .record_queue
                .ack(&held_set, key)
                .map_err(of_record_queue),
            Some(held_set) => {
                let answer = self.record_queue.nack(&held_set, key, note);
                answer.map_err(of_record_queue)
            }
        };
        assert_eq!(actual.map_err(Some), expected);
        rule
    }

    /// The rule that the end of a hold fires, judged before the hold ends.
    fn end_hold_rule(&self, place: Place) -> &'static str {
        let held = self.is_held();
        // `ending_records` in the specification.
        let held_records = self.record_queue.held_records();
        let ending = held_records.iter().filter(|record| {
            record.mark != Mark::Unsettled && !self.deferred.contains(record.key.as_str())
        });
        let records_left = self.record_queue.len() > ending.count();
        let keeps = place == Place::Keep;
        let parks = place == Place::Park;
        let moves = matches!(place, Place::Move(_));
        only_rule(&[
            ("EndHoldKeepsPlace", held && keeps && records_left),
            ("EndHoldMovesPocket", held && moves && records_left),
            (
                "EndHoldIdlesEmptyPocket",
                held && (keeps || moves) && !records_left,
            ),
            ("EndHoldParksPocket", held && parks),
            ("RefuseEndHoldWithoutHold", !held),
        ])
    }

    /// Ends the hold, checks the answer, and returns the rule that fired.
    fn end_hold(&mut self, place: Place) -> &'static str {
        let rule = self.end_hold_rule(place);
        let actual = self.pocket.end_hold(place);
        let Some(held_set) = self.record_queue.open_held_set() else {
            assert_eq!(actual, Err(Refusal::NotHeld));
            return rule;
        };
        let (fate, position) = match rule {
            "EndHoldKeepsPlace" => (PocketFate::Queued, self.position),
            "EndHoldMovesPocket" => (PocketFate::Queued, Some(self.next_number)),
            "EndHoldIdlesEmptyPocket" => (PocketFate::Idle, None),
            _ => (PocketFate::Parked, None),
        };
        let shed = self.record_queue.end(&held_set).unwrap_or_default();
        let actual = actual.map(|ended| (ended.fate, ended.shed));
        assert_eq!(actual, Ok((fate, shed)));
        self.deferred.clear();
        self.position = position;
        self.parked = fate == PocketFate::Parked;
        self.next_number += i64::from(rule == "EndHoldMovesPocket");
        rule
    }

    /// Checks everything the pocket shows against the model, and the invariants it can show.
    fn check(&self) {
        let pocket = &self.pocket;
        let record_queue = &self.record_queue;
        assert_eq!((pocket.key(), pocket.position()), ("pocket", self.position));
        let states = [
            pocket.is_queued(),
            pocket.is_held(),
            pocket.is_idle(),
            pocket.is_parked(),
        ];
        let expected = [
            self.is_queued(),
            self.is_held(),
            self.is_idle(),
            self.parked,
        ];
        assert_eq!(states, expected);
        // One state at a time has ParkedHasNoHold in it. The other two invariants of a pocket say
        // that exactly a queued and a held one have a position.
        assert_eq!(states.iter().filter(|is| **is).count(), 1);
        assert_eq!(pocket.position().is_some(), states[0] || states[1]);
        let counts = (pocket.len(), pocket.remembered_key_count());
        let expected = (record_queue.len(), record_queue.remembered_key_count());
        assert_eq!(counts, expected);
        assert_eq!(pocket.is_empty(), record_queue.is_empty());
        for key in KEYS {
            assert_eq!(pocket.contains_key(key), record_queue.contains_key(key));
        }
        assert_eq!(pocket.held_records(), record_queue.held_records());
        assert!(pocket.payloads().eq(record_queue.payloads()));
        assert!(pocket.notes().eq(record_queue.notes()));
        self.check_order();
    }

    /// Checks the order of the queued records, which shows the numbers that they were given.
    fn check_order(&self) {
        if self.is_queued() || self.is_held() {
            let mut model = Self {
                pocket: self.pocket.clone(),
                record_queue: self.record_queue.clone(),
                deferred: self.deferred.clone(),
                ..*self
            };
            model.pull(i64::MAX);
            model.end_hold(Place::Keep);
            if model.is_queued() {
                model.pull(i64::MAX);
            }
        }
    }
}

fn pull_all(record_queue: &mut RecordQueue<usize, usize>, limit: i64) -> Vec<HeldView<usize>> {
    match record_queue.pull(Some(limit)) {
        Ok(PullOutcome::Held { records, .. }) => records,
        _ => Vec::new(),
    }
}

/// Runs each step on a pocket with "a" at rank 1, checks its answer and the pocket after it, and
/// returns the rule that each one fired.
fn run(steps: &[Step]) -> Result<Vec<&'static str>, Refusal> {
    let mut model = Model::new("a", 1, usize::MAX)?;
    model.check();
    let mut fired = Vec::new();
    // Each step's index is its payload or its note, so that no two are alike.
    for (index, &step) in steps.iter().enumerate() {
        fired.push(match step {
            Step::Publish(key, rank) => model.publish(key, rank, false, index),
            Step::PublishLast(key, rank) => model.publish(key, rank, true, index),
            Step::Pull(limit) => model.pull(limit),
            Step::Ack(key) => model.mark(key, Mark::Acked, None),
            Step::Nack(key, noted) => model.mark(key, Mark::Nacked, noted.then_some(index)),
            Step::Keep => model.end_hold(Place::Keep),
            Step::Move => model.end_hold(Place::Move(model.next_number)),
            Step::Park => model.end_hold(Place::Park),
        });
        model.check();
    }
    Ok(fired)
}

#[test]
fn every_rule_fires() {
    let steps = [
        (Step::Ack("a"), "RefuseAckWithoutHold"),
        (Step::Nack("a", true), "RefuseNackWithoutHold"),
        (Step::Keep, "RefuseEndHoldWithoutHold"),
        (Step::Publish("a", 1), "PublishRefusedByRecordQueue"),
        (Step::Publish("b", 1), "PublishKeepsPlace"),
        (Step::Pull(0), "PullOpensHold"),
        (Step::Keep, "RefuseEndHoldWithoutHold"),
        (Step::Pull(1), "PullOpensHold"),
        (Step::Publish("a", 2), "PublishKeepsPlace"),
        (Step::Publish("a", 3), "PublishKeepsPlace"),
        (Step::Pull(0), "PullAddsToHold"),
        (Step::Nack("b", true), "NackHeldRecord"),
        (Step::Pull(i64::MAX), "PullAddsToHold"),
        (Step::Nack("b", true), "NackHeldRecord"),
        (Step::Ack("b"), "AckHeldRecord"),
        (Step::Ack("a"), "AckHeldRecord"),
        // "b" ends, and a newer "a" was waiting.
        (Step::Move, "EndHoldMovesPocket"),
        (Step::Pull(1), "PullOpensHold"),
        (Step::Keep, "EndHoldKeepsPlace"),
        (Step::Pull(1), "PullOpensHold"),
        (Step::Park, "EndHoldParksPocket"),
        // Parked with a record.
        (Step::Pull(1), "RefusePullNotClaimable"),
        (Step::Ack("a"), "RefuseAckWithoutHold"),
        (Step::Publish("a", 2), "PublishKeepsPlace"),
        (Step::Publish("a", 3), "PublishRefusedByRecordQueue"),
        (Step::PublishLast("a", 4), "RefusePublishNumberOutOfRange"),
        (Step::Publish("a", 4), "PublishRevivesPocket"),
        (Step::Pull(1), "PullOpensHold"),
        (Step::Ack("a"), "AckHeldRecord"),
        (Step::Move, "EndHoldIdlesEmptyPocket"),
        // Idle.
        (Step::Pull(1), "RefusePullNotClaimable"),
        (Step::Park, "RefuseEndHoldWithoutHold"),
        (Step::Publish("a", 3), "PublishKeepsPlace"),
        (Step::PublishLast("a", 3), "RefusePublishNumberOutOfRange"),
        (Step::Publish("a", 5), "PublishRevivesPocket"),
        (Step::Pull(1), "PullOpensHold"),
        (Step::Nack("a", false), "NackHeldRecord"),
        (Step::Keep, "EndHoldIdlesEmptyPocket"),
        (Step::Publish("a", 6), "PublishRevivesPocket"),
        (Step::Pull(1), "PullOpensHold"),
        (Step::Ack("a"), "AckHeldRecord"),
        // Parked without a record.
        (Step::Park, "EndHoldParksPocket"),
        (Step::Nack("a", true), "RefuseNackWithoutHold"),
        (Step::Publish("c", 1), "PublishRevivesPocket"),
    ];
    let fired = run(&steps.map(|(step, _)| step));
    assert_eq!(fired, Ok(steps.map(|(_, rule)| rule).to_vec()));
}

fn any_step() -> impl Strategy<Value = Step> {
    let key = prop::sample::select(&KEYS);
    let limit = prop::sample::select(vec![i64::MIN, 0, 1, 2, i64::MAX]);
    prop_oneof![
        6 => (key.clone(), 0..40_i64).prop_map(|(key, rank)| Step::Publish(key, rank)),
        1 => (key.clone(), 0..40_i64).prop_map(|(key, rank)| Step::PublishLast(key, rank)),
        4 => limit.prop_map(Step::Pull),
        3 => key.clone().prop_map(Step::Ack),
        3 => (key, any::<bool>()).prop_map(|(key, noted)| Step::Nack(key, noted)),
        1 => Just(Step::Keep),
        1 => Just(Step::Move),
        1 => Just(Step::Park),
    ]
}

proptest! {
    #![proptest_config(ProptestConfig {
        cases: 256,
        failure_persistence: None,
        rng_seed: RngSeed::Fixed(106),
        ..ProptestConfig::default()
    })]

    #[test]
    fn any_sequence_follows_the_rules(steps in prop::collection::vec(any_step(), 0..128)) {
        prop_assert!(run(&steps).is_ok());
    }
}
