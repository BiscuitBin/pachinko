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
| `.scratch/tickets/T71-report/index.html` | new, review aid (plan delta 2026-12-17) | Self-contained HTML visual report of `T69`'s prior-art patterns, standards, options A–E and the maintainer's leaning for Stop 1 (the manager adds "does the report stay?" to Stop 1 question 3; recommended not to keep it in the merged change) |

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
  merged). Decision number `0033` is still free on `6bde9f7`
  (`docs/decisions/README.md:127-128` reserves the number for `T69` and names `0037` as the
  next decision).
- **Plan delta (2026-12-17):** the maintainer asked for a self-contained HTML visual report
  at `.scratch/tickets/T71-report/index.html` ahead of Stop 1. Added that path to
  `## Files touched` above; because the ticket's question 3 does not mention the report,
  the manager adds "does the report stay?" to Stop 1 question 3 (recommended: do not keep
  it in the merged change).

### Step 4 — Review brief (revised after `T71-1` rounds 1 & 2)

Visual report with line-level citations, fixed 15-system and 6-standard matrices, sequence
diagrams and lifecycle cards: `.scratch/tickets/T71-report/index.html`.

#### What the research found (`docs/explanation/prior-art.md`, read 2026-12-11)

- **Six standards:** `W3C Trace Context` (L1 Rec; L2 CR) is the sole stable format: v00
  `traceparent` is 55 ASCII chars (52 lowercase hex, 3 hyphens; `ff` and all-zero IDs
  forbidden) + optional `tracestate`; HTTP receivers MUST ignore invalid `traceparent` and
  discard `tracestate` (invalid `tracestate` keeps `traceparent`); §7.2 warns naive
  `sampled=1` trust on public APIs invites DoS. `W3C Baggage` (CR Snapshot): `64` members /
  `8,192` B propagation minimum (not a cap), stripped or kept PII-free across trust
  boundaries. `W3C AMQP`/`MQTT` abandoned 2025-11-04 (`"DO NOT USE"`). `OTel messaging
  conventions` (`Development`; Trace SDK `LinkCountLimit=128` & `ParentBased(root=AlwaysOn)`
  `Stable`, logging at most once per span on drops) separate creation context (immutable if
  possible; `create` gives each batch message its own context) from hops, default to links
  (`settle` MAY link), and left attribute names unrecorded. `CloudEvents` (unversioned) is not
  intended to replace protocol headers; in multi-hop transmission it carries the starting
  trace in `ce-traceparent` or the chosen event format's envelope (JSON being one).
- **Fifteen split queues/brokers (`9` `Second reader`, `12` `One reader` across 21 rows;
  nothing external run; absence = *not found*, not absent):** `0 / 15` default-on OTel clients
  found (`Pub/Sub` Java default `not verified`); `1 / 15` OTel server found (`Temporal`, off
  by default; Pub/Sub managed `not verified`, Azure Service Bus `not found`); `NATS` (`ADR-41`,
  stopped mutating `traceparent` in `v2.14.0`) and `AWS SNS` Active Tracing (with X-Ray
  permission) emit opt-in non-OTel server traces. `4 / 15` carrier-only (`Kafka`, `Celery`,
  `Sidekiq`, `Oban`, excluding `(b)/(c)/(d)/(f)` only); `8 / 15` opt-in official client OTel
  (`6 / 15` with propagation shown; `NATS .NET` not verified, `go-redis` command/dial only);
  `9 / 15` contrib (`RabbitMQ AMQP 1.0` `not verified`); `7 / 15` non-OTel. Every end-to-end
  system separates carrier from body (`Redis Streams` has flat entries, no official entry
  propagation found; no body-wrapping precedent found). No separate proprietary backend found
  for `BullMQ`, `River`, `Oban` or `Sidekiq` Pro/Enterprise. Broker context reading is
  unestablished for most rows (`SQS` documents an X-Ray format only, invalid handling
  unrecorded, linked traces come from X-Ray SDKs; `NATS` can trigger on sampled bit; `SNS`
  passes X-Ray through, parsing not established); batch/redelivery linking mostly unrecorded.

#### What the spike did and did not show (`spike/t69-trace-propagation`, `b750c55..46b28f1`)

- **Showed:** Option C across HTTP & owner task (0 `actor.rs` edits, 0 new `libpachinko`
  deps/traits, 0 new runtime deps; dev `opentelemetry`/`opentelemetry_sdk 0.31.0` pulled
  duplicate `getrandom 0.3.4` beside `0.4.3`): publish-pull-ack, queued supersede, first
  deferral + lease read, release redelivery, mixed `k1`/`k3` batch + separate HTTP hop,
  no-context control, W3C-invalid `400` after `413 payload_too_large`.
