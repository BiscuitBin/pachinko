---
id: T71
title: "Review the distributed tracing research and decide what, if anything, to do with it"
status: todo
depends_on: [T69]
parallel_with: []
branch: ticket/t71-review-tracing-research
estimated_size: S
---

# T71: Review the distributed tracing research and decide what, if anything, to do with it

## Context

On 2026-12-15, answering "Merge PR #106?" in the question dialog, the maintainer cut `T69`
back to its research results and asked for this review ticket:

> "I'll review it first. I can go ahead and tell you that you should remove the the decisions
> and the explanations, and really just keep this limited to research results, and that's
> pretty much it. You can leave the follow-up ticket, and you can also create another ticket
> to review and consider what we want to do with the research results, but that's about it."

What there is to review:

- the survey in `docs/explanation/prior-art.md` ("Evidence for distributed tracing across
  queues and brokers");
- `.scratch/tickets/T69-distributed-tracing-research.md`'s hand-back (Stop 1–5 answers and spike
  record);
- the spike branch `spike/t69-trace-propagation` at `46b28f1` (`46b28f1a0420888a6dcb4c06c725b4b7120fc622`,
  evidence only, never merged);
- the withdrawn analysis page and decision text, readable with
  `git show 1bdc169:docs/explanation/distributed-tracing.md` and
  `git show 1bdc169:docs/decisions/0033-distributed-tracing-context-propagation.md`;
- the draft implementation ticket `.scratch/tickets/T70-trace-context-propagation.md`.

**Standing:** the 2026-12-12 and 2026-12-15 design answers are **input** to this review and
are **not settled decisions**. No option is presumed, and doing nothing is a real outcome.

## Goal

Put a short, verified review brief to the maintainer, record their decision on what (if
anything) to do with `T69`'s research, and update the handbook and `T70` to match — with no
new research, no code and no specification change.

## Non-goals

- No new research; no code, test, specification, Quint, double, `Cargo.toml` or `Cargo.lock`
  change; no merging or cherry-picking of `spike/t69-trace-propagation` (`b750c55..46b28f1`).

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `.scratch/tickets/T71-review-tracing-research.md` | ticket | Brief, reviews, maintainer decision, hand-back and `status:` |
| `.scratch/tickets/T70-trace-context-propagation.md`, `.scratch/tickets/README.md` | shared, own lines | `T71` `done`; `T70` revised to match an adopted design, or deferred/dropped |
| `docs/decisions/0033-distributed-tracing-context-propagation.md`, `docs/explanation/distributed-tracing.md`, `docs/decisions/README.md`, `docs/manifest.yml`, `docs/README.md` | shared, own lines, conditional | Written and registered only if Stop 1 asks for a decision record or explanation page (`0033` if still free on a fresh fetch) |
| `.scratch/tickets/T71-report/index.html` | review aid, removed (plan delta 2026-12-17) | Added for Stop 1 as a self-contained HTML visual report and removed under the Stop 1 ruling; last present at `5610d89` (`git show 5610d89:.scratch/tickets/T71-report/index.html`) |

## Steps

1. **Baseline.** Confirm the integration base ref (`origin/quint-spec` today, or
   `origin/main`), export `export T71_BASE="<confirmed-base-ref>"` (write `"${T71_BASE:?}"`
   at every ref use), create `ticket/t71-review-tracing-research` in its own worktree, put
   `$HOME/.cargo/bin` first on `PATH`, run `just initialize` (network, authorised) and
   `just check-toolchain`, then run `just check` untouched and quote its last line (stop if
   red).
2. **Verify evidence is readable.** Fetch `refs/heads/spike/t69-trace-propagation:refs/remotes/origin/spike/t69-trace-propagation`
   (network, authorised) and confirm `1bdc169` (both withdrawn blobs) and
   `46b28f1a0420888a6dcb4c06c725b4b7120fc622` are readable with `git cat-file -e` (**stop**
   if any is not).
3. **Re-read research and tree.** Read `docs/explanation/prior-art.md`, `T69`'s hand-back,
   both `1bdc169` files, `T70`, and whatever merged onto `"${T71_BASE:?}"` since `T69`;
   check whether `0033` is free on a fresh fetch of `"${T71_BASE:?}"`.
