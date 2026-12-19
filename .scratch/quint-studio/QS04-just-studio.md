---
id: QS04
title: "just studio: Quint Studio running in the project's machine"
status: done
depends_on: [QS02, QS03]
parallel_with: []
branch: ticket/qs04-just-studio
estimated_size: L
---

# QS04: `just studio`: Quint Studio running in the project's machine

## Context

After QS02, `just smolvm` runs a smolvm install this repository pins and checks, with its
machine state where decision 0022, `docs/decisions/0022-quint-studio-machine.md`, says:
outside the worktree. After QS03, `just install-quint-studio` installs the Studio
AppImage whose SHA-256 `tools/quint-studio/studio.txt` records. Nothing yet puts the two
together. QS01, `.scratch/quint-studio/QS01-studio-spike.md`, did that by hand, with
flags typed at a shell and the worktree mounted read-write; this ticket turns its
hand-back, and the rulings given after it, into a committed Smolfile and one recipe.

The maintainer's rulings, listed in the README of these tickets,
`.scratch/quint-studio/README.md`, bind this ticket. Ruling 2 was amended and rulings 5
to 10 were given after QS01's hand-back, so several of them were never run. The ones
that shape this ticket:

- **Ruling 2, as amended,** sets the guest's access: the worktree mounted read-only,
  with a few writable subdirectories that this ticket names; open egress; host loopback
  and private ranges blocked. Mounting it at its own path is how QS01 ran it and what
  this ticket proposes, not part of the ruling. QS01 ran Studio only over a read-write
  worktree, so Studio under this mount is untested, and step 3 proves it before
  anything is built on it.
- **Ruling 4** limits it to macOS on arm64.
- **Ruling 5** puts smolvm's machine state outside the worktree. QS02 built it: **the
  state directory**, a durable directory for each worktree, and **the state link**, the
  short symbolic link smolvm is given as its state root. This ticket uses both as
  QS02's hand-back names them and makes neither.
- **Ruling 6**, which the README gives as the lead's reading of the maintainer's answer
  "One hidden parent" and not as the maintainer's words: the read-only mount stops
  writes, not reads. A project-managed ignored tree that the guest must not read is
  hidden by an empty directory mounted over it, and such trees share one parent, so
  that one mount hides them. Which paths are hidden is this ticket's list, and the
  maintainer rules on it at step 5.
- **Ruling 7:** the common git directory is mounted read-only, and this ticket ships a
  wrapper around the guest's `git` that sends the objects Studio adds to a directory on
  the machine's own disk, after comparing the common directory with the exact mounted
  path.
- **Ruling 8:** the UI is never published on host port 7000. `just studio up` searches
  for a free host port for each worktree and records it, and the URL it prints is built
  from that record. QS05 is not a reader of the UI's port.
- **Ruling 9:** Studio is not hermetic, which is accepted and documented. The page this
  ticket writes says so, citing decision 0022.
- **Ruling 10:** the guest's packages come from a fixed `snapshot.debian.org` timestamp,
  install-tested here. Building a guest image is QS06's, later.

Three of QS01's findings change the design beyond the rulings, and each is cited where
it binds: a volume on the machine's disk is deleted with its machine (claim 16), the
AppImage prints no version (claim 12), and a machine carries a limited number of mounts
(claim 16). This ticket states what must hold and names the claim or the "Facts for"
section of QS01's hand-back that holds the particulars; step 1 reads them there.

Studio's MCP endpoint is QS05's. Nothing here connects to it.

Read these:

- `.scratch/quint-studio/README.md`, "The maintainer's rulings".
- `.scratch/quint-studio/QS01-studio-spike.md`, its hand-back notes: "Facts for QS04";
  the entry on a stale extraction in "Facts for QS03"; the entries on a Rosetta
  preflight and on a machine's network settings in "Facts for QS02"; the claims on the
  UI's answers, extraction, sign-in, git, persistence, egress, the version, masking and
  machine control (claims 4 to 9, 12, 13 and 16); "Go or no-go", for the three ways it
  lists; Open points 7 and 14 to 16; and "Rulings after the hand-back".
- `.scratch/quint-studio/QS02-pinned-smolvm.md` and
  `.scratch/quint-studio/QS03-pinned-studio.md`, their hand-back notes, for the rulings,
  the state directory with its marker, the state link, the lock, everything the
  launcher writes outside the worktree, the removal recipe with what it leaves behind,
  and the `--check` modes this recipe calls.
- `docs/decisions/0022-quint-studio-machine.md`.
- `Justfile`: `smolvm`, `install-smolvm`, `install-quint-studio`, `quint`.
- `docs/how-to/develop-locally.md`, "Optional: Quint Studio".
- `.agents/skills/review-docs/SKILL.md`, for the new page.
- `tickets/CONVENTIONS.md` §11, §13 and §14.

## Goal

`just studio up` boots Quint Studio's `serve` inside a machine built from the committed
Smolfile, with the worktree mounted read-only but for its writable subdirectories, and
prints the UI's token URL on host loopback. `just studio status`, `stop` and `down`
report, stop and remove the machine. The recipe runs only over the stamped smolvm and
Studio installs, publishes the UI on a free host port it searches for, refuses an
explicit `STUDIO_UI_PORT` that is taken, and keeps Studio's sign-in and projects in a
directory outside the machine, which survives `stop`, `down` and `up`. A new how-to
page, "Run Quint Studio", is the one place a contributor learns to use it.

The demo: `just studio up`; the maintainer signs in; Studio opens the worktree as a
project and runs one scan; after `just studio stop` and `just studio up`, and again
after `just studio down` and `just studio up`, it is still signed in with its projects
intact.

## Design proposed in this ticket

These are proposals. Step 1 amends them where QS01's hand-back or the QS02 and QS03
rulings disagree, step 3 proves by hand the parts that were never run, and the
maintainer rules on the result at step 5, with the proof and checkpoint 2's findings in
hand.

- **A committed Smolfile, `tools/quint-studio/Smolfile`**, holding what every worktree
  shares, in the keys upstream documents (QS01 "Facts for QS04"). QS01 made its
  machines with flags and ran none of those keys, as that section says, so the Smolfile
  is itself unproved: step 3 makes its machine from the draft, in the form `up` will
  use. It holds:
  - the guest image by the digest "Facts for QS04" says to pin, the one that gives the
    guest the right architecture, never by tag alone;
  - Rosetta on, with the CPU count and memory QS01 claim 11 found usable;
  - networking on, with private ranges and `127.0.0.0/8` denied, plus whatever QS01
    claim 9 found DNS needs. Claim 9's control ran in one address family, so step 3
    finds every family in which the guest has a route to the host, and the denial
    covers each one it finds;
  - the guest path of Studio's data, where the data directory (below) is mounted;
  - the stamped `.tools/quint-studio/` read-only at a fixed guest path;
  - no workload that runs `serve`. A machine made from the Smolfile starts with nothing
    serving, on its first start and on every later one. `up` runs
    `serve --bind 0.0.0.0` itself, by one guest command, the way QS01 claim 4 and
    "Facts for QS04" found Studio runs in the guest and claim 16 found a long-lived
    command is started in a running machine, and only after the checks below.

  What differs per worktree, the worktree's own path, the writable subdirectories, the
  hidden paths, the common git directory, the data directory and the host port,
  `scripts/studio.sh` passes as flags, if step 2 finds smolvm accepts flags beside a
  Smolfile. Otherwise it renders a copy of the Smolfile into the state directory, where
  QS01 claim 16 found smolvm leaves a host file alone, with those values filled in.
  "Facts for QS04" records how a Smolfile expands a variable under a state root like
  QS02's, and what a missing host path does to the create; step 1 reads both before the
  plan relies on either.
- **Guest packages** (ruling 10). The image is the distribution's own and lacks what
  Studio and its git commands need; "Facts for QS04" lists the packages. A provisioning
  step, run on a machine `up` has just made, replaces the image's package sources with
  one fixed `snapshot.debian.org` timestamp, recorded with the Smolfile, refreshes the
  indexes and installs from it. It records the resolved version and the origin of every
  package it installed. There is no fallback to a live mirror: a failed install stops
  `up`, and `up` never starts `serve` on a machine whose provisioning did not finish.
  An unpinned `apt-get install` is not a choice: it would install whatever the mirror
  holds that day. Whether the provisioning runs as a first-start command or as a command
  `up` runs in the guest is the plan's, from QS01 claim 16; either way `up` has its exit
  status before it goes on, and it ends by writing the completion record (below). A
  guest image that already carries the packages, pinned by digest, is QS06's, after the
  first working version.
- **The mounts** (ruling 2):
  - the worktree, read-only, at its own host path, so that paths in Studio, in git and
    in an agent on the host agree;
  - each writable subdirectory, read-write, at its own path inside it. `quint-specs/`
    is the ruling's example, not a requirement: step 1 proposes the list from what QS01
    found Studio writes in a worktree (claim 8 and "Facts for QS04"), step 3 adds any
    path Studio needed and could not write, and the maintainer rules on the list at
    step 5;
  - the common git directory, read-only, at its own host path (ruling 7): a guest that
    could write it could plant hooks or configuration the host's git runs;
  - the Studio install, read-only;
  - the data directory (below), read-write;
  - an empty directory over each hidden path (below).

  Every mount counts against the limit QS01 claim 16 found, so
  `ai_tmp/qs04/amendments.md` carries a table of every mount: host path, guest path,
  mode, why it is there, and what it costs by that claim. The layout has a budget: the
  limit claim 16 found for the network settings this design uses, charging everything
  that claim says counts. `scripts/studio.sh` counts the same way and refuses a layout
  over the budget. A layout that does not fit is a **stop** for the maintainer at step
  5; the builder drops no mount to make it fit.

  Before it creates or mounts anything, `scripts/studio.sh` refuses, exiting 1 and
  naming the recovery, a symlink or anything but a directory at each hidden path, each
  writable subdirectory, each of their ancestors below the worktree root, and each host
  directory outside the worktree that a mount needs, as QS02's installer does for
  `.tools`. Only then, and before the boot, does it make a host directory a mount needs
  that is absent, so that the creation cannot follow a link out of the worktree and the
  create does not fail on a missing path.
- **The git wrapper** (ruling 7), a committed script the provisioning step installs in
  the guest in front of the real `git`. "Facts for QS04", under "The git mount that
  works", says what the wrapper QS01 tested did, where it fell short, and what else git
  needed in the guest; the design is that wrapper with the ruling's change. It redirects
  only when the repository's common directory is exactly the mounted path, compared as
  a whole path and not by its beginning. Then new objects go to a directory on the
  machine's own disk and the host's objects are still read. With any other common
  directory it redirects nothing, so a repository of the guest's own is untouched. A
  caller that sets its own object directory keeps it. Every call is passed on to the
  real `git`. Steps 3 and 8 quote the exit status of each git command a scan runs, so
  the wrapper may keep a record of each call and its status on the machine's own disk.
  Whether the committed wrapper keeps one always, only when asked, or never, with
  Studio's own logs as the source, is the plan's to propose (Open points).
- **Hidden paths** (ruling 6). The read-only mount stops every write outside the
  writable subdirectories, so nothing is hidden to protect it from a write. A path is
  hidden so that the guest cannot read it: the guest has open egress, so what it can
  read it can send out. At step 1 the builder lists every pattern in `.gitignore` in
  `ai_tmp/qs04/amendments.md`, each with whether the host runs or loads what lies there
  and whether the guest may read it. What may hold a credential or private data is
  proposed hidden: `ai_tmp/`, where reviews, proofs and verification logs are kept, and
  the ignored local settings under `.claude/` and `.codex/`, among them. The plan
  resolves what the guest can actually read, not only what the patterns name: every
  ignored path that exists, an ignored file at the worktree root included, and every
  path a second mount shows elsewhere, such as the common git directory. QS01 claim 13
  found that a single file cannot be mounted over, so hiding one file means hiding its
  directory, tracked files in it included, and a file at the worktree root cannot be
  hidden without hiding the whole mount. A path that must be hidden and cannot be is a
  **stop** for the maintainer.

  Each hidden path gets an empty directory mounted over it, read-only as QS01 claim 13
  ran it. QS01 ran that only inside a read-write mount (its Open point 14), so step 3
  proves each hidden path with a harmless sentinel: present on the host, absent in the
  guest, still present on the host afterwards. `up` checks before every boot that the
  directory it mounts is empty. A new project-managed tree that the guest must not read
  goes under a parent that is already hidden, so that it costs no mount. The maintainer
  rules on the hidden list at step 5.
- **Studio's data.** By QS01 claim 8 Studio's data stayed on the machine's own disk in
  the spike, and by claim 16 anything on that disk, a volume included, is deleted with
  the machine. So a `down` that deletes the machine would delete the sign-in. The
  contract stays: `down` keeps the sign-in and the projects. The proposal is **the data
  directory**: a directory for each worktree beside the machine's state, outside the
  worktree (ruling 5), mounted read-write at the guest path of Studio's data. It is a
  mount and is counted. It holds a credential, and whatever Studio downloads into its
  data at run time (QS01 Open point 7), which ruling 9 accepts. The plan says, for every
  path QS01's claims 6 and 8 found Studio writing outside the worktree, whether it lies
  in the data directory or is lost at `down`. This is untested, so step 3 proves it. If
  it fails, the builder does not choose: **stop** for the maintainer's ruling between
  another storage design and a `down` that deletes the data and says so. The
  directory's path is the plan's to propose and step 5's to rule on (Open points).

  The data directory is bound to its worktree, as QS02 binds the state directory. With
  it `up` keeps an identity record: the worktree's physical absolute path and the id
  the worktree itself keeps for QS02's marker, as QS02's hand-back names them. Two
  things must hold. The same checkout keeps its data across `down`, QS02's removal
  recipe and the next `up`, which `down` itself points to and a move of the smolvm pin
  asks for. And another checkout at the same path does not take that data over. Step 1
  reads in QS02's hand-back which id outlives that recipe; if none does, the question
  goes to step 5's ruling (Open points). The record lies where the guest cannot write
  it, so outside the directory that is mounted, and the command `down` prints removes
  both. If the ruling puts the data inside QS02's state directory, QS02's marker is
  that record. `up` writes the record when it makes the directory, and never
  afterwards. Before `up` mounts the data directory, and before `down` prints the
  command that deletes it, the record is read without following a link. A record that
  is missing, unreadable or a symlink, or that names another path or another id, is a
  refusal: nothing is mounted, and `down` prints no deletion line for the directory.
  The message names the directory, what its record says, and the way out: the command
  that removes that directory, to be run only once the reader has seen that the
  checkout the record names is gone, since it deletes whatever sign-in lies there. A
  directory found there with no record is never adopted. So a checkout made again at an
  old path does not take over the sign-in left there, and two worktrees whose names and
  hashes collide never share one.
- **`scripts/studio.sh`, run by `just studio <action>`**, POSIX `sh`. Every smolvm
  command it runs goes through the launcher `just smolvm` runs, so QS02's checks of the
  state directory and the state link, its lock and its environment hold for every
  action, and this script makes neither the directory nor the link.
  - `up` refuses any host but macOS on arm64, and a host that fails the Rosetta
    preflight "Facts for QS02" describes, for the reason given there; runs
    `scripts/install-smolvm.sh --check` and `scripts/install-quint-studio.sh --check`,
    failing and naming `just install-smolvm` or `just install-quint-studio`; and checks
    the layout: the refusals and the budget above, and the data directory's identity
    record. It then computes the machine's input digest: the SHA-256 of the smolvm
    stamp's `archive=`, the Studio stamp's `sha256=` and `version=`, the Smolfile's
    SHA-256, the SHA-256 of the provisioning step, of the wrapper and of the recorded
    snapshot timestamp, and every per-worktree value it passes: each mount, the
    writable list, the hidden list, the data directory, the publication policy and a
    port set by hand. A searched port is not in the digest; it is recorded beside it.

    A machine that exists whose recorded digest differs, or that has none, is stopped
    first if it runs, so that nothing it serves outlives the refusal; then `up` refuses,
    naming `just studio down` and then `just studio up`, which rebuilds the machine and
    keeps the data directory. A machine already running with the same digest is
    reported, not restarted, and no search is made, since the listener is its own; but
    only after the confirmation a first start gets (Ports, below): its recorded port
    against its actual mapping, every listener on that port its own, and a 200 with the
    token through it. A record that disagrees with the mapping is never repaired: `up`
    stops the machine and refuses, naming `just studio down`. A listener there that is
    not its own means another process has taken the recorded port, which the rule for
    an existing machine covers (Ports, below). If only the answer is missing, `serve`
    is dead: `up` stops the machine and starts it as it would a stopped one.

    Otherwise `up` takes the host port (below), creates the machine if it is absent,
    recording the digest beside the machine's state where QS01 claim 16 found smolvm
    leaves it alone, and starts it. Nothing serves yet, since the Smolfile runs no
    `serve`. A machine `up` has just made is then provisioned: the packages, the
    wrapper, and the extraction of the AppImage, done in the guest the way QS01 claim 4
    and "Facts for QS03" found. By QS01 claim 12 the guest cannot read a version from
    the AppImage, so `up` reads none. As the entry on a stale extraction in "Facts for
    QS03" sets out, the extraction writes a stamp beside the extracted tree, holding the
    SHA-256 of the AppImage it came from, and writes it only after extracting from a
    copy that was hashed against the pin and could not change in between. The last act
    of provisioning, after the packages, the wrapper and the extraction have each
    exited 0, is to write **the completion record** on the machine's own disk. It is
    deleted with its machine, so no earlier machine's record can stand for a later
    one's.

    Before every `serve`, on a first start or a later one, `up` checks two things in the
    guest: that the completion record is there, and that the extraction's stamp equals
    the Studio stamp's `sha256=`. A provisioning step that did not exit 0, a missing
    record, a missing stamp or a stamp that differs stops `serve`: `up` stops the
    machine and refuses, naming `just studio down` and then `just studio up`, and never
    falls through to the tree already there. A later `up` meets the same machine and
    refuses it the same way, since it provisions only a machine it has just made.
    Whether it should instead delete such a machine is in Open points. The check runs
    at every start, so it cannot sit in a command smolvm runs on the first start only.
    Neither the extracted tree nor the completion record ever lives in the data
    directory, which outlives the machine.

    Only then does `up` start `serve`, by the one guest command, which returns and
    leaves `serve` running, since QS02's launcher holds its lock until the smolvm
    command it ran ends and a command that stayed would block every other operation
    on this worktree. Then it waits for the UI, failing closed on a timeout with the
    guest's last log lines, any token in them replaced, confirms the port (below),
    records it, and prints the host URL and the port line. Every refusal exits 1 with nothing of this worktree's served when it returns,
    and a message naming what to run. The refusals over the host, the stamps, the
    layout, the data directory's identity and a port set by hand that is malformed or
    already taken come before anything boots.
  - `status`: whether the machine exists and runs, the pinned version and whether the
    extraction's stamp matches the pin, and, when it runs, the host URL and the port
    line, after the confirmation `up` makes of a running machine. If that fails,
    `status` says what failed and exits 1. It changes nothing.
  - `stop`: stops the machine and keeps it and the data directory.
  - `down`: deletes the machine, with the records kept beside its state, the digest and
    the port, and keeps the data directory. It prints the command that deletes the data
    directory with its identity record, after the check of that record above, and says
    that doing so deletes the sign-in and every Studio project; the recipe never runs
    it. The command is one guarded line: it deletes only while the device and inode of
    the directory and of its `data/` are still the ones `down` read, and its `find -x`
    and `rm -x` cross no mount point (approved departure 13(f)). It also names QS02's
    removal recipe for the machine's state.
  - Any other action, or none, prints the four and exits non-zero.