- **Did not show / defects:** throughput/RSS (any throughput claim infers from Decision `0019`
  logging, not spans), shed (`K12`), lapse, deferred supersede (`K14`), untraced winner over
  traced loser (`K14`), `equal_rank` batch row, future versions (`01`–`fe`), linked batch
  `send`/transport spans (`M12`). Spike **accepted** a nested `trace_context` array and
  `"tracestate": null` (`T69:3080-3086`). Surfaced `K15` (`PocketRecords` default
  `*_with_trace` methods silently discard context), Lesson 3 (5-arg clippy limit), `K06`
  (ambient fallback on rejected reply), and `K05` (`opentelemetry_sdk 0.31.0` drops whole
  context on v00 flags `> 02` and vendor state on `tracestate` parse errors).

#### Options A–E, Nothing Now, and what each costs

Origins are caller-asserted on an unauthenticated API; under **every** variant consumers must
extract against an empty context and treat failure as no origin (strict C stores v00 flags
`03` verbatim which `opentelemetry_sdk 0.31.0` rejects, so it does not prevent `K06`;
`T70:125-135`). Memory stays unbounded under `NeverRefusedForCapacity` across C & B (~541 MiB
raw at 1M live 567 B versions). **Shed:** no shed reader exists (`pachinko.allium` open
question 2; `T39` deferred; no HTTP shed route), so shed context buys nothing usable until
`T39` lands and early reclaim can end it before decay; choices: both (`567`/`640` B),
`traceparent` only (`55`/`128` B, ~90%/~80% less), or drop (`0` B). **Merit order A–E:**
`C (#1; E identical for MVP) > B (#2) > A (#3) > D (#4)`; `Nothing now` is the baseline.

