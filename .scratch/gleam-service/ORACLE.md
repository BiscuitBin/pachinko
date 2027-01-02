# Rulings of the Oracle

**Every ruling here was decided by the Oracle, not by the maintainer.** The Oracle is a
Neon reviewer that builds nothing. It rules where a specification, a decision record and
the maintainer's own rulings leave a question open for the Gleam service. It cannot change
any of those, and the maintainer can overturn each ruling here.

A claim below about how a tool or a library behaves is not proven by being written here.
The ticket that uses it proves it first. What a ticket found to be different stands under
"Corrections" at the end.

## O1. A full inbox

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

**Ruling:** Use **`mist`** directly with a thin custom routing layer rather than `wisp`. For JSON decoding, use **OTP's built-in `json` module (`json:decode/3` with custom callbacks)** behind a small Erlang FFI shim rather than writing a full JSON parser in Gleam: reject duplicate keys in `object_push`, inspect the raw binary in `integer` to tag or reject `<<"-0">>` and decode exact arbitrary-precision integers for signed 64-bit range checks, route any fraction or exponent (`1.0`, `1e3`) through `float` so integer fields reject it, and enforce a small nesting-depth limit in `object_start`/`array_start`.

**Reason:** Pachinko has only nine fixed routes, and `http-api.md` plus `0030-record-names-and-put-route.md` require raw undecoded paths, an exact check order (`413` before `Content-Type`, `400` instead of `415`), and empty-body `404`/`405` answers; `mist` exposes all of these directly without fighting `wisp`'s segment decoding and middleware defaults. For JSON, OTP 29's `json:decode/3` already handles every subtle RFC 8259 rule (UTF-8 validation, surrogate pairs, lone surrogates, unescaped control characters, leading zeros, trailing data) while giving callbacks exact raw number binaries and per-key push order. That meets every strictness rule in `http-api.md` with far less code and far lower bug risk than a hand-written Gleam parser.

**What speaks against it:** Using `json:decode/3` requires a small Erlang FFI file that the Gleam compiler cannot type-check internally, and a custom `mist` router means handling HTTP header parsing (`Content-Type`, `Content-Length`) directly.

**Source:** `http-api.md`, `Field encodings`, `Order of checks`, `0030-record-names-and-put-route.md`.

## O14. Does the new research change O1?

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

## Corrections

- **O8** says that `multi_time_warp` is the default of OTP. That is unproven. The service
  sets the mode it needs itself, and a ticket proves which mode runs.
