# Rulings of the Oracle

**Every ruling here was decided by the Oracle, not by the maintainer.** The Oracle is a
Neon reviewer that builds nothing. It rules where a specification, a decision record and
the maintainer's own rulings leave a question open for the Gleam service. It cannot change
any of those, and the maintainer can overturn each ruling here.

A claim below about how a tool or a library behaves is not proven by being written here.
The ticket that uses it proves it first. What a ticket found to be different stands under
"Corrections" at the end.

## O1. A full inbox

> Replaced by O28.

**Ruling:** Use option (b): place a FIFO command gate in front of the board that allows at most **64** commands in flight in the board's mailbox at once (an internal constant, not a CLI flag). A handler over that limit waits its turn in FIFO order within its `--request-timeout-ms` budget; if the timeout expires before a slot opens, the handler leaves the gate without sending the command and answers `408` `request_timeout`. A slot is released only when the board finishes the command, and the ticker sends ticks directly to the board (bypassing the gate), where the board checks for a pending tick with a zero-timeout selective receive before reading any command. `GET /healthz` and `GET /readyz` bypass both the gate and the board, so heavy load never makes `/readyz` answer `503`.

**Reason:** Option (c) (refusing with `503` when full) contradicts `http-api.md` ("No code means full. The service never refuses a publish for capacity, and under load requests wait") and `NeverRefusedForCapacity` in `pachinko.allium`. Option (a) (an unlimited board mailbox) breaks tick priority on the BEAM: a selective receive for ticks scans the mailbox from the head, turning an unbounded mailbox into quadratic work or starving ticks behind batches, which contradicts `0019-service-runtime-tokio-and-http.md`. Capping the board's own mailbox at 64 commands keeps selective-receive tick checks bounded and fast, stops timed-out requests from piling into the board, and avoids sending cancelled commands. Keeping 64 as a constant preserves the exact flag table in `configuration.md`.

**What speaks against it:** The gate adds one small coordinator process between handlers and the board. Waiting HTTP handler processes still hold their own parsed request bodies in memory until `--request-timeout-ms`, leaving connection caps to a front proxy as `security-model.md` states.

**Source:** `pachinko.allium`, `http-api.md`, `configuration.md`, `0019-service-runtime-tokio-and-http.md`, `security-model.md`.

## O2. How `consumer_id` is encoded in a path

**Ruling:** Match `POST /consumers/{consumer_id}/pull` and `GET /consumers/{consumer_id}/lease` by splitting the raw URI path (ignoring any query string) on literal `/` into `["", "consumers", raw_segment, "pull"]` or `["", "consumers", raw_segment, "lease"]`. Strictly RFC 3986 percent-decode `raw_segment` once into UTF-8 (leaving `+` as `+`). Allow empty segments (`/consumers//pull` decodes to `""`), `%2F`/`%2f` (decodes to `/`), and percent-encoded NUL or control characters (`%00`, `%0A`, etc.). Refuse malformed escapes (such as `%`, `%2`, `%GG`) and decoded bytes that are not valid UTF-8 with `400` `bad_request` at **check 4** (after checks 1 and 2 on `POST .../pull`, and first on `GET .../lease` which has no body).

**Reason:** Both `pachinko.allium` (`external entity Consumer { id: String }`, `ConsumerIdAcceptedOnFirstUse`) and `http-api.md` define `consumer_id` as any string with no domain validation or refusal (`0025-caller-contract.md` lists no refusal for `Pull`). Refusing empty ids, `%2F`, NUL, or control characters in the path would either contradict the specification or make valid JSON consumer ids unreachable on `pull` and `GET .../lease`. Because routing splits on literal `/` before decoding, `%2F` inside the single segment cannot shift any route boundary, unlike the multi-segment `{*name}` in `0030-record-names-and-put-route.md`. Running percent-decoding at check 4 matches `PUT /records/{*name}` and `POST /leases/{lease_id}/...` in `http-api.md`.

**What speaks against it:** Reverse proxies often collapse `//` or reject `%2F` and `%00` in URL paths by default, so clients behind such proxies may not be able to use those characters even though the service accepts them.

**Source:** `pachinko.allium` and `ConsumerIdAcceptedOnFirstUse`, `http-api.md`, `0025-caller-contract.md`, `0030-record-names-and-put-route.md`.

## O3. Routes other than `GET /readyz` while starting or restarting

**Ruling:** `GET /healthz` is already settled: it answers `200` plain text `ok` whenever serving HTTP (`http-api.md`). Unknown paths still answer `404` and wrong methods still answer `405`, both with no JSON body (`http-api.md`). Every other known queue route (`PUT /records/{*name}`, `POST /records`, `POST /consumers/{consumer_id}/pull`, `GET /consumers/{consumer_id}/lease`, and `POST /leases/{lease_id}/ack`, `/nack`, `/renew`, `/release`) answers `503` `not_ready` immediately after route and method matching—before reading the request body or running checks 1 to 7—with message `"starting"` while starting and `"restarting"` during a board restart (see Q7).

**Reason:** Failing fast with `503` `not_ready` matches how queue routes behave once the queue stops during shutdown and aligns with `ConsumerIdAcceptedOnFirstUse` in `pachinko.allium` ("pre-start readiness refusals stay the transport's per decision 0025"). It also fulfills the maintainer's ruling to make board restarts visible with clear errors instead of silently queuing requests until a fresh empty board appears. Checking readiness before reading the body avoids buffering up to 16 MiB per request while the board cannot accept work.

**What speaks against it:** A client that sends a request during a brief restart millisecond receives `503` and must retry, rather than being queued seamlessly onto the new board.

**Source:** `http-api.md`, `Error codes`, `pachinko.allium`, maintainer ruling on board failure.

## O4. Exit status when shutdown cuts a connection but aborts no task

**Ruling:** Exit **`0`** when shutdown closes open connections at the end of window 1 (whether idle keep-alive sockets or unfinished requests) and every internal process finishes cleanly during window 2 without being forcefully killed. Log a `warn` message when cutting one or more active in-flight requests. Exit **`1`** (non-zero) when window 2 expires and any internal task or process must be forcefully aborted.

**Reason:** In HTTP/1.1, clients keep idle connections open by default, and `--shutdown-grace-ms 0` skips window 1 by design (`configuration.md`, `shutdown.svg`). Exiting non-zero whenever a client holds a socket open past window 1 would make normal `SIGTERM` stops look like service crashes to container orchestrators and systemd. Reserving non-zero exit status for forced task aborts keeps the exit code tied to internal service health while warning logs still alert operators when in-flight requests were cut.

**What speaks against it:** An operator relying solely on exit status will not see that `--shutdown-grace-ms` was too short to drain a slow client's request.

**Source:** `http-api.md` and `Undecided`, `shutdown.svg`, `configuration.md`.

## O5. Keeping old commands off a restarted board

**Ruling:** Use option **(b)**. Supervise `[board, gate, ticker]` in that order under a `rest_for_one` supervisor so each board incarnation owns its own gate and ticker processes, and publish the current `{board_pid, gate_pid}` handle atomically in the readiness state. At request start, a handler reads the handle once, addresses the gate and board strictly by those PIDs (never by a registered name), monitors them, and never retries on `DOWN`. If `DOWN` arrives before the command was sent to the board (for example, while waiting in the gate or before dispatch), answer `503` `not_ready` with message `"restarting"`. If `DOWN` arrives **after** the command was sent to the board, answer `503` `not_ready` with message `"board failed before replying; outcome unknown"` and log the failure at `error` level.

**Reason:** On the BEAM, every restarted process gets a new PID, so messages sent to a dead PID are discarded by the runtime and can never land in a new board's mailbox. Pairing the gate and ticker after the board under `rest_for_one` guarantees that queued waiters and old ticks die with the failed board and cannot forward stale commands to the replacement. Unlike option (a), monitoring the exact PID wakes waiting handlers immediately on crash instead of hanging until timeout; unlike option (c), avoiding a duplicate incarnation check inside the board prevents dead code that can never be reached when addressing strictly by PID. Using `503` `not_ready` obeys `http-api.md` ("No route answers `500`") while honestly telling the caller that an in-flight command's outcome is unknown.

**What speaks against it:** Any future code path that accidentally caches a board reference across requests or routes through a long-lived intermediary would lose the PID guarantee unless it also stays bound to one incarnation.

**Source:** `http-api.md`, `quality-gates.md`, maintainer ruling on board failure.

## O6. Repeated failures

**Ruling:** Configure the board sub-supervisor (`rest_for_one` over `[board, gate, ticker]`) with restart tolerance of **at most 3 restarts in a 60-second sliding window** of monotonic time (internal constants, not CLI flags): the first 3 failures within 60 seconds restart `[board, gate, ticker]`, and the **4th failure within 60 seconds** makes the sub-supervisor give up. Meanwhile (during restarts 1 to 3), the top-level supervisor and the `mist` HTTP server stay up (`GET /healthz` answers `200` `ok`, `GET /readyz` answers `503` `not_ready` `"restarting"`, and queue routes answer `503` `not_ready`). When the sub-supervisor gives up, flip readiness to `"stopping"`, log an `error` to standard error, stop accepting new HTTP connections and shut down the HTTP server cleanly, and exit the OS process with status **`1`**.

**Reason:** An OTP supervisor already tracks restart intensity over a sliding window of monotonic elapsed time, avoiding any wall-clock dependence. Allowing 3 restarts in 60 seconds lets the service recover from isolated faults and lets tests verify restart behaviour, while stopping quickly when a deterministic bug or recurring request repeatedly crashes and wipes the in-memory board. Keeping the HTTP server up across transient restarts preserves `/healthz` liveness and visible `503` readiness signals, while exiting `1` on permanent failure tells the host orchestrator that the service stopped abnormally (matching non-zero failure exits in `configuration.md` and `http-api.md`).

**What speaks against it:** A recurring fault spaced more than 20 seconds apart could still restart the board indefinitely without hitting 4 failures in 60 seconds.

**Source:** `http-api.md`, `configuration.md`, maintainer rulings on board failure and clocks.

## O7. `/readyz` during a board restart

**Ruling:** Answer **`503`** with error code **`not_ready`** and a new message **`"restarting"`**: `{"error": "not_ready", "message": "restarting"}`. Once repeated failures exceed the restart limit (Q6), switch the message to **`"stopping"`**.

**Reason:** Reusing `"starting"` hides a crash and state reset behind the normal startup message, which conflicts with the maintainer's ruling to make board restarts visible. Reusing `"stopping"` is false because the service is not shutting down and intends to resume serving. Keeping HTTP status `503` and error code `not_ready` preserves load-balancer and wire compatibility from `http-api.md` while matching the one-word message style of `"starting"` and `"stopping"`.

**What speaks against it:** A monitor or test that checks for only the two strings `"starting"` and `"stopping"` from `http-api.md` will see a third message during a restart.

**Source:** `http-api.md`, `Readiness`, maintainer ruling on board failure.

## O8. Time resolution and source

**Ruling:** Run the BEAM in **`multi_time_warp`** mode (the OTP default; never `no_time_warp`). At startup, read the OS wall clock once with `os:system_time(millisecond)`—refusing to start and exiting `1` if it is negative (before the Unix epoch)—and capture `anchor_mono = erlang:monotonic_time()` (in native units) alongside it. Compute every subsequent clock reading as `anchor_wall_ms + erlang:convert_time_unit(erlang:monotonic_time() - anchor_mono, native, millisecond)`, never reading `erlang:system_time` or `erlang:time_offset` again. Store and compare all board times in **integer milliseconds since the Unix epoch**, keeping `board.latest` as `max(now_ms, board.latest)` starting from an unset floor sentinel (`None`) before the first clock read.

