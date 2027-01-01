//! A record queue checked against a model of its specification after every step.
#![expect(
    clippy::tests_outside_test_module,
    reason = "an integration test file is its own test module"
)]

use std::collections::BTreeMap;

use proptest::prelude::*;
use proptest::test_runner::RngSeed;
use record_queue::{
    HeldSet, HeldView, Mark, PublishOutcome, PublishResult, PullOutcome, RecordQueue, Refusal,
    ShedReason, ShedVersion,
};

const KEYS: [&str; 4] = ["", "a", "\u{e9}", "e\u{301}"];

type Queue = RecordQueue<usize, usize>;
type Shed = (String, i64, usize, ShedReason, Option<usize>);
type Answer = Result<(PublishOutcome, Option<Shed>), Refusal>;
type View = (String, i64, usize, Mark);
type Pulled = Result<Option<(HeldSet, Vec<View>)>, Refusal>;

fn answer(result: Result<PublishResult<usize, usize>, Refusal>) -> Answer {
    let result = result?;
    Ok((result.outcome, result.shed.map(shed_fields)))
}

fn shed_fields(shed: ShedVersion<usize, usize>) -> Shed {
    (shed.key, shed.rank, shed.payload, shed.reason, shed.note)
}

fn views(records: Vec<HeldView<usize>>) -> Vec<View> {
    records
        .into_iter()
        .map(|view| (view.key, view.rank, view.payload, view.mark))
        .collect()
}

fn pulled(result: Result<PullOutcome<usize>, Refusal>) -> Pulled {
    Ok(match result? {
        PullOutcome::Held { held_set, records } => Some((held_set, views(records))),
        _ => None,
    })
}

