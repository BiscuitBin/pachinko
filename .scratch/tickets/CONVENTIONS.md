# Conventions for tickets

This document states the shared rules every ticket under `.scratch/tickets/` obeys. A
ticket cites it by section (`CONVENTIONS.md §11`) instead of restating it, and embeds
exact content only where the agent executing the ticket would otherwise have to guess.
Where a ticket and this document disagree, this document wins and the ticket is
corrected. Changes to this document go through their own pull request on `main`, never
through a ticket's branch, because every ticket reads it.

The section numbering has gaps because the bootstrap sections were removed for the clean
slate (decision 0037); they can still be read at commit `2ea0c5f`.

## 11. Rules for tickets and lanes

- **Worktrees and branches.** Each ticket runs on the branch its `branch:` field names
  (`ticket/<id>-<slug>`, lowercase) in its own worktree, created from `main` after every
  ticket it depends on has merged. From a Supacode terminal:
  `supacode repo worktree-new --branch <branch> --base main --name <id>`; otherwise
  `git worktree add ../<id> -b <branch> main`. The tools live in the worktree's own
  gitignored `.pixi/` and `.tools/`, so every new worktree runs `just initialize` (network,
  authorised); only the primary checkout's run installs the shared hook shim, once
  (`README.md`, "How to pick up a ticket").
- **Dependencies.** Every new dependency carries the decision-0007 note
  (`docs/decisions/0007-dependency-policy.md`).
- **Files touched.** A ticket lists every file it touches in its Files touched table,
  marking shared files `shared, own lines`. A change needed outside that list is handed
  back, not made.
- **Merging and shared files.** Tickets merge one at a time, each rebased onto, or
  merged with, the last. `pixi.lock` and `Cargo.lock` are regenerated after the rebase
  or merge, never merged by hand, and the ticket's verification is rerun and requoted at
  the resulting commit. A new handbook page or decision record must be registered in
  `docs/manifest.yml` and reachable from `docs/README.md`.
- **Self-contained.** A ticket is written for an agent with no context: it embeds exact
  content or cites this document by section, and names the paths to read. It never cites
  a chat transcript, a scratch directory or a tool result. Note of 2026-12-17 (decision
  0036): `.scratch/` is tracked in Git and holds the work orders, so it is not the
  "scratch directory" this bullet bars (that means `ai_tmp/` and a session's scratch
  directory).
- **Paths as code spans.** Ticket text writes repository paths and URLs as code spans,
  never as Markdown links: the hook gate runs lychee offline over `.scratch/tickets/`.
- **Definition of done**, for every build ticket: `just check` green in this repository,
  on the ticket branch rebased onto, or merged with, the current `main`; the ticket's
  acceptance criteria met; its verification commands run with their output quoted in the
  hand-back notes; the adversarial reviews the ticket names run (§14) with every valid
  finding fixed or handed back; and the ticket's `status:` set to `done` in the same pull
  request. A ticket is done when its gate passes, not when its files exist.
- **Green** means two things together: `just check`'s output ends with the runner's line
  `All checks passed and the worktree is unchanged.` (`steven-cutting/biscuit_games_tooling`,
  `src/biscuit_games_tooling/run_project_check.py` line 109), and `git status --short`
  prints nothing after the ticket's commit. `just check` also runs on the untouched
  worktree before any edit, and its last line is quoted as the baseline; a red baseline
  means `main` is broken, and the fix is a `main` pull request, not this lane's work.
  Before asking to push, the agent runs `git fetch origin` (network, authorised), rebases
  onto, or merges, `origin/main`, reruns `just check`, and reruns and requotes the
  ticket's verification. Two lanes that are each green can merge into a red `main`, and
  only this rerun sees them together.
- **Quoted evidence names its commit.** Each quoted output is headed by the commit it ran
  at (`git rev-parse --short HEAD`, plus "with uncommitted changes" when that is true). A
  rebase, a merge of `main` or a §14 fix round after a quote makes it stale: rerun it and
  replace it. CI evidence names the run URL and the commit the run tested, which for a
  pull request is the merge commit, not the branch head.
- **Checks fail closed.** A failed read, a timeout or an empty pipe is never a pass.
  Quoted output shows each command's exit status. A check that passes by printing
  nothing is preceded by a positive control: the unfiltered command, run alone, exits 0
  and matches something. An API read counts as "absent" only on an HTTP 404 whose
  message names absence; GitHub also answers 404 to a token that may not read the
  resource, so that, and any other error, stops the step.
- **Separately authorised actions.** Commits on the ticket branch are the ticket's work.
  Pushing, opening a pull request, tagging, filing issues, changing repository or
  organisation settings, installing a GitHub App, publishing anywhere, installing
  anything outside the worktree, and editing another repository are each separately
  authorised: the ticket says where one occurs, and the agent stops and asks.