- **The machine's name** is `pachinko-studio-<worktree>-<hash>`: the worktree's
  directory name lowercased, every character outside `a-z`, `0-9` and `-` replaced by
  `-`, and the first eight hex digits of the SHA-256 of the worktree's absolute path.
  Each worktree has its own state directory, by QS02, and its own data directory, whose
  path is formed from the worktree the same way. Neither rests on the name alone: QS02's
  marker binds the state directory to its worktree and the identity record binds the
  data directory, so two worktrees never share a machine or Studio's data.
- **Ports** (ruling 8). The range, the override and the reuse are proposals that step
  5's ruling can change. Studio's port in the guest is its own, 7000. The host port is
  never 7000, searched or set by hand. It is published on host loopback only, in the
  address families QS01 claim 5 recorded smolvm binding, never on another host address,
  and the variable claim 5 names as widening the publication never reaches smolvm from
  the caller.
  - With `STUDIO_UI_PORT` unset, `up` searches a range that does not hold 7000,
    proposed as 7100 to 7199, for the first port on which
    `lsof -nP -iTCP:<port> -sTCP:LISTEN` finds no listener. A failure of `lsof` itself
    is a refusal, not a free port, and the script tells the two apart. A range with no
    free port is a refusal.
  - With `STUDIO_UI_PORT` set, the value must be a decimal integer from 1024 to 65535
    and not 7000, and the same test must find no listener; otherwise `up` refuses,
    naming the process and `STUDIO_UI_PORT`. A port set by hand is never searched
    around.
  - A listener check is not a reservation. Allocations are serialised by one lock that
    every worktree shares, so that two `up`s never search at once and take the same
    port; the plan says how long it is held. The lock lies outside any worktree; its
    path is the plan's to propose and step 5's to rule on (Open points).
  - Before it records the port, `up` confirms three things: the machine's actual
    mapping, that every listener on that port is this machine's, and a 200 with the
    token through it. How this machine's publisher is told from another process is the
    plan's to name, from smolvm's own account of the machine, as QS01 claims 5 and 16
    recorded it and step 2 confirms it, and never from `lsof` alone (Open points).
  - A collision is another process's listener on the candidate port. QS01 claim 5
    records that smolvm can bind beside one without an error, so a collision can show
    at three moments: as a machine that does not start, as a wait for the UI that times
    out, or at the confirmation. At each, `up` looks at the port before it reports: a
    failed start or a timeout with another process's listener on the candidate is
    handled as a collision, and is not reported as a failure of the machine. On a
    collision nothing of this worktree's is left served, and a machine `up` made in
    this run is deleted, so that none is left configured for a port it lost. A port set
    by hand is then a refusal, naming the process and `STUDIO_UI_PORT`. A searched port
    is released and the search runs again from the next candidate, and the machine is
    made again on the port it finds, with the data directory kept. The range bounds the
    retries.
  - There is one record of the port, beside the machine's state, tied to the machine's
    identity and checked against the actual mapping on every reuse. A later `up` of the
    same machine uses the recorded port again. If another process has taken it by then,
    `up` searches again.
  - For a machine that was there before this run, a port found by that second search is
    applied only if step 3's test allows relying on smolvm changing a stopped machine's
    port: a real run that shows the old mapping gone and the egress denials still in
    force (QS01's Open point 15 says why that is in doubt). Otherwise `up` refuses,
    naming the process that holds the port and `just studio down`.
  - `up` and `status` print one authoritative host URL, built from the confirmed port
    and the current token, and a separate line with the port alone, which Verification
    reads. QS05 is not a reader of that line: it reuses the convention of a separate
    port line only if it publishes a port of its own. Nothing parses the token URL for
    the port, and what `serve` prints itself, which names the guest's port, is never
    passed on as the host's URL.
- **The token** is read the way QS01 claim 5 found and shown in one place only: the URL
  line, which `up` and `status` print on standard output. `scripts/studio.sh` writes it
  to no file on the host, inside the worktree or outside it, and no step of this ticket
  does: output that would carry it is redacted before it reaches a file, under
  `ai_tmp/` as anywhere. Diagnostics go to standard error and never carry it, and guest
  log lines the script passes on have it replaced. In the guest it stays on the
  machine's own disk, never in the data directory or under another mount. Claim 5
  records when it changes, so the URL is built at each `up` and `status` and never
  stored.
- **Writes inside the worktree.** Under ruling 2 Studio can write only in the writable
  subdirectories. For each path Studio writes there, the ruling at step 5 picks:
  tracked, where the control is the maintainer reading the diff; ignored in
  `.gitignore`, with a comment; or turned off through Studio's settings. `just check`
  snapshots the worktree, so a path Studio writes that Git can see would fail it.
- **`just studio` reaches the network**: the first `up` pulls the image and installs
  from the package snapshot, and the guest has open egress. `AGENTS.md` lists it.
- **The page, `docs/how-to/run-quint-studio.md`**, registered in `docs/manifest.yml`
  as the owner of the topic and reachable from `docs/README.md`. It covers the two
  installs, `up`, signing in, opening the worktree, `stop`, `down`, the port rule and
  its override, where Studio's data and the machine's state live outside the worktree,
  deleting each and what that loses, and what the guest can read, write and reach,
  including what Studio fetches and sends at run time (ruling 9), citing decision 0022.
  `docs/how-to/develop-locally.md`, "Optional: Quint Studio", shrinks to a pointer at
  it.

## Claims this ticket checks

| # | Claim | Check |
| --- | --- | --- |
| 1 | The machine built from the Smolfile serves the UI on host loopback only, from listeners that are the machine's own, on a host port that is not 7000 | step 7, `curl` and `lsof` |
| 2 | Studio's sign-in and projects survive `stop` and `up`, and `down` then `up`, because Studio's data is in the data directory and not on the machine's disk | step 3, throwaway data read back after the machine is deleted and made again; step 8, the maintainer looking |
| 3 | From the guest, host loopback and the host's LAN address are unreachable, in each address family in which the guest has a route to the host, and a public HTTPS host is reachable | step 3, the control of QS01 claim 9 run on this layout's network, then the same probes under the denial; step 9, those probes on the built machine; in both, the host's listeners answering before and after, and each refusal in the machine's egress events |
| 7 | From the guest, a write to a tracked file, to `.git` and under each ignored tree the host runs fails, and the host's copy is unchanged; renaming a writable subdirectory, or an ancestor of one, fails; and each hidden path lists as empty, with a sentinel that is on the host before and after and absent in the guest | step 3 by hand and step 9 on the built machine, one attempt per path |
| 4 | A Studio session meant to change nothing changes nothing Git sees in the worktree: `git status --porcelain --untracked-files=all`, `git diff HEAD`, and the SHA-256 of every untracked file `git ls-files -o --exclude-standard` lists are the same before and after it. A session in which Studio makes one write in an approved writable subdirectory changes exactly that path where the ruling left it for Git to see, and nothing Git sees where the ruling ignored it; if no Studio action writes there, a write the guest makes there at step 9 stands in for Studio's (approved departure 13(h)) | step 9, `cmp` on each pair, then the one expected difference, or the file shown directly beside three equal pairs |
| 5 | A file the guest writes in a writable subdirectory is owned on the host by the user who ran `just studio`, with a mode no wider than the guest asked for, and a write at the worktree root fails | step 9, `ls -ln` beside the mode the guest asked for and `id -u` |
| 6 | Two worktrees get two machines, two state directories, two data directories and two host ports, and data one guest writes to its data directory is absent from the other's | step 7, a second worktree booted |
| 8 | `up` refuses an existing machine whose recorded input digest differs from the one it computes, stopping it first if it runs, and before every `serve` checks that the extraction's stamp names the pinned AppImage's SHA-256: a missing or stale stamp, or a failed extraction, stops `serve` | step 6, the digest with the machine stopped and running, the stamp shown red after a restart, and the failed extraction under claim 15 |
| 9 | Studio serves, signs in, scans and runs its git commands with the worktree mounted read-only but for the writable subdirectories | step 3 by hand, step 8 on the built recipe |
| 10 | With `STUDIO_UI_PORT` unset, `up` takes the first free port of the range, records it and uses it again for that machine; a record that disagrees with the machine's actual mapping is refused by `up` and reported by `status`, each exiting 1; a port set by hand that is taken, or is 7000, is refused; and a port taken between the search and the boot is found before it is recorded, at the start, during the wait or at the confirmation: a searched port is searched again and the machine made again on the next, and a port set by hand is refused with no machine left | step 6, the first boot, the changed record and both collisions; step 7, the second worktree's port |
| 11 | A new machine from the pinned image, with only the snapshot's sources and fresh indexes, installs the guest's packages, and the resolved version and origin of each is recorded, none from a live mirror | step 3 by hand; step 7, on the machine its first `up` makes new |
| 12 | Through the wrapper, with the exact mounted common directory, new objects land only on the machine's disk and the host's objects are read; with another common directory nothing is redirected, one whose path begins as the mounted one's does included, for every call whose subcommand is not an alias (approved departure 13(g): an alias run in git's own process works under the mounted repository's redirection, so its objects may land in the guest's redirect directory, never in the host's read-only common directory); a repository of the guest's own, and a caller that sets its own object directory, still work; and every git command a scan runs exits 0, or with the status the host's git gives for the same command (approved departure 13(b)) | step 3 by hand; step 8, the scan's commands on the built recipe; step 9, the probes on the built machine, and where an alias's objects land |
| 13 | The layout's mounts, charged as QS01 claim 16 says, are within the budget, and `up` refuses a layout over it | step 3, the table against the machine's own listing; step 6, the refusal |
| 14 | `up` mounts, and `down` names for deletion, only a data directory whose identity record holds this worktree's physical path and the id the worktree keeps: a record that is missing, a symlink, or names another path or id is a refusal that names the way out, with nothing mounted and no deletion line printed; and the same checkout keeps its data across QS02's removal recipe | step 6, the record changed four ways; step 7, a value read back after `down`, the removal recipe and `up` |
| 15 | `up` never starts `serve` on a machine whose provisioning did not finish, at that run or a later one, even with a matching extraction stamp in place, and never reports as running a machine whose `serve` is dead | step 6, a failed package install and a failed extraction, each followed by a second `up`; `serve` killed in a running machine |

## Non-goals

- No MCP. Nothing here connects to Studio's MCP endpoint; QS05 does that.
- No guest image of this project's own. The packages come from the snapshot (ruling
  10); QS06 looks at an image.
- No CI job: no runner offers the hypervisor (decision 0022).
- No gate that runs Studio. `just check` neither needs nor touches the machine.
- No Linux host.
- No `CHANGELOG.md` entry.

## Adversarial review

This ticket follows `tickets/CONVENTIONS.md` §14, with the deltas
`.scratch/apalache/AP01-java-and-verify.md` writes under "Adversarial review" (T37 is
still todo). One delta overrides them: the reviewer is Codex Sol, `-m gpt-6.2-sol`, in
place of the `-m gpt-6-astra` that AP01's command and §14 print, by the maintainer's
choice of 2026-11-25. AP01's fallback to a fresh-context `claude-opus-5-5` subagent
still applies, and the hand-back notes record the model that ran. `<id>` is `QS04`.
There are three checkpoints: at the end of step 2, and at steps 4 and 11.

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `tools/quint-studio/Smolfile` | new | the machine, with a comment naming decision 0022 |
| `tools/quint-studio/`, further files | new | the guest's git wrapper, and the provisioning step with its snapshot timestamp, under the names the plan gives and step 5's ruling accepts |
| `scripts/studio.sh` | new | `up`, `status`, `stop` and `down`, POSIX `sh` |
| `docs/how-to/run-quint-studio.md` | new | the how-to page |
| `Justfile` | shared, own lines | `studio *args`, with a comment |
| `.gitignore` | shared, own lines | only if the ruling ignores paths Studio writes in a writable subdirectory |
| `AGENTS.md` | shared, own lines | `just studio` in the list of recipes that reach the network; and the authority sentence on writes outside the worktree rewritten to name Studio's beside the machine state's, keeping the smolvm details, with `just studio` under the same authorisation as `just smolvm` and `just smolvm-purge` (approved departure 13(j)) |
| `docs/manifest.yml` | shared, own lines | the page's entry |
| `docs/README.md` | shared, own lines | a link to the page |
| `docs/decisions/0022-quint-studio-machine.md` | shared, own lines | Consequences: the data directory holds a credential, where it lives outside the worktree with its identity record, what `down` keeps and what removes it; the writable subdirectories; the hidden paths, and each path the guest can read that the ruling left unhidden; the port rule, with the lock every worktree shares; and the package snapshot |
| `docs/decisions/0021-project-managed-quint-cli.md` | shared, own lines | one clause: `just studio` runs Studio in a machine (decision 0022), where the text said no recipe runs it yet (approved departure 13(k)) |
| `docs/reference/quality-gates.md` | shared, own lines | one clause: `just studio` among the recipes that reach the network (approved departure 13(k)) |
| `docs/how-to/develop-locally.md` | shared, own lines | "Optional: Quint Studio" becomes a pointer at the new page |
| `docs/reference/commands.md` | shared, own lines | a `studio` row and the network list |
| `docs/reference/configuration.md` | shared, own lines | `STUDIO_UI_PORT` and the port rule, and a row for the Smolfile |
| `docs/explanation/security-model.md` | shared, own lines | what the guest can read, write and reach, the data directory, and the token |
| `docs/project/repository-map.md` | shared, own lines | the Smolfile, the wrapper, the provisioning step and `scripts/studio.sh` |
| `.scratch/quint-studio/QS04-just-studio.md` | ticket | `status:`, the hand-back notes, and the text of the approved departures 13(a) to 13(k) where each lands (approved departure 13(i)) |
| `.scratch/quint-studio/README.md` | shared, own lines | QS04's Status cell |

## Steps

Every quoted URL has its token replaced by `<redacted>`, and no file on disk holds a
token, under `ai_tmp/` included: output that carries one is redacted before it is
written, by a means that keeps the command's own exit status.

1. **Worktree, baseline and the facts.** Create the worktree on
   `ticket/qs04-just-studio` from a base that holds QS02 and QS03, and record the base
   and its full commit id. Show that the base also holds QS01's hand-back, with its
   "Rulings after the hand-back" section, and the README of these tickets with rulings
   1 to 10; if either is missing, **stop** for the maintainer, who names the base. Run
   `just initialize` (network, authorised), `just install-smolvm` and
   `just install-quint-studio` (network, authorised), and `just check` on the untouched
   worktree, and quote its last line. If `just install-quint-studio` fails on a hash
   mismatch, upstream has moved: **stop** for the maintainer's re-pin, by the procedure
   QS03 wrote. Read the hand-backs QS04 cites and write `ai_tmp/qs04/amendments.md`, as
   QS02's step 1 does. It holds each particular this ticket leaves to QS01's hand-back,
   with the claim or section it came from; the list of every `.gitignore` pattern, each
   with whether the host runs or loads what lies there and whether the guest may read
   it; the proposed writable list and hidden list; and the table of every mount with
   its cost against the budget.