#[derive(Clone, Copy, Debug)]
enum Step {
    /// The key, the rank and the arrival. The payload is the step's index.
    Publish(&'static str, i64, i64),
    Pull(Option<i64>),
    /// Pulls into the held set that many pulls before the newest. Before the first is another
    /// queue's set, and the count starts again after that.
    PullMore(usize, Option<i64>),
    /// Acks a key in a held set, counted in the same way.
    Ack(usize, &'static str),
    /// Nacks a key, with the step's index as the note or with none.
    Nack(usize, &'static str, bool),
    End(usize),
}

/// A record as the specification describes it.
struct Record {
    key: &'static str,
    rank: i64,
    payload: usize,
    position: i64,
    held: Option<Held>,
}

impl Record {
    fn nothing_deferred(&self) -> bool {
        let held = self.held.as_ref();
        held.is_some_and(|held| held.deferred_position.is_none())
    }
}

/// The fields a record has only while it is held.
struct Held {
    rank: i64,
    payload: usize,
    mark: Mark,
    nack_note: Option<usize>,
    deferred_position: Option<i64>,
}

/// A held set as the specification describes it.
struct Set {
    handle: HeldSet,
    own: bool,
    open: bool,
}

/// The one rule whose `requires` clauses all hold.
fn only_rule(rules: &[(&'static str, bool)]) -> &'static str {
    let enabled: Vec<_> = rules.iter().filter(|(_, holds)| *holds).collect();
    assert_eq!(enabled.len(), 1, "one rule fires, not {enabled:?}");
    enabled[0].0
}

/// A queue, and what the rules say it stores.
struct Model {
    queue: Queue,
    records: Vec<Record>,
    remembered: BTreeMap<&'static str, i64>,
    /// An open set of another queue, then each set of this one, oldest first.
    sets: Vec<Set>,
    /// The `Freed` rules that fired, each followed by the `KeyLeft` rule it led to, if any.
    freed: Vec<&'static str>,
}

impl Model {
    fn new(queue: Queue) -> Self {
        let mut other = Queue::new();
        assert!(other.publish("a".to_owned(), 0, 0, 0).is_ok());
        assert!(other.pull(None).is_ok());
        let foreign = other.open_held_set().map(|handle| Set {
            handle,
            own: false,
            open: true,
        });
        Self {
            queue,
            records: Vec::new(),
            remembered: BTreeMap::new(),
            sets: foreign.into_iter().collect(),
            freed: Vec::new(),
        }
    }

    /// The index in `sets` of the one that many pulls before the newest.
    const fn index(&self, back: usize) -> usize {
        self.sets.len() - 1 - back % self.sets.len()
    }

    fn open_set(&self) -> Option<&HeldSet> {
        let mut sets = self.sets.iter();
        sets.find(|set| set.own && set.open).map(|set| &set.handle)
    }

    /// The rule that a publish fires.
    fn publish_rule(&self, key: &str, rank: i64) -> &'static str {
        let record = self.records.iter().find(|record| record.key == key);
        let stored = record.map(|record| record.rank);
        let higher = stored.is_some_and(|stored| rank > stored);
        let nothing_deferred = record.is_some_and(Record::nothing_deferred);
        let remembered = self.remembered.get(key).copied();
        only_rule(&[
            (
                "PublishNewKey",
                stored.is_none() && remembered.is_none_or(|last| rank > last),
            ),
            ("Supersede", higher && !nothing_deferred),
            ("DeferBehindHeldVersion", higher && nothing_deferred),
            (
                "DropStalePublish",
                stored.is_some_and(|stored| rank < stored)
                    || (stored.is_none() && remembered.is_some_and(|last| rank < last)),
            ),
            (
                "RefusePublishEqualRank",
                stored == Some(rank) || (stored.is_none() && remembered == Some(rank)),
            ),
        ])
    }

    /// Publishes, checks the answer, and returns the rule that fired.
    fn publish(
        &mut self,
        key: &'static str,
        rank: i64,
        arrival: i64,
        payload: usize,
    ) -> &'static str {
        let actual = answer(self.queue.publish(key.to_owned(), rank, arrival, payload));
        let rule = self.publish_rule(key, rank);
        let record = self.records.iter_mut().find(|record| record.key == key);
        let shed = |rank, payload, reason| Some((key.to_owned(), rank, payload, reason, None));
        let expected = match (rule, record) {
            ("Supersede", Some(record)) => {
                let shed = shed(record.rank, record.payload, ShedReason::Superseded);
                (record.rank, record.payload) = (rank, payload);
                Ok((PublishOutcome::Superseded, shed))
            }
            ("DeferBehindHeldVersion", Some(record)) => {
                (record.rank, record.payload) = (rank, payload);
                if let Some(held) = &mut record.held {
                    held.deferred_position = Some(arrival);
                }
                Ok((PublishOutcome::Superseded, None))
            }
            ("DropStalePublish", _) => Ok((
                PublishOutcome::Stale,
                shed(rank, payload, ShedReason::Stale),
            )),
            ("RefusePublishEqualRank", _) => Err(Refusal::EqualRank),
            _ => {
                assert_eq!(rule, "PublishNewKey");
                self.records.push(Record {
                    key,
                    rank,
                    payload,
                    position: arrival,
                    held: None,
                });
                Ok((PublishOutcome::NewKey, None))
            }
        };
        assert_eq!(actual, expected);
        rule
    }

    /// Pulls, checks the answer, and returns the rule that fired.
    fn pull(&mut self, limit: Option<i64>) -> &'static str {
        let actual = pulled(self.queue.pull(limit));
        let open = self.open_set().is_some();
        let queued = self.records.iter().any(|record| record.held.is_none());
        let rule = only_rule(&[
            (
                "PullOpensHeldSet",
                !open && limit.is_none_or(|limit| limit >= 1) && queued,
            ),
            (
                "PullFindsNothing",
                !open && (limit.is_some_and(|limit| limit < 1) || !queued),
            ),
            ("RefusePullAlreadyHeld", open),
        ]);
        let expected = match rule {
            "PullOpensHeldSet" => {
                let views = self.hold(limit);
                let handle = self.queue.open_held_set();
                self.sets.extend(handle.clone().map(|handle| Set {
                    handle,
                    own: true,
                    open: true,
                }));
                Ok(handle.map(|handle| (handle, views)))
            }
            "PullFindsNothing" => Ok(None),
            _ => Err(Refusal::AlreadyHeld),
        };
        assert_eq!(actual, expected);
        rule
    }

    /// `take_ordered`, then `HoldRecord` for each record it gives. Returns their views.
    fn hold(&mut self, limit: Option<i64>) -> Vec<View> {
        let mut batch: Vec<_> = self
            .records
            .iter_mut()
            .filter(|record| record.held.is_none())
            .collect();
        batch.sort_unstable_by_key(|record| (record.position, record.key));
        batch.truncate(match limit {
            Some(limit) if limit < 1 => 0,
            Some(limit) => usize::try_from(limit).unwrap_or(usize::MAX),
            None => usize::MAX,
        });
        for record in &mut batch {
            record.held = Some(Held {
                rank: record.rank,
                payload: record.payload,
                mark: Mark::Unsettled,
                nack_note: None,
                deferred_position: None,
            });
        }
        batch
            .iter()
            .filter_map(|record| held_view(record))
            .collect()
    }

    /// Pulls into a held set, checks the answer, and returns the rule that fired.
    fn pull_more(&mut self, back: usize, limit: Option<i64>) -> &'static str {
        let set = &self.sets[self.index(back)];
        let actual = self.queue.pull_more(&set.handle, limit).map(views);
        let rule = only_rule(&[
            ("PullIntoHeldSet", set.own && set.open),
            ("RefusePullMoreWrongQueue", !set.own),
            ("RefusePullMoreEnded", set.own && !set.open),
        ]);
        let expected = match rule {
            "PullIntoHeldSet" => Ok(self.hold(limit)),
            "RefusePullMoreWrongQueue" => Err(Refusal::WrongQueue),
            _ => Err(Refusal::HeldSetEnded),
        };
        assert_eq!(actual, expected);
        rule
    }

    /// Acks or nacks a key, checks the answer, and returns the rule that fired.
    fn mark(
        &mut self,
        back: usize,
        key: &'static str,
        new: Mark,
        note: Option<usize>,
    ) -> &'static str {
        let set = &self.sets[self.index(back)];
        let (actual, other, rules) = if new == Mark::Acked {
            let rules = [
                "AckMarksRecord",
                "AckRepeats",
                "RefuseAckWrongQueue",
                "RefuseAckEnded",
                "RefuseAckNotHeld",
                "RefuseAckMarkConflict",
            ];
            (self.queue.ack(&set.handle, key), Mark::Nacked, rules)
        } else {
            let rules = [
                "NackMarksRecord",
                "NackRepeats",
                "RefuseNackWrongQueue",
                "RefuseNackEnded",
                "RefuseNackNotHeld",
                "RefuseNackMarkConflict",
            ];
            (self.queue.nack(&set.handle, key, note), Mark::Acked, rules)
        };
        let open = set.own && set.open;
        let record = self.records.iter_mut().find(|record| record.key == key);
        let held = record.and_then(|record| record.held.as_mut());
        let mark = held.as_ref().map(|held| held.mark);
        let holds = [
            open && mark == Some(Mark::Unsettled),
            open && mark == Some(new),
            !set.own,
            set.own && !set.open,
            open && mark.is_none(),
            open && mark == Some(other),
        ];
        let rule = only_rule(&std::array::from_fn::<_, 6, _>(|i| (rules[i], holds[i])));
        let expected = match rule {
            "AckMarksRecord" | "NackMarksRecord" => {
                if let Some(held) = held {
                    (held.mark, held.nack_note) = (new, note);
                }
                Ok(())
            }
            "AckRepeats" | "NackRepeats" => Ok(()),
            "RefuseAckWrongQueue" | "RefuseNackWrongQueue" => Err(Refusal::WrongQueue),
            "RefuseAckEnded" | "RefuseNackEnded" => Err(Refusal::HeldSetEnded),
            "RefuseAckNotHeld" | "RefuseNackNotHeld" => Err(Refusal::RecordNotHeld),
            _ => Err(Refusal::MarkConflict),
        };
        assert_eq!(actual, expected);
        rule
    }

    /// Ends a held set, checks the answer, and returns the rule that fired.
    fn end(&mut self, back: usize) -> &'static str {
        let index = self.index(back);
        let set = &mut self.sets[index];
        let actual = self.queue.end(&set.handle);
        let actual = actual.map(|shed| shed.into_iter().map(shed_fields).collect());
        let rule = only_rule(&[
            ("EndHeldSet", set.own && set.open),
            ("RefuseEndWrongQueue", !set.own),
            ("RefuseEndEnded", set.own && !set.open),
        ]);
        let expected = match rule {
            "EndHeldSet" => {
                set.open = false;
                Ok(self.free())
            }
            "RefuseEndWrongQueue" => Err(Refusal::WrongQueue),
            _ => Err(Refusal::HeldSetEnded),
        };
        assert_eq!(actual, expected);
        rule
    }

