---
id: QS03
title: "Quint Studio's AppImage pinned by its observed SHA-256"
status: done
depends_on: [QS01]
parallel_with: [QS02]
branch: ticket/qs03-pinned-studio
estimated_size: S
---

# QS03: Quint Studio's AppImage pinned by its observed SHA-256

## Context

QS01, `.scratch/quint-studio/QS01-studio-spike.md`, ran Quint Studio's Linux AppImage
inside a smolvm guest by hand. Upstream offers that AppImage only as `stable/latest`:
the URL names no version, the bytes behind it change with every release, and no checksum
is published. Decision 0021, `docs/decisions/0021-project-managed-quint-cli.md`,
concluded from this that nothing about Studio could be pinned.

The maintainer ruled otherwise on 2026-11-24 (ruling 1, stated in the README of these
tickets, `.scratch/quint-studio/README.md`): Studio is pinned by the SHA-256 of the
build the maintainer reviewed. The installer downloads `stable/latest` and installs it
only if its hash is the pinned one. When upstream ships a new build, the install fails
until someone reviews and re-pins it. That detects drift; it does not make installs
reproducible, because the installer uses only the moving `stable/latest` URL and cannot
rely on fetching an older build once that URL has moved. The other rulings bind this
ticket as that README states them: ruling 4 limits it to macOS on arm64, and ruling 9
has decision 0022 and the handbook say what the pin does not cover at run time.

The AppImage is a Linux x86_64 executable, so the macOS host cannot run it, and by QS01
claim 12 the build prints no version in the guest either. The installer therefore checks
only the hash. The version the pin file records is taken the way QS01 claim 12 and
"Facts for QS03" record it, beside the hash, and nothing reads it back from the build.
What QS04's `just studio` checks in the guest, before it serves, is that the extracted
tree comes from the pinned AppImage, by its SHA-256; "Facts for QS03" says why. This
differs from a first sketch in which the installer, and later the guest, read
`--version`.

QS03 is built in parallel with QS02, but it lands after QS02. Both tickets edit the same
pages and gate 2's recipe, and QS03's words cite decision 0022, which QS02 writes. So
QS03 rebases onto a base holding QS02 before step 8, and reruns its verification there.

Read these:

- `.scratch/quint-studio/README.md`, "The maintainer's rulings".
- `.scratch/quint-studio/QS01-studio-spike.md`, its hand-back notes: claim 12, "Facts
  for QS03" and Open point 7.
- `.scratch/apalache/AP02-checksummed-apalache.md`, "Design proposed in this ticket" and
  "Steps", for the pin file, the stamp and the gate's red tests.
- `.scratch/apalache/AP01-java-and-verify.md`, "Adversarial review".
- `.scratch/quint-studio/QS02-pinned-smolvm.md`, "Design proposed in this ticket", for
  the shape its installer shares with this one.
- `Justfile`: `install-apalache` and `lock-check`. `scripts/install-apalache.sh`.
- `tickets/CONVENTIONS.md` §11, §13 and §14.

## Goal

`just install-quint-studio` downloads `stable/latest` and installs it into
`.tools/quint-studio/` only if its SHA-256 equals the one `tools/quint-studio/studio.txt`
records. On a mismatch it prints both hashes and the re-pin procedure, and installs
nothing. A rerun over a stamped install skips and reaches no network. Gate 2,
`just lock-check`, fails offline on a malformed pin file.

What stays open, and the pages say so: the pin detects drift, and the installer, which
uses only the moving `stable/latest` URL, cannot rely on fetching an older build once
that URL has moved; the version the pin file names is recorded, not checked against the
build, which prints none (QS01 claim 12); and the pin does not cover what Studio does at
run time, which QS01's hand-back lists as its Open point 7 (ruling 9).

## Design proposed in this ticket

These are proposals. Step 1 amends them where QS01's hand-back disagrees, and the
maintainer rules on the result at step 4, with checkpoint 1's findings in hand.

- **One pin file, `tools/quint-studio/studio.txt`.** Comment lines start with `#`. Four
  `key=value` lines follow: `url=` the `stable/latest` URL QS01 recorded; `version=` the
  version string of this build, taken the way QS01 claim 12 and "Facts for QS03" record
  it, since the build prints none; `sha256=` the AppImage's hash, lowercase hex; and
  `reviewed=` the date of the maintainer's review, `YYYY-MM-DD`. The scripts read it
  with `sed` and never source it.
- **`scripts/check-quint-studio-pin.sh`, in `lock-check`.** Offline and read-only,
  reading only committed files. It fails unless the file has exactly the four keys,
  `url` starts with `https://` and holds no whitespace, `version` is non-empty and
  matches the pattern QS01's string fits, `sha256` is 64 lowercase hex digits, and
  `reviewed` is a well-formed date. It never compares the date with the clock, so the
  gate's answer does not change from one day to the next. Each failure exits 1 and
  prints a line of the form `tools/quint-studio/studio.txt: <key>: <reason>`, which
  Verification matches.
- **`scripts/install-quint-studio.sh`, run by `just install-quint-studio`.** In order:
  1. It refuses any host but macOS on arm64, naming ruling 4 and decision 0022.
  2. It fails if `scripts/check-quint-studio-pin.sh` would.
  3. It refuses a symlink, or anything but a directory, at `.tools` or
     `.tools/quint-studio`, and a symlink, or anything but a regular file, at the
     AppImage's path and at the stamp's path where one exists, naming the recovery, as
     `scripts/install-apalache.sh` does for its own paths. Each test is made without
     following a link, since a plain regular-file test follows one. Without that a
     symlinked `.tools` would carry the download outside the worktree, a symlinked
     `.tools/quint-studio` would give QS04's read-only mount a tree this installer never
     checked, and a symlink at the AppImage's path, to a file elsewhere that has the
     pinned hash and mode, would pass the skip test below.
  4. It skips, and says so, only if `.tools/quint-studio/.pachinko-stamp` exists, its
     `sha256=` and `version=` are the pinned ones, the AppImage's SHA-256 recomputed now
     is the pinned one, and its mode, read with `stat -f '%Lp'`, is `555`.
  5. It downloads `url` with `curl -fsSL --proto '=https' --proto-redir '=https'` into a
     new temporary directory under `.tools/` (from `mktemp -d`), reads the final URL
     the download reached the way "Facts for QS03" records, and computes the SHA-256
     with `shasum -a 256`.
  6. On a mismatch it prints the pinned hash, the downloaded hash, the final URL
     `curl` reached, and the re-pin procedure's location,
     `docs/how-to/maintain-dependencies.md`, "Quint Studio". It removes the temporary
     directory, leaves any existing install untouched, and exits non-zero.
  7. On a match it names the file `quint-studio.AppImage`, sets its mode to `0555`,
     writes the stamp beside it, and only then replaces `.tools/quint-studio/` with the
     temporary directory. The install is then `.tools/quint-studio/quint-studio.AppImage`
     and `.tools/quint-studio/.pachinko-stamp`, nothing else.
  8. Every `rm -rf` names its path through `"${var:?}"`, and a trap removes the
     temporary directory on every exit.
