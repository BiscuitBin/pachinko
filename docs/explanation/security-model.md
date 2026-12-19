---
title: "Security model"
kind: "explanation"
audience: [user, contributor, maintainer, operator, agent]
canonical_for: [security_model]
requires: []
---

# Security model

This workspace is a library and a service. The library holds no data about anyone and
performs no effect itself, and the service keeps its queue in memory, writes nothing to
disk and listens on loopback unless told otherwise. That removes much of the attack
surface software usually has, and it is worth being precise about what remains rather
than claiming the problem away: the supply chain that builds both crates, the code
handed to whoever consumes the library, the service's unauthenticated HTTP surface,
described under [The network surface](#the-network-surface), and, on a developer's Mac,
the machine Quint Studio runs in, described under
[The development machine](#the-development-machine).

## What there is to protect

Very little, and that is the point.

- **Nothing is persisted or sent elsewhere.** libpachinko holds the queue the
  specification defines in memory: the payloads its callers publish, and superseded and
  dead-lettered ones until their expiry. It writes nothing to disk, collects no telemetry
  and has nowhere of its own to send anything.
- **There are no credentials in the repository.** No file here carries a token.
  Continuous integration uses the token GitHub mints for each run and discards with it,
  and the workflows need nothing more: the Pages deployment proves itself with the run's
  own identity token, so it stores no credential either. Every crate sets
  `publish = false`, and a release cuts a GitHub Release with the run's own token
  ([decision 0016](../decisions/0016-release-process.md)).

## What is deliberately not secure

**Nothing in the library is a secret.** Its output is computable by anyone holding the
crate and the same inputs. No specification yet asks for cryptographic randomness; until
one does, no effect trait promises it, and the fakes that sit beside the effect traits
for tests are never a source to use where unpredictability matters.

## What the build defends

- **Supply chain.** `Cargo.lock` is the pin. The recipes
  [decision 0007](../decisions/0007-dependency-policy.md) names pass `--locked`, so they
  fail rather than resolve a version the lockfile does not name, and `just lock-check`
  fails on drift between a manifest and its lockfile; only `just lock` and
  `just lock-upgrade` resolve, by design. `just deny` checks
  licences, bans and sources offline on every run of `just check`, and `just audit`
  checks the RustSec advisories, which need the network, outside `just check`: weekly
  and on every pull request in its own workflow, which is never a required check.
  `deny.toml` allows only a named list of permissive licences, refuses wildcard version
  requirements, accepts crates from the crates.io index alone and no Git source, and bans
  `openssl-sys` from the whole workspace, so no native TLS stack arrives by accident.
  The ban is on what ships: development dependencies are outside the graph, because they
  serve the tests only. `deny.toml` bans no effect crate; keeping randomness, async
  runtimes and sockets out of the library is `just effects`' job, below. Every remote
  hook and every GitHub Action is pinned to a commit SHA, not to a mutable tag. The
  tools `tools.txt` and `tools-source.txt` pin are the exceptions worth naming.
  cargo-hack, cargo-release and cargo-fuzz, the three lines in `tools.txt`, are taken as
  release binaries and never compiled. rustqual, the one line in `tools-source.txt`,
  publishes no binary at all, so it arrives as its crates.io source,
  checked against the registry index's checksum, and is built on the machine with
  `--locked`, taking the dependency versions its own lockfile names. Were
  cargo-quickinstall to publish a build of the pin, cargo-binstall would take that
  instead, and only if it is signed (`--only-signed`). A release asset rustqual itself
  published would not be taken: that pass disables cargo-binstall's `crate-meta-data`
  strategy, so nothing unsigned arrives by it
  ([decision 0012](../decisions/0012-metrics-gate.md)). It also runs with the GitHub
  token unset, so the build scripts it compiles cannot read the token. The Quint CLI is
  the third exception: npm installs it from a lock that holds every package's integrity
  hash, and the CLI would download its Rust evaluator and Apalache itself on first use,
  checked against no checksum
  ([decision 0021](../decisions/0021-project-managed-quint-cli.md)). Both are checked
  instead. `just install-quint-evaluator` installs the evaluator, for `run`, `test`, the
  REPL and a `verify` that reports a violation or an observation, from the archive whose SHA-256
  `tools/quint/evaluator.txt` pins for the machine's platform; upstream publishes no
  checksum for it, so each hash rests on one download over TLS. `just install-apalache`
  installs Apalache, for `verify` and TLA+ compilation, from the archive whose SHA-256
  `tools/quint/apalache.txt` pins. The `quint` recipe refuses those commands without the
  install each needs, deciding before Quint starts and so failing closed: every
  `verify` needs both installs, a passing one included, and `run`, `test` and the REPL
  need the evaluator's whatever `--backend` says. Gate 2 fails a move of the CLI until both pins record a review
  against it, which shows that the review was recorded, not that it was right. Each
  check holds for non-concurrent use, since a run that starts while an installer is
  replacing its directory can make Quint download that tool unchecked; the evaluator's
  check reads the lines of the CLI's text that say where it looks, so a change to the
  lookup elsewhere in the CLI is not seen; each stamp
  detects a local change, not a rewrite of directory and stamp together; and the
  Apalache check cannot see which Apalache a server already on `localhost:8822`, or one
  `--server-endpoint` names, runs. The Java Apalache runs on comes from conda-forge
  through `pixi.lock`, like pixi's other tools. No gate in `just check` runs those
  commands. `just verify-quint` (by hand) and `just verify-quint-part` (by hand and in
  CI's `quint-part` matrix, whose receipts CI's `quint` job joins with
  `just verify-quint-join` without running `verify`; the required `check` job needs both)
  run `verify` and never use 8822: each run takes a free loopback port the OS assigns, checks
  it is free before the run, fails immediately if the run's log reports that the launched
  server could not bind, failed while starting, or exited early, and otherwise checks the
  port is free afterward and requires the log to show Quint starting its own
  server there and Apalache's start-up line for that port. Apalache prints that line
  before it binds, and Quint's connection is not tied to the process it spawned, so the
  recipe does not show which process answered: a listener that took the port in
  between could have. [Decision 0021](../decisions/0021-project-managed-quint-cli.md)
  lists what stays open.
  smolvm, the microVM that runs the Quint Studio machine, is checked the same way:
  `just install-smolvm` installs the release tarball whose SHA-256
  `tools/smolvm/smolvm.txt` pins, after checking its members, the release's own
  checksums and the binary's signature and Hypervisor entitlement, and `just smolvm`
  runs only that stamped install, by path. The signature is ad hoc, so it shows the
  binary intact and says nothing of who built it: the release's checksum is the only
  provenance. The stamp detects drift and damage in a tree the installer wrote, not a
  stamp rewritten by hand, and does not vouch for the two templates smolvm expands
  beside its binary on first use
  ([decision 0024](../decisions/0024-quint-studio-machine.md)). No gate or CI job runs
  smolvm.
- **Dependency updates.** Renovate proposes pin moves through the Mend-hosted Renovate
  app, installed on 2026-10-24 for every repository in the `BiscuitBin` organisation, not
  this one alone, and the one party outside the maintainer and GitHub Actions that holds
  write access here ([decision 0018](../decisions/0018-renovate.md)). The installation
  holds read access to administration, Dependabot alerts, metadata, packages and the
  organisation's members, and read and write access to checks, contents, commit
  statuses, issues, pull requests and workflows, as the organisation's installation
  record lists them (`gh api orgs/BiscuitBin/installations`). Because the installation is
  organisation-wide, those permissions reach every `BiscuitBin` repository, including any
  added later.
  The app never merges: `renovate.json` sets `"automerge": false`, and `main` takes nothing
  without a green `check`, a context bound to the GitHub Actions app, so no other app can
  report it. Branch protection requires no review, so that the maintainer merges is
  policy resting on automerge staying off, not something protection enforces. Every
  update waits for approval on Renovate's dependency dashboard, with one exception: once
  vulnerability alerts are enabled on the repository, Renovate's vulnerability-fix pull
  requests skip that approval by default, so one can open unasked. A Renovate branch runs
  the same jobs as anyone's, with `contents: read` and no secret.
- **Memory safety.** `#![forbid(unsafe_code)]` holds in every crate through the
  workspace lint table in the root `Cargo.toml`, which sets `unsafe_code = "forbid"` for
  every member that inherits it. `forbid`, not `deny`: no member and no item can opt back
  in.
- **No effects in the library.** libpachinko reaches the clock, randomness, the
  filesystem, the network, the environment and threads only through traits it defines,
  and `just effects` holds both its crate bans and its std-API bans, each with a probe
  that shows every ban fires. Code clippy does not compile and crates outside the ban
  list are left to review ([Architecture](architecture.md),
  [decision 0003](../decisions/0003-effects-behind-traits.md)).
- **Workflow permissions.** `ci.yml`, `audit.yml`, `mutants.yml` and `fuzz.yml` hold
  `contents: read` and nothing else. `pages.yml` holds more, `pages: write` and
  `id-token: write`, on its deploy job alone, which checks nothing out and runs no code
  from the repository
  ([decision 0013](../decisions/0013-api-reference-on-github-pages.md)). `release.yml`
  is the second to hold more, in a file of its own rather than widening `ci.yml`: it
  grants nothing at the top level, its `verify` job, which runs the gate on the tag,
  holds `contents: read`, and its `publish` job alone holds `contents: write`, behind
  the `release` environment's required reviewer. That job runs no setup or build tool,
  and checks out the commit `verify` validated and refuses a tag that has moved since
  ([decision 0016](../decisions/0016-release-process.md)).
- **Credential leakage.** `ripsecrets` scans every commit, and its output is redacted so
  a match never copies the matched value into a log.

## The development machine

`just studio` runs Quint Studio in a smolvm machine, a Linux guest on the developer's
Mac, which [decision 0024](../decisions/0024-quint-studio-machine.md) records in full and
[Run Quint Studio](../how-to/run-quint-studio.md#what-the-guest-can-read-write-and-reach)
lists path by path. Of the host's files, the guest writes only in one subdirectory of
the worktree, `quint-specs/` (a tracked file there included), and in Studio's data
directory: not the `Justfile`, the
scripts, `.git`, the common git directory or any ignored tree the host runs or loads.
It can read the whole worktree but `ai_tmp/`, `.claude/` and `.codex/`, which are hidden,
and the primary checkout's whole `.git`, every worktree's index, stash and objects
included, so anything private staged, committed or stashed in any worktree reaches it.
Its egress is open over IPv4, with the host's loopback and private, internal and
link-local ranges refused, so what it can read it can send out. The machine's settings
also deny every IPv6 destination, which smolvm accepted but whose effect was not
observable on a network that gave the guest no IPv6 route, so `up` also refuses a guest
with an IPv6 default route or a global or unique-local IPv6 address. `up` refuses while a `.env` or `.env.*` other than `.env.example`, or a
`.cache`, sits at the worktree's root, but one made while Studio runs is readable at
once. `just smolvm` passes its arguments through, so a directory a developer mounts by
hand is open to the guest as mounted, and changing a Studio machine that way is
unsupported.

Studio's data directory, `~/Library/Caches/pachinko/studio/<worktree>-<hash>/data/`,
mode 0700 and outside the worktree, holds credentials once you sign in: the Quint
session and the AI provider's keys, beside the executable `bin/quint-loops` Studio
downloads and its telemetry salt. It outlives the machine, so `just studio down` keeps
the sign-in, and it is mounted only for the worktree its identity record names. The
token that opens the UI is new at every start of `serve`. On the host it is printed on
standard output alone, never written to a file or passed as an argument, and the browser
keeps it as the cookie `quint_studio_token` for `127.0.0.1`, shared by every port there.
In the guest it lives only on tmpfs, in `serve`'s log and in Studio's instance record,
which a tmpfs over the data directory's `instances/` keeps off the host's disk. The UI
is published on host loopback alone and answers 401 without the token. Studio's code
graph cache stays on the guest's own disk, and `down` loses it.

Studio's MCP tools reach an agent through `just studio mcp`, which a Claude Code session
started with `--mcp-config` runs on standard input and output, and which runs Studio's
own MCP command in the guest through the launcher, so no port is published for it.
[Decision 0024](../decisions/0024-quint-studio-machine.md#consequences) records who can
call the tools, as which account, what the calls reach, and what stays open.

The machine's state, its images, disks, database and the registry tokens smolvm caches,
lives outside the worktree, in a directory of its own for each worktree under
`~/Library/Caches/pachinko/smolvm/`, reached through a short link in `/tmp`. The recipe
refuses it unless no one but its owner can write it and every directory above it, and
`just smolvm-purge` removes it;
[Develop locally](../how-to/develop-locally.md#where-the-machines-state-lives) lists
every path.

Studio itself is checked by its observed hash: `just install-quint-studio` installs the
AppImage from upstream's moving `stable/latest` URL only when its SHA-256 is the one
`tools/quint-studio/studio.txt` pins, the hash of the build the maintainer reviewed, and
upstream publishes no checksum to compare it with. That detects a changed build; it does
not make installs reproducible, and once `stable/latest` has moved the installer cannot
rely on fetching the pinned build again, so a worktree without the install waits for the
pin to move. The pin's version is the one the redirect's final URL named when the pin
was made, recorded and never checked against the build, which prints none. The pin
covers nothing Studio downloads or sends once it runs. QS01's Open point 7, observed on
0.2.11 and not observed again on the pinned build, lists what that leaves open: Studio
downloads an executable into its data directory, checks for updates, has an `upgrade`
command, queues telemetry and carries a crash-report client
([decision 0024](../decisions/0024-quint-studio-machine.md#studios-pin-and-what-it-does-not-cover)).
No gate or CI job installs or runs Studio, and `just check` never starts a machine.

## The network surface

`pachinko serve` listens for HTTP/1.1 on `--listen`, which is `127.0.0.1:8080` unless
set, so by default only the host itself can reach it
([decision 0019](../decisions/0019-service-runtime-tokio-and-http.md)). There is no
authentication, no TLS and no rate limiting: anyone who can reach the address can
publish into any pocket, pull any record and use any consumer id. Nothing registers an
id, and two clients that send the same one share its lease: either can read it, extend
it, ack or nack under it and release it, and nothing detects that
([decision 0027](../decisions/0027-no-joining.md)). Per-version `trace_context` origins
are caller-asserted on that unauthenticated surface: pachinko checks only JSON shape,
decoded byte length and safe ASCII characters, never W3C syntax or authenticity, ignores
inbound HTTP trace headers and emits no spans of its own
([decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)), so
consumers must treat carried origins as untrusted inputs and avoid falling back to their
ambient span when extraction fails. `--listen 0.0.0.0:<port>`
opens that to the network, and the service does not warn; put it behind a proxy or a
firewall that decides who reaches it. [HTTP API](../reference/http-api.md) lists every
route.

## Request-shape limits

Three flags bound what one request can make the service read and hold:
`--max-body-bytes` (16 MiB) bounds any request body a route reads, refused by its `Content-Length`
before it is read or once a body without one is read past the limit;
`--max-batch-rows` (1,000) bounds the rows of one batch publish; and
`--max-payload-bytes` (1 MiB) bounds each decoded payload. Two fixed library constants
bound optional per-version `trace_context` outside `--max-payload-bytes`:
`MAX_TRACEPARENT_BYTES` (128 decoded bytes of printable ASCII `0x20`–`0x7E`) and
`MAX_TRACESTATE_BYTES` (512 decoded bytes of printable ASCII `0x20`–`0x7E` and tab
`0x09`), adding up to 640 raw trace bytes per live or shed version; trace context still
counts toward `--max-body-bytes`
([decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)). Each is a
refusal of the request's shape — 413 with its own code for the three flags, or 400
`bad_request` for trace-context shape or bounds — decided before any row applies; none is
a capacity refusal, and a service under load makes a request wait rather than refuse it,
by the specification's `NeverRefusedForCapacity`. Nothing bounds the memory the queue
holds across requests: a publisher within every limit can still grow it without end,
including up to 640 raw trace bytes on each live version and each shed entry for as long
as the entry exists; a held record with a version deferred behind it keeps two live
versions. Replies on `GET /consumers/{consumer_id}/lease` are also uncapped and
return every record the active lease holds together with its payload and trace context.
The specification does not bound it: the maintainer closed its third open question on
2026-11-24, and `NeverRefusedForCapacity` now says that superseded records and then dead
letters are removed early when space must be reclaimed, and that no record is removed
or bounded. The service does not reclaim that space yet. Memory bounds stay with the
deployment, and the resident memory of PR 38's prototype, 8,191 MiB after ten seconds of
batch publishing (decision 0019's evidence), shows what an unbounded publisher costs.

Time is bounded less than shape. `--request-timeout-ms` bounds each handler and nothing
else, so a connection that sends nothing, or a request head that trickles in or never
completes, stays open; the [HTTP API](../reference/http-api.md#request-timeout) owns
that contract. No limit caps how many connections are open at once either, so a client
that can reach the listener can hold connections, descriptors and memory for as long as
it likes. The listener binds loopback by default; a proxy or firewall in front of an
exposed listener has to enforce these bounds. T38 looks for an existing way to close the
gap in the service.

## What is out of scope

What a caller does with the library's output, and what it passes in through the
effect traits it implements: an implementation that reads the clock or the network on
the library's behalf answers for its own sources.

## Reporting

See `SECURITY.md` at the repository root.

## Related pages

- [Architecture](architecture.md)
- [Maintain dependencies](../how-to/maintain-dependencies.md)
- [Quality gates](../reference/quality-gates.md)
- [Decision 0007](../decisions/0007-dependency-policy.md)
- [Decision 0019](../decisions/0019-service-runtime-tokio-and-http.md)
- [Decision 0024](../decisions/0024-quint-studio-machine.md)
- [Decision 0033](../decisions/0033-distributed-tracing-context-propagation.md)
- [Run Quint Studio](../how-to/run-quint-studio.md)
- [HTTP API](../reference/http-api.md)