    /// The `Freed` rule of each held record, in order. Returns what they shed.
    fn free(&mut self) -> Vec<Shed> {
        self.records
            .sort_unstable_by_key(|record| (record.position, record.key));
        let mut shed = Vec::new();
        self.records.retain_mut(|record| {
            let Some(held) = record.held.take() else {
                return true;
            };
            let marked =
                |mark, deferred| held.mark == mark && held.deferred_position.is_some() == deferred;
            let rule = only_rule(&[
                ("RequeueUnsettledRecord", marked(Mark::Unsettled, false)),
                (
                    "SupersedeUnsettledHeldVersion",
                    marked(Mark::Unsettled, true),
                ),
                ("ConsumeAckedRecord", marked(Mark::Acked, false)),
                (
                    "ConsumeAckedVersionQueueDeferred",
                    marked(Mark::Acked, true),
                ),
                ("DeadLetterNackedRecord", marked(Mark::Nacked, false)),
                (
                    "DeadLetterNackedVersionQueueDeferred",
                    marked(Mark::Nacked, true),
                ),
            ]);
            self.freed.push(rule);
            let reason = match rule {
                "SupersedeUnsettledHeldVersion" => Some((ShedReason::Superseded, None)),
                "DeadLetterNackedRecord" | "DeadLetterNackedVersionQueueDeferred" => {
                    Some((ShedReason::Nacked, held.nack_note))
                }
                _ => None,
            };
            shed.extend(reason.map(|(reason, note)| {
                (record.key.to_owned(), held.rank, held.payload, reason, note)
            }));
            if rule.ends_with("QueueDeferred") {
                record.position = held.deferred_position.unwrap_or_default();
            }
            if !["ConsumeAckedRecord", "DeadLetterNackedRecord"].contains(&rule) {
                return true;
            }
            let remembered = self.remembered.insert(record.key, held.rank);
            self.freed.push(only_rule(&[
                ("RememberLeavingKey", remembered.is_none()),
                (
                    "RaiseRememberedRank",
                    remembered.is_some_and(|last| held.rank > last),
                ),
            ]));
            false
        });
        shed
    }

