---
title: "Test and debug"
kind: "how-to"
audience: [contributor, maintainer, agent]
canonical_for: [test_workflow]
requires: []
---

# Test and debug

## Run the suites

```console
just test        # every test, through nextest
just coverage    # the same tests under instrumentation, with the coverage floor enforced
just clippy      # every lint the manifest declares, as errors
```

To iterate on one test, call nextest directly with its filter
language, keeping `--locked` so the run cannot touch the lockfile:

```console
cargo nextest run --locked -E 'test(lease_expiry)'
cargo nextest run --locked -E 'test(http::tests)'
RUST_BACKTRACE=1 cargo nextest run --locked -E 'test(name)'
```

A test's name begins with the rule or guarantee it proves, so filtering by the rule's
name in snake case finds it.

The tools live in `.pixi/envs/default/bin` and `.tools/bin`, which the `Justfile` puts on
`PATH` for every recipe and your shell does not. From a shell, prefix
`PATH="$PWD/.pixi/envs/default/bin:$PWD/.tools/bin:$PATH"`, or use
`pixi run --frozen cargo nextest ...`.

Framework configuration and conventions are described in
[Testing](../reference/testing.md); this page is about narrowing down a failure.

## Run the service

Start the service on a free port; it prints the address it bound:

```console
$ cargo run --locked -- serve --listen 127.0.0.1:0
listening on 127.0.0.1:53817
```

In another terminal, with `ADDR` set to that address, publish `hello` (`aGVsbG8=` in
base64), pull it as consumer `c1`, read the lease, and check health:

```console
$ ADDR=127.0.0.1:53817
$ curl -s -X PUT "http://$ADDR/records/tenant-a/k1" \
    -H 'content-type: application/json' \
    -d '{"rank": 1, "payload": "aGVsbG8="}'
{"outcome":"created"}
$ curl -s -X POST "http://$ADDR/consumers/c1/pull" \
    -H 'content-type: application/json' -d '{"limit": 10}'
{"expires_at":…,"lease_id":"…","outcome":"batch","pocket_key":"tenant-a","records":[{"payload":"aGVsbG8=","rank":1,"record_key":"k1"}]}
$ curl -s "http://$ADDR/consumers/c1/lease"
{"expires_at":…,"lease_id":"…","pocket_key":"tenant-a","records":[{"mark":"unsettled","payload":"aGVsbG8=","rank":1,"record_key":"k1"}]}
$ curl -s "http://$ADDR/healthz"
ok
```

Nothing is joined first: a publish names no publisher, and the consumer id `c1` is
accepted the first time it is sent. Press ctrl-c in the first terminal; the
service shuts down and exits 0. The lease actions, `POST /leases/{lease_id}/ack`,
`/nack`, `/renew` and `/release`, take the `lease_id` the pull returned (`ack` and `nack`
also take `pocket_key` beside `consumer_id` and `record_key`). Every route,
body and error code is in [HTTP API](../reference/http-api.md). The service keeps no
request log: what a request did is in its reply.

## Narrow down a failing test

1. Run the single test first, by filter. A failure that only appears in the whole suite
   is usually shared state, and there is very little of it here: the
   crate holds no global, and each test builds its own queue on its own paused clock.
2. Read the assertion's left and right and, for a panic, the backtrace
   `RUST_BACKTRACE=1` prints. `ci.yml` sets it for every job,
   so a test failure in CI already carries one.
3. If the expectation is about a rule, work it through by hand against the module under
   `docs/specs/` that states it. The specification is the arbiter, not the current code.
4. If the walk failed, `invariants_hold_after_every_message`, the output ends with the
   shortest sequence of messages that still breaks it. Replay that sequence in a test of
   its own, through the same `Checked` queue, and keep the seed file the run wrote under
   `proptest-regressions/` ([Testing](../reference/testing.md#tests-from-the-specifications)).
5. Do not weaken an assertion to make it pass. If the specification is wrong, change the
   specification — see [Work with the specifications](work-with-the-specs.md).

When `just check` fails, rerun the one recipe it named and read only its first failure;
[Quality gates](../reference/quality-gates.md) says what each recipe checks.

## Debug a coverage failure

`just coverage` prints the summary per file and fails below the floor. For the lines
themselves, render the HTML report, which lands at `target/llvm-cov/html/index.html`:

```console
cargo llvm-cov report --html
```

That reuses the profile data a `just coverage` run left behind; `--open` also opens the
report in a browser, and `cargo llvm-cov report --show-missing-lines` lists the missing
lines in the terminal instead. From cold,
`cargo llvm-cov nextest --locked --html`
does both at once.

Two cases look alike and are not:

- **Untested behaviour.** Add the test. This is the common case.
- **Unreachable code.** A defensive branch no input can reach, such as a `match` arm for
  a value the types already rule out. Remove the branch, or make the types say so, rather
  than inventing a test that reaches it artificially.

Never lower `coverage_floor` in the `Justfile`.

## Debug a `--locked` failure

A `--locked` failure means `Cargo.lock` disagrees with a manifest: a dependency was edited
without relocking. Read [Maintain dependencies](maintain-dependencies.md) and relock
deliberately; never run `cargo update` from inside a fix for something else.

## Related pages

- [Testing](../reference/testing.md)
- [Quality gates](../reference/quality-gates.md)
- [Troubleshooting](../operations/troubleshooting.md)
- [Architecture](../explanation/architecture.md)
- [HTTP API](../reference/http-api.md)
