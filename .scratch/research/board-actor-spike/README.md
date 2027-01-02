# Board actor spike: plain Tokio, Ractor, and Kameo

Experimental comparison of plain Tokio (`1.55.1`), Ractor (`0.16.7`), and Kameo (`0.22.2`) for the `pachinko` board owner, run on `2027-01-02` on local branch `spike/t110-board-actor`.

## 1. The answer

With our additions, plain Tokio, Ractor and Kameo all pass every check. Three choices follow. Each line is a team proposal; none is chosen, and all three wait for the maintainer.

| Choice | Proposal | Main reason | Strongest point against it | What would change it |
| --- | --- | --- | --- | --- |
| **Candidate** | **Plain Tokio**, a close call with Kameo | It adds no crates; Kameo adds 17 to 23, and Ractor 37. Decision 0007 asks for each new crate why we cannot do without it, and here we can | We own every rare case of the restart, and review found mistakes in that code in all three. A framework gives later actors one common form | The log writer of `T112` to `T116`, the first second actor: look again then. Or a Kameo release that repairs what we had to replace |
| **Thread** | **The board keeps its own**, with a Tokio runtime and timer of its own | When JSON work swamps the service, commands start about 100 to more than 4,000 times sooner at p99, and ticks stay under 1 ms late instead of 130 to 450 ms (plain Tokio and Ractor, 6 workers) | The board gets steadier, but callers do not reliably get faster. Calls that start outside the service's runtime waited longer with it | A profile of the real service that shows no such delay |
| **Full inbox** | **Wait briefly for a place, then refuse clearly:** about a tenth of the request deadline (3 s of 30 s; the seconds are open), with a limit on requests in flight | It is the only rule that held in a long overload and lost almost no leases, both when clients wait for the whole deadline and when they give up at half of it. Turning away at once answers as many, but 1,201 to 1,763 of 10,000 leases lapse; two thirds of the deadline does as well only while clients stay | When the inbox is full, a part of a burst is refused, acks too (section 4). **It needs the maintainer's word on the ruling of 2026-11-24** ("A publish is never rejected because the deployment is full") and changes `http-api.md` ("No code means full") | Your word that no publish may be refused. Then only waiting until the deadline is left, which fails in a long overload. A limit on requests in flight is no way out: it refuses publishes too, so it needs the same word |

- **Does a framework get us to the MVP faster?** This spike shows no meaningful saving of code: 473 lines of our own with plain Tokio, 456 with Kameo, and 576 with Ractor, which also promises less (section 7). The time to an MVP was not measured.
- **What is left of Kameo once it meets every rule:** we replaced three parts, its restart with the panic counter, its `ask` call, and its thread with the timer. Section 2 lists what it still gives.
- **Not shown:** the work of the real board, HTTP handlers, the write-ahead log, an owner that hangs (only a panic is caught), and any machine but one Mac.

### The decision table from the ticket

| Candidate | Ticket's "speaks for it" | Verdict | Ticket's "speaks against it" | Verdict |
| --- | --- | --- | --- | --- |
| Ractor | Supervision and maturity save code | **Does not hold:** `0.16.7` broke `ractor-supervisor 0.2.0`; about 100 more owned lines (576) for a weaker thread-exit promise | Additions replace most of what it gives | **Holds:** we own the semaphore gate, tick queue, supervisor, rolling cap, and still cannot join its thread |
| Kameo | Limit, `next` hook, and restart pass with few additions | **Holds in part:** limit and `next` work; built-in restart replays old asks, `enqueue` panics on errors, `ask` blurs which calls were queued when the actor died, `spawn_in_thread` delays ticks to `85 ms` | Old commands cannot be kept off the empty board simply | **Does not hold (with fresh actors):** fresh actor + mailbox per board solves it in 456 lines, by replacing Kameo's restart, `ask`, and thread/timer |
| Plain Tokio | The other two need about as much owned code | **Holds:** 473 vs 456 (too close to rank by size) and 576 (Ractor), with 0 extra crates | We own the restart and its edge cases | **Holds:** restart, readiness, panic unwinding, and thread join are all our code |

## 2. The three side by side

| Dimension | Plain Tokio `1.55.1` | Ractor `0.16.7` | Kameo `0.22.2` |
| --- | --- | --- | --- |
| Trial 1: bounded inbox | Passes with additions (channel `L-1`; added disconnect + panic reuse) | Passes with additions (alone: unbounded, peak 12 for L=4) | Passes with additions (alone: `ask` hides handoff; clean uses typed `tell` + `oneshot`) |
| Trial 2: ticks first | Passes with additions (alone: priority lane omitted by choice) | Passes with additions (alone: FIFO ran 3 commands before tick) | Passes with additions (alone: omitted by choice; `next` hook adds priority) |
| Trial 3: failure and restart | Passes with additions (alone: no restart) | Passes with additions (alone: no restart, no `ractor-supervisor`) | Passes with additions (alone: replays old asks, fails rolling cap) |
| Lines that we own (before -> after review) | `457 ->` **473** (+19 common) | `648 ->` **576** (+19 common) | `575 ->` **456** (+19 common) |
| Crates beyond Tokio (default / min) | **0** / **0** | **+37** / **+37** | **+23** / **+17** |
| Clean build time / binary size | `8.0 s` / `686 KiB` | `14.6 s` / `1,006 KiB` | `11.7 s` / `945 KiB` (min `10.9 s` / `946 KiB`) |
| `unsafe` / `cargo deny` | Tokio baseline / pass (0 duplicates) | `0` / pass (1 `syn` duplicate) | `1` (`src/error.rs:80`) / pass (default 1 `syn` duplicate; min 0) |
| What stays of the library | `mpsc`, `oneshot`, `select!`, runtime | `ThreadLocalActorSpawner`, `RpcReplyPort`, `SupervisionEvent` | Bounded `mpsc` wrapper, `ActorRef`, typed `tell`, `PreparedActor`, `Message`, `next`, `kill`/shutdown (no `ask`) |
| Commands on library mailbox? / Tick path | Yes / separate tick channel polled first | Yes / side tick queue drained via mailbox wake + `handle` | Yes / `Actor::next` polls separate tick channel before mailbox |
| Maturity (prior survey) | Core Rust async runtime | ~311K/mo; `0.16.7` broke `ractor-supervisor 0.2.0` | ~165K/mo; 21 breaking releases in 36; open supervision bugs (`#393`) |

**What is left of Kameo in the clean version:** Kameo gives the Tokio-backed bounded mailbox and timed `tell`, `ActorRef`, `Message` dispatch, `next`, `PreparedActor` panic capture, and `kill`/shutdown result. We write the **three** replaced parts ourselves: (1) fresh mailbox, supervisor, readiness, and rolling restart cap; (2) OS thread, private `current_thread` runtime/timer, and thread join; (3) `oneshot` replies with reply deadline and disconnect check (no `ask`), plus the tick lane/grid and full-inbox policy.