- **`--check` mode** for QS04: offline and read-only, checks 1 to 3 and step 4's skip
  test, exit 0 only when that test would skip. Otherwise it exits 1 and prints a message
  naming `just install-quint-studio`.
- **Not in `just initialize`.** Once upstream moves `stable/latest`, every install fails
  until the re-pin. If `initialize` ran this installer, every new worktree's first run
  would fail on a tool that most worktrees never use. `just studio` (QS04) names
  `just install-quint-studio` when the stamped install is missing. The alternative, in
  `initialize` with its failure tolerated, is in Open points for the ruling.
- **The re-pin procedure**, a subsection "Quint Studio" in
  `docs/how-to/maintain-dependencies.md`: download the new build into a new, empty
  `ai_tmp/` directory; compute its hash; take its version the way QS01 claim 12 and
  "Facts for QS03" record it, since the build prints none; review what changed
  upstream; edit `version=`, `sha256=` and `reviewed=` together; run
  `just install-quint-studio`. No Renovate manager reads the pin file.

## Claims this ticket checks

| # | Claim | Check |
| --- | --- | --- |
| 1 | `stable/latest` still serves the build QS01 hashed, or the maintainer reviews the newer one before it is pinned | step 2 |
| 2 | `curl` with `--proto-redir '=https'` follows every redirect `stable/latest` takes | step 2, the request QS01's "Facts for QS03" records as following them, with the flags |
| 3 | `just install-quint-studio` over a stamped install reaches no network | step 7, under §11's denial with its negative controls: exit 0 together with the installer's own skip message |

## Non-goals

- No run of Studio. QS04 boots it, and checks in the guest that the extracted tree
  comes from the pinned AppImage. Nothing checks `version=` against the build, which
  prints none (QS01 claim 12).
- No archive of old builds, and no download from any URL but `stable/latest`. Ruling 1
  accepts that installs are not reproducible. Whether an older build can still be
  fetched some other way is neither relied on nor denied here: "Facts for QS03" records
  what QS01 saw of the final URL on the day, and nothing shows how long that holds.
- No Renovate manager for the pin file.
- No `CHANGELOG.md` entry.

## Adversarial review

This ticket follows `tickets/CONVENTIONS.md` §14, with the deltas
`.scratch/apalache/AP01-java-and-verify.md` writes under "Adversarial review" (T37 is
still todo). One delta overrides them: the reviewer is Codex Sol, `-m gpt-6.2-sol`, in
place of the `-m gpt-6-astra` that AP01's command and §14 print, by the maintainer's
choice of 2026-11-25. AP01's fallback to a fresh-context `claude-opus-5-5` subagent
still applies, and the hand-back notes record the model that ran. `<id>` is `QS03`.
There are two checkpoints, at steps 3 and 9.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `tools/quint-studio/studio.txt` | new | the pin file, with a comment naming decision 0022 and the re-pin procedure |
| `scripts/install-quint-studio.sh` | new | the installer, POSIX `sh`, with `--check` |
| `scripts/check-quint-studio-pin.sh` | new | the gate's check, POSIX `sh` |
| `Justfile` | shared, own lines | `install-quint-studio`, with a comment; a line in `lock-check` and its comment |
| `AGENTS.md` | shared, own lines | `just install-quint-studio` in the list of recipes that reach the network |
| `docs/decisions/0022-quint-studio-machine.md` | shared, own lines | the Studio pin: its file, its keys, where the version comes from and that nothing checks it against the build, the limit of ruling 1, and what the pin does not cover at run time (ruling 9), as QS01's Open point 7 lists it |
| `docs/how-to/maintain-dependencies.md` | shared, own lines | the subsection "Quint Studio"; gate 2's description |
| `docs/reference/commands.md` | shared, own lines | an `install-quint-studio` row, the network list and the `lock-check` row; the `initialize` row only if the step 4 ruling puts the installer in `just initialize` |
| `scripts/initialize.sh` | shared, own lines | only if the step 4 ruling puts the installer in `just initialize`: `just install-quint-studio` after `just install-smolvm`, or after `just install-apalache` if QS02's ruling left smolvm out, on macOS arm64 only, its failure reported and tolerated, with a comment naming decision 0022 |
| `docs/how-to/develop-locally.md` | shared, own lines | only if the step 4 ruling puts the installer in `just initialize`: what `just initialize` installs, and that a stale pin's failure there is tolerated |
| `docs/tutorials/first-change.md` | shared, own lines | only if the step 4 ruling puts the installer in `just initialize`: its list of what `just initialize` installs |
| `docs/reference/configuration.md` | shared, own lines | a row for `tools/quint-studio/studio.txt` and the pins table |
| `docs/reference/quality-gates.md` | shared, own lines | gate 2's row and the recipes that reach the network |
| `docs/explanation/security-model.md` | shared, own lines | Studio checked by its observed hash, the limit of that check, and what the pin does not cover at run time (ruling 9), as QS01's Open point 7 lists it |
| `docs/project/repository-map.md` | shared, own lines | `tools/quint-studio/` and the two scripts |
| `.scratch/quint-studio/QS03-pinned-studio.md` | ticket | `status:`, the hand-back notes |
| `.scratch/quint-studio/README.md` | shared, own lines | QS03's Status cell |

## Steps

1. **Worktree, baseline and QS01's facts.** Create the worktree on
   `ticket/qs03-pinned-studio` from the base the maintainer names, and record the base
   and its full commit id. Check that it holds both QS01's hand-back, with its "Rulings
   after the hand-back" section, and `.scratch/quint-studio/README.md` stating rulings 1
   to 10; if either is missing, **stop** and report. Run `just initialize` (network,
   authorised) and `just check` on the untouched worktree, and quote its last line. Read
   QS01's claim 12, "Facts for QS03" and Open point 7, and write
   `ai_tmp/qs03/amendments.md` as QS02's step 1 does. The amendments carry the
   particulars this ticket leaves to them: how the version is taken, the pattern
   `version` must match, and how the redirects and the final URL are read.
