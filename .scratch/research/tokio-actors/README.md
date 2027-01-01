# Gleam-like actors, bidirectional communication, and supervision on Rust and Tokio

**Date:** 2026-12-31
**Scope:** Primary-source survey of Rust libraries and patterns built on Tokio that mirror
Gleam's OTP actor model (`gleam_otp` v1.3.0 and `gleam_erlang` v1.3.0), focusing on
bidirectional communication and supervision.
**Evidence labels:** Claims are tagged *(read in docs)*, *(read in source)*, or *(reported)*.
Nothing from the surveyed crates was compiled, run, or benchmarked in this workspace. "Not found"
means the pages read were silent, not proof of absence.

---

## 1. Summary and comparison matrix

No single Rust crate replicates every part of Gleam's `gleam_otp` model on Tokio, because Rust
and Tokio differ from the BEAM at the runtime layer (shared heap, cooperative cancellation, and
bounded channels). Instead, the late-2026 Tokio ecosystem splits into five clear approaches
depending on which part of Gleam OTP matters most:

- **Closest to Gleam's pure state-machine actor style and explicit `ReplyTo`:** **`tellus`
  v0.6.0** *(read in docs, read in source)*. Its `receive` handler is a synchronous function
  taking state by value and returning the next state, every actor has one message type
  (`ActorRef<M>`), replies travel via an explicit `ReplyTo<R>` inside the message, and its death
  watch strictly orders `Terminated` behind all prior messages. Its main gap versus `gleam_otp`
  is supervision: it restarts actors individually with backoff, with no `OneForAll` or
  `RestForOne` sibling trees.
- **Closest to Gleam's OTP supervision trees with broad adoption:** **`kameo` v0.22.2**
  *(read in docs, reported)*. It runs on multi-threaded Tokio, bounds mailboxes to 64 messages by
  default, offers `OneForOne` / `OneForAll` / `RestForOne` supervision trees (since v0.20),
  preserves queued mailbox messages across restarts, and exposes typed one-way (`Recipient<M>`)
  and bidirectional (`ReplyRecipient<M, Ok, Err>`) handles. Two caveats: it uses per-message
  handler traits (type-erased mailbox) instead of one message enum, and an open bug on v0.22.2
  (issue `#393`) showed terminal children staying retained in `Links::children` and breaking
  sibling restarts under `OneForAll` / `RestForOne`.
- **Most widely battle-tested Erlang `gen_server` style:** **`ractor` v0.16.7**
  *(read in docs)*. Like Gleam, each actor has one message enum and embeds a typed reply port
  (`RpcReplyPort<T>`) inside request variants (`call` / `call_t` / `call_and_forward`). Its main
  gaps for Gleam-like work: general actor mailboxes are always unbounded, supervision events can
  overtake earlier messages from a dying child, and general supervision notifies the parent
  without built-in `OneForOne` / `RestForOne` restart strategies (only its `factory` worker pools
  restart workers automatically).
- **Most faithful to Erlang/OTP supervision semantics (younger crates):** **`beamless` v0.18.0**
  (formerly `tokio-actors`) and **`spawned-concurrency` v0.9.2** (`lambdaclass/spawned`)
  *(read in docs)*. Both implement `OneForOne`, `OneForAll`, and `RestForOne` on Tokio with
  explicit lists of OTP departures. `beamless` also has `SimpleOneForOne`, bounded mailboxes
  (64), priority lanes, and a `behavior` state-returning mode, though its community is small (29
  GitHub stars). `spawned-concurrency` pairs `#![forbid(unsafe_code)]` with TLA+ model checking,
  deterministic simulation, and production canary runs in Ethrex/Ethlambda, and explicitly tracks
  `gleam_otp` 1.3 gaps on its roadmap — though dynamic supervisors (v0.10) and bounded mailboxes
  (v0.11) remain on its roadmap.
- **Lightweight / zero-framework option:** **Hand-rolled Tokio actors** (`mpsc` + `oneshot` +
  `biased` `tokio::select!`) paired with **`tokio-graceful-shutdown` v0.20.0** (for shutdown
  trees) or **`task-supervisor` v0.6.0** / **`taskforeman`** (for restart loops with backoff and
  live channel reuse) *(read in docs)*.

### Capability matrix

| Option (Version) | Mailbox & typing | Bidirectional style | Supervision trees | Death watch ordering | Backpressure | Licence & maturity |
| --- | --- | --- | --- | --- | --- | --- |
| **Gleam OTP** (`gleam_otp` 1.3.0, BEAM baseline) | 1 enum per `Subject(msg)`; composable `Selector` | `Subject(reply)` in msg + `process.call` (panics on timeout) | `static_supervisor` (`OneForOne`/`OneForAll`/`RestForOne`), `factory_supervisor` | BEAM per-sender FIFO (`monitor` / `trap_exits`) | Unbounded mailboxes | Apache-2.0; BEAM standard |
| **`ractor`** `0.16.7` | 1 `Msg` enum; 4 priority lanes (`Signal` > `Stop` > `Supervision` > `Msg`) | `RpcReplyPort<T>` in msg; `call`, `call_t`, `call_and_forward` | Linked tree notifies `SupervisionEvent`; restarts are user code (factories auto-restart) | `SupervisionEvent` outranks regular messages *(read in docs)* | Unbounded (factories can bound & shed) | MIT; mature (~2M downloads) |
| **`kameo`** `0.22.2` | Per-message `Message<M>` traits; `Recipient` / `ReplyRecipient` | `ask` / `tell` with timeouts; mailbox survives restart | `OneForOne`, `OneForAll`, `RestForOne` + restart limit (5/5s default); check `#393` | `on_link_died`; order vs. prior messages undocumented *(read in docs)* | Bounded (default 64) or unbounded | MIT OR Apache-2.0; active (~1.4k stars) |
| **`tellus`** `0.6.0` | 1 `Message` enum; sync `receive` state machine; opt-in `Timers` & `Stash` | `ReplyTo<R>` in msg (`reply_to` in-actor, `ask` at boundary); `pipe_to_self` | Per-actor `Stop` or `Restart` with exponential backoff & `max_restarts`; no sibling strategies | **Ordered FIFO:** `Terminated` arrives strictly after all delivered messages *(read in docs)* | Unbounded default; bounded drops to dead letters | Apache-2.0; young (2026, ~98 stars) |
| **`beamless`** `0.18.0` | 1 `Message` + `Response` trait (plus `behavior`, `statem`, `event`); priority alias lane | `send` / `send_timeout` (`AskError::Timeout { enqueued }`), `notify`, `request` | `OneForOne`, `OneForAll`, `RestForOne`, `SimpleOneForOne`, budgets, escalation, abort ladder | Death plane outranks priority & mailbox *(read in docs)* | Bounded (default 64) | MIT OR Apache-2.0; young (~29 stars) |
| **`spawned-concurrency`** `0.9.2` | `#[protocol]` traits + `#[actor]` handlers; Tokio `tasks` or OS `threads` | Typed method calls (`#[request_handler]` / `#[send_handler]`), `PendingReply`, `pipe_to_self` | Nested `OneForOne`, `OneForAll`, `RestForOne` (TLA+-checked); dynamic sup planned v0.10 | Links, monitors, `trap_exit` (OTP-aligned) | Unbounded today (bounded admission planned v0.11) | MIT; `#![forbid(unsafe_code)]`, Ethrex/Ethlambda canaries |
| **`elfo`** `0.2.0-alpha.21` | Heterogeneous `msg!` over `ctx.recv()` + `ctx.attach(source)` | `ctx.request()` + linear `RequestToken` (warns if dropped) | Group-level `RestartPolicy::{never, on_failure, always}` + backoff; no sibling tree strategies | Actor statuses & lifecycle messages | Bounded mailboxes | MIT; alpha tag, used in production (~408 stars) |
| **`actix`** `0.13.6` | Per-message `Handler<M>` on single-threaded `actix-rt` arbiters | `Addr::send` / `do_send` / `try_send` | Single-actor `Supervisor::restarting` (same instance, no limit/tree) | None *(read in docs)* | Bounded (default 16), but `send`/`do_send` bypass cap | MIT OR Apache-2.0; **soft-deprecated** |
| **Hand-rolled Tokio** + `tokio-graceful-shutdown` `0.20.0` / `task-supervisor` `0.6.0` | 1 command enum per `mpsc::Sender`; `biased` `tokio::select!` | `oneshot::Sender<R>` in enum; full control of lanes & timeouts | Shutdown trees (`tokio-graceful-shutdown`) or flat restarts (`task-supervisor`); sibling trees are user code | Manual (send final msg before closing channel) | Bounded `mpsc` with backpressure or `try_send` | MIT / Apache-2.0; Tokio standard |

