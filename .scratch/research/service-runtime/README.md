# HTTP service traps found behind axum, hyper and tokio

This report helps rebuild Pachinko's HTTP queue.
[Decision 0037](../../../docs/decisions/0037-clean-slate.md) removed the old service code, and
the handbook defines the rebuild.

Test these six areas first:

- Test slow request heads, idle sockets and connection caps without a socket wrapper
  ([T38](../../../.scratch/tickets/T38-slow-client-spike.md)) *(measured, read in source)*.
- Test shutdown with open sockets, partial heads, task errors, zero grace and lost pulls
  *(reproduced, read in source)*.
- Test lease expiry across clock steps and host suspend *(read in source, reproduced)*.
- Test that a ready tick runs before queued commands *(measured)*.
- Test counter limits, state types, batch check order and trace context *(reproduced, read in
  source)*.
- Test lease expiry with a controllable clock instead of long waits *(measured, reproduced)*.

## Terms and limits

A **pocket** groups records by key. One consumer at a time can hold its **lease**. The lease's
**time to live (TTL)** sets when it expires. While a consumer holds a record, a newer version of
it can wait. A **tick** ends due leases and removes expired superseded records and dead letters.
The **owner task** runs commands and ticks one at a time. A **request head** is an HTTP request
line and headers.

Labels mark claims **measured**, **reproduced**, **read in source**, or **reported**. Timings
ran on an Apple M5 Pro on macOS over loopback and mains power in October and November 2026,
never Linux.

## Slow clients need protocol timers or a proxy, not a socket wrapper

Test slow heads, idle sockets, stalled bodies, stalled writes and connection caps
([T38](../../../.scratch/tickets/T38-slow-client-spike.md) leaves transport open). We read
`axum` 0.8.9, `axum-core` 0.5.6, `hyper` 1.12.0, `hyper-util` 0.1.21, `tower` 0.5.3, `tokio`
1.54.1 and `socket2` 0.6.5 *(read in source)*:

| What happened | Why | What to test |
| --- | --- | --- |
| New connections were unlimited, and running out of file handles was silent | Default serving spawns unbounded tasks without error logging | Cap connections and log accept errors |
| Slow or silent request heads could stay open without limit | No timer was set, dropping the 30 s default | Pair the HTTP/1 builder with a timer |
| Silent new sockets escaped the header timer | Protocol detection waits without a timer | Test silent new and idle sockets |
| Timeout and concurrency middleware missed slow heads | Middleware runs only after the head parses | Bound body reads and writes separately |

An explicit header timeout without a timer panics. The deleted wrapper failed because it
guessed request boundaries while `hyper` buffered bytes *(read in source)*.

![The socket wrapper produced three different outcomes for slow
requests.][slow-client]

[The security model](../../../docs/explanation/security-model.md) calls for a proxy or
firewall on exposed hosts.

## Test six shutdown and lost-pull paths

