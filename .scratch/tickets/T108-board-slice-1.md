---
id: T108
title: "Implement Board slice 1 (start, clock, names, publish) in Rust and Python"
status: done
depends_on: [T106]
parallel_with: []
branch: ticket/t108-board-start-clock-names-publish
estimated_size: L
---

# T108: Implement `Board` slice 1 (start, clock, names, publish) in Rust and Python

## Context

`T104` created the `pocket` crate stub and recorded decision `0043`. `T105` scaffolded
`crates/libpachinko-py` and widened the Python gates. `T106` implemented `Pocket` in Rust
and Python. `T107` made `docs/specs/pachinko.allium` stand alone and added
`docs/reference/spec-layer-map.md`. Follow `.scratch/tickets/CONVENTIONS.md`.

Four rulings settle Board slice 1 (decided by the maintainer on 2027-01-01):

1. **Board payload:** Plain bytes plus an optional trace context, never arbitrary Rust
   types or Python objects. Dropping a payload only frees memory, closing the acked-payload
   drop-panic gap on `Board` while `Pocket` stays generic.
2. **Read-only views:** Expose `board.latest` and read-only `board.discards` (whole board,
   in creation order) in `libpachinko` and `libpachinko-py`. This part of decision `0038`
   lands early; dead-letter listing and HTTP routes stay deferred.
3. **Fake clock handle:** A Python caller holds a `FakeClock`, passes it to `Board.start`,
   and can advance it or set it back.
4. **Scope and size:** Deliver slice 1 as one large ticket and move the private pocket
   queue index to slice 2, where `pull` reads it. This replaces its place in the series
   table of `T104`, which stays as it is.

## Goal

Implement `Board` slice 1 (`Start`, `Clock`, record-name validation, `Publish`, discards,
and both read-only views) in `crates/libpachinko` and `crates/libpachinko-py`. Land the
real clock in `crates/pachinko`. Update the affected specifications, decision `0038`, gates,
and handbook pages, and prove every reached clause with green `just check`.

## Non-goals

- Implementing the private pocket queue (`IndexMatchesPositions`), leases, `LeaseIds`,
  `pull`, `ack`, `nack`, `renew`, `release`, expiry, parking, `tick`, or dead letters.
- Implementing HTTP routes, wire trace-context parsing (`T70`), or capacity eviction.
- Answering the open questions on seeing a parked pocket or deleting a pocket.
- Editing `crates/record-queue`, `crates/pocket`, or `T104`'s series table.

## Canonical `Board` session

`crates/libpachinko-py/specs/libpachinko-py.allium` governs this session. Turn it directly
into a `pytest` test without omitting any assertion.

Needs `from datetime import UTC, datetime, timedelta`, `import libpachinko as lp` and `import pytest`.

```python
hour = timedelta(hours=1)
clock = lp.FakeClock()  # stands still until you move it; starts at 1970-01-01 00:00 UTC
with pytest.raises(lp.ConfigRefused) as refused:
    lp.Board.start(clock=clock, max_pull_batch=0, discard_ttl=-hour)
bounds = lp.ConfigBound
assert refused.value.broken_bounds == (bounds.PULL_BATCH_POSITIVE, bounds.DISCARD_TTL_NON_NEGATIVE)
board = lp.Board.start(clock=clock, discard_ttl=2 * hour)

# A pocket key and a record key name a record. Publishing makes the pocket.
assert board.publish("tenant/a", "k1", rank=2, payload=b"v2") is lp.Outcome.CREATED
clock.advance(hour)
assert board.publish("tenant/a", "k2", rank=1, payload=b"other") is lp.Outcome.NEW_KEY
midnight = datetime(1970, 1, 1, tzinfo=UTC)
assert board.latest == midnight  # only a publish that sheds a version moves the board's time

# The highest rank wins. The version that loses is kept as a discard.
trace = lp.TraceContext("00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01")
outcome = board.publish("tenant/a", "k1", rank=5, payload=b"v5", trace_context=trace)
assert outcome is lp.Outcome.SUPERSEDED
one = midnight + hour
assert board.latest == one
assert board.discards == (
    lp.Discard("tenant/a", "k1", 2, b"v2", None, lp.ShedReason.SUPERSEDED, one, one + 2 * hour),
)

# The clock goes back. The board's time does not.
clock.set(midnight)
assert board.publish("tenant/a", "k1", rank=1, payload=b"v1") is lp.Outcome.STALE
assert clock.now() == midnight and board.latest == one
clock.set(midnight + 5 * hour)
assert board.publish("tenant/a", "k1", rank=6, payload=b"v6") is lp.Outcome.SUPERSEDED
assert [(d.rank, d.reason.value, d.shed_at.hour) for d in board.discards] == [
    (2, "superseded", 1), (1, "stale", 1), (5, "superseded", 5)  # in the order they were made
]
assert board.discards[2].trace_context == trace  # it stays with its version

# A refused publish changes nothing. The rank is checked before the name.
clock.advance(hour)
before = (board.latest, board.discards)
with pytest.raises(lp.EqualRank):
    board.publish("tenant/a", "k1", rank=6, payload=b"again")
with pytest.raises(lp.RankOutOfRange):
    board.publish("tenant//a", "k1", rank=2**63, payload=b"v7")
with pytest.raises(lp.InvalidRecordName):
    board.publish("tenant//a", "k1", rank=7, payload=b"v7")
assert (board.latest, board.discards) == before
```

Nothing removes a discard before slice 4 has the tick, so a discard stays after its `expires_at`. The docstring of `discards` says so until then.

## Design decisions and constraints

### Rust core (`crates/libpachinko`) and real clock (`crates/pachinko`)

Chosen by the team (the calls on a pocket are under "What the board needs from a pocket"):

| Rust | Result |
| --- | --- |
| `Board::start(config: Config, clock: C)` | `Result<Board<C>, ConfigError>`; `ConfigError` is an enum, and its variant `ConfigRefused` carries the broken bounds |
| `board.publish(pocket_key, record_key, rank: i64, payload: Payload)` | `Result<PublishOutcome, Refusal>`, with four outcomes. `Refusal` has `InvalidRecordName` and `EqualRank`, and no rank range |
| `board.latest()` | `Timestamp` |
| `board.discards()` | An iterator over `&Discard` |

