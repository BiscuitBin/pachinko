---
id: QS06
title: "Finding out: can the guest image be built and hosted on GitHub"
status: done
depends_on: [QS05]
parallel_with: []
branch: ticket/qs06-guest-image
estimated_size: S
---

# QS06: Finding out: can the guest image be built and hosted on GitHub

## Context

After QS04, `just studio up` boots the project's machine from a base image pinned by
digest, and a provisioning step installs the guest's packages from a fixed
`snapshot.debian.org` timestamp. That is ruling 10, stated in the README of these
tickets, `.scratch/quint-studio/README.md`. The maintainer's words, on 2026-11-25, were:
"Got with option 1 for now, but create a follow up ticket for later (after mvp) to see
if we can build and host it as an artifact on github." Option 1 was that dated snapshot.
This is the follow-up ticket. It depends on QS05 because the lead reads "after mvp" as
after the first working version, QS02 to QS05; that reading is the lead's.

It is a finding-out ticket, as QS01 was. It changes no tracked file except this ticket
and its Status cell in the README. Everything it builds lives in `ai_tmp/qs06/`, or in
the machine state `just smolvm` keeps outside the worktree (ruling 5), and is thrown
away. Its hand-back notes are the deliverable.

Read these:

- `.scratch/quint-studio/README.md`, "The maintainer's rulings".
- `.scratch/quint-studio/QS04-just-studio.md`, its design and hand-back notes: the base
  image, the snapshot, the provisioning step and the packages it resolved.
- `.scratch/quint-studio/QS02-pinned-smolvm.md`, its hand-back notes, and
  `docs/decisions/0022-quint-studio-machine.md`.
- `tools/quint-studio/Smolfile`, `scripts/studio.sh`, and `just smolvm` in the
  `Justfile`.
- `.scratch/apalache/AP01-java-and-verify.md`, "Adversarial review", and
  `tickets/CONVENTIONS.md` §11, §13 and §14.

## Goal

An answer to the maintainer's question, in its two parts: can the guest image be built,
and can it be hosted as an artifact on GitHub. The guest image is the pinned base with
QS04's packages, which the Smolfile would name by digest in place of the package install
in QS04's provisioning step. The rest of that step, the git wrapper and the extraction
of Studio's AppImage, stays as QS04 wrote it.

The hand-back gives each part its own answer, "built" and "hosted": yes, no, "not
tested" or "not verified", with the reason, and never a yes or a no that the quoted
output of its claims does not show. With a yes, it gives the design a later ticket would
build. It answers the five claims below one by one, each with its evidence or with "not
tested"; claim 5 stays "not verified" unless the maintainer authorised the upload.

## Design proposed in this ticket

These are proposals. Step 1 amends them where QS04's or QS02's hand-back disagrees, and
the maintainer rules at step 4, with checkpoint 1's findings in hand. The workflow that
would build or publish the image is not designed here; that is a later ticket's.

- **The image holds the pinned base and QS04's packages, nothing else.** No file of the
  worktree, no credential, and not Studio's AppImage: ruling 1 pins that separately, and
  its licence for redistribution is unchecked. The packages come only from the snapshot
  QS04 records, never from a live mirror. The image stands in for the package install
  alone: this ticket runs neither the git wrapper's install nor the AppImage's
  extraction, so it does not need Studio installed.
- **The builder is not chosen here.** Step 2 reads the candidates on the day, and the
  plan names one, with what it installs and every place it writes.
- **The candidate** is the first build of step 5 that completes, and the candidate
  digest is the digest of its manifest for the guest's platform. Every later comparison,
  boot and upload names that digest, and with no candidate no upload is offered. It is
  booted locally, through `just smolvm`. If the pinned smolvm cannot take an image that
  no remote registry holds, claim 2 is "not tested" at step 6, with the reason, and an
  authorised upload can still show it at step 7.
- **Writes outside the worktree.** `just smolvm` writes the state directory, with the
  parents it is made under, the state link and the lock, as QS02 landed them. Ruling 5
  authorises those, and each step that writes them names them. `just smolvm` refuses a
  state root of the caller's, so there is no second state: "fresh state" is this
  worktree's state, removed with QS02's removal recipe and made again. Any other write
  outside the worktree, such as a builder's install, its daemon's store or its cache,
  is an "Authorisation required" stop before its first use, whether or not the builder
  is already installed. The plan keeps the builder's cache and output in
  `ai_tmp/qs06/` wherever the builder allows it.