2. **Read before writing** (network, authorised). Read the redirects the
   `stable/latest` URL takes with the request QS01's "Facts for QS03" records as
   following them, which the `curl -fsSIL` of this ticket's first draft is not, with the
   installer's flags, and record each redirect and the final URL (claim 2). Download the
   AppImage into a new, empty `ai_tmp/qs03/download/` and compute its SHA-256. If it
   differs from QS01's, a new build has shipped: **stop** for the maintainer, who
   reviews it before it is pinned, with its version taken the way QS01 claim 12 and
   "Facts for QS03" record it (claim 1). Never copy a hash from a page or a chat. Write
   `ai_tmp/qs03/plan.md`: the pin file's content, each script's outline against "Design
   proposed" as amended, and the edit to each page in Files touched.
3. **Adversarial review** (checkpoint 1: conformance and breakage, over
   `ai_tmp/qs03/plan.md` and `ai_tmp/qs03/amendments.md`, before any tracked file
   changes). Questions:
   - Can the installer leave, or skip over, an AppImage whose hash is not the pin's?
   - Can a mismatch damage an existing install, or leave a temporary directory behind?
   - Could a redirect downgrade the download to plain HTTP?
   - Can a symlinked `.tools` or `.tools/quint-studio` carry the download or the install
     outside the worktree, or give QS04 a tree this installer never checked? Can a
     symlink at the AppImage's path or the stamp's pass the skip test?
   - Does any page claim the pin makes installs reproducible, that an older build can
     never be fetched, that anything reads a version from the build, or that the pin
     covers what Studio does at run time (ruling 9)?
4. **Red: the gate.** **Stop** first for the maintainer's ruling on "Design proposed" as
   amended, with the checkpoint's findings in hand, and record it. Then add the pin file,
   `scripts/check-quint-studio-pin.sh` and the `lock-check` line. Save the pin file to
   `ai_tmp/qs03/studio.txt.saved`. Show `just lock-check` passing. Then, each on an edit
   restored from the saved copy afterwards, show it failing and quote each message:
   `url=http://` in place of `https://`; the `version=` line removed; `sha256=` given 63
   digits; `reviewed=2026-13-01`; a fifth key added. After the last restore,
   `cmp tools/quint-studio/studio.txt ai_tmp/qs03/studio.txt.saved` exits 0.
5. **The installer.** Add `scripts/install-quint-studio.sh`,
   `just install-quint-studio`, and, if the step 4 ruling puts the installer in
   `just initialize`, the line in `scripts/initialize.sh`. Then, quoting each run and
   its exit status and restoring each edit afterwards:
   - with no `.tools/quint-studio/` there (`test ! -e`, after removing one an earlier
     run left), `just install-quint-studio` (network, authorised) installs and writes
     the stamp;
   - a second run skips and says so;
   - one byte appended to the installed AppImage, with `chmod u+w` before the append and
     `chmod 0555` after it, so that the mode reads `555` again (`stat -f '%Lp'`, quoted)
     and only the hash differs: the installer replaces it (network, authorised);
   - the stamp's `version=` edited: the installer replaces the install (network,
     authorised);
   - `chmod u+w` on the AppImage: the installer replaces it (network, authorised);
   - the installed AppImage moved to `ai_tmp/qs03/` and a symlink to it left at its
     path, the target still the pinned bytes at mode `0555`, and separately the same
     with the stamp: the installer and `--check` each refuse, exiting 1 and naming the
     recovery, and the target is unchanged (its SHA-256 and `ls -la` before and after);
   - `sha256=` changed by one digit, with the stamped install in place: the installer
     (network, authorised) fails, prints both hashes, the final URL and the re-pin
     procedure's location, leaves the existing install byte for byte as it was
     (`cmp` against a copy saved to `ai_tmp/qs03/` first), and leaves no temporary
     directory;
   - the same with `.tools/quint-studio/` removed first: it fails the same way and
     leaves no `.tools/quint-studio/`;
   - `.tools/quint-studio` replaced by a symlink to a new, empty directory under
     `ai_tmp/qs03/`, and separately `.tools` moved aside and replaced by a symlink to a
     copy of it under `ai_tmp/qs03/`: the installer and `--check` each refuse, exiting 1
     and naming the recovery, and the symlink's target is unchanged (`ls -la` before and
     after);
   - the host check, with `uname` shadowed as in QS02's installer step: it refuses;
   - the pin restored and `just install-quint-studio` run once more (network,
     authorised);
   - only if the step 4 ruling puts the installer in `just initialize`, with the stamped
     install in place: `just initialize` (network, authorised) runs the installer, which
     skips, and exits 0; then, with `sha256=` changed by one digit, `just initialize`
     (network, authorised) prints the installer's mismatch report and a line of its own
     saying that the failure is tolerated, still runs every line of
     `scripts/initialize.sh` after that one, and exits 0, with the install byte for byte
     as it was; then the pin is restored (`cmp` against the saved copy) and
     `sh scripts/install-quint-studio.sh --check` exits 0.
6. **Nothing from `PATH`.** Show that the installer calls no external utility but
   `curl`, `shasum`, `sed`, `mktemp`, `chmod`, `stat`, `mv`, `rm`, `uname` and `sh` (for
   the pin check), shell builtins aside, and that a `quint-studio` on `PATH`, from a
   stub under `ai_tmp/qs03/`, changes nothing it does. Show the mode check reading the
   exact mode: `chmod 0500` on the installed AppImage, which still passes `test -x` and
   fails `test -w`, makes `--check` exit 1; restored, `--check` exits 0.
7. **No network.** Over the stamped install, run `just install-quint-studio` under
   §11's macOS denial, `sandbox-exec -p '(version 1)(allow default)(deny network*)'`,
   with both of §11's `curl` negative controls failing inside the same denial, and quote
   all three exit codes (claim 3). The installer's run must exit 0 and print its own
   skip message, the one step 5's second run printed, and the quote shows it. Exit 0
   alone is not the proof: an installer that tried the network, failed and went on would
   exit 0 too.