- **Dependencies and gates:** Add `pocket` (`path = "../pocket"`, `version = "0.1.0"`),
  `thiserror = { workspace = true }`, and dev-dependency `proptest = { workspace = true }`
  to `crates/libpachinko/Cargo.toml`, updating its `testing` comment. Add
  `thiserror = { workspace = true }` to `crates/pachinko/Cargo.toml`
  (`.pre-commit-config.yaml` exempts only `record-queue` from `thiserror-error-enum`). Ask
  for leave before `just lock`. Pass `just effects` (pure `std`) and `just public-api`
  (`Debug`, `Clone`, `Send`, `Sync`, no lifetimes, `#[non_exhaustive]`, asserting doc
  examples). Keep dependency declarations, used code, `Cargo.lock`, tests, and
  `test-doc-default` updates in the same gate-checked commit so `cargo shear` and Clippy
  stay green.
- **Module layout and metrics:** Re-export the public API from `crates/libpachinko/src/lib.rs`
  and use `crate::<mod>::...` paths internally (`bd5483e:docs/explanation/architecture.md:58–65`).
  Add `[[architecture.pattern]]` rule(s) in `rustqual.toml` for `libpachinko` (bounding
  lower modules from importing `board`), update `bd5483e:rustqual.toml:29–31`, and add a
  violation fixture under `tests/fixtures/` checked by `just metrics` (decision `0012`).
  In `Justfile`'s `metrics` recipe, assert the specific boundary finding for each new rule
  by name, fail on any missing finding or unrelated probe error, and verify every pattern's
  target-relative scope keeps all six normal crate checks green. Split `publish` into small
  helpers to pass IOSP.
- **Feature-graph check:** In `Justfile`'s `test-doc-default`, add `libpachinko` and
  `pachinko` to the `testing_is_off` calls for `record-queue` and `pocket`. Keep the
  function, its assertions and the loop of doc tests.
- **Start and configuration:** Implement `StartDeployment` and `RefuseStartInvalidConfig`.
  Store the five `config` defaults as named constants with a test each
  (`docs/reference/configuration.md`). Type `max_consecutive_expiries` and `max_pull_batch`
  as `i64` (chosen by the team). TTLs are `std::time::Duration` (chosen by the team). Rust
  checks the two limits; the type rules out the three negative TTLs. The Python binding
  collects all broken bounds, the two limits first and then the TTLs, which is the declared
  order, and starts a board only if there are none. `StartDeployment` reads no clock and
  sets `next_position = 0` and `latest = earliest_timestamp()`. `StartLeaseFacility`
  (`last_lease_id`) waits for slice 2 (chosen by the team).
- **Board cloning:** `Board::clone` forks independent board state sharing the same clock
  handle (chosen by the team).
- **Clock trait, fake, and real clock (decisions `0003`, `0026`):** Land all three
  together: `Clock` and public `FakeClock` (not behind `testing`) in `crates/libpachinko`,
  and an exported real clock with a public constructor and asserting doc example in
  `crates/pachinko/src/lib.rs` (no dead-code warning before the binary starts a board).
  Document in Rust that times are unsigned whole milliseconds since 1970-01-01 00:00 UTC
  (fitting UUIDv7), lengths are unsigned whole milliseconds with sub-millisecond parts
  dropped, `earliest_timestamp()` is `0`, `FakeClock::advance` stops at `u64::MAX`, and a
  deadline (`at + ttl`) that does not fit saturates to `u64::MAX` (chosen by the team). A
  caller holds `FakeClock` and can advance it or set it back (decided by the maintainer on
  2027-01-01); shared interior storage (`Arc<AtomicU64>` or equivalent) and `&self`
  receivers are chosen by the team so clones share one instant. `Clock::now` must not
  panic; a panicking clock is a defect, with decision `0025`'s defective lease-id source as
  precedent (chosen by the team). The real clock reads wall time once at start plus
  monotonic elapsed time, returning a `thiserror` error before the Unix epoch
  (`docs/reference/configuration.md`).
- **Payload:** Define concrete `Payload` (bytes plus `Option<TraceContext>`) and opaque
  `TraceContext` (`traceparent` and optional `tracestate`), carried as one unit with no
  wire parsing or inheritance (decided by the maintainer on 2027-01-01; decision `0033`).
  Dropping `Payload` only frees memory. `Board` has no payload type parameter; it may take
  a type parameter for its clock.
- **Record names:** Export `valid_record_name` as a public predicate returning `bool` per
  `docs/specs/pachinko.allium` Vocabulary (UTF-8, no normalisation, 1,024-byte combined
  limit). `valid_pocket_key` needs no function of its own; a test checks that valid
  `(p, k)` makes `valid_record_name(p, "x")` true. Keep a private validator that checks
  decision `0030`'s three steps in order (`pocket_key`, `record_key`, total length) and
  returns the first broken rule (chosen by the team). In Rust, the variant
  `InvalidRecordName` carries one opaque value with no public field (`Refusal` in
  Vocabulary). Its text names the first broken rule (decision `0030`), and it is no `Error`
  itself, because `just public-api` accepts only an enum as an error (chosen by the team).
  Across Rust and Python, decision `0030`'s order holds for what
  the message names among keys that have a UTF-8 form; if a key has no UTF-8 form, the
  message says that and may hide a second fault in the other key (chosen by the team).
- **Publish:** Implement `PublishIntoNewPocket`, `PublishShedsNothing`,
  `PublishShedsVersion`, `RefusePublishRankOutOfRange`, `RefusePublishInvalidRecordName`,
  and `RefusePublishEqualRank` (decision `0025`). The board specification puts rank range
  before name validity (`docs/specs/pachinko.allium`). In Rust, `i64` enforces
  `valid_rank`; the Python binding raises `RankOutOfRange` and lone-surrogate
  `InvalidRecordName` before calling Rust, which is the only layer holding the clock
  (chosen by the team). Validate names before pocket lookup and before reading the clock
  (decision `0026`). Only `PublishShedsVersion` reads the clock, updates `board.latest`,
  and appends a `Discard`. Return `PublishOutcome` only.