- **Nothing leaves the machine without the maintainer's leave.** Pushing an image,
  uploading a release asset, adding or running a workflow, changing a package's
  visibility, deleting what was uploaded and any other change on GitHub are each an
  "Authorisation required" stop (`tickets/CONVENTIONS.md` §11, "Separately authorised
  actions"). Leave for one is not leave for the next.
- **Risks** (§13, §11). A package's visibility may need an organisation owner
  ("Organisation settings"). `just check` needs no network, and each step that does is
  named. A read of GitHub's API fails closed, since a 404 may be a refusal. No token is
  printed or written to a file ("Credentials").

## Claims this ticket checks

| # | Claim | Check |
| --- | --- | --- |
| 1 | Built: the image builds from the pinned base with QS04's packages; its package sources name only QS04's snapshot, and the version and the origin of each package installed are the ones QS04 recorded | step 5 |
| 2 | Booted: the pinned smolvm boots a new machine from the candidate digest, the guest reports the guest's platform, and QS04's packages are there with no package install run in the machine | step 6; step 7 if only an authorised upload can give smolvm the image; otherwise "not tested" |
| 3 | Reproducible: two builds that share no cache give the same digest for the guest's platform | step 5 |
| 4 | Form: GitHub can hold the image, as a container package or a release asset, in a form the Smolfile can name by digest | step 2, by reading; step 7 if an upload is authorised |
| 5 | Hosted: the candidate, uploaded and then fetched into fresh state by the exact reference the Smolfile would hold, has the candidate digest and boots | step 7, only if an upload is authorised; otherwise "not verified" |

## Non-goals

- No workflow, recipe, script, page or decision, and no change to the Smolfile or to
  QS04's provisioning step, which stays the supported route.
- No upload, and no other change on GitHub, without its own authorisation.
- No AppImage in the image, and no `CHANGELOG.md` entry.

## Adversarial review

This ticket follows `tickets/CONVENTIONS.md` §14, with the deltas
`.scratch/apalache/AP01-java-and-verify.md` writes under "Adversarial review" (T37 is
still todo). One delta overrides them: the reviewer is Codex Sol, `-m gpt-6.2-sol`, in
place of the `-m gpt-6-astra` that AP01's command and §14 print, by the maintainer's
choice of 2026-11-25. AP01's fallback to a fresh-context `claude-opus-5-5` subagent
still applies, and the hand-back notes record the model that ran. `<id>` is `QS06`.
The checkpoints have fixed numbers:

1. At step 3, over the plan, before anything is built.
2. At step 9, over the hand-back notes with the Verification output in them, before the
   record commit, which is the ticket's final commit.
3. From 3 onwards, in the order reached: one before each separately authorised action
   that is reached, over what its stop will ask for. A local commit is not such an
   action, nor is a write to the state ruling 5 authorises. A push, a pull request, an
   upload, the deletion of an upload, a change to a package's visibility, a workflow
   run and any other write outside the worktree, an install among them, are.

The hand-back records each checkpoint that did not run, and why.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `.scratch/quint-studio/QS06-guest-image.md` | ticket | `status:`, the hand-back notes |
| `.scratch/quint-studio/README.md` | shared, own lines | QS06's Status cell |

Everything else lives in `ai_tmp/qs06/`, which Git ignores, or outside the worktree as
"Writes outside the worktree" says, where step 8 removes it.

## Steps

Each step quotes its commands' output and exit status, headed by the commit (§11), with
any token or account identifier redacted as `<redacted>`.

1. **Worktree, baseline and the facts.** Create the worktree on
   `ticket/qs06-guest-image` from a base that holds QS05, which the maintainer names,
   and record the base and its full commit id. Show that the base also holds QS01's
   hand-back, with its "Rulings after the hand-back" section, and the README of these
   tickets with rulings 1 to 10; if either is missing, **stop** for the maintainer, who
   names the base. Run `just initialize` and `just install-smolvm` (network,
   authorised), and `just check` on the untouched worktree, and quote its last line.
   This ticket does not run `just install-quint-studio`: if `just initialize` reports
   that upstream has moved Studio's build, record it and go on. Read the hand-backs
   this ticket cites and write `ai_tmp/qs06/amendments.md`, as QS02's step 1 does.
2. **Read before building** (network, authorised: documentation and public, read-only
   requests; if smolvm's help is read through `just smolvm`, writes outside the
   worktree, authorised by ruling 5: the state, as step 6 names it). Read on the day:
   smolvm's help on how a machine is given its image, from a registry and without one;
   the builders that could make the image; and GitHub's documentation on container
   packages and release assets. Write `ai_tmp/qs06/plan.md`: the image's content; the
   builder, with every place outside `ai_tmp/qs06/` that it or its daemon would write;
   how two builds that share no cache are made and compared; how the pinned smolvm is
   given the candidate with no registry, or that it cannot be; what the Smolfile would
   name in each form GitHub offers; and every action that would leave the machine.
3. **Adversarial review** (checkpoint 1: conformance and breakage, over
   `ai_tmp/qs06/plan.md` and `ai_tmp/qs06/amendments.md`). Questions:
   - Could the image hold anything but the pinned base and QS04's packages?
   - Could the build reach a live mirror, or install a version QS04 did not record?
   - Could "the same digest" be claimed from one build, a shared cache or two tags?
   - Does any step leave the machine, or write outside ruling 5's state, with no stop?
4. **The ruling.** **Stop** for the maintainer's ruling on the plan, with the
   checkpoint's findings in hand, and record it. **Authorisation required**, for each
   place outside the worktree that the plan's builder would write, before its first
   use: run its checkpoint, ask, and record how it is removed. If the maintainer
   refuses and the plan has no builder left, there is no candidate: claims 1 to 3 are
   "not tested", steps 5 and 6 do not run, and the ticket goes on at step 7.
5. **Build, twice** (network, authorised: the base image and the snapshot; writes
   outside the worktree: ruling 5's state, as step 6 names it, if the build runs through
   `just smolvm`, and otherwise only where step 4 gave leave). Build the image twice,
   with the outputs under `ai_tmp/qs06/`. Each build has a cache and an output of its
   own that start empty, so that the second can read nothing the first wrote: quote
   where each lies and that it was empty. For each build quote its manifest for the
   guest's platform, that manifest's digest, and the platform it names. The first build
   that completes is the candidate. Compare the two digests (claim 3). Digests that
   differ are a finding, not a failure of the ticket: record what differs. For claim 1,
   quote the candidate's package sources, which must name only QS04's snapshot, and the
   version and the origin of each package installed, and compare them with QS04's
   hand-back. If only one build completes, claim 3 is "not tested". If none does, quote
   the failure as claim 1's outcome: there is no candidate, claims 2 and 3 are "not
   tested", step 6 does not run, and the ticket goes on at step 7.
6. **Boot** (network, authorised: the guest's egress; writes outside the worktree,
   authorised by ruling 5: the state directory with the parents it is made under, the
   state link and the lock, nothing else). By hand through `just smolvm`, give the
   pinned smolvm the candidate by the route the plan names, with no registry, and make
   a new machine from the candidate digest. Quote every command run on the machine and
   in it: none installs a package, and none is QS04's provisioning. Show it booted
   (claim 2): the digest the machine was made from is the candidate digest, a command
   in the guest reports the guest's platform, and the guest's package manager lists the
   packages of claim 1 at the versions recorded. Delete that machine, and show it gone.
   If smolvm cannot be given the candidate without a registry, quote that: claim 2 is
   "not tested" here, with the reason, and step 7 may still show it. A machine that is
   made and does not boot is claim 2's outcome, quoted.
7. **Hosting** (network: only what each stop below authorises, and then the guest's
   egress; writes outside the worktree, authorised by ruling 5: the state, as step 6
   names it). Record claim 4 from step 2's reading, as read and not run: a form is said
   to work only where claim 5 is shown for it. With no candidate, the step ends here: no
   upload is offered, and claim 5 is "not verified". With one, each of these is
   **Authorisation required**, separately and after its own checkpoint: an upload of the
   candidate as a container package or a release asset, with the fetch that follows it;
   a change to a package's visibility; a workflow added or run on GitHub, which no
   commit of this ticket carries; and the deletion of what was uploaded. If the
   maintainer declines the upload, claim 5 is "not verified", and claim 2 stays as step
   6 left it. If the upload is authorised:
   - upload the candidate, and quote the reference and the digest GitHub reports;
   - make the state fresh: delete any machine, remove this worktree's state with
     QS02's removal recipe, and show the state directory and the state link gone;
   - through `just smolvm`, give smolvm the image by the exact reference the Smolfile
     would hold in that form, or by the download and import that form needs, show that
     its digest is the candidate digest, and boot it as step 6 does (claim 5, and claim
     2 where step 6 could not show it). Delete that machine, and show it gone;
   - ask whether what was uploaded stays. Delete it only with that leave, and show it
     gone; otherwise record where it is and how to delete it.
8. **Clean up, write the notes and commit.** Remove the images and any download in
   `ai_tmp/qs06/`. Delete any machine left, remove this worktree's state with QS02's
   removal recipe, and show the state directory and the state link gone; name what that
   recipe leaves by QS02's design. Remove everything else the ticket wrote outside the
   worktree, the builder's install, store and cache among them, and show each gone; for
   anything that is to stay, ask the maintainer's leave and record it with how to remove
   it. Write the notes. Set `status: done` here and in
   `.scratch/quint-studio/README.md`, changing nothing else in the README, and commit.
9. **Verification, adversarial review and hand-back.** Run Verification on that commit
   and quote it in the notes, headed by the full commit id. Then run checkpoint 2
   (conformance and breakage, over the notes with their quoted output, Verification's
   included). Questions:
   - Does any outcome, or either answer, say more than its quoted output shows?
   - Is anything said to be hosted, pulled or booted that was only read about?
   - Is anything left outside the worktree, or on GitHub, that the notes do not name?
   - Does any quoted output hold a credential?

   The README's section "Rules every ticket holds" binds this ticket from step 1 on,
   and here it governs the evidence a fix from this checkpoint touches. Then commit the
   record. On the record commit, run `git diff --name-only HEAD~1 HEAD`, which must
   list only this ticket, then `just check` and `git status --short`, and report their
   output to the maintainer with the hand-back, headed by that commit. If any fails,
   fix the cause in a new commit and run all three again. **Stop** before pushing or
   opening a pull request: both need authorisation (§11, "Separately authorised
   actions"), and each, if the maintainer asks for it, has its own checkpoint first.

## Acceptance criteria

- Each of the five claims has its outcome recorded, with quoted output headed by its
  commit, or as "not tested" or "not verified" with the reason.
- The hand-back answers "built" and "hosted" separately, each as yes, no, "not tested"
  or "not verified" with the reason, and neither says more than the quoted output of
  its claims shows. With a yes, it gives the design a later ticket would build.
- Each branch taken is recorded as such: no image built; no route into smolvm without
  a registry; the upload declined. No upload was asked for without a candidate digest.
- Every action that left the machine is named with its authorisation and how to undo
  it, or the hand-back says that none did. No quoted output holds a credential.
- Nothing the ticket built, installed or wrote remains outside the worktree but what
  QS02's removal recipe leaves by design, or what remains is named with the
  maintainer's leave and how to remove it.
- The README's diff against the base changes QS06's Status cell and nothing else.
- Each checkpoint that ran is recorded as §14's Record asks, with AP01's deltas, and
  each that did not run is named with the reason.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit, and again after the record
  commit, as step 9 reports.

## Verification

The ticket's evidence is the quoted output of steps 5 to 8. After step 8's commit, run
from a file as one `sh` script; `set -eu` stops it at the first command that fails. No
pipeline carries a result: each command writes to a file and its exit status is checked.

```sh
set -eu
base='<the full commit id step 1 records>'
readme=.scratch/quint-studio/README.md
out=ai_tmp/qs06
git rev-parse HEAD
git merge-base --is-ancestor "$base" HEAD
git diff --name-only "$base"...HEAD >| "$out/changed.txt"
printf '%s\n' .scratch/quint-studio/QS06-guest-image.md "$readme" >| "$out/expected.txt"
cmp "$out/changed.txt" "$out/expected.txt"
git show "${base}:$readme" >| "$out/base.md"
git show "HEAD:$readme" >| "$out/head.md"
sed 's/^\(| QS06 | .* | \)todo |$/\1done |/' "$out/base.md" >| "$out/want.md"
grep '^| QS06 | .* | done |$' "$out/want.md"
cmp "$out/want.md" "$out/head.md"
just check
status=$(git status --short)
test -z "$status"
```

The first `cmp` fails unless `git diff --name-only` lists exactly the two paths in Files
touched, in Git's order. `sed` writes the base's README with the Status cell of QS06's
Index row turned from `todo` to `done` and nothing else changed; `grep` prints that row
and fails if `sed` changed none; and the second `cmp` fails unless the committed README
is exactly that file. `base=` is filled in with the commit step 1 records.

## Open points

- Whether the git wrapper should also go into the image. Here it does not: it stays in
  QS04's provisioning, and the question is the later ticket's.
- Whether digests that differ between the two builds make the answer to "built" a no.
  The hand-back records the difference and says which it gave, and the maintainer rules.
- Who builds and publishes the image, and how it moves when the base or the snapshot
  moves: the later ticket's design, if the answers are yes.

## Hand-back notes

Every quote below ran at `b65d20591f2cdc91900d7c1e14b8d1276fd1b0cb` (`quint-studio-smolmachine`, untouched worktree) unless another commit is named. Raw logs live under `ai_tmp/qs06/` and adversarial review records under `ai_tmp/review/QS06-1/` and `ai_tmp/review/QS06-3/` (and `QS06-2/` after Step 9); none is committed.

### 1. Base and branch

- **Base:** `quint-studio-smolmachine` at `b65d20591f2cdc91900d7c1e14b8d1276fd1b0cb` (`Merge pull request #64 from BiscuitBin/ticket/qs05-studio-mcp`).
- **Branch and worktree:** `ticket/qs06-guest-image` in `/Users/scutting/.supacode/repos/pachinko/QS06`. Hooks were not installed from this secondary worktree.
- **Base checks** (at `b65d20591f2cdc91900d7c1e14b8d1276fd1b0cb`, `ai_tmp/qs06/logs/step1-base.txt`; shell runner exited `0`, no exit marker inside the file):

```text
ticket/qs06-guest-image
b65d20591f2cdc91900d7c1e14b8d1276fd1b0cb
b65d20591f2cdc91900d7c1e14b8d1276fd1b0cb
b65d20591f2cdc91900d7c1e14b8d1276fd1b0cb
3306:## Rulings after the hand-back
22:## The maintainer's rulings
85:10. The guest's packages. The maintainer's answer was "Got with option 1 for now, but
```

### 2. Baseline

At `b65d20591f2cdc91900d7c1e14b8d1276fd1b0cb` on the untouched worktree, with `PATH="$HOME/.cargo/bin:$PATH"` (`tickets/CONVENTIONS.md` §2; the default shell's `cargo` resolved to `~/.pixi/bin/cargo`), `just initialize`, `just install-smolvm` (network, authorised by Step 1), and `just check` (`ai_tmp/qs06/logs/step1-initialize.txt` and `step1-baseline-check.txt`):

```text
Secondary worktree: skipping install-hooks.
Ready. Next: just check.
initialize exit 0
install-smolvm: smolvm 1.37.4 is installed and matches its stamp; nothing to do.
install-smolvm exit 0
All checks passed and the worktree is unchanged.
check exit 0
status exit 0
```

`just install-quint-studio` was not run, as Step 1 directs.

### 3. The facts and the amendments

`ai_tmp/qs06/amendments.md` (A1–A6) records the facts from `tools/quint-studio/Smolfile`, `tools/quint-studio/snapshot.txt`, `tools/quint-studio/provision.sh`, QS01, QS02, QS04, and decision 0022:

- **A1 (base and platform):** `docker.io/library/debian@sha256:ab3b3c8c5159eebfca4376430132d53c4d425f869c765ecbe47177a030da575d` (`debian:trixie-slim`, `linux/amd64` manifest digest, Debian 13.8). Rosetta preflight is `test -e /Library/Apple/usr/libexec/oah/RosettaLinux/rosetta`.
- **A2 (snapshot and epoch):** `20261125T230000Z` (`SOURCE_DATE_EPOCH=1795647600`), three APT lines (`trixie main`, `trixie-updates main`, `trixie-security main`) with `[check-valid-until=no]` over HTTP.
- **A3 (packages and origins):** 18 requested packages in `provision.sh` -> 89 newly installed packages on top of 78 base packages (167 total: 78 `image`, 85 `http://snapshot.debian.org/archive/debian/20261125T230000Z`, 4 `http://snapshot.debian.org/archive/debian-security/20261125T230000Z`). QS04's tracked hand-back quotes the totals and states equality with QS01's 89 `(Package, Version)` pairs (`.scratch/quint-studio/QS01-studio-spike.md` lines 2143–2173, sorted manifest SHA-256 `eb5edb4b41c440cd1bc44d764e210debcc0bacee5ad39abdd973111dc5452dfd`), while QS04's raw 167-line per-package origin table lives in the sibling worktree's gitignored `/Users/scutting/.supacode/repos/pachinko/QS04/ai_tmp/qs04/proof/log/198-fix3-guest-evidence.txt`.
- **A4 (pinned smolvm and state):** `smolvm 1.37.4` via `just smolvm`. State outside the worktree (authorised by ruling 5): `~/Library/Caches/pachinko/smolvm/qs06-457d556b/`, `/tmp/pachinko-smolvm-457d556b`, and `~/Library/Caches/pachinko/smolvm/qs06-457d556b.lock`. `scripts/smolvm.sh` runs smolvm with `DOCKER_CONFIG` pointed at an empty `docker-config/`, so registry pulls are anonymous by construction.
- **Step 2 reads (`ai_tmp/qs06/help/` and `ai_tmp/qs06/logs/step2-*.txt`):**
  - `smolvm 1.37.4` accepts local OCI layout and Docker-save archives via `--image ./image.tar` (flattening via its bundled `.tools/smolvm/agent-rootfs/usr/local/bin/crane`, caching content-addressed by archive SHA-256) and explicitly does not build images.
  - Host container tooling (`step2-tools.txt`): `docker` client 29.4.0, OrbStack (`orbctl`, `docker-buildx` v0.33.0, 0 Linux VMs in `orbctl list`, `docker.set_context: true`, `k8s.enable: true`, `setup.use_admin: true`, `network_proxy: auto`), Docker Desktop (`docker-buildx` v0.35.0-desktop.2); `podman`, `buildah`, `buildctl`, `nerdctl`, `skopeo`, `crane`, `oras`, `umoci`, `lima`, `colima` all absent. Because OrbStack and Docker Desktop were both `Stopped` during Step 2, `docker version` failed to connect to `unix:///Users/scutting/.docker/run/docker.sock` (`connect: no such file or directory`), and `docker buildx ls` reported connection errors for `default`, `desktop-linux`, and `orbstack`.
  - GitHub Docs & public API: `BiscuitBin/pachinko` is public under Organization `BiscuitBin` with 0 releases (`step2-check-smolvm-and-gh.txt`). The first unauthenticated org-packages probe in `step2-check-smolvm-and-gh.txt` failed in zsh (`zsh:9: read-only variable: status`); a separate unauthenticated probe (`step2-gh-and-pack.txt`) of `https://api.github.com/orgs/BiscuitBin/packages?package_type=container` returned `orgs/BiscuitBin/packages HTTP 401` (`"message": "Requires authentication"`) and stopped fail-closed per `tickets/CONVENTIONS.md` §11, leaving existing org container packages unknown. GitHub Docs topics read: *Working with the Container registry* (GHCR public package pulls and `@sha256:` digest references), *Configuring a package's access control and visibility* (org packages default to private; linking to a public repo does not make a package public), and *Managing releases in a repository* / REST API *Release assets* (2 GiB asset limit, immutable `sha256:` asset digest).

### 4. Ruling and authorisations

Recorded in `ai_tmp/qs06/ruling.md` on 2026-12-05 at `b65d20591f2cdc91900d7c1e14b8d1276fd1b0cb`:

1. **Step 4 — Plan and builder authorisation** (after Checkpoint 1 and Checkpoint 3):
   - Approved `ai_tmp/qs06/plan.md` and authorised OrbStack startup/writes per `ai_tmp/qs06/builder-request.md` (with pre-existing OrbStack directories remaining after `orbctl stop`).
   - Approved comparing Claim 1 against QS04's local sibling-worktree log `198-fix3-guest-evidence.txt` for exact 167-tuple `(Package, Version, Architecture, Origin)` equality **and** against tracked QS04+QS01.
2. **Step 7 — Hosting upload and Open point ("built"):**
   - The Step 7 `ask_question` offered either preparing a Step 7 upload request (with Checkpoint 4 before asking for upload leave) or skipping upload. The maintainer chose **Skip upload** (keep everything local; Claim 4 stays documentation-only, Claim 5 is `"not verified"`, and no upload, visibility, workflow, or deletion checkpoint ran).
   - **Ruled "built" = yes** despite Claim 3's 1-file `var/cache/ldconfig/aux-cache` diff, recording the diff honestly and noting `rm -f /var/cache/ldconfig/aux-cache` in the later ticket's design.

### 5. The answers, built and hosted

- **Built: yes** (by the maintainer's Step 7 ruling, with Claim 3's 1-file diff and the `verify-oci.py` allowlist exit-1 departure recorded).
  - **Evidence:** Both BuildKit builds exited `0`, and all cryptographic manifest, config, layer, and base `diff_id` checks passed (`step5-verify-oci.txt`), but `verify-oci.py` exited `1` on both builds because its initial allowlist omitted `var/cache/debconf/` (flagging only the 4 standard Debian debconf files `var/cache/debconf/{config,templates}.dat{,-old}`). Because the approved plan required a zero exit from `verify-oci.py` and no formal waiver of that verifier gate was taken, the subsequent Step 6 boot, Claim 3 diff, and Step 7 upload-preparation offer are recorded as observations from the two BuildKit exports rather than an upload-gated candidate pass (Departure 4). Package and source evidence matches: exact 167-tuple `(Package, Version, Architecture, Origin)` match from Build 1's log against QS04 log 198, exact 89-package SHA-256 match against QS01 lines 2143–2173, `pachinko-snapshot.list` as the sole APT source, and archive `dpkg_status_count: 167` corroborated by a 3-column 167-package match from the booted guest's `dpkg-query` in Step 6 (the planned base-config field comparison and archive-side `dpkg/status` tuple diff were not run). Claim 2 observed a local boot of Build 1's archive (pinned `smolvm 1.37.4` booted `qs06-local` with cryptographic binding `local:5c4018da...` matching `build1/image.tar`'s SHA-256, reported `x86_64`, held only `pachinko-snapshot.list`, and listed all 167 packages at the recorded versions with no package install run). Claim 3 did **not** give identical digests across two builds, with **1 changed path** detected by `verify-oci.py`'s tar-field comparison out of 4,127 in layer 1: `var/cache/ldconfig/aux-cache` (9,326 bytes), and `config` differing only in `rootfs`; tar entry order and unexamined extended metadata were not compared (full bit-for-bit reproducibility after removing `aux-cache` requires a rerun in the follow-up ticket).
  - **Design a later ticket would build:**
    1. Commit a minimal guest `Dockerfile` (empty context, no `COPY`/`ADD`, no Studio AppImage, no git wrapper) built from pinned `docker.io/library/debian@sha256:ab3b3c8c5159eebfca4376430132d53c4d425f869c765ecbe47177a030da575d`, installing QS04's 18 packages from `tools/quint-studio/snapshot.txt` (`20261125T230000Z`) via the `--download-only` -> pre-unpack manifest verification -> `--no-download` pattern, and adding `rm -f /var/cache/ldconfig/aux-cache` (the sole non-deterministic file found by Claim 3) before cleaning `/var/lib/apt/lists/*`, `/var/cache/apt/archives/*.deb`, and `/var/log/{apt/*,dpkg.log}`.
    2. Build with BuildKit (`--platform linux/amd64 --no-cache --pull --provenance=false --sbom=false --build-arg SOURCE_DATE_EPOCH=<snapshot-epoch>` and `rewrite-timestamp=true`), fix `verify-oci.py` to allow `var/cache/debconf/` and verify the full 167-package archive inventory cleanly (exit `0`), and confirm bit-for-bit reproducibility across two cache-isolated builds once `aux-cache` is removed.
    3. Update `tools/quint-studio/Smolfile` (replacing `image = "docker.io/library/debian@sha256:..."` with the hosted image's `@sha256:<digest>`), update `scripts/studio.sh`'s `approved` Smolfile JSON, and update `tools/quint-studio/provision.sh` to skip the `sources`/`install`/`record` steps (keeping the git wrapper, `safe.directory`, AppImage extraction, and completion record).
- **Hosted: not verified** (Step 7 upload was declined by the maintainer; no push, release, or visibility change was run on GitHub).
  - **By documentation reading only (Claim 4, not run):** Per GitHub Docs (*Working with the Container registry* and *Configuring a package's access control and visibility*), GitHub Container Registry (`ghcr.io/biscuitbin/pachinko-quint-studio-guest@sha256:<digest>`) is the only GitHub form that `tools/quint-studio/Smolfile` can name directly by digest with no new installer script. Public GHCR container packages are free and support anonymous pulls (matching `scripts/smolvm.sh`'s empty `DOCKER_CONFIG`), but a newly pushed org package defaults to private and requires explicit Public visibility (linking to a public repository does not make it public, and changing visibility may require an organisation owner or package admin on `BiscuitBin`). Per GitHub Docs (*Managing releases in a repository* / REST API *Release assets*), a GitHub Release asset (`.oci.tar.gz`, 2 GiB limit, immutable API `sha256:` digest) **cannot** be named directly as an `https://` URL in `Smolfile`; it would require a download-and-verify installer script writing a local archive path into `.tools/`. Neither form is claimed to work end-to-end without running Claim 5.

### 6. Claims

All outputs below ran at `b65d20591f2cdc91900d7c1e14b8d1276fd1b0cb` (untouched worktree).

| # | Claim | Outcome | Evidence |
| --- | --- | --- | --- |
| 1 | Built | **Built with `verify-oci.py` exit-1 departure (not upload-gated)** | Both BuildKit builds exited `0` (`ai_tmp/qs06/logs/step5-driver.txt`). Build 1 produced `linux/amd64` manifest digest `sha256:4f1890929d378d90302e47a88867d8ce67c794ad72ab4b9692a05628384bda84` (archive SHA-256 `5c4018da8754768f8bee3046646e180bad5719b2fd91f79322dec58eb8fa3619`, base `diff_id` `sha256:54ae9782e24f4abba5eebc5cc388f983b590abb011b69f20e0e592240bb7a698`). All cryptographic manifest/config/layer/`diff_id` checks passed, APT sources hold only `/etc/apt/sources.list.d/pachinko-snapshot.list` naming `20261125T230000Z` (whiteout `.wh.debian.sources`), and `verify-oci.py` confirmed archive `dpkg_status_count: 167`, but `verify-oci.py` exited `1` on both builds because its initial allowlist omitted `var/cache/debconf/` (flagging only the 4 standard Debian debconf files `var/cache/debconf/{config,templates}.dat{,-old}`). Build 1 was treated as the candidate without a passing `verify-oci.py` rerun, so no later ticket should treat it as an upload-gated pass without fixing `verify-oci.py` and rerunning. The exact 167-tuple `(Package, Version, Architecture, Origin)` match against QS04 local log 198 (`78 image`, `85 debian/20261125T230000Z`, `4 debian-security/20261125T230000Z`; `only_b1=0, only_qs04=0`) and 89-package SHA-256 match (`eb5edb4b...`) against QS01 lines 2143–2173 came from Build 1's build log (`step5-claim1-packages.txt`), and the 3-column 167-package match was independently confirmed from the booted guest's `dpkg-query` in Step 6. |
| 2 | Booted | **Observed locally (with Departure 4 on candidate gate)** | Rosetta preflight exited `0`. `just smolvm machine create --name qs06-local --image ./ai_tmp/qs06/build1/image.tar --rosetta --cpus 4 --mem 8192 --net --block-private --deny-cidr 127.0.0.0/8 --deny-cidr ::/0` exited `0` (`step6-boot.txt`, which recorded section headers and outputs rather than `set -x` command echoes). `machine ls --json` bound the machine to `"image": "local:5c4018da8754768f8bee3046646e180bad5719b2fd91f79322dec58eb8fa3619"`, matching Build 1's single-manifest OCI archive SHA-256 (cached under `Library/Caches/smolvm-image-archives/5c4018da...`), while printing `"block_private": []` despite `--block-private --deny-cidr ...` being passed. `machine start` exited `0`; guest `uname -m` printed `x86_64` (exit `0`); guest sources check confirmed `/etc/apt/sources.list` absent and `/etc/apt/sources.list.d/` holding only `pachinko-snapshot.list` (exit `0`); guest `dpkg-query` wrote to `step6-guest-packages.raw` (exit `0`), sorted and `cmp`'d against Build 1's 167 packages (`cmp` exit `0`) with no install run. Machine stopped and deleted; `machine ls --json` returned `[]` (exit `0`). |
| 3 | Reproducible | **Differs (1 file of 4,127; qualified isolation)** | Two separate builders (`qs06-r1ec90383-b1` and `qs06-r1ec90383-b2`, each with `buildx du` = `Total: 0B`, `build1/` and `build2/` empty beforehand; note `buildx-config-1/` held pre-staging CLI metadata and `verify_builder_gone` returned early on lowercase `no such object` so Build 1's `_state` volume absence was verified after Build 2 rather than before Build 2 started) gave different `linux/amd64` manifest digests: Build 1 `sha256:4f1890929d378d90302e47a88867d8ce67c794ad72ab4b9692a05628384bda84` vs Build 2 `sha256:b0a1af00053e9844f43efd4c1319163054f55fe70f25a427c14bce1180e96284` (`step5-verify-oci.txt`). `verify-oci.py` diff showed `config` differed only in `rootfs`, layer 0 identical (`sha256:40748add...`), `only_in_b1=0`, `only_in_b2=0`, and `changed=1`: `var/cache/ldconfig/aux-cache` (9,326 bytes, `de9f8d69d910990e15a318d1292012079c2992808265be6c10575ce350f6a781` vs `21ba0ead2780130f1f5835489d61efc2016e005554681b3f1e384df8c095da72`). Every other member checked by `verify-oci.py`'s tar-field comparison was identical; full bit-for-bit reproducibility after removing `aux-cache` requires a rerun in the follow-up ticket. |
| 4 | Form | **Read only (not run)** | By GitHub Docs (*Working with the Container registry*, *Configuring a package's access control and visibility*, *Managing releases in a repository* / REST API *Release assets*) and `smolvm 1.37.4` help: GHCR public container package (`ghcr.io/biscuitbin/<name>@sha256:<digest>`) can be named directly in `Smolfile` and pulled anonymously; GitHub Release asset (`.oci.tar.gz`, 2 GiB limit) cannot be named as an `https://` URL in `Smolfile` and requires an installer script. Live org package listing returned `orgs/BiscuitBin/packages HTTP 401` (`Requires authentication`, `step2-gh-and-pack.txt`) and stopped fail-closed. |
| 5 | Hosted | **Not verified** | Maintainer chose `Skip upload` at Step 7; no image was pushed or uploaded to GitHub. |

#### Selected quoted output (at `b65d20591f2cdc91900d7c1e14b8d1276fd1b0cb`)

Step 2 unauthenticated org-packages probe (`ai_tmp/qs06/logs/step2-gh-and-pack.txt`; note `curl`'s shell exit status was not separately logged before the script continued to `smolvm pack create --help`):

```text
orgs/BiscuitBin/packages HTTP 401
{
  "message": "Requires authentication",
  "documentation_url": "https://docs.github.com/rest",
  "status": "401"
}
```

Step 5 cache isolation and build exits (`ai_tmp/qs06/logs/step5-driver.txt`; tabs in the `buildx du` summary lines normalized to spaces to satisfy markdownlint `MD010`):

```text
build1 dir empty check: []
buildx-config-1 dir empty check: [.lock
activity
current
defaults
instances]
...
buildx du before build 1:
ID        RECLAIMABLE   SIZE      LAST ACCESSED
Reclaimable:    0B
Total:          0B
build 1 exit: 0
...
build2 dir empty check: []
buildx-config-2 dir empty check: []
...
buildx du before build 2:
ID        RECLAIMABLE   SIZE      LAST ACCESSED
Reclaimable:    0B
Total:          0B
build 2 exit: 0
...
build1_exit=0
build2_exit=0
```

Step 5 both `linux/amd64` manifest JSONs, base `diff_id`, `verify-oci.py` exit-1 findings, Claim 3 diff, and Claim 1 package comparison (`ai_tmp/qs06/logs/step5-verify-oci.txt`, `ai_tmp/qs06/logs/step5-claim1-packages.txt`):

```text
=== Verify Build 1 OCI archive ===
archive: ai_tmp/qs06/build1/image.tar
archive_sha256: sha256:5c4018da8754768f8bee3046646e180bad5719b2fd91f79322dec58eb8fa3619
manifest_digest: sha256:4f1890929d378d90302e47a88867d8ce67c794ad72ab4b9692a05628384bda84
platform: linux/amd64
diff_ids: ['sha256:54ae9782e24f4abba5eebc5cc388f983b590abb011b69f20e0e592240bb7a698', 'sha256:308e3e9e735aa58ea9144d7c2712a2ac22ebdba5d4f008fb762d26e4daed8816']
added_layer_member_count: 4127
dpkg_status_count: 167
sources_files: ['etc/apt/sources.list.d', 'etc/apt/sources.list.d/.wh.debian.sources', 'etc/apt/sources.list.d/pachinko-snapshot.list']
unexplained_paths: ['var/cache/debconf/config.dat', 'var/cache/debconf/config.dat-old', 'var/cache/debconf/templates.dat', 'var/cache/debconf/templates.dat-old']
--- manifest JSON ---
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.manifest.v1+json",
  "config": {
    "mediaType": "application/vnd.oci.image.config.v1+json",
    "digest": "sha256:6b383a08a366e066642fa42825a1b154646b9241f83b58c73f61e60f95164c0d",
    "size": 5524
  },
  "layers": [
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:40748add9f4f6f944f334cbfc286590d6e93f60fb06f6ee7ffa1b894080ad861",
      "size": 29842182
    },
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:ee13e484b7af6ab7ba9578b4ef77921569637921b8737181bfe75d534d129e71",
      "size": 112434966,
      "annotations": {
        "buildkit/rewritten-timestamp": "1795647600"
      }
    }
  ]
}
FAIL: unexplained paths in added layer: ['var/cache/debconf/config.dat', 'var/cache/debconf/config.dat-old', 'var/cache/debconf/templates.dat', 'var/cache/debconf/templates.dat-old']

=== Verify Build 2 OCI archive ===
archive: ai_tmp/qs06/build2/image.tar
archive_sha256: sha256:b403a40a3f027f7d49fe85e0d07a8d3b2b713b1493caf2c994f81cdbdd186005
manifest_digest: sha256:b0a1af00053e9844f43efd4c1319163054f55fe70f25a427c14bce1180e96284
platform: linux/amd64
diff_ids: ['sha256:54ae9782e24f4abba5eebc5cc388f983b590abb011b69f20e0e592240bb7a698', 'sha256:4fa00a3f7a748b1a1278f281e93af06b2ad1d22bcde94345d3f5c8e329b40452']
added_layer_member_count: 4127
dpkg_status_count: 167
sources_files: ['etc/apt/sources.list.d', 'etc/apt/sources.list.d/.wh.debian.sources', 'etc/apt/sources.list.d/pachinko-snapshot.list']
unexplained_paths: ['var/cache/debconf/config.dat', 'var/cache/debconf/config.dat-old', 'var/cache/debconf/templates.dat', 'var/cache/debconf/templates.dat-old']
--- manifest JSON ---
{
  "schemaVersion": 2,
  "mediaType": "application/vnd.oci.image.manifest.v1+json",
  "config": {
    "mediaType": "application/vnd.oci.image.config.v1+json",
    "digest": "sha256:f222483b9d543dfc2caba3af2a9d5c45a500b53e15e8517333061ee5a82acbd2",
    "size": 5524
  },
  "layers": [
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:40748add9f4f6f944f334cbfc286590d6e93f60fb06f6ee7ffa1b894080ad861",
      "size": 29842182
    },
    {
      "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
      "digest": "sha256:79fdcfb8b7eb51a1075d8069a5f1334cc298e30dc4dc00d90ea3cd6d1c166764",
      "size": 112434986,
      "annotations": {
        "buildkit/rewritten-timestamp": "1795647600"
      }
    }
  ]
}
FAIL: unexplained paths in added layer: ['var/cache/debconf/config.dat', 'var/cache/debconf/config.dat-old', 'var/cache/debconf/templates.dat', 'var/cache/debconf/templates.dat-old']

=== Compare Build 1 vs Build 2 (Claim 3) ===
build1 manifest digest: sha256:4f1890929d378d90302e47a88867d8ce67c794ad72ab4b9692a05628384bda84
build2 manifest digest: sha256:b0a1af00053e9844f43efd4c1319163054f55fe70f25a427c14bce1180e96284
DIFFER: manifest digests differ
config1 digest: sha256:6b383a08a366e066642fa42825a1b154646b9241f83b58c73f61e60f95164c0d  config2 digest: sha256:f222483b9d543dfc2caba3af2a9d5c45a500b53e15e8517333061ee5a82acbd2
  config key differs: rootfs
layer[0]: b1=sha256:40748add9f4f6f944f334cbfc286590d6e93f60fb06f6ee7ffa1b894080ad861 b2=sha256:40748add9f4f6f944f334cbfc286590d6e93f60fb06f6ee7ffa1b894080ad861 equal=True
layer[1]: b1=sha256:ee13e484b7af6ab7ba9578b4ef77921569637921b8737181bfe75d534d129e71 b2=sha256:79fdcfb8b7eb51a1075d8069a5f1334cc298e30dc4dc00d90ea3cd6d1c166764 equal=False
  layer[1] tar diff: only_in_b1=0, only_in_b2=0, changed=1
    ~changed: var/cache/ldconfig/aux-cache
      b1=(b'0', 384, 0, 0, 9326, 1795647600, '', 'de9f8d69d910990e15a318d1292012079c2992808265be6c10575ce350f6a781')
      b2=(b'0', 384, 0, 0, 9326, 1795647600, '', '21ba0ead2780130f1f5835489d61efc2016e005554681b3f1e384df8c095da72')

Build 1 package record lines: 167
  origin http://snapshot.debian.org/archive/debian-security/20261125T230000Z: 4
  origin http://snapshot.debian.org/archive/debian/20261125T230000Z: 85
  origin image: 78
QS04 log 198 package record lines: 167
Exact 167-tuple match vs QS04 log 198: True (only_b1=0, only_qs04=0)
89 new (Package, Version) count: 89, sha256: eb5edb4b41c440cd1bc44d764e210debcc0bacee5ad39abdd973111dc5452dfd
Matches QS01/QS04 manifest sha256: True
```

Step 6 local boot (`ai_tmp/qs06/logs/step6-boot.txt`). Reconstructed list of commands run on host and guest from the Step 6 shell invocation (note: `step6-boot.txt` recorded section headers and command outputs rather than `set -x` command echoes):

- Host: `test -e /Library/Apple/usr/libexec/oah/RosettaLinux/rosetta`
- Host: `just smolvm machine create --name qs06-local --image ./ai_tmp/qs06/build1/image.tar --rosetta --cpus 4 --mem 8192 --net --block-private --deny-cidr 127.0.0.0/8 --deny-cidr ::/0`
- Host: `just smolvm machine ls --json` (before start, running, and after delete) and `find "$HOME/Library/Caches/pachinko/smolvm/qs06-457d556b" -maxdepth 4 -ls`
- Host: `just smolvm machine start --name qs06-local`
- Guest: `just smolvm machine exec --name qs06-local -- uname -m`
- Guest: `just smolvm machine exec --name qs06-local -- /bin/sh -eu -c 'test ! -e /etc/apt/sources.list; entries=$(ls -A /etc/apt/sources.list.d); printf "sources.list.d entries: %s\n" "$entries"; test "$entries" = "pachinko-snapshot.list"; cat /etc/apt/sources.list.d/pachinko-snapshot.list'`
- Guest: `just smolvm machine exec --name qs06-local -- dpkg-query -W -f '${Package} ${Version} ${Architecture}\n' >| ai_tmp/qs06/logs/step6-guest-packages.raw` (with `dpkg-query exit 0`), then `LC_ALL=C sort` into `step6-guest-packages.sorted` and `cmp` against Build 1's 3-column sorted package list
- Host: `just smolvm machine stop --name qs06-local` and `just smolvm machine delete --name qs06-local` (confirming `y`)

Observed output (`ai_tmp/qs06/logs/step6-boot.txt`, excerpted with `...` where non-adjacent sections are omitted; note `"block_private": []` appeared in `machine ls --json` despite `--block-private --deny-cidr ...` being passed):

```text
rosetta preflight exit 0
...
Created machine: qs06-local
...
machine create exit 0
...
    "block_private": [],
...
    "image": "local:5c4018da8754768f8bee3046646e180bad5719b2fd91f79322dec58eb8fa3619",
...
Machine 'qs06-local' running (PID: 48231)
machine start exit 0
...
x86_64
uname exit 0
...
sources.list.d entries: pachinko-snapshot.list
deb [check-valid-until=no] http://snapshot.debian.org/archive/debian/20261125T230000Z/ trixie main
deb [check-valid-until=no] http://snapshot.debian.org/archive/debian/20261125T230000Z/ trixie-updates main
deb [check-valid-until=no] http://snapshot.debian.org/archive/debian-security/20261125T230000Z/ trixie-security main
sources check exit 0
...
dpkg-query exit 0
     167 ai_tmp/qs06/logs/step6-guest-packages.sorted
cmp guest vs build1 packages exit 0
...
Stopped machine: qs06-local
machine stop exit 0
...
Delete machine 'qs06-local'? [y/N] Deleted machine: qs06-local
machine delete exit 0
...
[]
machine ls exit 0
```

### 7. What was built or written outside the worktree, and its removal

- **Removed inside `ai_tmp/qs06/`** (at `b65d20591f2cdc91900d7c1e14b8d1276fd1b0cb`, `ai_tmp/qs06/logs/step8-cleanup.txt`, exit 0): `ai_tmp/qs06/build1/image.tar` and `ai_tmp/qs06/build2/image.tar` deleted (`test ! -e` exit 0 for both).
- **Removed smolvm state (ruling 5)** (at `b65d20591f2cdc91900d7c1e14b8d1276fd1b0cb`, `ai_tmp/qs06/logs/step8-cleanup.txt`, exit 0):

```text
smolvm launcher: removed the state link /tmp/pachinko-smolvm-457d556b
smolvm launcher: removed the state directory /Users/scutting/Library/Caches/pachinko/smolvm/qs06-457d556b
smolvm launcher: kept the lock entry /Users/scutting/Library/Caches/pachinko/smolvm/qs06-457d556b.lock
smolvm-purge exit 0
state link ! -L exit 0
state link ! -e exit 0
state dir ! -e exit 0
state lock still present (by design) exit 0
```

  Left by QS02's design: `~/Library/Caches/pachinko/smolvm/qs06-457d556b.lock`, the parents `~/Library/Caches/pachinko/` and `~/Library/Caches/pachinko/smolvm/`, and the in-worktree `.tools/smolvm-state-id`.

- **Removed OrbStack builder resources** (`step5-driver.txt`, `step5-verify-oci.txt`; note that `cleanup_all (exit=0)` in `step5-driver.txt` logged the script's entry exit status rather than cleanup's own exit code, and `verify_builder_gone` returned early on lowercase `no such object` before checking volumes, so final `_state` volume absence was verified afterward in `step5-verify-oci.txt`):
  - Containers `buildx_buildkit_qs06-r1ec90383-b10` and `b20` absent (`error: no such object: ...`).
  - Named volumes `buildx_buildkit_qs06-r1ec90383-b10_state` and `b20_state` absent (`no such volume`, verified after Build 2 in `step5-verify-oci.txt`).
  - Pre-staged `moby/buildkit@sha256:baf6138eb8c37644800c7c913fba051e840ebb9ba13eaf92d92ef9a1712d0b4c` untagged and deleted (`No such image`).
  - Active Docker context remained `desktop-linux`, and `/var/run/docker.sock` remained `/Users/scutting/.orbstack/run/docker.sock`. OrbStack was already `Running` before Step 5 (`orbstack_started_by_qs06=0`), so QS06 left it running as found.
- **What remains outside the worktree (with leave, by design, or with verification limits):**
  - Pre-existing OrbStack directories (`~/Library/Group Containers/HUAQ24HBR6.dev.orbstack/`, `~/.orbstack/`, `~/Library/{Preferences,Caches,HTTPStorages,WebKit}/dev.kdrag0n.MacVirt*`), authorised to remain by the maintainer at Step 4. To reset all OrbStack Linux/Docker data: `orbctl reset`; to uninstall completely: quit OrbStack and remove `/Applications/OrbStack.app` plus those directories.
  - Verification limits on host state: `~/.docker/buildx`'s directory mtime changed from `13:10` to `13:40` during Step 5 and was **not** reconciled; `~/.kube/config` (disclosed for `k8s.enable: true`) was **not** diffed before/after; `~/.docker/config.json` was checked only by `ls -la` size (`407` bytes) and mtime (`Dec 4 22:59`), not by content diff.
  - Pre-existing shared user caches used by Step 1's authorised `just initialize` (`~/.cargo/`, `~/.rustup/`, `~/Library/Caches/rattler/` or `~/.cache/rattler/`, `~/.npm/`), for which separate retention leave was **not** separately asked; they can be cleared with `cargo cache` / `npm cache clean --force` / `pixi clean cache` if ever desired.

### 8. What left the machine

**No remote write, upload, visibility change, tag, release, workflow, push, or pull request left the machine.** Observed QS06 read-only / public fetches:

- Step 1 (authorised): `just initialize` and `just install-smolvm`.
- Step 2 (authorised): public GitHub Docs searches and unauthenticated `api.github.com` reads.
- Step 3 / Checkpoint 1, Step 4 / Checkpoint 3, and Step 9 / Checkpoint 2 (authorised by `tickets/CONVENTIONS.md` §14): Codex Sol (`gpt-6.2-sol`) review calls.
- Step 5 (authorised by Step 4 & Step 5): anonymous Docker Hub pulls of `moby/buildkit@sha256:baf6138eb8c37644800c7c913fba051e840ebb9ba13eaf92d92ef9a1712d0b4c` and `docker.io/library/debian@sha256:ab3b3c8c5159eebfca4376430132d53c4d425f869c765ecbe47177a030da575d`, and HTTP fetches from `snapshot.debian.org` timestamp `20261125T230000Z`.
- **Unmeasured traffic (not captured by QS06 logs):** OrbStack's own background traffic (`api-updates.orbstack.dev`, `api-license.orbstack.dev`, `o120089.ingest.us.sentry.io` if enabled, `network_proxy: auto`, or any daemon registry mirror) and unblocked APT HTTP redirects during Step 5 (disclosed as residual risks in `ai_tmp/qs06/builder-request.md` and `ai_tmp/qs06/plan.md`).
- **Credentials:** No credential appears in any quoted output or tracked file. Note that `ai_tmp/qs06/docker-config/` (gitignored scratch) contains a `.token_seed` file written by Docker CLI metadata, checked by metadata only.

### 9. Checkpoint records

All checkpoints ran with **Codex Sol** (`codex exec -m gpt-6.2-sol -s read-only`, AP01's command form, overriding `gpt-6-astra` per the 2026-11-25 delta; fallback subagent was not used), with conformance and breakage lenses in parallel and separate fresh subagents for triage and apply. All Checkpoint 1 and Checkpoint 3 evidence and reruns were at commit `b65d20591f2cdc91900d7c1e14b8d1276fd1b0cb`.

- **Checkpoint 1 (Step 3, over `ai_tmp/qs06/plan.md` and `ai_tmp/qs06/amendments.md`, at `b65d20591f2cdc91900d7c1e14b8d1276fd1b0cb`):**
  - **Round 1** (`ai_tmp/review/QS06-1/verdicts.md`): 21 findings (C1–C9, B1–B12) -> 12 distinct issues: 20 valid, 1 **valid in part** (`B9`, shared caches from Step 1's authorised `just initialize`), 0 invalid (8 high: C1/B1, C2/B2, C3/B7, B3, B5, C6/B8, C7/B10, B12). Applied to `plan.md` and `amendments.md` (including verified read-only `cliPluginsExtraDirs` fix for B5).
  - **Round 2** (`ai_tmp/review/QS06-1/verdicts-2.md`): 23 findings (C2-1..C2-9, B2-1..B2-14), all valid. Applied to `plan.md`, `amendments.md`, and `builder-request.md` (pre-unpack `--download-only` + `.deb` manifest SHA-256 check, removed `AllowRedirect=false` for `snapshot.debian.org`'s `/file/<hash>` redirects, verified read-only `PATH="/usr/bin:/bin"` Keychain exclusion, `TMPDIR` inside `ai_tmp/qs06/tmp`, unified `verify-oci.py`, QS04 log 198 ruling option). Handed back: none.
- **Checkpoint 3 (Step 4, over `ai_tmp/qs06/builder-request.md` before asking for OrbStack leave, at `b65d20591f2cdc91900d7c1e14b8d1276fd1b0cb`):**
  - **Round 1** (`ai_tmp/review/QS06-3/verdicts.md`): 19 findings (C1–C8, B1–B11) -> 12 root causes, all valid (8 high: C1, C3, C4, C6, B1, B2, B3, B4). Applied to `builder-request.md` and `plan.md` (`env -i` isolation, `orbctl config show` / `orbctl list` disclosures, `dev.kdrag0n.MacVirt` app state, run-level cleanup trap, digest-ref `docker rmi`, `orbctl reset`).
  - **Round 2** (`ai_tmp/review/QS06-3/verdicts-2.md`): 17 findings (C2-1..C2-8, B2-1..B2-9): 16 valid, 1 **valid in part** (`B2-2`, unique `run_id` avoids collisions while single-operator exclusivity during Step 5 remains a stated residual). Applied durable `run-record.txt`, `test ! -L` on all scratch dirs, `env -i` + `set -eu` on orphan commands, `~/.kube/config` and `o120089.ingest.us.sentry.io` disclosures, and surfaced shared-daemon/APT-redirect residuals to the maintainer. Handed back: none.
- **Checkpoint 2 (Step 9, over these hand-back notes with Verification output):**
  - **Round 1** (`ai_tmp/review/QS06-2/verdicts.md`, over commit `e64da36e4dcd280523aea22dc99c1109d64e562f` plus uncommitted Verification quote): 21 findings (C1–C10, B1–B11) -> 14 merged issues, all valid (1 high: C1/B1 on `verify-oci.py` exit-1 departure; 8 medium: C2, C3/B4, C4/B2, C5/B3, C6/B5, C7/B10, C8, C9/B6; 5 low: C10, B7, B8, B9, B11). Applied to `.scratch/quint-studio/QS06-guest-image.md` (and Step 7 rulings appended to `ai_tmp/qs06/ruling.md`). Handed back: none.
  - **Round 2** (`ai_tmp/review/QS06-2/verdicts-2.md`, final round over `ai_tmp/review/QS06-2/fix-r1.diff`): 17 findings (C2-1..C2-9, B2-1..B2-8) -> 10 merged issues, all valid (1 high: C2-1/B2-1 framing Step 6 boot and Claim 3 diff as observations from the two BuildKit exports given `verify-oci.py` exit 1; 7 medium: C2-2/B2-6, C2-3/B2-2, C2-4/B2-4, C2-5/B2-7, C2-6/B2-5, C2-7, C2-8/B2-8, B2-3; 1 low: C2-9). Wording and precision fixes applied to `.scratch/quint-studio/QS06-guest-image.md`; remaining unrerun/unreconciled items carried into `### 12. Open points` per `tickets/CONVENTIONS.md` §14 ("Two rounds at most"). Handed back: none.
- **Checkpoints not run:** No Step 7 upload, visibility, workflow, or deletion checkpoint ran because the Step 7 `ask_question` offered to *prepare* an upload request (with Checkpoint 4 before asking for upload leave) vs skipping upload, and the maintainer chose `Skip upload`; no push/PR checkpoint yet (ticket stops before push/PR).

### 10. Departures

1. **`buildx-config-1` metadata in Step 5:** `step5-build.sh` ran `buildx imagetools inspect` (for pre-staging `moby/buildkit` and `debian` metadata) using `buildx-config-1` before Build 1, so `buildx-config-1/` held buildx CLI metadata files (`.lock`, `activity`, `current`, `defaults`, `instances`) while `build1/` was empty and `buildx du` before Build 1 was `Total: 0B`. Build 2 used a completely empty `buildx-config-2/` (`[]`) and `build2/` (`[]`) with `buildx du` = `Total: 0B`.
2. **Lowercase `no such object` in `verify_builder_gone` and `cleanup_all` exit logging:** OrbStack's Docker 29.4 returned lowercase `error: no such object: buildx_buildkit_...` rather than `No such`, causing `verify_builder_gone` to return early and print its `FAIL:` line before checking the `_state` volumes both *before* and *after* each build (continuing because `run_one_build` ran in an `||` list); consequently both `_state` volumes were verified absent only after Build 2 (in `step5-verify-oci.txt`) rather than before each bootstrap. In addition, `cleanup_all (exit=0)` in `step5-driver.txt` logged the script's entry exit status rather than cleanup's own exit code.
3. **OrbStack already running at Step 5:** `orbctl status` was `Running` when Step 5 began (it had been `Stopped` during Step 2), so `ORBSTACK_STARTED_BY_QS06=0` and QS06 did not stop OrbStack afterwards.
4. **4 `var/cache/debconf/` files in `verify-oci.py` (exit 1 on both builds):** `audit_added_layer`'s initial allowlist omitted `var/cache/debconf/`, so `verify-oci.py` flagged `var/cache/debconf/{config,templates}.dat{,-old}` (standard Debian debconf databases updated by package installs) and exited `1` on both Build 1 and Build 2 after passing all cryptographic manifest/config/layer/`diff_id` checks. Build 1 was treated as the candidate without a passing `verify-oci.py` rerun, so no later ticket should treat it as an upload-gated pass without fixing `verify-oci.py` and rerunning.

### 11. Verification

`ai_tmp/qs06/verify.sh` (verbatim from `## Verification`, with `base='b65d20591f2cdc91900d7c1e14b8d1276fd1b0cb'`) ran on commit `e64da36e4dcd280523aea22dc99c1109d64e562f` (`ai_tmp/qs06/logs/step9-verify.txt`):

```text
e64da36e4dcd280523aea22dc99c1109d64e562f
| QS06 | Finding out: can the guest image be built and hosted on GitHub | `QS06-guest-image.md` | QS05 | done |
...
==> just check-clean
bg-project-check clean "$1"
The worktree matches the check baseline.

All checks passed and the worktree is unchanged.
```

The shell runner reported exit `0` (`task-234`, outside `step9-verify.txt`, which ends at `All checks passed and the worktree is unchanged.`). Both `cmp` checks passed (`git diff --name-only` listed exactly `.scratch/quint-studio/QS06-guest-image.md` and `.scratch/quint-studio/README.md`; the README diff changed only QS06's Status cell from `todo` to `done`), `just check` passed, and `git status --short` was empty.

### 12. Open points

- **Reproducibility fix (`var/cache/ldconfig/aux-cache`) and `verify-oci.py` rerun:** Removing `/var/cache/ldconfig/aux-cache` in the guest Dockerfile, adding `var/cache/debconf/` to `verify-oci.py`'s allowlist, adding the planned base-config field comparison (`Env`, `Cmd`, `Entrypoint`, `User`, `WorkingDir`) and archive-side `dpkg/status` tuple diff, and confirming two cache-isolated builds produce identical digests belong to the follow-up ticket. No post-Checkpoint-2 build/boot rerun was executed here because Step 8 had already purged the built archives and smolvm state; `just check` and `git diff --name-only HEAD~1 HEAD` run on the record commit below.
- **Unreconciled host state from Step 5 / Step 1:** `~/.docker/buildx`'s mtime change (`13:10` -> `13:40`), un-diffed `~/.kube/config` and `/usr/local/bin/` links, and explicit retention leave for Step 1's shared caches (`~/.cargo/`, `~/.rustup/`, rattler cache, `~/.npm/`) remain open from Checkpoint 2.
- **APT HTTP redirect boundary during builds:** `snapshot.debian.org` uses same-host `/file/<hash>` redirects, so APT HTTP redirects remain enabled (matching QS04's `provision.sh`). A later CI workflow can add an egress allowlist if stricter network enforcement is wanted.
- **Git wrapper and GHCR publishing policy:** Whether `tools/quint-studio/git-wrapper.sh` stays in provisioning or moves into the image, how GHCR package visibility is configured under `BiscuitBin`, and how the image pin moves when the base or snapshot moves belong to the follow-up ticket.
- **Live GHCR / Release hosting test (Claim 5):** Remains `"not verified"` until a follow-up ticket authorises publishing to `ghcr.io/biscuitbin/...` and verifies an anonymous `just smolvm` pull into fresh state.