8. **Rebase and words.** Rebase onto, or merge, a base that holds QS02. If the step 4
   ruling put the installer in `just initialize`, put its line in
   `scripts/initialize.sh` where Files touched says, now that the base shows whether
   QS02's line is there. Remove `.tools/quint-studio/`, so that step 5's first run
   installs afresh, and rerun every quoted command of steps 4 to 7 there (step 5's runs,
   its `just initialize` runs among them if the ruling made them, and step 7's reach the
   network, authorised), replacing each earlier quote, since the rebase made them stale
   (§11, "Quoted evidence names its commit"). Edit each page in Files touched. Run
   `just check-docs` and `just check-agents`.
9. **Adversarial review** (checkpoint 2: conformance and breakage, over the diff with the
   pages included, before the final commit). A fix made here, like the baseline, every
   quote and any later request to push, follows `.scratch/quint-studio/README.md`,
   "Rules every ticket holds". Questions:
   - Does `lock-check` stay offline and read-only, and does `just check` stay free of the
     network?
   - Could Verification pass while the installed AppImage's hash differed from the pin?
   - Does every page agree on what the pin guarantees and what it does not?
   - If the installer is in `just initialize`, can a stale pin fail a new worktree's
     first run, or hide the failure of another line?
10. **Commit and hand back.** Commit the work. Rerun Verification and quote it, headed by
    the full commit id. Set `status: done` here and in `.scratch/quint-studio/README.md`,
    write the hand-back notes, and commit the record. On the record commit, run
    `git diff --name-only HEAD~1 HEAD`, which must list only this ticket and the
    README, then `just check` and `git status --short`, and report their output to the
    maintainer with the hand-back, headed by that commit, since a commit cannot quote
    its own check. If any fails, fix the cause in a new commit and run all three again.
    **Stop** before pushing or opening a pull request: both need authorisation
    (`tickets/CONVENTIONS.md` §11, "Separately authorised actions").

## Acceptance criteria

- `tools/quint-studio/studio.txt` names the URL, the version string and the hash the
  maintainer reviewed, and the review date; each mutation of step 4 makes
  `just lock-check` fail, each quoted.
- `just install-quint-studio` installs on a match, skips a stamped install, replaces a
  changed or re-moded one, the one whose hash alone changed at mode `555` among them,
  refuses a mismatch with both hashes and the re-pin procedure while leaving any
  existing install unchanged and no temporary directory, refuses a symlinked `.tools` or
  `.tools/quint-studio`, and a symlink at the AppImage's path or the stamp's whose
  target is otherwise valid, leaving its target unchanged, and refuses another host,
  each quoted.
- `--check` exits 1 on a mode other than `0555`, `0500` among them, quoted.
- `just install-quint-studio` over a stamped install exits 0 and prints its own skip
  message under the network denial, with both negative controls failing.
- If the step 4 ruling puts the installer in `just initialize`: `scripts/initialize.sh`
  runs it, `just initialize` over a stamped install exits 0, and over a stale pin it
  reports the installer's failure, runs the lines after it and exits 0, each quoted, at
  step 5 and again at step 8.
- `AGENTS.md` lists `just install-quint-studio` among the recipes that reach the
  network, and `just check-agents` passes.
- The pages say what the pin guarantees and what it does not: it detects drift, the
  installer cannot rely on fetching an older build once `stable/latest` has moved,
  nothing checks the version against the build, and it does not cover what Studio does
  at run time (ruling 9), which decision 0022 and `docs/explanation/security-model.md`
  say as QS01's Open point 7 lists it.
- Each claim has its outcome recorded.
- Both checkpoints are recorded as §14's Record asks, with AP01's deltas.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit, and again after the record
  commit, as step 10 reports.

## Verification

Run from a file as one `sh` script; `set -eu` stops it at the first command that fails.
No pipeline carries a result: each command writes to a file, its exit status is checked,
and the file is matched exactly.

```sh
set -eu
git rev-parse HEAD
pin_file=tools/quint-studio/studio.txt
appimage=.tools/quint-studio/quint-studio.AppImage
out=ai_tmp/qs03/verify
mkdir -p "$out"
cp "$pin_file" "$out/studio.txt"
restore() {
    cp "$out/studio.txt" "$pin_file"
    if [ -f "$appimage" ]; then chmod 0555 "$appimage"; fi
}
trap restore EXIT

# Green first: the offline check passes, so the install below cannot download.
just lock-check
sh scripts/install-quint-studio.sh --check
just install-quint-studio >| "$out/install.log" 2>&1
pin=$(sed -n 's/^sha256=//p' "$pin_file")
test -n "$pin"
grep -Fx "sha256=$pin" .tools/quint-studio/.pachinko-stamp
test -f "$appimage"
sum=$(shasum -a 256 "$appimage")
test "${sum%% *}" = "$pin"
mode=$(stat -f '%Lp' "$appimage")
test "$mode" = 555

# Red: a malformed reviewed= fails the gate with the pin check's own message.
sed 's/^reviewed=.*/reviewed=2026-13-01/' "$out/studio.txt" >| "$pin_file"
rc=0; just lock-check >| "$out/lock-check.log" 2>&1 || rc=$?
cp "$out/studio.txt" "$pin_file"
test "$rc" -eq 1
grep -F 'tools/quint-studio/studio.txt: reviewed:' "$out/lock-check.log"
git diff --exit-code "$pin_file"

# Red: a mode that test -x would pass is refused by the exact mode check.
chmod 0500 "$appimage"
rc=0; sh scripts/install-quint-studio.sh --check >| "$out/check.log" 2>&1 || rc=$?
chmod 0555 "$appimage"
test "$rc" -eq 1
grep -F 'just install-quint-studio' "$out/check.log"
sh scripts/install-quint-studio.sh --check

just check-docs
just check-agents
just check
status=$(git status --short)
test -z "$status"
```

The last `--check` is the green run after the red one: a check that refused a correct
install would fail it. The EXIT trap restores the pin file and the mode if any line
fails between a mutation and its restore. Steps 4 to 7 hold the other mutations, the
refusal on a mismatch, the network denial with the installer's skip message, and the
`just initialize` runs if the ruling made them, whose output is quoted there.

## Open points

- Whether `just initialize` runs `just install-quint-studio`, tolerating its failure on
  a stale pin. The design proposes it does not; the maintainer rules at step 4.

## Hand-back notes

### 1. Base and branch