**Reason:** This reproduces `0026-clock-model.md` ("reading the wall clock once at start and adding monotonic elapsed time") on the BEAM. In `multi_time_warp`, `erlang:monotonic_time()` follows the OS monotonic clock without frequency adjustments, whereas `no_time_warp` skews monotonic frequency to chase wall steps and `erlang:system_time()` jumps when `erlang:time_offset()` changes. Measuring the delta in native units before converting once to milliseconds keeps readings non-decreasing without subtraction rounding jitter, and rejecting negative startup times obeys `configuration.md`. Using integer milliseconds as the board's unit matches every TTL flag, every HTTP `expires_at`, and UUIDv7 timestamps, eliminates sub-millisecond rounding mismatches between wire replies and tick deadlines, and is explicitly permitted by `pachinko.allium` ("no rule depends on a resolution, and each implementation chooses its own").

**What speaks against it:** Multiple outcomes within the same millisecond share one timestamp, and like Rust on Linux and macOS (`0026-clock-model.md`), monotonic clocks pause during host suspend so timestamps drift behind calendar time until restart.

**Source:** `0026-clock-model.md`, `pachinko.allium`, `http-api.md`, `configuration.md`, `0025-caller-contract.md`.

## O9. Reclaiming space

**Ruling:** Do **not** build early capacity reclaiming for this first complete version, and explicitly record it as **not covered**. Discards and dead letters leave only on TTL decay during ticks, live records and remembered ranks are never evicted, and publishes are never refused for capacity. When capacity reclaiming is added later, it belongs inside the **pure board module** as a dedicated operation over the board's shed queues (evicting discards first, oldest `shed_at` first, then dead letters, oldest `nacked_at` first, never touching pockets, records, or remembered ranks), called by the board owner when a future configured limit or memory-pressure trigger fires.

**Reason:** This is already deferred by the project's records: `0038-shed-listing-and-new-pocket-first.md` ("Undecided, ask the maintainer before starting") leaves the equal-`shed_at` eviction tie-break open "when capacity eviction arrives," and `tick-order.md` repeats that it is unsettled. `configuration.md` defines no memory or shed-queue limit flag, and inventing an undocumented threshold or flag would contradict the reference and guess at maintainer decisions. Keeping shed queues as a board-owned module/structure separate from pockets ensures early eviction has an exact, clean home once the maintainer settles the trigger and tie-break.

**What speaks against it:** Until reclaiming is added, a deployment with long discard or dead-letter TTLs (12 hours by default) cannot free shed memory early under pressure and must rely on external memory limits as `security-model.md` describes.

**Source:** `pachinko.allium` and `NeverRefusedForCapacity`, `0038-shed-listing-and-new-pocket-first.md`, `tick-order.md`, `configuration.md`, `security-model.md`.

## O10. Coverage bar

**Ruling:** Make Erlang `cover` coverage for the Gleam code **report only**, in a separate `[group('report')]` recipe (e.g., `just gleam-coverage`) outside `just check`, with no pass/fail percentage floor. Keep the existing 90% Rust coverage gate (`crates/*/src/**`) untouched, and extend `just check` with Gleam formatting (`gleam format --check`), strict compilation (`gleam build --warnings-as-errors`), and the Gleam test suite (`gleam test`).

**Reason:** `0009-rust-quality-gate.md` and `Justfile` scope the 90% line-coverage floor specifically to Rust (`crates/*/src/**`), so leaving Gleam coverage as a report never weakens `just check`. On the BEAM, `cover` instruments generated Erlang lines rather than Gleam source lines, so compiler-synthesized clauses and expansions skew percentages and would either push teams toward contrived tests (forbidden by `quality-gates.md`) or cause brittle failures. Placing `gleam-coverage` in `[group('report')]` matches both `knarr` and the repository's existing advisory reports (`mutants`, `semver`) while keeping `just check` strictly for reliable failing gates.

**What speaks against it:** Without a mechanical coverage floor on Gleam, an untested error branch or dead function will not fail `just check` automatically, so spec-driven tests and review must catch gaps.

**Source:** `0009-rust-quality-gate.md`, `Justfile`, `quality-gates.md`, maintainer ruling on `just check`.

## O11. Names

**Ruling:** Place the Gleam project in **`gleam/`** at the repository root, and name both the Gleam package (`gleam.toml` `name`) and the OTP application **`pachinko`**.

**Reason:** Top-level folders in `repository-map.md` use short, plain nouns (`crates/`, `docs/`, `scripts/`, `tests/`), and `gleam/` mirrors `crates/` by naming the language tree cleanly. The Gleam tree implements the entire stack—record queue, pocket, board, and HTTP service—not only a service wrapper, so `gleam/` fits better than `gleam-service/` or `service-gleam/`. Naming the package and OTP application `pachinko` matches the binary and error prefix in `configuration.md`, keeps module paths concise (`pachinko/board`, `pachinko/pocket`, `pachinko/http`), and cannot clash with Cargo's `pachinko` crate or another Gleam package on this branch.

**What speaks against it:** If the Gleam package were ever published to Hex.pm or split into separate library and service Gleam packages later, the single package name `pachinko` would have to be checked for Hex availability or split.

**Source:** `repository-map.md`, `configuration.md`.

## O12. Where a pocket lives

**Ruling:** Use option **(a)**: pockets are plain immutable values held inside the single board process and updated by pure functions (`record_queue` -> `pocket` -> `board`). Do not spawn a BEAM process per pocket.

**Reason:** This is settled in substance by `pachinko.allium` ("A call to a pocket and the board's own updates are one atomic outcome", and `Lease end`), `http-api.md` (`POST /records` runs all rows as one command with no other request between them), and `0019-service-runtime-tokio-and-http.md` (one owner task; partitioning by pocket key explicitly rejected). Separate pocket processes would break atomicity on partial crashes, add up to 1,000 synchronous cross-process hops during a single `POST /records` batch, and burn per-process heap overhead at 100,000 pockets while still being serialized behind one pocket queue and tick stream. Plain immutable values also give the future write-ahead log a clean commit boundary: compute the next board value purely, save the log entry, and swap state and reply only after the save succeeds so nobody ever sees an unsaved change.

**What speaks against it:** All pocket updates run sequentially on one BEAM scheduler and share one process heap, which limits vertical throughput and can lengthen GC pauses at very high pocket counts.

**Source:** `pachinko.allium`, `Calls to a pocket`, `Lease expiry`, `Lease end`, `http-api.md`, `0019-service-runtime-tokio-and-http.md`, maintainer ruling on the future WAL.

## O13. Libraries (HTTP routing and strict JSON decoding)

> The choice of `mist` is replaced by O48.

**Ruling:** Use **`mist`** directly with a thin custom routing layer rather than `wisp`. For JSON decoding, use **OTP's built-in `json` module (`json:decode/3` with custom callbacks)** behind a small Erlang FFI shim rather than writing a full JSON parser in Gleam: reject duplicate keys in `object_push`, inspect the raw binary in `integer` to tag or reject `<<"-0">>` and decode exact arbitrary-precision integers for signed 64-bit range checks, route any fraction or exponent (`1.0`, `1e3`) through `float` so integer fields reject it, and enforce a small nesting-depth limit in `object_start`/`array_start`.

**Reason:** Pachinko has only nine fixed routes, and `http-api.md` plus `0030-record-names-and-put-route.md` require raw undecoded paths, an exact check order (`413` before `Content-Type`, `400` instead of `415`), and empty-body `404`/`405` answers; `mist` exposes all of these directly without fighting `wisp`'s segment decoding and middleware defaults. For JSON, OTP 29's `json:decode/3` already handles every subtle RFC 8259 rule (UTF-8 validation, surrogate pairs, lone surrogates, unescaped control characters, leading zeros, trailing data) while giving callbacks exact raw number binaries and per-key push order. That meets every strictness rule in `http-api.md` with far less code and far lower bug risk than a hand-written Gleam parser.

**What speaks against it:** Using `json:decode/3` requires a small Erlang FFI file that the Gleam compiler cannot type-check internally, and a custom `mist` router means handling HTTP header parsing (`Content-Type`, `Content-Length`) directly.

**Source:** `http-api.md`, `Field encodings`, `Order of checks`, `0030-record-names-and-put-route.md`.

## O14. Does the new research change O1?

> Replaced by O28.