    /// Checks everything the queue shows against the model, and the invariants it can show.
    fn check(&self) {
        let queue = &self.queue;
        let records = &self.records;
        assert_eq!(queue.len(), records.len());
        assert_eq!(queue.is_empty(), records.is_empty());
        let mut keys: Vec<_> = queue.keys().collect();
        let mut expected_keys: Vec<_> = records.iter().map(|record| record.key).collect();
        keys.sort_unstable();
        expected_keys.sort_unstable();
        assert_eq!(keys, expected_keys);
        for key in ["never published", "k1"].iter().chain(&KEYS) {
            let expected = records.iter().any(|record| record.key == *key);
            assert_eq!(queue.contains_key(key), expected, "{key:?}");
        }
        assert_eq!(queue.remembered_key_count(), self.remembered.len());
        for (&key, &rank) in &self.remembered {
            if !queue.contains_key(key) {
                let probe = answer(queue.clone().publish(key.to_owned(), rank, 0, 0));
                assert_eq!(probe, Err(Refusal::EqualRank), "{key:?} at {rank}");
            }
        }
        self.check_held();
        self.check_stored_versions();
    }

    fn check_held(&self) {
        let queue = &self.queue;
        let held_records = views(queue.held_records());
        let mut held: Vec<_> = self.records.iter().collect();
        held.sort_unstable_by_key(|record| (record.position, record.key));
        let expected: Vec<_> = held.into_iter().filter_map(held_view).collect();
        assert_eq!(held_records, expected);
        assert_eq!(queue.open_held_set().as_ref(), self.open_set());
        for set in self.sets.iter().filter(|set| !(set.own && set.open)) {
            assert_ne!(queue.open_held_set().as_ref(), Some(&set.handle));
        }
        // HeldRecordsNeedOpenSet and OpenHasHeldRecords.
        assert_eq!(queue.open_held_set().is_some(), !held_records.is_empty());
        // HeldVersionNotNewer: a held rank never replaces the newest stored one.
        for (key, rank, _, _) in held_records {
            let probe = answer(queue.clone().publish(key, rank, 0, 0));
            assert!(!matches!(probe, Ok((PublishOutcome::Superseded, _))));
        }
    }