---

## 2. The Gleam OTP baseline (and what does not transfer to Tokio)

### What makes Gleam's actor model distinct

Unlike untyped Erlang `gen_server` or Elixir `GenServer`, `gleam_otp` v1.3.0 and `gleam_erlang`
v1.3.0 enforce static typing across mailboxes, replies, and multi-input selection
*(read in docs)*:

| Gleam OTP primitive (`gleam_otp` / `gleam_erlang` v1.3.0) | What it does | Closest Rust + Tokio equivalent |
| --- | --- | --- |
| `Subject(msg)` | Typed send/receive handle owned by one process. | `mpsc::Sender<Msg>` or `ActorRef<Msg>` (`ractor`, `tellus`), `Recipient<M>` / `ReplyRecipient` (`kameo`). |
| `Name(msg)` + `named_subject(name)` | Typed process-name indirection so callers keep sending across supervisor restarts (backed by Erlang atoms; must be allocated at startup). | Runtime-retained mailbox behind `ActorRef` (`kameo`, `tellus`, `beamless`), supervisor-owned `mpsc::Receiver` (`task-supervisor`, `taskforeman::BorrowedChannel`), or typed registry lookup (`ractor::registry`). |
| `Selector(payload)` (`select`, `select_map`, `select_monitors`, `select_trapped_exits`) | Composable multi-source receive mapping heterogeneous subjects, monitors, and exits into one actor message type. | `tokio::select!` (with `biased;` for lane priority) over multiple channels/timers, or `elfo`'s `ctx.attach(source)`. |
| `actor.new` / `new_with_initialiser` + `fn(state, msg) -> Next(state, msg)` | Functional state machine: state passed by value, returns `continue(next)`, `with_selector`, `stop()`, or `stop_abnormal(reason)`. | `tellus::Actor::receive` (state by value), `beamless::behavior`, or a hand-rolled `while let Some(msg) = rx.recv().await` loop owning `state`. |
| `process.call(subject, timeout, MakeMsg)` | Typed request/reply: creates a temporary reply `Subject(reply)`, passes it into `MakeMsg`, waits up to `timeout`, and **panics the caller** on timeout or callee exit. | `mpsc` + `oneshot` wrapped in `tokio::time::timeout`, `ractor::call_t`, `kameo::ask`, `tellus::ask`, `beamless::send_timeout` — returning `Result<R, Err>` instead of panicking. |
| `static_supervisor` (`OneForOne`, `OneForAll`, `RestForOne`, `AutoShutdown`, `restart_tolerance`) | Fixed child list started sequentially, stopped in reverse order (`Worker(5000ms)` or `Supervisor` unlimited), default tolerance 2 restarts in 5 s. | `kameo` supervision, `beamless` supervision, `spawned-concurrency` supervision, or `taskforeman`. |
| `factory_supervisor` (`worker_child` / `supervisor_child`) | Dynamic child pool from a template function; defaults to `Transient`; shuts children down concurrently. | `beamless` `SimpleOneForOne`, `ractor::factory` (worker pool with queue), `tellus::Host` (keyed dynamic entities with passivation). |

### Five BEAM guarantees that do not transfer cleanly to Rust and Tokio

1. **Shared OS process and shared heap:** On the BEAM, every actor has its own heap and garbage
   collector. On Tokio, every actor lives in one process and one heap. Unwinding panics can be
   caught per task, but `panic = "abort"`, stack overflow, double panic during unwinding,
   out-of-memory aborts, or `std::process::exit` terminate every actor at once without running
   cleanup or notifying supervisors *(read in docs: `beamless`, `ractor`)*.
2. **Cooperative cancellation instead of preemptive kill:** The BEAM scheduler preempts
   processes by reduction count, and `exit(Pid, kill)` stops a process immediately anywhere.
   Tokio tasks yield only at `.await` points. Calling `JoinHandle::abort()` cancels a task only
   at its next `.await`: a synchronous CPU loop or blocking mutex lock holds a Tokio worker
   thread and cannot be forcefully killed *(read in docs: `beamless`, `tellus`, `taskvisor`)*.
3. **Bounded mailboxes create cycle deadlocks:** BEAM mailboxes are unbounded (fast producers
   risk memory growth, never sender-side blocking). Tokio encourages bounded `mpsc` channels for
   backpressure, which means a cycle of two actors doing blocking `send().await` to each other
   can **deadlock** — and even without deadlocking, mutual `Sender` handles prevent drop-based
   shutdown *(read in docs: Alice Ryhl, "Actors with Tokio")*.
4. **Error return vs. "let it crash":** Gleam's `process.call` panics the caller if the callee
   crashes or times out, relying on the caller's supervisor to recover. Idiomatic Rust returns
   `Result<Reply, CallError>` and avoids routine panics (and crates like `beamless` and `kameo`
   still rely on `panic = "unwind"` for unexpected crashes).
5. **No selective mailbox scanning:** Erlang/Gleam `Selector` can leave unmatched messages in a
   process mailbox for later. Tokio channels are strict FIFO queues; deferring messages requires
   an explicit in-actor buffer or built-in stash (as in `tellus`).

---

## 3. Full Tokio actor frameworks (deep dives)

### 3.1 `ractor` (v0.16.7, MIT)

