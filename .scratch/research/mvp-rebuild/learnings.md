# Learnings from the discarded pachinko MVP rebuild

This report distils what to carry forward into a fresh `pachinko` server build from the
discarded minimum viable product (MVP) on branch `claude/bold-curie-w724zk`, commits `2ea0c5f`
to `896f335`, a learning exercise that will not be kept. Only lessons that change how the next
server is specified, designed, tested or run by agents appear here; client and CLI lessons stay
only where they affect the server or its wire. It rules on no choice and proposes no ticket,
decision or handbook edit.

Citations of `2ea0c5f:path` or `896f335:path` were checked in that tree. Statements marked
*(reported)* rest on the MVP session's own learnings document, 2026-12-28, or on pull-request
notes, and could not be re-run. Lessons from one incident are marked *seen once*: a warning,
not a law.

Key terms:

- **Pocket**: a named partition holding one version per record key, ordered by arrival inside
  one queue-wide pocket order.
- **Lease**: a consumer's exclusive, time-limited hold on a pocket, named by a rising UUIDv7
  lease ID.
- **Tick**: the explicit step that lapses overdue leases and decays expired superseded records
  and dead letters at one timestamp.
- **Double**: the independent Python model in `2ea0c5f:double/README.md`, written from the
  specification alone.
- **Pact contract**: `pacts/pachinko-client-pachinko.json` in `pachinko_client` at `7423a1a`,
  listing the 50 HTTP interactions the client expects.

## Summary

- **Lock behaviour first, and specify what the Allium excludes.** Pass two kept all 33 rules by
  cutting structure alone; every behavioural loss fell outside the specification (U1, D1, D4,
  U8).
- **Restore committed socket and process tests.** The MVP passed 90% coverage without any
  committed test binding a socket, running `main()`, handling signals or speaking TCP. The old
  tree had such tests. This is the report's own finding; C1 and H3 say how to write them.
- **Pair rule tests with committed differential replay.** Random replay against `double/`
  caught three injected rule breaks that the named tests missed *(reported)*, yet no harness
  was committed (U5, D2, S3, U7).
- **Decide whether server CI verifies the client's Pact contract.** `pachinko_client` stopped
  building the server and commits a 50-interaction contract that `pachinko` does not verify yet
  (S1).
- **Audit surviving checks after any restructure.** Collapsing two crates left lints green with
  nothing to police, and one mutex with linear scans left trade-offs unruled (D5, T5, Q1).
- **Protect the brief and isolate agents upfront.** Pass one wasted roughly a third of subagent
  tokens after reading under half the specification, paraphrasing the request and testing its
  own draft *(reported)* (U3, A1, A4, D7).

## What was built

At `2ea0c5f`, `pachinko` was a two-crate workspace, `crates/libpachinko` and `crates/pachinko`,
with excluded `fuzz/` and `loadgen/` crates. A pure domain library sat behind effect traits,
wrapped by an owner task, flag parser, request timeouts, bounded shutdown and logging.

Pass one, `56a2492` and `1ea5825`, deleted 510 of 511 tracked files, keeping `LICENSE`, and
wrote a 374-line server dropping the specification, `nack`, dead letters, parking, batch
publish and record-name rules. It passed its own tests and reviews and was rejected for cutting
behaviour and support structures *(reported)*.

Pass two, `208952a` to `896f335`, restored the support structures and rebuilt the server as one
binary crate of 1,565 non-test Rust lines behind one `Queue` and one `std::sync::Mutex`,
obeying all 33 rules of [docs/specs/pachinko.allium](../../../docs/specs/pachinko.allium).
Server CI passed all 37 checks on `896f335`.

| Measure | Before (`2ea0c5f`) | Pass one (`1ea5825`) | Final (`896f335`) |
| --- | --- | --- | --- |
| Non-test Rust lines | 8,427 | 374 | 1,565 |
| Rust tests (excluding doctests) | 370 | 17 | 73 |
| CLI flags on `serve` | 13 | 2 | 8 |
| Gate checks (excluding `check-clean`) | 22 | none; 3 CI commands | 17 |
| Runtime dependencies / locked packages | 8 / 89 | 7 / 66 | 9 / 80 |
| Specification (`pachinko.allium`) | 1,881 lines, 33 rules, 48 invariants | deleted | unchanged |