    fn check_stored_versions(&self) {
        // A held record with nothing deferred stores one payload, the one its view shows
        // (HeldCopiesAgree).
        let mut payloads: Vec<_> = self.queue.payloads().copied().collect();
        let mut expected: Vec<_> = Vec::new();
        for record in &self.records {
            expected.extend(record.held.as_ref().map(|held| held.payload));
            if !record.nothing_deferred() {
                expected.push(record.payload);
            }
        }
        payloads.sort_unstable();
        expected.sort_unstable();
        assert_eq!(payloads, expected);
        // OnlyNackedHasNackNote: a note is stored only for a held record that has one here.
        let held = self
            .records
            .iter()
            .filter_map(|record| record.held.as_ref());
        let mut notes: Vec<_> = self.queue.notes().copied().collect();
        let mut expected: Vec<_> = held.filter_map(|held| held.nack_note).collect();
        notes.sort_unstable();
        expected.sort_unstable();
        assert_eq!(notes, expected);
        for record in &self.records {
            // The highest rank replaces any lower version that is not held.
            let probe = self
                .queue
                .clone()
                .publish(record.key.to_owned(), i64::MAX, 0, usize::MAX);
            let shed = (
                record.key.to_owned(),
                record.rank,
                record.payload,
                ShedReason::Superseded,
                None,
            );
            let expected = if record.rank == i64::MAX {
                Err(Refusal::EqualRank)
            } else {
                let shed = (!record.nothing_deferred()).then_some(shed);
                Ok((PublishOutcome::Superseded, shed))
            };
            assert_eq!(answer(probe), expected);
        }
        if self.open_set().is_none() {
            // Nothing is held, so a pull shows every record in order.
            let mut records: Vec<_> = self.records.iter().collect();
            records.sort_unstable_by_key(|record| (record.position, record.key));
            let expected: Vec<_> = records
                .into_iter()
                .map(|record| {
                    let key = record.key.to_owned();
                    (key, record.rank, record.payload, Mark::Unsettled)
                })
                .collect();
            let all = pulled(self.queue.clone().pull(None));
            let all = all.map(|held| held.map_or(Vec::new(), |(_, views)| views));
            assert_eq!(all, Ok(expected));
        }
    }
}

