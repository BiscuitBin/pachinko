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
| `.scratch/tickets/T71-report/index.html` | new, review aid (plan delta 2026-12-17) | Self-contained HTML visual report of `T69`'s prior-art patterns, standards, options A–E and the maintainer's leaning for Stop 1 (removal vs retention decided inside Stop 1 question 3; recommended not to keep in the merged change) |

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

- **Stop 1 questions:** whether trace propagation is wanted (now, later or not at all),
  which option, whether the earlier answers stand, whether a decision record or explanation
  page is written, and whether `T70` proceeds, is revised or is dropped.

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
  merged). Decision number `0033` is still free on `6bde9f7` (`docs/decisions/README.md`
  reserves `0033` for `T69`; next free number is `0037`).
- **Plan delta (2026-12-17):** the maintainer asked for a self-contained HTML visual report
  of the prior-art patterns and options at `.scratch/tickets/T71-report/index.html` ahead of
  Stop 1. Added that path to `## Files touched` above; Stop 1 question 3 will decide whether
  the report stays in the merged change (recommended: do not keep it in the merged change).

### Step 4 — Review brief

Full visual breakdown with line-level citations, the 15-system and 6-standard matrices,
sequence diagrams and option comparisons: `.scratch/tickets/T71-report/index.html`.

#### What the research found (`docs/explanation/prior-art.md`, read 2026-12-11)

- **Six standards:** `W3C Trace Context` (Level 1 Recommendation; Level 2 CR Draft) is the
  sole stable wire format (`55`-byte version `00` `traceparent` plus optional `tracestate`;
  Section 7.2 warns naive `sampled=1` trust on public APIs invites DoS). `W3C Baggage` (CR
  Snapshot; up to `8,192` B / `64` members) is same-trust-boundary only and may carry PII.
  `W3C Trace Context AMQP` and `MQTT` were abandoned on 2025-11-04 (`"DO NOT USE"`).
  `OpenTelemetry messaging semantic conventions` (`Development`; `Trace SDK` `LinkCountLimit=128`
  and `ParentBased(root=AlwaysOn)` are `Stable`) separate per-item creation context from
  transport hops and default to span links; required/recommended attribute names were not
  recorded. `CloudEvents` distributed-tracing extension (unversioned) reinforces separating
  starting-trace `ce-traceparent` from per-hop HTTP `traceparent`.
- **Fifteen split queues and brokers (`9` `Second reader`, `12` `One reader` across all 21
  rows; nothing external installed or run):**
  - `0 / 15` enable OpenTelemetry client spans by default.
  - `1 / 15` found emitting server/broker OTel spans (`Temporal`, off by default; Google
    Cloud Pub/Sub managed service `not verified`; Azure Service Bus managed service
    `not found`). `NATS JetStream` (`ADR-41`, no longer mutating `traceparent` since
    `v2.14.0`) and `AWS SNS` Active Tracing emit opt-in non-OTel server traces.
  - `4 / 15` are carrier-only (`Apache Kafka`, `Celery`, `Sidekiq`, `Oban`); `8 / 15` have
    opt-in official client OTel (`6 / 15` with messaging propagation shown; `NATS .NET`
    propagation `not verified`, `go-redis` emits command/dial spans only); `9 / 15` have
    separate contrib (`RabbitMQ AMQP 1.0` `not verified`); `7 / 15` have non-OTel tracing.
  - Every system with end-to-end propagation stores trace context in a slot kept apart from
    the application body (`Redis Streams` is the exception, with flat field-value entries
    and no official entry propagation found). No paid/Pro edition read (`BullMQ Pro`,
    `River Pro`, `Oban Pro`, `Sidekiq Pro/Enterprise`) added a separate proprietary tracing
    backend.
  - Batch and redelivery linking details were recorded only where cited sources stated them
    (`River`, `Celery`, `Sidekiq`, `Oban`, `AWS SQS` `SendMessageBatch`), leaving most rows
    `not recorded` on that axis.

#### What the spike did and did not show (`spike/t69-trace-propagation`, `b750c55..46b28f1`)

- **Showed:** Option C end-to-end propagation across `pachinko`'s HTTP router and owner task
  with zero edits to `crates/pachinko/src/actor.rs`, zero new `libpachinko` dependencies or
  effect traits, and zero new runtime dependencies (`opentelemetry 0.31.0` and
  `opentelemetry_sdk 0.31.0` dev-only in `crates/pachinko`, pulling a duplicate
  `getrandom 0.3.4` beside `0.4.3`). Separate publisher/consumer `InMemorySpanExporter` runs
  asserted publish-pull-ack, queued supersede, `DeferBehindHeldVersion` isolation (`O_A`
  held vs `O_B` deferred across pull and lease read), release redelivery (one unchanged
  origin, two linked processing spans), mixed-context batch publish/pull, no-context
  control, HTTP-header non-fallback, and W3C-invalid `400` after `413 payload_too_large`.
