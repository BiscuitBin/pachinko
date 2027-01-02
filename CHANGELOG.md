# Changelog

All notable changes to this project are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this
project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

Each crate has its own unreleased section and versions. Release headings name the crate
and version, dated on the UTC day its tag is pushed. The release process is described in
[Maintenance](docs/operations/maintenance.md#cut-a-release).

Nothing had been released when the earlier implementation was removed
([decision 0037](docs/decisions/0037-clean-slate.md)), so its entries were removed too.
They stay in Git history at commit `aa5ca5b`.

## libpachinko [Unreleased][libpachinko-unreleased]

### Added

- The behavioural specification of the board, its leases and its clock,
  `docs/specs/pachinko.allium`. The library implements the start and the publish. A version that
  loses on rank is a discard, and `discard_ttl` sets when it is due to decay.
- The specification now remembers the rank at which a key last left its pocket, with no limit on
  how many it remembers. While the key has no record, a publish at a lower rank is stale and one
  at the same rank is refused. To put a dead letter back, publish it at a higher rank than the
  key's stored or remembered one.
- The specification is split into the board and the pocket, which has a crate of its own. A pocket
  is now held, where it was leased. The board's file also orders the pockets. It imports no other
  specification, and says itself what it needs from a pocket. What a consumer or a publisher sees
  does not change.
- `Board`, which starts with a `Config` and a clock. `publish` checks the record name, makes a
  pocket for a new pocket key, and answers `Created`, `NewKey`, `Superseded` or `Stale`, or refuses
  with `InvalidRecordName` or `EqualRank`. `discards` shows the versions that lost, in the order
  they were made, and `latest` the board's time. Nothing removes a discard yet.
- `Clock`, the trait that a board reads the time from, and `FakeClock`, which its holder moves.
- `valid_record_name`, which says whether a pocket key and a record key name a record.
- An Apache-2.0 library, with its version in `version()`.

## libpachinko-py [Unreleased][libpachinko-py-unreleased]

### Added

- Scaffolding for the Python package `libpachinko`, with `version()`.
- The specification of the Python `Pocket`, `crates/libpachinko-py/specs/libpachinko-py.allium`:
  its calls, the order of their checks, their results and the exceptions they raise.
- `Pocket`, one pocket with the calls of the `pocket` crate. `Pocket.create` makes one, and it
  cannot be copied or pickled. Each refusal is an exception under `LibpachinkoError`, and the
  answers are frozen dataclasses.
- `Board`, with `Board.start`, `publish`, `latest` and `discards`, and the `FakeClock` that it reads.
  A payload is `bytes`, with an optional `TraceContext`. A start can raise `ConfigRefused`, which
  lists every broken `ConfigBound`, and a publish `RankOutOfRange`, `InvalidRecordName` or
  `EqualRank`. `Outcome` has a new member, `CREATED`.

## pachinko [Unreleased][pachinko-unreleased]

### Added

- An Apache-2.0 binary that prints `pachinko <version>` and exits. It serves nothing yet.
- `SystemClock`, the real clock: the wall time at its start and the time that has passed since. It
  does not start if the machine's clock stands before 1970.
- A container image, built with `just image` and not published.

## pocket [Unreleased][pocket-unreleased]

### Added

- Scaffolding for the library of one pocket, with `version()`.
- The specification of a pocket, `crates/pocket/specs/pocket.allium`: one call to publish, which
  also creates or revives a pocket and answers how many numbers it used; one call to end a hold,
  which keeps the place, moves the pocket or parks it; and named refusals for a call that does not
  fit the pocket's state.
- `Pocket`, one pocket as its specification has it. `Pocket::create` makes one with its first
  record, and `publish` adds or raises a record, or revives an idle or a parked pocket. Both take a
  `NewRecord` and the next free number, and answer how many numbers they used.
- `Pocket::pull`, `ack` and `nack` hold and mark records, and `end_hold` keeps, moves or parks the
  pocket. It returns the pocket's fate with the versions this shed. If dropping a payload panics
  there, only that answer is lost.
- `Refusal`, the one error of every call. A refused call changes nothing.

## record-queue [Unreleased][record-queue-unreleased]

### Added

- Scaffolding for the single-pocket record queue library (working placeholder name), with
  an isolated specification directory under `crates/record-queue/specs/` and `version()`.
- The specification of the record queue: publish and supersede, the held set, ack and nack,
  and the six ways a held record can end.
- `RecordQueue`, which publishes versions and reports which keys have a record. A higher
  rank replaces the stored version, a lower one is shed as stale, and an equal one is
  refused. Each shed version is returned to the caller.
- `RecordQueue::pull` hands out queued records in order and opens a held set for them.
  `open_held_set` and `held_records` show what is held. A version published over a held record
  waits behind it, and a higher rank replaces the waiting version.
- `RecordQueue::pull_more` hands out more queued records into an open held set, and returns only
  those.
- `RecordQueue::ack` and `RecordQueue::nack` mark a held record, and a nack can carry a note.
  A repeat changes nothing, and the other mark is refused.
- `RecordQueue::end` ends a held set and returns the versions this sheds. An acked version is
  consumed and a nacked one is shed. An unsettled one is queued again at its old position, or shed
  if a newer version waits behind it. The newer version is queued: at the old position behind an
  unsettled one, and behind a marked one where the first to wait arrived. A held set that has
  ended, or that another queue opened, is refused.
- `RecordQueue` remembers the rank at which each key last left it. A later publish of that key at a
  lower rank is stale, and one at the same rank is refused. `RecordQueue::remembered_key_count` is
  the number of keys remembered. `RecordQueue::with_rank_memory` takes a `RankMemoryKind`; the only
  one now, `EveryKey`, never forgets a key and is the default.

## record-queue-py [Unreleased][record-queue-py-unreleased]

### Added

- Scaffolding for PyO3 Python bindings (`record_queue`), PEP 484 stubs, `pytest` smoke
  tests, and `just` recipes (`py-build`, `py-shell`, `py-lint`, `py-typecheck`, `py-test`).
- The specification of what the Python interface adds to the record queue.
- `record_queue.RecordQueue` supports `publish(key, *, rank, payload)`, `len(queue)`, and
  `key in queue`. Publish can raise `EqualRank` or `RankOutOfRange`.
- `queue.pull(limit=None)` returns a `HeldSet` of `HeldRecord`s, and `queue.held` is the open
  one. A pull raises `AlreadyHeld` while a held set is open; one that takes no record opens
  none.
- `held.pull(limit=None)` holds more records in an open `HeldSet`, and returns a list of only
  those. It raises `HeldSetEnded` if the set has ended.
- `held.ack(key)` and `held.nack(key, *, note=None)` mark a held record, and so do `record.ack()`
  and `record.nack(*, note=None)`. They can raise `RecordNotHeld`, `MarkConflict` or `HeldSetEnded`.
- `held.release()` ends a held set and returns an `Ended`, which lists the versions it shed: the
  nacked ones in `dead_letters`, and the unsettled ones that a newer version waited behind in
  `superseded`.
  Releasing again returns the same result, and `held.ended` reads it. While the set is open,
  `held.ended` raises `HeldSetOpen`.
- `RecordQueue(on_shed=...)` takes a callable. It normally gets each shed version, in order, after
  `publish` or `held.release()` has changed the queue, though an interrupting exception can skip a
  call while leaving the queue correct. An `Exception` from it does not stop the later calls;
  `OnShedFailed` is raised if every call was made and at least one raised an `Exception`, with
  `failures` pairing each failed version with its error. Any other `BaseException` skips the later
  calls and propagates instead.
- `HeldSet` is a context manager: a `with` block releases the set on exit, and skips release if the
  set has already ended. If the block raised an `Exception` and `on_shed` also failed,
  `OnShedFailed` is raised with the block's error as its `__cause__`. If the block raised another
  `BaseException`, that stop is re-raised, with a note when `on_shed` failed unless the stop
  refuses one. A stop from `on_shed` propagates instead, chained over the block's error in
  Python's usual way. As with `release()`, an exception that interrupts the exit can replace that
  outcome and skip `on_shed`, while leaving the set either open or ended.
- A queue remembers the rank at which each key last left it, so a later publish at the same or a
  lower rank cannot bring the key back. `RecordQueue(rank_memory=...)` takes a `RankMemory`; the
  only one now, `RankMemory.EVERY_KEY`, never forgets a key and is the default.
  `queue.remembered_key_count` is the number of keys remembered.

[libpachinko-unreleased]: https://github.com/BiscuitBin/pachinko/commits/main/
[libpachinko-py-unreleased]: https://github.com/BiscuitBin/pachinko/commits/main/
[pachinko-unreleased]: https://github.com/BiscuitBin/pachinko/commits/main/
[pocket-unreleased]: https://github.com/BiscuitBin/pachinko/commits/main/
[record-queue-unreleased]: https://github.com/BiscuitBin/pachinko/commits/main/
[record-queue-py-unreleased]: https://github.com/BiscuitBin/pachinko/commits/main/
