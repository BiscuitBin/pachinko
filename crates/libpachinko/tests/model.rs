//! A board checked against a model of its specification after every step.
//!
//! The model is written from the `requires` clauses of the rules and from `PocketWork`. It uses no
//! pocket, and it knows by hand which keys name a record.
#![expect(
    clippy::tests_outside_test_module,
    reason = "an integration test file is its own test module"
)]

#[test]
fn the_tests_of_the_inspection_seam_are_compiled() {
    let compiled = cfg!(feature = "testing");
    assert!(compiled, "run the tests with `--features testing`");
}

#[cfg(feature = "testing")]
mod seam {
    use std::cell::RefCell;
    use std::collections::{BTreeMap, BTreeSet};
    use std::time::Duration;

    use libpachinko::{
        Board, Config, ConfigError, Discard, FakeClock, Payload, PublishOutcome, Refusal,
        ShedReason, Timestamp, TraceContext,
    };
    use proptest::prelude::*;
    use proptest::test_runner::{RngSeed, TestError, TestRunner};

    /// Keys, and whether the specification has them as part of a record name.
    const POCKET_KEYS: [(&str, bool); 5] = [
        ("q", true),
        ("tenant/a", true),
        ("tenant/b", true),
        ("tenant//a", false),
        ("", false),
    ];
    const RECORD_KEYS: [(&str, bool); 4] =
        [("k", true), ("j", true), ("a/b", false), ("..", false)];

    const DISCARD_TTL: u64 = 10;

    #[derive(Clone, Copy, Debug)]
    enum Step {
        /// Sets the clock, forward or back.
        Clock(u64),
        /// A pocket key, a record key and a rank. The payload is made from the step's index.
        Publish((&'static str, bool), (&'static str, bool), i64),
    }