- **Did not show:** production throughput or RSS overhead (Decision `0019` unmeasured); shed
  and dead-letter retention (`K12`, never exercised); superseding an already-deferred
  version while held or untraced winners across all three paths (`K14`); future-version
  `traceparent` (`01`–`fe`), `> 128` batch origins, or array / `"tracestate": null`
  rejection (`M01`); nor linked batch `send` (`CLIENT`) or transport-timing spans (`M12`).
  Also exposed `PocketRecords` 5-argument clippy friction (`K15`) and
  `opentelemetry_sdk 0.31.0`'s stricter extraction (`K05`: version-`00` flags `> 02` drop
  the whole context; `tracestate` parse errors drop vendor state while preserving
  `trace_id`/`span_id`).

#### Options A–E, the maintainer's leaning, and what each costs

| Option | One-line summary | Cost |
| --- | --- | --- |
| **A — None** | Callers wrap trace context inside opaque base64 `payload`. | Zero repo changes; consumes `--max-payload-bytes`, forces a custom cross-language envelope codec, hides trace IDs from future shed inspection. |
| **B — Bounded metadata map** | Optional per-version `metadata: map<string, string>`, no broker spans. | Full cross-layer change (spec, Quint, `libpachinko`, `double/`, HTTP, catalog, docs); zero new crates; opens general caller metadata on an unauthenticated API under `NeverRefusedForCapacity` (reserved keys, larger caps, baggage/PII risk). |
| **C — Structured W3C `trace_context`** | Optional per-version JSON `{traceparent, tracestate}`, W3C-validated (`400`), retained on shed, no broker spans. | Same cross-layer footprint as B plus W3C validator (`thiserror`) and `Version` struct in `libpachinko`; zero new crates or effect traits; W3C-only; no pachinko-internal spans. |
| **Lean / Opaque C** *(closest faithful match to leaning)* | Same two optional per-version strings (`traceparent`, `tracestate`) stored uninterpreted within byte/header-safe ASCII caps (optional drop on shed), no broker spans. | Same spec/Quint/library/double/HTTP field footprint as C, minus the W3C grammar parser (and minus shed fields if dropped); loses publish-time `400` feedback on malformed context (W3C consumers drop invalid values silently). |
| **D — C + service spans now** | Option C plus opt-in pachinko HTTP/queue OTel spans (**D1** service-only from pure outcomes; **D2** new `libpachinko` effect trait). | Option C plus OTel/OTLP crates (`getrandom` duplication), CLI flags, hot-path/sampling DoS surface on an unauthenticated API, Decision `0019` benchmark; D2 also requires Decision `0003`/`0008` bans and fixture. |
| **E — C + pluggable hook** *(found by research)* | Option C carrier first; opt-in D1 spans later behind Cargo feature + runtime flag (**E1**) or service observer trait (**E2**). | Option C cost now; future separate decision adds feature-matrix CI work, lockfile OTel crates and benchmark gate. |
| **Literal single ID** *(literal reading of leaning)* | Carry only a bare trace ID or bare span ID per version, no broker spans. | Nearly Option C's cross-layer footprint, while breaking standard W3C / OpenTelemetry propagation (consumers cannot build a span link or parent from one ID alone). |

#### Verdict on the maintainer's leaning

Maintainer leaning ahead of Stop 1 (non-binding input): *"For the MVP, I'm especially
interested in mostly treating Pachinko as a transport, and therefore I suspect we may simply
just transmit and carry through the necessary correlation ID, i.e., the otel trace or span
ID."*

- **Transport carry-through, no broker spans — strong match:** aligns with prior art
  (`0 / 15` default-on OTel clients; `1 / 15` server OTel spans, off by default; every
  end-to-end system separates context from payload) and protects `libpachinko` purity and
  owner-task throughput.
- **One bare ID ("trace or span ID" alone) — insufficient for OTel:** standard W3C Trace
  Context / OpenTelemetry span linking requires all four fields of `traceparent`
  (`version-trace_id-parent_id-trace_flags`, `55` B for v00; all-zero IDs forbidden) plus
  optional `tracestate`. Neither a trace ID alone nor a span ID alone builds a valid remote
  `SpanContext`.
- **HTTP `traceparent` header alone — insufficient:** proxies rewrite per-hop headers,
  `POST /records` batches up to `1,000` rows from mixed or absent origins, and pull/lease
  replies return many records in one JSON response.