Subagent spend across both repositories was 7,378,297 tokens in 40 runs, 2,561,558 in pass one
and 4,816,739 in pass two, excluding orchestrator tokens; pass two took 3 h 48 min
*(reported)*.

## What to carry forward

Bracketed IDs trace to the MVP session's own learnings document, 2026-12-28. Findings not in
that document are marked as this report's own observations.

### Agreeing the contract before code

#### Simplify the structure, never the behaviour (U1, D1)

Pass one cut domain rules and the specification to reach 374 lines and was discarded. Pass two
kept all 33 rules in 1,565 lines by cutting structure instead: one crate, one mutex for the
owner task, `clap` for the flag parser, and Tokio's paused clock in tests. *Seen once, at the
cost of a whole pass.*

**Next build:** set `docs/specs/pachinko.allium` as the behavioural floor and simplify only
structure and owned machinery.

#### Agree what the specification leaves out, and name what each cut would lose (D4, U8, U4)

The specification excludes transport, wire format and authentication, and says nothing about
logging, shutdown, request timeouts or flags (`2ea0c5f:docs/specs/pachinko.allium:22-37`). All
ten cost rows in decision 0037 fell there, and `963c67c` missed half from memory until review
checked the old binary and handbook
(`896f335:docs/decisions/0037-one-crate-one-queue.md:91-104`). Pass one dropped the record-name
rules without seeing that `httpx2`, the client's HTTP library, rewrites `.` and `..` paths to
another route. Pass two first had no batch message, and 7 of 20 trials saw a half-published
batch, against 0 of 20 before *(reported)*. *U4 seen repeatedly; U8 seen once; D4
interpretation.*

**Next build:** agree a short wire and operability contract first, audit cuts against the old
surface in `2ea0c5f:docs/reference/http-api.md` and `2ea0c5f:docs/reference/configuration.md`,
and record what each dropped check prevented.

#### Search the old tickets for rules nothing states, and write guarantees (L3, S7)

Two client incidents apply to any rebuild from specifications. The rebuilt error classes could
no longer be pickled, because only an old review had asked for that and no clause stated it. A
decision record prescribed a sequence of calls for the lease helper; the builder followed it
exactly, and it did not give the guarantee it was meant to *(reported)*. *Each seen once.*

**Next build:** before coding, search the server's old tickets, reviews and decisions at
`2ea0c5f` for properties the specification does not state, and write each as a guarantee a test
can check, not as a mechanism to copy.

#### Delete only named paths in a separate commit, and list departures (U2, U10)

Told to delete the Rust and Python implementations, pass one removed 510 of 511 files instead
of the 61 under `crates/`. Because `56a2492` isolated the removal and the hand-back listed
departures *(reported)*, restoring support structures took one commit. *Seen once.*

**Next build:** enumerate exact paths before deleting, commit removals alone and list every
deliberate departure.

### Designing the queue

#### Serialise the queue behind one object, one lock and atomic messages (Q1)

`Queue` hides state behind one `std::sync::Mutex` never held across `.await`, and adding
`publish_batch` closed the partial-batch race (`896f335:src/queue.rs:30-32,141-149`). All 20
concurrent trials then passed *(reported)*. This report's own observation adds two unrecorded
costs: `tick` lost `by_expiry` and scans active leases (`896f335:src/queue.rs:479-488`), and
taking a blocking mutex on Tokio workers across large batches or scans can stall workers under
contention, inferred from code and unmeasured. *Seen once.*

**Next build:** keep one deep object if using one crate, give each atomic multi-step wire
action its own message, and decide upfront whether lease indexes stay.

#### Mirror specification tables in code and tests, and check invariants (Q3, Q4)

`Pocket::end_lease` mirrors the six-row lease-end table arm for arm, and tests keep each rule's
exact name so code and tests stay one search from the Allium
(`896f335:src/queue/pocket.rs:148`). Twelve of 48 invariants hold by types, and `Checked`
asserts the rest plus refusal immutability after every call
(`896f335:src/queue/tests/checked.rs:27`). This report's own observation: `EndedAfterGrant` and
`EndedNotAfterLatest` are omitted only because ended leases are dropped, not enforced by types
(`896f335:src/queue/tests/invariants.rs:1-7`). *Q3 seen repeatedly; Q4 seen once.*