4. **Write a short brief in the hand-back:** what the research found, what the spike did
   and did not show, options A to E in one line each, what each costs, and the earlier
   2026-12-12 and 2026-12-15 answers as non-binding input.

   **Adversarial review** (`CONVENTIONS.md` §14, checkpoint `T71-1`, Codex Sol `gpt-6.2-sol`
   and Codex Astra `gpt-6-astra`, both lenses, read-only): check the brief against the
   research, `1bdc169`, `46b28f1` and the tree before stopping.
5. **Authorisation required (Stop 1):** ask the maintainer:
   1. Is trace propagation wanted now, later or not at all?
   2. If wanted, which option, and do the earlier answers stand?
   3. Does a decision record or an explanation page get written, and where?
   4. What happens to `T70` (proceed, revise or drop)?

   Quote the answer verbatim, dated, in the hand-back.
6. **Apply the answer.** Write a decision record only if the answer to question 3 asks for
   one (`0033` if still free on a fresh fetch), and an explanation page only if it asks for
   one, each where the answer says and starting from the `1bdc169` text re-read against
   `"${T71_BASE:?}"`. Register what is written in `docs/manifest.yml`, `docs/README.md` and
   `docs/decisions/README.md`. Revise `T70` and `.scratch/tickets/README.md` to match the answer to
   question 4; if the design is adopted without one of the two documents, drop `T70`'s
   checks that require it. If tracing is deferred or declined, record that and set `T70`'s
   status and text to match.
7. **Close.** Fetch `"${T71_BASE:?}"` by exact ref (network, authorised) and merge it.
   Commit the candidate and run the closing **Adversarial review** (`CONVENTIONS.md` §14,
   `T71-2`, Sol + Astra, both lenses) over it, and apply valid fixes. While still `todo`,
   run `prek run shell-fences --files .scratch/tickets/T71-review-tracing-research.md
   .scratch/tickets/T70-trace-context-propagation.md --verbose` and quote a nonzero count of fences
   checked, again after any later fence edit, because the lint skips a `done` ticket. Then
   set `status: done` here and in `.scratch/tickets/README.md`, commit, run Verification and quote
   its output headed by that commit. **Authorisation required:** pushing and opening the
   pull request are each asked for separately.

## Acceptance criteria

- `1bdc169` (with both withdrawn files) and `46b28f1` were readable; `46b28f1` was never
  merged; no protected path changed against `"${T71_BASE:?}"`.
- Brief reviewed (`T71-1`), Stop 1 answered and quoted dated, handbook and `T70` aligned
  with the answer, closing review `T71-2` ran, Verification exited `0`, `just check` ends
  `All checks passed and the worktree is unchanged.`, and `git status --short --untracked-files=all`
  is empty.

## Verification

Export `T71_BASE` (no default). Uses POSIX `grep`/`awk` (never `rg` or `\b`).