`ractor` is the most widely adopted Erlang-inspired actor framework on Tokio (~1.98M all-time
crates.io downloads as of December 2026; MSRV 1.85) *(read in docs)*.

- **Gleam similarity:** High on message design. Each actor defines one `type Msg` enum, a
  separate `type State` initialized in `pre_start` (so `&self` stays immutable configuration
  while `State` holds mutable state), and uses `RpcReplyPort<T>` directly inside request
  variants — virtually identical to Gleam's `Pop(reply_with: Subject(T))` *(read in docs)*.
  Opt-in `actor-macros` (`#[ractor::rpc]`, `#[ractor::supervision]`) reduce enum boilerplate
  while keeping exhaustive dispatch.
- **Bidirectional communication:**
  - `call` / `call_t!` creates a one-shot `RpcReplyPort<T>`, sends the message, and awaits the
    reply with an optional timeout. `RpcReplyPort::is_closed()` lets handlers skip work if the
    caller timed out or dropped.
  - `call_and_forward` / `forward!` sends a request to actor A and forwards the reply to actor B
    from a helper task so the caller does not block its own mailbox.
  - `multi_call` fans out requests across a slice of actors.
- **Supervision and death watch:**
  - Actors have **four priority lanes** polled in strict order: `Signal` (`Signal::Kill`,
    interrupts even in-flight async work) > `Stop` (graceful, finishes current handler) >
    `SupervisionEvent` > regular `Msg` *(read in docs)*.
  - Spawning linked children builds a tree; failures (errors or unwinding panics outside
    `pre_start`) emit `SupervisionEvent` to the parent. However, **`ractor` does not provide
    built-in `OneForOne` / `OneForAll` / `RestForOne` restart strategies for general actors** —
    supervisors write restart logic themselves *(read in docs)*. Only `ractor::factory` worker
    pools automatically replace crashed workers while preserving the worker's queue.
  - Opt-in `monitors` feature adds non-parent process monitoring. Because `SupervisionEvent` has
    higher priority than `Msg`, a termination notice can be handled **before** earlier messages
    sent by the dying actor *(read in docs)*.
- **Main limits:** Regular actor mailboxes are **always unbounded** (only factories support
  bounded queues and load shedding). Named lookups via `registry::where_is` return a type-erased
  `ActorCell`; downcasting to the wrong message type panics at runtime *(read in docs)*.

### 3.2 `kameo` (v0.22.2, MIT OR Apache-2.0)

`kameo` (~1,400 GitHub stars, active through July 2026) is the most popular modern Tokio-native
actor library with built-in OTP supervision strategies and bounded mailboxes *(read in docs)*.

- **Gleam similarity:** High on supervision strategy names and backpressure; different on
  message modeling. Instead of one enum per actor, actors implement `Message<M>` per message
  struct (with an associated `type Reply`). To hide concrete actor types like Gleam's
  `Subject(msg)`, `ActorRef::recipient::<M>()` produces a one-way `Recipient<M>` and
  `ActorRef::reply_recipient::<M>()` produces a typed bidirectional `ReplyRecipient<M, Ok, Err>`
  *(read in docs)*.
- **Bidirectional communication:**
  - `ask(msg)` (request/reply, with configurable mailbox and reply timeouts) and `tell(msg)`
    (one-way) both apply async backpressure on bounded mailboxes (default capacity 64; unbounded
    is opt-in) *(read in docs)*.
  - `on_undelivered` gives actors a dead-letter hook on terminal stop for leftover `tell`
    messages; unanswered `ask` messages return their payload to the caller via `SendError`.
  - Ships `kameo-console`, a live TUI showing supervision trees, mailbox backpressure, restarts,
    and **deadlocks** *(read in docs)*.
- **Supervision and death watch:**
  - Since v0.20, actors acting as supervisors override `supervision_strategy()` with
    `SupervisionStrategy::OneForOne`, `OneForAll`, or `RestForOne`, plus restart limits (default
    5 restarts in 5 s) *(read in docs)*.
  - Pending mailbox messages are **preserved across supervisor restarts** and delivered to the
    new incarnation, so existing `ActorRef`s keep working *(read in docs)*.
  - Linked actors receive `on_link_died`; Kameo documents no ordering guarantee between
    `on_link_died` and prior messages from the dead actor *(read in docs)*.
  - **Important bug to check:** GitHub issue `#393` (reported August 2026 against v0.22.2)
    documented that when a supervised child terminates permanently (`RestartPolicy::Never` or
    normal exit under `Transient`), its `SupervisedActorSpec` stayed in `Links::children`,
    leaking resources and breaking subsequent sibling restarts under `OneForAll` and `RestForOne`
    (with PR `#394` proposed to fix it) *(reported)*. Verify this fix is released before relying
    on group restart strategies.

### 3.3 `tellus` (v0.6.0, Apache-2.0)

`tellus` (first released in 2026 by Heiko Seeberger; ~98 GitHub stars, very active through
December 2026) is influenced by Akka/Pekko Typed, yet its core actor abstraction lands
remarkably close to Gleam's `gleam_otp/actor` *(read in docs, read in source)*.

- **Gleam similarity:** Very high on actor ergonomics and message safety.
  - `receive(&self, ctx, incoming, state) -> Result<Control<State>, Error>` is a **plain
    synchronous function** taking state by value and returning the next state — no `async fn`
    per message, no half-updated state across `.await` points, and direct unit testing via
    `TestContext` without starting Tokio *(read in source)*.
  - One message type per actor (`ActorRef<M>`), explicit `ReplyTo<R>` inside request messages,
    and `context.pipe_to_self(future, map)` for offloading async or blocking work so the actor
    never stalls its mailbox waiting on I/O *(read in source)*.
  - Built-in opt-in keyed `Timers` (`start_timer` / `cancel_timer`, one-shot) and `Stash`
    (`stash` / `unstash_all`).
- **Bidirectional communication:**
  - Deliberately splits boundary calls from inter-actor replies: external callers use
    `ActorRef::ask` (mandatory timeout; returns
    `AskError::{MailboxFull, ActorTerminated, NoReply, Timeout}`), while actors create a
    `ReplyTo<R>` via `context.reply_to(map)` so replies arrive asynchronously in the caller's
    own mailbox — eliminating inter-actor `ask` mailbox stalls and re-entrant deadlocks
    *(read in source)*.
  - Replies, piped future outputs, and `Terminated` signals bypass a full bounded mailbox so an
    actor never deadlocks waiting for its own in-flight work *(read in source)*.
