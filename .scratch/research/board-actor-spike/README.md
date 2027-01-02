# Board actor spike: plain Tokio, Ractor, and Kameo

Experimental comparison of plain Tokio (`1.55.1`), Ractor (`0.16.7`), and Kameo (`0.22.2`) for the `pachinko` board owner, run on `2027-01-02` on local branch `spike/t110-board-actor`.

## 1. The answer

Each of these is a team proposal. None is chosen; they wait for the maintainer.

- **Candidate: plain Tokio.** With our additions, all three pass every check. Plain Tokio and Kameo also need about the same code of our own (**473** and **456** lines, too close to rank). Ractor needs about 100 lines more (**576**) and promises less: it gives no way to wait until the board's thread has ended.
  The reason for plain Tokio is what is left of Kameo once it meets the rules. We had to replace its restart, its `ask` call, its thread, its timer and its panic counter. Those are the risky parts, and we own them either way. Kameo then adds 17 to 23 crates, and two of its calls panic where they should return an error (section 5).
- **What speaks against plain Tokio:** we own every rare case of the restart, and our review found mistakes in exactly that code, in all three candidates. A framework would also give later actors one common form.
- **What would change the proposal:** several actors that depend on each other and need shared supervision; or a Kameo release that repairs `enqueue`, restarts with an empty mailbox, and lets the actor's thread be joined.
- **The board's own thread: keep it**, with a Tokio runtime and timer of its own. When JSON work swamps the service (6 workers), commands start about 300 to more than 2,000 times sooner at p99, and ticks stay under 1 ms late instead of 130 to 450 ms. An idle or busy service gains nothing, and a call there takes up to 0.05 ms longer.
- **Full inbox: wait for a place for two thirds of the request deadline**, then refuse clearly. In a model with a scaled clock this answered a whole burst (10,000 of 10,000), as waiting does, and held in a long overload (19,491 of 30,000 answered, none too late), as turning away does.
- **Not shown:** the work of the real board, HTTP handlers, the write-ahead log, an owner that hangs (only a panic is caught), and any machine but one Mac.

### The decision table from the ticket

| Candidate | Ticket's "speaks for it" | Verdict | Ticket's "speaks against it" | Verdict |
| --- | --- | --- | --- | --- |
| Ractor | Supervision and maturity save code | **Does not hold:** `0.16.7` broke `ractor-supervisor 0.2.0`; about 100 more owned lines (576) for a weaker thread-exit promise | Additions replace most of what it gives | **Holds:** we own the semaphore gate, tick queue, supervisor, rolling cap, and still cannot join its thread |
| Kameo | Limit, `next` hook, and restart pass with few additions | **Holds in part:** limit and `next` work; built-in restart replays old asks, `ask` panics or blurs errors, `spawn_in_thread` delays ticks to `85 ms` | Old commands cannot be kept off the empty board simply | **Does not hold (with fresh actors):** fresh actor + mailbox per board solves it in 456 lines, by dropping Kameo's restart, `ask`, and `spawn_in_thread` |
| Plain Tokio | The other two need about as much owned code | **Holds:** 473 vs 456 (too close to rank by size) and 576 (Ractor), with 0 extra crates | We own the restart and its edge cases | **Holds:** restart, readiness, panic unwinding, and thread join are all our code |

## 2. The three side by side