fn held_view(record: &Record) -> Option<View> {
    let held = record.held.as_ref()?;
    Some((record.key.to_owned(), held.rank, held.payload, held.mark))
}

/// Runs each step, checks its answer and the queue after it, and returns the rule that each one
/// fired, and then the `Freed` and `KeyLeft` rules that the ends fired.
fn run(steps: &[Step]) -> (Vec<&'static str>, Vec<&'static str>) {
    let mut model = Model::new(RecordQueue::new());
    let mut fired = Vec::new();
    // Each step's index is its payload or its note, so that no two are alike.
    for (payload, &step) in steps.iter().enumerate() {
        fired.push(match step {
            Step::Publish(key, rank, arrival) => model.publish(key, rank, arrival, payload),
            Step::Pull(limit) => model.pull(limit),
            Step::PullMore(back, limit) => model.pull_more(back, limit),
            Step::Ack(back, key) => model.mark(back, key, Mark::Acked, None),
            Step::Nack(back, key, noted) => {
                model.mark(back, key, Mark::Nacked, noted.then_some(payload))
            }
            Step::End(back) => model.end(back),
        });
        model.check();
    }
    (fired, model.freed)
}

#[test]
fn a_new_queue_is_empty() {
    Model::new(RecordQueue::new()).check();
    Model::new(RecordQueue::default()).check();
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
        run(&ranks.map(|rank| Step::Publish("k1", rank, 0))).0,
        [new, higher, higher, higher, equal, lower, lower, lower]
    );
}

#[test]
fn keys_that_look_alike_or_are_empty_have_their_own_records() {
    let steps = ["", "\u{e9}", "e\u{301}"].map(|key| Step::Publish(key, 1, 0));
    assert_eq!(run(&steps).0, ["PublishNewKey"; 3]);
}

#[test]
fn every_rule_fires_around_held_sets() {
    let steps = [
        (Step::End(0), "RefuseEndWrongQueue"),
        (Step::Pull(None), "PullFindsNothing"),
        (Step::Publish("a", 1, 5), "PublishNewKey"),
        (Step::Publish("", 1, 5), "PublishNewKey"),
        (Step::Publish("\u{e9}", 1, 6), "PublishNewKey"),
        (Step::Pull(Some(0)), "PullFindsNothing"),
        (Step::Pull(Some(2)), "PullOpensHeldSet"),
        (Step::Pull(Some(0)), "RefusePullAlreadyHeld"),
        (Step::Publish("a", 1, 7), "RefusePublishEqualRank"),
        (Step::Publish("a", 0, 7), "DropStalePublish"),
        (Step::Publish("a", 3, 7), "DeferBehindHeldVersion"),
        (Step::Publish("a", 2, 8), "DropStalePublish"),
        (Step::Publish("a", 3, 8), "RefusePublishEqualRank"),
        (Step::Publish("a", 4, 8), "Supersede"),
        // A record that is still queued, and a new one.
        (Step::Publish("\u{e9}", 2, 9), "Supersede"),
        (Step::Publish("e\u{301}", 1, -1), "PublishNewKey"),
        (Step::PullMore(1, None), "RefusePullMoreWrongQueue"),
        (Step::PullMore(0, Some(0)), "PullIntoHeldSet"),
        // The new record goes before those the first pull held.
        (Step::PullMore(0, Some(1)), "PullIntoHeldSet"),
        (Step::Publish("e\u{301}", 2, 9), "DeferBehindHeldVersion"),
        (Step::End(1), "RefuseEndWrongQueue"),
        // "" is queued again, and a waiting version supersedes each of the other two.
        (Step::End(0), "EndHeldSet"),
        (Step::End(0), "RefuseEndEnded"),
        (Step::PullMore(0, None), "RefusePullMoreEnded"),
        (Step::Publish("a", 5, 9), "Supersede"),
        (Step::Pull(Some(1)), "PullOpensHeldSet"),
        (Step::End(1), "RefuseEndEnded"),
        (Step::PullMore(1, None), "RefusePullMoreEnded"),
        (Step::PullMore(0, None), "PullIntoHeldSet"),
        (Step::PullMore(0, None), "PullIntoHeldSet"),
        (Step::End(0), "EndHeldSet"),
    ];
    assert_eq!(
        run(&steps.map(|(step, _)| step)).0,
        steps.map(|(_, rule)| rule)
    );
}