**Ruling:** Amend O1 while keeping A1 (wait, never refuse for fullness), no new CLI flags, ticks strictly first, and `GET /healthz` and `GET /readyz` bypassing both the gate and the board. Split the permit gate in front of the board into two FIFO wait lines with separate in-flight budgets (64 commands in the board's mailbox in total):

- **Lease-action line** (`ack`, `nack`, `renew`, and `release`): **16** kept in-flight permits and its own FIFO wait queue. These four commands do **not** wait in the same line as publishes.
- **General line** (`PUT /records/{*name}`, `POST /records`, `pull`, and `GET /consumers/{consumer_id}/lease`): **48** in-flight permits **and** a **16 MiB** (`16_777_216` bytes) cap on raw request-body bytes in flight (`0` bytes for `GET .../lease`). When `0` general commands are in flight, always admit one general command regardless of its byte size so a valid request above 16 MiB never deadlocks.

Inside the board, drain pending messages in strict order with zero-timeout selective receives: (1) any pending tick; (2) any pending lease action while fewer than **4** lease actions have run in a row since the last general command, or while no general command is waiting; (3) one pending general command (resetting the consecutive lease-action count to `0`), or block until any message arrives. Waiting handlers still hold their own parsed bodies until `--request-timeout-ms`, leave the gate without sending if that timeout expires, and leave connection and header limits to a front proxy.

**Reason:** Refusing commands when the inbox is full (options A2 to A4 in `.scratch/research/state-owner-failure/README.md`) contradicts `docs/reference/http-api.md` ("Error codes": `"No code means full. The service never refuses a publish for capacity, and under load requests wait"`) and `NeverRefusedForCapacity` in `docs/specs/pachinko.allium`, so waiting (A1) must stay. As `.scratch/research/state-owner-failure/README.md` (sections 1, 5, and 7) shows, a count-only cap of 64 lets large `POST /records` batches pile up to 1 GiB of un-cancellable work into the board's mailbox; adding a 16 MiB byte budget with an empty-lane exception bounds mailbox bytes without blocking a single large batch. Keeping 16 entrance permits (B1) lets `ack`, `nack`, `renew`, and `release` bypass waiting publishes, and running them ahead of general commands inside the board (B2) stops them from stalling behind queued batches and expiring live leases, while capping lease actions at 4 in a row prevents starvation from ack bursts or bogus lease traffic. Bounding handler memory before the gate is impossible without adding a pre-read refusal that breaks `docs/reference/http-api.md` ("Order of checks"), so open connections and slow request reads stay the front proxy's job per `docs/explanation/security-model.md`.

**What speaks against it:** Overlapping HTTP commands no longer run in strict arrival order when lease actions jump ahead of publishes or pulls, which can change outcomes such as a `release` racing a `publish`. Waiting HTTP handlers still hold parsed bodies in memory until `--request-timeout-ms`, and `GET /consumers/{consumer_id}/lease` still shares the general line behind publishes.

**Source:** `.scratch/gleam-service/ORACLE.md` (`O1`), `.scratch/research/state-owner-failure/README.md` (sections 1, 4, 5, 6, and 7), `docs/reference/http-api.md` ("Order of checks", "Error codes"), `docs/specs/pachinko.allium` (`NeverRefusedForCapacity`, "Lease expiry"), `docs/decisions/0019-service-runtime-tokio-and-http.md`, `docs/explanation/security-model.md` ("Request-shape limits"), `docs/reference/configuration.md`.

## O15. Lease ids across a board restart inside one running service

**Ruling:** Use option **(b)** together with O5. Keep the 128-bit `last_lease_id` floor (starting at `0` when the service starts) and the startup 64-bit random seed from `docs/decisions/0025-caller-contract.md` **outside** the `[board, gate, ticker]` sub-supervisor, in a single holder owned by the top-level supervisor (such as a one-row ETS table, an `atomics` reference, or a tiny state process). Each restarted board starts empty, loads that floor as its initial `last_lease_id`, and writes every newly generated lease id to the holder before replying to the caller. Pairing this external floor with O5 (PID-only addressing under `rest_for_one`, never by registered name) is the least that guarantees both maintainer rulings: O5 keeps in-flight pre-crash commands off the new board, and the rising `last_lease_id` floor guarantees that any post-restart `ack`, `nack`, `renew`, or `release` naming a pre-restart lease id never matches a new lease and always answers `409` `lease_not_active`.

**Reason:** Option (a) contradicts the maintainer's ruling ("Lease ids keep rising") and `LeaseIdsNeverReused` in `docs/specs/pachinko.allium`: under `docs/decisions/0025-caller-contract.md` (`docs/decisions/0025/lease-id.svg`), the 64 random bits are drawn once at service start, so resetting `last_lease_id` to `0` on an in-process restart within the same millisecond reproduces the exact same UUID version 7 lease id. Even drawing fresh random bits on restart would produce a lower id about half the time in the same millisecond (or whenever the earlier board stepped its timestamp ahead under burst). Because the new board starts empty and grants only ids strictly above every earlier id from that OS process, a late `ack`, `nack`, `renew`, or `release` from before the restart can never settle a new lease (avoiding the RabbitMQ late-ack fault in `.scratch/research/state-owner-failure/README.md`, sections 1, 3, and 7). Giving the pure board constructor an initial `last_lease_id` floor keeps `StartLeaseFacility` at `0` on initial service start while creating the seam a future write-ahead log will use on recovery (`docs/specs/pachinko.allium`, "Start").

**What speaks against it:** Every lease grant updates a small top-level-owned holder outside the board process. This guarantees rising ids only across in-process board restarts; strict monotonicity across full OS process restarts still waits for durable storage (`docs/decisions/0025-caller-contract.md`).

**Source:** `docs/specs/pachinko.allium` (`LeaseFacility`, "Start", `PullClaimsFrontPocket`, `LeaseIdsNeverReused`, `ActionsNameTheirLease`), `docs/decisions/0025-caller-contract.md`, `docs/decisions/0025/lease-id.svg`, `.scratch/gleam-service/ORACLE.md` (`O5`), `.scratch/research/state-owner-failure/README.md` (sections 1, 3, and 7), maintainer rulings on lease ids and board failure.

## O16. The clock across a board restart

**Ruling:** Already settled in substance by `docs/decisions/0026-clock-model.md` ("Decision": `"We will build the service's clock by reading the wall clock once at start and adding monotonic elapsed time"`) and `.scratch/gleam-service/ORACLE.md` (`O8`): a restarted board **keeps the single `{anchor_wall_ms, anchor_mono}` anchor captured once when the OS service started**, and never reads `os:system_time` again. Pass that immutable anchor from the top-level supervisor into every board incarnation; each restarted board starts its own `board.latest` unset (`None`, matching `StartDeployment` in `docs/specs/pachinko.allium`) and computes every reading from the shared service-start anchor plus monotonic elapsed time.

**Reason:** Reading the wall clock again on a board restart could jump backward after an NTP or operator clock step, causing the new board to stamp `granted_at`, `expires_at`, or `shed_at` earlier than timestamps the service already returned, or even fail the negative-epoch startup check in `docs/reference/configuration.md`. A backward jump would also force `new_lease_id` (which must stay above O15's external `last_lease_id`) to step UUID version 7 timestamps ahead of `granted_at`. Because `erlang:monotonic_time()` never decreases inside one running BEAM process in `multi_time_warp` mode, keeping the service-start anchor guarantees every clock reading on the restarted board is at or after every reading on the crashed board with no extra cross-restart state.

**What speaks against it:** If the host clock was wrong at service start or paused during host suspend, an in-process board restart will not pick up corrected calendar time until the OS process itself restarts (`docs/decisions/0026-clock-model.md`).

**Source:** `docs/decisions/0026-clock-model.md` ("Decision", "Consequences"), `docs/decisions/0026/clock.svg`, `docs/specs/pachinko.allium` ("Start", "Clock", `TimeNeverDecreases`), `.scratch/gleam-service/ORACLE.md` (`O8`), `docs/reference/configuration.md`, maintainer ruling on clocks.

## O17. A pull whose client has gone

**Ruling:** `docs/reference/http-api.md` ("Timeout and lost pull replies") settles the target behaviour: `"The service skips a pull whose client disconnects before the queue reaches it, granting no lease."` Build **(a)** first: attach a per-request cancel signal to every pull (such as a monitored per-request waiter process, or a per-request `atomics` cancel flag combined with `erlang:is_process_alive(HandlerPid)`) that the handler trips on disconnect or `408` timeout, leave the gate without sending if still waiting there, and make the board check that signal just before applying a pull, skipping the pull (granting no lease and still releasing its gate permit) if the caller has gone. Prove in a test whether `mist` lets a waiting handler notice a closed client socket without replacing `mist` or relying on unsupported internals. **Only if** that test proves (a) impossible with `mist` without replacing it is **(b)** acceptable for the first version—and then only if the gate-cancel and board-skip check still run for timed-out (`408`) and dead handlers, the `mist` finding is recorded, and "skipping a pull on mid-wait client disconnect before timeout" is explicitly listed as **not covered** for the maintainer.

**Reason:** `docs/specs/pachinko.allium` does not model TCP disconnects, so a transport gap does not break the board specification, but `docs/reference/http-api.md` ("Timeout and lost pull replies") explicitly promises disconnect skipping so disconnected consumers do not lock pockets under orphaned leases for `--lease-ttl-ms`. Checking only `erlang:is_process_alive(HandlerPid)` is not enough because an HTTP/1.1 keep-alive handler stays alive after answering `408`; a per-request cancel signal or waiter process handles disconnects, timeouts, and crashes in one way. Because `.scratch/gleam-service/ORACLE.md` requires proving library behaviour rather than assuming it, the team must test `mist` before accepting a gap. If `mist` hides passive sockets with no supported disconnect hook, replacing `mist` would overturn O13 and the agreed stack, so recording an explicit "not covered" gap while keeping timeout and crash skipping is the smallest honest fallback for version one.

**What speaks against it:** If `mist` blocks (a) and the team falls back to (b), a client that disconnects before `--request-timeout-ms` while its pull is already queued can still receive an orphaned lease that holds its pocket until `--lease-ttl-ms` expires. Even under (a), a narrow race remains if the client disconnects after the board's liveness check while the pull is being applied, which `docs/reference/http-api.md` already accepts.

**Source:** `docs/reference/http-api.md` ("Timeout and lost pull replies"), `docs/specs/pachinko.allium` (`Consuming`), `.scratch/gleam-service/ORACLE.md` (preamble, `O1`, `O9`, `O13`).

## O18. Commands whose handler has timed out (408)

**Ruling:** `docs/reference/http-api.md` permits a timed-out command to still apply rather than requiring it: under "Error codes", `"Refusals at checks 1 to 8 change nothing; 408 leaves it unknown"` and ``"`request_timeout` | `408` | Handler passed `--request-timeout-ms`; command may still apply"``; under "Timeout and lost pull replies", `"A 408 does not show whether the command applied."` Any command whose handler hits `--request-timeout-ms` while waiting in the gate leaves the gate without being sent to the board (O1). Once a command is already waiting in the board's mailbox, behaviour **differs between `pull` and the other commands**:

- **`pull`:** the board **must skip** a pull whose handler has already timed out (`408`) before the board reaches it (using the same per-request cancel check as O17), granting no lease and releasing its gate permit. If the board already applied the pull before that check, the lease stands and `GET /consumers/{consumer_id}/lease` recovers it (`docs/reference/http-api.md`, "Timeout and lost pull replies": `"If a pull applies and its reply is lost, its records stay held and the next pull does not hand them out again."`).
- **All other commands (`PUT /records/{*name}`, `POST /records`, `ack`, `nack`, `renew`, `release`, and `GET /consumers/{consumer_id}/lease`):** the board **still applies** them once they are in its mailbox, and discards the reply if the handler is no longer waiting.

**Reason:** `docs/reference/http-api.md` ("Error codes", "Timeout and lost pull replies") defines `408` as an unknown outcome where the command may still apply, and never requires applying a timed-out command. Skipping a timed-out `pull` already sitting in the board's mailbox avoids granting an orphaned lease whose batch reply nobody can receive, while reusing the exact cancellation check needed for O17. Letting already-admitted `publish`, `ack`, `nack`, `renew`, and `release` commands finish keeps the board loop simple, preserves safe publish retries (`stale` or `equal_rank`), and lets in-flight lease progress commit instead of risking avoidable lease expiry. Because O14 caps the board's mailbox at 64 commands and 16 MiB on the general lane, applying already-admitted non-pull commands cannot accumulate unbounded stale work.

**What speaks against it:** A timed-out `publish`, `ack`, `nack`, `renew`, or `release` that already entered the board's mailbox still uses board CPU even though the caller received `408` and may retry. Checking cancellation only on `pull` means a timed-out `GET /consumers/{consumer_id}/lease` already in the mailbox still builds a reply that is then discarded, though it changes no state.

**Source:** `docs/reference/http-api.md` ("Error codes", "Timeout and lost pull replies"), `.scratch/gleam-service/ORACLE.md` (`O1`), `.scratch/research/state-owner-failure/README.md` (section 6).

## O19. `simplifile` dependency

**Ruling:** Omit `simplifile` from `gleam/gleam.toml` in both `[dependencies]` and `[dev-dependencies]`. Add it only if a later ticket proves a real file-I/O need and obtains a new ruling.

**Reason:** `docs/reference/configuration.md` ("Service flags") states that `pachinko serve` reads no file, and no ticket in GS01–GS08 builds a write-ahead log or requires Gleam file I/O. Leaving an unused package out matches `docs/decisions/0007-dependency-policy.md`, which requires every dependency to earn its place, and keeps `gleam/manifest.toml` minimal.

**What speaks against it:** If GS08 later wants Gleam helpers to read test fixtures from disk, it will need a fresh ruling and a manifest update.

**Source:** `docs/reference/configuration.md` ("Service flags"), `docs/decisions/0007-dependency-policy.md`, `.scratch/gleam-service/README.md`, `.scratch/gleam-service/GS01.md`.

## O20. Gleam hooks in `.pre-commit-config.yaml`

**Ruling:** Add `gleam-fmt-check` (on `^gleam/(src|test)/.*\.gleam$`) and `gleam-manifest-check` (on `^gleam/(gleam|manifest)\.toml$`) as local hooks in `.pre-commit-config.yaml` calling `just`. Keep all five Gleam gates in `pyproject.toml` `recipes`. Per `docs/decisions/0042-plain-ci-jobs.md` ("Decision": `"A gate that just lint already runs as a hook has no step of its own"`), omit those two steps from the `gleam` CI job and run `gleam-build`, `gleam-lint`, `gleam-test`, and `check-clean` there.

**Reason:** Every fast style and manifest gate (`fmt-check`, `dependency-policy`, `py-lint`, `py-typecheck`) runs as a pre-commit hook, while slow builds stay out. Because `.github/actions/setup/action.yml` installs the default pixi environment in `lint`, both hooks work there with no extra setup, obeying decision 0042 without duplicate CI runs.

**What speaks against it:** Gleam formatting and manifest errors report under `lint` rather than under `gleam`.

**Source:** `docs/decisions/0042-plain-ci-jobs.md`, `.pre-commit-config.yaml`, `.github/workflows/ci.yml`, `.github/actions/setup/action.yml`.

## O21. `Content-Type` on `GET /healthz` and JSON replies

**Ruling:** `GET /healthz` must return exact `content-type: text/plain; charset=utf-8` with body `ok`. Every JSON reply (all `200` JSON replies and all JSON error bodies) must return exact `content-type: application/json` with no `charset` parameter. Empty-body responses (`204`, router `404`, router `405`) must omit `content-type`.

**Reason:** `docs/reference/http-api.md` ("Routes", "Error codes") leaves exact header parameters open. RFC 9110 and RFC 6657 recommend explicit `charset=utf-8` on `text/plain` to avoid legacy encoding ambiguity, whereas RFC 8259 fixes `application/json` as UTF-8 with no `charset` parameter. Exact values give GS01, GS03, and GS06 one testable standard.

**What speaks against it:** Clients that expect bare `text/plain` or `application/json; charset=utf-8` will see the opposite form.

**Source:** `docs/reference/http-api.md` ("Routes", "Error codes"), `.scratch/gleam-service/GS01.md`.

## O22. Integer bounds in the pocket

**Ruling:** Settled by `crates/pocket/specs/pocket.allium` ("Rules", lines 139–142: `"What accepts wider integers refuses them before the call, a rank first and then a number"`). Because Gleam `Int` is wider than 64 bits, add `RankOutOfRange` to `pachinko/pocket`'s `Refusal` and reject values outside `[-2^63, 2^63 - 1]` first: `rank` (`RankOutOfRange`), then `next_number` or `Move(position)` (`NumberOutOfRange`), then `next_number == 2^63 - 1` on `create` or idle/parked `publish` (`NumberOutOfRange`), then `EqualRank`. Do not reject `pull`'s `limit`.

**Reason:** Checking only `== 2^63 - 1` would accept `2^63`, and unchecked ranks break `RecordRankInRange`. Guarding `pachinko/pocket` keeps it sound for any caller while GS04 still checks `valid_rank` first.

**What speaks against it:** Adds `RankOutOfRange`, which the board never triggers.

**Source:** `crates/pocket/specs/pocket.allium` ("Rules", "Publish"), `crates/record-queue/specs/record-queue.allium`, `docs/specs/pachinko.allium` (`PocketWork`).

## O23. Request `Content-Type` at check 2

**Ruling:** Require exactly one `Content-Type` header. After trimming space and tab around `;`, accept only `application/json` (ASCII case-insensitive) with either no parameters or one `charset` parameter (ASCII case-insensitive) whose value is `utf-8` or `"utf-8"` (ASCII case-insensitive). Refuse missing or duplicate headers, other media types, non-UTF-8 charsets, extra or malformed parameters, and trailing `;` with `400` `bad_request`.

**Reason:** RFC 9110 makes media types and parameter names case-insensitive, and common HTTP clients send `; charset=utf-8`. RFC 8259 mandates UTF-8 and defines no other parameters for `application/json`, so rejecting other charsets or parameters avoids silent misdecoding and fits `docs/reference/http-api.md`'s strictness.

**What speaks against it:** A client adding an extra harmless parameter gets `400` `bad_request`.

**Source:** `docs/reference/http-api.md` ("Order of checks"), `.scratch/gleam-service/GS03.md`.

## O24. Non-RFC-9562 variant bits in `lease_id`

**Ruling:** At check 4, validate only the 36-character hyphenated lower-case hex form (`8-4-4-4-12` using `[0-9a-f]` and `-`); refuse other text with `400` `bad_request`. Let any valid 36-character lower-case UUID with non-`10xx` variant bits (including Nil and Max UUIDs) or a version other than `7` reach check 8 and answer `409` `lease_not_active`.

**Reason:** `docs/reference/http-api.md` ("Field encodings") separates text form (`400`) from unissued UUIDs (`409` `lease_not_active`). RFC 9562's text grammar permits any 128-bit UUID, and version bits are defined only for variant `10xx`. Because Pachinko issues only UUIDv7 with variant `10xx`, no other 128-bit UUID is ever active.

**What speaks against it:** A corrupted version-7 UUID with wrong variant bits gets `409` instead of `400`.

**Source:** `docs/reference/http-api.md` ("Field encodings"), `docs/decisions/0025-caller-contract.md`, `docs/specs/pachinko.allium`.

## O25. CLI integer overflow bound on the BEAM

**Ruling:** Bound all 11 numeric `serve` flags to signed 64-bit `[-2^63, 2^63 - 1]` and `--listen`'s port to `0..=65535`. Reject values outside those ranges as overflow with `pachinko: usage:` naming the flag and exit `1`. Parsed values below minimum produce `pachinko: invalid configuration:` for the five specification flags and `pachinko: usage:` for the six service flags.

**Reason:** `docs/reference/configuration.md` routes negative specification values to `pachinko: invalid configuration:`, which already requires a signed domain. One signed 64-bit bound across all 11 flags matches `rank` and `limit` and avoids split signed/unsigned overflow rules.

**What speaks against it:** Service limits between `2^63` and `2^64 - 1` fail as overflow, though no real limit approaches `2^63 - 1`.

**Source:** `docs/reference/configuration.md` ("Service flags"), `docs/specs/pachinko.allium`, `.scratch/gleam-service/GS03.md`.

## O26. CLI syntax, subcommands, help, and precedence

**Ruling:** Accept `--flag value` (consuming the next token even starting with `-`, so `-1` parses) and `--flag=value` (rejecting `--flag=`). `--help`/`-h` at top level or on `serve` prints usage to stdout and exits `0`; missing/unknown subcommands or extra positionals print `pachinko: usage:` to stderr and exit `1`. Run three phases (last repeated flag wins): (1) syntax, parse, overflow (`pachinko: usage:`); (2) service limits and `--max-body-bytes` formula (`pachinko: usage:`); (3) `ConfigBound` checks (`pachinko: invalid configuration:`, specification order). `pachinko: usage:` takes precedence.

**Reason:** Supporting both flag forms and `--help` follows CLI practice while keeping negative spec values parseable. Validating CLI and service limits before `RefuseStartInvalidConfig` matches `docs/decisions/0025-caller-contract.md`'s layer split.

**What speaks against it:** `--lease-ttl-ms --sweep-ms` reports a bad value instead of a missing value.

**Source:** `docs/reference/configuration.md`, `docs/specs/pachinko.allium`, `docs/decisions/0025-caller-contract.md`.

## O27. Strict base64 at check 5

**Ruling:** Reject both non-zero trailing pad bits (such as `"AB=="` or `"AAB="`) and all whitespace (leading, trailing, or embedded) with `400` `bad_request`. Accept only canonical RFC 4648 §4 standard base64 with required `=` padding: empty string or a multiple of 4 characters in `[A-Za-z0-9+/]`, up to two trailing `=`, and zero unused pad bits.

**Reason:** RFC 4648 §3.3 forbids non-alphabet characters including whitespace, and §3.5 supports rejecting non-zero pad bits for canonical encoding. Requiring one canonical encoding per byte sequence fits `docs/reference/http-api.md`'s strict wire rules (no `-0`, no uppercase UUIDs).

**What speaks against it:** Lenient clients that wrap lines with `\n` or emit dirty pad bits get `400` `bad_request`.

**Source:** `docs/reference/http-api.md` ("Field encodings"), `.scratch/gleam-service/GS03.md`.

## O28. O14 reconsidered

**Ruling:** Adopt the adviser's simpler design; **this ruling replaces O1 and O14**. Keep no capacity refusals (`NeverRefusedForCapacity`), no new CLI flags, ticks strictly before commands, and `GET /healthz` and `GET /readyz` bypassing both the gate and the board. Build the inbox as follows:

- **One FIFO gate, one command in flight:** Place a single `gate` process in front of `board` holding one FIFO queue and allowing at most **1** command in flight in `board` at a time. Because at most one valid request body is ever in flight, keep no byte budget and no empty-lane exception.
- **Single-place timeout and cancel settlement:** A handler reads `{board_pid, gate_pid}` once (O5), monitors both, and submits its command to `gate` with its monotonic `--request-timeout-ms` deadline and (for `pull`) its per-request cancel flag (O17). When `board` is idle, `gate` pops the front waiter; if that waiter is dead, cancelled, or past its deadline, `gate` drops it (replying `TimedOut` if still waiting) and never sends it to `board`. Otherwise `gate` marks the command in flight, notifies the handler of dispatch, sends the command to `board`, and waits for `board` to finish before dispatching the next waiter.
- **Pre- vs post-dispatch crash (O5):** `DOWN` before the dispatch notice answers `503` `not_ready` `"restarting"`. `DOWN` after the dispatch notice answers `503` `not_ready` `"board failed before replying; outcome unknown"` and logs `error`.
- **Ticks first:** `ticker` sends ticks directly to `board` (bypassing `gate`). Before reading each command, `board` checks for a pending tick with a zero-timeout selective receive.
- **In-flight cancel (O17, O18):** Just before applying a `pull`, `board` still checks its cancel flag and skips it (granting no lease) if the caller timed out, disconnected, or died; an already-dispatched non-pull command still finishes.

**Deferred, and what measurement brings each back:**

- **Pipelining (`N > 1` commands in flight) plus a mailbox byte budget with empty-lane exception:** bring back only if `just gleam-load` or T110 shows the per-command `gate`-to-`board` hand-over itself limits single-owner throughput; pair any `N > 1` cap with a byte cap so large batches cannot pile up.
- **Separate lease-action lane (reserved permits) and board priority with a consecutive-action cap (rule of four):** bring back only if load trials or T110 show publish bursts delaying `ack`, `nack`, `renew`, or `release` enough to cause avoidable lease lapses.

**Reason:** No promise in `docs/specs/pachinko.allium`, `docs/reference/http-api.md`, or `docs/decisions/0019-service-runtime-tokio-and-http.md` requires two lanes, 16/48 permits, a 16 MiB byte cap, or a 4-in-a-row rule; those numbers are unmeasured guesses. One command in flight keeps every real promise—no capacity refusal, tick priority (`board`'s mailbox holds at most one command and one tick, so selective receive is $O(1)$ and ticks wait at most one command), responsive probes, and clean timeout/disconnect cancellation—while cutting out a large state machine and its tests. Because the service is pure in-memory Gleam with no users yet, there is no I/O inside `board` to pipeline, and because admission lives entirely behind GS05's internal `gate` and `board_owner` modules, adding measured pipelining or priority later changes no specification, wire rule, or pure board code.

**What speaks against it:** One `gate`-to-`board` hand-over per command adds a small local message round-trip under load, and an `ack`, `nack`, `renew`, or `release` waits in the same FIFO line behind queued publishes, which can risk a lapse if a lease is already near expiry.

**Source:** `docs/specs/pachinko.allium` (`NeverRefusedForCapacity`, `Publishing`, `Lease expiry`), `docs/reference/http-api.md` (`Error codes`, `Readiness`, `Timeout and lost pull replies`), `docs/reference/configuration.md`, `docs/decisions/0019-service-runtime-tokio-and-http.md`, `.scratch/research/state-owner-failure/README.md` (sections 6 and 7), `.scratch/gleam-service/ORACLE.md` (`O1`, `O5`, `O14`, `O17`, `O18`).

## O29. Lease-id generator failure at the pure board boundary (GS04 Q1)

**Ruling:** Return a dedicated defect error variant from `board.apply` (separate from `Refusal`) and leave `Board` unchanged (`board.latest`, pockets, leases, and `last_lease_id` untouched). Do not panic.

**Reason:** `docs/decisions/0025-caller-contract.md` calls a broken lease-id source "a defect rather than a refusal", `docs/reference/http-api.md` (`Error codes`) says it is not a refusal, and `docs/reference/testing.md` (`Lease ids`) requires a failing source to make the claim fail and change nothing. A typed defect keeps `board.apply` pure, directly testable, and lets GS05 stop cleanly without restarting (O32).

**What speaks against it:** Every caller of `board.apply` must handle a defect variant only `Pull` produces.

**Source:** `docs/decisions/0025-caller-contract.md`, `docs/reference/http-api.md` (`Error codes`), `docs/reference/testing.md` (`Lease ids`).

## O30. Invalid row input on `PublishBatch` (GS04 Q2)

**Ruling:** Accept raw `(String, String, Int, Payload)` rows on `PublishBatch`. Check `valid_rank` across all rows, then `valid_record_name` across all rows, before applying any row; if any row fails, refuse the whole batch leaving `Board` and `board.latest` unchanged.

**Reason:** `docs/specs/pachinko.allium` (`RefusePublishRankOutOfRange`, `RefusePublishInvalidRecordName`, `PocketWork.PerPocketNamesAndRanks`) makes the board own both checks. Enforcing them inside `board.apply` keeps the pure board sound for tests and non-HTTP callers, matching `docs/reference/testing.md` (`Wire`: "One bad rank or record name refuses the whole batch") and `docs/reference/http-api.md` (`Order of checks`).

**What speaks against it:** Valid HTTP batches check ranks and names twice.

**Source:** `docs/specs/pachinko.allium`, `docs/reference/http-api.md` (`Order of checks`), `docs/reference/testing.md` (`Wire`).

## O31. Lapsed-lease item shape in `TickReport` (GS04 Q3)

**Ruling:** Settled by `docs/specs/pachinko.allium` (`TickReportsLeasesAndCounts`: "A tick reports the leases it lapsed, in the order it lapsed them, the number of Discards it removed and the number of DeadLetters it removed, and nothing else"). Each item in the lapsed-leases list carries only `LeaseId`.

**Reason:** Adding `pocket_key`, `consumer_id`, or `PocketFate` reports state the specification explicitly excludes and no logging rule requires. Tests verify pocket fate and shed entries through `inspect.gleam`.

**What speaks against it:** Future tick logs naming parked pockets would need an extra field or inspection read.

**Source:** `docs/specs/pachinko.allium` (`Clock`, `TickReportsLeasesAndCounts`), `docs/explanation/tick-order.md`.

## O32. Fatal lease-id source failure on `pull` (GS05 Q1 and GS06 Q5)

**Ruling:** Settled by `docs/reference/http-api.md` (`Error codes`: "A failed lease-id source is not a refusal: the service stops at the first pull that needs a new id, and that pull gets no reply"). On a lease-id defect from `board.apply` (O29), leave state unchanged, flip readiness to `Stopping` bypassing `board_sup` restarts, log `error`, close that `pull`'s socket with no HTTP reply (never `503`), stop the service, and exit `1`.

**Reason:** Restarting `board` (O6) or answering `503` (O5) contradicts `http-api.md` and cannot fix a 48-bit timestamp overflow.

**What speaks against it:** Closing one socket without replying inside `mist` needs an explicit socket close or handler abort.

**Source:** `docs/reference/http-api.md` (`Error codes`), `docs/decisions/0025-caller-contract.md`, `.scratch/gleam-service/ORACLE.md` (`O5`, `O6`).

## O33. Enforcing `multi_time_warp` at runtime (GS05 Q2)

**Ruling:** Yes. `effects.gleam`'s real clock constructor must check `erlang:system_info(time_warp_mode) == multi_time_warp` and refuse startup (`pachinko:` plus cause on stderr, exit `1`) in any other mode. GS07's launcher passes `+C multi_time_warp` at VM boot.

**Reason:** BEAM time-warp mode is fixed at boot and cannot change at runtime. Checking it in `effects.gleam` enforces `.scratch/gleam-service/ORACLE.md` (`O8`, `Corrections`) and `docs/decisions/0026-clock-model.md`, preventing silent monotonic skew under `no_time_warp`. Injected fake clocks bypass this check.

**What speaks against it:** Manual BEAM starts outside GS07's launcher must pass `+C multi_time_warp` if their OTP default differs.

**Source:** `.scratch/gleam-service/ORACLE.md` (`O8`, `Corrections`), `docs/decisions/0026-clock-model.md`, `docs/reference/configuration.md`.

## O34. `gate`-only crash under `rest_for_one` (GS05 Q3)

**Ruling:** Keep `rest_for_one` over `[board, gate, ticker]` (O5) so a `gate`-only crash restarts `[gate, ticker]` and leaves `board` alive.

**Reason:** Keeping `board` alive preserves in-memory pockets, leases, and remembered ranks instead of wiping the queue for a gate fault. Under O28, at most one already-dispatched command drains in `board` while old completion notices to the dead `gate` PID are discarded; `board` still serializes it ahead of the new `gate`'s first command. Pre-crash waiters monitor the dead `gate` PID and get `503` `"restarting"`.

**What speaks against it:** One draining command briefly overlaps the new `gate`'s first slot.

**Source:** `.scratch/gleam-service/ORACLE.md` (`O5`, `O28`).

## O35. Error log text for O5 and O6 (GS05 Q4)

**Ruling:** No exact wording or structured schema is required. Log both events at `error` level through GS01's `logging` package with a plain-language message naming the event (post-dispatch board failure, or board restart limit exhausted) and the Erlang exit reason, omitting payloads and `trace_context` (O40).

**Reason:** Neither `docs/reference/configuration.md`, `docs/reference/http-api.md`, nor O5/O6 sets log wording or structured fields; `"board failed before replying; outcome unknown"` belongs to the HTTP error body.

**What speaks against it:** Log parsers cannot rely on fixed machine-readable field names without a later logging decision.

**Source:** `docs/reference/configuration.md` (`Service flags`), `docs/reference/http-api.md`, `.scratch/gleam-service/ORACLE.md` (`O5`, `O6`).

## O36. `HEAD` on `GET` routes and `Allow` on `405` (GS06 Q1)

**Ruling:** Answer `405` with an empty body (no `content-type`, O21) for `HEAD` on every route. Include an RFC 9110 `allow` header on every `405` naming the route's allowed method (`GET`, `POST`, or `PUT`).

**Reason:** `docs/reference/http-api.md` (`Routes`) defines only `GET`, `POST`, and `PUT`; mirroring `GET` on `/consumers/{consumer_id}/lease` adds undocumented board-read and `content-length` work. Sending `allow` on `405` obeys HTTP/1.1's MUST rule (RFC 9110 §15.5.6) at minimal cost while keeping the body empty.

**What speaks against it:** Health probes sending `HEAD /healthz` or `HEAD /readyz` get `405`.

**Source:** `docs/reference/http-api.md` (`Routes`, `Error codes`), `.scratch/gleam-service/ORACLE.md` (`O21`).

## O37. Empty `{lease_id}` path segment (`/leases//ack`) (GS06 Q2)

**Ruling:** Match `POST /leases/{lease_id}/{action}` by splitting the raw path on literal `/` into `["", "leases", raw_id, action]` for `ack`, `nack`, `renew`, and `release`. Thus `/leases//ack` (and siblings) matches the route with `raw_id = ""` and answers `400` `bad_request` at check 4 (after readiness and checks 1 and 2).

**Reason:** This matches O2 (`/consumers//pull`), `PUT /records/` (`400` after checks 1 and 2 in `docs/reference/http-api.md`), and `Order of checks` (check 4 owns `lease_id` form), keeping routing uniform.

**What speaks against it:** Oversized or bad-JSON bodies on `/leases//ack` fail at check 1 or 2 first, and proxies may collapse `//`.

**Source:** `docs/reference/http-api.md` (`Names in the PUT path`, `Order of checks`), `.scratch/gleam-service/ORACLE.md` (`O2`).

## O38. Slow request body under `--request-timeout-ms` (GS06 Q3)

**Ruling:** Start the `--request-timeout-ms` deadline at handler entry (once headers arrive). If reading the request body exceeds that deadline, stop reading, answer `408` `request_timeout`, and close the connection. If `mist` cannot interrupt a stalled single chunk read, enforce the deadline between chunks and record that limit as not covered.

**Reason:** `docs/reference/configuration.md` (`Service flags`) defines `--request-timeout-ms` as "Handler run time before 408", and `docs/explanation/security-model.md` (`Request-shape limits`) leaves only silent connections and slow request heads uncapped.

**What speaks against it:** Slow uploads time out during check 1 and lose keep-alive.

**Source:** `docs/reference/configuration.md` (`Service flags`), `docs/reference/http-api.md` (`Error codes`), `docs/explanation/security-model.md` (`Request-shape limits`).

## O39. Duplicate `Content-Type` headers (GS06 Q4)

**Ruling:** Already settled by `.scratch/gleam-service/ORACLE.md` (`O23`: "Require exactly one `Content-Type` header. ... Refuse missing or duplicate headers ... with `400` `bad_request`"). Two `Content-Type` headers — even both `application/json` — must fail check 2 with `400` `bad_request`.

**Reason:** `O23` explicitly settled duplicate `Content-Type` headers. GS06 must pass `mist`'s raw header list to GS03 without collapsing duplicates.

**What speaks against it:** Clients or proxies that accidentally emit duplicate `Content-Type` headers receive `400`.

**Source:** `.scratch/gleam-service/ORACLE.md` (`O23`), `docs/reference/http-api.md` (`Order of checks`).

## O40. Payloads, `trace_context`, and `consumer_id` in logs (GS07 Q1)

**Ruling:** Never log payloads or `trace_context` at any level. `lease_id`, `consumer_id`, `pocket_key`, and `record_key` may appear in `debug`/`trace` request logs and `warn`/`error` diagnostics, provided `consumer_id`, `pocket_key`, and `record_key` are truncated (at most 128 UTF-8 bytes) and control characters (including CR/LF) are escaped. Log only lifecycle events at `info`.

**Reason:** `docs/explanation/security-model.md` marks payloads and `trace_context` as untrusted caller claims that can hold sensitive or 1 MiB data. `docs/decisions/0025-caller-contract.md` states lease ids are not secrets. Escaping and bounding identifiers prevents log injection and stderr bloat.

**What speaks against it:** Truncated identifiers omit long key suffixes in debug logs.

**Source:** `docs/explanation/security-model.md`, `docs/decisions/0025-caller-contract.md`, `docs/reference/configuration.md` (`Service flags`).

## O41. Second `SIGTERM` or `SIGINT` during shutdown (GS07 Q2)

**Ruling:** Ignore any further `SIGTERM` or `SIGINT` once shutdown has started, and finish both shutdown windows normally (exit `0` if internal tasks stop cleanly, else `1`, per O4).

**Reason:** Neither `docs/reference/http-api.md` (`Shutdown`) nor `docs/reference/http-api/shutdown.svg` defines a fast-abort signal path. Ignoring repeats makes shutdown idempotent under shell or process-group delivery and prevents a duplicate `SIGTERM` from causing a false exit `1`; `SIGKILL` remains available for immediate termination.

**What speaks against it:** Pressing `Ctrl-C` twice in a terminal still waits out `--shutdown-grace-ms` when a request stays open.

**Source:** `docs/reference/http-api.md` (`Shutdown`), `docs/reference/http-api/shutdown.svg`, `.scratch/gleam-service/ORACLE.md` (`O4`).

## O42. When `listening on <address>` prints (GS07 Q3)

**Ruling:** Settled by `docs/reference/configuration.md` (`Service flags`: "`serve` prints `listening on <address>` to standard output once bound") and `docs/reference/http-api.md` (`Readiness`: `starting` is "port bound, queue not accepting commands"). Print and flush `listening on <address>` immediately on bind, even while `/readyz` still answers `503` `"starting"`.

**Reason:** Printing on bind matches `configuration.md` literally, keeps `starting` observable on port `0` (and useful when a future WAL adds recovery time), and separates address discovery from `/readyz` readiness.

**What speaks against it:** Callers sending queue requests on seeing `listening on` without polling `/readyz` can hit `503` `"starting"`.

**Source:** `docs/reference/configuration.md` (`Service flags`), `docs/reference/http-api.md` (`Readiness`), `.scratch/gleam-service/ORACLE.md` (`O3`).

## O43. Log line format and `trace` level (GS07 Q4)

**Ruling:** Write plain-text, single-line logs to standard error (not JSON lines) through GS01's `logging` package and OTP's logger. Accept `--log-level trace` above `debug`; log each completed tick's summary (lapsed count, decayed discard count, decayed dead-letter count) at `trace`, never logging payloads or `trace_context` (O40).

**Reason:** `docs/reference/configuration.md` specifies no JSON log format, and GS01's `logging` package already emits plain text. Logging tick summaries at `trace` gives low-level visibility and lets GS07 test `trace` separately from `debug`.

**What speaks against it:** Log collectors must parse plain text until a later decision adds structured JSON logs.

**Source:** `docs/reference/configuration.md` (`Service flags`), `.scratch/gleam-service/GS01.md`.

## O44. Black-box suite runner and gate (GS08 Q1)

**Ruling:** Write the black-box HTTP suite in Python stdlib `unittest` under `gleam/blackbox/` and run it through a separate `just gleam-blackbox` gate recipe (`[group('gate')]`), added to `Justfile`, `pyproject.toml` `recipes`, the `gleam` job in `.github/workflows/ci.yml`, and `docs/reference/quality-gates.md`.

**Reason:** Spawning OS processes with split stdout/stderr, POSIX signals, and raw broken HTTP/1.1 sockets is clean and reliable in pinned Python 3.14 stdlib with zero new dependencies, while testing the real BEAM service from outside. A separate gate keeps `just gleam-test` fast and names failures in CI (`docs/decisions/0042-plain-ci-jobs.md`).

**What speaks against it:** Splits Gleam tests across Gleam (`gleeunit`) and Python (`unittest`) and adds one gate recipe.

**Source:** `pyproject.toml`, `.github/workflows/ci.yml`, `docs/decisions/0042-plain-ci-jobs.md`, `docs/reference/quality-gates.md`.

## O45. Test-only board crash mechanism (GS08 Q2)

**Ruling:** Run crash-restart black-box tests through a test-only launcher under `gleam/test/` (absent from `gleam/src/`) that boots the unmodified `pachinko/serve` supervision tree and kills the live `board` PID (via `supervisor:which_children`) on a test-only control trigger (such as `SIGUSR1` or a line on stdin). Run all non-restart black-box tests against the unmodified GS07 `serve` launcher.

**Reason:** Loopback Erlang distribution needs `epmd` (port 4369), distribution flags, and host-name resolution, which are fragile in CI and already change VM flags. A test-only launcher avoids `epmd` and keeps `gleam/src/` free of fault injection.

**What speaks against it:** Crash-restart tests wrap startup rather than invoking GS07's exact launcher script.

**Source:** `docs/reference/configuration.md`, `.scratch/gleam-service/ORACLE.md` (`O5`, `O6`, `O7`, `O15`, `O16`).

## O46. Contract `@invariant`s in `gleam/SPEC_COVERAGE.md` (GS08 Q3)

**Ruling:** Include all contract `@invariant`s (`PocketWork.*` and `BoardPromises.NumbersRise`) in `gleam/SPEC_COVERAGE.md` and `scripts/check_gleam_spec_coverage.py` alongside rules, surface `@guarantee`s, and entity/top-level `invariant`s.

**Reason:** `docs/reference/spec-layer-map.md` maps specifications to each other, not to Gleam tests, and its section 3 notes that proof across separate Allium modules rests on tests across `Board` and `Pocket`. Checking contract `@invariant`s follows `docs/decisions/0039-rules-live-in-checks.md` and leaves no unmapped requirement in `docs/specs/pachinko.allium`.

**What speaks against it:** Adds 12 rows whose test links overlap existing GS02 and GS04 rule rows.

**Source:** `docs/specs/pachinko.allium`, `docs/reference/spec-layer-map.md`, `docs/decisions/0039-rules-live-in-checks.md`.

## O47. Checking `just` recipes in `gleam/README.md` (GS08 Q4)

**Ruling:** Add `gleam/README.md` to `is_recipe_doc` in `scripts/check_agents.py` (with a unit test in `tests/scripts/`) and note it in `docs/reference/agent-contract.md`.

**Reason:** `gleam/` mirrors `crates/` (O11), and `gleam/README.md` is the operator start page naming `just` recipes. Checking it enforces `docs/decisions/0039-rules-live-in-checks.md` so recipe commands cannot drift silently, and extends `just check` without weakening anything.

**What speaks against it:** Touches `scripts/check_agents.py` and `docs/reference/agent-contract.md` on the `feature/gleam-service` branch.

**Source:** `scripts/check_agents.py` (`is_recipe_doc`), `docs/reference/agent-contract.md`, `docs/decisions/0039-rules-live-in-checks.md`, `.scratch/gleam-service/ORACLE.md` (`O11`).

## O48. The HTTP server library: replacing `mist` with `cowboy`

**Ruling:** Use option **(b)**; **this ruling replaces O13's choice of `mist`**. Drop `mist` (and its unused transitive packages such as `hpack_erl` and `glisten`) and add `cowboy` `2.23.0`, `ranch` `2.5.0`, and `cowlib` `2.24.0` (built with the small `rebar3` stand-in script with version checks, each documented in `gleam/gleam.toml`). Configure `cowboy` with `protocols => [http]` (HTTP/1.1 only), `num_conns_sups => 1`, `linger_timeout => 200`, our own middleware instead of `cowboy`'s router, and one stream handler.

- **What the Erlang adapter may contain** (thin transport glue only, no routing or domain rules, tested on the wire):
  - Embedded listener lifecycle helpers (see O49): building the `ranch` child spec, reading the bound port (`ranch:get_port/1`), returning exact bind errors (`eaddrinuse` and others) to Gleam, suspending new connections (`ranch:suspend_listener/1`), draining/stopping the listener, and closing a socket without replying for O32.
  - One middleware module that passes the raw method, raw undecoded path (query string separate), raw header pairs as `BitArray` values (never assuming UTF-8), a request-process PID hook so Gleam can monitor client disconnects for O17, and body-reading helpers enforcing check 1 (`body_length` before reading and streamed byte cap on chunked bodies) and `--request-timeout-ms` read deadlines (O38), then writes Gleam's status, headers, and body (adding `connection: close` on early unread-body replies such as `408`, `413`, and `503`).
  - One small stream handler that strips the `server` header from every reply and converts handler crashes (`500`) into `503` `not_ready` JSON as ruled in O51.
- **What must stay in Gleam:** all routing for every route in `docs/reference/http-api.md` (raw path splitting, `404`, `405` with `allow`), readiness handling, check-order orchestration, check 1 policy decisions, checks 2 to 7 decoding and validation, check 8 dispatch to GS05, timeout and pull-cancel coordination, reply and error JSON encoding, request logging, CLI flags, shutdown coordination, and all board and pocket logic.
- **What of O13 stays:** keep our own Gleam routing (never `cowboy`'s router and never `wisp`), and keep OTP's built-in `json:decode/3` behind the small Erlang FFI shim (with GS03's own `-0` and trailing-bytes checks per `Corrections` in `.scratch/gleam-service/ORACLE.md`) alongside Gleam JSON encoding. Rulings O17, O23, O38, and O39 now stand in full with no `mist` fallback.

**Reason:** The wire report proves `mist` 6.0.3 breaks core promises in `docs/reference/http-api.md`, `docs/reference/configuration.md`, and `docs/reference/http-api/shutdown.svg`: it runs an unread body as the next HTTP request, buffers a 1 GiB chunk in memory, answers `500` on `Content-Length: -5`, rewrites `//x/healthz` to `/healthz`, drops duplicate headers, loses `eaddrinuse`, cannot suspend accepting while draining window 1, and cannot observe disconnects without internals. Writing our own HTTP/1.1 server on `gen_tcp` would put request-smuggling, chunk-framing, deadline, and drain bugs on our own plate when a mature BEAM server exists. `cowboy` 2.23.0 passed every tested wire rule without touching its internals, uses the ISC licence with no open OSV.dev advisories as of 2027-01-02, and keeps the service predominantly Gleam as the maintainer allowed. Keeping the adapter strictly to socket lifecycle, raw byte hand-off, and the tiny stream handler preserves Gleam ownership of every route and rule.

**What speaks against it:** `cowboy`, `ranch`, and `cowlib` bring about 40,600 lines of Erlang that Gleam cannot type-check and release roughly monthly, so version pins and the `rebar3` stand-in need upkeep. The Erlang adapter itself must be kept small and covered by real-socket wire tests.

**Source:** `docs/reference/http-api.md` (`Routes`, `Order of checks`, `Error codes`, `Shutdown`), `docs/reference/http-api/shutdown.svg`, `docs/reference/configuration.md` (`Service flags`), `.scratch/gleam-service/ORACLE.md` (`O13`, `O17`, `O23`, `O38`, `O39`, `Corrections`), maintainer ruling on Erlang/Elixir libraries, Opus HTTP server report.

## O49. Ranch's place under `cowboy`

**Ruling:** Embed the listener in our top-level `one_for_one` supervisor (`root_sup`) using `ranch:child_spec/5` (keeping the `ranch` OTP application started for `ranch_server`, not as the listener's parent). Keep `root_sup` supervising `[warden, http_listener, board_sup]` where `board_sup` is `temporary` (`rest_for_one` over `[board, gate, ticker]`, tolerance 3 restarts in 60 seconds per O5 and O6):

- During board restarts 1 to 3, `board_sup` restarts its own children while `http_listener` stays up in `root_sup` (`GET /healthz` answers `200`, `GET /readyz` and queue routes answer `503` `"restarting"` per O3, O6, and O7).
- On planned shutdown (`SIGTERM`/`SIGINT`) or when `board_sup` gives up on its 4th failure in 60 seconds (O6), `warden` flips readiness to `"stopping"` (logging `error` on O6), and the shutdown coordinator calls `ranch:suspend_listener/1` to refuse new connections at once, drains active requests within window 1, stops the embedded `http_listener` child on `root_sup` (via `supervisor:terminate_child` and `supervisor:delete_child`, not `ranch:stop_listener/1`, cleaning up any `ranch_server` listener state), stops `board_sup` in window 2, stops `root_sup`, and exits `0` or `1` per O4 and O6.
- Because the report did not test embedding, GS06/GS07 must **prove first** that an embedded `ranch:child_spec/5` listener supports `ranch:get_port/1`, `ranch:suspend_listener/1`, window-1 connection drain and cut on child termination, `ranch_server` cleanup across repeated test runs, and uninterrupted serving while `board_sup` restarts.

**Reason:** Embedding the listener in `root_sup` gives our service one supervision tree that owns every runtime process, so stopping `root_sup`—whether during normal shutdown, a fatal `warden` crash, or side-by-side port-`0` tests—automatically tears down the socket instead of leaving an orphaned listener inside `ranch_sup`. Because `root_sup` is `one_for_one` and `board_sup` is `temporary`, embedding preserves O3 to O6 in full: transient board crashes never restart `http_listener`, and permanent board failure lets `warden` drain and stop the listener cleanly before exiting `1`. Starting `http_listener` in `root_sup` before `board_sup` also lets `serve` bind and print `listening on <address>` while readiness is `"starting"` (O42). Requiring a `prove first` check ensures we verify embedded teardown and `ranch_server` cleanup before relying on them.

**What speaks against it:** Stopping an embedded listener requires terminating it through our supervisor and verifying `ranch_server` cleanup rather than calling `ranch:stop_listener/1`, and embedding was not run in the report yet.

**Source:** `docs/reference/http-api.md` (`Readiness`, `Shutdown`), `docs/reference/http-api/shutdown.svg`, `.scratch/gleam-service/ORACLE.md` (`O3`, `O4`, `O5`, `O6`, `O7`, `O42`), `.scratch/gleam-service/GS05.md`, `.scratch/gleam-service/GS07.md`, Opus HTTP server report.

## O50. `--listen` and host names

**Ruling:** Yes, GS03 is right. `--listen` must accept only a literal IPv4 address (`a.b.c.d:port`, four decimal octets `0..=255` with no shorthand forms) or a bracketed literal IPv6 address (`[addr]:port`, standard RFC 4291 form without zone identifiers), followed by a colon and a decimal port in `0..=65535` (`0` picks a free port). Refuse host names (including `localhost:8080`), unbracketed IPv6 addresses, and missing or out-of-range ports as a usage error: write `pachinko: usage:` naming `--listen` to standard error, nothing to standard output, and exit `1`.

**Reason:** `docs/reference/configuration.md` (`Service flags`) defines `--listen` as a "Bind address" defaulting to `127.0.0.1:8080` and lists no DNS failure in its start-failures table, matching Rust's `SocketAddr` bind model. Accepting only literal IP addresses avoids ambiguous multi-address DNS results (such as `localhost` resolving to both `127.0.0.1` and `::1`), keeps startup free of network lookups, and keeps GS03's CLI parser completely pure and deterministic. Routing host names to `pachinko: usage:` fits the "bad value" row of `docs/reference/configuration.md`.

**What speaks against it:** An operator who passes `--listen localhost:8080` out of habit gets a usage error and must write `127.0.0.1:8080` or `[::1]:8080` instead.

**Source:** `docs/reference/configuration.md` (`Service flags`), `docs/reference/http-api.md` (`Shutdown`), `docs/decisions/0019-service-runtime-tokio-and-http.md`, `.scratch/gleam-service/GS03.md` (`Checked corrections` #8), `.scratch/gleam-service/ORACLE.md` (`O25`, `O26`).

## O51. Statuses the server library answers itself under `cowboy`

**Ruling:** Separate pre-routing protocol errors from in-handler errors and crashes:

- **May stay empty (no JSON body, no `content-type` per O21, `server` header stripped by the stream handler):** `cowboy`'s own pre-routing HTTP/1.1 protocol replies — `400` (unparsable request line, bad request-target, unparsable header, missing or duplicate `Host`, malformed or conflicting `Content-Length`), `408` (cowboy's idle/request-head timeout before headers complete), `414` (URI too long), `431` (headers too large), `501` (`TRACE`, HTTP/2 preface under `protocols => [http]`, unsupported `Transfer-Encoding`), and `505` (unsupported HTTP version). Keep router `404` and `405` (with `allow`) empty as well (`docs/reference/http-api.md`, O21, O36).
- **Must get our JSON body (`content-type: application/json`, `server` header stripped, `connection: close`):** any handler crash or unexpected `500` (or unexpected `5xx` other than `501` and `505`) from `cowboy` must be rewritten by the stream handler to **`503`** with `{"error": "not_ready", "message": "internal error"}` and logged at `error` level (omitting payloads and `trace_context`, O40). Every error raised after headers arrive and our middleware runs — including check-1 `413` `body_too_large`, slow-body or queue-wait `408` `request_timeout` (O38), checks 2 to 8 refusals, and readiness `503` `not_ready` — continues to return Gleam's JSON error body from `docs/reference/http-api.md`.
- **Exception (O32):** an intentional connection close for a fatal lease-id source failure on `pull` must send no HTTP reply and must not be turned into `503` by the stream handler.

**Reason:** `docs/reference/http-api.md` (`Error codes`) requires `"No route answers 500"` and maps unexpected failures to `503` `not_ready` with an error log, so turning handler crashes from `500` into `503` `not_ready` JSON is mandatory. By contrast, `docs/reference/http-api.md` defines no JSON error codes for `414`, `431`, `501`, or `505`, and ties `bad_request` (`400`) and `request_timeout` (`408`) specifically to route checks 2, 4, 5, and 7 and handler `--request-timeout-ms`, not to broken HTTP/1.1 framing before routing. Leaving all pre-routing protocol rejections empty matches how HTTP/1.1 codec layers (`hyper` under `axum` included) behave, keeps `server: Cowboy` off the wire, and avoids duplicating JSON error encoding in Erlang for protocol parse errors. Leaving `TRACE` as cowboy's empty `501` avoids fighting cowboy's parser while obeying RFC 9110.

**What speaks against it:** A client sending malformed HTTP/1.1 framing (such as `Content-Length: abc` or a missing `Host`) receives an empty `400` rather than a `bad_request` JSON body, and `TRACE` on a known route receives `501` instead of `405`.

**Source:** `docs/reference/http-api.md` (`Error codes`, `Order of checks`), `docs/explanation/security-model.md` (`Request-shape limits`), `.scratch/gleam-service/ORACLE.md` (`O21`, `O32`, `O36`, `O38`, `O40`), Opus HTTP server report.

## O52. A repeated flag

**Ruling:** Change. Parse every flag occurrence in phase 1 (`O26`), refusing bad values or overflow with `pachinko: usage:` (so `--sweep-ms abc --sweep-ms 5` fails). Check phase 2–3 bounds only on the last value (so `--sweep-ms 0 --sweep-ms 5` starts).

**Reason:** Standard CLI parsers validate every flag token as they scan it. Skipping earlier values hides broken scripts and silently swallows flags like `--sweep-ms --bogus --sweep-ms 5`.

**What speaks against it:** Appending an override cannot fix an earlier malformed value.

**Source:** `docs/reference/configuration.md`, `.scratch/gleam-service/ORACLE.md` (`O26`).

## O53. Number text of flags

**Ruling:** Confirm. For the 11 numeric `serve` flags, accept only `-?[0-9]+` (ASCII base-10 digits, no spaces): leading zeros and `-0` (`0`) are accepted, and `+5` fails with `pachinko: usage:`. Keep `--listen` under `O50`.

**Reason:** `docs/reference/configuration.md` leaves flag number syntax open, while `docs/reference/http-api.md`'s no-`-0` rule covers JSON only. Accepting base-10 leading zeros and `-0` matches standard parsers, and refusing `+` keeps syntax strict.

**What speaks against it:** Callers writing `+5` get a usage error.

**Source:** `docs/reference/configuration.md`, `.scratch/gleam-service/ORACLE.md` (`O25`, `O50`).

## O54. `lease_id` in a path is not percent-decoded

**Ruling:** Confirm. Validate raw `{lease_id}` (`O37`) directly as 36-character lower-case hyphenated hex (`O24`) without percent-decoding, so `%2D` or any `%`-escape fails check 4 with `400` `bad_request`.

**Reason:** Every valid `lease_id` character (`[0-9a-f-]`) is RFC 3986 unreserved, so clients never need to encode it. Refusing `%`-escapes keeps one canonical wire form, matching `docs/reference/http-api.md`'s lower-case rule and `O27`.

**What speaks against it:** A client needlessly encoding unreserved characters gets `400`.

**Source:** `docs/reference/http-api.md`, `.scratch/gleam-service/ORACLE.md` (`O24`, `O37`).

## O55. Lease id on counter overflow

**Ruling:** Confirm. When `at_ms <= last_ts` and the 74-bit counter is `2^74 - 1`, step to `last_ts + 1` (defect at `2^48`) and set the counter to `0 || seed_64 || 0:9`.

**Reason:** Stepping enters a new millisecond, so restarting from the seed follows `docs/decisions/0025/lease-id.svg` and keeps random bits in every id. The higher timestamp strictly rises (`LeaseIdsNeverReused`), with `2^73` ids free.

**What speaks against it:** Using the seed leaves less counter space than carrying to `0`.

**Source:** `docs/decisions/0025/lease-id.svg`, `docs/decisions/0025-caller-contract.md`, `docs/specs/pachinko.allium`.

## O56. Messages for JSON read errors

**Ruling:** Confirm. Omitting `records[i]` is fine for duplicate JSON keys, `-0`, and excessive nesting, if each fails check 2 with `400` `bad_request` naming the fault. Keep `records[i]` (from `0`) for per-row schema faults.

**Reason:** `docs/reference/http-api.md` sets the indexing style when check 2 names a row, not wording for parse errors. Under `O13` and `Corrections`, JSON reading rejects them before row decoding starts.

**What speaks against it:** Callers must find the row of a duplicate key or `-0`.

**Source:** `docs/reference/http-api.md`, `.scratch/gleam-service/ORACLE.md` (`O13`, `Corrections`).

## O57. Other defects of the board

**Ruling:** Count `PocketRefused` and `PocketMissing` as board failures (`O5`, `O6`), not `O32`. Crash the board process on either so `board_sup` restarts it (`next_position` resets to `0`, `last_lease_id` stays per `O15`), callers get `503` `not_ready`, and a fourth failure in 60 seconds stops the service. Keep `O32` for `LeaseIdSourceFailed` only.

**Reason:** `docs/reference/http-api.md` ("Error codes") requires a no-reply stop only for a failed lease-id source, which restarting cannot fix (`O15`, `O16`). The other two defects are internal board faults that fit the maintainer's board-failure ruling.

**What speaks against it:** One fault wipes memory instead of halting immediately.

**Source:** `docs/reference/http-api.md`, `docs/specs/pachinko.allium`, `.scratch/gleam-service/ORACLE.md` (`O5`, `O6`, `O15`, `O16`, `O32`), `ai_tmp/review/GS04-1/tree/gleam/src/pachinko/board.gleam`.

## O58. A defect inside a tick

**Ruling:** Confirm. If any lapse in `Tick` meets a defect, drop the whole tick and return `Board` unchanged (`board.latest` included) with `Failed(defect)`. Under `O57`, the service crashes the board, so no next tick runs on it.

**Reason:** A tick can meet only state corruption (`PocketMissing` or `PocketRefused(NotHeld)`), which `LeasedPocketIsHeld` rules out. Calling each lapse one outcome in `docs/specs/pachinko.allium` sets ordering (`TickAppliesInOrder`), not partial recovery. Keeping earlier lapses without later lapses and decays breaks `TickDrains` and the atomic `apply` seam (`O12`).

**What speaks against it:** Pure callers that retry `Tick` hit the defect again, and a future log must save a tick whole.

**Source:** `docs/specs/pachinko.allium`, `.scratch/gleam-service/ORACLE.md` (`O12`, `O29`, `O57`), `ai_tmp/review/GS04-1/tree/gleam/src/pachinko/board.gleam`.

## O59. An invalid lease-id floor at start

**Ruling:** Change. `start_with_last_lease_id` must check config bounds first, then refuse any `last_lease_id` that `lease_id.next` rejects as `LastIdInvalid` (neither `0` nor a 128-bit UUIDv7), returning an error distinct from `ConfigBound`. Keep `start` returning `Result(Board, List(ConfigBound))`, and accept the maximum UUIDv7 (failing on first claim under `O32`).

**Reason:** An impossible floor blocks every claim. Accepting it lets `/readyz` answer `204` and take publishes until the first `pull` stops the service, hiding a holder bug or corrupt log. Checking at start is pure and leaves `StartDeployment` untouched.

**What speaks against it:** Adds a start error type for a fault the holder should never pass.

**Source:** `docs/specs/pachinko.allium`, `docs/decisions/0025-caller-contract.md`, `.scratch/gleam-service/ORACLE.md` (`O15`, `O32`), `ai_tmp/review/GS04-1/tree/gleam/src/pachinko/board.gleam`, `ai_tmp/review/GS04-1/tree/gleam/src/pachinko/lease_id.gleam`.

## O60. Percent-encoded static routes

**Ruling:** Confirm. `GET /%68ealthz` does not match `/healthz` and answers `404` with an empty body and no `content-type` (`O21`).

**Reason:** Static route matching operates on the raw, undecoded URI path, following `docs/decisions/0030-record-names-and-put-route.md` and `O48`. Only `{*name}` and `{consumer_id}` path segments are percent-decoded (`O2`, `O54`).

**What speaks against it:** RFC 3986 normalisation treats `%68` as `h`, so needlessly encoded static paths get `404`.

**Source:** `docs/reference/http-api.md`, `docs/decisions/0030-record-names-and-put-route.md`, `.scratch/gleam-service/ORACLE.md` (`O2`, `O21`, `O48`, `O54`).

## O61. Byte order mark before JSON

**Ruling:** Confirm. Refuse a UTF-8 byte order mark (`0xEF 0xBB 0xBF`) before JSON text with `400` `bad_request` at check 2.

**Reason:** RFC 8259 §8.1 forbids emitting a BOM in network JSON and lets parsers reject one. Rejecting it fits `docs/reference/http-api.md`'s strict wire rules (`O13`, `O27`) and OTP `json:decode`.

**What speaks against it:** Callers sending BOM-prefixed JSON get `400`.

**Source:** `docs/reference/http-api.md`, `.scratch/gleam-service/ORACLE.md` (`O13`, `O27`).

## O62. `limit: -0` in pull requests

**Ruling:** Confirm. Refuse `limit: -0` with `400` `bad_request` at check 2, using the same exact JSON integer rules as `rank`.

**Reason:** Both `rank` and `limit` are signed 64-bit JSON integers. `O13` and `Corrections` reject `-0` uniformly during JSON reading, keeping one number grammar across all routes.

**What speaks against it:** `docs/reference/http-api.md` names `-0` only on `rank`.

**Source:** `docs/reference/http-api.md`, `.scratch/gleam-service/ORACLE.md` (`O13`, `Corrections`).

## O63. Raw `#` in request line

**Ruling:** Change. The service must refuse a raw `#` in the request line with empty `400` (`O51`); the test must require `400`, not cut-off.

**Reason:** `docs/reference/http-api.md` warns callers that clients strip `#` before sending, not that the server truncates paths. RFC 9112 forbids `#` in `origin-form`, and `O51` already settles empty `400`.

**What speaks against it:** Lenient servers that strip `#` fail this test.

**Source:** `docs/reference/http-api.md`, `.scratch/gleam-service/ORACLE.md` (`O51`).

## O64. Flags before `serve`

**Ruling:** Confirm. Service flags may not stand before `serve`; any flag before `serve` except top-level `--help` or `-h` (`O26`) fails with `pachinko: usage:` on stderr and exit `1`.

**Reason:** `docs/reference/configuration.md` defines service flags on `pachinko serve`, not at top level. Requiring them after `serve` follows standard subcommand CLIs and `O26`.

**What speaks against it:** Callers placing flags before the subcommand get a usage error.

**Source:** `docs/reference/configuration.md`, `.scratch/gleam-service/ORACLE.md` (`O26`).

## O65. Bound names in `invalid configuration`

**Ruling:** Confirm. The service may use the flag, `config` name, or `ConfigBound` name; the suite accepts any of the three, checking all broken bounds appear in specification order.

**Reason:** `docs/reference/configuration.md` fixes the prefix and specification order, not exact token spelling. Accepting all three tests `RefuseStartInvalidConfig` without inventing an undocumented format.

**What speaks against it:** Exact error wording can vary between implementations.

**Source:** `docs/reference/configuration.md`, `docs/specs/pachinko.allium` (`ConfigBound`, `RefuseStartInvalidConfig`).

## O66. Idle connection past `--request-timeout-ms`

**Ruling:** Confirm; settled by `docs/explanation/security-model.md` and `O38`. `--request-timeout-ms` starts once headers arrive, so a silent connection past it is still served or closed, never `408`.

**Reason:** `docs/reference/configuration.md` and `docs/explanation/security-model.md` bound handler run time only, leaving silent connections uncapped. `O51`'s empty `408` is `cowboy`'s own pre-routing timeout, not `--request-timeout-ms`.

**What speaks against it:** Idle sockets rely on a proxy or transport limit.

**Source:** `docs/reference/configuration.md`, `docs/explanation/security-model.md`, `.scratch/gleam-service/ORACLE.md` (`O38`, `O51`).

## O67. `/readyz` in shutdown window 1

**Ruling:** Confirm; settled by `docs/reference/http-api.md` and `docs/reference/http-api/shutdown.svg`. While window 1 drains a request, `GET /readyz` on a pre-opened connection answers `503` `not_ready` `"stopping"`.

**Reason:** Both documents flip `/readyz` to `503` `"stopping"` at the signal while refusing new connections. An open connection is how callers observe `stopping` in window 1.

**What speaks against it:** With no request running, window 1 ends at once.

**Source:** `docs/reference/http-api.md`, `docs/reference/http-api/shutdown.svg`, `.scratch/gleam-service/ORACLE.md` (`O49`).

## O68. Unparsable HTTP on the wire

**Ruling:** Confirm. Unparsable HTTP may get a pre-routing error (`O51`) or close without a reply, and must never answer `500` or `2xx`.

**Reason:** `docs/reference/http-api.md` forbids `500`, and `O51` leaves pre-routing protocol errors to `cowboy`. Closing a broken stream without replying is also valid HTTP/1.1 behaviour.

**What speaks against it:** Silent close does not verify an explicit `400` reply.

**Source:** `docs/reference/http-api.md`, `.scratch/gleam-service/ORACLE.md` (`O51`).

## O69. Request logging at `debug`

**Ruling:** Confirm. At `--log-level debug`, log each request to stderr (no payloads or `trace_context`, `O40`); check at least one line per request and none at `info`.

**Reason:** `docs/reference/configuration.md` says only that requests log at `debug`, and `O43` fixes no schema. Checking at least one line proves logging without failing on extra debug lines.

**What speaks against it:** It will not catch duplicate request logs.

**Source:** `docs/reference/configuration.md`, `.scratch/gleam-service/ORACLE.md` (`O40`, `O43`).

## O70. The reader of the log goes away

**Ruling:** Use (b). When standard error closes while running, keep serving with the in-memory queue intact and still exit `0` on clean shutdown. Drop log lines; logging may stay off without retrying.

**Reason:** Logs inform only, while the queue holds live records, leases, and remembered ranks in memory. A restarting log collector must not end the Erlang VM and wipe state. A closed Unix pipe never reopens, so retrying adds nothing.

**What speaks against it:** Logs stop silently until restart, and `serve 2>&1 | head` stays running.

**Source:** `docs/reference/configuration.md`, `docs/reference/http-api.md`, `.scratch/gleam-service/ORACLE.md` (`O34`, `O43`).

## O71. Standard output or standard error is full from the start

**Ruling:** Use (a). Blocking on a full, unread stdout or stderr pipe is acceptable; add no write timeout. Document that callers must read or redirect both streams.

**Reason:** Full-pipe backpressure is standard Unix behaviour. `docs/reference/configuration.md` and `O42` require printing `listening on <address>` on bind, so dropping writes breaks port `0`, while failing cannot log to a full stderr. While `/readyz` stays `starting`, no queued work is at risk.

**What speaks against it:** A wedged start ignores `SIGTERM` until drained or killed with `SIGKILL`.

**Source:** `docs/reference/configuration.md`, `docs/reference/http-api.md`, `.scratch/gleam-service/ORACLE.md` (`O42`).

## O72. The deadline during validation

**Ruling:** A true check 2–7 refusal (`400` or `413`) may arrive late; do not preempt in-memory validation or rewrite it to `408`. Keep `--request-timeout-ms` on body reads (`O38`), gate wait, and board wait (`O28`), so a valid request past the deadline still answers `408` before the board.

**Reason:** Body, row, and nesting caps bound handler work without blocking the board or probes. A true refusal shows nothing changed (`docs/reference/http-api.md`), whereas `408` makes the outcome unknown and invites retries.

**What speaks against it:** With a short timeout, a large bad batch answers late.

**Source:** `docs/reference/http-api.md`, `docs/reference/configuration.md`, `.scratch/gleam-service/ORACLE.md` (`O28`, `O38`).

## O73. The exit status when nobody reads the output at the very end

**Ruling:** Keep Erlang's flush at the exit and its limit of 5 seconds. When a reader keeps standard output or standard error open without reading until that time is over, the program exits `255`. Document this limit beside O71's requirement that callers read or redirect both streams. When callers do that, the program still exits `0` on a clean stop (O4, O70), and `1` on a start failure, an aborted task or giving up (O4, O6).

**Reason:** Neither `docs/reference/http-api.md` ("Shutdown") nor `docs/reference/configuration.md` covers a stalled output at the exit, and O71 already requires callers to read or redirect both outputs. When the flush runs out of time, output such as warnings or error lines is lost. Exiting `255` makes that loss visible and stays non-zero for failures. A flush and a timer of our own would be fragile code that can cut normal output on healthy pipes.

**What speaks against it:** Other than in O70, where a closed log pipe still lets a clean stop exit `0`, a stalled log reader makes a clean stop exit `255`, and a process manager can take that for a crash. A failure whose error pipe stalls also exits `255` instead of `1`.

## Corrections

- **O8** says that `multi_time_warp` is the default of OTP. That is unproven. The service
  sets the mode it needs itself, and a ticket proves which mode runs.
  Proved on macOS: it is the default there, and `+C` can change it. O33 stands.
- **O13** says that OTP's `json` shows `-0` to a callback and refuses trailing bytes. It does
  neither: `-0` arrives as `0`, and trailing bytes come back as a rest. GS03 refuses both
  itself.
- **O39** speaks of a raw list of headers. `mist` keeps only the last of two headers with one
  name.
- **O35 and O43** name the package `logging`. It writes to standard output and has no `trace`
  level, so it is not used. OTP's `logger` does the work.
- **O56** allows a message without a row. `docs/reference/http-api.md`, "Order of checks", asks for
  the first bad row, and that page wins. GS03 names the row for these faults too.
- **O5 and O28** say that a caller watches board and gate. It watches the gate only, because the
  gate ends with the board. Storms with 14,259 random kills and the black-box suite found no
  difference from outside.
- **O48, the stand-in for `rebar3`:** replaced on 2027-01-02 by the real `rebar3`, pinned by
  sha256. The maintainer allowed the download.