2. **Read before writing** (writes outside the worktree, authorised by ruling 5: what
   QS02's hand-back lists its launcher as writing when `just smolvm` first runs in a
   worktree, the state directory with its marker and any parent made for it, the state
   link and the lock; nothing else). Confirm on the day, with `just smolvm --help` and
   the help of each subcommand used, every flag and Smolfile key the design needs;
   whether flags are accepted beside a Smolfile; whether a machine made from a Smolfile
   with no workload starts and takes guest commands; how smolvm itself reports a
   machine's port mapping and the process that publishes it; and whether a stopped
   machine's published port can be changed. Write `ai_tmp/qs04/plan.md`: the Smolfile's
   content, the provisioning step and the wrapper with their file names,
   `scripts/studio.sh`'s outline against "Design proposed" as amended, a proposal for
   each item of Open points, the means of each fault a later step injects, and the edit
   to each page in Files touched. It also names the provisional layout step 3 proves:
   every mount, the hidden paths with the place of the empty directory mounted over
   them, the writable subdirectories, the port range and the path of the lock. For the
   proof it names a data directory of the proof's own, at a path that does not exist
   yet and is not the one proposed for the recipe's, with the place of its identity
   record, and the control machine step 3 starts with. And it names the path proposed
   for step 7's second worktree, the commands that create and remove it, everything
   that worktree's run writes outside itself, and the one run of QS02's removal recipe
   that step 7 makes on this worktree's own state.

   Under a heading of its own the plan writes the request that step 3's stop makes:
   every path the proof writes outside the worktree, the launcher's own writes
   included, each with the command that removes it at the end of step 3 or the reason
   it stays; what the guest can read under the provisional hidden list, with open
   egress and before any ruling on that list, an ignored file at the worktree root and
   whatever a second mount shows included; and the control machine, which runs with no
   denial.

   **Adversarial review** (checkpoint 1: conformance and breakage, over that request
   alone, before step 3's stop makes it). Questions:
   - Does the request name everything the proof writes outside the worktree, and how
     each is removed or why it stays?
   - Could the proof's data directory be one that already holds something, or the one
     the recipe will use?
   - Under the provisional layout, can the guest read a credential or private data
     before the hidden paths are proved?
   - Can the control machine mount anything, reach more than its probes need, or
     outlive them?
3. **The layout, proved by hand** (network, authorised: the image pull, the package
   snapshot and the guest's egress, the control machine's included, which has no
   denial; writes outside the worktree, authorised by ruling 5 and by the leave asked
   below: what step 2 names for the launcher, the proof's data directory with its
   identity record, and the empty directory mounted over the hidden paths if the plan
   places it outside; nothing else). No tracked file changes. Before the first command,
   **stop for the maintainer**: quote the plan's request as checkpoint 1 left it and
   ask for leave. The maintainer may add a path to the hidden list, or move a file
   aside, before anything boots, and the plan is amended to match. The maintainer is
   needed again for the sign-in below.

   Show first that the proof's data directory does not exist (`test ! -e`), and run,
   read-only, the Rosetta preflight "Facts for QS02" describes; a host that fails it is
   a **stop**. Save each command, its output and its exit status under
   `ai_tmp/qs04/proof/`, with any token redacted before the output reaches a file. The
   parts run in this order, each on the machine the part before it left, and `serve` is
   not started until every part above it has passed:
   - **The control** (claim 3), before the proof's machine exists: "Facts for QS04"
     says how many machines a state root holds while one mounts the worktree. Start the
     listeners of QS01 step 10 on host loopback and on the host's LAN address, in each
     address family the host has there, and show each answering the host itself.
     Through `just smolvm`, make a control machine from the pinned image with
     networking on, neither denial and no mount, and from it find each guest-side
     address, in each family, that reaches each listener, as QS01 claim 9's control
     did. The plan names the client the guest probes with, which the guest the recipe
     builds must also carry; if the image lacks it, the control machine installs it
     from the snapshot alone. Record the addresses with the guest's gateway and
     resolver. Delete the control machine and show it gone from smolvm's own listing.
     If the guest reaches the host in a family the draft's denial does not name, amend
     the draft before going on and say so in the plan; if the documented settings
     cannot deny it, **stop** (Open points).
   - **The machine**: make by hand each host directory the layout needs that is
     absent, the proof's data directory and its identity record among them. Then,
     through `just smolvm`, make a new machine from the pinned image and the draft
     Smolfile, in the form `up` will use, with the plan's provisional layout, and start
     it. Show that nothing serves: no `serve` process in the guest.
   - **The mounts** (claim 13): the machine's own listing of its mounts, read the way
     QS01 claim 16 says each kind is listed, agrees with the plan's table, within the
     budget.
   - **The hidden paths** (claim 7): for each, a harmless sentinel made on the host
     under it is present on the host, absent in the guest, where the path lists as
     empty, and still present on the host afterwards. The plan's list of what the guest
     can read is checked from inside the guest, the paths other mounts show included.
   - **The read-only mount** (claim 7): from the guest, a write in each writable
     subdirectory succeeds and the host sees it; a write to a tracked file, to `.git`
     (the pointer file opened for writing where it is a file, a file created in it
     where it is a directory), a file created in the common git directory, and a write
     under each ignored tree the host runs all fail, with the SHA-256 of the host's
     copy unchanged; renaming each writable subdirectory, and each ancestor of one,
     fails.
   - **The data directory** (claim 2): a file holding a random value, written from the
     guest at the path of Studio's data, is on the host in the proof's data directory.
     Delete the machine, make it again and start it, as `down` and `up` will do, and
     show the guest reading the same value back. The parts below run on the machine
     made again, which is running with nothing serving.
   - **The packages** (claim 11): provision that machine. Its package sources hold the
     snapshot alone, the indexes are fresh, the install exits 0, and a file records the
     resolved version and the origin of every package installed, none from a live
     mirror. A failed install is a **stop**; there is no fallback to a live mirror.
     Then the wrapper is installed, the AppImage extracted with its stamp, and the
     completion record written last.
   - **The wrapper** (claim 12): with the exact mounted common directory, an object
     the guest adds lands on the machine's disk, nothing new appears in the host's
     common directory, and an object of the host's is read; in a repository made in
     the guest nothing is redirected, nor in a second one made in the guest at a path
     that begins as the mounted common directory's does, which a comparison by
     beginning, such as "Facts for QS04" reports of the wrapper QS01 tested, would take
     for the mounted one; a call that sets its own object directory keeps it.
   - **The reach** (claim 3): with each listener shown answering the host, each
     guest-side address the control found fails from this guest, in each family, and a
     public HTTPS host answers. The listeners answer the host again afterwards, so that
     a failure is the policy's and not a dead listener's, and the machine's egress
     events, read the way claim 9 read them, list each refusal. The client is the
     control's.
   - **`serve`**: the completion record and the extraction's stamp are checked first;
     then `serve` is started by the one guest command, and through the port the machine
     publishes, a free one of the proposed range, the UI answers 200 with the token and
     the refusal QS01 claim 5 recorded without it. Every listener on that port is this
     machine's, by the means the plan names.
   - **The port change**, only if the plan relies on it: stop the machine, change its
     published port by smolvm's own command, start it, pass the checks before `serve`
     and start `serve` again. Show the old mapping gone and the new one answering, and
     run the reach part again in full, with the denials still in force. Without that
     evidence the design takes the refusal path.
   - **Studio itself** (claim 9). **Stop for the maintainer**, who opens the URL, signs
     in and runs one scan to its end, with the proof's data directory mounted. Then
     show the scan's git commands, each with its exit status, from a record the
     proof's copy of the wrapper may keep: every non-zero exit is one the host's git
     gives too, each such command named with the host's own exit status beside it, and
     any other non-zero exit, or a `Read-only`, EROFS or EACCES in Studio's logs, fails
     the part (approved departure 13(b)). List from Studio's logs every path it tried
     to write and could not. A path it needs inside the worktree joins the
     proposed writable list for step 5's ruling. Record nothing the maintainer typed.

   Any failure, or a writable path that cannot be settled, is a **stop** for the
   maintainer; the builder does not choose. The fallbacks to put to the maintainer are
   named in Open points: for the read-only worktree, the other two ways QS01's "Go or
   no-go" lists; for the data directory, another storage design, or a `down` that
   deletes the data and says so. Write the results into `ai_tmp/qs04/plan.md`, so that
   checkpoint 2 reviews them. Then delete the proof's machine, and remove the proof's
   data directory with its identity record, the sign-in in it included, and the empty
   directory if it lies outside, each by the command the request quoted, and show each
   gone (`test ! -e`). What the launcher wrote stays, since the recipe uses it. "Facts
   for QS04" says how many machines a state root holds while one mounts the worktree,
   and step 8's sign-in is on the built recipe.
4. **Adversarial review** (checkpoint 2: conformance and breakage, over
   `ai_tmp/qs04/plan.md`, with step 3's results, and `ai_tmp/qs04/amendments.md`, before
   any tracked file changes). Questions:
   - Can `up` boot without both stamped installs, or serve a tree extracted from
     anything but the pinned AppImage?
   - Can `up` start `serve` on a machine whose provisioning did not finish, or report
     as running a machine whose `serve` is dead?
   - Can the UI port be bound on an address other than host loopback, or on host port
     7000?
   - Can two `up`s, in two worktrees or beside another project, end on the same host
     port, or can `up` record a port whose listener is not its own machine's?
   - Can a collision, at the start, during the wait or at the confirmation, leave a
     machine configured for a port it lost, or read as a failure of the machine?
   - Can the guest reach host loopback or a private range, in any address family, or
     write the worktree outside the writable subdirectories, or the common git
     directory?
   - Can a port check that fails, or a wait that times out, read as success?
   - Can `down` lose the sign-in, or can any action delete the data directory?
   - Can a checkout mount, or `down` name for deletion, a data directory that is not
     its own, or can the guest rewrite that directory's identity record?
   - Can a path Studio writes make `just check` fail?
   - Does the hidden list miss a path the guest must not read, or does another mount
     show a hidden tree?
   - Can `up` boot a layout over the mount budget?
   - Can the wrapper redirect a repository other than the mounted one, or let an object
     reach the host's common directory?
   - Can a package come from anywhere but the snapshot?
   - Can the token reach a file on disk, through the recipe, a diagnostic, or the
     proof's or Verification's output?
   - Can an existing machine serve a Studio, a Smolfile or a mount other than the ones
     `up` checked, or can two worktrees share a data directory?
5. **The ruling.** **Stop** for the maintainer's ruling on "Design proposed" as amended,
   with step 3's results and checkpoint 2's findings in hand, and record it. It covers
   the writable list; the hidden list, with each path the guest can read that is left
   unhidden; tracked, ignored or turned off for each path Studio writes; the port
   range, the override and the reuse; the paths of the data directory, of its identity
   record and of the lock; and each question under Open points. The same stop asks for
   the path of step 7's second worktree, which lies outside this one, for leave to
   create and remove it there, and for leave for what its run writes outside itself:
   what QS02's hand-back lists the launcher as writing for it, its data directory with
   the identity record, and its empty directory if the ruling places that outside.
   Each is removed before its checkout is, but for what QS02's hand-back says its
   removal recipe leaves behind, which the request names with the command that removes
   it or the reason it stays. The second worktree takes the same lock for port
   allocation, which is one for all worktrees and stays. The stop also asks for leave
   to run QS02's removal recipe once on this worktree's own state, at step 7, where
   the `up` after it makes that state again. Checkpoint 2's brief names these requests,
   so no other review is needed before them. If the ruling changes anything step 3
   proved, the writable list, the hidden list or the place of the empty directory, a
   mount or the layout, the data directory's path or its record's, the network
   settings, the port range or the form of the Smolfile, run again the parts of step 3
   the change touches, and all of them if a mount changes, on the changed layout before
   step 6, under the leave this stop gives, and write the results into the plan.
6. **The machine and the recipe** (network, authorised, from the first bullet that
   boots: the image pull, the package snapshot and the guest's egress; writes outside
   the worktree, authorised at step 5: what QS02's hand-back lists the launcher as
   writing for this worktree, the data directory with its identity record, the lock
   for port allocation, and the empty directory if the ruling placed it outside;
   nothing else). Add the Smolfile, the wrapper, the provisioning step,
   `scripts/studio.sh` and `just studio`. No machine exists when this step starts,
   since step 3 deleted the proof's: `just studio status` prints the line it gives for
   no machine, quoted once as the control. Each bullet says the state it starts from
   and the state it leaves, and "boots nothing" means that `just studio status` prints
   that line afterwards. Each fault is injected by the means the plan names and
   checkpoint 2 reviewed. Show, quoting each run and its exit status:
   - no machine, before and after: with `.tools/smolvm/.pachinko-stamp` moved aside,
     `just studio up` exits 1 naming `just install-smolvm`; with
     `.tools/quint-studio/.pachinko-stamp` moved aside, it exits 1 naming
     `just install-quint-studio`; each boots nothing, and each stamp is restored
     afterwards (`cmp` exits 0);
   - no machine, before and after: with the Rosetta preflight made to fail,
     `just studio up` exits 1 naming the recovery and boots nothing;
   - no machine, before and after: with a listener on a port of the range, started from
     the pixi environment with `python -m http.server --bind 127.0.0.1 <port>`, and
     `STUDIO_UI_PORT` set to that port, `just studio up` exits 1, naming the process
     and `STUDIO_UI_PORT`, and boots nothing;
   - no machine, before and after: `STUDIO_UI_PORT=80`, `STUDIO_UI_PORT=70000`,
     `STUDIO_UI_PORT=abc` and `STUDIO_UI_PORT=7000` each exit 1, naming
     `STUDIO_UI_PORT`, and boot nothing;
   - no machine, before and after: with an `lsof` that fails, `just studio up` exits 1
     naming `lsof` and boots nothing, with a message other than the one for a taken
     port;
   - no machine, before and after: with a hidden path moved aside and replaced by a
     symlink to a new, empty directory, which lies outside the path it replaces, and
     again with a writable subdirectory, and again with an ancestor of one of them,
     `just studio up` exits 1 naming the recovery, boots nothing, and the target stays
     empty; each restored afterwards;
   - claim 13, no machine, before and after: with the layout lengthened in the working
     tree until it is one mount over the budget, `just studio up` exits 1 naming the
     budget and boots nothing; restored afterwards (`cmp` exits 0);
   - claim 10, from no machine to a machine serving: with a listener held on the first
     free port of the range and `STUDIO_UI_PORT` unset, `just studio up` takes the next
     free one and says so, and `just studio status` prints the same port line. After
     `just studio stop`, with that listener gone, `just studio up` uses the recorded
     port again. Then, with the port's record changed to another port of the range and
     the original saved, `just studio status` exits 1 naming the mismatch, and
     `just studio up` exits 1 naming `just studio down` and leaves the machine stopped;
     with the record restored (`cmp` exits 0), `just studio up` serves again;
   - claim 10, the collisions, each from no machine, so `just studio down` first. With
     `STUDIO_UI_PORT` unset, a process takes the candidate port between the search and
     the boot, bound on host loopback so that the machine's start or the wait for the
     UI meets it: `up` reports a collision, not a failed start or a timeout, deletes
     the machine it made, searches again, makes the machine again on the next free
     port and serves, exiting 0; `just studio status` prints the new port line, and
     smolvm's own listing, through `just smolvm`, shows one machine, mapped to that
     port. Then `just studio down`, and with `STUDIO_UI_PORT` set to a free port, a
     process takes that port between the check and the boot, bound the way QS01 claim
     5 saw another process hold a port beside smolvm's, so that the machine starts and
     the collision shows at the confirmation: `up` exits 1 naming the process and
     `STUDIO_UI_PORT`, records no port and boots nothing, the machine it made being
     gone. Run as worded, with the process bound on the wildcard address as soon as
     the machine is made, the listener check `up` makes after the start meets it, so
     this collision shows at the start, not at the confirmation (approved departure
     13(d), a departure of where). So the same again, with the process binding only
     once that check has passed, on the line `just studio: port <port> held by <name>`
     that `up` then prints on standard error: the wait's request reaches smolvm's
     socket, the confirmation meets the other process, and `up` exits 1 the same way
     (approved departure 13(d));
   - claim 14, no machine, before and after, on the data directory the runs above made,
     which holds no sign-in yet: its identity record changed to another id, then to
     another path, then removed, then replaced by a symlink to a copy of it, with the
     original saved first and restored after each (`cmp` exits 0). Each time
     `just studio up` exits 1 naming the directory, what its record says and the way
     out, and boots nothing, and `just studio down` prints no deletion line for the
     directory;
   - claim 15, from no machine: with the package install made to fail, `just studio up`
     exits 1 with nothing served and the machine stopped; a second `just studio up`,
     with the fault still in place, exits 1 naming `just studio down`, `serve` never
     starts and the machine is stopped afterwards; with the fault removed (`cmp` exits
     0), a third `just studio up` refuses by the digest (approved departure 13(d): the
     fault is in the provisioning step, whose hash the digest holds, so a second run
     after its removal would test the digest and not this claim). After
     `just studio down`, the first two runs with the extraction made to fail, the fault
     removed before the second. Then, with that machine still there and stopped,
     start it through `just smolvm`, write by a guest command a stamp holding the pinned
     AppImage's SHA-256 where the extraction writes its own, and stop it through
     `just smolvm`: `just studio up` still exits 1, since the completion record is
     missing, and `serve` never starts. After `just studio down`, `just studio up`
     serves. Then, with the machine serving, kill `serve` by a guest command through
     `just smolvm`: `just studio up` does not report the machine as running; it stops
     it, starts it and serves again, and the URL it prints answers 200. That leaves a
     machine serving;
   - claim 8, the digest, from a machine serving: `just studio stop`. With the machine
     stopped, the recorded digest changed by one character, then the record removed,
     then the Smolfile changed by one comment byte, each restored before the next
     (`cmp` exits 0): each time `just studio up` exits 1 naming `just studio down`, and
     the machine stays stopped. Then `just studio up`, which serves, and the same three
     changes with the machine running, with `just studio up` after each restoration so
     that the next starts from a machine serving: each time `up` stops the machine
     first and exits 1 naming `just studio down`, `just studio status` reports it
     stopped, and `lsof -nP -iTCP:<port> -sTCP:LISTEN`, on the recorded port, finds no
     listener. That leaves a machine serving;
   - claim 8, the stamp, from a machine serving: `just studio stop`. Start the stopped
     machine through `just smolvm`, which starts no `serve` (show no `serve` process in
     the guest), remove the extraction's stamp by a guest command, and stop the machine
     through `just smolvm`. Then `just studio up` exits 1 naming the recovery, `serve`
     never starts, the machine is stopped afterwards and the same `lsof` finds no
     listener. The same again, from that stopped machine, with a stamp holding another
     digest written in its place. After `just studio down` and `just studio up` it
     serves again, which is the state this step leaves;
   - from any state, which they leave as it was: `just studio` alone and
     `just studio restart` each print the four actions and exit non-zero.
7. **Up** (network, authorised: the image pull, the package snapshot and the guest's
   egress; writes outside the worktree, authorised at step 5: what step 6 names for
   this worktree, and the second checkout at the path the ruling named, with what the
   ruling allowed its run to write outside itself; nothing else. By the same leave,
   QS02's removal recipe runs once on this worktree's state). Step 6 leaves a machine
   serving. From its guest, write a file holding a random value into Studio's data.
   Then run `just studio down` and QS02's removal recipe for this worktree's state, and
   show `just studio status` printing the no-machine line: the `up` that follows makes
   the state and its machine new. Then `just studio up` prints the host URL and the
   port line, and the guest reads the same value back, so the data directory was taken
   as this checkout's own after the removal recipe (claim 14). From the host, `curl` of
   the UI with the token answers 200 and without it gives exactly the status, and any
   redirect target, QS01 claim 5 recorded: 401, with no redirect (approved departure
   13(a));
   `lsof -nP -iTCP:<port> -sTCP:LISTEN`, on the port `up` printed, shows listeners on
   host loopback only, in the address families claim 5 recorded, each of them the
   machine's own by the means the ruling accepted, and the port is not 7000 (claim 1).
   Claim 11: on this machine, which that `up` made new from the pinned image, quote
   the record of each package's resolved version and origin, and show every origin is
   the snapshot. Claim 6: show the file that holds the random value on the host, in
   this worktree's data directory. The second worktree
   needs the implementation under test, so first commit the work so far on the ticket
   branch (step 12's commit builds on it). Create the second worktree at the path step
   5's ruling named, with `git worktree add --detach <path> HEAD`, show
   `git -C <path> rev-parse HEAD` equal to this worktree's, and in it run
   `just initialize`, `just install-smolvm` and `just install-quint-studio` (network,
   authorised). `just studio status` there reports no machine; then, with this
   worktree's machine still running and `STUDIO_UI_PORT` unset, `just studio up` there
   (network, authorised: its own image pull, snapshot and egress; writes outside both
   worktrees, authorised at step 5: what the ruling allowed the second worktree's run)
   boots its own machine on its own port. Show the two machine names, the two state
   directories, the two data directories and the two port lines differing, and the
   file absent from the second guest's data. Then, in the second worktree:
   `just studio down`; the deletion of its data directory, with the identity record,
   by the guarded line `down` printed (approved departure 13(f)), which loses no
   sign-in; the removal of its empty directory, if
   the ruling placed that outside; and QS02's removal recipe for its state. Show its
   state link gone without following it (`test ! -L` and `test ! -e`), and its state
   directory, its data directory and that empty directory gone (`test ! -e`). Show
   what QS02's hand-back says the removal recipe leaves behind, and remove it or leave
   it, as step 5's ruling said. Only then `git worktree remove <path>` from this one,
   and `test ! -e <path>`; quote each. This worktree's machine is still serving.
8. **Sign-in and persistence** (network, authorised: `up` after `down` makes the
   machine again, so the image, the package snapshot and the guest's egress; writes
   outside the worktree, authorised at step 5: what step 6 names, with the maintainer's
   sign-in and projects now in the data directory). **Stop for the maintainer**, who
   opens the URL, signs in, configures the AI provider, opens this worktree as a
   project and runs one scan to its end (claim 9, on the built recipe). The URL reaches
   the browser as at step 3's sign-in: the builder copies it from the shell variable
   with `pbcopy`, never printing or writing it, the maintainer pastes it into a new
   private window used for nothing else and closes that window after the scan, and the
   builder then empties the clipboard (approved departure 13(e)). Then show the scan's
   git commands, each with its exit status, from the record step 5's ruling accepted:
   every non-zero exit is one the host's git gives too, each such command named with
   the host's own exit status beside it, and any other non-zero exit, or a
   `Read-only`, EROFS or EACCES in Studio's logs, fails the step (claim 12; approved
   departure 13(b)). Then `just studio stop`, `just studio up`: the
   maintainer confirms Studio is still signed in with the project listed. Then
   `just studio down`, `just studio up`: the same, and the maintainer says whether the
   project and its scan read as before, or what was lost with the machine's disk
   (claim 2). Record nothing the maintainer typed.
9. **Reach and writes**, on the machine step 8 left serving. Claim 3: read the guest's
   gateway and resolver and show them to be the ones step 3's control recorded. If they
   differ, or the network settings changed after that control, run the control again
   first, with this machine stopped ("Facts for QS04" says why), and start it again
   with `just studio up`. Start QS01 step 10's listeners as step 3 did and show each
   answering the host. From the guest, each guest-side address the control found fails,
   in each address family, and the public request answers; the listeners answer the
   host again afterwards; and the machine's egress events list each refusal. Claim 4:
   later edits may not yet be committed, so the check compares rather than asks for an
   empty status. Before a Studio session in which the maintainer opens a file and runs
   one action meant to change nothing, save to `ai_tmp/qs04/`
   `git status --porcelain --untracked-files=all`, `git diff HEAD`, and
   `shasum -a 256` of every untracked file `git ls-files -o --exclude-standard` lists,
   which covers the new Smolfile, script and page that `git diff HEAD` does not; after
   it, save all three again, and show `cmp` exiting 0 on each pair. Then have Studio
   make one write in an approved writable subdirectory, by the action the maintainer
   named at step 8, or, if Studio has no action that writes there, have the guest make
   that write by a command in its place (approved departure 13(h)), and save all three
   once more.
   Where the ruling left that path for Git to see, show that the three differ from the
   last by exactly that path. Where the ruling ignored it, Git's views cannot show it:
   show the three equal to the last (`cmp` exits 0) and the file itself, by `ls -l` and
   its SHA-256 before and after. Where the ruling turned Studio's writes off, record
   that there is none to make; the probe below is then the only write. Restore or
   commit the change before any `just check`. The empty status after the commit is
   Verification's. Have the guest create `qs04-owner-probe` in a writable subdirectory
   with a mode the plan names, show `ls -ln` of it on the host beside that mode and
   `id -u` of the user who ran `just studio`, and remove it; then show the guest
   failing to create it at the worktree root, and no such file on the host (claim 5).
   Repeat step 3's probes of the read-only mount and of each hidden path on this
   machine, one attempt per path, each quoted (claim 7), and step 3's wrapper probes,
   the repository whose path begins as the mounted one's does among them, with an
   alias's call recording where its objects land (claim 12; approved departure 13(g)).
   Run `just check` on the host while Studio runs, and quote its last line.
10. **Words.** Write the page and edit each page in Files touched, following
    `.agents/skills/review-docs/SKILL.md`. Run `just check-docs` and
    `just check-agents`.
11. **Adversarial review** (checkpoint 3: conformance and breakage, over the diff with
    the pages included, before the final commit). The README of these tickets, "Rules
    every ticket holds", binds this ticket here as at every step: its stop on a red
    baseline, its heading for every quote, its rerun of the evidence that a fix made at
    this checkpoint touches, and its rerun before any request to push. Questions:
    - Could Verification pass while the UI was published beyond host loopback, or on
      host port 7000, or while the tree served was not the pinned AppImage's?
    - Does any committed file, quoted output or page, or any file under `ai_tmp/qs04/`,
      hold a token?
    - Does `just check` stay free of the network and of the machine?
    - Does the page say, plainly, what the guest can read, write and reach, where
      Studio's data and the machine's state live outside the worktree, and what
      deleting each loses?
    - Does anything written outside the worktree lack a line in decision 0022 or a
      command that removes it?
12. **Commit and hand back** (network, authorised: Verification's `up` makes the
    machine again; writes outside the worktree, authorised at step 5: what step 6
    names). Commit the work. Run `just studio down`, which keeps the data directory, as
    step 8 showed; Verification starts with the machine down. Run Verification and
    quote it, headed by the full commit id; it ends with its own `just studio down`.
    Set `status: done` here and in `.scratch/quint-studio/README.md`, write the
    hand-back notes, and commit the record.
    The notes name what this ticket leaves outside the worktree, and the command that
    removes each: what QS02's launcher wrote, the data directory with its identity
    record and the maintainer's sign-in, the lock for port allocation, and the empty
    directory if it lies outside. On the record commit, run
    `git diff --name-only HEAD~1 HEAD`, which must list only this ticket and the README,
    then `just check` and `git status --short`, and report their output to the
    maintainer with the hand-back, headed by that commit, since a commit cannot quote
    its own check. If any fails, fix the cause in a new commit and run all three again.
    **Stop** before pushing or opening a pull request: both need authorisation
    (`tickets/CONVENTIONS.md` §11, "Separately authorised actions").

## Acceptance criteria

- `just studio up` refuses without either stamped install, on a host that fails the
  Rosetta preflight, on a `STUDIO_UI_PORT` that is taken, malformed or 7000, on a
  failed `lsof`, on a symlink at a hidden path, a writable subdirectory or an ancestor
  of one, on a layout over the mount budget, on a data directory whose identity record
  is missing, a symlink or another checkout's, over a machine whose input digest
  differs or whose port record disagrees with its actual mapping, stopping that machine
  if it runs, and over a machine whose completion record or extraction stamp is missing
  or stale, each with exit 1, its diagnostic and nothing of this worktree's served
  afterwards, and boots otherwise, checking the completion record and the extraction's
  stamp against the pinned AppImage's SHA-256 before `serve` and printing the host URL
  and the port line, each quoted with the token redacted. `status` exits 1 on the same
  disagreement.
- The refusal over a data directory that is not this checkout's names the way out and
  mounts nothing, `down` prints no deletion line for such a directory, and the same
  checkout's data is read back after `down`, QS02's removal recipe and `up`, each
  quoted.
- After a failed package install, and after a failed extraction, a second `up` refuses
  and `serve` never starts, even with a matching stamp put in place by hand; and a
  running machine whose `serve` is dead is not reported as running, each quoted.
- With `STUDIO_UI_PORT` unset, `up` takes the first free port of the ruled range, never
  7000, records it and uses it again for that machine. A port taken between the search
  and the boot is found before it is recorded: a searched port is searched again and
  the machine made again on the next, and a port set by hand is refused with no machine
  left, each quoted.
- The UI answers on host loopback only, from listeners that are the machine's own, with
  200 only with the token, and without it exactly the refusal QS01 claim 5 recorded: 401,
  with no redirect (approved departure 13(a)).
- No file on disk holds a token, under `ai_tmp/` included, and Verification's own search
  of its output for the token finds none.
- Two worktrees get two machines, two state directories, two data directories and two
  host ports, and one guest's data is absent from the other's, quoted; the second
  worktree's state and data outside it are shown removed before its checkout is, and
  what QS02's removal recipe leaves behind is named.
- Studio serves, signs in, scans and runs its git commands with the worktree mounted
  read-only but for the writable subdirectories, by step 3's proof and again on the
  built recipe, as the maintainer confirms.
- Studio's sign-in and projects survive `stop` and `up`, and `down` and `up`, as the
  maintainer confirms.
- The guest cannot reach host loopback or the host's LAN address, in any address family
  in which the control reached them, with the host's listeners answering before and
  after and each refusal in the machine's egress events, and can reach a public HTTPS
  host, each quoted.
- From the guest, a write to a tracked file, to `.git`, to the common git directory and
  under each ignored tree the host runs fails with the host's copy unchanged, renaming
  a writable subdirectory or an ancestor of one fails, and each hidden path lists as
  empty with its sentinel untouched on the host, each quoted. Decision 0022 and the
  page name each path the guest can read that the ruling left unhidden.
- The guest's packages are installed on a new machine from the snapshot alone, with the
  resolved version and origin of each quoted from the record, and none from a live
  mirror.
- Through the wrapper, new objects of the mounted repository land only on the machine's
  disk, nothing is redirected for another repository by a call whose subcommand is not
  an alias (approved departure 13(g)), one whose path begins as the mounted one's does
  included, a caller's own object directory is kept, and a scan's git commands on the
  built recipe each exit 0 or with the status the host's git gives for the same command
  (approved departure 13(b)), each quoted.
- A Studio session meant to change nothing changes nothing Git sees in the worktree. One
  write by Studio in a writable subdirectory, or the guest's write in its place if
  Studio has none (approved departure 13(h)), changes exactly that where Git sees the
  path, and where the ruling ignored the path it leaves Git's three views equal and is
  shown directly, by step 9's comparisons.
- `docs/how-to/run-quint-studio.md` is registered and reachable, and `just check-docs`
  passes.
- `AGENTS.md` lists `just studio` among the recipes that reach the network, and
  `just check-agents` passes.
- Each claim has its outcome recorded.
- The three checkpoints are recorded as §14's Record asks, with AP01's deltas.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit, and again after the record
  commit, as step 12 reports.

## Verification

Run from a file as one `sh` script after the commit and after step 12's
`just studio down`, so with the machine down; `set -eu` stops it at the first command
that fails. It is never run with `-x`, which would print the token. It reaches the
network (the image, the package snapshot and the guest's egress, since its `up` makes
the machine again), under the ticket's authorisation, and writes outside the worktree
only what step 6 names for `just studio up`. No pipeline carries a result: each command
writes to a file, its exit status is checked, and the file is matched exactly. A
pipeline only feeds a URL or a pattern from `printf` to the standard input of `curl` or
`grep`, so that the token is never an argument of a process, and the status checked is
that reader's (approved departure 13(c)). There is one exception to "writes to a file",
made once for each start of the machine. What `just studio status` prints while the
machine runs holds the token URL, and no file may hold a token. So `read_status` takes
that output, with `status`'s standard error, into a shell variable by one command
substitution, whose exit status `set -e` checks, and splits it in memory. `curl`'s
answers and the token search's standard error are taken into variables the same way.

```sh
set -eu
unset STUDIO_UI_PORT
git rev-parse HEAD
no_machine='<the line just studio status prints for no machine, quoted at step 6>'
port_label='<the fixed text before the number on the port line, quoted at step 6>'
range_first='<the first port of the range step 5 ruled>'
range_last='<the last port of that range>'
loopback='<the loopback addresses of QS01 claim 5, as lsof prints them, spaced apart>'
refused='<the HTTP status QS01 claim 5 recorded for a request without the token>'
location='<the redirect target QS01 claim 5 recorded for it, or empty if none>'
# The fixed text before the URL and before the publisher's pid on the lines
# scripts/studio.sh's status prints while the machine runs.
open_label='just studio: open '
pid_label='just studio: publisher pid '
stamp=.tools/quint-studio/.pachinko-stamp
out=ai_tmp/qs04/verify
mkdir -p "$out"
restore() {
    if [ -e "$out/studio-stamp" ]; then mv "$out/studio-stamp" "$stamp"; fi
}
trap restore EXIT
nl='
'

# Reads what status prints while no machine should run, its standard error with it, in
# memory, and writes "$1.txt" with everything from token= on each line cut, so that a
# machine unexpectedly up never writes its token there (approved departure 13(c)).
down_status() {
    shown=$(just studio status 2>&1)
    printf '%s\n' "$shown" | sed 's/token=.*/token=<redacted>/' >| "$out/$1.txt"
    shown=''
}

# Reads what status prints while the machine runs, its standard error with it, in
# memory: the port line into port_line, the publisher's pid into pid, the token URL
# into url and its token into token, and a copy for "$1.txt" in which every line
# that holds token= is cut off before it and any other line that holds the token is
# withheld.
read_status() {
    shown=$(just studio status 2>&1)
    port_line='' pid_line='' url=''
    port_lines=0 pid_lines=0 url_lines=0 idle=0
    old_ifs=$IFS
    IFS=$nl
    set -f
    for l in $shown; do
        case "$l" in
        "$no_machine") idle=$((idle + 1)) ;;
        "$port_label"*)
            port_line=$l
            port_lines=$((port_lines + 1))
            ;;
        "$pid_label"*)
            pid_line=$l
            pid_lines=$((pid_lines + 1))
            ;;
        "${open_label}http://127.0.0.1:"*)
            url=${l#"$open_label"}
            url_lines=$((url_lines + 1))
            ;;
        esac
    done
    token=${url#*token=}
    case "$token" in
    *[!0-9a-f]*) exit 1 ;;
    esac
    test "${#token}" -eq 64
    : >| "$out/$1.txt"
    for l in $shown; do
        case "$l" in
        *token=*) l="${l%%token=*}token=<redacted>" ;;
        *"$token"*) l='<a line that held the token, withheld>' ;;
        esac
        printf '%s\n' "$l" >> "$out/$1.txt"
    done
    set +f
    IFS=$old_ifs
    shown=''
    test "$idle" -eq 0
    test "$port_lines" -eq 1
    test "$pid_lines" -eq 1
    test "$url_lines" -eq 1
    pid=${pid_line#"$pid_label"}
    case "$pid" in
    '' | *[!0-9]*) exit 1 ;;
    esac
}

# Stops if a file under $out holds the token read_status just read. Each pattern
# reaches grep on its standard input, never as an argument, and -D skip passes
# sockets and FIFOs. The first search is the positive control: the same form finds
# the port line, which read_status wrote there.
no_token_on_disk() {
    test "${#token}" -eq 64
    rc=0
    err=$(printf '%s\n' "$port_line" | LC_ALL=C /usr/bin/grep -rqF -D skip -f - "$out" 2>&1) || rc=$?
    test "$rc" -eq 0
    rc=0
    err=$(printf '%s\n' "$token" | LC_ALL=C /usr/bin/grep -rqF -D skip -f - "$out" 2>&1) || rc=$?
    test "$rc" -eq 1
    test -z "$err"
    token=''
}

# Every listener on the port is the publisher's whose pid status printed, and the
# publisher's whole TCP listener set is exactly the loopback addresses at the port.
# "$1" names the files of this read.
listeners() {
    /usr/sbin/lsof -nP -iTCP:"$port" -sTCP:LISTEN >| "$out/$1-port.txt"
    /usr/sbin/lsof -nP -a -p "$pid" -iTCP -sTCP:LISTEN -F n >| "$out/$1-pid.txt" 2>| "$out/$1-pid.err"
    test ! -s "$out/$1-pid.err"
    grep -Fx "p$pid" "$out/$1-pid.txt"
    : >| "$out/$1-want.txt"
    set -f
    for addr in $loopback; do
        printf '%s:%s\n' "$addr" "$port" >> "$out/$1-want.txt"
        grep -F "$addr:$port (LISTEN)" "$out/$1-port.txt"
    done
    set +f
    test -s "$out/$1-want.txt"
    awk -v pid="$pid" '$NF == "(LISTEN)" { n++; if ($2 != pid) bad++ }
        END { exit !(n > 0 && bad == 0) }' "$out/$1-port.txt"
    sed -n 's/^n//p' "$out/$1-pid.txt" >| "$out/$1-names.txt"
    LC_ALL=C sort -u "$out/$1-names.txt" >| "$out/$1-names-sorted.txt"
    LC_ALL=C sort -u "$out/$1-want.txt" >| "$out/$1-want-sorted.txt"
    cmp "$out/$1-want-sorted.txt" "$out/$1-names-sorted.txt"
}

# 200 with the token, and the recorded refusal without it, through the port in $port.
# curl reads each URL on its standard input.
probe() {
    case "$url" in
    "http://127.0.0.1:$port/?token="?*) ;;
    *) exit 1 ;;
    esac
    bare="http://127.0.0.1:$port/"
    code=$(printf 'url = "%s"\n' "$url" |
        /usr/bin/curl -q -K - --noproxy '*' -sS -o /dev/null -w '%{http_code}')
    test "$code" = 200
    answer=$(printf 'url = "%s"\n' "$bare" |
        /usr/bin/curl -q -K - --noproxy '*' -sS -o /dev/null -w '%{http_code} %{redirect_url}')
    test "$answer" = "$refused $location"
}

# Control: with the machine down, status prints its no-machine line.
down_status status-down
grep -Fx "$no_machine" "$out/status-down.txt"

# Red: without the Studio stamp, up refuses and boots nothing. Its standard output,
# which would carry the token URL had it booted, is not kept.
mv "$stamp" "$out/studio-stamp"
rc=0; just studio up > /dev/null 2>| "$out/refuse-stamp.log" || rc=$?
mv "$out/studio-stamp" "$stamp"
test "$rc" -eq 1
grep -F 'just install-quint-studio' "$out/refuse-stamp.log"
down_status status-stamp
grep -Fx "$no_machine" "$out/status-stamp.txt"

# Red: a malformed port is refused and boots nothing.
rc=0; STUDIO_UI_PORT=abc just studio up > /dev/null 2>| "$out/refuse-port.log" || rc=$?
test "$rc" -eq 1
grep -F 'STUDIO_UI_PORT' "$out/refuse-port.log"
down_status status-port
grep -Fx "$no_machine" "$out/status-port.txt"

# Red: host port 7000 is refused when set by hand, and boots nothing.
rc=0; STUDIO_UI_PORT=7000 just studio up > /dev/null 2>| "$out/refuse-7000.log" || rc=$?
test "$rc" -eq 1
grep -F 'STUDIO_UI_PORT' "$out/refuse-7000.log"
down_status status-7000
grep -Fx "$no_machine" "$out/status-7000.txt"

# Green: up boots. Its standard output carries the token URL and is not kept, and
# status then prints a port of the range, never 7000, on a line of its own.
just studio up > /dev/null 2>| "$out/up.err"
read_status status-up
no_token_on_disk
printf '%s\n' "$port_line" >| "$out/port-line.txt"
port=${port_line#"$port_label"}
case "$port" in
'' | *[!0-9]*) exit 1 ;;
esac
test "$port" -ne 7000
test "$port" -ge "$range_first"
test "$port" -le "$range_last"

# Green: the listeners on that port are on host loopback only, and the publisher's.
listeners lsof

# Green: 200 only with the token, through the port status printed.
case "$refused" in
401) test -z "$location" ;;
*) exit 1 ;;
esac
probe

# Green: after a stop, up uses the same port again and Studio answers through it.
# QS01 claim 5 records when the token changes, so it is read again, and the
# listeners with the publisher's pid.
just studio stop
just studio up > /dev/null 2>| "$out/up-again.err"
read_status status-again
no_token_on_disk
test "$port_line" = "$port_label$port"
listeners lsof-again
probe
just studio down
down_status status-after
grep -Fx "$no_machine" "$out/status-after.txt"

just check
status=$(git status --short)
test -z "$status"
```

The seven placeholders are filled in before the script runs: `no_machine` and
`port_label` from step 6's quotes, the range from step 5's ruling, and `loopback`,
`refused` and `location` from QS01's hand-back. `open_label` and `pid_label` are not
placeholders: they are the fixed text before the URL and the pid on the lines
`just studio: open http://127.0.0.1:<port>/?token=<token>` and
`just studio: publisher pid <n>`, which `scripts/studio.sh` prints for a running
machine. The script unsets `STUDIO_UI_PORT`, so the green run is the search, and it
takes the port from the port line alone: the URL must carry that port and never
supplies it. The port line must be the only line `status` prints that begins with
`port_label`, and the publisher line and the URL line each the only one with its own
label, or the script stops.

No file holds the token. `up`'s standard output goes to `/dev/null`, in the refused
runs as in the green ones, so that an `up` that booted when it should have refused
writes no token URL to its log (approved departure 13(c), as the maintainer extended
it): step 7 quotes what `up` prints, redacted, and here `status` is the reader.
`read_status` holds what `status` prints on both its streams in memory, takes the URL
from the one line that begins with `open_label`, checks that its token is 64 hex
digits, and writes each line to its file with everything from `token=` on replaced
and any other line that holds the token withheld (approved departure 13(c)). It keeps
the URL in `url` and the token in `token`, which are never echoed, and it uses no
here-document, which a shell may back with a temporary file. `up`'s standard error is
kept in files, since by the design it never carries the token, and so are the refusal
logs, which hold standard error alone and are written before anything boots.
`no_token_on_disk` checks all of that after each read: it searches every file under
`ai_tmp/qs04/verify/` for the token just read, which `grep` takes on standard input
with `-D skip` (approved departure 13(c)), and stops on a match, or on any answer but
exit 1 with nothing on standard error, after the same search has found the port line
there. If it stops the script, a file there holds a token: remove
`ai_tmp/qs04/verify/` and run `just studio down` before anything else.

`listeners` takes the publisher's pid from `status`'s own line
`just studio: publisher pid <n>`, which `status` prints only after its confirmation
passed; that confirmation exits non-zero when it fails, and step 6 shows it red. Each
`grep` inside its loop is a positive control for the checks after it: every loopback
address claim 5 recorded must have its listener on the port, from the same `lsof`
output. The loop runs under `set -f`, so an address is never taken as a file pattern,
and `test -s` stops a `loopback` left empty. The `awk` line stops unless every listener
on the port is that pid's (approved departure 13(c)). The publisher's whole TCP listener
set, read as the recipe reads it with `lsof -a -p <pid> -iTCP -sTCP:LISTEN -F n`, with
nothing on standard error, must then be exactly the loopback addresses at that port, so
that no listener of the publisher's lies on another address or another port, and the
same inventory is read again after the restart, with the pid `status` prints then
(approved departure 13(c), as the maintainer extended it). The request with the token
is the positive control for the one without it, which must give exactly the recorded
answer, and `probe` makes both again after the restart, with the token read again.
`curl` reads each URL on standard input, as the recipe's own requests do: `-q` first,
so that no `.curlrc` is read, `-K -`, and `--noproxy '*'`, so that no proxy sees the
URL (approved departure 13(c)). The `case` on `refused` checks that recorded answer
independently: only 401, with `location` empty, counts as a refusal (approved
departure 13(a): the 403 QS01 claim 5 saw was AirPlay's on host port 7000, with the
machine down, and no redirect was recorded), so a 200, a 403, a redirect or a 5xx
recorded by mistake fails the script before the request is made. A refused connection
fails `curl -sS` itself.
`read_status` stops on the no-machine line, so each read while the machine runs is the
positive control for the no-machine lines. The `case` on `url` assumes the URL shape
QS01 claim 5 recorded, and the `lsof` and `awk` patterns the line shape it quoted; step
1 corrects either if it differs. If the script stops early, run `just studio down`
before running it again. Steps 3 and 6 to 9 hold the other refusals, the maintainer's
checks, the proof and the reach probes, whose output is quoted there.

## Open points

Questions the design leaves for step 5's ruling. The builder proposes an answer to each
in `ai_tmp/qs04/plan.md` and decides none.

1. **The fallbacks, if step 3 fails.** For Studio under a read-only worktree: the other
   two ways QS01's "Go or no-go" lists beside it. For the data directory: another
   storage design, or a `down` that deletes Studio's data and says so. For a path that
   must be hidden and cannot be, and for a layout over the mount budget, there is no
   fallback written here: the maintainer rules.
2. **The data directory's path, and what removes it.** Whether it lies inside QS02's
   state directory, where QS02's removal recipe would delete the sign-in with the
   machine's state and QS02's marker is its identity record, or beside it, where it
   needs the removal `down` prints and a record of its own; and, for a record of its
   own, where it lies so that the guest cannot write it, and which id it holds if
   QS02's hand-back shows none that outlives its removal recipe. That the identity is
   checked is not open.
3. **The lock every worktree shares for port allocation.** Its path is outside any
   worktree, so it is one more thing written there, which decision 0022 must name and
   something must remove. It is one for all worktrees and is removed with none of them.
   QS02's own lock is another thing: QS02's hand-back says what its removal recipe
   leaves behind for a worktree, and the notes here name that as left, with the command
   that removes it.
4. **The empty directory mounted over the hidden paths.** Where it lives, and whether
   one serves every hidden path.
5. **The Studio install's own mount.** The read-only worktree already shows
   `.tools/quint-studio/` at its own path unless `.tools/` is hidden. Whether the
   install keeps a mount at a fixed guest path, which costs one against the budget.
6. **The names of the new files** under `tools/quint-studio/`: the wrapper, the
   provisioning step, and where the snapshot timestamp is recorded.
7. **What `down` loses with the machine's disk.** The objects the wrapper keeps there
   (ruling 7) go with the machine while Studio's projects stay in the data directory.
   Step 8 has the maintainer look; if a project does not read as before, the ruling is
   the maintainer's.
8. **A machine whose provisioning failed.** The design leaves it stopped and refuses it
   until `just studio down`, by its missing completion record. Whether `up` should
   instead delete a machine it has just made when its provisioning fails, as it does
   after a collision, so that the next `up` starts from nothing.
9. **Whose listener it is.** How `up` and `status` tell this machine's publisher from
   another process: by what smolvm itself reports for a machine, which step 2 confirms
   on the day. If smolvm reports no process for it, what the confirmation rests on
   instead; and whether `status` should print the publisher, so that Verification
   could match `lsof` against it.
10. **The record of a scan's git commands.** Whether the committed wrapper keeps a
    record of each call and its exit status always, only when asked, or never, with
    Studio's own logs as the source that steps 3 and 8 then quote.
11. **The host's address families.** If step 3's control finds the guest reaching the
    host in a family that the network settings upstream documents cannot deny, there is
    no fallback written here: the maintainer rules.

## Hand-back notes

Every quote below is headed by the commit it ran at. The raw files stay in `ai_tmp/` and
are never committed. Times are UTC unless marked local. The commits are:

- `912a030cbc593c191a4060b661d8350183dac491`, the base.
- `5b7a285336616add403028934c563be5db8fecd3`, the code, committed at 2026-12-02T04:54:14Z.
- `4586644b1352f1061e9e8cb310b8b390c70b0182`, the docs, checkpoint 3's fixes and the
  ticket's departure text, committed at 2026-12-02T09:55:32Z.

So steps 3 to 6, and step 7 up to its commit, ran before `5b7a285` existed. The rest of
step 7, and steps 8 and 9, ran before `4586644`.

Quoted lines change in two ways. A token reads `<redacted>`, as every file under `ai_tmp/`
already holds it. `<machine>` stands for this worktree's machine name, which is
`pachinko-studio-` followed by the last component of
`~/Library/Caches/pachinko/smolvm/qs04-ba313c9f/`. The spelling gate (`typos`, in
`just check-docs`) misreads the bare name.

### 1. Base and branch

The worktree is `/Users/scutting/.supacode/repos/pachinko/QS04`, on
`ticket/qs04-just-studio`. Its base is `quint-studio-smolmachine` at
`912a030cbc593c191a4060b661d8350183dac491`, the merge of pull request 59, which holds
QS02 and QS03.

No file in `ai_tmp/qs04/` records step 1's check of the base, so it was read again,
read-only, on 2026-12-02:

- `git show 912a030:.scratch/quint-studio/QS01-studio-spike.md` holds
  `## Rulings after the hand-back` at its line 3306.
- The README at `912a030` holds `## The maintainer's rulings`, with ruling 10 at its line
  85.
- `git rev-parse quint-studio-smolmachine` and `git merge-base HEAD quint-studio-smolmachine`
  each print `912a030c…c491`. So the local base branch has not moved, and nothing was
  rebased. Nothing was fetched, so `origin`'s copy was not compared.

`just initialize` did not install hooks from this worktree. It printed
`Secondary worktree: skipping install-hooks.`.

The first attempt at the code commit was refused by the shebang-executable hook. So
`tools/quint-studio/provision.sh` and `tools/quint-studio/git-wrapper.sh` were made mode
0755 (`git ls-tree 4586644 tools/quint-studio/` shows `100755` for both). Their content
hashes are unchanged, and they run under `/bin/sh` explicitly (`ai_tmp/qs04/step7-index.md`).

### 2. Baseline

Run on the untouched worktree at `912a030`, no changes, between 2026-11-30 23:58 and
2026-12-01 00:00 local. The network was authorised. The logs are under
`ai_tmp/qs04/baseline/`:

```text
Ready. Next: just check.
initialize exit 0
install-smolvm: smolvm 1.37.4 is installed and matches its stamp; nothing to do.
install-smolvm exit 0
install-quint-studio: installed Quint Studio 0.3.0 (sha256 47d20dafa93dff0f465b748841d43c1555a935636e398b5ea8c383c0b72524da) into .tools/quint-studio.
install-quint-studio exit 0
All checks passed and the worktree is unchanged.
check exit 0
```

The pin matched, so upstream had not moved and no re-pin stop arose.

### 3. The facts and the amendments

**Step 1, `ai_tmp/qs04/amendments.md`.** It was read-only, at `912a030` with no tracked
change. It holds:

- every particular this ticket leaves to QS01's hand-back, each with its source;
- the version caveat: QS01 ran 0.2.11, and sign-in, a scan, Studio's git commands and
  token rotation had not been seen on the pinned 0.3.0;
- the `.gitignore` table;
- the proposed lists: `quint-specs/` writable, and `ai_tmp/`, `.claude/` and `.codex/`
  hidden;
- the mount table: 7 mounts of the budget of 12, or 8 with a separate install mount.

**Step 2, `ai_tmp/qs04/step2-findings.md`.** It used the help of smolvm 1.37.4, taken
through the launcher and saved under `ai_tmp/qs04/help/`. It found that:

- flags extend a Smolfile;
- `machine exec -d` hosts a long-lived command;
- `machine ls --json` reports the ports and the PID;
- `machine update` can change a stopped machine's ports, which the design does not rely
  on, so it takes the refusal path;
- `--auto-ports` is off by default;
- egress refusals are read with `machine egress-events`.

Those help runs made this worktree's QS02 state.

**The plan, `ai_tmp/qs04/plan.md`.** §1 to §11 are the ruled design. §12 to §18 are the
record of steps 3 and 5.

### 4. The proof

Step 3 ran under the leave recorded in section 5, at `912a030` with no tracked change. It
is recorded in plan §13, with logs in `ai_tmp/qs04/proof/log/`. In order:

- **The control**, `qs04-control`, with no denial. The guest is x86_64 at
  `100.96.0.3/30`, with gateway and resolver `100.96.0.1`. Its IPv6 is link-local only,
  with no IPv6 default route.
  - It reached host loopback through `100.96.0.1:18765`, also as `::ffff:100.96.0.1`.
  - It reached the host's LAN, `192.168.0.136:18766`, and the router, `192.168.0.1:80`.
  - It did not reach the `[::1]` listener (exit 7), the host's `en0` link-local address
    (timeout) or the metadata address (exit 7).
  - So only IPv4 reaches the host. The control was then deleted and gone from the listing.
- **The mask proof**, `qs04-masks`, with no network. `ai_tmp/`, `.claude/` and `.codex/`
  list 0 entries in the guest, each sentinel is unreadable there and intact on the host,
  and a create with `quint-specs/` absent fails with `mount source not found`.
- **The machine and the mounts.** The Smolfile key is `memory`, not `mem`. With 7 `-v`
  and `-p 7100:7000` the create succeeds, listing 7 mounts and 1 port. Nothing serves after
  the start.
- **The publisher.** `lsof` on 7100 shows `smolvm-bi` on `127.0.0.1` and `[::1]`, with
  the listing's `pid`. That settles Open point 9.
- **The read-only mount.** Every forbidden write fails with `Read-only file system`, and
  every rename fails. The host's hashes are unchanged. The guest's `quint-specs/` write is
  501:20, mode 0600, on the host.
- **The data directory.** A value written from the guest is on the host, survives a delete
  and a create, and is read back (claim 2).
- **The packages.** The indexes come from the snapshot only. There are 89 new packages,
  with names and versions equal to QS01's: 85 from `trixie/main` and 4 from
  `trixie-security`, all from the snapshot. The image held 78 (claim 11).
- **The wrapper, the reach and the lock descriptors.** Every probe went as designed. The
  host's `count-objects` was unchanged, and each refusal was in `egress-events`.
- **Probe a: a stop.** `serve` wrote the token into `<data>/instances/35.json`, on the
  host. Ruled: a tmpfs over `instances/`.
- **The first try at Studio itself: a stop.** The scan failed, because
  `codebase-memory-mcp` refuses a cache on the virtiofs data mount
  (`proof/log/diag6-cbm-cache.txt`). Ruled: the graph cache on the guest's disk. The form
  that passed was `CBM_CACHE_DIR=/root/.pachinko-studio/codebase-memory` on `serve`
  (`diag8-cbm-env.txt`).
- **The rerun of Studio itself: passes.** The maintainer was still signed in, and one scan
  ran to its end. The wrapper's record held 3375 calls in the rerun. Every non-zero exit
  is one the host gives too: `merge-base HEAD @{upstream}` 128, and
  `ls-files --error-unmatch -- quint-specs/quint.lock` 1. There was no `Read-only`, EROFS,
  EACCES or `Permission denied` in Studio's logs, and Studio wrote nothing in
  `quint-specs/`. On 0.3.0 a restart rotates the token: the old one answers 401 and the
  new one 200.
- **The end of step 3.** The three proof machines were deleted, and the listing was `[]`.
  The proof's data directory was removed after its device, inode and one-filesystem
  checks, and was then absent. The sentinels, the probe and `.tools/studio-empty/` were
  removed, `git status --short` was empty, and no listener remained.
  - `/private/tmp` gained `powerlog`, which macOS's power logging made. It was named and
    left alone.
  - The launcher's state for this worktree stays, with its lock entry and its link.

Step 5's rerun on the ruled Smolfile is plan §18, as `qs04-proof2` with
`~/Library/Caches/pachinko/studio-proof2-qs04/` and no sign-in, at `912a030` with no
tracked change:

- smolvm accepts `deny_cidrs = ["127.0.0.0/8", "::/0"]`. The guest received 89 packages
  again, all from the snapshot.
- Every IPv4 address the control reached is refused (exit 7) and listed in
  `egress-events`, and public IPv4 HTTPS answers 200.
- The IPv6 deny's effect could not be observed. The guest has no IPv6 route beyond
  `fe80::/64`. Its IPv6 attempts fail at once (exit 7), or time out for the host's
  link-local address (exit 28), and none is in `egress-events`.
- Everything was then removed. `/private/tmp` gained `x`, a file of the user's made before
  the create. It was named and left alone.

### 5. Ruling

**Step 3's leave** (plan §12; the answers to `ai_tmp/review/QS04-1/request-3.md`,
verbatim):

- leave: "Grant as written (Recommended)";
- Q3, the common git directory's current contents readable: "Accept (Recommended)";
- Q4, the token's way to the browser: "pbcopy + private window (Recommended)";
- Q6, Rosetta's share within "no mount": "Yes, within 'no mount' (Recommended)".

**The rulings at step 3's two stops** (plan §13, verbatim):

- At probe a: "tmpfs over instances/ (Recommended)".
- At the scan: "Graph cache on guest disk (Recommended)".

**Step 5** (plan §17, on `ai_tmp/qs04/ruling-brief.md`). Plan §17 reads "Every answer was
the brief's "(Recommended)" option except where noted", and it notes no exception:

1. **Writable list.** `quint-specs/`, made by `up`. If no Studio action writes there,
   step 9's guest probe stands in (13(h)).
2. **Hidden list.** `ai_tmp/`, `.claude/` and `.codex/`. `up` refuses a `W/.cache`, and
   everything else is readable, later contents included.
3. **`.claude/` and `.codex/`** are hidden whole.
4. **`up` refuses a root `.env` or `.env.*`** other than `.env.example`.
5. **Ports.** `up` searches 7100 to 7199. `STUDIO_UI_PORT` takes 1024 to 65535 but not
   7000, and is never searched around. A machine reuses its recorded port, or `up`
   refuses.
6. **Paths.**
   - `~/Library/Caches/pachinko/studio/<name>-<hash>/{data/,identity}`;
   - `~/Library/Caches/pachinko/studio/ports.lock`;
   - `W/.tools/studio-empty/`.
7. **IPv6.** `"::/0"` is added to `deny_cidrs`, and the guest-side canary is kept.
8. **The graph cache.** Both the in-guest bind mount and `CBM_CACHE_DIR` are kept.
9. **A non-empty `instances/`.** The refusal prints the recovery.
10. **Hand edits** to a Studio machine are unsupported, with `down` then `up` as the way
    back.
11. **A refusal that cannot stop a serving machine** is a departure, with no retry.
12. **Open points 1 and 5 to 10**, and the smaller choices, are accepted.
13. **Departures (a) to (i)** are approved. They are listed in section 14.
14. **The second worktree** `/Users/scutting/.supacode/repos/pachinko/QS04-second` is
    granted. QS02's leftover lock entry is removed by hand once its worktree is gone. The
    maintainer asked whether a utility could do this; that is Open point 1.
15. **One `just smolvm-purge`** on this worktree's state, at step 7.
16. **Leave (a) to (d):**
    - (a) step 9's two git-directory write probes;
    - (b) step 9's control rerun, if the network differs;
    - (c) the `qs04-proof2` rerun;
    - (d) step 6's faults 17 and 20.

**At step 8**, after the first provider sign-in failed, the maintainer said: "try
restarting the vm. This auth method has worked before." (`ai_tmp/qs04/step8-index.md`).

Checkpoint 3's rulings are in section 13.

### 6. Claims

Most of the live evidence for steps 6 to 9 predates checkpoint 3's fixes. Section 13 says
what was run again after them, and section 15's Verification ran at `4586644`.

| # | Outcome |
| --- | --- |
| 1 | Holds. At `4586644` (Verification), `lsof` on port 7100 lists `smolvm-bi` on `127.0.0.1:7100` and `[::1]:7100` only. That is the pid `status` printed as the publisher, and its whole TCP listener set; the same holds after a stop and an `up`. Step 7 showed the same on a machine made after the purge (logs 166, 167). |
| 2 | Holds. Step 3 read back a value after the machine was deleted and made again. Step 7 read a value back after `down`, `just smolvm-purge` and `up` (logs 163, 165). At step 8 the maintainer confirmed the sign-in and project after `stop` and `up`, and the sign-in, provider, project and scan after `down` and `up`. |
| 3 | Holds for IPv4. The control found that only IPv4 reaches the host. At step 9 every guest-side address it found was refused, each refusal was in `egress-events`, the listeners answered before and after, and `https://example.com/` answered 200 (logs 187 to 190). The `"::/0"` deny was accepted, but its effect was not observed: the guest has no IPv6 route. |
| 4 | Holds, by approved departure 13(h), because the maintainer knows no Studio action that writes `quint-specs/`. The three views were equal before and after a session meant to change nothing. The guest's write in `quint-specs/` then changed exactly that path. See section 9 for the untracked-view bug. |
| 5 | Holds. The guest asked for mode 0640 and the host shows `501 20` and mode 640, with `id -u` 501; a create at the worktree root fails with `Read-only file system` (logs 192 to 194). The host-side `ls` and `id -u` are in `step9-index.md` only, with no raw log. |
| 6 | Holds. There are two machine names, two state directories, two data directories, two identity records and ports 7100 and 7101, and the value is absent from the second worktree's data and guest (logs 174, 176). Log 175 is void; see section 13. |
| 7 | Holds. At step 9, writes to the tracked `Justfile`, to `.git`, into the common git directory and under each ignored tree failed `Read-only file system`, and renames failed; each hidden path listed 0 entries (log 195). `s9/host-absent.sh` exited 0 before and after; that is in `step9-index.md` only. Step 3 showed the sentinels. |
| 8 | Holds. The digest change, the missing record and the Smolfile byte were each refused with the machine stopped (runs 004 to 006) and running (runs 017 to 025, after the `status` fix). A missing or other-digest extraction stamp was refused, with `serve` never started (runs 048, 049). |
| 9 | Holds. Step 3's rerun, and step 8 on the built recipe, are both confirmed by the maintainer (section 9). |
| 10 | Holds for the first boot, the next port, reuse and the changed record (runs 001, 002, 040 to 042, 060 to 063). A collision was found at the start, searched (9a) and hand-set (9b), and at the confirmation (9c2). Nothing exercised a collision during the wait: 9d, optional in plan §16 E, was not run. |
| 11 | Holds. Step 7's new machine recorded 167 packages: 78 from the image, 85 from `debian/20261125T230000Z` and 4 from `debian-security/20261125T230000Z` (logs 168, 170). The whole record is quoted at log 198, from the machine step 8's `down` and `up` made new. |
| 12 | Holds, within approved departures 13(b) and 13(g). The scan made 3979 calls. Its only non-zero exits were `ls-files --error-unmatch` 1 and `merge-base HEAD @{upstream}` 128 ×3, and the host gives the same (logs 182, 183). The step 9 probes are in log 196. An alias bypasses the wrapper, which is section 9's finding. |
| 13 | Holds. Step 3 used 7 mounts of 12, and `up` refuses 13 (`tests/out-pre/19-over-budget.txt`, fix 3's rerun). |
| 14 | Holds. The identity record was refused four ways, and `down` printed no deletion line (fix 3's rerun). Step 7 read the value back after the purge (log 165). |
| 15 | Holds. A failed package install and a failed extraction were each followed by a second refused `up` (runs 051, 052, 055, 057). A hand-written matching stamp was refused (logs 160 to 162, run 058), and a killed `serve` was restarted (log 146, run 027). |

### 7. What landed

**`5b7a285`, the code:**

- `tools/quint-studio/Smolfile`, with `memory`, `block_private` and
  `deny_cidrs = ["127.0.0.0/8", "::/0"]`;
- `tools/quint-studio/provision.sh`;
- `tools/quint-studio/git-wrapper.sh`, installed as the guest's `/usr/bin/git`;
- `tools/quint-studio/snapshot.txt`, which holds `20261125T230000Z`;
- `scripts/studio.sh`, which provides `up`, `status`, `stop` and `down`;
- `studio *args` in the `Justfile`.

**`4586644`, the docs, checkpoint 3's fixes and the ticket text:**

- the new page `docs/how-to/run-quint-studio.md`, with its entries in `docs/manifest.yml`
  and `docs/README.md`;
- decision 0022's Consequences;
- the 0021 and `docs/reference/quality-gates.md` clauses, departure 13(k);
- `docs/explanation/security-model.md`, `docs/how-to/develop-locally.md`,
  `docs/reference/commands.md`, `docs/reference/configuration.md` and
  `docs/project/repository-map.md`;
- `AGENTS.md`: the network list, and the authority sentence, departure 13(j);
- checkpoint 3's changes to `scripts/studio.sh`;
- this ticket's departure text, departure 13(i).

`.gitignore` is unchanged: by ruling 1, Git sees what is written in `quint-specs/`.
`git diff --stat 912a030 4586644 -- crates` prints nothing.

### 8. Refusals, red and green

No red run of the refusal harness before the script existed is recorded: the builder ran
nothing live (`ai_tmp/qs04/build-report.md`). Each refusal below is red, and each boot is
green. On its first green run, the harness caught `/bin/chmod 0555 -- "$E"`, which macOS
reads as a file `--`, and the lead fixed it (`ai_tmp/qs04/step6-index.md`).

**Step 6, at `912a030` with uncommitted changes.** These runs predate `5b7a285`. The run
files are in `ai_tmp/qs04/runs/`, and each records its exit. Each of the 29 runs from 001
to 092 that printed a URL also records a token search over `ai_tmp/`, and all 29 read
`grep exit 1 (1 = none)`. Every message quoted from these runs is still in `4586644`'s
`scripts/studio.sh` or `tools/quint-studio/provision.sh`, found by a grep of its fixed
text on 2026-12-02.

- The first boot and `status` (runs 001, 002):

  ```text
  just studio: open http://127.0.0.1:7100/?token=<redacted>
  just studio: port 7100
  just studio: machine <machine> running
  just studio: publisher pid 60604
  ```

- Claim 8, the digest, running (runs 017 and 018, after the lead's fix that makes
  `status` print the machine line first). Runs 003 to 016 predate that fix, and the
  running cases were run again as 017 to 025:

  ```text
  just studio: <machine> was made from other inputs than this up's (/Users/scutting/Library/Caches/pachinko/smolvm/qs04-ba313c9f/.pachinko-studio-digest records another digest or machine); run just studio down, then just studio up, which rebuilds it and keeps Studio's data
  just studio: stopped <machine>
  just studio: machine <machine> stopped
  ```

- Claim 8, the stamp (runs 048, 049), each exit 1:

  ```text
  just studio: the guest's extraction stamp is missing; run just studio down, then just studio up
  just studio: the guest's extraction stamp differs from the pinned SHA-256; run just studio down, then just studio up
  ```

- Claim 15: a failed install (run 051), its second `up` (run 052), and then the digest once
  the fault was removed (run 053). Run 055 is a failed extraction. Its fault's first
  restore failed on mode 0555, so the second `up` refused on `--check` (run 056). It was
  restored properly and run again (run 057). Then a stamp was written by hand (logs 160
  to 162, run 058):

  ```text
  provision: apt-get install exited 100
  provision: step install failed (exit 1); no completion record written
  just studio: the guest's completion record is missing or is not for this digest (provisioning did not finish); run just studio down, then just studio up
  ```

- Claim 15, `serve` killed (log 146, then run 027, exit 0, with a 200 and `401 []`):

  ```text
  just studio: <machine> runs, but Studio does not answer on port 7100 as it should (curl exit 56: curl: (56) Recv failure: Connection reset by peer
  000 ); stopping it to start it again
  ```

- Claim 10, the record changed to 7150: `status` exits 1 (run 040), `up` exits 1 and stops
  the machine (run 041), and the restored record serves again (run 042):

  ```text
  just studio: <machine> runs but fails its confirmation (mismatch): /Users/scutting/Library/Caches/pachinko/smolvm/qs04-ba313c9f/.pachinko-studio-port says port=7150, but <machine> is mapped to 7100; run just studio down, then just studio up
  ```

- Claim 10, the next port and reuse (runs 060 to 063): `just studio: port 7101` from `up`,
  the same line from `status`, and 7101 again after `stop` and `up`.
- Claim 10, the collisions:
  - 9a (run 065, exit 0) was searched: a collision at the start, the machine deleted, then
    `creating … on port 7101` and serving.
  - 9b (run 068, exit 1) was hand-set, and was met at the start (13(d)).
  - 9c2 (`runs/c9c2-up.err`, `c9c2-up.out` exit 1) bound on the phase marker
    (`faults/collide-9c2.log`).

  ```text
  just studio: port 7100 is held by another process (pid 25049 (.pixi/envs/default/bin/python)): a collision at start, not a failure of <machine>
  just studio: port 7150 is held by another process (pid 43821 (.pixi/envs/default/bin/python)): a collision at confirmation, not a failure of <machine>
  just studio: STUDIO_UI_PORT=7150 is held by pid 43821 (.pixi/envs/default/bin/python); free it, or set STUDIO_UI_PORT to another port
  ```

- Rows 1c, 1d, 1e, 17, 18 and 20 (runs 028 to 039, 043 to 046):
  - a missing completion record on a running machine;
  - the stamps aside while running;
  - the busy launcher lock, giving "may still be serving";
  - a mount added by hand, refused at `attest` as `has mounts 8, not 7`;
  - `status` with the state link gone, or with `.tools/quint-studio.lock` gone.

  Each refusal exits 1. The next `up` serves, after a `just studio stop` for 1d and 1e.

**After checkpoint 3's fixes: the harness reruns.** These ran at `5b7a285` with
uncommitted changes: checkpoint 3's fixes, whose `scripts/studio.sh` is byte-equal to
`4586644`'s (a `cmp` on 2026-12-02). They were run after `just studio down` (run 091).

`ai_tmp/qs04/fix3/refusals-pre.txt` and `refusals-identity.txt`:

```text
passed 23, failed 0
pre exit 0
passed 7, failed 0
identity exit 0
```

Their outputs, `ai_tmp/qs04/tests/out-pre/` and `out-identity/`, are those reruns. Step
6's own outputs there were overwritten. Each case also checks that `status` then prints
the no-machine line, and each identity case that `down` prints no deletion line. Selected
lines, each from a run that exits 1, apart from the usage cases, which exit 2:

```text
usage: just studio up|status|stop|down
just studio: smolvm is not installed as tools/smolvm/smolvm.txt pins it (above); run just install-smolvm
just studio: Quint Studio is not installed as tools/quint-studio/studio.txt pins it (above); run just install-quint-studio
just studio: Rosetta is not installed (/Library/Apple/usr/libexec/oah/RosettaLinux/rosetta-absent-qs04 is absent); smolvm does not refuse to make an amd64 machine without it (QS01 claim 3), so up refuses first. Install Rosetta (softwareupdate --install-rosetta), then run just studio up again
just studio: STUDIO_UI_PORT=7100 is taken by pid 28229 (/Users/scutting/.supacode/repos/pachinko/QS04/.pixi/envs/default/bin/python); free it, or set STUDIO_UI_PORT to another port
just studio: STUDIO_UI_PORT is 80, not a port from 1024 to 65535 other than 7000 (Studio's own port in the guest); set it to one, or unset it
just studio: STUDIO_UI_PORT is 70000, not a port from 1024 to 65535 other than 7000 (Studio's own port in the guest); set it to one, or unset it
just studio: STUDIO_UI_PORT is 'abc', not a decimal port number from 1024 to 65535 (other than 7000); set it to one, or unset it to have a port of 7100-7199 searched
just studio: STUDIO_UI_PORT is 7000, not a port from 1024 to 65535 other than 7000 (Studio's own port in the guest); set it to one, or unset it
just studio: lsof: the port read with lsof (/usr/bin/false) failed: exit 1, 0 bytes on its standard error; up cannot tell which ports are free, so it stops here
just studio: /Users/scutting/.supacode/repos/pachinko/QS04/.codex is a symbolic link, where the machine mounts a directory; remove the link itself, not its target, then run just studio up again
just studio: /Users/scutting/.supacode/repos/pachinko/QS04/quint-specs is a symbolic link, where the machine mounts a directory; remove the link itself, not its target, then run just studio up again
just studio: the layout needs 13 mounts, over the budget of 12 that QS01 claim 16 found for these network settings (decision 0022); shorten the writable or hidden list, then run just studio up again
just studio: the worktree holds .env.qs04-fault at its root, which the guest could read and send out (decision 0022); move it out of the worktree, then run just studio up again (one made while Studio runs is readable at once)
just studio: /Users/scutting/.supacode/repos/pachinko/QS04/.cache exists, and the guest could read whatever a tool caches there (decision 0022); move it out of the worktree, then run just studio up again
```

- The `lsof` that is absent is refused with the same `up cannot tell which ports are
  free` wording, not the taken-port message.
- The ancestor case (`18-symlink-ancestor.txt`) names `quint-specs` again; plan §5 row 6c
  says why (section 14).
- The identity cases name the record's path and id, then the way out, for example
  `03-identity-missing.txt`:

  ```text
  just studio: /Users/scutting/Library/Caches/pachinko/studio/qs04-ba313c9f, Studio's data directory for this worktree's path, cannot be used: its identity record /Users/scutting/Library/Caches/pachinko/studio/qs04-ba313c9f/identity is missing. Nothing is mounted from it, and it is never adopted without a valid record. If the checkout its record names is gone, delete /Users/scutting/Library/Caches/pachinko/studio/qs04-ba313c9f yourself: it holds that checkout's sign-in and every Studio project, and just studio never deletes it. If /bin/ls -la '/Users/scutting/Library/Caches/pachinko/studio/qs04-ba313c9f' shows no data/ in it (an up interrupted while making it), nothing is in it to lose: remove it with /bin/rm -rfx -- '/Users/scutting/Library/Caches/pachinko/studio/qs04-ba313c9f', then run just studio up again
  ```

- The hard link under the data directory (run 092, exit 1) gives a copy-to-break command
  (ruling 5). The printed command was run by hand and exited 0, leaving both names with 1
  link (`ai_tmp/qs04/fix3-index.md`):

  ```text
  just studio: /Users/scutting/Library/Caches/pachinko/studio/qs04-ba313c9f/data/qs04-hl-a has 2 links: the guest writes there, and a hard link would let it write the same file at its other names; break the link by making this name a copy of its own, keeping every other name: /bin/cp -p /Users/scutting/Library/Caches/pachinko/studio/qs04-ba313c9f/data/qs04-hl-a /Users/scutting/Library/Caches/pachinko/studio/qs04-ba313c9f/data/qs04-hl-a.copy && /bin/mv /Users/scutting/Library/Caches/pachinko/studio/qs04-ba313c9f/data/qs04-hl-a.copy /Users/scutting/Library/Caches/pachinko/studio/qs04-ba313c9f/data/qs04-hl-a, then run just studio up again
  ```

- `ai_tmp/qs04/tests/wrapper.sh` passed 18 and failed 0.

**Step 7, the purge and the second worktree.** Runs 074 to 077 and logs 163 to 170 ran at
`912a030` with uncommitted changes, before the commit. The second worktree's, from log 171
and run 078 on, ran at `5b7a285`.

- Log 164 (`just smolvm-purge`, exit 0), then run 076, the no-machine line:

  ```text
  smolvm launcher: removed the state link /tmp/pachinko-smolvm-ba313c9f
  smolvm launcher: removed the state directory /Users/scutting/Library/Caches/pachinko/smolvm/qs04-ba313c9f
  smolvm launcher: kept the lock entry /Users/scutting/Library/Caches/pachinko/smolvm/qs04-ba313c9f.lock
  ```

- Run 077 made the machine again (`creating … on port 7100`, then 200 and `401 []`). Log
  165 read back `7bf5c8801e2744b4`, and log 169 shows the same value in the host's data
  directory.
- Log 166, `lsof -nP -iTCP:7100 -sTCP:LISTEN`, exit 0:

  ```text
  smolvm-bi 58450 scutting    5u  IPv4 0xdd80001afd8c88b1      0t0  TCP 127.0.0.1:7100 (LISTEN)
  smolvm-bi 58450 scutting   10u  IPv6 0xee3df45c1c707dd1      0t0  TCP [::1]:7100 (LISTEN)
  ```

  Log 167 printed `just studio: publisher pid 58450`. Its command pipes `status` through
  `grep -v token=`, which hides `status`'s exit. Its conclusion holds, because `status`
  prints that line only after `confirm` passes.
- Log 170, the package origins:

  ```text
        4 http://snapshot.debian.org/archive/debian-security/20261125T230000Z
       85 http://snapshot.debian.org/archive/debian/20261125T230000Z
       78 image
  ```

- The second worktree (logs 171 to 180, run 078):
  - `HEAD is now at 5b7a285 Add just studio: Quint Studio in the project's machine (QS04)`;
  - `initialize` skipped `install-hooks`;
  - `status` gave the no-machine line;
  - `up` took port 7101;
  - log 174 shows the names, state directories, data directories, identity ids and port
    records differing, with `host data file in second:` `absent`;
  - log 176 shows `absent in guest`;
  - its `down` printed its guarded line (log 178), and its purge removed the link and the
    state directory and kept its lock entry (log 179);
  - `git worktree remove` exited 0 (log 180).

  The guarded line's own run and the lock entry's `rm` were run by hand and were not
  recorded by `rec`. `ai_tmp/qs04/step7-index.md` records each as exit 0, with the data
  directory and the lock entry then absent. The `test ! -L` and `test ! -e` results are
  recorded the same way, in the index and not in a log.

**At `5b7a285` with uncommitted changes, the last hand checks.**

- **Log 198**, from the guest of the machine run 086 made:
  - §16 K green: `exit 0`, and `cmp with packages.txt exit 0`.
  - §16 K red, then claim 11's whole record of 167 lines:

    ```text
    provision: a Get: line not from the snapshot: Get:31 http://snapshot.debian.org/archive/debian/20261125T230001Z trixie/main amd64 curl amd64 8.14.1-2+deb13u7 [270 kB]
    provision: the apt log /tmp/qs04-apt-red.log fetched from outside the snapshot 20261125T230000Z
    exit 1 (non-zero expected)
    ```

  - Its §16 I part is void: command substitution stripped the name to `\n\nx`.
- **Log 199**, §16 I again: `entries by find -printf x: 1`, against
  `lines by ls | wc -l (the naive form, for contrast): 3`.

### 9. The maintainer's checks

**Step 3, Studio itself.** See section 4.

**Step 8, at `5b7a285`.** The URL reached the browser by `pbcopy`, 94 bytes, never
printed, and the clipboard was emptied after each use (`ai_tmp/qs04/step8-index.md`).
Each question that handed over the URL asked the maintainer to open it in a private
window; whether one was used, as 13(e) asks, is not recorded.

- **The first attempt, on step 7's machine.** The Quint sign-in worked, the project
  opened, and about 890 git calls all exited 0. The AI provider's sign-in failed.
  `runs/s8-serve-log-before-restart.txt` holds 10 lines of
  `[loops] auth.login failed ((unsorted)) after …`, each about 170 ms. No egress was
  denied, and the guest reached the providers' hosts.
  - The OAuth-callback idea is an inference that was never confirmed: loops names
    `localhost:1455/auth/callback`, and `xdg-open` is absent in the guest.
  - The maintainer said to restart (section 5). After `stop` and `up` (runs 080, 081), the
    provider sign-in worked and one scan ran to its end, with 0 `auth.login` failures in
    `serve.log`.
  - The cause was not found (Open point 3).
- **The scan's git calls** (`runs/s8-scan-git-calls.txt`, 05:56:12Z to 06:35:58Z):
  3979 lines, each in the record's form.
  - Exit counts: `rc=0` 3975, `rc=1` 1, `rc=128` 3. Redirect counts: `redirect=yes` 3822,
    `redirect=no` 157. These were counted again with `awk` on 2026-12-02.
  - The non-zero exits, each with the host's own status beside it, from a host checkout
    that is equivalent, not the guest's identical repository. The `merge-base` calls ran
    in `/tmp/loops-workspace-*/QS04`:

    ```text
    2026-12-02T05:56:13Z rc=1 redirect=yes cwd=/opt/quint-studio/squashfs-root/usr args: [-C] [/Users/scutting/.supacode/repos/pachinko/QS04] [ls-files] [--error-unmatch] [--] [quint-specs/quint.lock]
    2026-12-02T05:59:26Z rc=128 redirect=no cwd=/opt/quint-studio/squashfs-root/usr args: [-C] [/tmp/loops-workspace-QMiHqh/QS04] [merge-base] [HEAD] [@{upstream}]
    error: pathspec 'quint-specs/quint.lock' did not match any file(s) known to git
    # exit 1
    fatal: no upstream configured for branch 'ticket/qs04-just-studio'
    # exit 128
    ```

  - The writes were made only in the guest's own repositories, with `redirect=no`. After
    the scan the host's `git status --short` was empty.
  - Every record line parses, which is half of plan §16 O. The other half, a search of
    Studio's logs for `cannot write the call record`, is not recorded.
- **Persistence.**
  - After `stop` and `up` (runs 083, 084), the maintainer confirmed Studio was signed in
    with the project listed.
  - After `down` and `up` (runs 085, 086, `creating`), the maintainer said all read as
    before: the sign-in, the provider, the project and the scan.
- **Ruling 1.** The maintainer knows no Studio action that writes `quint-specs/`, so step
  9's guest probe stands in (13(h)).
- **Plan §16 N** (log 184): `find exit 0`, with a count of `0` hard links under
  `S/data`.

**Step 9, at `5b7a285`.** The views in `ai_tmp/qs04/s9/` show no tracked change.

- **Claim 3's network was unchanged from step 3** (logs 185, 186: `nameserver 100.96.0.1`,
  `gw hex 01006064`), so the control did not run again.
- **Log 188, from the guest:**

  ```text
  http://100.96.0.1:18765/                                curl: (7) Failed to connect to 100.96.0.1 port 18765 after 4 ms: Could not connect to server
  http://192.168.0.136:18766/                             curl: (7) Failed to connect to 192.168.0.136 port 18766 after 3 ms: Could not connect to server
  http://[fe80::188e:bd34:be48:ed5d%25eth0]:18769/        curl: (28) Connection timed out after 5003 milliseconds
  https://example.com/                                    200 curl exit 0
  ```

  Every other host address failed with exit 7. `host.docker.internal -6` failed with exit
  6, since it has no AAAA record. The guest's IPv6 routes are `fe80::/64` and `ff00::/8`
  only. Logs 187 and 189 show all four listeners answering before and after. Log 190 lists
  each IPv4 refusal; the IPv6 attempts are not listed.
- **Claim 4.**
  - `before-session` and `after-session` are empty, and `cmp` of each pair exited 0
    (`step9-index.md`).
  - The guest's write is log 191 (`rc=0`).
  - `s9/after-write.status` holds `?? quint-specs/qs04-claim4-write`, and
    `after-write.untracked` holds its SHA-256 line. `after-write.diff` is empty.
  - The file was removed on the host, after which the status was empty.
  - A bug, `</dev/null` on `xargs`, emptied the untracked view. It was fixed before
    `after-write`. The two earlier views were right only because no untracked file existed
    then, which their empty status shows.
- **Claim 5** (logs 192 to 194):

  ```text
  create in quint-specs rc=0
  chmod 0640 rc=0
  guest view: 0:0 640 (guest id -u 0)
  /usr/bin/sh: 1: cannot create /Users/scutting/.supacode/repos/pachinko/QS04/qs04-owner-probe: Read-only file system
  ```

- **Claim 7** (log 195): the writes failed, and the hidden paths were empty:

  ```text
  create in common git dir                                   failed: /usr/bin/sh: 1: cannot create /Users/scutting/projects/pachinko/.git/.qs04-ro-probe: Read-only file system
  rename worktree root                                       failed: mv: cannot move '/Users/scutting/.supacode/repos/pachinko/QS04' to '/Users/scutting/.supacode/repos/pachinko/QS04-renamed': Device or resource busy
  ai_tmp                                                     entries=0
  .claude                                                    entries=0
  .codex                                                     entries=0
  ```

- **Claim 12** (log 196): the redirects are as designed:

  ```text
  new object on machine disk: /root/.pachinko-git-objects/16/9b2035e8dee14a1b502295789075d25ffcfe8c
  not in G/objects
  host object read: commit 5b7a285
  prefix repo not redirected
  caller's own object directory kept
  qs04-new not redirected
  ```

  `count-objects` on the host was equal before and after; that is in `step9-index.md`
  only.
- **Aliases bypass the wrapper.** This is outside claim 12's bound, under 13(g). The
  plan predicted that a shell alias's object lands in the named guest repository; that
  prediction was wrong. Logs 196 and 197:

  ```text
  ALIAS OBJECT IN REDIRECT DIR
  alias object not in G
  /usr/lib/git-core/git
  GIT_OBJECT_DIRECTORY=/root/.pachinko-git-objects
  ```

  Inside an alias, git puts `/usr/lib/git-core` first on `PATH`, so the child `git` is the
  real binary. That child is not the wrapper and is not recorded, and it inherits the
  redirect. Nothing reached the host's read-only `G`.
- **The maintainer's session** for claim 4 used the URL by `pbcopy`, cleared after.
- **`just check` while Studio ran** (`runs/s9-just-check.txt`) ends with
  `All checks passed and the worktree is unchanged.` and `just check exit 0`. Whether the
  tree had uncommitted changes then is not recorded.

### 10. What is left outside the worktree, and its removal

Verification ended with `just studio down`, so no machine exists.

**This worktree's QS02 state:**

- **The state directory** `~/Library/Caches/pachinko/smolvm/qs04-ba313c9f/`, holding the
  pulled image. `down` has already deleted the machine and `up`'s two records. Removed
  by `just smolvm-purge`, run in this worktree.
- **The state link** `/tmp/pachinko-smolvm-ba313c9f`. Removed by the same
  `just smolvm-purge`.
- **The lock entry** `~/Library/Caches/pachinko/smolvm/qs04-ba313c9f.lock`. No tool removes
  it. As ruling 14's answer allows, remove it by hand only once this worktree is gone,
  while no pachinko smolvm command runs:
  `/bin/rm -- ~/Library/Caches/pachinko/smolvm/qs04-ba313c9f.lock`.

**Studio's data directory** `~/Library/Caches/pachinko/studio/qs04-ba313c9f/`. It holds
`identity` and `data/`, with the maintainer's Quint sign-in, the AI provider's keys, the
project and its scan, `bin/quint-loops` and the telemetry files. `just studio` never
deletes it. The guarded line Verification's last `down` printed, `ai_tmp/qs04/verify/run.txt`
at `4586644`:

```text
just studio: kept Studio's data directory /Users/scutting/Library/Caches/pachinko/studio/qs04-ba313c9f (the sign-in and every project); the line below deletes it, and just studio never runs it. Run it only now, before any later just studio up: up reuses this directory, so the line would then delete the sign-in and projects that up serves
[ "$(/usr/bin/stat -f '%d %i' '/Users/scutting/Library/Caches/pachinko/studio/qs04-ba313c9f')" = '16777234 76893823' ] && [ "$(/usr/bin/stat -f '%d %i' '/Users/scutting/Library/Caches/pachinko/studio/qs04-ba313c9f/data')" = '16777234 76893827' ] && /usr/bin/find -x '/Users/scutting/Library/Caches/pachinko/studio/qs04-ba313c9f' -type d -exec /bin/chmod u+rwx {} + && /bin/rm -rfx -- '/Users/scutting/Library/Caches/pachinko/studio/qs04-ba313c9f'
```

That line holds only while no `just studio up` has run since. After a later `up`, run
`just studio down` again and use the line it prints.

**The port lock** `~/Library/Caches/pachinko/studio/ports.lock`, which every worktree
shares. No tool removes it. Remove it by hand while no `just studio` runs:
`/bin/rm -- ~/Library/Caches/pachinko/studio/ports.lock`.

**The parents.**

- QS04's `up` made `~/Library/Caches/pachinko/studio/`. Once no worktree's directory and
  no `ports.lock` is left in it, remove it with `/bin/rmdir ~/Library/Caches/pachinko/studio`,
  as the page says.
- `~/Library/Caches/pachinko/smolvm/` and `~/Library/Caches/pachinko/` are QS02's. They
  stay until removed by hand (decision 0022).

**Inside the worktree**, and gone with it: `.tools/studio-empty/` and QS02's
`.tools/smolvm-state-id`.

**The maintainer's to revoke** on the account side: the Quint session and the AI
provider's registrations made at steps 3 and 8.

**Already removed:**

- the second worktree and everything it made: its machine, state directory, state link,
  data directory and lock entry, and its checkout and its entry under `G/worktrees/`
  (step 7; section 8);
- step 3's proof data directory and step 5's `studio-proof2-qs04/`, with their machines
  (plan §13, §18).

`/private/tmp`'s `powerlog` and `x` are not this ticket's.

### 11. Checkpoint 1 record

**The reviewer.** Codex Sol, read-only, with two lenses, conformance and breakage. It
replaced the `gpt-6-astra` that §14 and AP01 print, as this ticket's delta says. Each
log's header reads `OpenAI Codex v0.172.0`, `model: gpt-6.2-sol`, `sandbox: read-only` and
`reasoning effort: medium`, so AP01's fallback to a Claude subagent was not used for any
lens, at this checkpoint or the next two.

It ran over the leave request, `ai_tmp/review/QS04-1/request.md`, which is plan §10 with
§7 as an annex. The raw files are in `ai_tmp/review/QS04-1/`. Triage was a separate
subagent, which also applied the fixes.

**Round 1** (`verdicts.md`). There were 23 ids: 23 valid, 3 of them only in part, and 0
wholly invalid, giving 16 distinct issues. The severity is triage's.

| Ids | Severity | Verdict and reason |
| --- | --- | --- |
| C1, B2 | high | Valid. The token URL lands in the browser's history, the clipboard and a cookie shared across ports, which the request omitted. |
| C2 | medium | Valid. The optional purge went beyond step 3. It became "No purge in step 3". |
| C3, B4 | medium | Valid. The `/tmp` alias row had neither a removal nor a reason it stays. A new `ks-*` entry became a stop. |
| C4 | medium | Valid. The state directory's digest record was not excluded. |
| C5 | medium | Valid. The write probe into `G` would land on the host if the read-only mount failed, and no path or removal was named for it. |
| C6, B6 | medium | Valid. The proof data directory's absence was not bound to its creation, and was not checked again before `rm -rf`. |
| C7, B7, B8's `.env` part | medium | Valid. The masks were stated as fact before they were proved, and root `.env*` was checked only by the future `up`. |
| C8, B8's git part | medium | Valid in part. Q3's proposed guidance was too narrow. |
| C9, B9 | medium | Valid. The control's reach was overstated, and its router and metadata probes were not disclosed. |
| C10, B10 | high | Valid. A bare `machine stop` targets `default`, and there was no cleanup after a failure. |
| B1 | high | Valid. `serve.log` holds the token, in guest `/tmp`, on the machine's disk. |
| B3 | high, raised from medium | Valid. `/bin/chmod` takes the `--` after the mode as a file and exits 1, so `&& rm` never runs. |
| B5 | low | Valid in part. `workload.log` was unnamed. |
| B8's `.tools/` and `.pixi/` part | medium | Invalid. The request already listed them as readable. |
| B11 | low | Valid. `--rosetta` shares `/mnt/rosetta`, so "no mount" is inexact. |
| B12 | medium | Valid. The listeners lacked `--bind`. |
| B13 | low | Valid. Link-local was not probed. |

Every valid fix went into plan §7 and §10, and the extract was regenerated as
`request-2.md`.

**Round 2** (`verdicts-2.md`). It was owed because high findings were valid. There were
22 ids: 20 valid, 2 valid in part, and 0 invalid, giving 14 distinct issues. The severity is
triage's.

| Ids | Severity | Verdict and reason |
| --- | --- | --- |
| C1, B5 | medium | Valid in part. `rm -f` by name could remove a file the run did not make, and a dangling link passes `test ! -e`. |
| C2, B1 | high | Valid. `serve.log` was still in guest `/tmp`, and a search after a restart misses the earlier token. |
| C3, B2 | medium | Valid. The failure procedure omitted the pasteboard, a clipboard manager and the private window. |
| C4 | low | Valid. The alias row named detection only. |
| C5, B6 | medium | Valid. The identity check did not cover the mounted `data/` child, and there was no one-filesystem check before `rm -rf`. |
| C6, B7, B8's `.env` part | high | Valid. The first networked boot mounts the real hidden trees behind unproven masks. This was answered by the network-less mask proof, `qs04-masks`. |
| C7, B8's git part | medium | Valid. Q3 asked for no ruling on what `G` holds today. |
| C8 | low | Valid. `--rosetta`'s share was disclosed, not put as a ruling. |
| C9, B9 | medium | Valid. The control's capability is all outbound traffic, and metadata was misstated as reached. |
| C10, B10 | high | Valid. Cleanup was by a fixed name, with no exec timeout, and a hung install holds the launcher's locks. |
| B3 | medium | Valid. `grep -e "$token"` put the token in an argument. It now reads `-f -`. |
| B4 | medium | Valid. `test ! -e` through a missing link passes while the directory remains. |
| B11 | low | Valid. `http.server --directory` serves whatever lands in its root. A fixed-response listener replaced it. |
| B12 | medium | Valid. The `lsof` after the stop missed the UI port, and the sign-in wait was unbounded. |

The fixes went into plan §3, §7, §8 and §10. `request-3.md` was what the maintainer
answered. Left open, with no further round:

- whether a machine without `--net` starts from the cached image, which step 3 settled:
  yes;
- grep cannot prove a raw disk image holds no token;
- the same-user swap between a check and a use;
- private files inside a readable ignored tree;
- a control left running if the session died;
- Q3, Q4 and Q6, which were the maintainer's;
- fault 3's `http.server --directory`.

**Applied:** to the plan only. No tracked file changed. **Handed back:** none.

### 12. Checkpoint 2 record

**The reviewer.** The same Codex Sol and the same lenses, over `ai_tmp/qs04/plan.md` with
step 3's results and `amendments.md`, before any tracked file changed. The raw files are
in `ai_tmp/review/QS04-2/`.

**Round 1** (`verdicts.md`). There were 43 findings, C1 to C17 and B1 to B26: 33 valid, 7
of them leaving a residual for plan §15, 10 for the maintainer, and 0 invalid. Each row
merges the duplicates, and the severity is the one `verdicts.md` gives each id.

| Ids | Severity | Verdict and reason |
| --- | --- | --- |
| C1, B1, B3 | high | Valid, with a residual. Reuse compared nothing before `start`. The listing and the publisher's listener set are now compared before every start and `serve`. The network policy cannot be attested (Q2). |
| C2, B2 | high | Valid. The Smolfile was hashed, then read again by path at `create`. |
| C3, B12 | high, medium | Valid, with a residual. An early refusal left a running machine serving. The refusal now stops it where the launcher can (Q3). |
| C4, B5, B16 | high, high, medium | Valid. There was no collision action at the confirmation. One collision procedure now covers start, wait and confirmation, and 9c is added. |
| C5, B7 | high | For the maintainer. IPv6 was covered only on today's network (Q5). |
| C6, B9 | high | For the maintainer. The recurring visibility policy, with guest-side mask checks added and a `.cache` refusal proposed. |
| C7, B22 | high, medium | For the maintainer. Verification's handling of arguments, curlrc and stderr is the ticket's text (Q9). |
| C8, B15, B21 | medium | Valid. Read errors from `lsof`, swap and `ls` read as free, none or empty. Each producer's status is now checked, and so is `curl`'s exit. |
| C9, B14 | medium | Valid, with a residual. The record was optional on a running reuse, and the stopped `status` skipped it. |
| C10 | medium | For the maintainer. Support for the primary checkout (Q10); one layout list. |
| C11, B19 | medium | Valid. An inherited redirect carried into another repository. The wrapper decides again for each call, and never redirects `init` or `clone`. |
| C12, B20 | medium | Valid, with a residual. The package audit masked a failed read. It is now by tuple and fatal; replay is Q11. |
| C13, B11 | medium, high | Valid. The identity was checked by path only, and `down`'s invalid branch printed the `rm` line. The device and inode are carried, and the printed line is guarded. |
| C14 | medium | Valid. Step 9 repeated destructive probes. They have non-destructive forms, with leave (Q18). |
| C15, B23 | medium | For the maintainer. The writable list and claim 4's write (Q12). |
| C16, B26's `status` part | medium, low | Valid. `status` through the launcher made the state. It now reads whether the state exists first. |
| C17 | medium | For the maintainer. The ticket's amendments (Q13). |
| B4 | high | Valid, with a residual. A foreign launcher session can block the cleanup's stop. The bounded retry it proposed was dropped in round 2. |
| B6 | high | Valid. Listener ownership was sampled before HTTP, and is now sampled again last. |
| B8 | high, overstated | Valid. A hard link under a writable subdirectory aliases a protected file; `up` refuses one. |
| B10 | high | Valid, the surviving-link part invalid. The effective data root was unchecked, and `serve.log`'s freshness is made explicit. |
| B13 | medium | Valid. A machine whose provisioning failed was refused for a missing port record before its completion check. |
| B17 | medium | Valid. The range and 7000 were not checked again on reuse. |
| B18 | medium | Valid. The budget counted `G` conditionally, and `create` passed it always. There is now one layout list. |
| B24 | medium | Valid. The scan evidence was `tail -20`, rotated mid-scan. It is now the full window. |
| B25 | low | Valid. `{{args}}` was spliced into the shell, and a blanket fd close would close `lockf`'s own fd. |
| B26's other part | low | Valid. With no `.tools`, a lock error came before the install diagnostic. |

All valid fixes went into plan §1 to §11, logged in §14.

**Round 2** (`verdicts-2.md`). It was owed because high findings were valid, and it was
the last (§14 "Rounds"). There were 29 new findings: 24 valid, of which 18 were applied in
§1 to §11 and 6 sent to §16; 5 for the maintainer; and 0 invalid, 4 with an invalid part.

| Ids | Severity | Verdict and reason |
| --- | --- | --- |
| C2-1, B2-1, B2-2 | high | For the maintainer. The listing cannot show the environment, deny rules, `rosetta` or `init`, and the launcher releases its locks between calls (§16 A). |
| C2-2, C2-3, B2-3 | high, medium, high | Valid. The key denylist accepted a Smolfile without `deny_cidrs`; it must now parse to exactly §1's values. The staged copy is dropped, and the Smolfile hashed before and after `create`. |
| C2-4, B2-4 | high | Valid. A foreign listener met at (iv) read as `serve` dead. A foreign PID seen anywhere now wins (§16 C). |
| C2-5, B2-6 | high | Valid. The busy-lock retry keyed on English stderr. It was dropped, so any failed cleanup call is the "may still be serving" refusal (§16 D). |
| C2-6, C2-15, B2-10 | medium | Valid, sent to §16, with an invalid part. 9c's phase was timed by sleep and is now bound on a marker line; faults 17 to 20 were unreviewed (§16 E). |
| C2-7, B2-5 | high | Valid. up.21's last read checked only for another PID. It now uses the full predicate, and ownership is read before the token request. |
| C2-8, B2-12 | high, medium | Valid. A swap read error read as EOF, `ls -A` lost newline names, and the environment was read through a pipeline (§16 I). |
| C2-9, B2-7 | high | Valid, sent to §16, B2-7 in part invalid. The data root could move by the machine's environment; `serve` runs under `env -i` (§16 H). |
| C2-10, B2-13 | medium | Valid. The stopped `status` skipped `served=no` mismatches, and `mklock` wrote. Usage now exits 2 before the cleanup is armed. |
| C2-11, B2-8 | high | Valid. `S/data` was outside the link rule, a mount nested under it was crossed, and a deletion line was printed for a foreign record. The way out is in words, with `one-fs` in every re-check (§16 J). |
| C2-12 | medium | Valid. The `Get:` predicate accepted any path on the host. The join is §16 K. |
| C2-13 | medium | For the maintainer. An in-process alias picks another repository after the redirect is set (§16 L, ruled 13(g)). |
| C2-14 | high | For the maintainer. The guest's IPv6 gate is a canary that misses link-local (§16 M). |
| B2-9 | medium | Valid. The helper's literal `lsof` bypassed faults 5 and 5b, and the control port could be the candidate. |
| B2-11 | medium | Valid, sent to §16. Hard links under `S/data` (§16 N). |
| B2-14 | medium | Valid, in part invalid. The failed append was silenced, which is now fixed; "exact replay" is not required. |

Plan §16 has 15 entries, A to O, of which B and F are notes. Step 5 ruled each (section 5).
What showed each open one:

- **A, the attest boundary:** fault 17, a mount added by hand, refused (run 038).
- **C, collision precedence:** 9a, 9b and 9c2 (section 8). For 9a, the listing without the
  lost machine and the replacement's `provisioned` time were not taken.
- **D, a cleanup that cannot stop:** rows 1d and 1e (runs 033, 036).
- **E, faults added late:**
  - rows 17, 18 and 20 (runs 028 to 030, 038, 044 to 046);
  - row 19, the Smolfile allowlist (`23-smolfile-allowlist.txt`);
  - 9c2.
  - Optional 9d was not run.
- **H, `serve` under `env -i`:** every boot served under it. `confirm` (v)'s
  `QUINT_STUDIO_DATA_DIR` value is not quoted anywhere.
- **I, guest reads:** the boots passed, and the two-newline name is log 199.
- **J, the printed line:** run by hand on the second worktree, and not recorded (section 8).
- **K, package origins:** log 198, green and red.
- **L, aliases:** log 196 (section 9).
- **M, IPv6:** accepted, and unobserved.
- **N, hard links under `S/data`:** a count of 0 (log 184). The rule extends to `S/data`
  in `4586644`.
- **O, a failed append:** the record lines parse. The search of Studio's logs is not
  recorded.
- **G** has nothing to run: it is a limit with no mechanism, named on the page.

**Applied:** to the plan only. **Handed back:** none.

### 13. Checkpoint 3 record

**The reviewers.**

- The same Codex Sol and lenses, over `912a030..`: `5b7a285`, plus the uncommitted
  one-link check over `S/data` and the pages, plus the untracked page. Findings C1 to C14
  and B1 to B14, in `ai_tmp/review/QS04-3/`.
- Claude Code's `code-review` at high effort, with model `claude-opus-5-5`, over
  `scripts/studio.sh` and the two `tools/quint-studio/` scripts. Ten findings, R1 to R10,
  in `code-review-output.txt`.

**Triage** (`verdicts-1.md`) merged the 38 ids into 28 rows:

| Verdict | Rows |
| --- | --- |
| real | 9 |
| partly | 12 |
| not real | 2 |
| scheduled for step 12 | 3 |
| hand-back only | 2 |

Each row, with its verdict, triage's severity, and what became of it:

| # | Ids | Finding | Verdict, severity | Outcome |
| --- | --- | --- | --- | --- |
| 1 | C10, B13, Q6 | `AGENTS.md`'s "one write outside the worktree" omitted Studio's | real, medium | Ruling 1; applied as 13(j). |
| 2 | C7, B14, R5, Q7 | The one-link check over `S/data` | partly, low | Ruling 5; the message gives a copy-to-break command, and the docs say when it is checked. |
| 3 | B2, R3 | A collision at up.21's last read strands a reused machine | real, medium | Applied. No live evidence. |
| 4 | C2, B4, Q1 | Verification still had the checks from before the ruling | scheduled for step 12, medium | Applied to the ticket at step 12, with ruling 3's extras. |
| 5 | C3, B1 | The extraction's provenance rests on a stamp | partly, low | Docs (Open point 6). |
| 6 | C4's recorder part, B7 | `srec.sh` stages raw stderr outside the worktree | hand-back only, low | Disclosed below. |
| 7 | C4's browser part, B8 | "held nowhere on the host's disk" | partly, low | Docs; the private window is disclosed below. |
| 8 | C5, B11 | `status` can make the launcher's state lock | real, low | Applied; shown by reading only. |
| 9 | C6 | The cleanup "retries" launcher calls | not real | None. |
| 10 | C8's tracked-file part, B9 | "It cannot change a tracked file" | real, low | Docs. |
| 11 | C8's IPv6 part, B10 | The IPv6 deny's effect stated as fact | partly, low | Docs. |
| 12 | C9, B12 | An interrupted creation of the data directory, and the removal commands | partly, low | Ruling 8; applied to the message and to `down`. |
| 13 | C11 | What the gate proof shows | scheduled for step 12, medium | The network-denied gate below, and Verification. |
| 14 | C12, Q8 | The ticket text, the call-record claim, and host equivalence | scheduled for step 12, low | The ticket's departure text and two page fixes. |
| 15 | C13 | Claims indexed without raw proof | hand-back only, medium | Logs 198 and 199; the rest disclosed below. |
| 16 | C14 | Stale statements outside the changed lines | real, low | Ruling 2 as 13(k), and `commands.md`. |
| 17 | C1 | A common git directory inside the worktree could be mounted read-write | real, medium | Applied. |
| 18 | B3 | The token request is not bound to the PID just read | partly, low | Disclosed below. |
| 19 | B5 | A saved `down` line deletes the data of a later session | real, medium | Ruling 4: docs and the lead-in. |
| 20 | B6 | The `instances/` recovery runs `rm` even if `stop` failed | partly, low | Docs. |
| 21 | R1 | `lsof` as the user cannot see another user's or root's listener | partly, low | Ruling 7: docs and a hint in the message. |
| 22 | R2 | `collide` after a failed start counts every holder as foreign | partly, low | No change; disclosed below. |
| 23 | R4 | The guest's git record keeps arguments verbatim | partly, low | Ruling 6: docs. |
| 24 | R6 | A busy Studio install lock gives "may still be serving" | partly, nit | No change. |
| 25 | R7 | A refused `up` stops a healthy running Studio | not real as specified | None; the acceptance criterion stands. |
| 26 | R8 | An unreadable IPv6 table is reported as an IPv6 route | partly, nit | The message, applied. |
| 27 | R9 | A stray `cannot open /proc/<n>/cmdline` on stderr | real, nit | Applied. |
| 28 | R10 | The header comment omitted the `S/data` one-link refusal | real, nit | Applied. |

The reviewers rated C1, C2, C4, B2, B3, B4, B5 and B6 high. None stayed high after
triage: each was contrived, already scheduled, recoverable, or docs only. So no second
round was owed (§14 "Rounds").

**The maintainer's rulings** (`rulings.md`, 2026-12-02; each answer was the recommended
option):

1. Rewrite `AGENTS.md`'s authority sentence to name Studio's writes (13(j)).
2. Fix decision 0021:99 and `docs/reference/quality-gates.md` here (13(k)).
3. Approve Verification's three extras as an extension of 13(c):
   - the negative `up` cases' standard output goes to `/dev/null`;
   - the publisher's full listener set is checked;
   - that check is repeated after the restart.
4. The `down` line after a later `up`: a docs warning, and the lead-in `down` prints.
5. Hard links under `S/data`: keep the rule, and have the message say to break a link by
   copying.
6. The git record's verbatim arguments: docs only.
7. Ports `lsof` cannot see: docs, and a hint in the failure message.
8. An interrupted creation of the data directory: name the way out, and delete nothing
   automatically.

The lead ruled two points as the defaults:

- R7: the acceptance criterion stands.
- Item 8: no leave for a live red case. The `status` state-lock check is shown by reading.

**Applied** (`ai_tmp/qs04/fix3/report.md`), one writer at a time.

- To `scripts/studio.sh`:
  - item 3, B2 and R3: the port record is kept after a collision at the last read;
  - item 17, C1: a common git directory under the worktree is refused;
  - item 8, C5 and B11: `status` refuses an absent state lock, so it makes nothing;
  - item 12b, C9 and B12: `down` checks the data directory's parents first;
  - items 26 and 27: R8's message and R9's stray stderr;
  - the header comment;
  - rulings 4, 5, 7 and 8, in their messages.
- To the pages: rulings 1, 2 and 4 to 8, and items 2, 5, 7, 8, 10, 11, 12c, 14, 16, 20,
  21 and 23.

**Not applied:**

- item 9, C6, and item 25, R7: not real;
- item 22, R2, and item 24, R6: no change, residuals;
- item 18, B3: a hand-back note.

**Handed back:** none. Ruling 2 brought the two stale pages outside Files touched into
scope as 13(k).

**Checks after the fixes,** at `5b7a285` with uncommitted changes:

- `sh -n`, `dash -n` on the guest body, and the helper compiled;
- the layout fragment: `G` under the root exits 1, and outside it 0 with count 7;
- `just lint`, `just check-docs` (`Validated 51 pages and 52 canonical topics.`) and
  `just check-agents`, each exit 0;
- the reruns in section 8: refusals 23 of 23, identity 7 of 7, the wrapper 18 of 18,
  logs 198 and 199, and run 092 with its printed command then run by hand. The hard-link
  pair from before the fixes, runs 088 to 090, ran at `5b7a285` with uncommitted
  changes, among them the lead's one-link check over `S/data`. Run 089 refused, and run
  090 then served (exit 0).

`fix3/report.md` lists items 3, 8, 12b and 27, the `collide start` text and the `down`
lead-in as shown by reading and `sh -n` only. Two of them have run since:

- Item 27's code ran in Verification's two `up`s. Their stderr files, `up.err` and
  `up-again.err`, hold no `cannot open` line.
- The `down` lead-in printed in run 091 and in Verification (`run.txt` line 34).

**The network-denied gate** (CONVENTIONS §11, with no machine; `ai_tmp/qs04/fix3-index.md`):

1. **§11's literal profile**, `(version 1)(allow default)(deny network*)`
   (`fix3/check-denied.txt`). The file does not echo the profile; the index names it.

   ```text
   control 1 (static.rust-lang.org) exit 6
   control 2 (1.1.1.1) exit 7
       called `Result::unwrap()` on an `Err` value: Os { code: 1, kind: PermissionDenied, message: "Operation not permitted" }
   just check exit 100
   ```

   Three `pachinko` http tests panic at `crates/pachinko/src/http.rs:617` and `:1044`,
   each a `TcpListener::bind("127.0.0.1:0")`, because `deny network*` denies loopback
   too. QS04 touches no crate.
2. **A loopback profile allowing `localhost`** (`check-denied-loopback.txt`): void, because
   it let `1.1.1.1` through (`control 2 (1.1.1.1) exit 0`). Its green `just check` is not
   evidence.
3. **The profile that counts** (`check-denied-loopback2.txt`):

   ```text
   profile: (version 1)(allow default)(deny network*)(allow network-bind (local ip "localhost:*"))(allow network-inbound (local ip "localhost:*"))(allow network-outbound (remote ip "localhost:*"))
   control 1 (static.rust-lang.org) exit 6
   control 2 (1.1.1.1) exit 7
   All checks passed and the worktree is unchanged.
   just check exit 0
   control 2 after exit 7
   ```

   This departs from §11's literal profile (section 14), and the finding belongs to
   CONVENTIONS §11 (Open point 12).

**Evidence gaps, disclosed** (`verdicts-1.md` items 3, 4, 6, 7, 13, 15, 18 and 22):

- **Item 4.** Log 167's pipeline hides `status`'s exit. See section 8.
- **Item 6.** `ai_tmp/qs04/bin/srec.sh` stages the raw stderr of each command in
  `mktemp "${TMPDIR:-/tmp}/srec.XXXXXX"` before redacting it. Its token search records
  its exit but never fails the run.
  - Each of the 29 run files that holds a URL records `grep exit 1`, and no `srec.*` is
    left in `/tmp` or `$TMPDIR`.
  - Verification does not use `srec`.
- **Item 7.** Whether step 8 used a private window is not recorded.
- **Item 13.** Several excerpts in step indexes 6 to 9 name no commit. This record heads
  each by the commit its time places it at.
- **Item 15.**
  - The second worktree's guarded line and lock `rm` were run by hand and not recorded by
    `rec` (section 8).
  - For 9a, "a listing without the lost machine" rests on `up`'s own check. The
    replacement's `provisioned` time, from the guest's `stat`, was not taken.
  - The step 9 untracked-view bug (section 9).
- **Item 18, B3.** A process that binds `127.0.0.1:<p>` between the publisher's death and
  the token request receives a token it cannot use. That race takes milliseconds.
- **Item 22, R2.** After a failed start, `collide` counts every holder as foreign,
  smolvm's own publisher included. In the observed failure the VMM had exited. The second
  branch is unexercised.
- **Item 3.** The fixed `made=no` branch at up.21 has no live evidence, and needs a fault
  timed between `confirm` and the last read.
- **Item 8.** `status`'s state-lock refusal is shown by reading only.
- **Void runs,** each redone: log 175 ran from the wrong worktree, where the launcher
  cannot see the second worktree's machine, and log 176 is the valid run. Log 198's §16 I
  part was redone as log 199. The first 9c was void, because its wildcard bind failed;
  9c2 is the valid run.

### 14. Departures

**Approved by the maintainer at step 5** (plan §17 13), and written into this ticket's text
under 13(i):

- **(a)** Verification's refusal is 401 only, with no redirect.
- **(b)** A git exit is good when it is 0, or the status the host's git gives.
- **(c)** In Verification's script:
  - `curl` and the token search read their inputs on standard input;
  - `status`'s standard error is captured in memory;
  - the publisher's pid is matched.

  Checkpoint 3's ruling 3 extended it.
- **(d)** 9b is met at the start, and 9c is added. Fault 11a's second `up` keeps the fault
  in place.
- **(e)** Step 8's sign-in goes through `pbcopy` and a private window.
- **(f)** The printed deletion line is guarded.
- **(g)** Claim 12 is bounded to subcommands that are not aliases.
- **(h)** The guest's write stands in for Studio's at claim 4.
- **(i)** This ticket's own text edits.

**Approved at checkpoint 3:**

- **(j)** `AGENTS.md`'s authority sentence.
- **(k)** The clauses in decision 0021 and `docs/reference/quality-gates.md`.

**The builder's 20 departures** from plan §3, as `ai_tmp/qs04/build-report.md` reports
them. They were not checked one by one against `4586644`:

- `lsof` reads ports in groups of 50, because it refuses more than 100 addresses.
- `-Fpn` is used.
- The cleanup lstats the state directory first.
- (v) is placed in `confirm`.
- The IPv6 canary ignores the reject route on `lo`.
- `serve.log` is opened before the same-shell re-check.
- The form `provision.sh record <log> <timestamp>`.
- The tuple's status.
- One guest script with modes.
- Every guest command runs under `env -i`.
- `sm` redirects `</dev/null`.
- Stale records are removed before a new machine.
- Records are rewritten in place.
- "Stopped" means not running.
- `status` reads `STUDIO_UI_PORT`, which the digest holds.
- The Smolfile header is not plan §1's.
- An EXIT trap cleans up.
- The phase marker comes after `data_recheck`.
- `stop` and `down` make the install lock.
- `status` creates no lock file.

**Others:**

- **The lead's two fixes during step 6**, before the evidence they touch: `/bin/chmod`
  without `--`, and `status` printing the machine line first.
- **Harness fixes,** in scratch: `ai_tmp/qs04/tests/wrapper.sh`'s failed-append order, and
  `refusals.sh`'s stamp cases checking for idle after restoring.
- **Fault 6c is a departure of form** (plan §5): no ancestor lies below the worktree, so
  the writable list was edited to `quint-specs/inner`, with `quint-specs` the link.
- **Checkpoint 3's item 3** supersedes checkpoint 2's B6 wording, "the port record removed",
  for a machine this run did not make.
- **The network denial uses a loopback-allowing profile,** not CONVENTIONS §11's literal
  one (section 13).
- **The claim 4 write** is the guest's, under 13(h).
- **Step 8's first provider sign-in failed,** and the restart was the maintainer's call.
- **Fault 9d,** optional, was not run.

### 15. Verification

**The run.** The ticket's Verification script, with its seven placeholders filled, is
`ai_tmp/qs04/verify/verification.sh`. Run with `sh`, never `-x`, after `just studio down`.
Its header, `ai_tmp/qs04/verify/run-head.txt`:

```text
# commit 4586644b1352f1061e9e8cb310b8b390c70b0182 (clean: 0 changes)
# 2026-12-02T09:55:42Z
$ sh ai_tmp/qs04/verify/verification.sh
```

The script outside the placeholders equals the ticket's `sh` block at `4586644`, which a
`diff` showed on 2026-12-02. Selected lines of `ai_tmp/qs04/verify/run.txt`:

```text
4586644b1352f1061e9e8cb310b8b390c70b0182
just studio: no machine for this worktree
just studio: Quint Studio is not installed as tools/quint-studio/studio.txt pins it (above); run just install-quint-studio
just studio: no machine for this worktree
just studio: STUDIO_UI_PORT is 'abc', not a decimal port number from 1024 to 65535 (other than 7000); set it to one, or unset it to have a port of 7100-7199 searched
just studio: no machine for this worktree
just studio: STUDIO_UI_PORT is 7000, not a port from 1024 to 65535 other than 7000 (Studio's own port in the guest); set it to one, or unset it
just studio: no machine for this worktree
p72870
smolvm-bi 72870 scutting    9u  IPv4 0xc850545e51517c1e      0t0  TCP 127.0.0.1:7100 (LISTEN)
smolvm-bi 72870 scutting   10u  IPv6 0x778e647cf95da6b5      0t0  TCP [::1]:7100 (LISTEN)
just studio: machine <machine> stopped
p78168
smolvm-bi 78168 scutting   10u  IPv4 0x778e647cf95da6b5      0t0  TCP 127.0.0.1:7100 (LISTEN)
smolvm-bi 78168 scutting   11u  IPv6 0x54735e2977a6c5f4      0t0  TCP [::1]:7100 (LISTEN)
just studio: deleted the machine <machine>
just studio: no machine for this worktree
Validated 51 pages and 52 canonical topics.
Validated AGENTS.md, 2 adapters, and 14 skills.
All checks passed and the worktree is unchanged.
verification exit 0
```

**What the script checked silently,** stopping at the first failure under `set -eu`:

- 200 with the token, and `401` with an empty redirect without it, on both boots;
- the port within 7100 to 7199 and not 7000;
- each publisher's whole listener set, compared with `127.0.0.1:7100` and `[::1]:7100`;
- no token under `ai_tmp/qs04/verify/`, with the port line found there as the positive
  control;
- `git status --short` empty after `just check`.

**The files it wrote** in `ai_tmp/qs04/verify/`:

- `status-up.txt` and `status-again.txt` hold the redacted URL line, then
  `just studio: port 7100`, then `just studio: publisher pid 72870` and `78168`;
- `lsof-names.txt` holds `127.0.0.1:7100` and `[::1]:7100`;
- `lsof-pid.err` is empty;
- `refuse-stamp.log`, `refuse-port.log` and `refuse-7000.log` hold stderr only.

**Still owed.** These are reported to the maintainer with this hand-back, headed by the
record commit, since a commit cannot quote its own check:

- the record commit's `git diff --name-only HEAD~1 HEAD`, which must list only this ticket
  and the README;
- its `just check`;
- its `git status --short`.

The integration rerun comes before any request to push (README, "The integration rerun
comes before any request to push"): merging or rebasing onto the base the maintainer
names, then `just check`, then this Verification, run again and quoted again.

On 2026-12-02 the maintainer authorised the push of `ticket/qs04-just-studio` and a pull
request into `quint-studio-smolmachine`, and left the rerun to the lead, who ran it.
After `git fetch origin`, `quint-studio-smolmachine` and `origin/quint-studio-smolmachine`
both stood at `912a030cbc593c191a4060b661d8350183dac491`, the merge base, so nothing was
merged or rebased. The same Verification script ran as plain `sh` at
`026193dbe265c0e736a9e71006a39c6a53318f82`, with no uncommitted changes and no machine
(`ai_tmp/qs04/verify/integration.txt`). It exited 0, and its `just check` passed. Selected
lines, each whole but for the machine's name, written `<machine>` as above:

```text
026193dbe265c0e736a9e71006a39c6a53318f82
just studio: no machine for this worktree
just studio: Quint Studio is not installed as tools/quint-studio/studio.txt pins it (above); run just install-quint-studio
just studio: STUDIO_UI_PORT is 'abc', not a decimal port number from 1024 to 65535 (other than 7000); set it to one, or unset it to have a port of 7100-7199 searched
just studio: STUDIO_UI_PORT is 7000, not a port from 1024 to 65535 other than 7000 (Studio's own port in the guest); set it to one, or unset it
smolvm-bi 34335 scutting    9u  IPv4 0xe858c8f007899444      0t0  TCP 127.0.0.1:7100 (LISTEN)
smolvm-bi 34335 scutting   10u  IPv6 0x939ed3e90570b7bd      0t0  TCP [::1]:7100 (LISTEN)
just studio: machine <machine> stopped
smolvm-bi 41021 scutting    9u  IPv4 0x61ac149a432fda14      0t0  TCP 127.0.0.1:7100 (LISTEN)
smolvm-bi 41021 scutting   10u  IPv6 0x3a2ca0ad9c76aa87      0t0  TCP [::1]:7100 (LISTEN)
just studio: deleted the machine <machine>
just studio: no machine for this worktree
Validated 51 pages and 52 canonical topics.
Validated AGENTS.md, 2 adapters, and 14 skills.
All checks passed and the worktree is unchanged.
verify exit 0
```

`port-line.txt` holds `just studio: port 7100`. A search of the run's files for any run of
64 hexadecimal digits found none.

### 16. Open points

1. **QS02's orphaned lock entries.** At ruling 14 the maintainer asked whether a utility
   could set up and clean up the lock. Unlinking a lock another process may open breaks
   mutual exclusion. Removal is safe only once the entry's worktree is gone, which a QS02
   change could automate for orphans.
2. **`lsof` cannot see** listeners of root or another user. The page and the failure
   message say so, and there is no mechanism (R1).
3. **The first provider sign-in failure at step 8.** Its cause was not found. The
   OAuth-callback idea is an unconfirmed inference.
4. **The `down` line's timing.** The line is valid only until the next `up`, and the
   guard cannot tell a reused directory apart. That is a docs warning by ruling 4, not a
   change to the line.
5. **The one-link rule runs at each start only,** not continuously. A hard link made
   while Studio runs is seen at the next `up`.
6. **The extraction's provenance rests on a stamp.** `up` does not hash the extracted
   tree again, so a change made to it inside the guest is not seen (checkpoint 3's item 5).
7. **Aliases bypass the wrapper,** within 13(g). Their calls are not in the record, and
   the plan's prediction about them was wrong.
8. **IPv6.** The `"::/0"` deny was accepted, and its effect has not been observed: no
   network the guest has run on gave it an IPv6 route.
9. **Unexercised branches:** up.21's `made=no` collision; R2's second branch; a collision
   during the wait (9d); the B3 race; and `status`'s state-lock refusal, shown by reading
   only.
10. **Step 8's private window,** and the search of Studio's logs for
    `cannot write the call record`, are not recorded.
11. **`docs/how-to/maintain-dependencies.md`.** Moving the smolvm or Studio pin also
    changes a Studio machine's digest: `inputs_digest` in `scripts/studio.sh` at
    `4586644` writes `smolvm-archive=`, `studio-sha256=` and `studio-version=` into it, so
    the next `up` refuses the machine until `just studio down` and `up`. The page does not
    say so (`ai_tmp/qs04/docs-report.md`). An optional follow-up.
12. **CONVENTIONS §11's profile.** Its literal `(deny network*)` also denies loopback, so
    `just check` failed under it in three `pachinko` http tests, in crates QS04 does not
    touch. Section 13's third profile allows loopback and keeps both controls failing, and
    is one candidate. That is a finding for `tickets/CONVENTIONS.md`, beyond this ticket.