Worktree `/Users/scutting/.supacode/repos/pachinko/QS03`, made with
`supacode repo worktree-new --branch ticket/qs03-pinned-studio --base quint-studio-smolmachine --name QS03`,
on `ticket/qs03-pinned-studio`. Base `quint-studio-smolmachine` at
`4a8e7c7bf56d2849b2d5dbe225df354b42dedbf3` (PR 57's merge, which holds QS02). It holds
QS01's hand-back with "Rulings after the hand-back" (its line 3306) and the README's rulings
1 to 10. Hooks were not installed from this worktree. The base had not moved by step 8
(`git rev-parse quint-studio-smolmachine` printed the same id), so nothing was rebased.
Work commit `9203855540d53f7834293e04295a8d7b9c810ef6`.

### 2. Baseline

`just initialize` (network, authorised) exit 0. Then `just check` on the untouched worktree,
at `4a8e7c7bf56d2849b2d5dbe225df354b42dedbf3`, no changes:

```text
All checks passed and the worktree is unchanged.
check exit 0
status exit 0
```

### 3. QS01's facts and the amendments

From QS01's "Facts for QS03", claim 12 and Open point 7 (`ai_tmp/qs03/amendments.md`, A1 to
A13): the URL `https://studio.quint.sh/dl/stable/latest/appimage-x86_64`; redirects read
from a `GET` with `-D` and `-w '%{url_effective}'`, since the second hop answers `HEAD`
with 405; `version=` taken from the final URL's `/dl/stable/<version>/` segment, since the
build prints none, matching `[0-9]+\.[0-9]+\.[0-9]+`; the hash recomputed, never copied.
Carried from QS02's installer: fixed `PATH`, the `BASH_FUNC_` guard, absolute helpers and
the `env -u` recipe form; SHA-256 by the pixi Python's `hashlib`, not `shasum`; `curl -q`;
the install lock `.tools/quint-studio.lock` by QS02's protocol; the stamp by
`O_CREAT|O_EXCL|O_NOFOLLOW` and the old tree moved aside first; the mismatch report also
printing the final URL's version.

Step 2 (network, authorised) at `4a8e7c7`, no changes: one `GET` with the installer's
flags exited 0, `200 2`. It went 307 to
`https://quint-studio-delivery.quint-studio.workers.dev/dl/stable/latest/appimage-x86_64`,
then 302 to
`https://quint-studio-delivery.quint-studio.workers.dev/dl/stable/0.3.0/linux-x86_64-appimage/Quint%20Studio_0.3.0_amd64.AppImage`,
then 200, `application/vnd.appimage`, 203065848 bytes. The hash was
`47d20dafa93dff0f465b748841d43c1555a935636e398b5ea8c383c0b72524da`, by `hashlib` and by
`shasum`. A shell `test` against QS01's `04a820c8…532c` reported a difference: a new build,
0.3.0, had shipped since 2026-11-25. Step 2 stopped for the maintainer (section 4).

### 4. Ruling

Step 2 (`ai_tmp/qs03/ruling-step2.md`), verbatim:

- To the stop: "option 1. Also escalate to Fable for advice. And then, furthermore, you
  could also escalate to Codex Astra for advice as well." Option 1 was "Gather notes, then
  ask". Upstream publishes no changelog for 0.3.0. Fable (a `fable` subagent) advised
  pinning after a static comparison. Codex Astra (`codex exec -m gpt-6-astra`, read-only)
  advised a narrow guest smoke test first.
- "Both". The static comparison (`ai_tmp/qs03/bin/compare-appimages.py`, log
  `ai_tmp/qs03/logs/step2-compare.txt`, exit 1) reproduced 46 of the 47 figures it checked.
  The 47th was an artefact of string extraction (run-on PostHog host strings). It found
  455 of 460 files byte-identical, `AppRun` and `DT_NEEDED` unchanged, the `serve` help
  equal, and the main binary, `loops`, `quint-rs` and two GStreamer libraries changed, with
  three database migrations added. The guest smoke test (`ai_tmp/qs03/smoke/report.md`)
  showed extraction from a hashed guest-disk copy working, `--version` exit 2, `serve` 401
  without the token and 200 with it, and MCP `initialize` working. `tools/list` returned 21
  tools, adding `define_component`. Its machine state was purged.
- "Pin 0.3.0 (Recommended)"; `reviewed=`: "2026-11-30 (Recommended)".

Step 4 (`ai_tmp/qs03/ruling.md`), after the brief `ai_tmp/qs03/ruling-brief.md` and
checkpoint 1's two rounds, verbatim:

- Tier: "QS02 parity (Recommended)". The design is "Design proposed" as amended, at QS02's
  level. Three mechanisms triage had added were dropped and their limits stated instead:
  an inode-tagged publication trap, a one-read pin snapshot with a second run, and a
  directory-permission refusal.
- `just initialize`: "Not in initialize (Recommended)".
- The two stale sentences outside Files touched: "Fix, as a departure (Recommended)".
- Verification: "Stricter, a departure (Recommended)".

### 5. Claims

| # | Outcome |
| --- | --- |
| 1 | First half fails: `stable/latest` had moved to 0.3.0 (`47d20daf…24da`), not QS01's build. Second half holds: the maintainer reviewed 0.3.0 (static comparison and guest smoke test) and ruled to pin it before it was pinned. |
| 2 | Holds: the `GET` with `--proto '=https' --proto-redir '=https'` followed a 307 and a 302, both `https://`, to a 200, exit 0. |
| 3 | Holds: under the denial, `just install-quint-studio` exit 0 with its own skip line, and both controls failed (6 and 7). See section 11. |

### 6. What landed

`tools/quint-studio/studio.txt` (the pin); `scripts/check-quint-studio-pin.sh` (gate 2, the
last line of `lock-check`); `scripts/install-quint-studio.sh` with `--check`, run by
`just install-quint-studio`; the pages in Files touched. `just initialize` is unchanged. The
installer calls `/usr/bin/env`, `/usr/bin/grep`, `/usr/bin/printf`, `/usr/bin/uname`,
`/bin/sh`, `/usr/bin/sed`, `/bin/mkdir`, `/usr/bin/mktemp`, `/usr/bin/curl`, `/bin/chmod`,
`/bin/mv`, `/bin/rm`, `/usr/bin/lockf`, `/bin/ls` and the pixi Python, each by absolute
path. It uses no `shasum` and no `stat`. The pin check also uses `/usr/bin/tr` and
`/usr/bin/cmp`, to refuse any byte that is not printable ASCII, tab or newline.

### 7. The gate and the installer, red and green

The tests are scratch (`ai_tmp/qs03/tests/`). Red was shown before each script existed:
`pin.sh` 64 of 65 failed (exit 127, no script); `offline.sh` 108 of 137, `extra.sh` 6 of 27
and `install.sh` 82 of 106 failed with no installer. The test harness and the installer had
different authors. They were written to a shared interface, `ai_tmp/qs03/contract.md`.