**Next build:** keep one-to-one rule names across specification, code and tests, drive tests
through an invariant wrapper, and assert ended-lease invariants before discarding a lease.

#### Keep time in an explicit tick message, and test with a paused clock (Q2)

Pass one lapsed leases lazily inside other calls, breaking the rule that time acts only in a
tick (`2ea0c5f:docs/specs/pachinko.allium:476`). Pass two restored `Queue::tick`, a ticker loop
and an anchored monotonic clock (`896f335:src/queue/clock.rs:1-45`), pausing Tokio's clock in
unit tests instead of owning a `Clock` trait and fake. *Seen once.*

**Next build:** keep `tick` explicit and never sleep in real time in unit tests; restore a
`Clock` trait only if a library boundary returns.

#### Name the specification property a dependency must give (D3)

Pass one chose random UUIDv4 lease IDs and broke strictly rising IDs. Pass two switched to
`uuid` v7 with `ContextV7`, keeping monotonicity while dropping decision 0025's bit layout
(`896f335:src/queue.rs:440-447`). This report's own observation: the MVP stores neither
`last_lease_id` nor `granted_at` and derives both from the UUID, leaning on library behaviour
instead of stating the rule. *Seen once.*

**Next build:** state the specification property, lost guarantees and reopening condition
before replacing owned code with a dependency.

### The HTTP wire

#### Guard lenient library defaults, own record names and test 413 resets (W1, W3, L4)

Four library defaults were looser than the wire contract and kept thin guards: `Object<T>`
rejects JSON arrays, `decode_segment` rejects bad `%` escapes, `JsonBody` reads bytes before
`Content-Type`, and `parse_lease_id` rejects non-canonical UUIDs
(`896f335:src/http.rs:254-302,365-406`). `DefaultBodyLimit` answers 413 after reading past
`--max-body-bytes` and closes the socket (`896f335:docs/reference/http-api.md:219-225`). Client
probes hit a TCP reset on 1 of 2 runs at 5 MB against 1 KiB, while 6 orchestrator 40 MB probes
read 413 *(reported)*. Because `pachinko_client` does not pre-check record names, the server
owns that grammar. *W1 seen repeatedly; W3 seen once; L4 unruled on the client.*

**Next build:** keep negative tests for lenient defaults, own record-name validation on the
server, and check `Content-Length` upfront or test and document TCP resets over loopback.

#### Compare old and new binaries before rewriting the wire handbook (W2)

Replaying 370 requests against the old and new binaries gave identical statuses. Reviewers who
compared the two binaries by hand then found `--listen localhost:0` refused, which `896f335`
accepts (`896f335:src/main.rs:32,135-141`), and four flag and error-message changes that the
builder had not listed *(reported)*. *Seen repeatedly.*

**Next build:** if `2ea0c5f` stays runnable, run an automated CLI and wire diff before
finalising the handbook.

### Tests, oracles and verification evidence

#### Keep real-process and socket tests with explicit environments and timeouts (C1, H3)

This report's own observation: no committed test in `896f335` binds a socket, runs `main()`,
handles signals or speaks HTTP/1.1 over TCP (`896f335:src/main.rs:63-103`). Wire tests call the
router via `oneshot`, passing 90% coverage while losing the socket, binary and signal tests in
`2ea0c5f:crates/pachinko/tests/` (`896f335:src/http/tests.rs:22-29`). The binary ran over
sockets only outside the repository: the 370-request diff *(reported)* and the client's removed
end-to-end tests. Subprocess tests also need explicit environments, as `PYTHONUNBUFFERED=1` hid
a CLI exit-code bug locally, and named wait timeouts so hangs never die unnamed *(reported)*.
*C1 seen once; H3 seen repeatedly.*

**Next build:** commit binary, signal, exit-code and raw-TCP server tests with explicit
environments, named wait timeouts and ticker shutdown.

#### Pair rule tests with committed differential replay against a model (U5, D2, S3)

A replay of 450,000 random steps against `double/` found no divergence. When a reviewer broke
three rules by hand, a replay caught each at once, the named tests let all three pass, and the
in-crate walk caught one, on 5 of 10 runs *(reported)*. This report's own observation:
`publish_batch`, the message pass two forgot, is also missing from `Checked` and `walk.rs`
(`896f335:src/queue/tests/walk.rs`). None of pass two's comparison or benchmark harnesses was
committed. *Seen repeatedly.*

