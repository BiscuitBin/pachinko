---
id: T100
title: "Research options for retaining a key's highest rank after its record leaves"
status: done
depends_on: [T97]
parallel_with: []
branch: tickets/t100-highest-rank-research
estimated_size: L
---

# T100: Research options for retaining a key's highest rank after its record leaves

## Context

On 2026-12-31 the maintainer asked for research on options for retaining the highest rank
observed for each key, so that lower-rank versions do not get through even after a queue
has emptied. Follow `.scratch/tickets/CONVENTIONS.md`.

**Maintainer rulings (2026-12-31):**

- Cover both `record-queue` (with `record-queue-py`) and `libpachinko`
  (`docs/specs/pachinko.allium`).
- ~~Keep nacked keys and equal ranks open for the research to compare.~~ *(Replaced on
  2026-12-31 by the six rulings below.)*
- Deliver design analysis, a primary-source web survey of prior art, and a throwaway Rust
  memory benchmark that is never merged (`depends_on: [T97]`).
- Leave false rejections open: cover structures that can wrongly reject a valid record
  beside exact ones, state the risk and its size for each, and do not decide.
- **Promise, semantics, and rank comparability (ruled 2026-12-31):** "from the consumer's
  perspective, and this is all consumers of a given queue, the ranks for a given key
  should be strictly monotonically increasing." And: "from the Q consumer's perspective,
  it should be indistinguishable as to whether or not there's still a record for a given
  key within the queue or not. Same thing is true for the publisher ... whether the queue
  is now empty after having previously had records for a given key, or still has records
  for a given key, it should still operate the same in regards to accepting or rejecting
  published records for a given key at a given rank."
  1. One history per key across the whole queue (in `libpachinko`, one pocket) and all its
     consumers.
  2. A nacked record counts as provided.
  3. After a key has left, publishing at an equal rank is refused (`EqualRank`), matching
     live records; replaying a nacked payload therefore needs a higher rank.
  4. After a key has left, publishing at a lower rank is shed as stale, matching live
     records.
  5. Handing out an unsettled record again at its own rank is not a new version and is
     allowed: "Strictly increasing then applies to each new version of a key. Handing back
     the same unfinished record isn't a new version."
  6. "Ranks are not comparable between keys!" No option may compare ranks of different
     keys. *(Under our reading — not the maintainer's own words — two keys may not share
     one stored rank either.)*
  7. **Correctness must not depend on a clock (ruled 2026-12-31):** "Absolutely not. This
     is a terrible idea. It completely misses the point of doing the version ranks ... we
     should avoid using the wall clock for anything that concerns correctness. If we ever
     use the wall clock, it'll be purely for information purposes and maybe observability
     only, not queue mechanics and correctness." *(Under the wider reading taken for this
     research — not the maintainer's own words — forgetting by elapsed time is ruled out
     too, leaving count- or byte-bounded retention driven solely by queue events.)*