- **Supervision and death watch:**
  - **Strongest death-watch guarantee in the survey:** `Incoming::Terminated(ActorId)` is
    enqueued into the **same FIFO mailbox** after the dying actor's destructors and child subtree
    have finished, proving the watcher has seen every message from that actor it will ever see.
    `unwatch` drops already-queued stale `Terminated` signals *(read in source)*.
  - Bottom-up graceful termination: children stop before parents.
  - Supervision is **per-actor only**: `Stop` (default) or `Restart(RestartPolicy)` (stops
    children, waits exponential backoff, reruns `init` on the same actor value while **retaining
    the actor's address and mailbox**; escalates by stopping once `max_restarts` is exceeded).
    **No `OneForAll` or `RestForOne` sibling strategies** *(read in source)*.
- **Main limits:** Young (2026 release, small community). Bounded mailboxes do **not** apply
  async backpressure: excess `tell` messages are dropped and logged as dead letters
  (backpressure must be built at the protocol level via pull/credit) *(read in source)*. Due
  timers land *behind* already-queued messages.

### 3.4 `beamless` (v0.18.0, MIT OR Apache-2.0)

`beamless` (renamed from `tokio-actors` in 2026; v0.18.0 released December 2026, ~29 GitHub
stars) explicitly targets **Erlang/OTP failure semantics on plain Tokio tasks** with zero proc
macros and no clustering layer *(read in docs)*.

- **Gleam / OTP similarity:** Highest OTP-supervision fidelity of any crate read, paired with an
  unusually thorough list of documented departures from OTP *(read in docs)*.
  - Implements `OneForOne`, `OneForAll`, `RestForOne`, and `SimpleOneForOne` (`Permanent`,
    `Transient`, `Temporary`), stopping group members sequentially in reverse start order and
    restarting them sequentially in start order (awaiting each child's init handshake), with
    sliding-window restart budgets (default 3 in 5 s) escalating via `StopReason::ParentRequest`
    *(read in docs)*.
  - Enforces a bounded `Shutdown::Timeout -> Kill -> task abort` ladder with configurable
    `kill_grace` (default 120 ms) and surfaces non-yielding CPU loops as
    `SupervisionError::ChildUnresponsive` rather than hanging the supervisor *(read in docs)*.
  - Includes a functional `behavior` module (handler returns next state, like Gleam), `statem`
    (`gen_statem`), `event` (`gen_event`), monitors, links, process groups, and an `otp_map`
    reference module *(read in docs)*.
- **Bidirectional communication:**
  - Compile-time typed `type Message` + `type Response` per actor; bounded mailboxes by default
    (64) with async backpressure.
  - `send_timeout` returns `AskError::Timeout { enqueued: bool }`, letting callers distinguish a
    request that never entered a full mailbox (`enqueued: false`, safe to retry) from one that
    raced a reply (`enqueued: true`) *(read in docs)*.
  - Supports a **priority lane** controllable via `with_priority_by_alias()` (modeled on OTP 28
    priority aliases), recurring timers with `MissPolicy::{Skip, CatchUp, Delay}`, and
    `telemetry`-backed wait-cycle detection *(read in docs)*.
- **Main limits:** Very small, young community (29 stars, 1 fork, 31 commits on GitHub as of
  December 2026); local-only by design. Also note a documented OTP departure: the death plane
  outranks the priority lane and regular mailbox, so `on_child_stopped` can run before the
  child's final queued messages are processed *(read in docs)*.

### 3.5 `spawned-concurrency` (v0.9.2, MIT)

Built by LambdaClass (`lambdaclass/spawned`) and used in production Ethereum clients (Ethrex and
Ethlambda canaries), `spawned-concurrency` combines OTP semantics with formal verification (TLA+
models with trace validation, Loom checks, and a deterministic virtual-time simulator) and
`#![forbid(unsafe_code)]` *(read in docs, read in source)*.

- **Gleam / OTP similarity:** Explicitly tracks parity against OTP 28/29, Elixir 1.20, and
  **`gleam_otp` 1.3** in its own `ROADMAP.md` *(read in source)*.
  - Separates public client protocols (`#[protocol]` traits — analogous to Gleam modules
    wrapping `Subject` calls) from actor internals (`#[actor]` with `#[request_handler]` and
    `#[send_handler]`).
  - Supports `Backend::Async` (Tokio task pool), `Backend::Blocking` (Tokio blocking pool),
    `Backend::Thread` (dedicated OS thread), plus a Tokio-free `threads` mode *(read in docs)*.
- **Bidirectional communication:**
  - Typed request/reply methods on `ActorRef<A>`, plus **deferred replies**
    (`PendingReply<'_, R>`, an obligation token so an actor can reply later without holding its
    turn) and `pipe_to_self` (shipped in v0.8.0) *(read in docs, read in source)*.
- **Supervision and death watch:**
  - Nested `OneForOne`, `OneForAll`, and `RestForOne` supervision trees (shipped in v0.7.0,
    TLA+-verified), links, monitors, `trap_exit`, destructor-panic containment, and unified
    fallible startup (`started()`, `handle_continue`, init timer in v0.9) *(read in source)*.
- **Main limits:** Rapidly moving pre-1.0 API; **dynamic supervisors (`factory_supervisor`
  equivalent) are planned for v0.10 and bounded mailboxes / admission control / OTP priority
  control lane are planned for v0.11** (currently mailboxes are unbounded) *(read in source)*.

### 3.6 `elfo` (v0.2.0-alpha.21, MIT)

`elfo` (~408 GitHub stars, migrated to Rust edition 2024) is a production-used Tokio actor
system with strong observability (message dumping, tracing, metrics, live config reload)
*(read in docs)*.

- **Gleam similarity:** Its functional actor loop (`while let Some(envelope) = ctx.recv().await`)
  with `msg!` pattern matching and `ctx.attach(source)` (multiplexing external streams/timers
  into the actor's receive loop via `unicycle`) is the closest ergonomic analog to Gleam's
  `Selector` *(read in docs)*.
- **Bidirectional communication:** Requests deliver a linear `(RequestType, token)` pair:
  Rust's move semantics prevent replying twice, the compiler warns if you forget to respond, and
  dropping the token notifies the caller with an error *(read in docs)*. Bounded mailboxes let
  senders wait, drop, or retry.
- **Supervision:** Organized around `ActorGroup`s with two-level routing (sharded keys),
  `RestartPolicy::{never, on_failure, always}` with exponential backoff and `auto_reset`, and
  staged graceful shutdown (`TerminationPolicy::{closing, manually}`) *(read in docs)*.
- **Main limits:** Still published as `0.2.0-alpha.x`; imposes a full application topology and
  configurer model (hard to embed just a couple of actors); no `OneForAll`/`RestForOne` trees;
  Actoromicon notes hard-coded shutdown timeouts (30 s / 15 s) and automatic termination at 90%
  RSS on Unix *(read in docs)*.

### 3.7 `actix` (v0.13.6, MIT OR Apache-2.0) — soft-deprecated single-threaded contrast

`actix` runs actors on `actix-rt` (one single-threaded Tokio `LocalSet` per `Arbiter` thread)
rather than a shared multi-threaded Tokio executor. Its `Supervisor` only calls `restarting` on
the same actor instance with no restart limits, backoff, or parent–child tree, and it has no
death watch *(read in docs)*. In May 2025, Actix maintainers explicitly described the `actix`
actor crate as **"soft-deprecated"** and recommended Alice Ryhl's "Actors with Tokio" pattern or
`ractor` for new projects (`actix/actix-extras#535`) *(read in docs)*.

### Side-by-side code sketch: typed request/reply actor

Below is the same minimal counter interaction across Gleam `gleam_otp` v1.3, `ractor`, `tellus`,
and plain Tokio (sketches derived from each framework's documented APIs, not compiled):

```gleam
// Gleam (gleam_otp 1.3.0) — typed Subject + reply Subject in message enum
pub type Msg {
  Add(Int)
  Get(reply_to: Subject(Int))
}

fn handle(state: Int, msg: Msg) -> actor.Next(Int, Msg) {
  case msg {
    Add(n) -> actor.continue(state + n)
    Get(reply) -> {
      process.send(reply, state)
      actor.continue(state)
    }
  }
}
// Caller: let n = process.call(subject, waiting: 100, sending: Get)
```

```rust
// ractor 0.16 — nearly 1:1 with Gleam's reply Subject via RpcReplyPort
enum Msg {
    Add(i64),
    Get(ractor::RpcReplyPort<i64>),
}
// In Actor::handle(&self, _myself, msg, state: &mut i64):
//   Msg::Add(n) => *state += n,
//   Msg::Get(reply) => { let _ = reply.send(*state); }
// Caller: let n = actor_ref.call(Msg::Get, Some(Duration::from_millis(100))).await?;
```

```rust
// tellus 0.6 — synchronous state-by-value receive + ReplyTo
enum Msg {
    Add(i64),
    Get(tellus::ReplyTo<i64>),
}
// In Actor::receive(&self, _ctx, incoming, state: i64) -> Result<Control<i64>, !>:
//   Incoming::Message(Msg::Add(n)) => Ok(Control::Continue(state + n)),
//   Incoming::Message(Msg::Get(r)) => { r.reply(state); Ok(Control::Continue(state)) }
// External caller: let n = actor_ref.ask(Msg::Get, Duration::from_millis(100)).await?;
// Actor caller:    other.tell(Msg::Get(ctx.reply_to(MyMsg::GotCount)));
```

```rust
// Plain Tokio (Alice Ryhl pattern) — mpsc + oneshot + biased select!
enum Cmd {
    Add(i64),
    Get(tokio::sync::oneshot::Sender<i64>),
}
// Inside owner task:
// tokio::select! {
//     biased;
//     _ = cancel.cancelled() => break,
//     _ = tick_rx.recv() => apply_tick(&mut state), // priority lane
//     Some(cmd) = cmd_rx.recv() => match cmd {
//         Cmd::Add(n) => state += n,
//         Cmd::Get(tx) => { let _ = tx.send(state); }
//     },
// }
```

### Tier 2 Tokio actor crates (quick scan)

| Crate (Version) | Model & differentiator | Status / notes *(read in docs)* |
| --- | --- | --- |
| **`rsactor`** `0.17` | Local-only Tokio actors, `#[message_handlers]` macro, `ask`/`tell`, opt-in `tell_priority`/`ask_priority` control lane, weak refs. | Active in 2026; lightweight, no full OTP supervision tree found in docs. |
| **`speare`** `0.4.3` | Thin wrapper over Tokio tasks + `flume` channels; paired `Request`/`Response`; Akka.NET-inspired supervision. | Updated ~9 months ago; minimalist scope. |
| **`coerce`** | Akka/Orleans-style distributed Tokio actors (`ActorSystem`, remoting, sharding, persistence, `async_trait`). | Heavier enterprise/distributed focus; slower release cadence than `kameo`/`ractor`. |
| **`xtra`** | Runtime-agnostic lightweight actors (Tokio, `smol`, `async-std`, WASM); `Address` + `Handler<M>`. | Minimal built-in supervision. |
| **`actor-kit`** | Non-task-per-actor work-stealing `crossbeam` pool + Tokio `Semaphore` bounded mailboxes; **data-driven OTP supervision trees** (`OneForOne`/`OneForAll`/`RestForOne`/`SimpleOneForOne`). | Interesting alternative scheduling model; early adoption. |
| **`ave-actors-actor`**, **`dactor`**, **`otp-actor`**, **`acktor`**, **`tiny-actor`** | Smaller Tokio actor crates (e.g., `otp-actor` adds 0-hop `watch`-cached `ResourceActor`; `acktor` wraps Alice Ryhl's pattern). | Niche or early-stage; check maintenance before production use. |

---

## 4. Supervision-only crates and the hand-rolled Tokio baseline

Many Rust services skip actor frameworks entirely and combine **plain Tokio channel actors**
with a dedicated supervision or lifecycle crate. This gives full control over message enums,
priority lanes (`biased` `tokio::select!`), and bounded backpressure without framework lock-in.

### The hand-rolled baseline (`tokio` + `tokio-util`)

Using Alice Ryhl's pattern (`mpsc::channel` + embedded `oneshot::Sender` + `JoinSet` +
`TaskTracker` + `CancellationToken`), you get typed `Subject`-like handles, exact
`Selector`-like priority polling, and zero extra dependencies beyond `tokio` and `tokio-util`.
What you must write and test yourself:

- Catching task panics (`JoinError::is_panic()`) and returned `Err`s in a supervisor loop.
- Restart intensity windows / exponential backoff so a crash loop stops escalating instead of
  spinning.
- Multi-child restart ordering (`OneForAll`, `RestForOne`) and reverse-order graceful shutdown
  with a forced-abort backstop.
- **Channel survival across restarts:** if a crashing actor owns its `mpsc::Receiver`, dropping
  it closes the channel and breaks every caller's `Sender`. To preserve addresses across restarts
  without a framework, the supervisor keeps the `mpsc::Receiver` (or wraps it in a mutex/borrow
  passed to each restarted incarnation) — which is exactly the pattern `task-supervisor` and
  `taskforeman` automate.

### Actor-agnostic Tokio supervision crates

| Crate (Version) | Licence | What it provides *(read in docs)* | OTP supervision gaps |
| --- | --- | --- | --- |
| **`tokio-graceful-shutdown`** `0.20.0` (Oct 2026) | MIT OR Apache-2.0 | Mature nested subsystem trees (`Toplevel` / `SubsystemHandle`), `SIGINT`/`SIGTERM` handling, partial subtree shutdown, bounded timeouts, error/panic propagation. | **Shutdown orchestration only** — does not automatically restart failed children (`OneForOne` / `RestForOne`). |
| **`task-supervisor`** `0.6.0` | MIT | Restarts failed/panicking Tokio tasks with exponential backoff + jitter, `max_restarts` + `healthy_after` reset, `PermanentError` (skip retries), `CancellationToken` + `stop_timeout`, dead-task shutdown threshold, and runtime control (`add`/`replace`/`restart`/`kill`/`remove`). Reuses `&mut self` across restarts so tasks keep `mpsc::Receiver` or `TcpListener` alive (or `Cloned(task)` to reset state). | Flat named task set; no nested supervisor trees or `OneForAll`/`RestForOne` sibling restarts. |
| **`taskforeman`** (Aug 2026) | Not found on snippet | Explicit Erlang/OTP supervision trees for plain Tokio tasks (hierarchy, restart budgets, escalation, drain timeout) plus optional `channels` feature with **`BorrowedChannel`** so a consumer crashes and restarts over a live `mpsc` channel without breaking producers. | Marked **early development / unstable API**. |
| **`taskvisor`** `0.9.0` (`soltiHQ/taskvisor`) | Apache-2.0 | `#![forbid(unsafe_code)]`; keyed slot admission (one active task per key: `Queue`, `Replace`, or `DropIfRunning`), direct `TaskWaiter` final-outcome channel, retries/backoff/per-attempt timeouts, coordinated shutdown. | Keyed-job supervisor rather than OTP actor tree; small community (7 stars). |
| **`rust-tokio-supervisor`** `0.1.4`, **`supertrees`** `0.1.2`, **`tokio-task-supervisor`** `0.1.1` | Mixed | `rust-tokio-supervisor` builds declarative task supervision trees; `supertrees` explicitly warns it is **experimental / not for production** (uses OS threads/forking without IPC); `tokio-task-supervisor` is a tiny wrapper around `TaskTracker` + `CancellationToken`. | Early or experimental. |

---

## 5. Bidirectional communication deep dive

### Pattern 1: Typed request/reply (`call` / `ask`)

Every mature Tokio option replaces Gleam's `Subject(reply)` with a single-use
`oneshot::Sender<R>` (or a wrapper like `ractor::RpcReplyPort<R>`, `tellus::ReplyTo<R>`, or
`elfo`'s linear `RequestToken`). Three details separate solid implementations from fragile ones:

1. **Caller drop and cancellation:** When a caller's timeout fires or its future is dropped, the
   `oneshot::Receiver` drops immediately. Well-behaved handlers either ignore `Err` on
   `reply.send(...)` or check `is_closed()` before expensive work.
2. **Distinguishing "never enqueued" from "timed out in flight":** On a bounded mailbox, a
   single call-wide timeout can expire while waiting for mailbox space or while waiting for the
   reply. `beamless`'s `AskError::Timeout { enqueued: bool }` surfaces this distinction
   explicitly so callers know whether retrying a non-idempotent command is safe
   *(read in docs)*.
3. **Never forgetting to reply:** Rust's affine type system lets a dropped `oneshot::Sender`
   automatically wake the caller with a closed-channel error (`NoReply` / `RecvError`), rather
   than hanging until timeout. `elfo` goes further by attaching compiler warnings on its
   `RequestToken` *(read in docs)*.

### Pattern 2: Non-blocking actor-to-actor request/reply

A classic trap in `async fn handle` frameworks (`ractor`, `kameo`, `elfo`, `beamless`) is
calling `other.ask(req).await` directly inside an actor's message handler:

- While awaiting `other`, the calling actor processes **no other messages** (head-of-line
  blocking).
- If actor A `ask`s actor B while actor B `ask`s actor A, both stall permanently until a timeout
  breaks the deadlock.

Four idioms avoid blocking the actor loop:

- **Reply-to-mailbox (`tellus::ActorContext::reply_to`):** Actor A sends a `ReplyTo` handle
  targeting A's own mailbox, mapped into a variant of A's message enum. A keeps processing other
  messages while waiting, and handles the reply as a normal incoming message (matching Gleam's
  non-blocking `Subject` pattern) *(read in source)*.
- **Call-and-forward (`ractor::rpc::call_and_forward`):** Spawns a short-lived task that awaits
  the reply and casts it into the target actor's mailbox *(read in docs)*.
- **Deferred reply token (`spawned` `PendingReply` / hand-rolled `oneshot` forwarding):** The
  actor hands the reply token to a spawned helper task or stores it in state, replying later
  without blocking its loop *(read in docs)*.
- **Pipe-to-self (`tellus::pipe_to_self`, `spawned::pipe_to_self`):** Runs arbitrary async I/O
  on a child task and feeds the result back as a message.

### Pattern 3: Ongoing two-way messaging and bounded-channel cycle deadlocks

When two actors hold each other's handles for continuous bidirectional messaging (for example, a
connection actor and a session manager), **bounded channels introduce two hazards** that do not
exist on the BEAM *(read in docs: Alice Ryhl, "Actors with Tokio")*:

```mermaid
flowchart LR
    A["Actor A\n(blocked in tx_b.send().await)"] -->|"Bounded mpsc (FULL)"| B["Actor B\n(blocked in tx_a.send().await)"]
    B -->|"Bounded mpsc (FULL)"| A
```

1. **Buffer-fill deadlock:** If A's queue to B fills while B's queue to A fills, both actors
   suspend inside `.send().await` and neither can return to `.recv().await` to drain its inbox.
2. **Shutdown deadlock:** If actors rely on "exit when all `Sender`s are dropped," a cycle
   `A <-> B` keeps both channels alive forever even after all external handles drop.

**Four proven mitigations:**

1. **Keep blocking `send().await` edges a Directed Acyclic Graph (DAG):** Replies over
   `oneshot::Sender::send` are non-blocking and never create a wait cycle
   *(read in docs: Alice Ryhl)*.
2. **Use `try_send` on back-edges (load-shed or disconnect):** If a downstream writer or peer
   cannot keep up, fail fast (`try_send`) and either drop to dead letters (as `tellus` does) or
   close/restart the slow peer rather than blocking the sender.
3. **Use `tokio::sync::watch` or `broadcast` for state feeds:** Neither blocks producers on slow
   consumers.
4. **Drive shutdown via `CancellationToken` or a dedicated stop lane** (selected ahead of data
   channels), never solely by channel closure.

### Pattern 4: Multi-source selection (`Selector`) and restart-surviving handles

- **Priority / multi-lane receive:** Gleam's `Selector` merges multiple typed `Subject`s,
  monitors, and timers. On Tokio, `tokio::select! { biased; ... }` gives explicit strict
  priority across channels (e.g., stop signal > timer/tick lane > command lane), while `elfo`'s
  `ctx.attach(source)` and `beamless`'s priority alias lane provide framework-managed
  multiplexing. Note that single-mailbox frameworks (`kameo`, `tellus`, `ractor` user messages)
  serialize all user messages in one FIFO queue.
- **Surviving child restarts:** Gleam uses `process.Name(msg)` + `named_subject` because a
  restarted BEAM process has a new `Pid`. On Tokio, you have three cleaner options:
  1. **Mailbox owned by runtime/wrapper (`kameo`, `tellus`, `beamless`):** Existing `ActorRef`s
     keep sending into the same mailbox while the inner actor state restarts.
  2. **Receiver owned by supervisor (`task-supervisor`, `taskforeman::BorrowedChannel`):** The
     supervisor holds the `mpsc::Receiver` and lends `&mut rx` to each restarted task
     incarnation.
  3. **Registry lookup (`ractor::registry`, `beamless::ActorSystem::get`):** Callers look up the
     current handle by name after a failure.

### Compile-time bidirectional protocols (session-type crates)

Session types encode multi-step bidirectional conversations (for example,
`Send<Auth> -> Recv<Challenge> -> Branch<Ok, Err>`) in Rust's affine type system so protocol-step
mismatches become compile errors. Deadlock freedom is **not** automatic across every
session-type crate: Rust's affine types still permit dropping a channel early, and proving
deadlock freedom depends on the underlying theory and verification step (such as multiparty
global projection and subtyping in `rumpsteak-aura`, or linear-logic typing discipline in
`ferrite-session`):

- **`rumpsteak-aura` v0.9.x** *(updated Jan 2026, read in docs)*: The most actively maintained
  Rust session-type toolchain. Supports async multiparty session types (MPST) with global
  projection and asynchronous message reordering to verify deadlock freedom, a `choreography!`
  DSL, pluggable Tokio/Sink+Stream transports, WASM, and a Lean 4 formal-verification bridge.
- **`dialectic`** (`dialectic-tokio-mpsc`) *(read in docs)*: Ergonomic two-party async session
  types over Tokio `mpsc` and `tokio-serde` (checks binary channel duality rather than
  multiparty global deadlock freedom), but dormant since 2021.
- **`ferrite-session`** *(read in docs)*: Academic linear-logic session-type embedding; high
  type-level complexity.

**Practical verdict:** Session types excel for **fixed, closed-set multi-step protocols**
between known roles. They do **not** model open-ended many-to-one actor mailboxes, dynamic peer
sets, or OTP supervision restarts, so they complement — rather than replace — Tokio actor or
channel architectures.

---

## 6. Supervision and failure-semantics deep dive

```mermaid
sequenceDiagram
    participant Sup as Supervisor
    participant C2 as Child 2 (started second)
    participant C1 as Child 1 (started first)

    Note over Sup,C1: Reverse-order graceful shutdown (OTP / beamless / tellus subtree)
    Sup->>C2: Stop / CancellationToken
    alt C2 finishes within Shutdown window
        C2-->>Sup: Stopped (destructors run)
    else Window expires
        Sup->>C2: Kill + kill_grace -> JoinHandle::abort()
        Note right of C2: Only cancels at .await;<br/>CPU loop -> Unresponsive
    end
    Sup->>C1: Stop / CancellationToken
    C1-->>Sup: Stopped (destructors run)
    Note over Sup,C1: Restart (if RestForOne / OneForAll): start C1 (await init), then start C2
```

### Key supervision design axes on Tokio

1. **Error vs. panic handling:** Frameworks that catch panics (`kameo`, `ractor`, `tellus`,
   `beamless`, `spawned`, `elfo`, `task-supervisor`) rely on `catch_unwind` or Tokio's
   `JoinError` — all of which **require `panic = "unwind"`** (Rust's default). Under
   `panic = "abort"`, no in-process supervisor can catch a panic.
2. **Sibling restart strategies (`OneForAll` / `RestForOne`):** Only `kameo` (watch issue
   `#393`), `beamless`, `spawned-concurrency`, `actor-kit`, and `taskforeman` (in-progress /
   early) provide multi-child OTP restart strategies out of the box. `ractor` leaves them to
   user code; `tellus`, `elfo`, and `task-supervisor` supervise actors/tasks individually.
3. **Death-watch ordering:** If a supervisor or peer relies on "no more messages can arrive after
   the death notification," **only `tellus` guarantees strict FIFO ordering of `Terminated`
   behind all delivered messages** *(read in docs, read in source)*. `ractor` and `beamless`
   intentionally deliver supervision/death events on a higher-priority plane ahead of queued
   user messages; `kameo` leaves the order undocumented.
4. **Stuck / non-yielding tasks:** Because `JoinHandle::abort()` cannot preempt synchronous
   code, `beamless` explicitly introduces a bounded `Unresponsive` verdict so a stuck child does
   not hang its supervisor forever *(read in docs)*. Most other crates hang on `await` or drop
   the task handle without reporting a stuck verdict.

---

## 7. Fit with `pachinko`'s constraints

This section maps the surveyed options against `pachinko`'s recorded workspace rulings. It
reports alignment and friction only; it makes no recommendation and records no decision.

- **[Decision 0019 (Service runtime: tokio, one owner task and HTTP/JSON)](../../../docs/decisions/0019-service-runtime-tokio-and-http.md):**
  - `pachinko` owns the queue in **one Tokio task**, receives commands from `axum` handlers over
    a **bounded channel**, and receives **ticks on a separate lane polled first** (so batch load
    cannot starve lease expiry).
  - **Alignment / friction:**
    - Unbounded-mailbox frameworks (`ractor`, `spawned-concurrency` v0.9) do not natively bound
      the HTTP-to-owner command channel.
    - Single-FIFO-mailbox frameworks (`kameo`, `tellus`, `elfo`) do not natively poll a tick
      lane strictly ahead of queued commands; `tellus` explicitly places due timers *behind*
      queued messages *(read in source)*.
    - `beamless` has both bounded mailboxes and a priority lane, though it is young (29 stars).
    - **Plain Tokio (`mpsc` + `oneshot` + `biased` `tokio::select!`)** matches Decision 0019's
      exact two-lane owner-task shape directly, and can pair with `tokio-graceful-shutdown` (for
      the HTTP listener + ticker + owner shutdown coordination noted in
      [service-runtime/README.md](../service-runtime/README.md)) without changing the owner
      task's channel mechanics.
- **[Decision 0003 (Effects behind traits)](../../../docs/decisions/0003-effects-behind-traits.md)
  and [Decision 0008 (Std library)](../../../docs/decisions/0008-std-library.md):**
  - `libpachinko` stays pure `std` with no Tokio or actor crates. Any actor or supervision
    dependency belongs strictly in `crates/pachinko`.
  - `tellus`'s pure synchronous `receive` + `TestContext` and `spawned-concurrency`'s
    deterministic virtual-time simulator are relevant prior art if `crates/pachinko` ever tests
    complex multi-task runtime wiring deterministically.
- **[Decision 0007 (Dependency policy)](../../../docs/decisions/0007-dependency-policy.md),
  [`Cargo.toml`](../../../Cargo.toml), and [`deny.toml`](../../../deny.toml):**
  - **Licences:** Every primary candidate (`ractor` MIT, `kameo` MIT/Apache-2.0, `tellus`
    Apache-2.0, `beamless` MIT/Apache-2.0, `spawned-concurrency` MIT, `elfo` MIT,
    `tokio-graceful-shutdown` MIT/Apache-2.0, `task-supervisor` MIT, `taskvisor` Apache-2.0)
    uses a licence allowed by [`deny.toml`](../../../deny.toml).
  - **Panic profile:** [`Cargo.toml`](../../../Cargo.toml) leaves the default
    `panic = "unwind"`, so Tokio panic-catching supervision works; however, workspace Clippy
    lints (`unwrap_used`, `expect_used`, `panic`) already steer code toward explicit `Result`
    handling rather than BEAM-style panic-and-restart.
  - **Justification bar:** Decision 0007 requires explaining why `pachinko` cannot do without each
    new crate, and `deny.toml` checks Linux, macOS, and Windows and bans `openssl-sys` and
    unmaintained direct dependencies. For a single owner task + ticker + HTTP server, a full actor
    framework carries a large dependency and concept footprint; if `pachinko` later adds multiple
    independent supervised subsystems (e.g., durable log writer, compactor, replication), the
    trade-off shifts toward a supervision crate or OTP-style framework.

---

## 8. Sources, version pins, and limits

All documentation and source pages below were read on **2026-12-31**:

| Project | Version / pin checked | Licence | Primary sources read |
| --- | --- | --- | --- |
| `gleam_otp` | `v1.3.0` | Apache-2.0 | [`actor`](https://gleam-otp.hexdocs.pm/gleam/otp/actor.html), [`static_supervisor`](https://gleam-otp.hexdocs.pm/gleam/otp/static_supervisor.html), [`factory_supervisor`](https://gleam-otp.hexdocs.pm/gleam/otp/factory_supervisor.html), [`supervision`](https://gleam-otp.hexdocs.pm/gleam/otp/supervision.html) |
| `gleam_erlang` | `v1.3.0` | Apache-2.0 | [`gleam/erlang/process`](https://gleam-erlang.hexdocs.pm/gleam/erlang/process.html) |
| `ractor` | `v0.16.7` (docs.rs) / `v0.16.6` (crates.io) | MIT | [`docs.rs/ractor` (0.16.7)](https://docs.rs/ractor/0.16.7/ractor/), [`ractor::rpc`](https://docs.rs/ractor/latest/ractor/rpc/index.html), [`ractor::factory`](https://docs.rs/ractor/latest/ractor/factory/index.html), [`ractor::registry`](https://docs.rs/ractor/latest/ractor/registry/index.html), [`slawlor/ractor`](https://github.com/slawlor/ractor) |
| `kameo` | `v0.22.2` (2026-07-18) | MIT OR Apache-2.0 | [`docs.rs/kameo` (0.22.2)](https://docs.rs/kameo/0.22.2/kameo/), [`Actor` trait](https://docs.rs/kameo/latest/kameo/actor/trait.Actor.html), [`tqwewe/kameo`](https://github.com/tqwewe/kameo), [issue #393](https://github.com/tqwewe/kameo/issues/393) |
| `tellus` | `v0.6.0` (commit `a4a8b84`) | Apache-2.0 | [comparison](https://tellus.rs/docs/explanation/comparison/), [death-watch ordering](https://tellus.rs/docs/explanation/death-watch-ordering/), [synchronous handlers](https://tellus.rs/docs/explanation/synchronous-handlers/), [`docs/actors.md` at `a4a8b84`](https://github.com/tellus-rs/tellus/blob/a4a8b84/docs/actors.md), [`docs.rs/tellus` (0.6.0)](https://docs.rs/tellus/0.6.0/tellus/) |
| `beamless` (ex `tokio-actors`) | `v0.18.0` (2026-12-09, commit `f498935`) | MIT OR Apache-2.0 | [`uwejan/beamless` at `f498935`](https://github.com/uwejan/beamless/tree/f498935), [`docs.rs/tokio-actors`](https://docs.rs/tokio-actors), [`beamless::event`](https://docs.rs/beamless/latest/beamless/event/index.html) |
| `spawned-concurrency` | `v0.9.2` (commit `8cbd87a`, 2026-12-14) | MIT | [`ROADMAP.md` at `8cbd87a`](https://github.com/lambdaclass/spawned/blob/8cbd87a/ROADMAP.md), [`docs.rs/spawned-concurrency`](https://docs.rs/spawned-concurrency), [LambdaClass announcement](https://blog.lambdaclass.com/introducing-spawned-erlang-style-actors-for-rust/) |
| `elfo` | `v0.2.0-alpha.21` (2026-03-27) | MIT | Actoromicon: [Actors](https://actoromicon.rs/ch02-00-actors.html), [Lifecycle](https://actoromicon.rs/ch02-01-actor-lifecycle.html), [Sources](https://actoromicon.rs/ch02-03-sources.html), [Supervision](https://actoromicon.rs/ch03-03-supervision.html); [`elfo-rs/elfo`](https://github.com/elfo-rs/elfo) |
| `actix` | `v0.13.6` | MIT OR Apache-2.0 | [`actix-extras` discussion #535](https://github.com/actix/actix-extras/discussions/535), [`actix` issue #285](https://github.com/actix/actix/issues/285) |
| `tokio-graceful-shutdown` | `v0.20.0` (2026-10-07) | MIT OR Apache-2.0 | [`docs.rs/tokio-graceful-shutdown`](https://docs.rs/tokio-graceful-shutdown) |
| `task-supervisor` | `v0.6.0` | MIT | [`docs.rs/task-supervisor`](https://docs.rs/task-supervisor) |
| `taskforeman` | Published 2026-08-25 (early dev) | Not found | [`crates.io/crates/taskforeman`](https://crates.io/crates/taskforeman) |
| `taskvisor` | `v0.9.0` (commit `04e3975`) | Apache-2.0 | [`soltiHQ/taskvisor` at `04e3975`](https://github.com/soltiHQ/taskvisor/tree/04e3975) |
| `supertrees` / `rust-tokio-supervisor` / `tokio-task-supervisor` | `0.1.2` / `0.1.4` / `0.1.1` | — | [`docs.rs/supertrees`](https://docs.rs/supertrees), [`docs.rs/rust-tokio-supervisor`](https://docs.rs/rust-tokio-supervisor), [`docs.rs/tokio-task-supervisor`](https://docs.rs/tokio-task-supervisor) |
| `rumpsteak-aura` / `dialectic` / `ferrite` | `^0.9.1` (2026-01-17) / `2021` / academic | — | [`crates.io/crates/rumpsteak-aura`](https://crates.io/crates/rumpsteak-aura), [`crates.io/crates/dialectic`](https://crates.io/crates/dialectic), [Rumpsteak PPoPP '22 paper](https://plsyssec.github.io/cse291k-fall24/papers/session_types.pdf), [Ferrite arXiv paper](https://arxiv.org/pdf/2009.13619) |
| Alice Ryhl, *Actors with Tokio* | 2021-02-13 (plus Rafael Bachmann follow-up, 2025-02-19) | — | [Actors with Tokio](https://ryhl.io/blog/actors-with-tokio/), [More Actors with Tokio](https://barafael.github.io/posts/more-actors-with-tokio/) |

### Survey limits

- **No code was compiled, tested, or benchmarked.** Every behavioural claim rests on upstream
  documentation, source/internals docs, or public issue trackers as read on 2026-12-31.
- **Transitive dependency trees were not resolved with `cargo deny`.** Licences listed above are
  each crate's own licence; transitive dependencies (for example, `libp2p` under `kameo`'s
  `remote` feature or TLS crates under cluster features) were not audited.
- **Young crates move fast.** `tellus` (v0.6.0), `beamless` (v0.18.0), `spawned-concurrency`
  (v0.9.2), and `taskforeman` are under active pre-1.0 development; re-read their changelogs and
  issue trackers before adopting any of them.