#[test]
fn every_rule_of_a_mark_and_of_a_held_version_fires() {
    let steps = [
        (Step::Ack(0, "a"), "RefuseAckWrongQueue"),
        (Step::Nack(0, "a", true), "RefuseNackWrongQueue"),
        (Step::Publish("a", 1, 0), "PublishNewKey"),
        (Step::Publish("", 1, 0), "PublishNewKey"),
        (Step::Publish("\u{e9}", 1, -1), "PublishNewKey"),
        (Step::Pull(Some(2)), "PullOpensHeldSet"),
        (Step::Publish("e\u{301}", 1, 1), "PublishNewKey"),
        (Step::Ack(0, "a"), "RefuseAckNotHeld"),
        (Step::Nack(0, "a", true), "RefuseNackNotHeld"),
        (Step::Ack(0, "never published"), "RefuseAckNotHeld"),
        (Step::Nack(0, "never published", true), "RefuseNackNotHeld"),
        (Step::Ack(0, ""), "AckMarksRecord"),
        (Step::Ack(0, ""), "AckRepeats"),
        (Step::Nack(0, "", true), "RefuseNackMarkConflict"),
        (Step::Nack(0, "\u{e9}", true), "NackMarksRecord"),
        (Step::Nack(0, "\u{e9}", true), "NackRepeats"),
        (Step::Nack(0, "\u{e9}", false), "NackRepeats"),
        (Step::Ack(0, "\u{e9}"), "RefuseAckMarkConflict"),
        // A record that a later pull adds, and one that nobody marks.
        (Step::PullMore(0, None), "PullIntoHeldSet"),
        (Step::Nack(0, "e\u{301}", false), "NackMarksRecord"),
        (Step::Nack(0, "e\u{301}", true), "NackRepeats"),
        (Step::End(0), "EndHeldSet"),
        (Step::Ack(0, "a"), "RefuseAckEnded"),
        (Step::Nack(0, "a", true), "RefuseNackEnded"),
        // Again, with a newer version of each key that arrives after the mark.
        (Step::Publish("", 2, 2), "PublishNewKey"),
        (Step::Publish("\u{e9}", 2, 2), "PublishNewKey"),
        (Step::Pull(None), "PullOpensHeldSet"),
        (Step::Ack(1, "a"), "RefuseAckEnded"),
        (Step::Nack(1, "a", true), "RefuseNackEnded"),
        (Step::Ack(0, ""), "AckMarksRecord"),
        (Step::Nack(0, "\u{e9}", true), "NackMarksRecord"),
        (Step::Publish("", 3, 5), "DeferBehindHeldVersion"),
        (Step::Publish("\u{e9}", 3, 4), "DeferBehindHeldVersion"),
        (Step::Publish("a", 2, 3), "DeferBehindHeldVersion"),
        (Step::Publish("\u{e9}", 4, 6), "Supersede"),
        (Step::Ack(0, ""), "AckRepeats"),
        (Step::Nack(0, "\u{e9}", false), "NackRepeats"),
        (Step::End(0), "EndHeldSet"),
    ];
    let (fired, freed) = run(&steps.map(|(step, _)| step));
    assert_eq!(fired, steps.map(|(_, rule)| rule));
    assert_eq!(
        freed,
        [
            "DeadLetterNackedRecord",
            "RememberLeavingKey",
            "ConsumeAckedRecord",
            "RememberLeavingKey",
            "RequeueUnsettledRecord",
            "DeadLetterNackedRecord",
            "RememberLeavingKey",
            "SupersedeUnsettledHeldVersion",
            "ConsumeAckedVersionQueueDeferred",
            "DeadLetterNackedVersionQueueDeferred",
        ]
    );
}