| Option | One-line summary | Cost |
| --- | --- | --- |
| **Nothing now** *(baseline)* | Defer or decline tracing; asks nothing of clients. | Zero repo, wire, dep or memory cost; no queue-level propagation today (`trace_context` can be added later). |
| **A — Inside `payload`** *(#3)* | Opt-in callers wrap context in base64 `payload` (CloudEvents JSON already exists). | Zero repo changes; opt-in callers pay `--max-payload-bytes` space and envelope handling; trace IDs survive in shed `payload` and need decoding. |
| **B — Metadata map** *(#2)* | Bounded per-version `metadata: map<string, string>`, no broker spans. | Full cross-layer change, 0 new crates; opens caller metadata on an unauthenticated API (reserved prefixes, larger caps, baggage/PII risk). |
| **C — W3C `trace_context`** *(#1)* | Per-version JSON `{traceparent, tracestate}`, shape/cap `400`, no broker spans; carries what a standard propagator needs (consumer's SDK still decides). W3C-invalid setting: **(1) Lean C** (verbatim within Stop 1 caps: `traceparent` <= 128 B `0x20`–`0x7E` no tab, `tracestate` <= 512 B `0x20`–`0x7E` + `0x09`); **(2) Drop-to-none** (invalid `traceparent` drops both; invalid `tracestate` drops only itself); **(3) Strict `400`** (publish feedback, blocks whole batch). | Spec, `libpachinko`, `double/`, HTTP, catalog, docs (+ Quint unless shape `(iii)`; + W3C parser only for drop-to-none/strict), 0 new crates/traits. |
| **D — C + service spans** *(#4)* | Option C + opt-in Pachinko OTel spans (**D1** service-only from pure outcomes; **D2** new `libpachinko` effect trait). | Option C + OTel crates (`getrandom` duplication), CLI flags, sampling DoS surface, Decision `0019` benchmark. D2 is allowed by `AGENTS.md` invariant 2, but adds decision, fake, adapter, ban fixture, coupling and a call in the owner's serialized path. |
| **E — C + pluggable hook** *(staged C)* | Identical to C for MVP until a feature exists; later adds D1 behind Cargo feature + flag (**E1**) or observer trait (**E2**). | Option C now; once E1's feature exists, carries CI feature-matrix and lockfile OTel-crate cost even when disabled. |
| **Bare single ID** *(literal leaning)* | One bare trace ID or span ID per version, no broker spans. | Nearly C's footprint. Bare **span ID**: neither lookup nor link. Bare **trace ID**: fair choice for lookup alone (gives up links, needs a second field later); below A if MVP wants links. |

#### Verdict on the maintainer's leaning

Maintainer leaning (non-binding): *"For the MVP, I'm especially interested in mostly treating
Pachinko as a transport, and therefore I suspect we may simply just transmit and carry through
the necessary correlation ID, i.e., the otel trace or span ID."*

- **Transport carry-through, no broker spans:** matches prior art (`0 / 15` default-on OTel
  clients found; `1 / 15` OTel server found, off by default; separate carrier in every
  end-to-end system; broker reads unestablished for most rows).
- **Bare ID vs W3C `traceparent` + `tracestate`:** decide at Stop 1 between trace-ID lookup
  only (bare trace ID works; bare span ID gives neither) and OTel span links (minimum
  `(trace_id, span_id)` pair; W3C `traceparent` + optional `tracestate` is its standard
  encoding, consumer's SDK still decides).
- **Option C's W3C-invalid sub-choice (Lean C > Drop-to-None > Strict `400`):** shape/cap
  errors answer `400` under all three; W3C's ignore-invalid rule is an HTTP-header precedent.
  With strict C unable to prevent `K06`, its only merit is publish feedback against blocking a
  whole batch over an optional field. **Lean C** is first choice (alters nothing, no W3C
  parser, transport behaviour), **drop-to-none** second, **strict `400`** third. Reviewers
  split (Astra: Lean C; Sol: drop-to-none; neither chose strict `400`); strict wins if valid
  tracing becomes a publish condition, drop-to-none if consumers fail on bad values. **Nothing
  now** is the zero-change baseline if tracing waits.
- **Wire, lifecycle and spec minimalism:** HTTP `traceparent` fails alone (proxies rewrite
  hops; `POST /records` defaults to `1,000` rows, not a hard max; pull & uncapped lease reads
  return many records; refusal order `413 body_too_large` -> shape `400` ->
  `413 payload_too_large` -> syntax/caps `400`; trace bytes outside `--max-payload-bytes`,
  inside `--max-body-bytes`; a `200` lease read does not prove a lost pull took effect).
  Requeue keeps `O_A` only when unsettled with no deferred successor; T69's draft client link
  policy (not Pachinko today) merges matching origin + per-row attributes, caps in order and
  records total + dropped counts; each `process` span carries at most one origin link
  (`OTEL_SPAN_LINK_COUNT_LIMIT=0` drops even that). In `pachinko.allium`, publish, defer,
  supersede (A held / B deferred / C replaces B), lease-end, both pull paths, `Consuming`,
  `HeldCopiesAgree`, `OldestSlotNewestPayload` and `HeldSetStableUntilLeaseEnds` must bind
  origin to the version. Inference **(iii)** (composite opaque content at `pachinko.allium:85`)
  cuts Allium edits and skips Quint with the **same wire contract** (both publish inputs, both
  record replies, `double/`, catalog scenarios, `PocketRecords` returning full losing version;
  `T70:104-111, 187-192`), trading away separate `plan-spec` obligations and per-field shed
  rules. **`quint/pachinko.qnt`** models queued supersede & stale shedding (`493-518`,
  `1041-1097`), not `QM06`–`QM09` (ack/nack/dead letters, deferral/held supersede, lapse,
  decay; `38-54`), so Quint proves nothing about held-A / deferred-B today.

#### Earlier 2026-12-12 and 2026-12-15 answers (non-binding input)

- **2026-12-12 (T69 Stop 4):** Option C now (future spans = E1); per-version + retain both on
  shed; 6 worked cases + draft batch link policy; JSON-only, `400` malformed, ignore HTTP
  headers, no Baggage; verbatim + caps (`55` B v00, `128` B future, `512` B / `32` members
  `tracestate`); route `400` after `413`, no spec refusal, uncapped lease read; Decision
  `0033`; one vertical `T70` after `T60` (`T71` unused). **2026-12-15 (`T69-2`):** refuse
  `"tracestate": null` (`400`); header-safe ASCII (`0x20`–`0x7E`, `0x09`) in future suffixes.

#### What is stale since `T69` (`9fd59fc..6bde9f7`; listed only, `T70` not edited yet)

- **`T60` (`done`, Decision `0030`) & `T72` (`done`):** `PUT /records/{*name}`,
  `InvalidRecordName`, `pocket_key` on `ack`/`nack`, `tests/record_names.rs` (not
  `--test http`), catalog `S117` (`115` rows), and `JsonObject<T>` refusing non-object
  bodies/batch rows (answers `T70` Open detail 5; `T72` does not cover nested `trace_context`,
  so `T70` still owes that check) landed. `T70` and `1bdc169` still treat `T60` (`T52` in
  `distributed-tracing.md`) as pending; `1bdc169` also says `T71` is unused (`T70` already
  depends on `T71`).
- **`T67` (Decision `0031`), `QM23` (`T81` open), `T68` (Decision `0028` amended), `T78` &
  `T87` (Decision `0036`) — all `done`:** `quint/verify.txt` sets `mutant-shards=4` (27 CI
  legs, not `3`/26), cut by `quint/costs.txt` under 1170 s (`T81` tracks `qm23`'s margin);
  `just quint-needed` landed (`T70` still calls `T68` `todo`); `T78` landed double config
  checks; `T87` moved tickets to `.scratch/tickets/` (`1bdc169` still cites `tickets/`).

#### Gate and review hand-off (after `T71-1` rounds 1 & 2)

- `T71-1` round 1 (Sol `gpt-6.2-sol`, Astra `gpt-6-astra`, both lenses, at `627a7d0`): `just
  check` green, all citations passed, `F1`–`F29` applied at `f6435c7`. Round 2 (Sol & Astra,
  `627a7d0..f6435c7`): `just check` green, 1280/390 px render clean, `G1`–`G14` applied across
  `.scratch/tickets/T71-review-tracing-research.md` and `.scratch/tickets/T71-report/index.html`.
- `MANAGER TO RUN:` `just check-docs`, `just check`, and citation check over
  `.scratch/tickets/T71-report/index.html` before Stop 1.