**Next build:** pair per-rule tests with differential replay if `double/` stays, include
`publish_batch` in the wrapper and random walk, and commit every harness as a `Justfile`
recipe.

#### Verify the real server against the client's Pact contract in CI (S1)

Before the rebuild, unverified client Pact tests missed three wire changes: `PUT
/records/{*name}` with record names, `pocket_key` on `ack` and `nack`, and `nothing_claimed`;
dropped timeouts and limits came from the rebuild. Under client decision 0022 at `7423a1a`,
`pachinko_client` removed its 44 end-to-end tests and commits a 50-interaction Pact contract
verified only once manually in client pull requests 26 and 27. *Seen once.*

**Next build:** if the maintainer adopts the contract, verify it against the real binary in
`pachinko` CI and fail when the check cannot run. Test Pact's three blind spots over sockets:
raw `%2E` and `%2E%2E` paths, exact released `lease_id` echo, and multi-request temporal rules.

#### Put independent adversarial probes and mutant re-runs before done (U7, S4, H1)

Adversarial probing exposed the three missed server rule breaks, and perturbing async
cancellation schedules under 100% coverage caught a silent lease-renewal stoppage on the client
*(reported)*. In pass one, splitting a test dropped the only assertion rejecting an ack on a
lapsed lease until the verifier re-ran the reviewer's mutant *(reported)*. *U7, S4 seen
repeatedly; H1 seen once.*

**Next build:** put an independent reviewer with fault-injection and schedule-perturbation
probes between green tests and done, and re-run every mutant after fixes.

#### Name the approved oracle, and test what the checker ignores (U3, S2)

In pass one, a reviewer sent 2.4 million calls against a model of the orchestrator's unapproved
draft and every reviewer signed off without checking `docs/specs/pachinko.allium` *(reported)*.
Neither `allium` 3.6.1 nor `alliumpy` validates prose `@guarantee` blocks, comments or
black-box predicates (`2ea0c5f:docs/decisions/0025-caller-contract.md:278`). *U3 seen once; S2
seen repeatedly.*

**Next build:** name the approved oracle in every test and review plan, and back every
`@guarantee`, refusal order and black-box predicate with executable tests.

### Tooling, gates and CI

#### Clear red baselines and local gaps, and treat CI as the gate (U6, T1, T2, T3, M4)

Accepting a red baseline with a guessed cause hid faults across four runs because `just check`
stops on the first failure, and all three client CI failures sat at local-to-CI gaps, including
checking an install line on pass one's commit *(reported)*. Server CI ran local recipes, passed
first try, and was the only place Quint and the image build ran because the container held a
shallow clone without Apalache (`896f335:.scratch/tickets/T89-rebuild-one-crate.md:124-128`).
Running `cargo` outside the checkout with `--manifest-path` ignored `rust-toolchain.toml`
*(reported)*. *U6, T2 seen repeatedly; T1, T3, M4 seen once.*

**Next build:** clear red baselines first, run `cargo` inside the checkout, verify open lines
on the target commit, and run pushed CI early.

#### Prune gates only with their subjects, and prove survivors still bite (D5, T5)

Pass two cut `just check` from 22 to 17 recipes, dropping only gates whose subjects vanished or
proved nothing, such as `snapshots-check` and the smoke fuzz target
(`2ea0c5f:fuzz/fuzz_targets/smoke.rs:1-16`), while keeping 90% coverage. Collapsing two crates
left surviving checks blind: `taplo` stopped sorting commented dependencies, `missing_docs` had
no public items, `unreachable_pub` skips `src/main.rs`, and `rustqual` held no direction rule
(`896f335:docs/explanation/layering.md:52-62`). *Seen repeatedly.*

**Next build:** break each surviving check's subject intentionally after any restructure, and
record every invariant that moved to review.

#### Know what expensive CI jobs prove and trigger, and keep matrices open (S5, T8)