| Dimension | Plain Tokio `1.55.1` | Ractor `0.16.7` | Kameo `0.22.2` |
| --- | --- | --- | --- |
| Trial 1: bounded inbox | Passes with additions (channel `L-1`; added disconnect + panic reuse) | Passes with additions (alone: unbounded, peak 12 for L=4) | Passes with additions (alone: `ask` hides handoff; added typed `tell` + `oneshot`) |
| Trial 2: ticks first | Passes with additions (alone: choice to omit priority lane) | Passes with additions (alone: FIFO ran 3 commands before tick) | Passes with additions (alone: choice to omit; `next` hook adds priority) |
| Trial 3: failure and restart | Passes with additions (alone: no restart) | Passes with additions (alone: no restart, no `ractor-supervisor`) | Passes with additions (alone: replays old asks, fails rolling cap) |
| Lines that we own (before -> after review) | `457 ->` **473** (+19 common) | `648 ->` **576** (+19 common) | `575 ->` **456** (+19 common) |
| Crates beyond Tokio (default / min) | **0** / **0** | **+37** / **+37** | **+23** / **+17** |
| Clean build time / binary size | `8.0 s` / `686 KiB` | `14.6 s` / `1,006 KiB` | `11.7 s` / `945 KiB` (min `10.9 s` / `946 KiB`) |
| `unsafe` / `cargo deny` | Tokio baseline / pass (0 dups) | `0` / pass (1 `syn` dup) | `1` (`src/error.rs:80`) / pass (default 1 `syn` dup; min 0) |
| What stays of the library | `mpsc`, `oneshot`, `select!`, runtime | `ThreadLocalActorSpawner`, `RpcReplyPort`, `SupervisionEvent` | Bounded `mpsc` wrapper, `ActorRef`, typed `tell`, `PreparedActor`, `Message`, `next`, `kill`/shutdown (no `ask`) |
| Mailbox bypassed? | No (separate tick channel polled first) | No (side tick queue drained via coalesced wake + `handle`) | No (`Actor::next` polls tick channel before mailbox) |
| Maturity (prior survey) | Core Rust async runtime | ~311K/mo; `0.16.7` broke `ractor-supervisor 0.2.0` | ~165K/mo; 21 breaking releases in 36; open supervision bugs (`#393`) |

**What is left of Kameo in the version that meets every rule:**