#[test]
fn every_rule_of_a_remembered_rank_fires() {
    let steps = [
        (Step::Publish("a", 1, 0), "PublishNewKey"),
        (Step::Publish("", 1, 1), "PublishNewKey"),
        (Step::Pull(None), "PullOpensHeldSet"),
        (Step::Ack(0, "a"), "AckMarksRecord"),
        (Step::Nack(0, "", false), "NackMarksRecord"),
        (Step::End(0), "EndHeldSet"),
        (Step::Publish("a", 0, 2), "DropStalePublish"),
        (Step::Publish("a", 1, 2), "RefusePublishEqualRank"),
        (Step::Publish("a", 3, 2), "PublishNewKey"),
        (Step::Publish("", 2, 3), "PublishNewKey"),
        // Now the record decides, not the remembered rank.
        (Step::Publish("a", 1, 4), "DropStalePublish"),
        (Step::Publish("a", 3, 4), "RefusePublishEqualRank"),
        (Step::Pull(None), "PullOpensHeldSet"),
        (Step::Nack(0, "a", false), "NackMarksRecord"),
        (Step::End(0), "EndHeldSet"),
        (Step::Publish("a", 2, 5), "DropStalePublish"),
        (Step::Publish("a", 3, 5), "RefusePublishEqualRank"),
        (Step::Pull(None), "PullOpensHeldSet"),
        (Step::Ack(0, ""), "AckMarksRecord"),
        (Step::End(0), "EndHeldSet"),
    ];
    let (fired, freed) = run(&steps.map(|(step, _)| step));
    assert_eq!(fired, steps.map(|(_, rule)| rule));
    assert_eq!(
        freed,
        [
            "ConsumeAckedRecord",
            "RememberLeavingKey",
            "DeadLetterNackedRecord",
            "RememberLeavingKey",
            "DeadLetterNackedRecord",
            "RaiseRememberedRank",
            "RequeueUnsettledRecord",
            "ConsumeAckedRecord",
            "RaiseRememberedRank",
        ]
    );
}

fn any_step() -> impl Strategy<Value = Step> {
    let key = prop::sample::select(&KEYS);
    let rank = prop::sample::select(vec![i64::MIN, -1, 0, 1, i64::MAX]);
    // Small arrivals tie with each other often.
    let arrival = prop_oneof![any::<i64>(), -1..=1_i64];
    let limit = prop::option::of(prop::sample::select(vec![i64::MIN, 0, 1, 2, i64::MAX]));
    prop_oneof![
        8 => (key.clone(), rank, arrival)
            .prop_map(|(key, rank, arrival)| Step::Publish(key, rank, arrival)),
        2 => limit.clone().prop_map(Step::Pull),
        2 => (0..3_usize, limit).prop_map(|(back, limit)| Step::PullMore(back, limit)),
        2 => (0..3_usize, key.clone()).prop_map(|(back, key)| Step::Ack(back, key)),
        2 => (0..3_usize, key, any::<bool>())
            .prop_map(|(back, key, noted)| Step::Nack(back, key, noted)),
        2 => (0..3_usize).prop_map(Step::End),
    ]
}

proptest! {
    #![proptest_config(ProptestConfig {
        cases: 256,
        failure_persistence: None,
        rng_seed: RngSeed::Fixed(94),
        ..ProptestConfig::default()
    })]

    #[test]
    fn any_sequence_follows_the_rules(steps in prop::collection::vec(any_step(), 0..256)) {
        run(&steps);
    }
}