```bash
set -o pipefail
fail=0
: "${T71_BASE:?set T71_BASE to the integration base ref confirmed at step 1}"
mkdir -p ai_tmp || fail=1
rm -f ai_tmp/t71-just-check.txt ai_tmp/t71-range-commits.txt ai_tmp/t71-base-t69.txt || fail=1
just check-toolchain; rc=$?; echo "check-toolchain: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi
just check-docs; rc=$?; echo "check-docs: exit $rc"; if [ "$rc" -ne 0 ]; then fail=1; fi
shallow=$(git rev-parse --is-shallow-repository); shallow_rc=$?
echo "shallow: '${shallow}' (exit $shallow_rc, want false)"
if [ "$shallow_rc" -ne 0 ] || [ "$shallow" != false ]; then fail=1; fi
git merge-base --is-ancestor "${T71_BASE:?}^{commit}" HEAD; rc=$?; echo "base is ancestor of HEAD: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
git show "${T71_BASE:?}:.scratch/tickets/T69-distributed-tracing-research.md" >| ai_tmp/t71-base-t69.txt; t69_rc=$?
awk 'NR==1{if($0!="---"){b=1;exit 1}next} $0=="---"{c=1;exit 0} /^status:/{if(s){b=1;exit 1}s=1;v=substr($0,8);if(v!~/^[ \t]+/){b=1;exit 1}sub(/^[ \t]+/,"",v);sub(/[ \t]+$/,"",v)} END{exit (b||!c||!s||v!="done")}' ai_tmp/t71-base-t69.txt
t69_done_rc=$?; echo "T69 done on base: show=$t69_rc status=$t69_done_rc"
if [ "$t69_rc" -ne 0 ] || [ "$t69_done_rc" -ne 0 ]; then fail=1; fi
grep -E -q '^\| T69 \|.*\| done \|$' .scratch/tickets/README.md; rc=$?; echo "T69 README done: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
for obj in 1bdc169 1bdc169:docs/explanation/distributed-tracing.md 1bdc169:docs/decisions/0033-distributed-tracing-context-propagation.md 46b28f1a0420888a6dcb4c06c725b4b7120fc622; do
  git cat-file -e "$obj"; rc=$?; echo "readable ${obj}: exit $rc"
  if [ "$rc" -ne 0 ]; then fail=1; fi
done
for spike_commit in adf467009fe18c58e84822478acb07619cb423c5 46b28f1a0420888a6dcb4c06c725b4b7120fc622; do
  git merge-base --is-ancestor "$spike_commit" HEAD; head_rc=$?
  git merge-base --is-ancestor "$spike_commit" "${T71_BASE:?}^{commit}"; base_rc=$?
  echo "spike ${spike_commit} not ancestor (HEAD=$head_rc, base=$base_rc; want 1,1)"
  if [ "$head_rc" -ne 1 ] || [ "$base_rc" -ne 1 ]; then fail=1; fi
done
protected=(docs/specs crates quint double Cargo.toml Cargo.lock)
git diff --quiet "${T71_BASE:?}...HEAD" -- "${protected[@]}"; rc=$?; echo "protected net diff: exit $rc"
if [ "$rc" -ne 0 ]; then fail=1; fi
git rev-list "${T71_BASE:?}..HEAD" >| ai_tmp/t71-range-commits.txt; range_rc=$?
if [ "$range_rc" -ne 0 ] || [ ! -s ai_tmp/t71-range-commits.txt ]; then fail=1; fi
hits=0
while IFS= read -r commit_id; do
  parent_line=$(git rev-list --parents -n 1 "$commit_id") || { hits=$((hits + 1)); continue; }
  read -r -a parents <<< "$parent_line"
  if [ "${#parents[@]}" -eq 2 ]; then
    touched=$(git diff-tree -r --name-only --no-commit-id "$commit_id" -- "${protected[@]}") || { hits=$((hits + 1)); continue; }
    if [ -n "$touched" ]; then echo "protected hit ${commit_id}: ${touched}"; hits=$((hits + 1)); fi
  else
    matched=no
    for parent_id in "${parents[@]:1}"; do
      if git merge-base --is-ancestor "$parent_id" "${T71_BASE:?}^{commit}" && git diff --quiet "$parent_id" "$commit_id" -- "${protected[@]}"; then matched=yes; fi
    done
    if [ "$matched" = no ]; then echo "protected merge hit ${commit_id}"; hits=$((hits + 1)); fi
  fi
done < ai_tmp/t71-range-commits.txt
if [ "$range_rc" -eq 0 ] && [ "$hits" -eq 0 ]; then echo "protected commits empty: exit 0"; else echo "protected commits empty: exit 1 (hits=$hits)"; fail=1; fi
just check 2>&1 | tee ai_tmp/t71-just-check.txt; rc=$?; echo "just check: exit $rc"
last_line=$(tail -n 1 ai_tmp/t71-just-check.txt)
if [ "$rc" -eq 0 ] && [ "$last_line" = 'All checks passed and the worktree is unchanged.' ]; then echo "just check final line: exit 0"; else echo "just check final line: exit 1"; fail=1; fi
status_out=$(git status --short --untracked-files=all); status_rc=$?
if [ "$status_rc" -eq 0 ] && [ -z "$status_out" ]; then echo "worktree clean: exit 0"; else echo "worktree clean: exit 1"; fail=1; fi
echo "verification aggregate: exit $fail"
exit "$fail"
```

## Open points

- Stop 1 was ruled on 2026-12-18 and applied at step 6; step 7 close-out (`T71-2` review,
  `prek run shell-fences`, `status: done` and Verification) remains pending for the
  manager.

## Hand-back notes

### Steps 1–3 — Baseline, evidence check and plan delta (at `6bde9f7`, 2026-12-17)