| Kameo still gives | We write ourselves |
| --- | --- |
| The mailbox with a limit (a wrapper around Tokio's channel) and a send with a time limit | A new mailbox for each board, and the rule for a full inbox |
| `Message` dispatch, and the `next` hook that lets ticks go first | The tick lane and its fixed schedule |
| `PreparedActor`: the life of one actor, and catching its panic | The thread, its runtime and timer, and joining it |
| `kill` and the result of a shutdown | Restart, the cap of 3 in 5 s, readiness |
| | Replies with a deadline, and the check for a caller that has gone (it no longer uses `ask`) |

## 3. Trials 1 to 3

With our additions, all three candidates pass every sound check across Trials 1 to 3 and catch all **24** deliberate faults (full fault list in Appendix C).

| Claim | Plain Tokio alone | Ractor alone | Kameo alone | What we broke on purpose |
| --- | --- | --- | --- | --- |
| Accepted unfinished work stays `<= L` and places reuse after timeouts and panics | Passes for `L >= 2`; panic reuse missing | Does not do it (unbounded: 13 accepted, peak 12 for L=4) | Limit holds; mid-call handoff not measurable on `ask().send()` | Off-by-one channel/permit, duplicate write, free or leak place on timeout or panic |
| Disconnected pulls skip; full-inbox rules and races stay consistent | Disconnect omitted by choice | Disconnect omitted by choice | Not measurable on `ask().send()` | Omit disconnect check, wrong refusal/timeout code, ignore kept ack places, single timer |
| Ready ticks run before queued commands and wake an idle board | Priority omitted by choice; idle wake passes | Does not do it (FIFO ran 3 commands before tick); idle wake passes | Priority omitted by choice; idle wake passes | Send ticks on the FIFO command lane; suppress idle tick wake |
| Panic settles callers in 500 ms; readiness is `not_ready`; no old work runs on empty board | Settling passes; no restart | Does not do it (no waiters, no restart) | Does not do it (replays queued and waiting asks onto empty board) | Keep reply ports open, delay crash reply past 500 ms, leave readiness `Ready`, replay old queued/waiting work |
| Log 1 stderr error per panic; stop after 3 in rolling window; bound threads; rising leases | No restart | No restart (by choice) | Fails rolling window (resets only after idle gap); threads and leases pass | Drop stderr line, ignore restart cap, keep old thread, run on wrong thread, reset lease IDs |

**Hardening:** Review caught five false passes in earlier drivers—missed duplicate writes, three separate 500 ms deadlines, pre-shutdown audits, a sticky wait flag, and loose thread checks—and closed all five with permanent controls and deliberate faults. We also fixed a race-test starvation bias and added a held pre-panic tick and rolling-window check.

## 4. The full inbox (stand-in overload model)

Plain Tokio stand-in: `100 us` spin per op, `30 ms` request deadline, `300 ms` lease TTL, `L = 64` (full inbox = `6.4 ms`), median of 3 runs (full ranges in Appendix A). Retried acks add load; late writes are still stored after the caller times out. On the 0.5x control load (`10,000` offers), all four rules answered `10,000/10,000` with `0` refused and `0` lapsed.

| Burst (`0.3x + 200/100 ms`, 10k offers) | Answered in time | Refused | Lapsed leases |
| --- | ---: | ---: | ---: |
| Wait full deadline (A1 / A2) | 10,000 | 0 | 0 / 3,333 |
| **Wait two thirds of deadline (20 ms)** | **10,000** | **0** | **0 / 3,333** |
| Short wait (A3, 3 ms) | 8,704 | 1,296 | 0 / 3,333 |
| Turn away at once (A4, 0 ms) | 8,183 | 1,817 | 0 / 3,333 |

| Long overload (`1.5x`, 30k offers) | Answered in time | Applied late | Refused | Leases lapsed, of 10,000 | Board time on commands that finished after their caller had given up |
| --- | ---: | ---: | ---: | ---: | ---: |
| Wait full deadline, unknown (A1) / refusal (A2) | 917 / 933 | 13,504 / 12,895 | 0 / 16,172 | 2,902 / 3,019 | 95.8% / 95.8% |
| Short wait (A3, 3 ms) / with kept ack places | 18,916 / 19,289 | 0 / 0 | 11,084 / 10,711 | 0 / 0 | 0.0% / 0.0% |
| **Wait two thirds of deadline (20 ms)** | **19,491** | **0** | **10,509** | **2** | **0.0%** |
| Turn away at once (A4, 0 ms) | 19,539 | 0 | 10,461 | 1,723 | 0.0% |
| Oversized inbox (`L = 512`, A2 / A4) | 849 / 833 | 13,272 / 15,797 | 15,919 / 13,321 | 3,656 / 2,725 | 96.2% / 96.3% |
| A2 + skip every disconnected op (incl. writes) | 17,306 | 951 | 0 | 38 | 10.0% |
| A2 + cap 150 requests in flight at the door | 19,725 | 0 | 10,275 | 1,989 | 0.0% |

**Sizing formula:** a request finishes in time only while `L * op_work < req_timeout - entrance_wait`. At a `30 s` deadline with `20 s` entrance wait (`10 s` left), `L` must stay well below `100,000` ops at `100 us` or `2,000` ops at `5 ms`; at `L = 512` (`51 ms > 30 ms`), even turning callers away at once collapses (~96% of the board's time goes to callers that have given up). Skipping every disconnected command drops writes whose client hung up; capping requests at the door preserves write semantics but still lapses ~2,000 acks without priority. **Limit:** 1,000x scaled clock on a busy Mac; an indication, not a production benchmark.

## 5. Kameo at a restart, and the `enqueue` bug

- **What happens:** Kameo's built-in supervision reuses the same `ActorId` and `mailbox_rx` across restarts (`src/supervision.rs:682-715`), and its drain helper returns immediately when an actor has no supervised children (`src/actor/spawn.rs:390-427`), so queued and waiting `ask`s run on the empty replacement board. Separately, `AskRequest::{enqueue, try_enqueue}` default the message type to `()` (`src/request/ask.rs:195,389`) and panic on `downcast_message::<()>().unwrap()` (`src/error.rs:309,321,324,344,347`) whenever the mailbox is full, times out, or closes; and typed `AskRequest::send()` cannot separate queued from waiting callers on death because `drain_undelivered` (`src/actor/spawn.rs:444`) returns `ActorNotRunning` for both.
- **What we do about it:** Drop Kameo's built-in restart and `ask` API entirely. Spawn a fresh `PreparedActor` with a fresh bounded mailbox on our own OS thread running a private `current_thread` runtime, send commands with typed `TellRequest` (`try_send` / `mailbox_timeout`) plus a `oneshot` reply, and join the OS thread on shutdown and restart. This replaces generation tags and removes 119 owned lines (`575 -> 456`) while closing both race windows.
- **How we know:** Across 8 panics on a leaf Kameo actor using `ask`, all **24 of 24 queued asks** and all **72 of 72 waiting asks** ran on the empty replacement board (`Write count: 3` on a single panic). An idle helper child with 0 ms delay still leaked all 72 waiters; a 30 ms child delay bounced them only as a wall-clock trick that failed 500 ms crash classification and leaked calls during `on_start`. Standalone tests reproduced the `enqueue` panic on `u8` vs `()`, and four unit tests on the fresh-mailbox form verified zero panics when a mailbox closes between check and send, `Crashed` (never `NotReady`) on death right after handoff, preserved completed replies, and real OS-thread exit before `stopped()` returns.

## 6. Trial 4: dedicated thread under JSON load

A dedicated OS thread with its own Tokio runtime keeps the board and its timed ticks steady when JSON parsing swamps the service workers (cutting command waits ~300x to >2,000x and keeping ticks under `1 ms` vs `130–450 ms`), while doing the same JSON work (`94–113%` of shared). On a busy service with free workers (`4` JSON tasks on `6` workers), differences are small (< `0.06 ms` commands/callers, < `1 ms` ticks). What the caller sees under full load depends on where the call starts: inside-runtime callers benefit on Plain Tokio and Kameo (avoiding `198–769` refusals), whereas outside-pacer callers wait longer on `own` because Tokio `1.55.1` routes both external spawns and cross-thread wakes through the global `inject` queue.

On an idle service (`6` workers, `0` JSON tasks), all three stayed under `0.03 ms` command start, `1.5 ms` ticks, and `0.09 ms` caller round trip (`own` added `0.01–0.03 ms` to caller round trip). The three tables measure the trial builds; for Kameo that is its ready-made `spawn_in_thread`, not the repaired form below. Figures are medians of five 5 s runs in **ms** (two significant digits; full microsecond table with ranges and sample counts in Appendix B).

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

**Kameo's timer proof:** In the quiet runs, Kameo's `spawn_in_thread` kept commands steady (`0.15 ms`) while ticks stalled to `85 ms` (`80–95 ms`), pointing to its shared service-runtime timer (`Handle::current()`). A back-to-back 0.5 s comparison shows the cause: replacing `spawn_in_thread` with `PreparedActor` on a private `current_thread` runtime (+3 owned lines) dropped tick p99, with inside calls, from `85.3 ms` to `1.15 ms` (74x lower) at matching JSON work (`416` vs `434 MiB`); in the 0.5 s pair with outside calls , tick p99 fell from `82.4 ms` to `0.79 ms` (though JSON work differed: `442` vs `227 MiB`). **Limits:** Tokio timers step in `1 ms` ticks; grid join matches within `10 us`; 18 cores of two kinds (6 fast, 12 slow, macOS, no pinning); desktop apps ran (`uptime` load `8.11` to `36.15`, zero builds/tests); p99 describes these runs, not a promise.

## 7. Trial 5: the price

Clean scope (`L >= 2`, no kept ack places), formatted with `rustfmt --edition 2024`, excluding comments, blanks, and fault code; `Unplaced lines: 0`. Plain Tokio (`473`) and Kameo (`456`) are too close to rank by size (a few tens of lines are style); Ractor has about 100 more in this snapshot (`576`) while giving a weaker exit and startup promise. A byte limit on accepted work (T109) would require an external gate in front of all three.

| Metric / Part | Plain Tokio | Ractor `0.16.7` | Kameo `0.22.2` |
| --- | ---: | ---: | ---: |
| `inbox limit` / `ticks first` / `disconnect check` | 63 / 24 / 3 | 130 / 78 / 6 | 80 / 48 / 6 |
| `restart and readiness` / `cap and stop` / `thread` / `rest` | 137 / 66 / 70 / 110 | 170 / 90 / 23 / 79 | 138 / 87 / 26 / 71 |
| **Lines that we own (before -> after review)** | `457 ->` **473** (433+40) | `648 ->` **576** (516+60) | `575 ->` **456** (416+40) |
| Common helpers (all 3) / lines only for the test driver | 19 / 27 | 19 / 55 | 19 / 36 |
| Kept ack places (partial helper-only estimate) | +73 (+`Admission`)* | +18 (2nd sem)* | +73 (+`Admission`)* |
| OS-thread join & startup-failure stop | Yes (`JoinHandle`, stops on error) | **No** (drops thread handle; spawner can panic on thread/runtime start) | Yes (`PreparedActor` + own thread, stops on error) |
| Extra crates beyond Tokio (default / min) | **0** / **0** | **+37** / **+37** | **+23** / **+17** |
| Lockfile packages (default / min, incl. root) | 8 / 8 | 60 / 60 | 31 / 25 |
| `cargo deny` (`licenses bans sources`, offline) | pass (0 dups) | pass (1 `syn` dup) | pass (default 1 `syn` dup; min 0) |
| `unsafe` blocks in library source | Tokio baseline | 0 | 1 (`src/error.rs:80`) |
| Clean release build time / binary size (default; min) | `8.0 s` / `686 KiB` | `14.6 s` / `1,006 KiB`; `14.8 s` / `1,005 KiB` | `11.7 s` / `945 KiB`; `10.9 s` / `946 KiB` |

*Partial estimate excludes per-candidate wiring. `ractor 0.16.7` removed an unsound `unsafe impl Sync` on `MessagingErr<T>`, breaking `ractor-supervisor 0.2.0` (`E0277` at `src/core.rs:333`, exit 101).

## 8. Proposed text for Decision 0019 (do not edit 0019 yet)

Changes to `docs/decisions/0019-service-runtime-tokio-and-http.md`:

- **Context table ("The queue never refuses for capacity"):** replace with the maintainer's full-inbox choice if capacity refusal is adopted.
- **Decision paragraph 1 ("own the board in one task without a mutex"):** replace with the chosen candidate, thread model, and visible restart supervisor.
- **Decision paragraph 3 ("One owner task gives every action and tick one total order..."):** add disconnect skipping, bounded-wait full-inbox rule, restart isolation, and rising lease IDs.
- **Rejected alternatives:** add Ractor and Kameo (if plain Tokio is chosen).
- **Consequences:** add empty-restart rank loss until the write-ahead log exists, and note that owner hangs are not caught by panic supervision.

> **Decision (proposed replacement paragraphs):** We will run `pachinko` on `tokio`, serve HTTP/1.1 with JSON through `axum`, and own the board without a mutex using `[OPEN: candidate — team proposal: plain Tokio bounded mpsc(L - 1), oneshot replies, biased select! with ticks first]` running on `[OPEN: dedicated thread — team proposal: a dedicated OS thread with its own current-thread Tokio runtime]`. We will store records in memory until a write-ahead log adds a second store.
>
> Ready ticks use a separate channel polled before commands; disconnected pulls are skipped via `oneshot::Sender::is_closed()`. When the inbox is full, callers wait up to `[OPEN: full-inbox rule — team proposal: two thirds of remaining --request-timeout-ms]` and receive a clear capacity refusal if never accepted; once accepted, a late reply returns `408` with unknown outcome, and `L * op_work` must stay well below the remaining deadline.
>
> On an owner panic, in-flight and queued calls fail clearly, `/readyz` returns `503` `not_ready` until the replacement board is live, one `board-error` line is written to stderr, no pre-panic command or tick runs on the new board, and lease IDs keep rising monotonically. After 3 panics in a rolling 5 s window, the service stops cleanly (non-zero exit, 0 owner threads). Until the write-ahead log is in place, a restart starts empty and loses remembered ranks; once the log is in place, a restart must rebuild state without losing remembered ranks.
>
> **Consequences (additions):** (Bad) Until the write-ahead log exists, an owner panic loses in-memory records and remembered ranks. (Bad) Owner panics unwind and trigger restart; an infinite loop or deadlock on the owner thread is not caught.

## 9. What each maintainer choice on the full inbox changes

| Maintainer choice | Code & config change | Spec / HTTP API change | Operational trade-off |
| --- | --- | --- | --- |
| **A1** (wait full deadline, `408`) | None | None | Absorbs bursts; collapses under overload (~96% of the board's time goes to callers that have given up) unless paired with a door cap |
| **A2** (wait full deadline, refusal) | Refusal policy on give-up | New full-inbox code; clarify `NeverRefusedForCapacity` | Same overload collapse unless paired with a door cap; clear refusal before handoff |
| **A3** (short wait, e.g. 3 ms scaled) | Add wait-budget setting | New code + setting; clarify `NeverRefusedForCapacity` | Resists overload (no late work); refuses ~13% of a 200-op burst |
| **Wait two thirds of deadline** | Derived from `--request-timeout-ms` | New full-inbox code; clarify `NeverRefusedForCapacity` | Absorbs bursts (100% answered) and resists overload (no late work, 2 of 10,000 leases lapsed) |
| **A4** (turn away at once) | Zero wait (`Now`) | New full-inbox code; clarify `NeverRefusedForCapacity` | Refuses ~18% of bursts; ~17% ack lapses under overload (retry flood) |
| **Kept places for acks** | Tokio/Kameo add `Admission` (+73*); Ractor +2nd sem (+18*) | Scope wording for lease actions (`ack`/`nack`/`release`) | Cuts short-wait lapses to 0/10k; needs cap against bogus lease IDs |

## 10. Not tried, and how to run it again

- **Not tried:** acks-first inside the inbox, owner hangs (deadlock/infinite loop), HTTP/axum routes and two-step shutdown, real `libpachinko` board, write-ahead log and durable replies, Linux/x86_64. Clean scope omits `L = 1` and kept ack places (both tested in full builds).
- **Environment & commits:** Apple M5 Pro (18 cores: 6 fast, 12 slow), macOS (`aarch64-apple-darwin`), `2027-01-02`; `tokio 1.55.1`, `ractor 0.16.7`, `kameo 0.22.2`, `ractor-supervisor 0.2.0`, `serde_json 1.0.157`. Throwaway local branch `spike/t110-board-actor` from `main` `40a13dc` (frozen T1–T3 `55f997a`, clean1 `4cb6cc2`, quiet Trial 4 `242e65a`, clean2/price `f0de0e8`), folder `spike/board-actor/`.
- **Recipes (from `spike/board-actor/`):** `just lint`, `just test-one kameo`, `just trial <1|1f|1g|2|3>`, `just broken <1|1f|1g|2|3>`, `just clean-one <crate> <1|1f|1g|2|3>`, `just trial1h-{control,overload,remedies,burst}`, `just trial4-smoke <crate>`, `just trial4 <crate> <out.jsonl>`, `just trial4-table <in.jsonl>`, `just count`, `just price-{tree,deny,build}`, `just supervisor-check`.

---

## Appendix A: Full-inbox stand-in spreads (min..max across 3 runs)

| Group | L | Rule | Offers | Answered in time | Applied late | Clearly refused | Lapsed leases | Board time on late commands |
| --- | ---: | --- | ---: | --- | --- | --- | --- | --- |
| Control (0.5x) | 64 | A1–A4 | 10,000 | 10,000 | 0 | 0 | 0 / 3,333 | 0.0% |
| Overload (1.5x) | 64 | A1 / A2 | 30,000 | 913..957 / 911..998 | 13,175..13,514 / 12,604..13,113 | 0 / 15,976..16,398 | 2,811..3,343 / 3,008..3,063 | 95.7..95.8% / 95.3..95.8% |
| Overload (1.5x) | 64 | A3 (3 ms) / A3 + kept acks | 30,000 | 17,958..19,344 / 19,285..19,374 | 0..4 / 0 | 10,656..12,038 / 10,626..10,715 | 0..18 / 0 | 0.0..0.7% / 0.0% |
| Overload (1.5x) | 64 | Wait 2/3 deadline (20 ms) | 30,000 | 18,783..19,607 | 0 | 10,393..11,217 | 0..9 | 0.0% |
| Overload (1.5x) | 64 | A4 (0 ms) / A4 + kept acks | 30,000 | 19,444..19,615 / 18,578..19,651 | 0 / 0..41 | 10,385..10,556 / 10,349..11,381 | 1,469..1,763 / 1,225..1,272 | 0.0% / 0.0..0.3% |
| Overload (1.5x) | 512 | A2 / A4 | 30,000 | 809..867 / 808..882 | 13,189..14,158 / 15,739..15,995 | 14,993..15,944 / 13,197..13,428 | 2,984..3,921 / 2,648..2,775 | 96.1..96.2% / 96.1..96.4% |
| Remedies (1.5x) | 64 | A2 + skip all disconnected | 30,000 | 16,852..17,671 | 877..993 | 0..10 | 6..41 | 9.8..10.0% |
| Remedies (1.5x) | 64 | A2 + door cap 150 | 30,000 | 19,533..19,726 | 0 | 10,274..10,467 | 1,916..2,143 | 0.0% |
| Burst | 64 | A1 / A2 / Wait 2/3 deadline | 10,000 | 10,000 | 0 | 0 | 0 / 3,333 | 0.0% |
| Burst | 64 | A3 (3 ms) / A4 (0 ms) | 10,000 | 8,699..8,765 / 8,178..8,190 | 0 | 1,235..1,301 / 1,810..1,822 | 0 / 3,333 | 0.0% |

## Appendix B: Full Trial 4 table (microseconds, median and min..max across 5 runs)

Each cell sent 2,500 clean probe calls and 2,500 service-runtime calls over 5 s (0.5 s warm-up, 0.5 s drain, 20 us work, 2 ms grid). `>=` marks lower bounds when censored leftovers or missed ticks affect the rank.

| Cell (workers, JSON tasks) | Plain Tokio: probe h->s / tick / svc rt p99 (probe n, svc done) | Ractor `0.16.7`: probe h->s / tick / svc rt p99 (probe n, svc done) | Kameo `0.22.2`: probe h->s / tick / svc rt p99 (probe n, svc done) |
| --- | --- | --- | --- |
| `6w idle` own | 21 (17..27) / 621 (347..958) / 86 (65..109) (2500, 2500) | 16 (8..23) / 653 (202..958) / 64 (60..89) (2500, 2500) | 19 (12..23) / 873 (565..1883) / 59 (43..77) (2500, 2500) |
| `6w idle` shared | 28 (28..31) / 658 (264..1059) / 57 (54..63) (2500, 2500) | 25 (20..37) / 1439 (1061..1744) / 57 (39..77) (2500, 2500) | 25 (20..27) / 656 (246..1051) / 43 (39..54) (2500, 2500) |
| `6w middle (4)` own | 30 (24..36) / 596 (228..1037) / 109 (87..123) (2500, 2500) | 28 (24..37) / 567 (337..995) / 116 (100..128) (2500, 2500) | 37 (30..44) / 831 (623..1300) / 115 (86..129) (2500, 2500) |
| `6w middle (4)` shared | 43 (39..72) / 681 (280..1120) / 78 (63..112) (2500, 2500) | 42 (36..47) / 714 (291..1096) / 75 (70..101) (2500, 2500) | 42 (39..51) / 690 (278..1081) / 77 (63..78) (2500, 2500) |
| `6w full (24)` own | 45 (26..47) / 851 (746..996) / >=1200426 (997745..1458305) (2500, 2145) | 37 (32..60) / 651 (385..1036) / >=927966 (832124..1270736) (2500, 2289) | 150 (92..174) / 85236 (79639..95010) / >=944180 (941372..1212000) (2500, 2283) |
| `6w full (24)` shared | 103281 (58071..395227) / 132734 (108866..238534) / 220690 (185601..764383) (2405, 2413) | 10942 (7864..13650) / 145283 (108984..213540) / 121666 (63116..131287) (2500, 2500) | 95505 (41733..198863) / 115935 (80997..231565) / 235992 (104867..245507) (2417, 2428) |
| `6w full-inrt (24)` own | 70 (64..188) / 929 (556..1037) / 245646 (209463..303432) (2500, 2500) | 81 (54..96) / 701 (467..1089) / 243815 (182989..322633) (2500, 2500) | 228 (172..369) / 107747 (84867..136201) / 260387 (183978..274494) (2500, 2500) |
| `6w full-inrt (24)` shared | >=299323 (107485..593439) / 453316 (240535..710004) / >=382692 (360732..624000) (1651, 1731) | 8027 (6569..9084) / 187649 (171872..303444) / 236896 (182029..326039) (2500, 2500) | 166764 (109325..326683) / 222033 (162472..584208) / 354300 (270294..448063) (2338, 2302) |
| `18w full (72)` own | 1154 (746..2030) / 5019 (4700..5736) / 1052519 (702044..1433746) (2500, 2500) | 1486 (977..1894) / 5801 (4973..6582) / 960295 (690358..1316716) (2500, 2500) | 1204 (844..2161) / 102384 (80042..422475) / 1056591 (684136..1700321) (2500, 2500) |
| `18w full (72)` shared | not measured (3/5; 2/5: 154922..>=3966988) / >=3131400 (851343..3502731) / >=752330 (519215..3852000) (0, 0) | 340091 (234143..625082) / >=1574506 (1255679..2390955) / 591862 (467376..920176) (2014, 2136) | not measured (5/5) / >=3407930 (1709800..3747103) / >=717240 (381370..4788000) (0, 0) |
| `18w full-inrt (72)` own | 1771 (1287..3224) / 5388 (4745..6559) / 424116 (346983..582899) (2500, 2500) | 1064 (863..1964) / 5108 (4834..6209) / 557538 (450427..962515) (2500, 2500) | 2035 (1201..2102) / 128161 (114587..140443) / 489431 (413947..532074) (2500, 2500) |
| `18w full-inrt (72)` shared | not measured (3/5; 2/5: >=1948786..>=2013695) / >=1649584 (1092383..3067521) / >=1154760 (971707..2468999) (0, 1) | 223362 (35102..539966) / >=1271110 (367818..1727837) / 727895 (529064..1005797) (2262, 2356) | not measured (5/5) / >=2976843 (1857686..3869387) / >=937711 (679807..1145044) (0, 0) |

## Appendix C: All 24 deliberate faults (caught on all three candidates)

- **Trial 1 (10):** `InboxLimitOffByOne`, `DuplicateWrite`, `FreePlaceOnTimeout`, `LeakPlaceOnTimeout`, `NoDisconnectCheck`, `LeakPlaceOnDrop`, `NoKeptAckPlaces`, `A2AnswersTimedOut`, `A3IgnoresShortWait`, `SingleTimerAsRefused`.
- **Trial 2 (2):** `TicksOnCommandLane`, `NoIdleTickWake`.
- **Trial 3 (12):** `KeepWaitingReplies`, `LateCrashReply`, `ReadinessStaysReady`, `FreshCallNotRefusedDuringRestart`, `ReplayQueuedCommand`, `ReplayAtShutdown`, `LetOldWaiterEnterNewBoard`, `NoErrorLine`, `NoRestartCap`, `KeepOldThread`, `RunOnWrongThread`, `ResetLeaseIds`.