- **Read-only views and inspection seam:** Expose `board.latest()` and read-only
  `board.discards()` (whole board, creation order) without changing state (decided by the
  maintainer on 2027-01-01). Each Rust `Discard` exposes `pocket_key`, `key` (matching
  `pachinko.allium`; Python names it `record_key`), `rank`, `payload`, `reason`
  (`DiscardNeverNacked`), `shed_at`, and `expires_at`. Use the `testing` feature for
  internal inspection (pocket positions and `next_position`), with one test that fails
  without `--features testing` (`docs/reference/testing.md`).
- **What the board needs from a pocket:** Rely on `docs/reference/spec-layer-map.md`:
  `PocketWork.create` (`CreateResult`), `PocketWork.publish` (`PublishResult`),
  `PocketWork.Deterministic`, `PocketWork.PerPocketNamesAndRanks`,
  `PocketWork.ContiguousPrefixAllocation`, `PocketWork.MonotonicKeyRanks`,
  `PocketWork.NoSilentDropOnNormalReturn`, and `BoardPromises.NumbersRise`. Offer
  `board.next_position` and advance it by `used`. Make the record with
  `pocket::NewRecord::new(record_key, rank, payload)`. Call
  `Pocket::create(pocket_key, next_position, record, None)` for a new pocket, which answers
  `PocketCreated` (`pocket`, `used`), or `pocket.publish(record, next_position)`, which
  answers `PocketPublished` (`outcome`, `shed`, `revived`, `used`). `None` means that the
  pocket remembers the rank of every key. Without a pocket-queue index, `Board::publish`
  needs no `revived` branch yet (chosen by the team; slice 2 adds index updates and slice 3
  reaches the first revival). Map the pocket's `EqualRank` to the board's. Map
  `NumberOutOfRange` and the wildcard arm that `#[non_exhaustive]` asks for to an existing
  refusal, without a panic. A comment there says that `docs/reference/spec-layer-map.md`
  rules out `NumberOutOfRange` while `board.next_position` is at most `2^63 - 3` before a
  publish, and that `create` and `publish` of a pocket give no other refusal today.

### Python `Board` contract

#### Calls and properties

| Call or property | Result | Checks, in this order |
| --- | --- | --- |
| `lp.Board.start(*, clock: FakeClock, lease_ttl: timedelta \| None = None, max_consecutive_expiries: int \| None = None, max_pull_batch: int \| None = None, discard_ttl: timedelta \| None = None, dead_letter_ttl: timedelta \| None = None)` | `Board`. `None` is the same as leaving it out: the library's default | 1. Types: `TypeError`. 2. All five bounds together: `ConfigRefused` |
| `board.publish(pocket_key: str, record_key: str, *, rank: int, payload: bytes, trace_context: TraceContext \| None = None)` | `Outcome` | 1. Types: `TypeError`. 2. Rank in 64 bits: `RankOutOfRange`. 3. Record name, a key with a lone surrogate included: `InvalidRecordName`. 4. `EqualRank` |
| `board.latest` | `datetime` in UTC. 1970-01-01 00:00 until a publish sheds a version | Read-only |
| `board.discards` | `tuple[Discard, ...]`, in the order the discards were made. Each read copies all of them | Read-only |
| `lp.FakeClock()` | A clock that stands at 1970-01-01 00:00 UTC | |
| `clock.now()` | `datetime` in UTC | |
| `clock.advance(by: timedelta)` | `None`. Moves forward; stops at the largest time | Type: `TypeError`. Negative: `ValueError` |
| `clock.set(moment: datetime)` | `None`. Moves forward or back | Type, or no time zone: `TypeError`. Instant before 1970 in UTC (whatever the offset): `ValueError` |
| `lp.TraceContext(traceparent: str, tracestate: str \| None = None)` | A frozen value | Types: `TypeError`. Lone surrogate: `UnicodeEncodeError` |

A call that raises one of these errors changes nothing. `ValueError` and `TypeError` are no
`Refusal`: a refusal comes from the board's specification. The new Python representation
and binding choices here are chosen by the team; board rules such as the five bounds and
rank-before-name order come from `docs/specs/pachinko.allium`.

#### Values

| Name | Holds |
| --- | --- |
| `Discard` (frozen dataclass) | `pocket_key: str`, `record_key: str`, `rank: int`, `payload: bytes`, `trace_context: TraceContext \| None`, `reason: ShedReason`, `shed_at: datetime`, `expires_at: datetime` |
| `Outcome` | One new member, `CREATED`. Only `Board` answers it, and its docstring says so |
| `ConfigBound` (enum) | `EXPIRY_LIMIT_POSITIVE`, `PULL_BATCH_POSITIVE`, `LEASE_TTL_NON_NEGATIVE`, `DISCARD_TTL_NON_NEGATIVE`, `DEAD_LETTER_TTL_NON_NEGATIVE` |
| `ConfigRefused(Refusal)` | `broken_bounds: tuple[ConfigBound, ...]`, in the order above. Its text names them |
| `InvalidRecordName(Refusal)` | Text only |
| `RankOutOfRange`, `EqualRank`, `ShedReason` | The ones that `Pocket` has. A discard never has `ShedReason.NACKED` |

#### Rules for all of them

| Topic | Rule |
| --- | --- |
| Times | A time is a `datetime` in UTC, and a length of time a `timedelta`. Any time zone goes in |
| Parts of a millisecond | Dropped, in a time, a step of the clock and a TTL. Two steps of 500 microseconds move nothing. A TTL of -1 microsecond is still negative, and is refused |
| Times after the year 9999 | Read as `datetime.max` in UTC (a clamp on reading only, not infinite retention), so `discard_ttl=timedelta.max` keeps `discards` readable |
| Large integers in the config | Any size. `max_pull_batch=2**70` starts a board and means the largest limit there is; `-2**70` breaks its bound. No code of a subclass of `int` runs here either, so compare with `int` itself |
| `int` and `bool` | As for `Pocket`: `True` is 1, a `float` is refused |
| Payload | `bytes` only. `bytearray`, `str` and a list of numbers raise `TypeError`. Bytes come back equal; `Board` stores owned bytes and object identity is not promised |
| One object | `Board()`, copying and pickling a `Board` raise `TypeError`, and so does copying a `FakeClock` |
| Clocks | Two boards may share one clock. Only the built-in clock is read: a `now` that a subclass defines never runs |
| A lost answer | If an exception such as `RecursionError` interrupts `publish`, the board is as before the call or as after it. No version is lost: a shed one is in `discards` |

