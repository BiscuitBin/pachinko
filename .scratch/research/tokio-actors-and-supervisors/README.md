# Erlang `gen_server` and `supervisor` Equivalents in Rust on Tokio

This report surveys Rust libraries, frameworks, and patterns built on **Tokio** that correspond to two Erlang/OTP building blocks:

- **`gen_server` (actor):** a single-owner task that keeps private state, processes one message at a time, and supports both request-reply (`call`) and fire-and-forget (`cast`) messaging.
- **`supervisor`:** a parent task that watches child tasks, catches failures or panics, applies restart rules, and shuts down its subtree in order.

It also explains where Rust and Tokio differ fundamentally from Erlang and the BEAM virtual machine, and evaluates how each option fits `pachinko`.

> **Evidence labels and date.** All registry versions, release dates, licenses, and API claims were checked on **2026-12-31 / 2027-01-01**. Claims are labeled *checked on crates.io / lib.rs*, *checked on GitHub*, *checked in docs*, or *reported*. No external crates were compiled or benchmarked. Where documentation did not state a detail, this report writes **not found**.

## Executive Summary and Quick-Pick Guide

The Rust/Tokio ecosystem does not have one universal Erlang/OTP clone. Instead, it splits into **three distinct layers**:

1. **Full actor frameworks on Tokio** (`ractor`, `kameo`, `elfo`, `actix`, plus newer 2026 OTP-focused crates `beamless`, `otp-actor`, and `tellus`).
2. **Standalone Tokio task supervisors** (`tokio-graceful-shutdown`, `task-supervisor`, `taskvisor`, `rust-tokio-supervisor`, `processmanager`, `super-visor`) that supervise ordinary async functions without forcing an actor API.
3. **Plain Tokio primitives** (Alice Ryhl's actor pattern with `mpsc` + `oneshot` + `tokio::select!`, paired with `JoinSet`, `TaskTracker`, and `CancellationToken`).

### Quick-pick decision table

| If you need... | Best fit today | Why |
| --- | --- | --- |
| **1-3 stateful tasks** with custom lane priority or exact shutdown timing | **Plain Tokio primitives** (`mpsc` + `oneshot` + `select!` + `JoinSet`/`CancellationToken`) | Zero framework overhead, full control over `biased;` priority lanes, easy disconnected-caller checks, zero macro magic. |
| **Production-proven `gen_server` model** on Tokio | **`ractor`** (+ optional **`ractor-supervisor`**) | Highest adoption among modern Tokio actor crates (311K+ monthly downloads), Meta production usage, explicit `State` separation, `call`/`cast`, timers, registry, and `pg` process groups. Caveat: unbounded user mailboxes and DIY restarts unless you add `ractor-supervisor`. |
| **Ergonomic Tokio actors + built-in OTP restart strategies** | **`kameo`** | Bounded mailboxes by default (64), `OneForOne`/`OneForAll`/`RestForOne` supervision since 0.20, live terminal console (`kameo_console`), MIT/Apache-2.0. Watch for early-maturity supervision edge cases (for example, terminal-child retention and a reported group-restart bug in GitHub issue `#393`). |
| **Strict OTP supervision semantics** (and willing to adopt a young single-maintainer crate) | **`beamless`** or **`otp-actor`** | Both target verbatim OTP strategies (`OneForOne`, `OneForAll`, `RestForOne`), bounded mailboxes, and crash-visible panics; `beamless` documents every OTP departure in detail, while `otp-actor` adds 0-ms `watch`-based client rebinding across restarts. |
| **Pure synchronous state-machine actors** with built-in unit testing | **`tellus`** | Synchronous `receive` (no mid-handler `.await` limbo), `TestContext`, ordered death watch, built-in event sourcing and QUIC clustering. Young (2026); no sibling group restarts (`OneForAll`/`RestForOne`). |
| **Coordinated graceful shutdown of Tokio subsystems** (fail-fast, no auto-restart) | **`tokio-graceful-shutdown`** (or **`super-visor`** for minimal ordered start/stop) | Mature (v0.20.0, 220+ dependents), nested subsystem trees, OS signal handling, panic/error propagation, and partial shutdown. |
| **Automatic restart with backoff for plain Tokio tasks** (no actor model) | **`task-supervisor`** or **`taskvisor`** | `task-supervisor` keeps long-lived Tokio tasks alive with `&mut self` (preserving `mpsc::Receiver`/`TcpListener` across restarts) and `healthy_after` backoff resets; `taskvisor` adds keyed slot admission (`Queue`/`Replace`/`DropIfRunning`), per-attempt timeouts, and `#![forbid(unsafe_code)]`. |
| **Headline fit for `pachinko`** | **Keep plain Tokio primitives** | `pachinko`'s single owner task needs a `biased;` priority tick lane, `NeverRefusedForCapacity` backpressure, disconnected-pull skipping via `oneshot::Sender::is_closed()`, and **fail-fast shutdown** (never silent in-memory restart). An actor framework adds friction without solving those core constraints. |

## 1. Why Rust and Tokio Are Not the BEAM

Before picking any crate, it helps to be clear about what Erlang's BEAM virtual machine guarantees and what an in-process Rust/Tokio library **cannot** reproduce *(checked in Tokio docs, `beamless` docs, and the October 2026 OTP supervision audit paper `arXiv:2610.34521`)*.

```mermaid
flowchart LR
    subgraph OTP["Erlang / OTP (BEAM VM)"]
        GS["gen_server (isolated heap, preemptive scheduler, selective receive)"]
        SUP["supervisor (synchronous tree, untrappable kill, restart budgets)"]
    end

    subgraph Tokio["Rust / Tokio (Shared OS Process)"]
        AF["Actor Frameworks (ractor, kameo, elfo, actix, beamless, otp-actor, tellus, acktor)"]
        TS["Standalone Task Supervisors (tokio-graceful-shutdown, task-supervisor, taskvisor, rust-tokio-supervisor, processmanager, super-visor)"]
        DIY["Tokio Primitives (mpsc + oneshot + biased select!, JoinSet / TaskTracker + CancellationToken)"]
    end

    GS -.->|"Approximated by"| AF
    GS -.->|"Approximated by"| DIY
    SUP -.->|"Built into some"| AF
    SUP -.->|"Task-level analog"| TS
    SUP -.->|"Manual loop"| DIY
```

### Five hard boundaries between BEAM/OTP and Rust/Tokio

1. **Cooperative vs. preemptive scheduling.**
   The BEAM preempts any process after a fixed budget of reductions, so one busy loop cannot starve the system. Tokio schedules tasks cooperatively: a task only yields at an `.await` point. A tight CPU loop or blocking system call inside an actor holds its worker thread and stalls sibling tasks *(checked in docs)*. Every Tokio actor crate requires offloading blocking work (`tokio::task::spawn_blocking`, `kameo`'s `spawn_in_thread`, or a separate runtime).
2. **Shared heap and `panic = "unwind"` vs. `panic = "abort"`.**
   BEAM processes have isolated heaps and per-process garbage collection. In Rust, all Tokio tasks share one OS process and one heap. Every Rust supervisor catches task panics via `JoinError::is_panic()` or `FutureExt::catch_unwind`, which **only works when compiled with `panic = "unwind"`** *(checked in docs for `ractor`, `beamless`, `task-supervisor`)*. Under `panic = "abort"`, stack overflow, double panic during unwinding, out-of-memory abort, or `std::process::abort()`, the entire OS process dies at once with no supervisor callback.
3. **"Let it crash" vs. typed `Result` and handle rebinding.**
   In Erlang, a crashed `gen_server` is replaced by a fresh process, and callers either look up a registered name or hold a monitor. In Rust:
   - Expected domain errors belong in `Result` return types, not panics.
   - Because Rust enforces single ownership, restarting an actor drops its in-memory state (unless restored from an external store or reused via `&mut self`, as in `actix` or `task-supervisor`).
   - Direct `mpsc::Sender` handles break when a task dies unless the framework adds an indirection layer (like `otp-actor`'s `watch<SlotState>` reactive rebinding, `tellus`'s persistent mailbox/address across restarts, or a name registry lookup).
4. **No preemptive kill of synchronous code, and cancellation safety.**
   Erlang's `exit(Pid, kill)` terminates a process even mid-computation. Tokio's strongest forced stop is `JoinHandle::abort()`, which cancels a task **only at its next `.await` point** *(checked in docs and `arXiv:2610.34521`)*. Dropping a future mid-`.await` can leave local invariants half-updated unless every handler is cancellation-safe. As documented in the October 2026 study *Supervision Without Blocking* (`arXiv:2610.34521`), an async supervisor also faces race conditions that Erlang's synchronous single-threaded supervisor avoids (such as lossy death channels, stale liveness flags, and orphaned subtrees if a supervisor is force-aborted).
5. **Typed mailboxes vs. selective `receive`.**
   Erlang's mailbox is dynamically typed and supports selective `receive` (scanning ahead for a matching message). Rust actors use strongly typed channels - either one message `enum` per actor (`ractor`, `tellus`, `beamless`, `otp-actor`) or one trait implementation per message type (`kameo`, `actix`, `xtra`). Priority delivery is handled via separate channels polled with `tokio::select! { biased; ... }` rather than mailbox scanning.

## 2. `gen_server`-Style Actor Frameworks on Tokio

### Actor framework comparison matrix

| Crate | Latest version and date | License | Adoption / Maturity | Handler style and state | Mailbox default / bounded? | Built-in supervision | Distribution |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **`ractor`** | `0.16.6` (Nov 2026) | MIT | High: ~311K/mo downloads, 2.2K stars, 34+ contributors, Meta prod use *(lib.rs, GitHub)* | `async fn`, `&self` + separate `&mut State` | **Unbounded only** for actors (bounded queues in `factory`) *(docs, reported)* | Links and `SupervisionEvent` hooks; **restarts are user code** (or use `ractor-supervisor`) | Separate `ractor_cluster` crate (TCP; marked not prod-ready) |
| **`kameo`** | `0.22.2` (Jul 2026) | MIT / Apache-2.0 | High-growing: ~165K/mo downloads, 1.4K stars, 30+ contributors *(lib.rs, docs.rs)* | `async fn`, `&mut self` (one `Message<T>` impl per message type) | **Bounded (64)** by default; unbounded optional *(docs.rs)* | Built-in since 0.20: `OneForOne`, `OneForAll`, `RestForOne` + restart limits *(docs, reported)* | Built-in `remote` feature over `libp2p` |
| **`elfo`** | `0.2.0-alpha.21` (Mar 2026; commits Dec 2026) | MIT | Niche/prod-internal: ~81/mo downloads, 408 stars, 17 contributors *(lib.rs, GitHub)* | Actor loop (`ctx.recv()` + `msg!`), no `Actor` trait | Bounded mailbox with configurable full strategies *(Actoromicon)* | Group-level `RestartPolicy` (`never`, `on_failure`, `always`) + exponential backoff; no `OneForAll`/`RestForOne` found | Built-in `elfo-network` crate (custom TCP protocol) |
| **`actix`** | `0.13.6` (Nov 2026) | MIT / Apache-2.0 | Mature / **soft-deprecated**: ~1.06M/mo (largely legacy/transitive) *(lib.rs, reported)* | Sync `fn` (can return `ResponseActFuture`), `&mut self` | **Bounded (16)** by default; `send`/`do_send` still queue when full; `try_send` checks cap *(reported)* | 1-to-1 `Supervisor` only; calls `restarting(&mut self)` on the **same struct**; no tree, backoff, or limits *(docs.rs)* | None official |
| **`beamless`** *(formerly `tokio-actors`)* | `0.18.0` (Dec 2026) | MIT / Apache-2.0 | Young: 29 stars, 1 maintainer *(crates.io, GitHub)* | `async fn`, `&mut self` (one `Message` type) | **Bounded (64)** by default; unbounded via `usize::MAX` *(GitHub)* | Full OTP: `OneForOne`, `OneForAll`, `RestForOne`, `SimpleOneForOne`, `Permanent`/`Transient`/`Temporary`, sliding-window budget, escalation *(GitHub)* | Non-goal (local-first by design) |
| **`otp-actor`** | `0.4.4` (Dec 2026) | MIT / Apache-2.0 | Young: extracted from 2024 prod code, 1 maintainer *(lib.rs)* | Native `impl Future` (Rust 2024, zero `async-trait`), `&mut self` | **Bounded (256)** by default (`mpsc`) *(lib.rs)* | Recursive N-level `Supervisor`: `OneForOne`, `OneForAll`, `RestForOne`, budgets, backoff, `Permanent`/`Transient`/`Temporary`, escalation, **0-ms `watch` client rebinding** *(lib.rs)* | Optional `remote` feature (point-to-point HTTP/2 gRPC via `tonic`) |
| **`tellus`** | `0.6.0` (Dec 2026) | Apache-2.0 | Young: released 2026 *(tellus.rs)* | **Synchronous `receive`**, state passed by value and returned | Unbounded default; bounded **drops** overflow to dead letters (never blocks sender) *(tellus.rs)* | Per-actor `Stop` or `Restart` with exponential backoff and `max_restarts`; keeps address and mailbox; **no sibling group strategies** *(tellus.rs)* | Built-in `cluster` feature (QUIC + mTLS, gossip) + built-in event sourcing |
| **`acktor`** | `1.0.10` (Apr 2026) | MIT | Small: ~3.3K SLoC, MSRV 1.85 *(crates.io, lib.rs)* | `async fn` (`Actor` + `Handler<M>`), `&mut self` | Tokio `mpsc` mailbox *(crates.io)* | Event-based (`Handler<SupervisionEvent<A>>` on supervisor actor) *(lib.rs)* | Optional `acktor-ipc` crate |

### Established frameworks

#### 1. `ractor` and `ractor-supervisor`

- **Profile:** `v0.16.6` (Nov 2026), MIT, MSRV 1.85, ~21K SLoC, ~311K monthly downloads *(checked on lib.rs, GitHub)*.
- **Closest Erlang `gen_server` mental model:** `ractor` deliberately separates the actor definition (`&self`, ideally stateless) from its mutable state (`&mut State`), created inside `pre_start`. This prevents callers from constructing half-initialized state outside the actor's supervision lifecycle *(checked on lib.rs)*.
- **Four priority lanes built in:** Every actor polls four channels in strict priority order: (1) `Signal::Kill` (interrupts async work immediately), (2) `Stop` (graceful stop after current message), (3) `SupervisionEvent` (child start/stop/panic notices), and (4) user `Messages` *(checked on lib.rs, docs.rs)*. Note that all user messages share one **unbounded** FIFO queue; bounded queues exist only in `ractor::factory` worker pools *(checked in docs, reported)*.
- **OTP extras:** Typed RPC (`call` with `RpcReplyPort<T>` and timeout, `cast`), timers (`ractor::time`), named actor registry, Erlang-style process groups (`ractor::pg`), optional monitors (`monitors` feature), and optional `actor-macros` to reduce enum boilerplate *(checked on lib.rs, docs.rs)*.
- **Supervision caveat:** Core `ractor` links parent and child actors and delivers `SupervisionEvent` (including caught panics under `panic = "unwind"`), but **does not ship built-in restart strategies** - you write the restart logic yourself *(checked on docs.rs)*. A third-party companion crate, **`ractor-supervisor`** (`v0.2.0`, MIT, ~16 GitHub stars), adds `OneForOne`, `OneForAll`, `RestForOne`, `Permanent`/`Transient`/`Temporary`, backoff, and meltdown limits, requiring named actors *(checked on GitHub, crates.io)*.
- **Soundness / maintenance note:** Recent commits on `slawlor/ractor` show active maintenance (including a recent soundness fix removing an unsound `unsafe impl<T> Sync` on `MessagingErr`) *(checked on GitHub)*.

#### 2. `kameo` and `kameo_console`

- **Profile:** `v0.22.2` (Jul 2026), MIT/Apache-2.0, Rust 2024, ~14K SLoC, ~165K monthly downloads *(checked on lib.rs, docs.rs)*.
- **Ergonomic Tokio actors:** Actors implement `#[derive(Actor)]` (holding state directly via `&mut self`) and one `impl Message<T> for MyActor` per message type, with `ask` (request-reply, optional timeout) and `tell` (fire-and-forget) *(checked on docs.rs)*.
- **Backpressure by default:** Every actor spawns with a **bounded mailbox (capacity 64)** by default, applying natural async backpressure; unbounded mailboxes and dedicated blocking threads (`spawn_in_thread`) are one method call away *(checked on docs.rs)*.
- **OTP supervision and live TUI:** Since `0.20`, `kameo` ships a `supervision` module supporting `OneForOne`, `OneForAll`, and `RestForOne` strategies, restart limits, and `supervise_with` factories for non-`Clone` state *(checked on docs.rs, reported)*. Its companion **`kameo_console`** (`v0.1.4`, Jul 2026) provides an Erlang Observer-like terminal UI displaying the live supervision tree, mailbox backpressure, throughput, restarts, and wait-for-cycle deadlock detection *(checked on lib.rs)*.
- **Caveats:** Fast-moving API (21 breaking releases in 36 releases as of `0.22.2`). Supervision edge cases are still shaking out - for example, open GitHub issue `#393` (Aug 2026) reports that terminal children remain retained in `Links::children` until supervisor shutdown on `0.22.2`, and an Oct 2026 follow-up comment on `#393` reports that a leftover terminal entry also prevents sibling restarts under `OneForAll` and `RestForOne` *(checked on GitHub, reported)*.

#### 3. `elfo`

- **Profile:** `v0.2.0-alpha.21` (Mar 2026 on crates.io; active commits on `master` through late Dec 2026), MIT, Rust 2024 *(checked on lib.rs, GitHub)*.
- **System-level actor framework:** Unlike `ractor` or `kameo`, `elfo` owns the full service topology, configuration reloading (`SIGHUP`/`SIGUSR2` with two-phase `ValidateConfig` then `UpdateConfig`), structured telemetry, message dumping, and a two-stage graceful shutdown (`Terminate::default()` -> 30 s -> `Terminate::closing()` -> 15 s) *(checked in The Actoromicon)*.
- **No `Actor` trait:** Actors are async functions looping over `ctx.recv()` and dispatching heterogeneous protocol messages with `msg!`, using linear one-shot reply tokens checked by the compiler *(checked in The Actoromicon)*.
- **Supervision:** Each `ActorGroup` has a `RestartPolicy` (`never`, `on_failure`, or `always`) with configurable exponential backoff (`min_backoff`, `max_backoff`, `factor`, `max_retries`, `auto_reset`) that can be overridden at runtime via config *(checked in The Actoromicon)*. No `OneForAll`/`RestForOne` sibling strategies were found in the documentation.
- **Caveats:** Heavy opinionated footprint (configurer, logger, telemeter, dumper); still labeled `0.2.0-alpha` publicly despite internal production use; auto-terminates on Unix if RSS hits 90% of total memory *(checked in The Actoromicon)*.

#### 4. `actix`

- **Profile:** `v0.13.6` (Nov 2026), MIT/Apache-2.0, MSRV 1.89, ~5K SLoC *(checked on lib.rs)*.
- **Runtime and supervision limits:** `actix` runs on `actix-rt` (one single-threaded Tokio runtime per `Arbiter` thread) rather than a normal work-stealing Tokio runtime. Its `Supervisor<A>` wraps **one** actor, has no supervision tree, no backoff, and no restart limits - and instead of recreating a fresh actor, it calls `Supervised::restarting(&mut self, ctx)` on the **same struct**, keeping potentially corrupted fields unless you manually reset them *(checked on docs.rs)*.
- **Status:** Distinct from `actix-web` (which remains actively developed without requiring the `actix` actor crate). `actix` itself has been informally described by maintainers and community docs as "soft deprecated" for new projects *(reported in `tellus` comparison and Hacker News)*.

### Newer 2026 OTP-focused and state-machine entrants

These crates push Rust/Tokio much closer to strict OTP or Akka semantics than older frameworks, though all are **young with small maintainer teams (bus factor of 1)** and should be evaluated with that operational risk in mind.

#### 5. `beamless` (formerly `tokio-actors`)

- **Profile:** `v0.18.0` (Dec 2026), MIT/Apache-2.0, ~29 GitHub stars, 1 maintainer *(checked on crates.io, GitHub)*.
- **What makes it unique:** Built explicitly around Erlang/OTP failure semantics and accompanied by a detailed, transparent list of every deliberate departure from OTP (and a companion October 2026 research paper, `arXiv:2610.34521`) *(checked on GitHub, arXiv)*.
- **Capabilities:** Dedicated `tokio::task` per actor, no proc-macros, default bounded mailbox (64), priority lane (`with_priority_by_alias`), `OneForOne`/`OneForAll`/`RestForOne`/`SimpleOneForOne`, `Permanent`/`Transient`/`Temporary`, reverse-order stop and start-order restart with init handshake, sliding-window restart budget escalation, `Shutdown::Timeout -> Kill -> kill_grace -> abort` ladder with `ChildUnresponsive` detection for non-yielding loops, recurring timers with `MissPolicy` (`Skip`/`CatchUp`/`Delay`), and OTP `sys`-style introspection *(checked on GitHub)*.
- **Explicit non-goals:** Strictly local-first (no clustering layer).

#### 6. `otp-actor`

- **Profile:** `v0.4.4` (Dec 2026), MIT/Apache-2.0, Rust 2024 (MSRV 1.88), ~10K SLoC, 1 maintainer *(checked on lib.rs)*.
- **What makes it unique:** Uses native Rust 2024 `impl Future` traits (zero `#[async_trait]`, zero `Box::pin` per message, zero proc-macros) and solves the classic Rust handle-invalidation problem via **0-ms reactive client rebinding**: each child slot publishes a `tokio::sync::watch<SlotState>`, so `ActorClient` handles automatically rebind to replacement instances after a crash without polling *(checked on lib.rs)*.
- **Capabilities:** Two actor types under one recursive N-level `Supervisor` (`OneForOne`/`OneForAll`/`RestForOne`, sliding-window budgets, backoff, `Permanent`/`Transient`/`Temporary`, `ShutdownPolicy::Timeout`/`BrutalKill`/`Infinity`):
  - `StatefulActor`: `gen_server`-style bounded mailbox (256), `call`/`ask`/`cast`/`try_cast`, `send_interval_with`, `spawn_scoped` (auto-cancelled per incarnation so background tasks never leak across restarts), and `forward_receiver`.
  - `ResourceActor`: TTL-caching actor with 0-hop lock-free `watch` reads and single-flight background refresh.
  - Optional point-to-point HTTP/2 gRPC remoting (`--features remote`) and Prometheus exposition *(checked on lib.rs)*.

#### 7. `tellus`

- **Profile:** `v0.6.0` (Dec 2026), Apache-2.0, released in 2026 *(checked on tellus.rs)*.
- **What makes it unique:** Influenced more by Akka/Pekko than Erlang `gen_server`, `tellus` makes `receive` a **plain synchronous function** taking state by value and returning the next state (async I/O runs via `pipe_to_self`). This avoids mid-handler `.await` state limbo, enables direct unit testing via `TestContext` without spawning a runtime, and pairs with an **ordered death watch** (`Terminated` arrives strictly after all prior messages from the stopped actor) *(checked on tellus.rs)*.
- **Capabilities and limits:** Built-in stashing, keyed one-shot timers, event sourcing (`tellus-persistence-postgres`), and QUIC+mTLS clustering. Supervision restarts individual actors with exponential backoff while preserving their address and mailbox, but does **not** offer `OneForAll`/`RestForOne` sibling strategies. Bounded mailboxes **drop** overflow to dead letters rather than applying async backpressure *(checked on tellus.rs)*.

#### 8. `acktor` and non-task-per-actor contrast (`actor-kit`)

- **`acktor`** (`v1.0.10`, Apr 2026, MIT, MSRV 1.85, ~3.3K SLoC): Formalizes Alice Ryhl's Tokio actor pattern into a small library with `Actor`/`Handler`, supervision events, cron contexts, and optional IPC *(checked on crates.io, lib.rs)*.
- **`actor-kit`** *(checked on docs.rs)*: Worth noting as an architectural contrast. Instead of spawning one `tokio::task` per actor, it runs a fixed OS worker thread pool over `crossbeam` deques with bounded `ArrayQueue` + Tokio `Semaphore` backpressure, and exposes OTP supervision trees (`OneForOne`/`OneForAll`/`RestForOne`/`SimpleOneForOne`) as plain data structures you drive explicitly.

### Legacy and stalled crates

Avoid these crates for new Tokio projects:

| Crate | Last release / activity | License | Why avoid for new Tokio projects |
| --- | --- | --- | --- |
| **`xtra`** | `0.6.0` (~Feb 2024; no commits in ~2 years) *(GitHub, crates.io)* | **MPL-2.0** (+ MIT Actix parts) | Stalled maintenance; weak copyleft MPL-2.0 license fails strict permissive-only `cargo-deny` allowlists; no supervision tree. |
| **`coerce`** | `0.8.11` (~3 years ago; last commit ~2 years ago) *(GitHub)* | Not verified (MIT/Apache reported) | Stalled maintenance despite strong initial cluster/sharding design. |
| **`bastion`** | `0.4.5` (Jan 2022; no commits since Apr 2023) *(lib.rs, GitHub, arXiv)* | Apache-2.0 / MIT | Unmaintained; also uses its own SMP executor (`bastion-executor`) rather than native Tokio. |
| **`riker`** | `0.4.2` (~6 years ago) *(crates.io)* | MIT | Abandoned; built on `futures` ThreadPool, not Tokio. |
| **`act-zero`** | `0.4.0` (~5-6 years ago) *(GitHub)* | MIT / Apache-2.0 | Unmaintained since Tokio 1.0 era. |

## 3. Erlang `supervisor`-Style Tools on Tokio

In Rust, you do **not** need an actor framework just to get structured task supervision. A growing set of Tokio crates supervise plain async tasks. They fall into **two sub-families**:

1. **Coordinated shutdown and fault-propagation trees** (fail-fast: if one critical task errors or panics, shut down the tree cleanly).
2. **Restarting task supervisors** (keep long-lived tasks alive across errors and panics with backoff and restart limits).

### Standalone supervisor comparison matrix

| Crate | Latest version and date | License | Adoption / size | Auto-restart? | OTP sibling strategies? | Panic capture | Shutdown coordination | Best for |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **`tokio-graceful-shutdown`** | `0.20.0` (Jul 2026) | MIT / Apache-2.0 | Mature: 140 stars, 220+ dependents, 12 contributors *(GitHub, crates.io)* | **No** (fail-fast propagation) | Partial subtree shutdown, no sibling restart | Yes (triggers shutdown and returns error) | Nested subsystem tree, OS signals, grace timeout, error collection | Services where any core task failure should cleanly stop the whole process. |
| **`task-supervisor`** | `0.6.0` (Dec 2026) | MIT | Small, active: 47 stars, 2 contributors *(GitHub)* | **Yes** (`&mut self` or `Cloned(task)` + exp. backoff + jitter + `healthy_after`) | Flat set + `dead_tasks_threshold` (no `OneForAll`/`RestForOne`) | Yes (including future drops) | `CancellationToken` + `stop_timeout` + `PermanentError` + runtime add/replace/kill | Keeping independent long-lived Tokio tasks (consumers, listeners) alive without losing owned handles (`mpsc::Receiver`). |
| **`taskvisor`** | `0.9.0` (~Aug 2026) | Apache-2.0 | Small: 7 stars, 1 contributor, **`#![forbid(unsafe_code)]`** *(GitHub)* | **Yes** (one-shot, retrying, periodic + backoff/jitter + per-attempt timeouts) | Flat + keyed slot controller (`Queue`, `Replace`, `DropIfRunning`) | Yes | Shared grace deadline, optional OS signals, direct `TaskWaiter` final outcome | In-process keyed job supervision ("one owner per tenant key") with strict bounds and reliable outcomes. |
| **`rust-tokio-supervisor`** (`rust_supervisor`) | `0.1.4` (Jun 2026) | MIT | New, heavy: ~28K SLoC, YAML/schema/clap/figment deps *(lib.rs)* | **Yes** (typed failures, backoff, jitter, fuse rules) | **Yes**: `OneForOne`, `OneForAll`, `RestForOne` + declarative `ChildSpec` | Yes | Four-stage shutdown (`request stop` -> `drain` -> `abort stragglers` -> `reconcile`) | Teams wanting a batteries-included, YAML-configured OTP supervisor core with optional Unix-socket dashboard IPC. |
| **`processmanager`** | `0.6.0` (Apr 2026) | MIT / Apache-2.0 | Small: ~1.3K/mo downloads, ~1K SLoC, Rust 2024 *(lib.rs)* | **Via wrapper** (`RestartSupervisor` with exp. backoff) | Nested `ProcessManager` trees; first `Err` stops tree | Not explicitly documented | Broadcast shutdown/reload via `RuntimeGuard` + `SignalReceiver` (`SIGHUP`/`SIGINT`/`SIGTERM`/`SIGQUIT`) | Daemon-style services needing nested process trees plus reload/shutdown control signals. |
| **`super-visor`** | `0.3.0` (Jan 2026) | MIT / Apache-2.0 | Tiny: ~446 LoC, ~693/mo downloads *(lib.rs)* | **No** | Ordered startup and reverse shutdown, nested `Supervisor` | Propagated via `Result` | Native `CancellationToken`, `ctrl_c`/`SIGTERM` | Minimal ordered startup/shutdown of a few Tokio daemons (derived from Helium's `task-manager`). |

### Key takeaways on standalone supervisors

- **`tokio-graceful-shutdown` is the established baseline** when you want structured subsystem ownership and clean teardown rather than automatic restarts *(checked on GitHub)*.
- **`task-supervisor`'s `&mut self` design solves a real Rust pain point:** in Tokio, tasks frequently own non-`Clone` single-consumer resources like `mpsc::Receiver` or `TcpListener`. Because `SupervisedTask::run(&mut self, cancel)` keeps the struct alive across restarts (while offering `Cloned(task)` when you want a fresh reset), you can restart a worker without breaking upstream channels *(checked on GitHub)*.
- **`taskvisor` stands out for strict engineering boundaries:** it uses `#![forbid(unsafe_code)]`, distinguishes logical completion from physical task release, bounds every internal queue, and is candid about when to use simpler primitives instead *(checked on GitHub)*.
- **`rust-tokio-supervisor` has the richest standalone OTP restart matrix** (`OneForOne`/`OneForAll`/`RestForOne`), but pulls in a large dependency tree (`clap`, `confique`, `figment`, `schemars`, `serde_yaml`, ~297K transitive SLoC) *(checked on lib.rs)* - heavyweight if you only want a small core library.

## 4. The Primitives-Only Pattern on Tokio

In Rust, the single most widely used equivalent to Erlang's `gen_server` is **no framework at all** - it is Alice Ryhl's **"Actors with Tokio"** pattern *(checked on ryhl.io)*.

### Why plain Tokio primitives work well

Unlike Erlang, where `gen_server` hides raw mailbox plumbing and OTP debug/upgrade hooks, Tokio's standard building blocks already give you compile-time typed messaging, backpressure, and cancellation:

- **Mailbox:** `tokio::sync::mpsc::channel(cap)` (bounded by default, natural async backpressure).
- **`call` (request-reply):** embed a `tokio::sync::oneshot::Sender<Reply>` inside the command enum variant.
- **`cast` (fire-and-forget):** a command enum variant with no `oneshot`.
- **Priority / control lanes:** `tokio::select! { biased; ... }` checking shutdown and timer/tick lanes strictly before the command mailbox.
- **Deadlock rule:** Alice Ryhl highlights one critical rule - **never form a cycle of bounded channels** with `.send().await` (a `oneshot` reply cannot cause a cycle because sending on a `oneshot` never blocks) *(checked on ryhl.io)*.
- **Supervision:** `tokio::task::JoinSet` (for owned tasks whose lifetimes abort on drop) or `tokio_util::task::TaskTracker` (for draining in-flight tasks on shutdown) + `tokio_util::sync::CancellationToken` + `JoinError::is_panic()` + a retry/backoff helper like `backon` *(checked in Tokio docs and `taskvisor` docs)*.

### Illustrative `gen_server` loop with priority tick lane

> **Illustrative code.** The snippets below are illustrative (not compiled against this workspace) to show the Tokio idiom.

```rust
use tokio::sync::{mpsc, oneshot};
use tokio_util::sync::CancellationToken;

enum Command {
    Publish {
        key: String,
        reply: oneshot::Sender<PublishResult>,
    },
    Pull {
        consumer_id: String,
        reply: oneshot::Sender<PullResult>,
    },
}

/// Runs the single owner task. Polls shutdown and ticks before queued commands.
async fn run_owner(
    mut state: DomainState,
    mut cmd_rx: mpsc::Receiver<Command>,
    mut tick_rx: mpsc::Receiver<()>,
    shutdown: CancellationToken,
) {
    loop {
        tokio::select! {
            biased;

            // 1. Highest priority: stop accepting new work on shutdown.
            _ = shutdown.cancelled() => break,

            // 2. Priority lane: apply due ticks before queued HTTP commands.
            Some(()) = tick_rx.recv() => {
                state.apply_tick();
            }

            // 3. Normal mailbox: process one command at a time.
            Some(cmd) = cmd_rx.recv() => match cmd {
                Command::Publish { key, reply } => {
                    let res = state.publish(key);
                    let _ = reply.send(res);
                }
                Command::Pull { consumer_id, reply } => {
                    // Skip work if the HTTP client already timed out or disconnected.
                    if reply.is_closed() {
                        continue;
                    }
                    let res = state.pull(consumer_id);
                    let _ = reply.send(res);
                }
            },

            // Both channels closed.
            else => break,
        }
    }
}
```

### Illustrative Tokio supervisor loop

```rust
use std::time::Duration;
use tokio::task::JoinSet;
use tokio_util::sync::CancellationToken;

enum ChildExit {
    Clean,
    Failed(String),
}

/// Supervises a single restartable worker with a restart limit, backoff, and bounded stop.
async fn supervise_one<F, Fut>(
    mut factory: F,
    shutdown: CancellationToken,
    max_restarts: usize,
    stop_grace: Duration,
) -> Result<(), String>
where
    F: FnMut(CancellationToken) -> Fut,
    Fut: std::future::Future<Output = Result<(), String>> + Send + 'static,
{
    let mut restarts = 0;
    loop {
        if shutdown.is_cancelled() {
            return Ok(());
        }

        let child_token = shutdown.child_token();
        let mut set = JoinSet::new();
        set.spawn(factory(child_token));

        let exit = tokio::select! {
            biased;
            _ = shutdown.cancelled() => {
                // Give the child a bounded grace window to exit, then abort it
                // (abort takes effect at the task's next `.await`).
                if tokio::time::timeout(stop_grace, set.join_next()).await.is_err() {
                    set.abort_all();
                }
                return Ok(());
            }
            res = set.join_next() => match res {
                Some(Ok(Ok(()))) => ChildExit::Clean,
                Some(Ok(Err(err))) => ChildExit::Failed(err),
                Some(Err(join_err)) if join_err.is_panic() => {
                    ChildExit::Failed("child task panicked".to_owned())
                }
                Some(Err(join_err)) => ChildExit::Failed(join_err.to_string()),
                None => ChildExit::Clean,
            },
        };

        if matches!(exit, ChildExit::Clean) {
            return Ok(());
        }

        restarts += 1;
        if restarts > max_restarts {
            return Err("restart budget exhausted".to_owned());
        }

        tokio::select! {
            biased;
            _ = shutdown.cancelled() => return Ok(()),
            _ = tokio::time::sleep(Duration::from_millis(100u64.saturating_mul(restarts as u64))) => {}
        }
    }
}
```

### When to graduate from plain primitives

Stay with plain Tokio primitives when you have a small, static set of tasks (for example, an HTTP listener, a ticker, and one or two state owners). Graduate to a library when **two or more** of the following become true:

- You spawn **many dynamic actors** at runtime (per session, per tenant, per device) and need lifecycle cleanup, registries, or process groups (`ractor`, `kameo`, `beamless`, `otp-actor`).
- You need **multi-level `OneForAll` / `RestForOne` supervision trees** where subtle crash races, stop ordering, and restart-intensity budgets are hard to get right by hand (`beamless`, `otp-actor`, `kameo`, `rust-tokio-supervisor`).
- Callers hold **long-lived handles that must survive child restarts** without manual re-lookup (`otp-actor`, `tellus`).
- You need **built-in distributed messaging** across nodes (`ractor_cluster`, `kameo`, `tellus`, `elfo`) or **live actor-tree introspection** (`kameo_console`, `beamless` telemetry).

## 5. Fit Assessment for `pachinko`

This section evaluates every category against `pachinko`'s accepted architecture rulings in [decision 0019](../../../docs/decisions/0019-service-runtime-tokio-and-http.md), [architecture](../../../docs/explanation/architecture.md), [HTTP API](../../../docs/reference/http-api.md), [configuration](../../../docs/reference/configuration.md), [HTTP service traps](../service-runtime/README.md), [`Cargo.toml`](../../../Cargo.toml), and [`deny.toml`](../../../deny.toml).

### Boundary reminder

- **`libpachinko`** performs **no effects** (`just effects` bans Tokio and thread/time/network crates; [decision 0008](../../../docs/decisions/0008-std-library.md)). None of these crates can enter `libpachinko` or `record-queue`.
- Any Tokio actor or supervisor tool belongs strictly in the **`pachinko` service binary** and must pass [`deny.toml`](../../../deny.toml) (permissive license allowlist, `unmaintained = "workspace"`, no `openssl-sys`, crates.io only) plus a [decision 0007](../../../docs/decisions/0007-dependency-policy.md) note justifying why `pachinko` cannot do without it.

### Scoring `pachinko` requirements against each option

| `pachinko` requirement | Plain Tokio primitives | Actor frameworks (`ractor`, `kameo`, `beamless`, `otp-actor`, `tellus`) | Standalone supervisors (`tokio-graceful-shutdown`, `super-visor`, `task-supervisor`) |
| --- | --- | --- | --- |
| **1. Priority tick lane polled before queued commands** ([decision 0019](../../../docs/decisions/0019-service-runtime-tokio-and-http.md)) | **Exact match.** `tokio::select! { biased; ... }` puts `tick_rx` strictly ahead of `cmd_rx` with zero extra layers. | **Friction / mismatch.** `ractor`, `kameo`, `otp-actor`, and `tellus` put user messages in one FIFO lane (`ractor` prioritizes only system signals, not custom ticks). `beamless` offers a priority lane, which is closer, but adds a full actor runtime just to get two channels. | **Orthogonal** (they supervise the owner task; they do not replace its loop). |
| **2. `NeverRefusedForCapacity` backpressure** ([HTTP API](../../../docs/reference/http-api.md)) | **Exact match at the channel boundary.** A bounded `mpsc::channel` provides channel-level waiting backpressure: handlers `.send().await` under load instead of returning a "full" error. Bounding total in-flight handler memory still requires connection and concurrency caps at the HTTP listener ([HTTP service traps](../service-runtime/README.md)); stored queue records themselves remain unbounded in memory ([decision 0019](../../../docs/decisions/0019-service-runtime-tokio-and-http.md)). | **Mixed.** `kameo`, `beamless`, and `otp-actor` default to bounded waiting mailboxes (channel-level backpressure; listener caps are still needed). `ractor` uses unbounded actor mailboxes (risk of unbounded mailbox queue growth). `tellus` bounded mailboxes drop overflow to dead letters (violates waiting backpressure). | **Orthogonal.** |
| **3. Skip a pull if the HTTP client already disconnected** ([HTTP API](../../../docs/reference/http-api.md)) | **Exact match.** Check `reply_tx.is_closed()` on the `oneshot::Sender` before calling `queue.pull(...)`, so no orphaned lease is granted. | **Friction.** Frameworks that wrap replies behind opaque reply ports or handler return values often hide whether the caller has already dropped the future before executing the handler. | **Orthogonal.** |
| **4. Fail fast on fatal errors - never silently restart an in-memory queue** ([HTTP API](../../../docs/reference/http-api.md)) | **Exact match.** If the owner task or lease-ID source fails, cancel the root token, stop serving (`/readyz` -> `503`), drain in-flight requests, and exit non-zero. | **Mismatch by default.** `OneForOne` auto-restarting an in-memory queue would **silently wipe all pockets and active leases** while HTTP handlers keep returning `200 OK`. You would have to disable restarts anyway. | **Good match for fail-fast trees** (`tokio-graceful-shutdown`, `super-visor`, `processmanager` without `RestartSupervisor`). **Avoid** auto-restarting supervisors (`task-supervisor`, `taskvisor`) for the in-memory queue owner. |
| **5. Two-stage shutdown grace window and zero-grace backstop** ([configuration](../../../docs/reference/configuration.md), [HTTP service traps](../service-runtime/README.md)) | **Exact match.** Full control over the two `--shutdown-grace-ms` waits, zero-grace 1 s backstop, saved-error preservation, and clean (`0`) vs. aborted (non-zero) exit codes. | **Friction.** Actor systems bring their own shutdown ladders (`elfo`'s hardcoded 30 s / 15 s, `beamless`'s per-root + kill grace) that can fight `pachinko`'s exact CLI contract. | **Partial match.** `tokio-graceful-shutdown` gives one global timeout rather than `pachinko`'s explicit two-stage HTTP-drain + owner-drain contract, though nested subsystems can approximate it. |

### Compliance with `deny.toml` and `Cargo.toml`

- **License gate (`deny.toml`):** `ractor` (MIT), `kameo` (MIT/Apache-2.0), `elfo` (MIT), `beamless` (MIT/Apache-2.0), `otp-actor` (MIT/Apache-2.0), `tellus` (Apache-2.0), `tokio-graceful-shutdown` (MIT/Apache-2.0), `task-supervisor` (MIT), `taskvisor` (Apache-2.0), `super-visor` (MIT/Apache-2.0), and `processmanager` (MIT/Apache-2.0) all pass the permissive license allowlist. **`xtra` (MPL-2.0) fails `deny.toml`.**
- **Maintenance gate (`deny.toml`):** `bastion`, `riker`, `coerce`, `act-zero`, and `xtra` risk `unmaintained` advisories or stale transitive trees.
- **Decision 0007 bar:** Because `pachinko`'s planned service design ([decision 0019](../../../docs/decisions/0019-service-runtime-tokio-and-http.md)) has only **three top-level runtime tasks** (the Axum/Hyper HTTP server, the single queue owner task, and the tick loop; `crates/pachinko` is still a stub today), adopting an actor framework would be hard to justify under [decision 0007](../../../docs/decisions/0007-dependency-policy.md) ("why the crate cannot do without it").

### Recommendation for `pachinko`

1. **Owner task (`gen_server` role):** Keep **plain Tokio primitives** (Alice Ryhl's pattern + a `biased;` `tokio::select!` with separate `tick_rx` and bounded `cmd_rx`, plus `reply_tx.is_closed()` checks on pulls). It satisfies every rule in [decision 0019](../../../docs/decisions/0019-service-runtime-tokio-and-http.md) and [HTTP API](../../../docs/reference/http-api.md) in roughly 100 lines with no actor-framework dependency beyond `tokio` (plus `tokio-util` if using `CancellationToken` and `TaskTracker`) and straightforward deterministic testing under `tokio::time::pause()`.
2. **Top-level task coordination (`supervisor` role):** Start with a small, explicit coordinator built on `tokio::task::JoinSet` together with `tokio-util`'s `CancellationToken` (and `TaskTracker` if needed for draining handlers) so `pachinko`'s exact two-stage `--shutdown-grace-ms` contract, saved-error reporting, and exit-code rules are tested directly against the six failure paths documented in [HTTP service traps](../service-runtime/README.md). If `pachinko` later grows more background subsystems (for example, WAL compaction, metrics exporters, or replication streams), **`tokio-graceful-shutdown`** is the cleanest fail-fast subsystem tree to reconsider.
3. **When to revisit actor frameworks:** Only if a future architecture decision replaces the single owner task with **sharded/partitioned actors** (for example, one actor per pocket backed by durable storage) or **distributed multi-node clustering**. At that point, **`ractor`** (for mature `gen_server` ergonomics) and **`kameo`** (for bounded mailboxes, built-in OTP strategies, and `kameo_console`) are the first two candidates to prototype, with **`beamless`** and **`otp-actor`** worth re-checking once they gain broader production adoption.

## 6. Limits of This Survey and Primary References

### Survey limits

- **No compilation or benchmarking:** All findings come from crates.io, lib.rs, docs.rs, GitHub repositories, official framework books, and the cited 2026 research paper, read on **2026-12-31 / 2027-01-01**.
- **Fast-moving 2026 crates:** `kameo`, `beamless`, `otp-actor`, `tellus`, `task-supervisor`, `taskvisor`, and `rust-tokio-supervisor` are all pre-`1.0` and actively changing APIs; re-verify exact method names and open issues before adopting any of them.

### Primary sources consulted

- **Actor frameworks:**
  - `ractor`: [lib.rs/crates/ractor](https://lib.rs/crates/ractor), [docs.rs/ractor](https://docs.rs/ractor), [github.com/slawlor/ractor](https://github.com/slawlor/ractor)
  - `ractor-supervisor`: [github.com/simke9445/ractor-supervisor](https://github.com/simke9445/ractor-supervisor)
  - `kameo` and `kameo_console`: [lib.rs/crates/kameo](https://lib.rs/crates/kameo), [docs.rs/kameo](https://docs.rs/kameo/latest/kameo/), [lib.rs/crates/kameo_console](https://lib.rs/crates/kameo_console), [github.com/tqwewe/kameo/issues/393](https://github.com/tqwewe/kameo/issues/393)
  - `elfo`: [lib.rs/crates/elfo](https://lib.rs/crates/elfo), [github.com/elfo-rs/elfo](https://github.com/elfo-rs/elfo), [actoromicon.rs](https://actoromicon.rs/ch03-03-supervision.html)
  - `actix`: [lib.rs/crates/actix](https://lib.rs/crates/actix), [docs.rs/actix Supervisor](https://docs.rs/actix/latest/actix/struct.Supervisor.html)
  - `beamless`: [github.com/uwejan/tokio-actors](https://github.com/uwejan/tokio-actors), [crates.io/crates/beamless](https://crates.io/crates/beamless)
  - `otp-actor`: [lib.rs/crates/otp-actor](https://lib.rs/crates/otp-actor)
  - `tellus`: [tellus.rs](https://tellus.rs/), [tellus.rs/docs/explanation/comparison/](https://tellus.rs/docs/explanation/comparison/)
  - `acktor`: [lib.rs/crates/acktor](https://lib.rs/crates/acktor), [crates.io/crates/acktor/1.0.10](https://crates.io/crates/acktor/1.0.10)
  - `actor-kit`: [docs.rs/actor-kit](https://docs.rs/actor-kit)
  - Legacy crates: [github.com/Restioson/xtra](https://github.com/Restioson/xtra), [github.com/LeonHartley/Coerce-rs](https://github.com/LeonHartley/Coerce-rs), [lib.rs/crates/bastion](https://lib.rs/crates/bastion), [github.com/Diggsey/act-zero](https://github.com/Diggsey/act-zero)
- **Standalone Tokio supervisors:**
  - `tokio-graceful-shutdown`: [github.com/Finomnis/tokio-graceful-shutdown](https://github.com/Finomnis/tokio-graceful-shutdown), [crates.io/crates/tokio-graceful-shutdown](https://crates.io/crates/tokio-graceful-shutdown)
  - `task-supervisor`: [github.com/akhercha/task-supervisor](https://github.com/akhercha/task-supervisor)
  - `taskvisor`: [github.com/soltiHQ/taskvisor](https://github.com/soltiHQ/taskvisor)
  - `rust-tokio-supervisor`: [lib.rs/crates/rust-tokio-supervisor](https://lib.rs/crates/rust-tokio-supervisor)
  - `processmanager`: [lib.rs/crates/processmanager](https://lib.rs/crates/processmanager)
  - `super-visor`: [lib.rs/crates/super-visor](https://lib.rs/crates/super-visor)
- **Foundational patterns and research:**
  - Alice Ryhl, *Actors with Tokio*: [ryhl.io/blog/actors-with-tokio/](https://ryhl.io/blog/actors-with-tokio/)
  - *Supervision Without Blocking: An Evidence-Driven Redesign of OTP* (Oct 2026): [arxiv.org/html/2610.34521v1](https://arxiv.org/html/2610.34521v1)