- **Network.** `pixi install`, `just install-tools` (and a rustqual source build),
  `just install-allium`, `just install-hooks`, `cargo fetch` and `rustup toolchain install`
  need the network. Each is a named, authorised step in the ticket that runs it.
  `just check` must not need the network. A claim that something works with the network
  blocked is shown under an OS-level denial that leaves loopback open, because a test may
  serve and call a port on `127.0.0.1`. On macOS:

  ```sh
  profile='(version 1)(allow default)(deny network*)
  (allow network-bind (local ip "localhost:*"))
  (allow network-inbound (local ip "localhost:*"))
  (allow network-outbound (remote ip "localhost:*"))'
  sandbox-exec -p "$profile" just check
  ```

  On Linux, in a namespace holding only `lo`, which starts down:

  ```sh
  unshare -rn sh -c 'ip link set lo up && exec "$@"' sh just check
  ```

  Use the macOS profile as written: one `allow network*` rule on
  `(local ip "localhost:*")` looks equivalent and lets outside connections through.
  Inside the same denial, the negative control
  `curl -fsS --max-time 10 https://static.rust-lang.org` and
  `curl --noproxy '*' -fsS --max-time 10 https://1.1.1.1` must both fail, and the
  hand-back quotes both exit codes. Proxy variables are not denial: DNS, git, rustup and
  raw sockets ignore them. A sandbox that fails to launch is not evidence. If the agent's
  own sandbox blocks a gate recipe, request the permission and record it; never weaken
  the recipe.
- **Scratch.** Anything that is not a deliverable goes in `ai_tmp/` (gitignored) or the
  session's scratch directory, never in a commit.
- **Credentials.** No file carries a token. CI uses the run's own `github.token`.

## 13. Risks every ticket states where it applies

- **The toolchain pin is stale by the time a ticket runs.** A ticket that bumps it bumps
  `rust-version` with it and re-runs `just clippy`, because the lint set moves. It also
  re-runs the std inventory against the new release and bans any new item that reaches
  an effect, with a fixture line that breaks it (decision 0008), because a std item is
  not banned until it is listed. Renovate's `rust toolchain` pull request now carries the
  bump. The "Rust toolchain" row of `docs/how-to/maintain-dependencies.md` and the "Each
  Rust release" row of `docs/operations/maintenance.md` hold the procedure.
- **pixi's rust shadows rustup** in a shell that does not source `~/.cargo/env`;
  `check-toolchain` is the alarm.
- **The small denominator.** Two crates with three items: one untested branch breaches
  90%. Keep each item trivially and fully tested until the specifications bring code.
- **`--locked` and the snapshot.** Any recipe that rewrites `Cargo.lock` or `pixi.lock`
  fails `check-clean`; `target/`, `.tools/` and `.pixi/` are gitignored.
- **The network at first run, none in `check`.** As §11.
- **A gate that cannot fire.** A ban with no fixture breaking it proves nothing; gate 8's
  probe is what makes decisions 0003 and 0008 mechanical. A ticket that weakens the probe
  hands it back.
- **Organisation settings.** `BiscuitBin` is an organisation, not a user; branch
  protection, Pages and GitHub App installation may need an organisation owner, so a
  ticket that touches them says so before acting.
- **lychee and typos over `.scratch/tickets/`.** Ticket prose must pass typos and carry no
  relative links.

## 14. Adversarial review

A ticket marks each point where a mistake is expensive to undo with a bold
**Adversarial review** paragraph at the end of a step. There the agent gets a second
opinion from reviewers who did not write the change, and each finding is triaged and
each valid fix applied before the work goes on (by separate subagents, or inline by the
executing agent at size S with any rejection sent to a separate subagent). This is a
procedure for the agent running a ticket; it is unrelated to the `review-change` skill,
which this repository ships to its own contributors.

- **When.** At each checkpoint a ticket marks: before each "Authorisation required" stop,
  after a design choice later steps build on, and before the ticket's final commit.