Green, rerun after checkpoint 2's fixes at `9203855540d53f7834293e04295a8d7b9c810ef6`, no
uncommitted changes (`ai_tmp/qs03/evidence/step-*.log`): `pin.sh` 0 of 87 failed,
`install.sh` (live, network, authorised) 0 of 130, `offline.sh` 0 of 200, `extra.sh` 0 of
41, each `exit 0`.

Step 4, the five mutations through `just lock-check`, each restored from
`ai_tmp/qs03/studio.txt.saved`, then `cmp` exit 0 (at `9203855`):

```text
ok   lock-check passes on the committed pin (exit 0)
ok   url=http:// (exit 1)
     > tools/quint-studio/studio.txt: url: 'http://studio.quint.sh/dl/stable/latest/appimage-x86_64' is not https:// followed by no whitespace, control character, [, ], { or }
ok   version= removed (exit 1)
     > tools/quint-studio/studio.txt: version: must appear exactly once; it appears 0 times
ok   sha256= of 63 digits (exit 1)
     > tools/quint-studio/studio.txt: sha256: '47d20dafa93dff0f465b748841d43c1555a935636e398b5ea8c383c0b72524d' is not 64 lowercase hex digits
ok   reviewed=2026-13-01 (exit 1)
     > tools/quint-studio/studio.txt: reviewed: '2026-13-01' is not a date: month 13
ok   a fifth key (exit 1)
     > tools/quint-studio/studio.txt: channel: not one of url=, version=, sha256= or reviewed=, a comment or blank: channel=stable
```

The other cases run under macOS `/bin/sh` and `/bin/dash`:

- dates, among them `2026-08-09` passing and `1900-02-29` failing;
- an uppercase hash, with and without `GREP_OPTIONS=-i`;
- a curl glob, a space, CR, NUL, `0x01` and a high byte in the file;
- duplicate keys, a symlinked or missing pin, and an exported function.

Under dash the exported-function case exits 0: dash drops a variable whose name is not
valid, so it neither imports the function nor passes it to `env`.

Step 5, live (`step-install.log`, at `9203855`):

- **Fresh install:** `install-quint-studio: installed Quint Studio 0.3.0 (sha256 47d20dafa93dff0f465b748841d43c1555a935636e398b5ea8c383c0b72524da) into .tools/quint-studio.`, at mode `555`.
- **Second run:** `install-quint-studio: Quint Studio 0.3.0 is installed and matches its stamp; nothing to do.`
- **Replaced, each with the installed line:**
  - a byte appended (`stat -f %Lp` reads `555` after it);
  - the stamp's `version=` edited;
  - `chmod u+w` (mode `755`).
- **A symlink at the AppImage, and separately at the stamp:** the installer and `--check`
  each exit 1 with
  `… is a symlink; it must be a regular file this installer wrote. Remove the symlink itself (not its target), then run just install-quint-studio`.
  The target's SHA-256 and `ls -la` are unchanged, and no temporary directory is left.
- **`sha256=` changed by one digit, install in place:** exit 1 with
  `install-quint-studio: checksum mismatch: nothing was installed`. It prints the pinned
  `57d2…24da`, the downloaded `47d20daf…24da`, the final URL and
  `re-pin: docs/how-to/maintain-dependencies.md, "Quint Studio"`. Both installed files are
  `cmp`-equal to the copies saved first, and no `.tools/install-quint-studio.*` is left.
- **The same with no tree:** exit 1, and no `.tools/quint-studio` afterwards.
- **`.tools/quint-studio` symlinked to an empty directory, and `.tools` symlinked to a
  copy:** the installer and `--check` each exit 1. Each target's recursive manifest and
  `ls -la` are unchanged.
- **Pin restored and installed again:** the installed line.

Offline (`step-offline.log`), in a fake root whose `curl`, `uname` and `mv` are stubs:

