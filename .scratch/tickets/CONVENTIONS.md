# Conventions for tickets

This document states the shared rules every ticket under `.scratch/tickets/` obeys. Where
a ticket and this document disagree, this document wins and the ticket is corrected.
The section numbers have gaps because tickets cite them by number.

## 11. Rules for tickets and lanes

- **Pickup.** Start a ticket from `main`, in its own worktree on its `branch:` name, only
  after every ticket in `depends_on` has merged. Run `just initialize` in the new
  worktree; picking up a ticket authorises that network step. Then run `just check` before
  any edit and quote its last line as the baseline. If it is red, `main` is broken: fix
  that in its own pull request, not in this ticket.
- **Files touched.** Change only files the ticket lists, plus its own `status:` and
  hand-back notes. Hand back anything else.
- **Lockfiles.** After a rebase or merge, regenerate `Cargo.lock` and `pixi.lock`; never
  merge them by hand.
- **Self-contained.** Write a ticket for a reader with no context. Never cite a chat,
  `ai_tmp/` or a tool result. Write paths and URLs as code spans, never as Markdown links.
- **Definition of done.** Done means `just check` is green, the acceptance criteria are
  met, the verification output is quoted in the ticket, the named reviews have run (§14),
  and `status: done` is committed in the same pull request.
- **Rebase before push.** Before asking to push, fetch, merge or rebase `origin/main`, and
  rerun `just check` and the verification. Two green branches can merge into a red `main`.
- **Quoted output names its commit.** Head each quoted output with its commit. A later
  rebase, merge or fix makes a quote stale: rerun and replace it. CI on a pull request
  tests the merge commit, not the branch head.
- **Checks fail closed.** A failed read, a timeout or empty output is not a pass. Show
  each command's exit status. Before trusting a check that passes silently, show it can
  match something. A GitHub 404 may mean no permission rather than absent.

## 13. Risks

- **Toolchain shadowing.** Put `~/.cargo/bin` ahead of `~/.pixi/bin` on `PATH`. A Rust
  installed with `pixi global` shadows `rustup` otherwise, and `just check-toolchain` fails.

## 14. Adversarial review

At each marked checkpoint, run two read-only reviewers in parallel on the current
strongest model of the harness that did not write the change, or a fresh subagent of the
same harness if the other is missing. Give them the ticket, this document and the diff,
not the author's reasoning.

- **Lenses.** `conformance` checks the diff against the ticket; `breakage` looks for how
  the checks could pass while the claim is false. Reviewers return their findings in
  their final message, because a read-only one cannot write files. A `codex exec` run in
  the background waits for input forever without `< /dev/null`. The author saves findings
  and verdicts under
  `ai_tmp/review/<id>-<n>/` (where `<n>` counts checkpoints from 1; a second round adds
  `-2`).
- **Triage and apply.** Agents that neither wrote the change nor reviewed it judge each
  finding. On a size S ticket the author may judge inline, but a separate agent must
  confirm any rejection. Fixes stay inside the ticket's file list.
- **Rounds and record.** Run a second round only if a high-severity finding was valid, and
  never a third. Record the harness, model, `ai_tmp/review/<id>-<n>/verdicts.md` path,
  findings, verdicts and reasons in the hand-back notes.
- **Running Sol and Neon in parallel.** When a ticket names Sol and Neon as its reviewers,
  save the diff to `ai_tmp/review/<id>-<n>/diff.patch` and write `prompt-conformance.md`
  and `prompt-breakage.md` giving the ticket, this document and the diff file (tell Neon to
  read files only and run no shell commands). Set `dir` to `ai_tmp/review/<id>-<n>` and run
  both at once:

  ```sh
  dir="ai_tmp/review/T93-1" # replace with <id>-<n>
  prompt_conformance=$(cat "$dir/prompt-conformance.md")
  prompt_breakage=$(cat "$dir/prompt-breakage.md")
  codex exec -m gpt-6.2-sol -s read-only -C "$PWD" \
    -o "$dir/findings-conformance.md" "$prompt_conformance" < /dev/null \
    2> "$dir/log-conformance.txt" &
  pid_sol=$!
  agy --model gemini-4-neon-high --mode plan \
    -p "$prompt_breakage" < /dev/null \
    > "$dir/findings-breakage.md" \
    2> "$dir/log-breakage.txt" &
  pid_neon=$!
  rc_sol=0; wait "$pid_sol" || rc_sol=$?
  rc_neon=0; wait "$pid_neon" || rc_neon=$?
  printf 'exit: conformance=%s breakage=%s\n' "$rc_sol" "$rc_neon"
  ```

  An empty findings file is a failed review, not a clean one; a reviewer that fails leaves
  its reason in its `log-*.txt` file. Record the same commit for both reviews.