    /// The one rule whose `requires` clauses all hold.
    fn only_rule(rules: &[(&'static str, bool)]) -> &'static str {
        let enabled: Vec<_> = rules.iter().filter(|(_, holds)| *holds).collect();
        assert_eq!(enabled.len(), 1, "one rule fires, not {enabled:?}");
        enabled[0].0
    }

    /// No two steps have the same payload, and every other one has a trace context.
    fn payload(index: usize) -> Payload {
        let parent = format!("trace {index}");
        let trace_context = TraceContext::new(parent, None);
        let trace_context = index.is_multiple_of(2).then_some(trace_context);
        Payload::new(index.to_string().into_bytes(), trace_context)
    }

    /// A rule, and the outcome that it answered if it accepted the publish.
    type Fired = (&'static str, Option<PublishOutcome>);

    const CREATED: Fired = ("PublishIntoNewPocket", Some(PublishOutcome::Created));
    const NEW_KEY: Fired = ("PublishShedsNothing", Some(PublishOutcome::NewKey));
    const SUPERSEDED: Fired = ("PublishShedsVersion", Some(PublishOutcome::Superseded));
    const STALE: Fired = ("PublishShedsVersion", Some(PublishOutcome::Stale));
    const EQUAL_RANK: Fired = ("RefusePublishEqualRank", None);
    const INVALID_NAME: Fired = ("RefusePublishInvalidRecordName", None);

    /// A pocket key and a record key.
    type Name = (&'static str, &'static str);

    /// A rank and its payload.
    type Version = (i64, Payload);

    /// Both keys, the version, the reason, `shed_at` and `expires_at`.
    type Shed = ((String, String), Version, ShedReason, u64, u64);

    fn shown(discard: &Discard) -> Shed {
        (
            (discard.pocket_key.clone(), discard.key.clone()),
            (discard.rank, discard.payload.clone()),
            discard.reason,
            discard.shed_at.as_unix_millis(),
            discard.expires_at.as_unix_millis(),
        )
    }

    /// A board, and what the rules say it holds.
    struct Model {
        board: Board<FakeClock>,
        clock: FakeClock,
        now: u64,
        latest: u64,
        next_position: i64,
        positions: BTreeMap<&'static str, i64>,
        /// The version with the highest rank that a pocket accepted for a key.
        highest: BTreeMap<Name, Version>,
        discards: Vec<Shed>,
    }

    impl Model {
        fn start() -> Result<Self, ConfigError> {
            let mut config = Config::default();
            config.discard_ttl = Duration::from_millis(DISCARD_TTL);
            let clock = FakeClock::new();
            Ok(Self {
                board: Board::start(config, clock.clone())?,
                clock,
                now: 0,
                latest: 0,
                next_position: 0,
                positions: BTreeMap::new(),
                highest: BTreeMap::new(),
                discards: Vec::new(),
            })
        }

        /// Publishes, checks the answer, and returns what fired.
        fn publish(
            &mut self,
            (pocket_key, pocket_key_is_valid): (&'static str, bool),
            (record_key, record_key_is_valid): (&'static str, bool),
            version: Version,
        ) -> Fired {
            let valid_name = pocket_key_is_valid && record_key_is_valid;
            let (rank, payload) = version.clone();
            let actual = self.board.publish(pocket_key, record_key, rank, payload);
            let name = (pocket_key, record_key);
            let rule = self.rule(valid_name, name, rank);
            let outcome = self.accept(rule, name, version);
            assert_eq!(actual.as_ref().ok(), outcome.as_ref());
            let for_the_name = matches!(actual, Err(Refusal::InvalidRecordName(_)));
            assert_eq!(for_the_name, rule == "RefusePublishInvalidRecordName");
            (rule, outcome)
        }

        fn rule(&self, valid_name: bool, name: Name, rank: i64) -> &'static str {
            let exists = self.positions.contains_key(name.0);
            let highest = self.highest.get(&name).map(|it| it.0);
            let refused = highest == Some(rank);
            let sheds = highest.is_some() && !refused;
            only_rule(&[
                ("PublishIntoNewPocket", valid_name && !exists),
                (
                    "PublishShedsNothing",
                    valid_name && exists && !refused && !sheds,
                ),
                ("PublishShedsVersion", valid_name && exists && sheds),
                ("RefusePublishInvalidRecordName", !valid_name),
                ("RefusePublishEqualRank", valid_name && exists && refused),
            ])
        }

        /// Does what an accepting rule ensures, with the answers that `PocketWork` gives.
        fn accept(&mut self, rule: &str, name: Name, version: Version) -> Option<PublishOutcome> {
            let newest = self.highest.get(&name).cloned();
            match (rule, newest) {
                ("PublishIntoNewPocket", _) => {
                    self.positions.insert(name.0, self.next_position);
                    self.next_position += 2;
                    self.highest.insert(name, version);
                    Some(PublishOutcome::Created)
                }
                ("PublishShedsNothing", _) => {
                    self.next_position += 1;
                    self.highest.insert(name, version);
                    Some(PublishOutcome::NewKey)
                }
                ("PublishShedsVersion", Some(newest)) if version.0 < newest.0 => {
                    self.shed(name, version, ShedReason::Stale);
                    Some(PublishOutcome::Stale)
                }
                ("PublishShedsVersion", Some(newest)) => {
                    self.highest.insert(name, version);
                    self.shed(name, newest, ShedReason::Superseded);
                    Some(PublishOutcome::Superseded)
                }
                _ => None,
            }
        }

        fn shed(&mut self, name: Name, version: Version, reason: ShedReason) {
            let at = self.now.max(self.latest);
            self.latest = at;
            let name = (name.0.to_owned(), name.1.to_owned());
            self.discards
                .push((name, version, reason, at, at + DISCARD_TTL));
        }

        /// Checks everything that the board shows against the model, and then the invariants.
        fn check(&self) {
            let board = &self.board;
            assert_eq!(board.latest().as_unix_millis(), self.latest);
            assert_eq!(board.next_position(), self.next_position);
            let positions = self.positions.iter().map(|(key, at)| (*key, Some(*at)));
            assert!(board.pocket_positions().eq(positions));
            let discards: Vec<_> = board.discards().map(shown).collect();
            assert_eq!(discards, self.discards);

            let places: BTreeSet<_> = board.pocket_positions().filter_map(|it| it.1).collect();
            let pockets = board.pocket_positions().count();
            assert_eq!(places.len(), pockets, "UniquePocketPosition");
            let below = places.iter().all(|place| *place < board.next_position());
            assert!(below, "PocketPositionsBelowNext");
            for discard in board.discards() {
                assert!(discard.shed_at <= board.latest(), "ShedNotAfterLatest");
                assert!(discard.shed_at <= discard.expires_at, "ShedBeforeExpiry");
                assert_ne!(discard.reason, ShedReason::Nacked, "DiscardNeverNacked");
            }
        }
    }

    /// Runs each step on a new board, and checks its answer and the board after it. Returns what each
    /// publish fired, with the `next_position` and the latest time that it left.
    fn run(steps: &[Step]) -> Result<Vec<(Fired, i64, u64)>, ConfigError> {
        let mut model = Model::start()?;
        model.check();
        let mut fired = Vec::new();
        for (index, &step) in steps.iter().enumerate() {
            match step {
                Step::Clock(now) => {
                    model.clock.set(Timestamp::from_unix_millis(now));
                    model.now = now;
                }
                Step::Publish(pocket_key, record_key, rank) => {
                    let publish = model.publish(pocket_key, record_key, (rank, payload(index)));
                    fired.push((publish, model.next_position, model.latest));
                }
            }
            model.check();
        }
        Ok(fired)
    }

    #[test]
    fn a_pocket_takes_two_numbers_and_a_new_key_one() {
        let [q, p, _, invalid, _] = POCKET_KEYS;
        let [k, j, ..] = RECORD_KEYS;
        let fired = run(&[
            Step::Publish(p, k, 2),
            Step::Publish(p, j, 1),
            Step::Clock(30),
            Step::Publish(p, k, 3),
            Step::Clock(20),
            Step::Publish(p, k, 1),
            Step::Publish(p, k, 3),
            Step::Publish(invalid, k, 4),
            Step::Publish(q, k, 1),
        ]);
        let expected = vec![
            (CREATED, 2, 0),
            (NEW_KEY, 3, 0),
            (SUPERSEDED, 3, 30),
            (STALE, 3, 30),
            (EQUAL_RANK, 3, 30),
            (INVALID_NAME, 3, 30),
            // This pocket stands at 3, which `check` compares.
            (CREATED, 5, 30),
        ];
        assert_eq!(fired, Ok(expected));
    }

    fn any_step() -> impl Strategy<Value = Step> {
        let pocket_key = prop::sample::select(&POCKET_KEYS);
        let record_key = prop::sample::select(&RECORD_KEYS);
        let rank = prop_oneof![8 => 0..12_i64, 1 => Just(i64::MIN), 1 => Just(i64::MAX)];
        prop_oneof![
            1 => (0..50_u64).prop_map(Step::Clock),
            4 => (pocket_key, record_key, rank).prop_map(|(p, k, rank)| Step::Publish(p, k, rank)),
        ]
    }

    #[test]
    fn any_sequence_follows_the_rules() -> Result<(), TestError<Vec<Step>>> {
        let reached = RefCell::new(Vec::new());
        let mut runner = TestRunner::new(ProptestConfig {
            cases: 256,
            failure_persistence: None,
            rng_seed: RngSeed::Fixed(108),
            ..ProptestConfig::default()
        });
        runner.run(&prop::collection::vec(any_step(), 0..64), |steps| {
            let fired = run(&steps);
            prop_assert!(fired.is_ok());
            let fired = fired.unwrap_or_default();
            reached.borrow_mut().extend(fired.iter().map(|it| it.0));
            Ok(())
        })?;
        let reached = reached.into_inner();
        for fired in [
            CREATED,
            NEW_KEY,
            SUPERSEDED,
            STALE,
            EQUAL_RANK,
            INVALID_NAME,
        ] {
            assert!(reached.contains(&fired), "{fired:?} was never reached");
        }
        Ok(())
    }
}