- **Integration base:** `T71_BASE=origin/quint-spec` at `6bde9f7`
  (`6bde9f775526172fac3fdf02f25b537ccc67b59b`).
- **Baseline (manager-run locally on 2026-12-17 at `6bde9f7` on the untouched worktree):**
  `just initialize` exit `0`, `just check-toolchain` exit `0`, `just check` exit `0`, last
  line `All checks passed and the worktree is unchanged.`
- **Evidence readable and non-merge check (at `6bde9f7`):** `git cat-file -e` exited `0`
  for `1bdc169`, `1bdc169:docs/explanation/distributed-tracing.md`,
  `1bdc169:docs/decisions/0033-distributed-tracing-context-propagation.md` and
  `46b28f1a0420888a6dcb4c06c725b4b7120fc622` (`origin/spike/t69-trace-propagation`, never
  merged). Decision number `0033` is still free on `6bde9f7`
  (`docs/decisions/README.md:127-128` reserves the number for `T69` and names `0037` as the
  next decision).
- **Plan delta (2026-12-17, updated 2026-12-18):** ahead of Stop 1, the maintainer asked
  for a self-contained HTML visual report at `.scratch/tickets/T71-report/index.html`,
  which was added to `## Files touched`, opened for Stop 1, and removed under the Stop 1
  ruling (last present at `5610d89`, readable with
  `git show 5610d89:.scratch/tickets/T71-report/index.html`). Stop 1 also added two
  follow-up questions beside the ticket's four questions: how the specification should
  express carried context, and which byte and character limits apply.

### Step 4 — Review brief (revised after `T71-1` rounds 1 & 2)

The visual report with line-level citations, fixed fifteen-system and six-standard
matrices, sequence diagrams and lifecycle cards is preserved at
`git show 5610d89:.scratch/tickets/T71-report/index.html` (removed from the working tree
under the Stop 1 ruling).

#### What the research found (`docs/explanation/prior-art.md`, read 2026-12-11)

- **Six standards:** `W3C Trace Context` (Level 1 Recommendation and Level 2 Candidate
  Recommendation) is the sole stable format. Version `00` `traceparent` is 55 ASCII
  characters (52 lowercase hexadecimal digits and 3 hyphens, forbidding version `ff` and
  all-zero identifiers) plus optional `tracestate`. HTTP receivers must ignore an invalid
  `traceparent` and discard `tracestate`, whereas an invalid `tracestate` leaves
  `traceparent` intact, and Section 7.2 warns that naively trusting `sampled=1` on a
  public API invites denial of service. `W3C Baggage` (Candidate Recommendation Snapshot)
  sets a propagation minimum of 64 members and 8,192 bytes (not a cap) and should be
  stripped or kept free of sensitive data across trust boundaries. The `W3C AMQP` and
  `MQTT` drafts were abandoned on 2025-11-04 (`"DO NOT USE"`). OpenTelemetry messaging
  conventions (`Development`; Trace SDK defaults `LinkCountLimit=128` and
  `ParentBased(root=AlwaysOn)` are `Stable`, logging at most once per span on drops)
  separate creation context (immutable if possible, with `create` giving each batch
  message its own context) from transport hops, default to span links (`settle` may link),
  and left attribute names unrecorded. `CloudEvents` (unversioned) is not intended to
  replace protocol headers; in multi-hop transmission it carries the starting trace in
  `ce-traceparent` or the chosen event format's envelope (JSON being one).
- **Fifteen split queues and brokers (`9` `Second reader` and `12` `One reader` across 21
  rows; nothing external was run; absence means not found, not proven absent):** none of
  the 15 systems was found to enable OpenTelemetry client spans by default (`Google Cloud
  Pub/Sub` Java default not verified), and only `Temporal` (1 of 15, off by default) was
  found emitting OpenTelemetry server spans (`Pub/Sub` managed not verified; `Azure
  Service Bus` not found). `NATS` (`ADR-41`, which stopped mutating `traceparent` in
  `v2.14.0`) and `AWS SNS` Active Tracing (with X-Ray permission) emit opt-in non-OTel
  server traces. Four systems are carrier-only (`Kafka`, `Celery`, `Sidekiq` and `Oban`,
  excluding categories `(b)`, `(c)`, `(d)` and `(f)` only); eight have opt-in official
  client OpenTelemetry support (six with messaging propagation shown; `NATS .NET` not
  verified, `go-redis` command and dial spans only); nine have separate contrib
  integrations (`RabbitMQ AMQP 1.0` not verified); and seven have non-OTel tracing. Every
  system with end-to-end propagation separates the carrier from the application body
  (`Redis Streams` has flat entries with no official entry propagation found, and no
  body-wrapping precedent was found). No separate proprietary backend was found on the
  pages read for `BullMQ`, `River`, `Oban` or `Sidekiq` Pro and Enterprise. Whether the
  broker reads trace context is unestablished for most rows (`SQS` documents an X-Ray
  format only, with invalid handling unrecorded and linked traces coming from X-Ray SDKs;
  `NATS` can trigger on the sampled bit; `SNS` passes X-Ray through with parsing not
  established), and batch or redelivery linking is mostly unrecorded.

