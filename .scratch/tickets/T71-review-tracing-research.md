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