- **Specification minimalism:** `payload` and `held_payload` already follow every version
  path in `docs/specs/pachinko.allium` and `quint/pachinko.qnt`, so optional fields beside
  them are mechanical. Option A is the only zero-change option across the whole repository;
  packing a separate HTTP JSON field into opaque `Payload` inside `crates/pachinko` alone
  skips spec/Quint/`libpachinko`/`double/` edits only by hiding wire behaviour from
  `pachinko.allium` (invariant 1) and leaking binary framing into `libpachinko::Payload`.
- **Merit ranking (effort stated as cost, never the reason):** **1. Option C** (with
  **Lean/Opaque C** right beside it, and **Option E1** preserved as an additive future path)
  -> **2. Option B** -> **3. Option A** -> **4. Option D** (D1 over D2); **bare single ID**
  ranks below Option A on OTel interoperability.

#### Earlier 2026-12-12 and 2026-12-15 answers (non-binding input)

Withdrawn from settled status on 2026-12-15 and presented only as input to Stop 1:

- **2026-12-12 (Stop 4 of `T69`):** Option C now (future spans = separate E1 decision);
  per-version attachment retaining both `traceparent` and `tracestate` on shed; six worked
  cases and batch link-truncation policy adopted as written; JSON-only origin, `400` on
  malformed, ignore HTTP trace headers, no W3C Baggage; verbatim storage with local caps
  (`55` B v00, `128` B future, `512` B / `32` members `tracestate`); route `400` after
  `413 payload_too_large` with no new spec refusal and uncapped lease read; write Decision
  `0033` and one vertical `T70` after `T60`.
- **2026-12-15 (`T69-2` review):** refuse explicit `"tracestate": null` with
  `400 bad_request` at deserialisation; accept only header-safe ASCII (`0x20`–`0x7E` and
  `0x09`) after `-` in future-version `traceparent` suffixes.

#### What is stale since `T69` (`9fd59fc..6bde9f7`; listed only, `T70` not edited yet)

- **`T60` (now `done`, Decision `0030`):** `PUT /records/{*name}`, `InvalidRecordName` and
  `pocket_key` on `ack`/`nack` are landed; `docs/reference/http-api.md` settles both the
  6-step `PUT` order and the 6-row `POST /records` precheck table. `T70` still treats `T60`
  as pending, cites `docs/reference/testing.md` as up to `S115` (now up to `S117`, `115`
  rows), and hardcodes `--test http` for `T60`'s multi-segment `PUT` test (which landed in
  `crates/pachinko/tests/record_names.rs`). `1bdc169` texts also still treat `T60` (and
  `T52` in `distributed-tracing.md`) as pending and say `T71` is unused.
- **`T72` (now `done`):** `crates/pachinko/src/http.rs` (`JsonObject<T>`) and
  `src/http/batch.rs` now refuse every non-object JSON body and batch row (including
  positional arrays) with `400 bad_request`. `T70`'s Open detail 5 and its passages on
  existing positional-array acceptance on `PublishBody` / `BatchRow` are stale and already
  answered (`TraceContextWire` itself can reuse `JsonObject` plus explicit
  `"tracestate": null` refusal).
- **`T67` (now `done`, Decision `0031`) and `QM23` (now `done`, `T81` open):**
  `quint/verify.txt` now sets `mutant-shards=4` (27 CI legs in `.github/workflows/ci.yml`,
  not `mutant-shards=3` / 26 legs as `T70` says), shards are cut by measured cost from
  `quint/costs.txt` with format-v2 receipts and a 1170 s CI leg ceiling, and `T81` tracks
  `qm23-release-frees-other-leases`'s CI margin.
- **`T68` (now `done`, Decision `0028` amended):** `just quint-needed` is landed (`T68`
  updated `T70`'s shell fences, while `T70`'s prose still lists `T68` as `todo`).
- **`T78` (now `done`):** landed whole-number config checks in `double/pachinko_double/`.
- **`T87` (now `done`, Decision `0036`):** moved tickets to `.scratch/tickets/` (already
  reflected in `T70`/`T71`; withdrawn `1bdc169` blobs still cite `tickets/`).

#### Gate and review hand-off before Stop 1

- `MANAGER TO RUN:` `just check-docs`, `just check`, citation check over
  `.scratch/tickets/T71-report/index.html`, and checkpoint `T71-1` adversarial review
  (`CONVENTIONS.md` §14, Codex Sol `gpt-6.2-sol` and Codex Astra `gpt-6-astra`, both lenses,
  read-only) before posting Stop 1.