- **Detached connections:** verify no handler answers after stop. Aborting the listener in
  [pull request 39](https://github.com/BiscuitBin/pachinko/pull/39) let a stalled publish reply
  `400` *(reproduced)*. [Pull request 46](https://github.com/BiscuitBin/pachinko/pull/46) still
  left `503` or handler replies *(reproduced, read in source)*.
- **Partial first heads:** test shutdown with silent sockets, partial heads and stalled bodies.
  [T38](../../../.scratch/tickets/T38-slow-client-spike.md) predicts a partial first head
  blocks graceful shutdown once HTTP/1 parsing starts *(read in source)*.
- **Shutdown errors:** keep the saved error outside the timeout, save it before waiting again
  and log late errors. In pull request 39, a timeout hid an earlier error *(reproduced, read in
  source)*.
- **Zero grace:** test a clean stop and a stuck task at zero grace. In
  [pull request 40](https://github.com/BiscuitBin/pachinko/pull/40), one of five clean stops
  exited non-zero *(reproduced)*. Skipping both waits could hang *(read in source)*.
  [Configuration](../../../docs/reference/configuration.md) skips the first wait and keeps a
  1 s backstop *(read in source)*.
- **Signals and teardown:** test `SIGTERM` during work, ticker exit and full teardown,
  separating close from read timeout. `SIGTERM` cut a pull in
  [pull request 38](https://github.com/BiscuitBin/pachinko/pull/38) *(measured)*. Pull request
  40 reported a `SIGINT` stop over 10 s *(reported)*.
- **Lost pulls:** pause the owner until `408`, then run the pull and verify the lease stays
  unchanged. Earlier tests skipped this *(reproduced)*. Clients recover pulls via
  `GET /consumers/{consumer_id}/lease` *(read in source)*.

## Anchored monotonic clocks ignore steps but pause across suspend

Read the wall clock at start and add monotonic elapsed time
([decision 0026](../../../docs/decisions/0026-clock-model.md)). Hold the queue's latest time so
stamps never move back. Refusals leave time alone, and only ticks end leases *(read in
source)*.

Test rollbacks and sub-millisecond durations. Rewinding a fake clock once let a renewal stamp
an earlier expiry *(reproduced)*. Takeover on pull could leave dead consumers' records held
forever *(read in source)*.

![The clock model changes when leases become due after a wall-clock
step or suspend.][clock]

Source checks show two Linux and macOS differences *(read in source)*:

| Platform | Rust `Instant` | Time adjustment | Host suspend |
| --- | --- | --- | --- |
| Linux | `CLOCK_MONOTONIC` | Followed | Stops (`CLOCK_BOOTTIME` counts it) |
| macOS | `CLOCK_UPTIME_RAW` | Ignored | Stops (`CLOCK_MONOTONIC` counts it) |

Startup error stays in stamps, and suspends or drift shift it. Python macOS sources conflict on
suspend. Windows, frozen containers and paused virtual machines are unestablished. `tokio`
sleeps on Rust `Instant`, leaves wake timing open and defaults `interval` to bursting missed
ticks. Millisecond truncation made 999 microseconds act like zero *(read in source)*.

## Clients detected expired leases later under Arrow load

Test that a ready tick runs before queued commands. Test both orders of a tick and a late
acknowledgement ([decision 0019](../../../docs/decisions/0019-service-runtime-tokio-and-http.md)).

The probe timed when status first showed the lease gone. That poll shared the first-in,
first-out queue with publishes and ticks, giving only an upper bound *(measured)*. The October
Arrow run lost load early, so the chart uses November.

![The Arrow run had the largest upper bounds on time from expiry to
detection.][lapse]

## Lease IDs rise within a run; uniqueness across restarts needs durable state

Lease IDs are lower-case UUIDv7 values (time-ordered unique IDs) that rise within a run
([decision 0025](../../../docs/decisions/0025-caller-contract.md)). They can repeat after
restart until durable recovery exists. Start fails without operating system randomness *(read
in source)*. Only new claims draw IDs, as
[pull request 46](https://github.com/BiscuitBin/pachinko/pull/46) showed *(reproduced)*. A
failed claim changes nothing, stops the service and sends no reply. Ties lapse in grant order
([tick order](../../../docs/explanation/tick-order.md),
[specification](../../../docs/specs/pachinko.allium)) *(read in source)*.

## Make illegal queue and lifecycle states unrepresentable

- **Expired-record counter:** test when the arrival counter hits its limit. Seeding it one
  below maximum let another equal-expiry superseded record overwrite the first *(reproduced)*.
  Reversing due order in Python changed which lapse committed before failure, which the
  specification settles *(reproduced, read in source)*.
- **Split pocket position:** store active positions inside queued and leased variants, not
  separately. Splitting them allowed a leased pocket with no position, unreachable from public
  input *(read in source)*. Test that lapsed pockets keep claim order whichever lapses first
  *(reproduced)*.
- **Tick receiver used twice:** pass the tick receiver by value at start. Pull request 46 ran
  two owners on one lifecycle, and the second never lapsed. Passing by value made a second
  start a compile error *(reproduced)*.

## Enforce the batch check order before applying rows

Checks 1 to 7 reject the batch before any row applies
([HTTP API](../../../docs/reference/http-api.md)). Each check finishes across every row
before the next one starts.
Step 8 applies rows in one command with one outcome each, keeping other rows' effects *(read in
source)*.

![Batch validation runs before the owner applies any row.][batch]

Test four wire boundaries:

- **Oversized bodies:** send oversized publish and lease-action bodies, expecting
  `413 body_too_large`. The old service mapped framework size rejections to `400` *(read in
  source)*.
- **Timeout coverage:** stall a request on every route except `GET /healthz` and `GET /readyz`,
  expecting `408`. Stall the body, or pause the owner task on routes without one. In the old
  service, routes outside the timeout layer had no timeout *(read in source)*. Test the two
  health routes separately, because
  [the timeout applies to neither](../../../docs/reference/http-api.md#readiness-timeout-and-shutdown).
- **Row-before-field order:** send a batch where row one fails `tracestate` and row two fails
  `traceparent`, expecting row one named. Earlier tests allowed checking all `traceparent`
  fields first *(reproduced)*.
- **Signed 64-bit ranks:** send extreme ranks and a pair above JavaScript's safe integer limit,
  expecting exact comparisons. JavaScript rounds `9007199254740993` to `9007199254740992`,
  causing a duplicate-rank error if stored. Reject out-of-range ranks in Python first *(read in
  source)*.

## Carry trace context as one unit

[Decision 0033](../../../docs/decisions/0033-distributed-tracing-context-propagation.md)
carries optional per-version trace context untouched.
[Pull request 123](https://github.com/BiscuitBin/pachinko/pull/123) merged the design, while
[pull request 118](https://github.com/BiscuitBin/pachinko/pull/118) (the code) closed unmerged.
Assigning fields one by one could leave the old record's context on a new record with none.
Moving the whole version as one value stopped that leak *(reproduced)*. In Python, pass context
explicitly to `dataclasses.replace`, including `None` *(read in source)*.

Pin four test cases:

- **Distinct contexts and within-lease pulls:** send distinct valid contexts, assert setup
  succeeds and pull within a lease with both fields set, expecting both back. An invalid
  fixture let a dropping store pass pull request 118 *(reproduced)*.
- **Ignored headers and JSON shape:** send single, duplicate, batched and conflicting headers,
  expecting them ignored. Send absent or `null` context (expect success) and `null`
  `tracestate` (expect `400`) *(reproduced, read in source)*.
- **Two live versions:** send two versions near the body cap, expecting escaped trace JSON to
  count toward it. Held and waiting versions carry up to 1,280 raw bytes combined, and the
  90-byte overhead in [configuration](../../../docs/reference/configuration.md) excludes
  context *(read in source)*.
- **Compile-fail doc tests:** pass a non-thread-safe type to the compile-fail test, expecting
  failure until swapped for a thread-safe type. Stale signatures passed without thread-safety
  bounds *(reproduced)*.

## Longer leases slowed local tests without fixing the race

Inject a controllable clock into HTTP tests instead of stretching leases. Longer leases doubled
local suite time from about 1.1 s to 2.3 s without fixing the tick race *(measured)*.
Continuous integration and mutation times remain unmeasured.

- **Split short-lease tests:** run normal suites on a long lease and expiry tests on a
  short-lease server. An injected pause broke acknowledgement until split *(reproduced)*.
- **Fail closed on controls:** check the deadline before accepting an empty lease reply. Assert
  the longest send gap in trickle tests *(reproduced)*.
- **Disable loopback proxies:** make loopback clients ignore proxies. Under `ureq` 3.5.1,
  closed-port proxies broke all trace tests until disabled *(reproduced)*.
- **Guard feature-gated suites:** fail loudly when the testing feature is off. The deleted
  queue target exited cleanly with zero tests *(reproduced)*.

[slow-client]: slow-client-wrapper-failure.svg
[clock]: clock-step-and-suspend.svg
[lapse]: lapse-lag-fifo.svg
[batch]: batch-check-pipeline.svg