## 3. Trials 1 to 3

On final commit `f0de0e8`, all three full trial builds pass every sound check and catch all **24** deliberate faults (**30 of 30** trial and broken suites exit 0; Appendix C). Earlier at `55f997a`, `29 of 30` suites exited 0 because one fault (`SingleTimerAsRefused` on plain Tokio) escaped once; after a fault-only priority fix (`4cb6cc2`), it was caught in **20 of 20** additional runs at `f0de0e8`. The clean versions counted in Section 7 ran the sound checks only (plus 4 Kameo race and thread-exit unit tests), not the fault suites.

| Claim | Plain Tokio alone | Ractor alone | Kameo alone | What we broke on purpose |
| --- | --- | --- | --- | --- |
| Accepted unfinished work stays `<= L`; places reuse after timeouts and panics | Passes for `L >= 2`; panic reuse missing | Does not do it (unbounded: 13 accepted, peak 12 for L=4) | Limit holds; mid-call handoff not measurable on `ask().send()` | Off-by-one channel/permit, duplicate write, free or leak place on timeout or panic |
| Disconnected pulls skip; full-inbox rules and races stay consistent | Disconnect omitted by choice | Disconnect omitted by choice | Not measurable on `ask().send()` | Omit disconnect check, wrong refusal/timeout code, ignore kept ack places, single timer |
| Ready ticks run before queued commands and wake an idle board | Priority omitted by choice; idle wake passes | Does not do it (FIFO ran 3 commands before tick); idle wake passes | Priority omitted by choice; idle wake passes | Send ticks on the FIFO command lane; suppress idle tick wake |
| Panic settles callers in 500 ms; readiness `not_ready`; no old work on empty board | Settling passes; no restart | Does not do it (no waiters, no restart) | Does not do it (replays queued and waiting asks onto empty board) | Keep reply ports open, delay crash reply past 500 ms, leave readiness `Ready`, replay old queued/waiting work |
| Log 1 stderr line per panic; stop after 3 in rolling window; bound threads; rising leases | No restart | No restart (by choice) | Fails rolling window (resets only after idle gap); threads and leases pass | Drop stderr line, ignore restart cap, keep old thread, run on wrong thread, reset lease IDs |

**Hardening:** Review caught five false passes in earlier drivers—missed duplicate writes, three separate 500 ms deadlines, pre-shutdown audits, a sticky wait flag, and loose thread checks—and closed all five with permanent controls and deliberate faults. We also fixed a race-test starvation bias and added a held pre-panic tick and rolling-window check.

## 4. The full inbox (stand-in overload model)

Plain Tokio stand-in: 2:1 write-to-ack mix (`Ack` stands in for all lease actions: `ack`, `nack`, `release`), `100 us` spin per op, `30 ms` fixed request deadline and fixed entrance wait from call dispatch, `300 ms` lease TTL, `L = 64` (full inbox = `6.4 ms`). Counts are **unique offers** (`10,000` burst, `30,000` overload); figures are medians of 3 runs (ranges in Appendix A). Late board time is measured workload command time excluding idle time. The 0.5x control (`10,000` offers) ran **once** per rule and answered `10,000/10,000` (`0` refused, `0` lapsed).

**Burst (`0.3x + 200` commands every `100 ms`, `10,000` unique offers):** The 200-command burst is `20 ms` of board work (`20 s` of board work at once if hypothetically scaled 1,000x). Because timers were divided by 1,000 while op work stayed `100 us`, the `3 ms` wait refused `1,296` of `10,000` (~13% of all offers) and `0 ms` refused `1,817` (~18%), while `20 ms` and `30 ms` waits answered `10,000/10,000` (`0` lapsed for all). When waits were stretched to real length (`3 s`) on the same `20 ms` burst, the short wait answered `10,000 of 10,000` (`0` refused), while `0 ms` still refused `1,796–2,768` (this sensitivity run kept command work and arrival schedule fixed and sets no live burst threshold).

| Long overload (`1.5x`, `30,000` unique offers, `L = 64` unless noted) | Answered in time | Applied late | Refused | Not applied, caller unsure | Lapsed (of 10k) | Ack settle p50 (ms) | Late command time |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Wait full deadline, unknown (A1) / refusal (A2) | 917 / 933 | 13,504 / 12,895 | 0 / 16,172 | 15,579 / 0 | 2,902 / 3,019 | 42 / 71 | 95.8% / 95.8% |
| **Short wait (A3, `3 ms`)** / with kept ack places | **18,916** / 19,289 | **0** (0..4) / 0 | **11,084** / 10,711 | **0** / 0 | **0** (0..18) / 0 | **17** / 10 | **0.0%** (0..0.7%) / 0.0% |
| Wait two thirds (`20 ms`) | 19,491 | 0 | 10,509 | 0 | 2 (0..9) | 51 | 0.0% |
| Turn away at once (A4, `0 ms`) | 19,539 | 0 | 10,461 | 0 | 1,723 | 6.7 | 0.0% |
| Oversized inbox (`L = 512`, A2 / A4) | 849 / 833 | 13,272 / 15,797 | 15,919 / 13,321 | 0 / 0 | 3,656 / 2,725 | 86 / 54 | 96.2% / 96.3% |
| A2 + skip every disconnected op (incl. writes) | 17,306 | 951 | 0 | 11,817 | 38 | 65 | 10.0% |
| A2 + cap 150 requests in flight at the door | 19,725 | 0 | 10,275 | 0 | 1,989 | 16 | 0.0% |

| Clients give up early (`1.5x` overload, `30,000` offers, `L = 64`) | Answered, clients wait `30 ms` | Answered, clients wait `15 ms` | Leases lapsed at `15 ms`, of 10,000 | Late command time at `15 ms` |
| --- | ---: | ---: | ---: | ---: |
| Wait until the deadline (`30 ms`, A2) | 892–1,018 | 279–491 | 2,790–4,227 | 97.7%–98.3% |
| Wait two thirds (`20 ms`) | 19,269–19,391 | **432–491** | 2,570–3,020 | 97.7%–97.9% |
| **Short wait (`3 ms`, proposed)** | 18,381–19,119 | **17,909–18,860** | 0–29 | 0.1%–3.9% |
| Turn away at once (`0 ms`, A4) | 19,190–19,381 | 18,511–19,344 | 1,201–1,305 | 0.0%–0.9% |