- **Who reviews.** Codex with `-m gpt-6.2-sol`, or Claude Code with
  `--model claude-opus-5-6`. Use the harness the executing agent is not, if it is on
  `PATH`, so that the review does not share the author's blind spots; otherwise use the
  same harness's preferred model. A weaker model is used only if neither is available,
  and the hand-back notes say so. In the agent's own harness, a fresh-context subagent on
  the preferred model is equivalent; this section does not prescribe any harness's
  subagent API. The commands, which the agent confirms with `--help` on the day, run from
  the worktree (`claude` takes no directory flag):

  ```sh
  set -eu
  worktree=.
  id=T05
  n=1
  lens=conformance
  brief='Review the diff against T05. You cannot write files; put your complete findings in your final message.'
  mkdir -p ai_tmp/review/"$id"-"$n"
  rm -f ai_tmp/review/"$id"-"$n"/last-"$lens".md ai_tmp/review/"$id"-"$n"/findings-"$lens".md
  codex exec -m gpt-6.2-sol -s read-only -C "$worktree" \
    -o ai_tmp/review/"$id"-"$n"/last-"$lens".md "$brief" \
    < /dev/null >| ai_tmp/review/"$id"-"$n"/log-"$lens".txt 2>&1
  test -s ai_tmp/review/"$id"-"$n"/last-"$lens".md
  { printf 'Source: last-message\n'; cat ai_tmp/review/"$id"-"$n"/last-"$lens".md; } \
    >| ai_tmp/review/"$id"-"$n"/findings-"$lens".md
  ```

  Or, with Claude Code as the alternative harness:

  ```sh
  set -eu
  id=T05
  n=1
  lens=conformance
  brief='Review the diff against T05.'
  mkdir -p ai_tmp/review/"$id"-"$n"
  claude -p --model claude-opus-5-6 --permission-mode plan "$brief" \
    > ai_tmp/review/"$id"-"$n"/findings-"$lens".md
  ```

  `worktree` is the worktree path, `id` is the ticket id, `n` is the checkpoint's place
  among the ticket's checkpoints, counting from 1, `lens` is `conformance` or `breakage`,
  and `brief` is the review prompt. A second round (below) writes beside the first with a
  `-2` suffix. `< /dev/null` closes stdin so `codex exec` does not block waiting for piped
  input in the background. Under `-s read-only`, Codex cannot write any file, so the brief
  tells the reviewer it cannot write files and must put its complete findings in its final
  message; `-o` holds only that last message in `last-"$lens".md`. Removing any prior
  `last-"$lens".md` and `findings-"$lens".md` before the run and checking `test -s` under
  `set -eu` ensures a failed or empty run never leaves or publishes stale or empty
  findings; the runner then copies `last-"$lens".md` to `findings-"$lens".md` with a first
  line `Source: last-message`. `log-"$lens".txt` is what recovers a lost message, and `>|`
  is for shells with `noclobber`. `claude -p` prints its findings to stdout, so its
  redirection writes `findings-"$lens".md` directly.
- **Phase 1, review.** Two reviewer subagents run in parallel, each with a fresh context
  and one lens:
  - **(a) Conformance.** The diff against the ticket's Goal, Files touched, acceptance
    criteria and the sections of this document it cites. Any file touched outside Files
    touched.
  - **(b) Breakage.** How the gate could pass while the claim is false. A gate that
    cannot fire. What fails on a fresh clone, in CI, offline, or for a later lane. An
    acceptance criterion asserted but not shown. A verification command that would
    print a pass when it failed: a pipeline whose first command errored, so the filters
    print nothing; `|| true` on a line a claim rests on; a wait that succeeds on timeout;
    a 401, 403 or network error read as "absent"; a network denial with no negative
    control (§11).

  The brief gives the ticket's path, this document's path, `git diff main...HEAD` plus
  the uncommitted changes (or the artefact under review, such as a dry run or a list),
  and the checkpoint's questions. It does not give the author's reasoning or the
  hand-back notes' conclusions. Reviewers are read-only; under `-s read-only`, the Codex
  brief tells the reviewer it cannot write files and must put its complete findings in its
  final message. Each finding has an id, a `file:line`, the claim, a concrete failure
  scenario, a severity (high, medium or low) and its evidence.
- **Phase 2, triage.** Separate subagents, neither the reviewers nor the executing agent,
  check every finding against the code, by running a command or reading the pinned
  source. Each finding is marked valid, with a fix written, or invalid, with the reason.
  On a ticket with `estimated_size: S`, the executing agent may triage findings inline
  instead, except that any finding it would mark invalid still goes to a separate triage
  subagent (neither the reviewer nor the executing agent), so an author never rejects a
  finding against its own work. The verdicts go to `ai_tmp/review/<id>-<n>/verdicts.md` at
  every size. Subagents pass file paths to each other, not pasted text.
- **Phase 3, apply.** The triage subagents apply the valid fixes one at a time, never two
  writers at once — or, on a size-S ticket triaged inline, the executing agent applies
  them itself. Then the executing agent re-runs the checkpoint's verification commands,
  and `just check` at the final checkpoint.
- **Scope guard.** A fix edits only files in the ticket's Files touched. A valid finding
  whose fix lies outside that list is handed back under §11 and never applied. At an
  authorisation checkpoint the fixes change what the agent will ask for, and the agent
  still stops and asks.
- **Rounds.** If any high-severity finding was valid, one more review runs over the fix
  diff. Two rounds at most; anything still open goes into the ticket's Open points.
- **Network.** The review calls a model API. The ticket's checkpoint is the authorisation
  (§11, "Network"). It runs outside `just check`, so `check` still needs no network. A
  brief carries only this repository's content, never a credential.
- **Record.** The hand-back notes record, for each checkpoint: the harness and model, the
  path to `ai_tmp/review/<id>-<n>/verdicts.md` (written at every size) and whether triage
  was inline or by separate subagent, the findings, each verdict with a one-line reason,
  what was applied, what was handed back, and the re-run output, headed by the commit it
  ran at (§11). The raw files stay in `ai_tmp/` and are never committed.