In pull request 119's run `52626628461`, 28 Quint jobs took 10,829 of 11,213 job-seconds though
`quint/pachinko.qnt` was untouched, because workflow and script edits sit outside
`2ea0c5f:scripts/quint-exempt-paths.txt` and `changes` checks the whole pull request. Quint
checks the model, not Rust code
(`2ea0c5f:docs/decisions/0022-quint-model-of-the-queue.md:585-587`). Keeping `fail-fast` off,
gating `main` on one `check` job and saving caches early kept every leg reporting
(`896f335:.github/workflows/ci.yml:301,416-435`). *S5 seen once; T8 seen repeatedly.*

**Next build:** isolate tooling or workflow edits in a separate pull request from source
changes when speed matters, never read green Quint as Rust proof, and keep non-fail-fast
matrices and one `check` job.

#### Plan git-state checks, alignment phases and close-out upfront (T6, T7, A10)

Gates reading `git ls-files` stayed red on uncommitted deletions when builders could not
commit, forcing scratch-clone runs *(reported)*. Aligning tooling and handbook in `ff2ca22`
touched 103 files versus 19 for code in `963c67c` and raised 16 findings in T89-2, none in Rust
(`896f335:.scratch/tickets/T89-rebuild-one-crate.md:102-105`). With CI green, `T89` stayed
`status: todo`, `2ea0c5f:quint/pachinko.qnt:828` still cited "gate 21" and closing questions
went unanswered *(reported)*. *T6, A10 seen repeatedly; T7 seen once.*

**Next build:** settle where git-aware gates run, budget handbook and gate alignment as its own
reviewed phase, and assign close-out ownership upfront.

### Running agents

#### Read governing documents in full, keep the brief verbatim and test it (A1, A2, A4)

Pass one read 700 of `pachinko.allium`'s 1,881 lines and no server decision record, paraphrased
"the plan" as "the old plan/spec", assumed "Simplicity is the prime directive" silently, and
barred critics from relitigating the brief *(reported)*. All 20 pass-one agents followed that
paraphrase, while one keep and one cut example in the correction settled more than the first
prompt *(reported)*. *Seen once.*

**Next build:** read the specification and decisions in full first, pass the brief verbatim,
separate interpretations, ask for keep and cut examples, and have a reviewer test the brief.

#### Preserve behaviour when the owner is away, and park unruled choices (A3, D6)

While the maintainer was away, invariant 1 and the last 15 commits at `2ea0c5f`, ten on Quint,
five on decision 0033 and none on code, pointed to keeping support structures and rules.
Parking unruled choices in decision 0037 and `T89` let pass two finish without silent product
calls (`896f335:docs/decisions/0037-one-crate-one-queue.md:159-175`). *A3 interpretation; D6
seen repeatedly.*

**Next build:** when a brief clashes with a written invariant while the owner is away, build
the preserving reading and offer the cut as an option; park unruled choices with reversal
costs.

#### Run a fixed pipeline with subordinate contracts and lead checks (A5, A6, A11, D7, U9)

Orchestrator build contracts erred in every pass, omitting `publish_batch` in pass two; all
four size estimates ran low and five memory counts were wrong, such as "88 tickets" for 62
files under `2ea0c5f:.scratch/tickets/` *(reported)*. Structured findings, doubt disclosures
and lead reading caught the sharpest faults, while free-text remarks were dropped unconfirmed
*(reported)*. Pass one used the same pipeline, showing process guards execution, not the brief.
*A5, A6, D7, U9 seen repeatedly; A11 seen once.*

**Next build:** subordinate build contracts to `docs/specs/pachinko.allium`, omit size targets,
compute counts by command, require doubt disclosures, triage free-text notes, and have the lead
read core files and rerun `just check`.

#### Settle remote-write grants and isolate parallel agents first (A7, A8, A9, A12)

Clashing stop-hook and authority rules caused 12 denied pushes and 6 stop-hook demands,
delaying CI by 5 h 21 min, and twice a grant without a directory hit the wrong repository
*(reported)*. Stopping on blocked hooks kept maintainer control intact; parallel agents
collided three times on a shared port, a deleted virtual environment and a hook installed in
the real repository *(reported)*. *Seen repeatedly.*

**Next build:** settle remote-write grants upfront, word pushes `cd <repo> && git push ...`,
never bypass hooks, bind `:0` ports, and isolate each worker's environment and scratch space.

## Open questions for the maintainer

None of the choices below is ruled or recommended here.