#### What the spike did and did not show (`spike/t69-trace-propagation`, `b750c55..46b28f1`)

- **Showed:** Option C across the HTTP routes and owner task with zero edits to
  `actor.rs`, zero new `libpachinko` dependencies or effect traits, and zero new runtime
  dependencies (development dependencies `opentelemetry` and `opentelemetry_sdk 0.31.0`
  pulled duplicate `getrandom 0.3.4` beside `0.4.3`). The spike asserted publish-pull-ack,
  queued supersede, first deferral with a lease read, release redelivery, a mixed
  `k1`/`k3` batch alongside a separate HTTP hop, a no-context control, and a W3C-invalid
  `400` refusal after `413 payload_too_large`.
- **Did not show and defects:** the spike measured no throughput or resident memory (any
  throughput claim is an inference from Decision `0019`'s logging measurement, not spans),
  and did not test shed retention (`K12`), lapse, deferred supersede (`K14`), an untraced
  winner over a traced loser (`K14`), an `equal_rank` batch row, future versions
  (`01`–`fe`), or linked batch `send` and transport spans (`M12`). The spike accepted a
  nested `trace_context` JSON array and `"tracestate": null` (`T69:3080-3086`). It also
  surfaced `K15` (`PocketRecords` default `*_with_trace` methods silently discarding
  context), Lesson 3 (Clippy's five-argument limit), `K06` (ambient-context fallback on a
  rejected reply), and `K05` (`opentelemetry_sdk 0.31.0` dropping the whole context on
  version-`00` flags above `02` and vendor state on `tracestate` parse errors).

#### Options A–E, Nothing Now, and what each costs

Origins are caller-asserted on an unauthenticated API regardless of validation. Under
every variant, consumers must extract against an empty context and treat failure as no
origin: strict Option C stores version-`00` flags `03` verbatim, which
`opentelemetry_sdk 0.31.0` rejects, so strict validation does not prevent `K06` either
(`T70` draft at `6bde9f7`, lines 125–135). Aggregate memory remains unbounded under
`NeverRefusedForCapacity` across Option C and Option B (about 541 MiB of raw trace text
at one million live 567-byte versions). No shed reader exists today (`pachinko.allium`
open question 2, deferred `T39`, no HTTP shed route), so keeping context on shed entries
buys nothing usable until `T39` lands and early reclaim can end it before decay; the
three shed choices are retaining both fields (567 or 640 bytes), retaining `traceparent`
only (55 or 128 bytes, about 90 or 80 percent less), or dropping on shed (0 bytes). The
complete merit order across options A to E is Option C first (with Option E identical for
the minimum viable product), then Option B, then Option A, then Option D; Nothing now is
the zero-change baseline.

| Option | One-line summary | Cost |
| --- | --- | --- |
| **Nothing now** *(baseline)* | Defer or decline tracing; asks nothing of clients. | Zero repository, wire, dependency or memory cost; no queue-level trace propagation today (`trace_context` can be added later). |
| **A — Inside `payload`** *(#3)* | Opt-in callers wrap context inside base64 `payload` (CloudEvents JSON already exists). | Zero repository changes; opt-in callers pay `--max-payload-bytes` space and envelope handling; trace identifiers survive inside shed `payload` bytes and need decoding. |
| **B — Metadata map** *(#2)* | Bounded per-version `metadata: map<string, string>`, with no broker spans. | Full cross-layer change with zero new crates; opens general caller metadata on an unauthenticated API (reserved prefixes, larger caps, baggage and privacy risk). |
| **C — W3C `trace_context`** *(#1)* | Per-version JSON `{traceparent, tracestate}`, shape and cap errors answering `400`, with no broker spans; carries what a standard propagator needs (the consumer's SDK still decides). W3C-invalid sub-choice: (1) Lean C (store verbatim within Stop 1 caps: `traceparent` up to 128 bytes of printable ASCII `0x20`–`0x7E` with no tab, `tracestate` up to 512 bytes of printable ASCII `0x20`–`0x7E` and tab `0x09`); (2) Drop-to-none (invalid `traceparent` drops both; invalid `tracestate` drops only itself); (3) Strict `400` (publish-time feedback at the cost of rejecting an entire batch). | Specification, `libpachinko`, `double/`, HTTP routes, scenario catalog and handbook (plus Quint unless composite shape `(iii)` is chosen, and a W3C parser only for drop-to-none or strict `400`); zero new crates or effect traits. |
| **D — C + service spans** *(#4)* | Option C plus opt-in pachinko OpenTelemetry spans (D1 service-only from pure outcomes; D2 a new `libpachinko` effect trait). | Option C plus OpenTelemetry crates (`getrandom` duplication), CLI flags, an unauthenticated sampling denial-of-service surface and a Decision `0019` benchmark. D2 is allowed by `AGENTS.md` invariant 2, but adds a decision record, fake, adapter, ban fixture, coupling and an observer call in the owner's serialized path. |
| **E — C + pluggable hook** *(staged C)* | Identical to Option C for the minimum viable product until a feature exists; later adds D1 behind a Cargo feature and flag (E1) or an observer trait (E2). | Option C cost now; once E1's feature exists, it carries CI feature-matrix and lockfile OpenTelemetry-crate costs even when disabled. |
| **Bare single identifier** *(literal leaning)* | One bare trace identifier or span identifier per version, with no broker spans. | Nearly Option C's cross-layer footprint. A bare span identifier gives neither trace lookup nor a span link. A bare trace identifier is a fair choice for trace lookup alone (giving up span links and any way to add one later without a second field), and sits below Option A if the minimum viable product wants OpenTelemetry span links. |

#### Verdict on the maintainer's leaning

Maintainer leaning (non-binding): *"For the MVP, I'm especially interested in mostly
treating Pachinko as a transport, and therefore I suspect we may simply just transmit and
carry through the necessary correlation ID, i.e., the otel trace or span ID."*

- **Transport carry-through with no broker spans:** this matches the prior art, where
  none of the 15 surveyed systems was found to enable OpenTelemetry client spans by
  default, only one server (`Temporal`, off by default) was found emitting OpenTelemetry
  spans, every end-to-end system separates the carrier from the application body, and
  broker context reading is unestablished for most rows.
- **Bare identifier versus full W3C `traceparent` and `tracestate`:** Stop 1 decides
  between trace-identifier lookup alone (where a bare trace identifier works, while a
  bare span identifier gives neither lookup nor a link) and OpenTelemetry span links
  (whose minimum is a trace-identifier and span-identifier pair, with W3C `traceparent`
  and optional `tracestate` as the standard encoding, while the consumer's SDK still
  decides).
- **Option C's sub-choice for W3C-invalid values (Lean C, then Drop-to-None, then Strict
  `400`):** shape and cap errors answer `400` under all three settings, and W3C's rule to
  ignore an invalid `traceparent` is a precedent from HTTP headers. Because strict `400`
  cannot prevent `K06`, its only merit is publish-time feedback weighed against blocking
  an entire batch over an optional field. Lean C is the first choice because it alters
  nothing, needs no W3C parser and behaves as a transport; drop-to-none is second; and
  strict `400` is third. Reviewers split (Astra favoured Lean C, Sol favoured
  drop-to-none, and neither chose strict `400`); strict `400` wins only if valid tracing
  becomes a condition of publishing, and drop-to-none if consumers fail on bad values.
  Nothing now is the zero-change baseline if tracing waits.
- **Wire, lifecycle and specification minimalism:** an HTTP `traceparent` header fails
  alone because proxies rewrite hops, `POST /records` defaults to 1,000 rows (not a hard
  maximum), pull and uncapped lease reads return many records, and trace bytes sit
  outside `--max-payload-bytes` and inside `--max-body-bytes`. The refusal order is
  `413 body_too_large`, then JSON shape `400`, then `413 payload_too_large`, and then
  syntax or bounds `400`; and a `200` from `GET /consumers/{consumer_id}/lease` does not
  prove a lost pull took effect. Requeue keeps `O_A` only when an unsettled record has no
  deferred successor. `T69`'s draft client link policy (not something pachinko does
  today) merges links only when both origin and per-row attributes match, caps them in
  order and records total and dropped counts, while each `process` span carries at most
  one origin link (`OTEL_SPAN_LINK_COUNT_LIMIT=0` drops even that). In `pachinko.allium`,
  adding fields alone misses rules: publish, defer, supersede (including A held with B
  deferred and C replacing B), lease-end, both pull paths, `Consuming`,
  `HeldCopiesAgree`, `OldestSlotNewestPayload` and `HeldSetStableUntilLeaseEnds` must
  bind origin to the version. Inference `(iii)` (stating composite opaque version content
  at `pachinko.allium:85`) reduces Allium edits and skips Quint changes while keeping the
  same wire contract (both publish inputs, both record replies, `double/`, catalog
  scenarios and `PocketRecords` returning the full losing version), trading away separate
  `plan-spec` trace obligations and per-field shed rules. `quint/pachinko.qnt` models
  queued supersede and stale shedding (`493-518` and `1041-1097`), but not `QM06` through
  `QM09` (ack, nack, dead letters, deferral, held supersede, lapse and decay at lines
  `38-54`), so Quint proves nothing about held-A and deferred-B today.

#### Earlier 2026-12-12 and 2026-12-15 answers (non-binding input)

- **2026-12-12 (`T69` Stop 4) and 2026-12-15 (`T69-2`):** the earlier answers selected
  Option C now (with future service spans as a separate E1 decision), per-version
  attachment retaining both fields on shed, six worked cases and the draft batch link
  policy, JSON-only origin with `400` on malformed values, ignored HTTP headers, no
  Baggage, verbatim storage with local caps (55 bytes for version `00`, 128 bytes for
  future versions with printable ASCII and tab in future suffixes, and 512 bytes / 32
  members for `tracestate`), explicit `"tracestate": null` refused `400`, route `400`
  after `413 payload_too_large` with no new specification refusal, uncapped lease reads,
  Decision `0033`, and one vertical `T70` after `T60` (leaving `T71` unused at that
  time).

#### What was stale since `T69` (`9fd59fc..6bde9f7`, read at step 4 before Stop 1)

- **`T60` (`done`, Decision `0030`) and `T72` (`done`):** `PUT /records/{*name}`,
  `InvalidRecordName`, `pocket_key` on `ack` and `nack`, `tests/record_names.rs` (rather
  than `--test http`), catalog `S117` (115 rows), and `JsonObject<T>` refusing non-object
  request bodies and batch rows (answering the draft `T70`'s positional-array detail,
  though `T72` did not cover a nested `trace_context` object) all landed. The pre-Stop-1
  draft of `T70` and the withdrawn `1bdc169` texts still treated `T60` (and `T52` in
  `distributed-tracing.md`) as pending, and `1bdc169` also said `T71` was unused (while
  `T70` already depended on `T71`).
- **`T67` (Decision `0031`), `QM23` (`T81` open), `T68` (Decision `0028` amended), `T78`
  and `T87` (Decision `0036`), all `done`:** `quint/verify.txt` sets `mutant-shards=4`
  (27 CI legs rather than 3 and 26), cut by `quint/costs.txt` under 1170 seconds (`T81`
  tracks `qm23`'s margin); `just quint-needed` landed (the pre-Stop-1 `T70` still called
  `T68` `todo`); `T78` landed double configuration checks; and `T87` moved tickets to
  `.scratch/tickets/` (`1bdc169` still cited `tickets/`).

#### Adversarial review record (`T71-1`, `CONVENTIONS.md` §14)

- **Round 1 (at `627a7d0`):** Codex Sol (`gpt-6.2-sol`) and Codex Astra (`gpt-6-astra`)
  each ran both lenses (`conformance` and `breakage`), read-only, over the review brief
  and visual report. Twenty-nine valid fixes (`F1`–`F29`) were applied at `f6435c7`.
- **Round 2 (over `627a7d0..f6435c7`):** Codex Sol ran the `conformance` lens and Codex
  Astra ran the `breakage` lens, read-only. Fourteen valid fixes (`G1`–`G14`) were
  applied across `.scratch/tickets/T71-review-tracing-research.md` and the visual report
  at `5610d89` (`git show 5610d89:.scratch/tickets/T71-report/index.html`). Review
  changed the brief's ranking: strict `400` was first until round 2 showed that it does
  not prevent `K06`, after which carry-untouched (`Lean C`) moved to first choice.
- **Triage and verdict files:** triage ran inline by the manager at size `S`, with one
  finding (`Sol C18`) sent to a separate subagent and found mostly invalid. Verdicts sit
  at `ai_tmp/review/T71-1/verdicts.md` and `ai_tmp/review/T71-1-2/verdicts.md` on the
  manager's machine.
- **Gate runs (manager-run locally):** green at `627a7d0`, `f6435c7` and `5610d89`, each
  with `just check-docs` exit `0`, `just check` exit `0`, and last line
  `All checks passed and the worktree is unchanged.`

### Stop 1 — Maintainer's ruling (2026-12-18)

The maintainer ruled on 2026-12-18 in the question dialog after opening the visual report
at `5610d89` (`git show 5610d89:.scratch/tickets/T71-report/index.html`). Every answer
below is quoted verbatim; `"(Recommended)"` marks the option the manager suggested.

| Question | Maintainer's answer (2026-12-18) | Description ruled on |
| --- | --- | --- |
| Q1: "Is carrying trace context through pachinko wanted now, later or not at all?" | `"Now, for the MVP (Recommended)"` | Carry trace context through pachinko for the minimum viable product. |
| Q2: "If wanted, which design?" | `"Carry untouched (Recommended)"` | "Option C as a pure transport, closest to your leaning. Only JSON shape, length and safe characters are checked; the rest is stored and returned as sent. Your earlier answers stand, except strict 400 for W3C-invalid values. Preferred by the builder, reviewer Astra and me." |
| Q3: "What gets written down, and does the visual report stay in the merged change?" | `"Decision 0033 only (Recommended)"` | One short record in `docs/decisions/`, no explanation page, and the visual report is removed before the merge. |
| Q4: "What happens to T70, the draft implementation ticket?" | `"Revise it in T71 (Recommended)"` | Revise `.scratch/tickets/T70-trace-context-propagation.md` in `T71` to match the ruling and base `6bde9f7`. |
| Follow-up 1: "How should the specification express the carried context?" | `"One unit with the payload (Recommended)"` | "The specification says a version's opaque content is its payload bytes plus the optional context sent with them. The existing rules then move both together everywhere, superseded and dead-letter entries included, as you answered before. No Quint change. Catalog scenarios must pin the behaviour, as the checker plans no separate tests for it." |
| Follow-up 2: "Which limits apply to the carried values?" | `"128 and 512 bytes (Recommended)"` | "traceparent: 1 to 128 bytes of printable ASCII. tracestate: up to 512 bytes of printable ASCII and tab. Nothing is parsed. 512 is the least that W3C says should be propagated." |

### Step 6 — Applying the ruling

- Wrote `docs/decisions/0033-distributed-tracing-context-propagation.md` (status
  `accepted, not yet implemented`, ruled 2026-12-18 under `T71`, landed by `T70`) and
  registered it in `docs/manifest.yml`, `docs/README.md` and `docs/decisions/README.md`
  (table row, numbering paragraph, and removing the `0033` reservation while keeping the
  next decision number at `0037`).
- Revised `.scratch/tickets/T70-trace-context-propagation.md` (re-estimated `M`, `status:
  todo`, `depends_on: [T60, T71]`) and `.scratch/tickets/README.md` (`T70` row and
  dependency prose only; `T71` stays `todo` and no other row changed) to match Decision
  `0033` and base `6bde9f7`.
- Removed `.scratch/tickets/T71-report/index.html` with `git rm` (last present at
  `5610d89`, readable with `git show 5610d89:.scratch/tickets/T71-report/index.html`).
- `MANAGER TO RUN:` `just check-docs`, `just check`,
  `prek run shell-fences --files .scratch/tickets/T71-review-tracing-research.md .scratch/tickets/T70-trace-context-propagation.md --verbose`,
  and step 7 close-out (`T71-2` review and Verification) before setting `status: done`.