These are runs of their own, three for each cell, made during the review. A second person ran the two middle rules at `15 ms` again: 333–456 and 18,695–19,208 answered. At `10 ms`, a third of the deadline, the short wait holds less well: 11,877–18,368 answered and up to 2,225 leases lapsed, in a run that other work disturbed.

**Sizing estimate and cost of waiting:** Treat `L * worst_case_op_work < req_timeout - entrance_wait` as a full-inbox sizing estimate with headroom for ticks, variable batch sizes, and reply delivery (extrapolated from the model's fixed-dispatch wait). Measure from the shortest time that clients wait, if that is less than the service's own deadline (a conclusion, not run). For clients that wait `10 s`, with a `3 s` wait (`7 s` left), `L` must stay well below `70,000` ops at `100 us` or `1,400` ops at `5 ms`; at `L = 512` (`51 ms > 30 ms`), even `0 ms` collapses (`~96%` late command time). Waiting requests hold an open connection and request body (incoming body size is capped at `16 MiB` in Decision 0019; parsed requests can retain more memory); writes were not retried in the model (real publishers will retry), so an in-flight connection limit belongs to the proposal. **Limit:** 1,000x scaled clock on a busy Mac; an indication, not a production benchmark.

## 5. Kameo at a restart, and the `enqueue` bug

- **What happens:** Kameo's built-in supervision reuses `ActorId` and `mailbox_rx` across restarts (`src/supervision.rs:682-715`), and its drain helper returns immediately with zero supervised children (`src/actor/spawn.rs:390-427`), so queued and waiting `ask`s run on the empty replacement board. Separately, for any message type other than `()`, `AskRequest::try_enqueue` panics at `downcast_message::<()>().unwrap()` (`src/error.rs:309-347`) on `MailboxFull` or `ActorNotRunning`, and `AskRequest::enqueue` panics on `ActorNotRunning` or (with `.mailbox_timeout(...)`) on `Timeout` (`src/request/ask.rs:195,389`); typed `AskRequest::send()` cannot separate queued from waiting callers on death because `drain_undelivered` (`src/actor/spawn.rs:444`) returns `ActorNotRunning` for both.
- **What we do about it:** Replace Kameo's restart, `ask`, and `spawn_in_thread`. Spawn a fresh `PreparedActor` with a fresh bounded mailbox on an owned OS thread with a private `current_thread` runtime, send commands via typed `TellRequest` (`try_send` / `mailbox_timeout`) plus a `oneshot` reply, and join the OS thread on stop and restart (`575 -> 456` owned lines).
- **How we know:** Across 8 panics on a leaf Kameo actor using `ask`, all **24 of 24 queued asks** and all **72 of 72 waiting asks** ran on the empty replacement board (`Write count: 3` on one panic). A 0 ms helper child still leaked all 72 waiters; a 30 ms child delay failed 500 ms crash classification and leaked calls during `on_start`. Standalone tests reproduced the `enqueue`/`try_enqueue` panic on `u8` (while `()` returned errors), and 4 unit tests on clean Kameo passed both closed-mailbox and post-handoff death races plus OS-thread join.

## 6. Trial 4: dedicated thread under JSON load

On 6 swamped service workers (`24` JSON tasks), a dedicated OS thread with its own Tokio runtime (Plain Tokio and Ractor) cuts clean-probe command handoff-to-start p99 by ~`100x` to `>4,000x` (`0.037–0.081 ms` vs `8.0–at least 300 ms`) and keeps ticks under `1 ms` vs `130–450 ms` (Plain Tokio) and `150–190 ms` (Ractor), while doing matching JSON work (`94–113%` outside pairs; `97–104%` inside). On a moderately busy service (`4` JSON tasks on `6` workers), differences are small (< `0.06 ms` commands/callers, < `1 ms` ticks). What the caller sees under full load depends on where the call starts: inside-runtime callers gain on Plain Tokio (`250` vs `at least 380 ms`, avoiding `769` refusals) and Kameo (`260` vs `350 ms`, avoiding `198` refusals) and are mixed on Ractor (`240` vs `240 ms`), whereas outside-pacer callers wait longer on `own` (likely because Tokio `1.55.1` routes external spawns and cross-thread wakes through the global `inject` queue).

On an idle service (`6` workers, `0` JSON tasks), medians of round p99s stayed under `0.03 ms` command start, `1.5 ms` ticks (one Kameo round reached `1.88 ms`), and `0.09 ms` caller round trip (`own` added `0.01–0.03 ms`). The three tables measure the trial builds (Kameo uses `spawn_in_thread`, not the repaired form below); figures are medians of five 5 s runs in **ms** (two significant digits; full p50/p99/max microsecond tables and counts in Appendix B).

| Command start p99 (ms): own / shared | Plain Tokio | Ractor | Kameo |
| --- | --- | --- | --- |
| Busy (`4` JSON, 6 workers) | `0.030` / `0.043` | `0.028` / `0.042` | `0.037` / `0.042` |
| Swamped, inside calls (`24` JSON, 6w) | `0.070` / at least `300` | `0.081` / `8.0` | `0.23` / `170` |
| Swamped, outside calls (`24` JSON, 6w) | `0.045` / `100` | `0.037` / `11` | `0.15` / `96` |
| All 18 cores, inside calls (`72` JSON) | `1.8` / not measured (3/5) | `1.1` / `220` | `2.0` / not measured (5/5) |
| All 18 cores, outside calls (`72` JSON) | `1.2` / not measured (3/5) | `1.5` / `340` | `1.2` / not measured (5/5) |

| Tick lateness p99 (ms): own / shared | Plain Tokio | Ractor | Kameo |
| --- | --- | --- | --- |
| Busy (`4` JSON, 6 workers) | `0.60` / `0.68` | `0.57` / `0.71` | `0.83` / `0.69` |
| Swamped, inside calls (`24` JSON, 6w) | `0.93` / `450` | `0.70` / `190` | `110` / `220` |
| Swamped, outside calls (`24` JSON, 6w) | `0.85` / `130` | `0.65` / `150` | `85` / `120` |
| All 18 cores, inside calls (`72` JSON) | `5.4` / at least `1,600` | `5.1` / at least `1,300` | `130` / at least `3,000` |
| All 18 cores, outside calls (`72` JSON) | `5.0` / at least `3,100` | `5.8` / at least `1,600` | `100` / at least `3,400` |

| Caller round trip p99 (ms): own / shared | Plain Tokio | Ractor | Kameo |
| --- | --- | --- | --- |
| Busy (`4` JSON, 6 workers) | `0.11` / `0.078` | `0.12` / `0.075` | `0.12` / `0.077` |
| Swamped, inside calls (`24` JSON, 6w) | `250` / at least `380` | `240` / `240` | `260` / `350` |
| Swamped, outside calls (`24` JSON, 6w) | at least `1,200` / `220` | at least `930` / `120` | at least `940` / `240` |
| All 18 cores, inside calls (`72` JSON) | `420` / at least `1,200` | `560` / `730` | `490` / at least `940` |
| All 18 cores, outside calls (`72` JSON) | `1,100` / at least `750` | `960` / `590` | `1,100` / at least `720` |

`not measured (k/5)` means `k` of 5 runs had zero probe handoffs because the swamped shared actor refused all `2,500` probe calls. Plain Tokio's two other runs gave `155 ms` and `at least 3.96 s` with outside calls, and `at least 1.94 s` and `at least 2.01 s` with inside calls.

**Kameo's timer check (short run):** In one run of half a second with inside calls at matched JSON work (`416` vs `434 MiB`), replacing `spawn_in_thread` with `PreparedActor` on a private `current_thread` runtime (+3 owned lines; also changing actor lifecycle and message path) cut tick p99 from about `85 ms` to about `1 ms`, which supports the shared-timer explanation (a second half-second run with outside calls had unequal JSON work, `442` vs `227 MiB`). **Limits:** Tokio timers step in `1 ms` ticks; grid join matches within `10 us`; 18 cores of two kinds (6 fast, 12 slow, macOS, no pinning); desktop apps ran (`uptime` load `8.11` to `36.15`, zero builds/tests); p99 describes these runs, not a promise.

## 7. Trial 5: the price

Clean scope (`L >= 2`, no kept ack places), formatted with `rustfmt --edition 2024`, excluding comments, blanks, and fault code; `Unplaced lines: 0`. Plain Tokio (`473`) and Kameo (`456`) are too close to rank by size (a few tens of lines are style); Ractor has about 100 more in this snapshot (`576`) while giving a weaker exit and startup promise. A byte limit on accepted work (T109) would require an external gate in front of all three.

| Metric / Part | Plain Tokio | Ractor `0.16.7` | Kameo `0.22.2` |
| --- | ---: | ---: | ---: |
| `inbox limit` / `ticks first` / `disconnect check` | 63 / 24 / 3 | 130 / 78 / 6 | 80 / 48 / 6 |
| `restart and readiness` / `cap and stop` / `thread` / `rest` | 137 / 66 / 70 / 110 | 170 / 90 / 23 / 79 | 138 / 87 / 26 / 71 |
| **Lines that we own (before -> after review)** | `457 ->` **473** (433+40) | `648 ->` **576** (516+60) | `575 ->` **456** (416+40) |
| Common helpers (all 3) / lines only for the test driver | 19 / 27 | 19 / 55 | 19 / 36 |
| Kept ack places (partial helper-only estimate) | +73 (+`Admission`)* | +18 (2nd semaphore)* | +73 (+`Admission`)* |
| OS-thread join & startup-failure stop | Yes (`JoinHandle`, stops on error) | **No** (drops thread handle; spawner can panic on start) | Yes (`PreparedActor` + own thread, stops on error) |
| Extra crates beyond Tokio (default / min) | **0** / **0** | **+37** / **+37** | **+23** / **+17** |
| Lockfile packages (default / min, incl. root) | 8 / 8 | 60 / 60 | 31 / 25 |
| `cargo deny` (`licenses bans sources`, offline) | pass (0 duplicates) | pass (1 `syn` duplicate) | pass (default 1 `syn` duplicate; min 0) |
| `unsafe` blocks in library source | Tokio baseline | 0 | 1 (`src/error.rs:80`) |
| Clean release build time / binary size (default; min) | `8.0 s` / `686 KiB` | `14.6 s` / `1,006 KiB`; `14.8 s` / `1,005 KiB` | `11.7 s` / `945 KiB`; `10.9 s` / `946 KiB` |

*Partial estimate excludes per-candidate wiring. `ractor 0.16.7` removed an unsound `unsafe impl Sync` on `MessagingErr<T>`, breaking `ractor-supervisor 0.2.0` (`E0277` at `src/core.rs:333`, exit 101).

## 8. Proposed amendments to Decision 0019 (do not edit 0019 yet)

Sentence-by-sentence amendments to `docs/decisions/0019-service-runtime-tokio-and-http.md` (existing sentences not listed stay unchanged):

- **Keep (Decision, para 1 & 3 & after Rejected table):** "We will run `pachinko` on `tokio`, serve HTTP/1.1 with JSON through `axum`"; "We will store records in memory. There is no trait for the record store until there is a second store. Ruled by the maintainer on 2027-01-01"; one total order for every action and tick without mutex lock poisoning; ticks on a separate channel polled first; "Tests must pin both orders"; and "A log-backed store remains open for durability."
- **Change Context table ("The queue never refuses for capacity") to:** reflect the maintainer's full-inbox decision if capacity refusal is adopted (needs maintainer word on the 2026-11-24 ruling in `pachinko.allium` and `http-api.md`).
- **Change Decision para 1 ("own the board in one task without a mutex") to:** own the board without a mutex using `[OPEN: candidate — team proposal: plain Tokio bounded mpsc(L - 1) with L >= 2 (1 running + L - 1 queued); L default, flag, and unit (commands vs bytes) open]` on `[OPEN: dedicated thread — team proposal: a dedicated OS thread with its own current-thread Tokio runtime]`.
- **Add to Decision (timer & log placement):** The periodic lease-expiry timer runs on the owner's private runtime on a fixed grid. Write-ahead log writes do not run on the board's thread.
- **Add to Decision (disconnect & full inbox):** Disconnected pulls are skipped (`is_closed()`). When the inbox is full, callers wait up to `[OPEN: full-inbox rule and seconds — team proposal: a short fixed wait from call start (about 3 s on a 30 s deadline), never past the point where a full inbox no longer fits in the time left after reading and parsing the HTTP body, paired with a connection/in-flight limit]` and receive `[OPEN: HTTP status/code for capacity refusal]` if never accepted; once accepted, a late reply returns `408` with unknown outcome, and `L * worst-case per-command board time` must stay well below the time that is left, measured from the shortest time that clients wait.
- **Add to Decision (panic, crash outcomes, restart, thread exit, lease IDs):**
  - From the panic until the new board is ready, `GET /readyz` answers `503` `not_ready` (ruled by the maintainer).
  - A call that the board had not accepted was **not applied**, and its caller is told so. This includes a caller that was waiting for a place when the board died.
  - `[OPEN: the other routes during a restart — team proposal: refuse at once with a clear "not ready", without queuing. http-api.md leaves this undecided]`.
  - A call that was accepted, queued or running, and has no answer when the board dies has an **unknown outcome** (`[OPEN: HTTP status and code, and not the same as for a call that was not applied]`).
  - An answer that was already given stays as it is, a refusal included.
  - Settling finishes within a bounded deadline (`500 ms` in trials), one error is logged, and no pre-panic command or tick runs on the new board.
  - Restart and shutdown join the previous owner OS thread before creating the next board or reporting stopped; a failed OS thread or runtime start stops the service (`not_ready`, non-zero exit) instead of leaving it `not_ready` forever.
  - After `[OPEN: restart cap — team proposal: 3 panics in a rolling 5 s window]`, the service stops and exits non-zero with 0 owner threads.
  - The source of lease IDs lives outside the board and survives its restart; a failed source still stops the service (`[OPEN: where the specification says so]`).
  - Until a write-ahead log exists, a restart starts empty and loses remembered ranks (highest rank of keys that left); once a log exists, a restart must rebuild state without losing remembered ranks.
- **Add to Rejected alternatives:** Ractor and Kameo (if plain Tokio is chosen).
- **Add to Consequences:** (Bad) Until a write-ahead log exists, an owner panic loses in-memory records and remembered ranks. (Bad) Panics trigger restart, but an owner hang (deadlock/infinite loop) is not caught, and a repeating panic slower than the cap window (e.g., every 3 s under a 3-in-5 s cap) empties the board without stopping. "Memory will stay unbounded ... without capacity refusals" stays true for records: a full inbox that refuses does not limit what the board holds.

## 9. What each maintainer choice on the full inbox changes

| Maintainer choice | Code & config change | Spec / HTTP API change | Operational trade-off |
| --- | --- | --- | --- |
| **A1** (wait full deadline, `408`) | None | None | Absorbs bursts; collapses under overload (~96% late command time). A cap on requests in flight helps, but it refuses too, and needs the same word |
| **A2** (wait full deadline, refusal) | Refusal policy on give-up | Change or clarify 2026-11-24 ruling (your word); add full code in `http-api.md` | Same overload collapse unless paired with a cap on requests in flight, which refuses more; clear refusal before handoff |
| **Short fixed wait (A3, proposed; `3 s` is an example on a `30 s` deadline)** | Add short-wait budget + connection limit | Change or clarify 2026-11-24 ruling (your word); add full code in `http-api.md` | Holds under overload both at full and half client patience (`0–29` leases lapsed of 10,000 over all these runs); a full inbox can refuse a part of a burst, acks too (section 4) |
| **Wait two thirds (`20 ms` in model)** | Longer fixed wait + connection limit | Change or clarify 2026-11-24 ruling (your word); add full code in `http-api.md` | Absorbs larger bursts, but collapses if clients hang up early (`432–491` answered at half the deadline) and holds connections/bodies far longer |
| **A4** (turn away at once, `0 ms`) | Zero wait (`Now`) | Change or clarify 2026-11-24 ruling (your word); add full code in `http-api.md` | Refuses bursts even at real timer scale (`1,796–2,768` of `10,000`); ~17% ack lapses under overload |
| **Kept places for acks** | Tokio/Kameo add `Admission` (+73*); Ractor +2nd semaphore (+18*) | Scope wording for lease actions (`ack`/`nack`/`release`) | Small gain over short wait (`0..18` -> `0` lapses of `10,000`); leave out at first |

## 10. Not tried, and how to run it again

- **Not tried:** Decision 0019's two late-action orders (late ack before vs after lapse tick; deferred to the real actor per the ticket), acks-first inside the inbox, owner hangs (deadlock/infinite loop), HTTP/axum routes and two-step shutdown, real `libpachinko` board, write-ahead log and durable replies, Linux/x86_64. Clean scope omits `L = 1` and kept ack places (both tested in full builds; clean builds ran sound checks only).
- **Environment & commits:** Apple M5 Pro (18 cores: 6 fast, 12 slow), macOS (`aarch64-apple-darwin`), `2027-01-02`; `tokio 1.55.1`, `ractor 0.16.7`, `kameo 0.22.2`, `ractor-supervisor 0.2.0`, `serde_json 1.0.157`. Throwaway local branch `spike/t110-board-actor` from `main` `40a13dc` (`55f997a` 29/30 suites; `4cb6cc2` clean1 + `SingleTimerAsRefused` fix; `242e65a` quiet Trial 4; `f0de0e8` clean2/price + 30/30 suites exit 0 + 20/20 `SingleTimerAsRefused`; `1020f33` adds the runs with clients that give up early, in `patience-check/`), folder `spike/board-actor/`.
- **Recipes (from `spike/board-actor/`):** `just lint`, `just test-one kameo`, `just trial <1|1f|1g|2|3>`, `just broken <1|1f|1g|2|3>`, `just clean-one <crate> <1|1f|1g|2|3>`, `just trial1h-{control,overload,remedies,burst}`, `just trial4-smoke <crate>`, `just trial4 <crate> <out.jsonl>`, `just trial4-table <in.jsonl>`, `just count`, `just price-{tree,deny,build}`, `just supervisor-check`.

---

## Appendix A: Full-inbox stand-in spreads (min..max across 3 runs; control ran once)

| Group | L | Rule | Offers | Answered in time | Applied late | Clearly refused | Not applied, unsure | Lapsed leases | Late command time |
| --- | ---: | --- | ---: | --- | --- | --- | --- | --- | --- |
| Control (0.5x, 1 run) | 64 | A1–A4 | 10,000 | 10,000 | 0 | 0 | 0 | 0 / 3,333 | 0.0% |
| Overload (1.5x) | 64 | A1 / A2 | 30,000 | 913..957 / 911..998 | 13,175..13,514 / 12,604..13,113 | 0 / 15,976..16,398 | 15,529..15,912 / 0 | 2,811..3,343 / 3,008..3,063 | 95.7..95.8% / 95.3..95.8% |
| Overload (1.5x) | 64 | A3 (`3 ms`) / A3 + kept acks | 30,000 | 17,958..19,344 / 19,285..19,374 | 0..4 / 0 | 10,656..12,038 / 10,626..10,715 | 0 / 0 | 0..18 / 0 | 0.0..0.7% / 0.0% |
| Overload (1.5x) | 64 | Wait 2/3 (`20 ms`) | 30,000 | 18,783..19,607 | 0 | 10,393..11,217 | 0 | 0..9 | 0.0% |
| Overload (1.5x) | 64 | A4 (`0 ms`) / A4 + kept acks | 30,000 | 19,444..19,615 / 18,578..19,651 | 0 / 0..41 | 10,385..10,556 / 10,349..11,381 | 0 / 0 | 1,469..1,763 / 1,225..1,272 | 0.0% / 0.0..0.3% |
| Overload (1.5x) | 512 | A2 / A4 | 30,000 | 809..867 / 808..882 | 13,189..14,158 / 15,739..15,995 | 14,993..15,944 / 13,197..13,428 | 0 / 0 | 2,984..3,921 / 2,648..2,775 | 96.1..96.2% / 96.1..96.4% |
| Remedies (1.5x) | 64 | A2 + skip all disconnected | 30,000 | 16,852..17,671 | 877..993 | 0..10 | 11,336..12,187 | 6..41 | 9.8..10.0% |
| Remedies (1.5x) | 64 | A2 + door cap 150 | 30,000 | 19,533..19,726 | 0 | 10,274..10,467 | 0 | 1,916..2,143 | 0.0% |
| Clients give up at `15 ms` | 64 | A3 (`3 ms`) / Wait 2/3 (`20 ms`) | 30,000 | 17,909..18,860 / 432..491 | 3..99 / 12,228..12,711 | 11,137..11,992 / 0..99 | 0 / 16,798..17,241 | 0..29 / 2,570..3,020 | 0.1..3.9% / 97.7..97.9% |
| Clients give up at `15 ms` | 64 | A2 (`30 ms`) / A4 (`0 ms`) | 30,000 | 279..491 / 18,511..19,344 | 9,828..12,980 / 0..50 | 0..7 / 10,656..11,439 | 16,529..19,893 / 0 | 2,790..4,227 / 1,201..1,305 | 97.7..98.3% / 0.0..0.9% |
| Clients give up at `15 ms`, second person | 64 | A3 (`3 ms`) / Wait 2/3 (`20 ms`) | 30,000 | 18,695..19,208 / 333..456 | 0..92 / 12,575..13,651 | 10,792..11,213 / 0..32 | 0 / 15,998..17,092 | 0..3 / 3,059..3,337 | 0.0..1.9% / 97.8..98.3% |
| Burst (scaled) | 64 | A1 / A2 / Wait 2/3 (`20 ms`) | 10,000 | 10,000 | 0 | 0 | 0 | 0 / 3,333 | 0.0% |
| Burst (scaled) | 64 | A3 (`3 ms`) / A4 (`0 ms`) | 10,000 | 8,699..8,765 / 8,178..8,190 | 0 | 1,235..1,301 / 1,810..1,822 | 0 | 0 / 3,333 | 0.0% |
| Burst (real-time waits) | 64 | A3 (`3 s`) / A4 (`0 ms`) | 10,000 | 10,000 / 7,232..8,204 | 0 / 0 | 0 / 1,796..2,768 | 0 / 0 | 0 / 3,333 | 0.0% / 0.0% |

## Appendix B: Full Trial 4 tables (microseconds, median and min..max across 5 runs)

Each cell scheduled 2,500 clean probe calls and 2,500 service-runtime calls over 5 s (0.5 s warm-up, 0.5 s drain, 20 us work, 2 ms grid). `>=` marks lower bounds when censored leftovers or missed ticks affect the rank; if one run of a cell has such samples, the whole cell is marked. Plain Tokio's `shared-full-all` is such a cell: its run with 1,958 samples had none, so 1,900, 154,922 and 192,225 are exact. In Plain Tokio `shared-full-all` and `shared-full-inrt-all`, 3 of 5 runs had 0 probe handoffs (`not measured`); the cells print quantiles over the 2 non-empty runs beside the 5-run sample count `[0 (0..1958)]` / `[0 (0..413)]`.

### Plain Tokio 1.55.1

| Cell | Probe h->s p50 / p99 / max (us) [obs+cens, inv] | Tick due->s p50 / p99 / max (us) [ran / miss / bad] | Caller Svc rt p50 / p99 / max (us) [done / ref / left / not_off] |
| --- | --- | --- | --- |
| `own-idle-6` | 3 (3..4) / 21 (17..27) / 66 (36..480) [2500+0c, 0] | 430 (315..942) / 621 (347..958) / 682 (470..1019) [2500 / 0 / 0] | 34 (32..34) / 86 (65..109) / 210 (118..2244) [2500 / 0 / 0 / 0] |
| `shared-idle-6` | 5 / 28 (28..31) / 68 (59..70) [2500+0c, 0] | 630 (230..1030) / 658 (264..1059) / 730 (331..2370) [2500 / 0 / 0] | 27 / 57 (54..63) / 120 (112..2666) [2500 / 0 / 0 / 0] |
| `own-middle-6` | 6 (5..6) / 30 (24..36) / 127 (77..875) [2500+0c, 0] | 564 (178..990) / 596 (228..1037) / 738 (378..1846) [2500 / 0 / 0] | 48 (46..49) / 109 (87..123) / 358 (173..1265) [2500 / 0 / 0 / 0] |
| `shared-middle-6` | 8 (7..10) / 43 (39..72) / 151 (89..170) [2500+0c, 0] | 638 (239..1043) / 681 (280..1120) / 832 (362..1481) [2500 / 0 / 0] | 36 (34..39) / 78 (63..112) / 209 (144..593) [2500 / 0 / 0 / 0] |
| `own-full-6` | 7 (6..9) / 45 (26..47) / 183 (128..1125) [2500+0c, 0] | 786 (318..940) / 851 (746..996) / 1998 (1256..4756) [2500 / 0 / 0] | >=816907 (>=641756..>=982437) / >=1200426 (>=997745..>=1458305) / >=1210000 (>=1007979..>=1468068) [2145 (2019..2249) / 0 / 355 (251..481) / 54 (11..145)] |
| `shared-full-6` | 2903 (2217..3584) / 103281 (58071..395227) / 125625 (105130..833137) [2405 (2039..2485)+0c, 0] | 25599 (24663..29221) / 132734 (108866..238534) / 182229 (122723..288018) [2500 / 0 / 0] | 6902 (4773..8037) / 220690 (185601..764383) / 308281 (249212..964371) [2413 (2126..2482) / 87 (18..374) / 0 / 0] |
| `own-full-inrt-6` | 9 (7..30) / 70 (64..188) / 856 (755..986) [2500+0c, 0] | 822 (368..985) / 929 (556..1037) / 1561 (1185..1814) [2500 / 0 / 0] | 54716 (48771..68433) / 245646 (209463..303432) / 274844 (262090..386095) [2500 (2498..2500) / 0 (0..2) / 0 / 0] |
| `shared-full-inrt-6` | >=2690 (>=2194..>=3808) / >=299323 (>=107485..>=593439) / >=342353 (>=119340..>=967769) [1651 (1546..2220)+0 (0..26)c, 0] | 51055 (35832..61519) / 453316 (240535..710004) / 502811 (266919..759500) [2500 / 0 / 0] | >=102110 (>=85498..>=140276) / >=382692 (>=360732..>=624000) / >=630886 (>=410719..>=1257074) [1731 (1635..2295) / 769 (205..865) / 0 (0..37) / 0] |
| `own-full-all` | 27 (9..29) / 1154 (746..2030) / 5050 (4024..6861) [2500+0c, 0] | 725 (222..960) / 5019 (4700..5736) / 9401 (8365..11329) [2500 / 0 / 0] | 274814 (24277..676364) / 1052519 (702044..1433746) / 1072525 (709127..1453764) [2500 / 0 / 0 / 0] |
| `shared-full-all` | >=1900 (>=1527..>=1900) / >=3966988 (>=154922..>=3966988) / >=3974986 (>=192225..>=3974986) [0 (0..1958)+0 (0..22)c, 0] | >=1705400 (>=28039..>=1975600) / >=3131400 (>=851343..>=3502731) / >=3181400 (>=888959..>=3552226) [1159 (1030..2500) / 1341 (0..1470) / 0] | >=96109 (>=5093..>=100601) / >=752330 (>=519215..>=3852000) / >=906399 (>=559204..>=3974000) [0 (0..2086) / 2500 (414..2500) / 0 (0..41) / 0] |
| `own-full-inrt-all` | 27 (9..29) / 1771 (1287..3224) / 6412 (4649..10298) [2500+0c, 0] | 780 (421..1024) / 5388 (4745..6559) / 8718 (8543..11927) [2500 / 0 / 0] | 62627 (55849..75249) / 424116 (346983..582899) / 565605 (416799..615493) [2500 / 0 / 0 / 0] |
| `shared-full-inrt-all` | >=2069 (>=1910..>=2069) / >=2013695 (>=1948786..>=2013695) / >=2017642 (>=1948788..>=2017642) [0 (0..413)+0 (0..31)c, 0] | >=940376 (>=303262..>=1754133) / >=1649584 (>=1092383..>=3067521) / >=1699079 (>=1141879..>=3117012) [2142 (1926..2500) / 358 (0..574) / 0] | >=297340 (>=193183..>=372316) / >=1154760 (>=971707..>=2468999) / >=1190750 (>=1021652..>=2926988) [1 (0..447) / 2382 (2014..2500) / 32 (0..117) / 0] |

### Ractor 0.16.7

| Cell | Probe h->s p50 / p99 / max (us) [obs+cens, inv] | Tick due->s p50 / p99 / max (us) [ran / miss / bad] | Caller Svc rt p50 / p99 / max (us) [done / ref / left / not_off] |
| --- | --- | --- | --- |
| `own-idle-6` | 4 / 16 (8..23) / 80 (78..147) [2500+0c, 0] | 648 (161..948) / 653 (202..958) / 842 (257..1288) [2500 / 0 / 0] | 33 (33..35) / 64 (60..89) / 159 (125..1906) [2500 / 0 / 0 / 0] |
| `shared-idle-6` | 5 / 25 (20..37) / 52 (47..145) [2500+0c, 0] | 638 (234..1033) / 1439 (1061..1744) / 1477 (1125..1763) [2500 / 0 / 0] | 27 (26..28) / 57 (39..77) / 150 (101..804) [2500 / 0 / 0 / 0] |
| `own-middle-6` | 6 (6..7) / 28 (24..37) / 102 (52..235) [2500+0c, 0] | 544 (293..955) / 567 (337..995) / 919 (656..1036) [2500 / 0 / 0] | 49 (46..53) / 116 (100..128) / 762 (320..1443) [2500 / 0 / 0 / 0] |
| `shared-middle-6` | 8 (7..9) / 42 (36..47) / 89 (78..2570) [2500+0c, 0] | 643 (240..1039) / 714 (291..1096) / 958 (427..4202) [2500 / 0 / 0] | 34 (33..35) / 75 (70..101) / 711 (140..2859) [2500 / 0 / 0 / 0] |
| `own-full-6` | 9 (8..10) / 37 (32..60) / 235 (91..2726) [2500+0c, 0] | 542 (329..954) / 651 (385..1036) / 964 (636..7450) [2500 / 0 / 0] | >=669968 (>=618068..>=1013449) / >=927966 (>=832124..>=1270736) / >=939631 (>=841973..>=1276680) [2289 (2112..2352) / 0 / 211 (148..388) / 0 (0..79)] |
| `shared-full-6` | 2554 (2067..2857) / 10942 (7864..13650) / 24098 (13919..31114) [2500+0c, 0] | 25525 (23965..28002) / 145283 (108984..213540) / 194780 (136999..263038) [2500 / 0 / 0] | 4621 (3505..6009) / 121666 (63116..131287) / 225181 (128223..324077) [2500 / 0 / 0 / 0] |
| `own-full-inrt-6` | 9 (8..9) / 81 (54..96) / 762 (623..1137) [2500+0c, 0] | 543 (367..941) / 701 (467..1089) / 3500 (1012..6179) [2500 / 0 / 0] | 55646 (48558..59079) / 243815 (182989..322633) / 262834 (205510..339447) [2500 (2496..2500) / 0 (0..4) / 0 / 0] |
| `shared-full-inrt-6` | 1917 (1776..2213) / 8027 (6569..9084) / 12647 (11285..21318) [2500+0c, 0] | 36458 (35787..46120) / 187649 (171872..303444) / 230048 (197995..352941) [2500 / 0 / 0] | 47157 (42798..58017) / 236896 (182029..326039) / 275914 (214523..376029) [2500 / 0 / 0 / 0] |
| `own-full-all` | 9 (9..11) / 1486 (977..1894) / 7834 (3730..9004) [2500+0c, 0] | 573 (354..949) / 5801 (4973..6582) / 9805 (8824..10681) [2500 / 0 / 0] | 59171 (10355..694195) / 960295 (690358..1316716) / 975577 (697934..1342694) [2500 / 0 / 0 / 0] |
| `shared-full-all` | 1804 (1673..2290) / 340091 (234143..625082) / 379234 (261076..646653) [2014 (1140..2258)+0c, 0] | >=940000 (>=581512..>=1301600) / >=1574506 (>=1255679..>=2390955) / >=1623998 (>=1305177..>=2438781) [2053 (1670..2500) / 447 (0..830) / 0] | 5629 (3629..97899) / 591862 (467376..920176) / 865107 (540921..1090147) [2136 (1260..2295) / 364 (205..1240) / 0 / 0] |
| `own-full-inrt-all` | 11 (9..11) / 1064 (863..1964) / 6807 (4136..7624) [2500+0c, 0] | 767 (358..1019) / 5108 (4834..6209) / 9426 (7733..11188) [2500 / 0 / 0] | 56475 (49373..60816) / 557538 (450427..962515) / 795663 (470892..995713) [2500 / 0 / 0 / 0] |
| `shared-full-inrt-all` | 1737 (1490..1869) / 223362 (35102..539966) / 271491 (63924..577090) [2262 (2056..2500)+0c, 0] | >=194863 (>=50861..>=445550) / >=1271110 (>=367818..>=1727837) / >=1320607 (>=417311..>=1777335) [2500 (2052..2500) / 0 (0..448) / 0] | 77228 (64702..129196) / 727895 (529064..1005797) / 934090 (831084..1055240) [2356 (2262..2500) / 144 (0..238) / 0 / 0] |

### Kameo 0.22.2

| Cell | Probe h->s p50 / p99 / max (us) [obs+cens, inv] | Tick due->s p50 / p99 / max (us) [ran / miss / bad] | Caller Svc rt p50 / p99 / max (us) [done / ref / left / not_off] |
| --- | --- | --- | --- |
| `own-idle-6` | 4 / 19 (12..23) / 45 (42..192) [2500+0c, 0] | 764 (365..1492) / 873 (565..1883) / 1225 (625..1915) [2500 / 0 / 0] | 33 (32..33) / 59 (43..77) / 167 (124..275) [2500 / 0 / 0 / 0] |
| `shared-idle-6` | 5 / 25 (20..27) / 81 (38..105) [2500+0c, 0] | 631 (231..1030) / 656 (246..1051) / 792 (461..1232) [2500 / 0 / 0] | 27 / 43 (39..54) / 109 (101..166) [2500 / 0 / 0 / 0] |
| `own-middle-6` | 7 (6..8) / 37 (30..44) / 99 (75..488) [2500+0c, 0] | 765 (474..1183) / 831 (623..1300) / 1283 (676..1446) [2500 / 0 / 0] | 50 (45..52) / 115 (86..129) / 344 (267..1834) [2500 / 0 / 0 / 0] |
| `shared-middle-6` | 9 (8..10) / 42 (39..51) / 138 (68..286) [2500+0c, 0] | 642 (243..1041) / 690 (278..1081) / 933 (336..1272) [2500 / 0 / 0] | 37 (36..37) / 77 (63..78) / 232 (199..346) [2500 / 0 / 0 / 0] |
| `own-full-6` | 9 / 150 (92..174) / 860 (576..1161) [2500+0c, 0] | 20436 (19801..22437) / 85236 (79639..95010) / 114923 (97486..123376) [2500 / 0 / 0] | >=692115 (>=620715..>=765103) / >=944180 (>=941372..>=1212000) / >=952102 (>=945879..>=1226658) [2283 (2140..2297) / 0 / 217 (203..360) / 0 (0..63)] |
| `shared-full-6` | 2616 (2209..2962) / 95505 (41733..198863) / 124377 (90668..227281) [2417 (2200..2500)+0c, 0] | 23990 (20758..25563) / 115935 (80997..231565) / 134992 (95992..260403) [2500 / 0 / 0] | 4919 (4314..7078) / 235992 (104867..245507) / 259145 (127692..373514) [2428 (2232..2500) / 72 (0..268) / 0 / 0] |
| `own-full-inrt-6` | 9 (8..11) / 228 (172..369) / 1682 (1230..1895) [2500+0c, 0] | 20245 (19040..21055) / 107747 (84867..136201) / 147344 (101155..180572) [2500 / 0 / 0] | 51859 (48331..52799) / 260387 (183978..274494) / 287759 (197300..293852) [2500 / 0 / 0 / 0] |
| `shared-full-inrt-6` | 2387 (2341..2850) / 166764 (109325..326683) / 206281 (126626..326711) [2338 (1885..2429)+0c, 0] | 32223 (30212..54286) / 222033 (162472..584208) / 270278 (198109..633705) [2500 / 0 / 0] | 51546 (50246..90691) / 354300 (270294..448063) / 430836 (303164..498592) [2302 (1977..2500) / 198 (0..523) / 0 / 0] |
| `own-full-all` | 9 (8..10) / 1204 (844..2161) / 7113 (4906..8507) [2500+0c, 0] | 18354 (16439..18953) / 102384 (80042..422475) / 125922 (97259..471952) [2500 / 0 / 0] | 285973 (9037..735207) / 1056591 (684136..1700321) / 1077469 (690244..1722332) [2500 / 0 / 0 / 0] |
| `shared-full-all` | not measured / not measured / not measured [0+0c, 0] | >=1849600 (>=558442..>=2193104) / >=3407930 (>=1709800..>=3747103) / >=3439600 (>=1759800..>=3796600) [1030 (902..1870) / 1470 (630..1598) / 0] | >=98316 (>=95371..>=108280) / >=717240 (>=381370..>=4788000) / >=767182 (>=411359..>=5498000) [0 / 2500 (2474..2500) / 0 (0..26) / 0] |
| `own-full-inrt-all` | 10 (9..11) / 2035 (1201..2102) / 7451 (3575..7819) [2500+0c, 0] | 20121 (18170..20716) / 128161 (114587..140443) / 152207 (141325..189938) [2500 / 0 / 0] | 61225 (53946..62862) / 489431 (413947..532074) / 523523 (512311..566204) [2500 / 0 / 0 / 0] |
| `shared-full-inrt-all` | not measured / not measured / not measured [0+0c, 0] | >=1915853 (>=704569..>=2505389) / >=2976843 (>=1857686..>=3869387) / >=3026311 (>=1907073..>=3918884) [1543 (902..2500) / 957 (0..1598) / 0] | >=272690 (>=208738..>=331955) / >=937711 (>=679807..>=1145044) / >=987696 (>=705656..>=1195024) [0 / 2500 (2424..2500) / 0 (0..76) / 0 (0..22)] |

## Appendix C: All 24 deliberate faults (caught on all three full trial builds; 30/30 suites exit 0 at `f0de0e8`)

- **Trial 1 (10):** `InboxLimitOffByOne`, `DuplicateWrite`, `FreePlaceOnTimeout`, `LeakPlaceOnTimeout`, `NoDisconnectCheck`, `LeakPlaceOnDrop`, `NoKeptAckPlaces`, `A2AnswersTimedOut`, `A3IgnoresShortWait`, `SingleTimerAsRefused`.
- **Trial 2 (2):** `TicksOnCommandLane`, `NoIdleTickWake`.
- **Trial 3 (12):** `KeepWaitingReplies`, `LateCrashReply`, `ReadinessStaysReady`, `FreshCallNotRefusedDuringRestart`, `ReplayQueuedCommand`, `ReplayAtShutdown`, `LetOldWaiterEnterNewBoard`, `NoErrorLine`, `NoRestartCap`, `KeepOldThread`, `RunOnWrongThread`, `ResetLeaseIds`.