### Simplification costs and decision 0037's unruled server choices

This table joins all ten cost rows and nine choices from decision 0037
(`896f335:docs/decisions/0037-one-crate-one-queue.md:91-104,159-175`), plus the crate layout,
Windows and pre-1970 clock choices verified in `896f335:src/`.

| Removed or chosen in `896f335` | What callers or operators meet | 0037 choice |
| --- | --- | --- |
| Shutdown grace bound (`--shutdown-grace-ms`) | New connections stop on `SIGTERM` or `SIGINT`, but a stalled request holds the process open until killed (`896f335:src/main.rs:99-101`). | #1 |
| Upfront `Content-Length` check | 413 fires only after reading past `--max-body-bytes`. Stalled uploads stay open, `100-continue` proceeds, and large uploads can reset. | #2 |
| Logging (`--log-level`, `tracing`) | Only `listening on <address>` and fatal errors print (`896f335:src/main.rs:70,97`). Operators need a proxy for request logs. | #3 |
| Request timeout (`--request-timeout-ms`, 408) | No 408 exists. Slow requests stay open until the client closes or the server stops. | #4 |
| Consumer-to-lease and `by_expiry` indexes | `pull`, `lease` and `tick` scan active leases (`896f335:src/queue.rs:454-488`). Pulls took ~0.09 ms at 0 leases, ~0.5 ms at 20,000 and ~1.7 ms at 100,000 versus ~0.12 ms before *(reported)*. | #5 |
| `--max-payload-bytes` and `--max-batch-rows` | `--max-body-bytes`, default 16 MiB, is the sole publish limit. One batch can hold arbitrarily many tiny rows. | #6 |
| `panic = "abort"` in dev and release | Any panic aborts the process and drops the queue instead of unwinding (`896f335:Cargo.toml:168-175`). | #7 |
| API site, benchmarks and fuzz crate | No rustdoc site, `divan` benchmarks or libFuzzer crate. An in-crate `proptest` walk replaces the smoke target (`896f335:src/queue/tests/walk.rs`). | #8 |
| `/readyz` always 204 (no `503 not_ready`) | `/readyz` returns 204 whenever HTTP answers (`896f335:src/http.rs:41`). Starting and stopping states are unreported. | #9 |
| Owned flag parser replaced by `clap` | Duplicate flags error instead of last-wins, usage errors exit 2 instead of 1, and out-of-range specification flags become usage errors (`896f335:src/main.rs:27-61`). | not listed |
| Error message texts and JSON key order | Bad record names omit which rule broke, `body_too_large` omits the limit, bad lease IDs are not echoed (`896f335:src/http.rs:260`), and JSON keys sort alphabetically. | not listed |
| Owner skipping disconnected pulls | A pull whose client drops after request read still grants a lease until `--lease-ttl-ms` lapses. | not listed |
| One binary crate instead of two | No Rust library API, effect traits or `effects` gate (`896f335:Cargo.toml:1-17`). Review polices module direction and `main.rs`, and `rust-change` frontmatter goes stale. | not listed |
| Unix-only signals (`tokio::signal::unix`) | Binary no longer compiles on Windows, unlike `2ea0c5f:crates/pachinko/src/serve.rs:380-405` (`896f335:src/main.rs:15`). `deny.toml` still checks Windows crates. | not listed |
| Pre-1970 wall clock anchored at 0 | A pre-1970 wall clock silently anchors at epoch 0 instead of failing startup (`896f335:src/queue/clock.rs:19-21`). | not listed |

### Specification open questions and existing product gaps

- **Open question 2: who reads superseded records and dead letters?** Stored for 12 hours under
  `expect(dead_code)` with no reader (`2ea0c5f:docs/specs/pachinko.allium:1880`). *Cost:*
  memory grows with unread payloads and shed fields stay provisional
  (`896f335:src/queue/shed.rs:18-48`).
- **Open question 6: opt-in front-jumping for new pockets?** Left unbuilt, keeping one
  monotonic pocket order (`2ea0c5f:docs/specs/pachinko.allium:1881`). *Cost:* none today;
  adding it later alters pocket-position invariants and `Publish`.