- the host refusal (`macOS on arm64 only (ruling 4, decision 0022)`);
- repairs, and the mismatch printing the exact downloaded digest;
- an old tree with a non-empty `0555` subdirectory, and one whose own directory is `0555`
  (code-review's finding), each replaced with nothing left;
- an immutable file named as a leftover;
- the lock tests:
  - a holder makes the installer exit 1 with `is held by another process`;
  - `lockf -s -t 0` exits 75 while the installer is paused in `curl` and again
    mid-publication;
  - `--check` returns while a holder still holds the lock;
- `GREP_OPTIONS` and exported-function runs;
- an `sh -x` traced install down the download branch, with no command word off the list.

Step 6 (`step-extra.log`):

- **(a)** A literal-path inventory of the installer, equal to section 6's list.
- **(b)** Stubs named `quint-studio`, `curl`, `shasum`, `uname` and the rest on `PATH`.
  A positive control shows a stub writes its marker. The skip and `--check` runs then
  print the same with and without the stubs, and no marker exists.
- **(c)** Exact mode. `chmod 0500`: `test -x` passes and `test -w` fails, and `--check`
  exits 1 with `(.tools/quint-studio/quint-studio.AppImage has mode 0500, not 0555); run just install-quint-studio`.
  After `chmod 0555`, `--check` exits 0.

### 8. Checkpoint 1 record

Codex Sol, `codex exec -m gpt-6.2-sol -s read-only` (codex-cli 0.172.0), AP01's command form
(`< /dev/null`, `>|`, `pgrep -f 'QS03-1/last-'`). It ran over `ai_tmp/qs03/plan.md` and
`amendments.md` before any tracked file changed. Raw files are in `ai_tmp/review/QS03-1/`.

- **Round 1: 22 findings, all valid** (`verdicts.md`); triage was a fresh subagent.
  - C01/B02 (high): the path checks did not bind later operations. Answered by a stated
    trust boundary.
  - B01 (high): an inherited `SHELLOPTS=noexec` makes `sh` run nothing. Answered by the
    supported invocation.
  - B03 (high): the pin was read twice, and `curl` lacked `--`. Answered by `--`.
  - C02/B04: no recovery after the old tree moved aside. The limit is stated.
  - C03/B07: QS04's lock is QS04's to rule; it is an open point here.
  - C04: stale pages, which the departure fixed.
  - C05: section 7 was incomplete; it was completed.
  - C06/B12: weak test assertions, made exact.
  - C07/B06: octal `08`/`09` in date arithmetic. Fixed, with dash cases.
  - C08 and C09: wording.
  - B05: `GREP_OPTIONS`, now unset.
  - B08: the skip line was not matched; it is now matched with `grep -Fx`.
  - B09: the offline `curl` fixture.
  - B10 and B11: the smoke wrappers' exit codes. The logs are cited instead.
  - B13: the `--max-filesize` version dependency, which is stated.
- **Round 2: 14 findings over the fixes, all valid** (`verdicts-2.md`).
  - C2-01/B2-01 (high): the directory-permission assumption was unchecked. It is a stated
    precondition under the parity ruling.
  - C2-02/B2-02/B2-03: the pin snapshot and NUL. Under parity, NUL is refused by the byte
    check (checkpoint 2).
  - C2-03/B2-05: the rename-boundary signal. The limit is stated.
  - C2-04/B2-07: how long QS04 holds the lock. An open point.
  - C2-05: directory targets compared by manifest.
  - C2-06: `curl -q` listed for the ruling.
  - C2-07: QS02's `Justfile` comment left alone.
  - B2-04: the curl stub's literal digest.
  - B2-06: the reverse lock-lifetime test.
- **Applied:** to the scratch plan only. The step 4 ruling then set the design at QS02
  parity.
- **Handed back:** the stale lines in decision 0021 and `develop-locally.md`, later
  authorised as a departure; QS02's `GREP_OPTIONS` hole; `Justfile:2`'s `set shell`; QS04's
  lock.

### 9. Checkpoint 2 record

Codex Sol, the same command form, over `ai_tmp/review/QS03-2/diff.patch`: the diff from
`4a8e7c7` with the untracked files as new-file diffs. There were 15 findings, none high, so
there was one round. Verdicts are in `ai_tmp/review/QS03-2/verdicts.md`; all 15 are valid.

- **Applied to the scripts:**
  - C01/B02: a NUL or high byte passed the gate. The pin check now refuses any byte other
    than printable ASCII, tab and newline.
  - C02/B03: a failed cleanup after "installed". `chmod -R u+w`, then removal before the
    installed line; a leftover is named and the run exits 1.
  - B01: the `env -u` form for `--check`, said in decision 0022 and the header.
  - C05: a mid-run edit of `version=` or `sha256=` fails the next `--check`; one of
    `url=` or `reviewed=` does not. This is said exactly.
- **Applied to the pages:** C04/B08, the how-to's drift wording and `&&` in the re-pin
  procedure.
- **In the stricter Verification:** C03/B04.
- **Evidence, rerun with full commands and commit headings:** C06 and C07.
- **Tests strengthened:** B05, B06 and B07.

`code-review` (high) then ran. Its first run reviewed a stale `origin/HEAD` range, QS02's
scripts, and those findings are handed back (Open point 5). The rerun over QS03's two
scripts found:

- **Important, applied:** an old tree whose own directory is mode 0555 could not be moved
  aside. Now `chmod u+w` runs first, with a recovery message. It was shown red without the
  fix and green with it (offline).
- **Nit, applied:** the EXIT trap names a leftover temporary directory.
- **Nits, Open point 3:** a `.DS_Store` forces a reinstall; no `curl` stall timeout; no
  committed test.

Every check after the fixes ran at `9203855`: the reruns in section 7, step 7 in section 11,
and Verification in section 11.

### 10. Departures

1. **The pinned build is 0.3.0, not QS01's 0.2.11.**
   - The maintainer reviewed it by a static comparison and a guest smoke test, by their
     leave against the non-goal "No run of Studio".
   - The smoke test wrote machine state outside the worktree:
     `~/Library/Caches/pachinko/smolvm/qs03-4afc7105/` and `/tmp/pachinko-smolvm-4afc7105`.
     `just smolvm-purge` removed both, and its lock was kept by design.
   - Fable and Codex Astra advised, at the maintainer's request.
2. **The design is at QS02 parity, as ruled.** Step 6's utility list is section 6's: the
   pixi Python replaces `shasum`, and `stat` is not used.
3. **Two sentences outside Files touched were fixed, as ruled:**
   `docs/decisions/0021-project-managed-quint-cli.md` and `docs/how-to/develop-locally.md`.
4. **Verification is stricter than the ticket's text, as ruled.**
   - `git rev-parse HEAD` comes first.
   - `grep -Fx` matches the exact skip line in `install.log`.
   - Every `--check` runs as `/usr/bin/env -u SHELLOPTS -u BASH_ENV -u ENV -u PS4 /bin/sh …`.
5. **Step 8's rebase was a check:** the base had not moved. The quotes were rerun at the
   work commit, after checkpoint 2's and code-review's fixes.
6. **The host check ran in the offline fake root, with a stubbed `uname`.** It could not
   run live, because the fixed `PATH` puts a `PATH` stub out of reach. This is QS02's
   departure 5.
7. **The scripts are mode 0755**, like QS02's.
8. **The `--check` form of the exported-function guard prints the plain `install-quint-studio:`
   prefix.** The guard runs before the mode is parsed, because an imported function can
   shadow `[`.

### 11. Verification

Step 7, at `9203855540d53f7834293e04295a8d7b9c810ef6`, no uncommitted changes
(`ai_tmp/qs03/evidence/step7-denial.log`):

```text
$ sandbox-exec -p '(version 1)(allow default)(deny network*)' /bin/sh -c '...'
--- the /bin/sh -c script, verbatim:
just install-quint-studio >| ai_tmp/qs03/evidence/step7-install.out 2>&1; echo "just install-quint-studio exit $?"; cat ai_tmp/qs03/evidence/step7-install.out
curl -fsS --max-time 10 https://static.rust-lang.org >/dev/null; echo "control 1 exit $?"
curl --noproxy "*" -fsS --max-time 10 https://1.1.1.1 >/dev/null; echo "control 2 exit $?"
---
just install-quint-studio exit 0
/usr/bin/env -u SHELLOPTS -u BASH_ENV -u ENV -u PS4 /bin/sh scripts/install-quint-studio.sh
install-quint-studio: Quint Studio 0.3.0 is installed and matches its stamp; nothing to do.
curl: (6) Could not resolve host: static.rust-lang.org
control 1 exit 6
curl: (7) Failed to connect to 1.1.1.1 port 443 after 0 ms: Couldn't connect to server
control 2 exit 7
sandbox-exec exit 0
install-quint-studio: Quint Studio 0.3.0 is installed and matches its stamp; nothing to do.
grep -Fx skip line exit 0
```

The Verification script, from the file `ai_tmp/qs03/verify.sh`, run as `sh -x` at
`9203855540d53f7834293e04295a8d7b9c810ef6` (`ai_tmp/qs03/evidence/verify.log`), selected
lines:

```text
9203855540d53f7834293e04295a8d7b9c810ef6
+ grep -Fx 'install-quint-studio: Quint Studio 0.3.0 is installed and matches its stamp; nothing to do.' ai_tmp/qs03/verify/install.log
install-quint-studio: Quint Studio 0.3.0 is installed and matches its stamp; nothing to do.
+ grep -Fx sha256=47d20dafa93dff0f465b748841d43c1555a935636e398b5ea8c383c0b72524da .tools/quint-studio/.pachinko-stamp
tools/quint-studio/studio.txt: reviewed: '2026-13-01' is not a date: month 13
install-quint-studio --check: refused: Quint Studio 0.3.0 is not installed as tools/quint-studio/studio.txt pins it (.tools/quint-studio/quint-studio.AppImage has mode 0500, not 0555); run just install-quint-studio
Validated 50 pages and 51 canonical topics.
Validated AGENTS.md, 2 adapters, and 14 skills.
All checks passed and the worktree is unchanged.
+ status=
+ test -z ''
verify exit 0
```

The record commit's own `git diff --name-only HEAD~1 HEAD`, `just check` and
`git status --short` are reported to the maintainer with this hand-back, headed by that
commit, since a commit cannot quote its own check.

The integration rerun (README, "The integration rerun comes before any request to
push"). On 2026-11-30 the maintainer authorised the push of `ticket/qs03-pinned-studio`
and a pull request into `quint-studio-smolmachine` (`tickets/CONVENTIONS.md` §11,
"Separately authorised actions"). After `git fetch origin`, `quint-studio-smolmachine`
and `origin/quint-studio-smolmachine` both stood at
`4a8e7c7bf56d2849b2d5dbe225df354b42dedbf3`, the merge base, so nothing was rebased. The
same Verification script, run as `sh -x` at `71fd5107dba12a889bb7353b76103b8ab6cfcd55`,
no uncommitted changes (`ai_tmp/qs03/evidence/integration.log`), selected lines:

```text
71fd5107dba12a889bb7353b76103b8ab6cfcd55
install-quint-studio: Quint Studio 0.3.0 is installed and matches its stamp; nothing to do.
sha256=47d20dafa93dff0f465b748841d43c1555a935636e398b5ea8c383c0b72524da
tools/quint-studio/studio.txt: reviewed: '2026-13-01' is not a date: month 13
install-quint-studio --check: refused: Quint Studio 0.3.0 is not installed as tools/quint-studio/studio.txt pins it (.tools/quint-studio/quint-studio.AppImage has mode 0500, not 0555); run just install-quint-studio
Validated 50 pages and 51 canonical topics.
Validated AGENTS.md, 2 adapters, and 14 skills.
All checks passed and the worktree is unchanged.
+ test -z ''
verify exit 0
```

### 12. Open points

1. **QS04's lock.** QS03's `--check` takes no lock, and its caller is to hold
   `.tools/quint-studio.lock`. Checkpoint 1 proposed that `just studio up` hold it from
   before `--check` until `up` exits, with its descriptor closed in children, so that it
   covers reuse, the check before every `serve` and port-collision retries. QS04's own
   ruling decides this.
2. **Limits stated, not closed (checkpoint 1, round 2, and the parity ruling).**
   - `.tools` and the worktree are assumed writable only by the user. This is checked for
     nothing.
   - A `SIGKILL`, or a signal between `mktemp` making the directory and returning its name,
     can leave a temporary directory.
   - A tree that fails its check after the move stays in place and fails the next
     `--check`.
   - Round 2's fixes to the plan were reviewed only as code, at checkpoint 2.
3. **code-review nits, not applied.**
   - A `.DS_Store` in `.tools/quint-studio` fails the skip test, and then forces a download.
   - `curl` has no connect or stall timeout while the lock is held.
   - Neither script has a committed test, as with QS02's and AP02's.
4. `remove_tmp`'s `chmod -R u+w` also gives write permission to a file in an old tree that
   is hard-linked from elsewhere. This stays within the same-user boundary.
5. **Handed back, outside QS03.**
   - QS02's scripts share the `GREP_OPTIONS` hole QS03 closed.
   - Every `BASH_FUNC_` guard, QS03's included, refuses a variable whose multi-line value
     has a line starting `BASH_FUNC_`.
   - `Justfile:2`'s `set shell`, for B01.
   - code-review's first run, over QS02's scripts, reported three "important" findings:
     - `just install-smolvm` can remove the tree under a running machine;
     - the launcher's `HUP`/`INT`/`TERM` trap lets smolvm start after a `TERM`;
     - an interrupted id write leaves `.tools/smolvm-state-id.new` and refuses every later
       run.
     It also reported nits: an unchecked `/dev/urandom` read, no recovery named for a
     missing id file, a bare `exec 8<`, and `.scratch/` being committed.
6. **What QS04 and QS05 inherit.**
   - Their names and flags come from QS01's hand-back about 0.2.11.
   - 0.3.0 adds the MCP tool `define_component`.
   - Sign-in, a scan, Studio's git commands, `connect` and token rotation were not
     observed on 0.3.0.
   - QS05 reruns claims 10 and 15.
   - `stable/latest` moved within five days, and may move again before QS04 step 1.
7. **Pages that are not stale but have no Studio counterpart.**
   - `docs/how-to/develop-locally.md:28-29` lists the smolvm pin among the pinned tool
     files.
   - `docs/operations/maintenance.md:44` names smolvm's hand-moved pin.
8. **What a re-pin review consists of.** The how-to describes one and prescribes no tool.
   The static comparison script stays in `ai_tmp/`.
9. **Claim 12's wording.** Fable's static read found `0.2.11` as a string six times in
   0.2.11's main binary, and `0.3.0` seven times in 0.3.0's. QS01 wrote that nothing in the
   extracted tree names the version, and the smoke test saw only `quint-studio/0.0.0` in
   what the build prints. A string is not an interface, and nothing reads it.
10. **The pin check has never run on Linux.** Every run was on macOS, under `/bin/sh` and
    `/bin/dash` with the BSD tools. That `/usr/bin/tr` and `/usr/bin/cmp` exist on CI's
    Ubuntu, from coreutils and diffutils, comes from package knowledge, not from a run.
    CI's `just lock-check` will be the first GNU run. If either is missing, the check
    refuses the pin rather than passing it.