#### Binding constraints (chosen by the team)

- **`CREATED` on `Outcome`:** A separate enum would make `board.publish(...) == lp.Outcome.STALE` silently `False`.
- **No Python `Config` or `Payload` class:** Pass config fields as keyword arguments to `Board.start` and pass `bytes` with optional `TraceContext` to `publish`.
- **Where exceptions are raised:** The Python half checks the five bounds and raises
  `ConfigRefused` with its `broken_bounds`, because the bridge's helper for refusals passes
  only a text. That helper looks up a class by name in `_exceptions.py`, so every new
  refusal goes there, and a test raises each.
- **Rank before the key:** The bridge's `new_record` reads the key before the rank, as
  `Pocket` needs, so `Board` cannot use it.
- **Trace bounds:** `T108` adds no bounds to a trace context; `T70` decides where they go.
- **No GC traversal on `Board`:** `_NativeBoard` holds no Python objects, so it needs no `__traverse__` (`Pocket` still does). Update the docstrings of `Refusal`, `EqualRank`, `Outcome` and `ShedReason`, and the summary of `_types.py`, so they cover `Board` too.

## Specification and decision updates

Make these updates before writing code (do not write Allium here, and leave open questions
for the maintainer):

- `docs/specs/pachinko.allium`:
  - Vocabulary ("Payload"): state that board payloads are plain bytes plus optional trace
    context, whose drop runs no caller code (decided by the maintainer on 2027-01-01).
  - Clock section: state in the specification's own words, with no milliseconds and no Rust
    names, that a deadline that does not fit becomes the largest time, and that the clock
    always answers (a clock that fails is a defect, with decision `0025` as precedent),
    both marked "chosen by the team".
  - "Lease end" (`bd5483e:docs/specs/pachinko.allium:1654–1660`): replace "How the board
    does it is not settled yet." with the ruling that byte-and-trace payloads cannot panic
    on drop, so `PocketWork.NoSilentDropOnNormalReturn` satisfies `EveryDropIsVisible`.
  - Read-only views, `Excludes`, and open question 2: add a surface of its own for the code
    that holds the board (`context board: Board`) exposing `board.latest` and read-only
    `Discards` (whole board, creation order), with a guarantee giving creation order and
    stating that reading changes no state (decided by the maintainer on 2027-01-01;
    decision `0038`). Do not add these views to `Publishing`, `Consuming`, or
    `Timekeeping`, because putting them on `Publishing` would promise discards to every
    publisher. Narrow `Excludes` (`bd5483e:docs/specs/pachinko.allium:53`) because library
    discard reading is no longer excluded. Keep open question 2's line intact and add a
    dated note beside it: library callers may read discards (decided by the maintainer on
    2027-01-01), dead-letter listing and HTTP routes stay deferred, and decision `0038`
    already refuses replay, consuming, and revival.