- **Capacity reclamation under `NeverRefusedForCapacity`.** Neither `2ea0c5f` nor `896f335`
  reclaims shed queues early, and decision 0026 left the equal-timestamp tie-break open
  (`2ea0c5f:docs/decisions/0026-clock-model.md:707-713`). *Cost:* an existing open product gap,
  not an MVP cut, leaving memory unbounded until reclamation or a limit is decided.

### Which oracles and predecessors the fresh build keeps

All three artefacts exist at `2ea0c5f`, and keeping or retiring each sets which checks the next
build can run (U5, D2, S5, W2, U8).

| Artefact at `2ea0c5f` | What it caught that nothing else did | Cost of keeping it |
| --- | --- | --- |
| Python double, `2ea0c5f:double/` | Writing it surfaced 38 notes and 15 findings (`2ea0c5f:double/SPEC-NOTES.md:12-53`). Replay against it caught all 3 rules broken by hand, which the named tests missed *(reported)*. | Must track specification edits, sits outside CI, and needs a committed replay harness. |
| Quint model, `2ea0c5f:quint/pachinko.qnt` | Writing it surfaced two specification silences, also noted by the double (`2ea0c5f:docs/decisions/0022-quint-model-of-the-queue.md:757-788`). Apalache checks 11 of 33 rules, 51 properties, 11 witnesses and 42 mutants to a 5-step bound over small domains. This report found no recorded run that exposed a specification or Rust fault. | Heavy CI cost, 10,829 of 11,213 job-seconds in run `52626628461`, whenever a pull request edits non-exempt tooling files. Needs Apalache locally; 22 rules stay unmodelled (`2ea0c5f:quint/pachinko.qnt:38-52`). |
| Old binary, `2ea0c5f:crates/` | A 370-request run confirmed identical statuses. Side-by-side review found `--listen localhost:0` refused and four unlisted flag and message changes *(reported)* (W2, U8). | Lives in git history once replaced, diverges on intentional cuts, and had no committed script. |

### The client contract, live pins and pending features

- **Live references to `896f335`.** On `pachinko_client`'s `main`, `README.md` runs `cargo
  install --git ... --rev 896f3351... --locked pachinko`, and `docs/specs/wire.allium` line 4
  names `claude/bold-curie-w724zk` at `896f335`. *Cost:* deleting the branch may break that
  install line, and a new wire dates both until the client updates.
- **Verifying and pinning the Pact contract in `pachinko` CI.** Client decision 0022 proposes
  fetching `pacts/pachinko-client-pachinko.json` at a pinned `pachinko_client` commit instead
  of a Pact Broker. *Cost:* server CI needs a verification job, a pin policy and socket tests
  for Pact's blind spots.
- **Client decision 0021's four unruled wire choices.** The client leaves record-name checks to
  the server, decodes four dropped codes (`too_many_rows`, `payload_too_large`, `not_ready`,
  `request_timeout`), requires `pocket_key` on `ack` and `nack`, and exits 7 for
  `nothing_claimed`. *Cost:* changing any requires updating client and contract together.
- **Pending decision 0033 (`trace_context`).** Accepted but unbuilt in both `2ea0c5f` and
  `896f335` (`2ea0c5f:docs/decisions/0033-distributed-tracing-context-propagation.md:11`).
  *Cost:* landing it now or later changes publish and pull wire shapes and the Pact contract.

## Left out, and why

The 55 IDs in the headings above are carried forward. The remaining 13 of the 68 IDs in the MVP
session's own learnings document, 2026-12-28, are left out below.

| IDs | Count | Why left out of this report |
| --- | --- | --- |
| `L1`, `L2`, `C2`, `C3`, `H2` | 5 | About the client: its layout and size, README examples, Typer parsing and `anyio` shielding. None affects the server or its wire. |
| `M1`, `M2`, `T4` | 3 | Superseded by client pull request 27 and decision 0022: client CI no longer installs the server. A manual `cargo install --git` must still name the package, `pachinko`, because the repository holds two binaries. |
| `Q5`, `Q6` | 2 | MVP choices; the reusable rule is `D3`, and both sit in the open-questions table. |
| `M3` | 1 | Container traps, mostly Python-only; the shallow-clone and Apalache gap is under `T2`. |
| `D8`, `S6` | 2 | Apply to greenfield builds without a specification or rebuilds amending specifications; this rebuild keeps `docs/specs/pachinko.allium` unchanged. |