- **Lateness goal (2026-12-31; used as a planning estimate to choose the limit, not part
  of the queue's promise):** "At min seconds/minutes. Ideally we would also handle days or
  more, but we will need to consider trade offs." (No new-keys-per-second figure set.)

These rulings say what the queue should do. How far a queue with limited memory can keep
to them is what the report answers.

**Ticket proposals (not rulings):** report path `.scratch/research/highest-rank/`; one
research ticket (a separate ticket decides); a short restart-durability note per option
(neither required nor excluded by the maintainer); and the starting-point options below.

## The problem today

A key's rank is forgotten earlier than when a whole queue or pocket empties. Today rank
lives only on a live `Record` (`crates/record-queue/specs/record-queue.allium`,
`crates/record-queue/src/queue.rs`, `docs/specs/pachinko.allium`). In both specifications,
only two rules remove a `Record` (`not exists record`), both inside `Freed` when
`deferred_position = null`: `ConsumeAckedRecord` (acked) and `DeadLetterNackedRecord`
(nacked). That removes the key even while other keys stay queued; an emptied record queue
or `idle` pocket is simply the case where every record has left. Once removed, both a
lower rank (otherwise `DropStalePublish`) and an equal rank (otherwise
`RefusePublishEqualRank`) hit `PublishNewKey` and are accepted as `new_key`.

```python
import record_queue as rq

q: rq.RecordQueue[str] = rq.RecordQueue()
q.publish("k1", rank=5, payload="v5")
q.publish("k2", rank=1, payload="other")
held = q.pull(limit=1)  # holds k1@5; k2 stays queued
held.ack("k1")
held.release()  # ConsumeAckedRecord removes k1; len(q) == 1

late = q.publish("k1", rank=3, payload="v3")  # lower rank accepted as NEW_KEY
assert late.outcome is rq.Outcome.NEW_KEY and late.shed is None
assert [(r.key, r.rank) for r in q.pull()] == [("k2", 1), ("k1", 3)]
```

Publishing `("k1", rank=5, payload="v5")` after `held.release()` also returns `NEW_KEY`
instead of raising `EqualRank`. In `docs/specs/pachinko.allium`, both rules also fire on
lease expiry (`LeaseLapses` under `MarksStandHoweverLeaseEnds`), `PublishNewKey` ignores
`Discard` and `DeadLetter`, and when a pocket becomes `idle` (or `parked` at
`max_consecutive_expiries = 1`) a late lower or equal rank revives it via `PocketTouched`.

**Why it matters:** publishers retry and reorder writes, and callers rely on rank order so
consumers do not regress downstream state. Today that shield disappears as soon as a fast
consumer finishes a key and ends its hold or lease.

### Constraints

- `record-queue` has `NoEffects`, no clock, pure `std`, `unsafe_code = "forbid"`, and
  plain caller values (`crates/record-queue/specs/record-queue.allium`,
  `docs/decisions/0041-record-queue-crate-and-python-bindings.md`, `Cargo.toml`).
- `record-queue-py` exposes `len(queue)`, `key in queue`, `EqualRank`, and `on_shed`
  (`crates/record-queue-py/specs/record-queue-py.allium`).
- `libpachinko` has `Tick`, 12-hour default shed TTLs, persistent `idle`/`parked` pockets,
  and `NeverRefusedForCapacity` (`Discard` then `DeadLetter`; never a `Record`)
  (`docs/specs/pachinko.allium`).
- `libpachinko` targets O(log N) pocket work at 100,000 pockets
  (`docs/decisions/0023-pocket-order.md`); idle-pocket heap multiplies across pockets
  (`.scratch/research/queue-prototypes/README.md`).
- Operators replay shed payloads by publishing again against the stored rank
  (`docs/decisions/0038-shed-listing-and-new-pocket-first.md`).

## Non-goals

- No edit under `crates/`, `docs/`, or any specification, manifest, or lockfile on the
  ticket branch, and no decision record.
- No option treated as decided; label any researcher recommendation as such.
- Do not push the benchmark branch without approval, and do not install or run surveyed
  external systems.

## Questions the research must answer

1. **Semantics:**
   - Should `DeadLetterNackedRecord` update the remembered rank or only
     `ConsumeAckedRecord`, and how does each fit Decision 0038 replay?
   - When `rank = R` arrives after a record leaves, should it refuse (`equal_rank`), shed
     (`stale`), or accept (`new_key`)? What changes for retries, `on_shed`, and
     `PocketTouched`?
   - Does `rank < R` always act like `DropStalePublish`?
   - Do remembered ranks affect `len(queue)`, `is_empty()`, `contains_key`/`key in queue`,
     `keys()`, `IdleHasNoRecords`, or `QueuedHasRecords`?
2. **Memory cost and forgetting:**
   - How does memory grow for keys that never return versus reused keys, in one deep queue
     and across many `idle` pockets?
   - What may be forgotten and when (never, count/byte cap, TTL, arrival window, rank
     floor, caller prune, or `NeverRefusedForCapacity`)?
   - For each lossy structure, what false rejection can occur, how large is its rate
     (formula and measured), and can a caller detect it?
3. **Layer fit:**
   - How does each option fit `record-queue`'s `NoEffects` and pure `std` rules, and
     `record-queue-py`'s API (`on_shed`, `payloads()`, `notes()`)?
   - How does each fit `libpachinko`'s `Pocket` lifecycle, `Tick`, `NeverRefusedForCapacity`
     reclamation order, and 100,000-pocket scale?
   - Should retention be always-on or opt-in per record queue or deployment?
4. **Prior art (primary sources):**
   - How do comparable systems (starting ideas: Kafka idempotent producers, KIP-889,
     compacted tombstones; Cassandra `gc_grace_seconds`; Elasticsearch `index.gc_deletes`;
     NATS JetStream `Nats-Msg-Id`; SQS FIFO; BullMQ, Oban, River; CRDT tombstones) retain
     high versions after consumption or deletion and bound memory?
   - Match `.scratch/research/prior-art.md`: primary sources, whole-page URLs, dates read,
     reader grades (`one reader`, `second reader`, `source read`), "not found" vs
     "not verified".
5. **Restart durability (ticket proposal):**
   - For each option, add a short note on interaction with a future write-ahead log or
     snapshot restart, without designing the log.

## Starting-point options and comparison

Proposed by this ticket — not a closed list and not a recommendation; add others found:

1. **Unbounded rank map (exact):** keep `key -> i64` forever; unbounded on ephemeral keys.
2. **Count- or byte-bounded exact cache (LRU, FIFO, clock, S3-FIFO):** clock-free, zero
   false rejections, forgets old keys once full.
3. ~~**Time-bounded retention (TTL):** `Tick` in `libpachinko` (caller cutoff or prune in
   `record-queue`); memory scales with unique-key rate times TTL.~~ *(Ruled out on
   2026-12-31 under our wider reading of ruling 7 — not the maintainer's own words: wall
   clock excluded from queue mechanics and correctness.)*
4. ~~**TTL with cap**~~ **Cap or `NeverRefusedForCapacity`:** ~~decay by TTL and~~ reclaim
   oldest ranks under memory pressure alongside `Discard` and `DeadLetter`. *(Time-decay
   part ruled out on 2026-12-31 under our wider reading of ruling 7 — not the maintainer's
   own words; capacity-based reclamation remains open.)*
5. ~~**Monotonic rank floor:** raise a single `floor: i64` on forgetting; O(1) memory,
   exact only for globally monotonic ranks, causes false rejections otherwise.~~ *(Ruled
   out on 2026-12-31: ranks are not comparable between keys.)*
6. ~~**Fixed-memory lossy structures:** hash-indexed max-rank array, max sketch, or
   truncated-fingerprint table; constant memory, collision-driven false rejections.~~
   *(Ruled out on 2026-12-31: ranks are not comparable between keys and two keys may not
   share one rank slot.)*
7. **Caller-controlled forgetting or external tracking:** explicit `prune`/`forget`/
   `set_floor`, or keep post-drain tracking outside `record-queue`.

Compare all options in one matrix across: stale-leak boundary; nacked-key and equal-rank
fit (with Decision 0038); false-rejection risk and size; analytical and measured bytes per
key; ephemeral-key and `idle`-pocket growth; operation complexity and latency;
`record-queue`/`record-queue-py` fit; `libpachinko` fit; and the restart-durability note.

## Throwaway Rust memory benchmark

- **What to learn:** retained heap bytes per remembered key across key sizes (up to the
  1,024-byte combined `pocket_key + "/" + record_key` limit in
  `docs/specs/pachinko.allium`) and drained key counts against unchanged `RecordQueue`;
  per-pocket cost across many `idle` pockets; latency cliffs; and measured false-rejection
  rates on fresh keys for lossy structures.
- **Where the code goes:** a local branch `spike/t100-highest-rank-bench` cut from the
  ticket branch. Because `crates/record-queue/Cargo.toml` inherits `unsafe_code = "forbid"`,
  a counting `#[global_allocator]` (`unsafe impl GlobalAlloc`) cannot compile inside
  `crates/record-queue`; put any such harness in a spike-only crate with its own `[lints]`
  run via `just bench`, or use another reproducible method noted in the report.
- **Reproducibility:** commit the spike clean before running, use deterministic keys, check
  the memory counter on a known allocation, and repeat each case at least three times.
- **What the report must hold in place of the code:** exact Rust types and layouts,
  measurement method, workload definitions and seeds, raw tables (bytes, bytes per key,
  false-rejection rates, latency), and run metadata (base and spike SHAs, command, OS, CPU,
  RAM, `rustc --version`, allocator, and caveats).

## Files touched

| File | Change |
| --- | --- |
| `.scratch/research/highest-rank/` | new: report, prior-art survey, matrix, benchmark results (proposal) |
| `.scratch/tickets/T100-highest-rank-retention-research.md` | `status:` and hand-back notes only |

## Steps

1. Pick up per `.scratch/tickets/CONVENTIONS.md` §11 and re-verify the problem facts.
2. Run the primary-source web survey of prior art (public web reading is authorised above).
3. Complete the dual-layer design analysis, answering all five question groups in one
   matrix.
4. Cut `spike/t100-highest-rank-bench`, run the benchmark against `T97`'s `RecordQueue`,
   and transcribe full layouts, methodology, metadata, and raw results into the report.
5. Write `.scratch/research/highest-rank/` in plain language (ISO 24495-1:2023,
   `docs/project/terminology.md`), separating rulings, proposals, evidence, and
   recommendations.
6. Run `just check` and one `.scratch/tickets/CONVENTIONS.md` §14 review (`conformance` and
   `breakage`, with `breakage` re-reading cited URLs to grade upheld rows `second reader`).
7. Ask before running `just check-links-online` (a `network` recipe) if outward URLs were
   added; then rebase, rerun `just check`, fill hand-back notes, commit `status: done`,
   and ask before pushing.

## Acceptance criteria

- `.scratch/research/highest-rank/` answers all five question groups for both layers in one
  matrix, with no option or open choice treated as decided.
- Nacked keys (with Decision 0038 replay), equal ranks, and lossy structures (with
  false-rejection risk and size) are compared beside exact options.
- Every prior-art claim has a primary whole-page URL, date read, and reader grade, or
  states "not found" or "not verified".
- The benchmark ran clean on `spike/t100-highest-rank-bench`, and the report holds layouts,
  method, workloads, metadata, SHAs, and raw figures.
- `git diff --name-only origin/main..HEAD` lists only `.scratch/research/highest-rank/` and
  `.scratch/tickets/T100-highest-rank-retention-research.md`.
- `just check` passes cleanly, verification output and the §14 review record are quoted in
  hand-back notes, and `status: done` is committed.

## Verification

- Ticket branch: `just check`, `git diff --name-only origin/main..HEAD`, and (if outward
  URLs were added and authorised) `just check-links-online`.
- Spike branch: `just bench` command, exit status, and commit SHA quoted in the report.

## Hand-back notes

The report was written twice. The first version is at `48a6740`, and the notes from
"Corrected late" on describe it. The maintainer then asked whether new drafts would fit the
style of the project better. The last notes, under "Redraft", describe them.

- **Outcome:** `.scratch/research/highest-rank/README.md` says what it costs to remember the rank
  of a key that has left, and what each way of forgetting loses. The maintainer then decided that
  `record-queue` remembers every key
  (`docs/decisions/0041-record-queue-crate-and-python-bindings.md`). T102
  builds that, and T101 asks the same question for Pachinko.
- **Benchmark:** local branch `spike/t100-highest-rank-bench`, commit `be9b66b`, folder
  `spikes/highest-rank/bench/`; not pushed and never to be merged. `sh run_all.sh` rebuilds every
  table (exit 0, 16 minutes, 8 of 8 tests). A clean copy of that commit passed the same 8 tests
  three times. Run them one at a time (`--test-threads=1`): they share one memory counter.
- **Corrected late:** the full rerun showed that one table came from a model with an unused field
  of 8 bytes a key. The report now has the figures of the saved code. The compact index takes 56
  bytes for a 16-byte key, not 64. The other tables gave the same byte counts and the
  same counts of different answers.
- **Where this ticket's text was not followed:**

| Asked | Done | Decided by |
| --- | --- | --- |
| Benchmark by `just bench` on a spike branch, committed before the run | A crate of its own with `run_all.sh`, run first and saved on the branch afterwards | The team |
| All five question groups in one matrix | One short table; the rest is in prose and in `benchmark.md` | The team, by a limit of 2,000 words |
| A restart note for each option | One note for all options inside the queue, one for a guard outside | The team |
| Measured rate of false rejections | For stored hashes, the odds of a collision were estimated and false refusals were not measured; the other structures that reject wrongly were ruled out | The rulings, and the team for hashes |
| LRU, clock and S3-FIFO | Named, with the reason why they cannot promise the last `N`; not measured | The team |
| BullMQ, Oban, River and CRDT tombstones | Not surveyed | The team |

- **Verification output:** at `48a6740`.

| Command | Exit | Result |
| --- | --- | --- |
| `just check` | 0 | "All checks passed and the worktree is unchanged."; "47 tests run: 47 passed, 0 skipped"; line coverage 98.28%, floor 90%; Python "80 passed" |
| `git diff --name-only a12b13c..HEAD` | 0 | The three files then in `.scratch/research/highest-rank/` and this ticket; the redraft added three SVG files to that folder |
| `just check-links-online` | not run | A `network` recipe: it needs the maintainer's leave. Two readers read the sources, and the second opened every URL on 2026-12-31 |

- **Review record:**
  - Before the review of §14, one agent attacked every claim behind the report, partly with its own
    programs, and compared each edit of the report with those claims.
  - One round of §14 at `c3e719c` (`ai_tmp/review/T100-1/verdicts.md`). Written by Antigravity CLI
    with Gemini Neon. Breakage: Codex CLI with Sol. Conformance: Claude Code with Claude Opus 5.6.
    Triage: a separate Claude Opus 5.6 session.
  - Breakage, 5 findings: 4 valid, 1 valid in part. The one given as high says that the rulings read
    as if a queue with a limit could always keep them. The report says that it cannot, so it was
    judged medium; the ticket has one sentence more, and no quotation was changed.
  - Conformance, 11 findings, all valid, none high. Two matter for the decisions: nobody had asked
    whether remembering is always on, and a stored hash needs an exception to the ruling on ranks
    of different keys. Both are in the report now.
  - No finding stayed high, so there was no second round.
- **Open points:**
  - Every stream was invented, and `libpachinko` was read, not run. The next best measurement is
    memory against the share of different answers on real publishes.
  - No figure was given for new keys a second, so the report gives reach at several rates.
  - A drained `RecordQueue` keeps 808 bytes more than a new one. This has nothing to do with the
    question here and has no ticket.
- **Redraft:** on 2026-12-31, after the maintainer's decisions.
  - `README.md` is new: plain sentences, three diagrams, an evidence label on each measured or
    estimated claim, a table of how each layout works, and no list of decisions. `benchmark.md` and
    `prior-art.md` have new introductions and lead-ins. A script compared every table row, code
    block and source link in those two files with the first version, and none had changed.
  - Written by Antigravity CLI with Gemini Neon in two drafts, and edited by Claude Code with Claude
    Opus 5.6. Codex CLI with Sol checked the facts three times, with 20, 19 and 10 findings. None
    was a wrong figure. Most were sentences that claimed more than the evidence shows. Three Claude
    agents who had not followed the research read it for clarity.
  - Not taken over from the fact check: the detailed rules of the rank memory, because the
    specifications hold them. Sol did not reread the last edit, which applied its third list.
  - At `9bf56ed`, `just check` passed ("All checks passed and the worktree is unchanged."; 47 Rust
    and 230 Python tests). `just check-links-online` opened every link of this report. It failed on
    12 links in three older reports: eight to pull requests of this private repository, and four to
    `lib.rs`.