- `docs/reference/spec-layer-map.md`:
  - Update row 26 (`bd5483e:docs/reference/spec-layer-map.md:26`, `PocketWork.end_hold`)
    and close the gap in row 32 (`bd5483e:docs/reference/spec-layer-map.md:32`,
    `PocketWork.NoSilentDropOnNormalReturn`): state that the board uses plain bytes plus
    optional trace context so the drop-panic exception is unreachable on the board while
    remaining stated for generic lower layers. Avoid backticked undeclared identifiers
    (checked by `scripts/check_specs.py`).
  - Section 4 (`bd5483e:docs/reference/spec-layer-map.md:70`): note that slice 1 checks
    pocket-position uniqueness and `next_position`, while slices 2 and 3 test pull order
    and exact counter values against the model (no call exposes a record's position).
- `docs/decisions/0038-shed-listing-and-new-pocket-first.md`:
  - Update Status (currently "Not in the specification yet"), add a "Changed on 2027-01-01"
    note, and update the `Listing order`, `Listing scope`, and `Public names` rows in
    "Undecided, ask the maintainer before starting" for library and Python discard listing
    (whole board, creation order, `discards`, changes no state). Keep dead-letter listing,
    HTTP routes, security updates, capacity eviction, and `new_pocket_first` deferred.
- `crates/libpachinko-py/specs/libpachinko-py.allium`, `Justfile` (`check-specs`),
  `scripts/check_specs.py` (`SPEC_GROUPS`), and `tests/scripts/test_check_specs.py`:
  - Update the title, scope, and `Excludes` (currently Pocket-only and excluding the board
    and clocks), add `value_error` to `PyError`, and scope the existing arbitrary-payload
    (`ArgumentTypes`) and lost-shed-answer (`LostAnswer`) text to `Pocket`.
  - Add the Python `Board`, `FakeClock`, `TraceContext`, `Discard`, `ConfigBound`,
    `ConfigRefused`, and `InvalidRecordName` contract, including whole-millisecond
    truncation, year-9999 readout clamping, and `Board`'s own payload and lost-answer
    guarantees. Use distinct board rule names (such as `PyBoardPublish` and
    `RefuseBoardPublishRankOutOfRange`), map both `core/PublishOutcome` and the board's
    `PublishOutcome` to `Outcome` in `PythonNames`, keep `Shed` distinct from `Discard`,
    and explain why one package answers a lone surrogate in two ways (`Board` follows
    `pachinko.allium`; `Pocket` does not judge names, so `create` and `publish` raise
    `UnicodeEncodeError`, after the types and before the range of the rank).
  - Add `docs/specs/` to the `libpachinko-py` spec group in both `Justfile` and
    `scripts/check_specs.py` while keeping `docs/specs/` checked alone, and update
    `tests/scripts/test_check_specs.py`.

## Hand-written tests (`docs/reference/testing.md`)

- **Start and config:** Bounds at limits (`1`, `0`) start without reading the clock; prove
  this with a test clock that panics if read (chosen by the team: counts no reads per
  decision `0026`) and assert `board.latest == earliest_timestamp()`. Test `ConfigRefused`
  listing every broken bound in declared order (`ExpiryLimitPositive` and
  `PullBatchPositive` in Rust via `i64`; all five bounds including `-1 µs` TTLs and
  `2**70` / `-2**70` limits in Python) and each default constant.
- **Clock, stamps, and deadlines:** `FakeClock` forward and backward steps, plus a Rust
  test proving `FakeClock::advance` stops at `u64::MAX` without panicking. Drive shedding
  publishes at readings `30`, `20`, and `40` and assert both `shed_at` and `board.latest`
  equal `30`, `30`, and `40`. Assert `board.discards` keeps creation order at equal stamps,
  including across two pockets. After advancing `FakeClock`, assert a clockless accepted
  publish (`created` or `new_key`) and a refusal leave `board.latest` at the last stamp.
  Assert exact deadlines: ordinary (`at + ttl`), zero TTL (`expires_at == shed_at`),
  sub-millisecond positive TTL (dropped to `0` ms), internal Rust overflow (`Duration::MAX`
  -> `u64::MAX`), and Python readout clamp of a finite post-9999 UTC time
  (`discard_ttl=timedelta.max` -> `datetime.max` UTC). Use the panicking test clock to
  prove start, `created`, `new_key`, and `InvalidRecordName` read no clock (decision
  `0026`). Test `pachinko`'s exported real clock monotonic advance and pre-1970 error.
- **Record names (decision `0030`):** Test the public `valid_record_name` predicate and
  unit-test the private validator for every rule in check order (`pocket_key`,
  `record_key`, 1,024 UTF-8 byte boundary with multi-byte text, no normalisation), verifying
  that `InvalidRecordName`'s message names the first broken rule and valid `(p, k)` makes
  `valid_record_name(p, "x")` true.
- **Publish and payloads:** All four outcomes and `EqualRank`; same record key in two
  pockets stays independent; signed 64-bit boundaries (`i64::MIN`, `-1`, `0`, `i64::MAX`,
  `2^53 + 1`); all 256 byte values; `TraceContext` carried untouched into `Discard` with no
  inheritance when absent (decision `0033`).
- **Counter, fork, model, and fixture:** Assert exact counter values at every step against
  the independent model (`next_position` `0 -> 2` on create, `2 -> 3` on new key, still `3`
  on supersede, stale, and every refusal, then a second pocket at position `3` with
  `next_position = 5`), `UniquePocketPosition`, and `PocketPositionsBelowNext`
  (`BoardPromises.NumbersRise`). Test `Board::clone` forking state while sharing
  `FakeClock`, one test that fails without `--features testing`, a fixed-seed `proptest`
  (`failure_persistence: None`) checking all reached invariants and exact counts after
  every step and failing if any slice-1 outcome is missed, and `just metrics` catching each
  named boundary rule on the `tests/fixtures/` violation.
- **Python tests:** Turn the canonical `Board` session into a `pytest` test. Update
  `crates/libpachinko-py/tests/test_pocket.py`: the exact list of `lp.__all__`, the members
  of `Outcome` (`CREATED` first) and of `ConfigBound`, and the base class of the new
  refusals. The Rust test `the_python_tests_pass` runs every Python test but
  `test_smoke.py`, so they count for the coverage of the bridge, which needs no second set
  in Rust. Test the two cases the session cannot see:
  (1) discard creation order interleaved across two pockets, and (2) one call combining
  rank overflow with each kind of bad name (including
  `board.publish("p", "\ud800", rank=2**63, payload=b"")` raising `RankOutOfRange`), then
  repeating the same bad name with an in-range rank to get `InvalidRecordName`, asserting
  unchanged state and `board.latest`. Test every row of "Python `Board` contract",
  including repeated `advance(timedelta.max)` reading as `datetime.max` UTC, `set` across
  the 1970 UTC boundary with non-zero offsets, and a Hypothesis `gate`-profile stateful
  model.

## What later slices take over

- **Slice 2:** Private index-only `PocketQueue` (`IndexMatchesPositions`) and its updates
  in `publish` (with `revived` hook), `StartLeaseFacility` (`last_lease_id`), `LeaseIds`
  trait, fake, and real UUIDv7 source, what a cloned board does with lease ids,
  `pull`/`renew`/`release` (nonempty), deferred `superseded` (`shed = null`), and pull
  record order plus exact counter checks against the model (`OldestSlotNewestPayload`,
  `PocketWork.MonotonicKeyRanks` hand-out half).
- **Slice 3:** `ack`/`nack`, dead letters, completing `release` (`Place.move` with records
  left and idling with none, covering all six per-record reconciliation cases), first idle
  pocket and `revived` publish path, and `RefusePublishEqualRank` against a remembered rank.
- **Slice 4:** `tick` (`TickMovesTimeOn`, `DiscardDecays`, `DeadLetterDecays`), lease
  expiry (`Place.keep` and `Place.park`), parking, parked revival, and closing
  `pachinko.allium`.
- **Post-MVP:** HTTP shed-listing routes, dead-letter listing, `new_pocket_first`
  (decision `0038`), capacity eviction (`NeverRefusedForCapacity`), seeing a parked pocket,
  and deleting a pocket.

## Files touched

| File | Change |
| --- | --- |
| `docs/specs/pachinko.allium`, `docs/reference/spec-layer-map.md`, `docs/decisions/0038-shed-listing-and-new-pocket-first.md` | Board spec, layer map, and decision `0038` updates above |
| `crates/libpachinko-py/specs/libpachinko-py.allium` | Python `Board` and `FakeClock` contract and `Pocket`-scoped edits above |
| `Justfile`, `scripts/check_specs.py`, `tests/scripts/test_check_specs.py`, `docs/reference/quality-gates.md` | Spec group for `libpachinko-py`, `test-doc-default`, and named `metrics` fixture check |
| `Cargo.toml`, `Cargo.lock` | `proptest`/`thiserror` comments; relock via `just lock` (with leave) |
| `crates/libpachinko/Cargo.toml`, `src/*.rs`, `tests/*.rs` | Rust `Board` slice 1, `Clock`, `FakeClock`, `testing` seam, and tests |
| `crates/pachinko/Cargo.toml`, `src/*.rs` | `thiserror` and exported real clock with doc example and tests |
| `rustqual.toml`, `tests/fixtures/` (new) | First `[[architecture.pattern]]` rules for `libpachinko` and violation fixture |
| `crates/libpachinko-py/src/*.rs`, `crates/libpachinko-py/python/libpachinko/*.py`, `crates/libpachinko-py/python/libpachinko/_native.pyi`, `crates/libpachinko-py/tests/*.py` | Python `Board`, `FakeClock`, `TraceContext`, `Discard`, `ConfigBound`, exceptions, `Outcome.CREATED`, docstrings, `test_pocket.py`, stubs, and tests |
| `AGENTS.md`, `docs/explanation/architecture.md`, `docs/explanation/tick-order.md`, `docs/project/repository-map.md`, `docs/README.md`, `docs/explanation/specifications.md`, `docs/reference/testing.md`, `CHANGELOG.md` | Remove the stub wording for `libpachinko` and `pachinko` (the `pachinko` binary still only prints its version); in `architecture.md`, also correct "None exists yet" (effects) and the `just metrics` rule that is still to come; in `repository-map.md`, add the new fixture; update `bd5483e:docs/explanation/tick-order.md:38,40–43` and `bd5483e:docs/reference/testing.md:47` for visible discard creation order; keep `AGENTS.md` under 300 words |

## Steps

Keep `just check` green at each commit:

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 (`just initialize`, baseline `just check`).
2. Apply the specification, layer-map, decision `0038`, and spec-gate updates above (plus
   `docs/reference/quality-gates.md`); run `just check` and commit.
3. Wire manifests, get leave and run `just lock`, then implement the Rust core in
   `crates/libpachinko`, the exported real clock in `crates/pachinko`, `Justfile`
   (`test-doc-default` and named `metrics` fixture check), and `rustqual.toml` plus its
   fixture in one commit; run `just check` and commit.
4. Implement the Python `Board` contract above in `crates/libpachinko-py` (including
   `ConfigBound`, `crates/libpachinko-py/python/libpachinko/_native.pyi`, updated
   docstrings, `test_pocket.py`, and all Python tests); run `just check` and commit.
5. Update the listed handbook pages and `CHANGELOG.md`, reconcile obligations via
   `just plan-spec` for `pachinko` and `libpachinko-py` (recording
   `N obligations, M covered, K uncovered` with reasons in hand-back notes), run
   `just check`, and run the §14 review before asking to push.

## Acceptance criteria

- Updated specs, layer map, and decision `0038` match the four 2027-01-01 rulings and team
  policies, pass `just check-specs`, and keep `docs/specs/` checked alone.
- `crates/libpachinko` and `crates/pachinko` implement slice 1 and the exported real clock,
  passing `just effects`, `just public-api`, `just test-doc-default`, and `just metrics`
  (with every new architecture rule proven to fire by name on the fixture).
- Every hand-written Rust and Python test above passes, `just check` passes with a clean
  worktree, `AGENTS.md` stays under 300 words, and hand-back notes record `propagate`
  counts for `pachinko` and `libpachinko-py`.

## Review

One checkpoint after `just check` is green and before asking to push: Sol takes
`conformance` and Neon takes `breakage`, with outputs under `ai_tmp/review/T108-1/`. Follow
the parallel launch procedure in `.scratch/tickets/CONVENTIONS.md` §14.

## Verification

`just check-specs`, `just check-agents`, `just test`, `just effects`, `just public-api`,
`just test-doc-default`, `just metrics`, `just py-lint && just py-typecheck && just py-test`,
then `just check`.

## Hand-back notes

The code is final at commit `3ab38a6`. The commits after it change only this ticket. All results below
are from that commit, except the baseline and the size of the first build.

- **Baseline:** `just check` at `f9ae408`, before any edit, was green: 77 Rust tests, and 242 and 115
  Python tests.
- **Commits**, from `f9ae408`: `00ef0fb` (specifications, layer map, decision `0038`, spec gate),
  `1d0cd3c` (Rust board, real clock, boundary rule), `82dabad` (Python), `f289bda` (handbook),
  `4a9fb37` (two gaps in the tests), `42548ce` (the rebuild), `8c5c61f` (findings of the first
  review), `c485abc` and `2002656` (findings of the second) and `3ab38a6` (findings of the third). The
  others change only this ticket.

### Allowed by the maintainer on 2027-01-02, by question dialog

- One run of `just lock`. `Cargo.lock` gained six lines, under `libpachinko` and `pachinko`. No package
  is new and no version moved.
- One sentence in decision `0012`, which is outside "Files touched". It said that module boundary rules
  "will return".
- Three review rounds, in place of the one checkpoint that this ticket names.

### Two builds

The maintainer asked for a rebuild after the first complete build, as in `T106`. The code of the first
build was deleted, and the second was written from empty files. It keeps the specifications, the public
interface and the tests. The first build ends at `f326079`, and both are in this branch.

| | First | Second |
| --- | --- | --- |
| An accepted publish | changes the board in one way if it makes the pocket, and in another if not | ends in one step, for both |
| Judging a record name | a function for each key, one for a segment and one for the length | one function judges the segments of both keys |
| Modules of `libpachinko` | seven | five: what a publisher gives and gets back is one module |
| `FakeClock` in Python | a Python class around a native one. Both halves turned milliseconds into Python times | the native class. Times cross as `datetime` and `timedelta`, and only the bridge converts them |
| The five settings in Python | limits and lengths each checked in their own way | one pass over one table |
| A `TypeError` for a key | names an argument of the bridge, `name` | names `pocket_key` or `record_key` |
| Lines of code added, without tests and comments, at `f326079` and `3ab38a6` | 697 | 663 |

Tests that changed for the second build, in `crates/libpachinko-py/tests`:

- The object that is not a clock has a `now` of its own. It used a private attribute that is gone.
- The signatures of `advance` and `set` are read from a clock, because Python calls `self`
  positional-only for a native method. Both are also called by keyword once.
- The text of a `TypeError` for a setting names the setting.
- New: an object that only behaves like a `datetime` is no moment.

### Differences from this ticket

- **No rules for a Python board.** The ticket asks for distinct rule names in `libpachinko-py.allium`,
  such as `PyBoardPublish` and `RefuseBoardPublishRankOutOfRange`. `pachinko.allium` already has every
  check of a start and a publish, in Python's order, and a copy could drift from it. The surfaces
  `PyBoardCreation` and `PyBoardAccess` provide `boards/Start()` and `boards/Publish(...)`, and say what
  Python adds. The clock has rules, because no other file has them. The team that wrote the ticket has
  no objection.
- **`ConfigBound` in Rust has two variants**, the two that a Rust caller can break. Python has all five.
- **The five defaults** share one test, with an assertion for each, where the ticket asks for a test each.

### Choices of the team, not the maintainer's

- **State.** A `Board` has its config, its clock, `next_position`, `latest`, its pockets by key, and its
  discards in the order they were made. A publish checks the name, makes one call on the pocket, reads
  the clock if a version was shed, and only then changes `next_position`, `latest` and the discards.
- **`NumberOutOfRange`** of a pocket becomes `EqualRank`, one of the two refusals that exist. The layer
  map rules the case out below the counter's limit. Past the limit the counter saturates, so nothing
  panics.
- **The boundary rule** `only_lib_uses_board` forbids `crate::board`, `super::board` and the same type
  through the crate root. It also covers `crates/libpachinko-py`, on purpose. `just metrics` compares
  all that `rustqual` says about the fixture with the tags in it, line by line.
- **The `testing` seam** is two methods: `next_position` and `pocket_positions`.
- **A clone of a `Board`** has a clone of its clock, so the clock decides whether the two share their
  time. The clones of both clocks that exist do. Each board keeps its own `latest`.
- **No subclass of `TraceContext`.** A discard gives back a `TraceContext`, which no object of a subclass
  is equal to. So `Board.publish` raises `TypeError` for one.
- **Limits of any size.** The Python half checks that a limit is at least 1. After that, one that does
  not fit in 64 bits is too big, and the bridge takes the largest.
- **Exceptions.** The bridge raises every refusal but `ConfigRefused`, which the Python half raises
  because it carries `broken_bounds`.

### Limits

- Four of the five settings are stored and nothing reads them before slices 2 to 4. A bridge that mixed
  up `lease_ttl` and `dead_letter_ttl`, or the two limits, would pass every test today.
- A clock that panics during a publish that sheds a version loses that version. The specification calls
  such a clock a defect. No clock in this repository panics.
- The boundary rule matches the text of a path. One through `use crate as root;` or `super::super` gets
  past it, and is for code review to find.
- A subclass of `FakeClock` whose `__init__` takes arguments needs a `__new__` that takes them too, as
  for any native class. The specification promises nothing about it.

### Obligations

- `pachinko`: 261 obligations, 68 covered, 193 uncovered.
- `libpachinko-py`: 81 obligations, 76 covered, 5 uncovered.

Rust cannot pass a rank out of range or a negative TTL, so Python tests cover these four refusals:

| Refusal | Test |
| --- | --- |
| Rank out of range | `test_the_rank_is_checked_before_the_name` in `test_board.py`, and `test_board_model.py` |
| `lease_ttl`, `discard_ttl` or `dead_letter_ttl` below 0 | `test_each_bound_is_broken_alone`, a row for each, and `test_a_refused_start_names_every_broken_bound_in_order`, in `test_board.py` |

| Uncovered in `pachinko` | Count | Reason |
| --- | --- | --- |
| Leases, holds, pulls, marks, dead letters, lapses, the tick, `StartLeaseFacility`, and the states of a pocket other than queued | 178 | Slices 2 to 4 |
| `value-equality` and `entity-fields` of `ShedVersion`, `CreateAnswer` and `PublishAnswer`, and `surface-exposure.PocketBoundary` | 7 | The board shows none of them. They are values of `crates/pocket`, whose tests cover them |
| `surface-actor`, for each of the six surfaces | 6 | Surface names no actor, or nothing calls it yet (`Consuming`) |
| `rule-failure.StartDeployment.1`, `rule-failure.RefuseStartInvalidConfig.1` | 2 | `Boards.count = 0`: each `Board::start` is a deployment of its own, so there is no second start to refuse |

Uncovered in `libpachinko-py`: `surface-actor` for its five surfaces, which name no actor.

The planner lists nothing for a guarantee or a black box. These have tests of their own:

| Guarantee or black box | Test |
| --- | --- |
| `DiscardsInCreationOrder` | `discards_keep_the_order_they_were_made_in` in `tests/board.rs`, its twin in `test_board.py`, all models |
| `ReadingChangesNothing` | all models, which read everything after every step |
| `EveryDropIsVisible`, as far as a publish goes | all models, which compare every discard whole |
| `BoardPromises.NumbersRise` | `tests/model.rs`, with exact numbers |
| `valid_record_name` and its order | the unit tests of `record_name.rs`, `tests/record_name.rs`, and `nothing_normalises_a_record_key` in `tests/board.rs` |
| `StartArguments`, `PublishArguments`, `TraceContextText` | `test_arguments.py`, `test_board.py` |
| `TimesInPython`, `OneObjectPerBoard`, `BoardPayloads` | `test_board.py` |
| `BoardLostAnswer` | `test_lost_answer.py`, at every moment of a publish that supersedes, is stale, or makes a record or a pocket |

### Verification

| Command | Exit | Result |
| --- | --- | --- |
| `just check` | 0 | "All checks passed and the worktree is unchanged."; line coverage 98.42%, and 93.83% and 97.30% for the two new bridge files, `board.rs` and `clock.rs` |
| `just test`, in it | 0 | "103 tests run: 103 passed, 0 skipped"; one of them runs the Python tests |
| `just py-test`, in it | 0 | "242 passed" (`record-queue-py`) and "210 passed" (`libpachinko-py`) |
| `just metrics`, in it | 0 | "metrics: each boundary rule fires on tests/fixtures/metrics-violation" |
| `just public-api`, in it | 0 | "verified libpachinko, pachinko, record-queue, pocket and 6 fixture probes" |
| `just effects`, in it | 0 | passed |
| `just check-specs`, in it | 0 | 1, 2 and 4 files, each with 0 errors, 0 warnings, 0 info and 0 findings |
| `just check-agents`, in it | 0 | "check-agents: all checks passed"; `AGENTS.md` has 238 words |

**Faults were planted in scratch copies** to see the tests fail:

- `just mutants --package libpachinko --package pachinko`: "57 mutants tested in 62s: 44 caught, 13
  unviable".
- By hand, one at a time: 24 in `libpachinko`, 28 in the bridge and 35 in the Python half. 85 of the 87
  were caught. The other two are in the Python half:
  - `lease_ttl` and `dead_letter_ttl` in the wrong order, which nothing reads (see "Limits").
  - A fault built around one test of `test_lost_answer.py`: for the payload of that test only, a publish
    also puts a second record into the new pocket. Only a publish of that second key would show it, and
    the test makes none. The random walks look at every key, but never send that payload.
- `just metrics` with each of these: exit 1 each time.
  - In `rustqual.toml`: each of the four prefixes dropped, a prefix misspelt, the rule renamed, a second
    rule that nothing breaks, and no rule at all.
  - In the fixture: another finding, and a file that does not parse.
  - In `libpachinko`: `clock.rs` using the board.
- Without `--features testing`, `the_tests_of_the_inspection_seam_are_compiled` fails.

Both random walks fail if they miss an outcome or a refusal of a publish.

### Reviews

Three rounds, in place of the one checkpoint of §14, as the maintainer allowed: correctness;
architecture and simplicity; and every line of the diff. All three were on the second build.
Builder: Claude Code, Claude Opus 5.6. Triage: a separate Claude Opus 5.6 session that neither wrote
nor reviewed the change. Sol and Neon judged each other's findings and Copilot's in each round, and
started the first and the third with an empty context.

| Reviewer | Model | Round 1 | Round 2 | Round 3 |
| --- | --- | --- | --- | --- |
| Codex CLI (Sol) | `gpt-6.2-sol`, high | conformance | simpler code | a ledger of every line |
| Antigravity CLI (Neon) | Gemini Neon, high | breakage, with planted faults | architecture | a ledger of every line |
| GitHub Copilot CLI | Claude Sonnet 5.5, by reading only | its own `/review` | needless code | its own `/review` |

Round 1, at `1a8839d` (`ai_tmp/review/T108-1/verdicts.md`). Nobody found a fault in `Board::publish`.

| Finding | Severity | Verdict and reason |
| --- | --- | --- |
| `FakeClock.set` ran the `-` of a `datetime` subclass, and could set a wrong time or one before 1970 | high | Valid. `datetime` itself subtracts now |
| A subclass of `TraceContext` was accepted and came back unequal | high | Valid. `publish` refuses one |
| No test saw `TraceContext` or `Discard` lose `frozen`, or `SystemClock::start` not read the wall time | high | Valid. Tests added |
| The test of an interrupted publish never made a pocket | medium | Valid. Added, with a trace context in each case |
| `just metrics` missed a rule whose name is written in single quotes | medium | Valid. A TOML parser reads the names |
| `use crate as root;` and `super::super` get past the boundary rule | medium | Valid in part. The limit is stated, because a list of prefixes is never complete |
| An object with a forged `__class__` passed for a clock; two claims were too wide; a text spoke of a "Rust Duration" | low | Valid. Corrected |
| `Board::clone` clones the clock in place of sharing one | high (Sol), medium (Neon) | No change. The team that wrote the ticket meant this |
| No rules for a Python board | low | No change. See "Differences from this ticket" |
| `record_name::check` looks at every rule before it answers | low | The same answers. Changed in round 2, to be simpler |
| Copilot 1 to 3: a comment on a panicking clock, the refusal for `NumberOutOfRange`, a sentence in decision `0012` | low | No change. All three are true, or asked for by this ticket |

Round 2, at `38c49fd` (`ai_tmp/review/T108-2/verdicts.md`): nobody wants the parts divided differently.

| Proposal | Verdict and reason |
| --- | --- |
| Early returns in `record_name::check` | Accepted |
| One file in the fixture of `just metrics`, in place of six | Accepted |
| Discards cross the bridge without a clone of each | Accepted |
| A table of settings keyed by bound in `Board.start` | Accepted, then taken back: it was longer, and no longer caught two limits that change places |
| The direction of the dependencies on one page, in place of two | Accepted |
| Cut five tests whose faults the models catch too | Rejected. This ticket asks for each of these examples |
| Copilot: one function for the text of a `ShedReason`; no type check in `TraceContext` | Rejected. The first fails `just metrics`. The second would put the encoding before the types |

Round 3, at `581710d` (`ai_tmp/review/T108-3/verdicts.md`): both ledgers cover all 50 files and keep
every line of the library.

| Finding | Severity | Verdict and reason |
| --- | --- | --- |
| A test with `Duration::MAX` could not see milliseconds that are cut off | medium | Valid. Another length shows it |
| `just metrics` passed with a fixture file that does not parse | medium | Valid, and refused by mistake in round 1. It fails now |
| `isinstance` believed a forged `__class__` in two more places | low | Valid. Corrected |
| A `str` subclass with its own `==` can make a returned trace context unequal | low | Valid in part. `BoardPayloads` now promises the same text, and no more |
| One test and one helper method that nothing needed, and three sentences | low | Valid. Cut, or corrected |

Sol and Neon checked the fixes of their own findings in the first and the third round, by planting the
same faults again: all are caught, at `38c49fd` and `3ab38a6`.
