---
title: "Decision 0022: A project-managed machine for Quint Studio"
kind: "decision"
audience: [maintainer, agent]
canonical_for: [decision_quint_studio_machine]
requires: []
---

# Decision 0022: A project-managed machine for Quint Studio

## Context

[Decision 0021](0021-project-managed-quint-cli.md) left Quint Studio, Informal Systems'
desktop application for Quint, outside the repository: upstream ships it through a
curl-pipe installer that fetches the unpinned latest release with no checksum, installs
it system-wide and expects an account sign-in. Studio also runs headless, as
`quint-studio serve`, an embedded server. A spike on 2026-11-25 ran that server by hand
inside a smolvm guest, an x86_64 Linux machine under Rosetta on macOS on arm64, and the
maintainer ruled on its findings. The tickets that bring Studio under the repository,
QS01 to QS06, live under `.scratch/quint-studio/`; its `README.md`, "The maintainer's
rulings", states the rulings in full, and this record cites them by number. QS01's
hand-back, `QS01-studio-spike.md` there, holds the claims cited below. What this record
describes as built is QS02's, which writes it, QS03's, QS04's and QS05's: the smolvm pin and its
check, the installer, the launcher, the purge and its orphan form; Studio's pin, its
check and its installer; `just studio`, which runs Studio in each worktree's own
machine; and QS05's `just studio mcp`, Studio's MCP server for an agent's session.
`just install-quint-studio` installs Studio's pinned AppImage into
`.tools/quint-studio/`. QS04 implements the guest's access and rulings 6, 7, 8 and 10,
and its particulars are under Consequences; ruling 3 is QS05's, and its route is under
Consequences too. `just studio` is the one
recipe that runs Studio, mounts the worktree or the common git directory into a guest,
or hides anything from one.

smolvm runs microVMs on Hypervisor.framework. Its releases are tarballs on GitHub, each
listed in the release's `checksums.sha256`. It is on neither conda-forge nor crates.io
(QS01 claim 14), so neither `pixi.lock` nor `tools.txt`
([decision 0011](0011-tool-manager.md)) can hold it. The release runs as a bash script,
`smolvm`, which points the guest agent's root filesystem and the library path at the
release's own files and executes `smolvm-bin`, a Mach-O binary whose signature carries
the `com.apple.security.hypervisor` entitlement. That signature is ad hoc, not a
Developer ID (QS01 claim 1).

smolvm keeps its machine state, a database, a usage journal, image caches, cached
registry tokens and every machine's disks and sockets, under the user's home directory
by default, shared with every other use of smolvm on the machine. `SMOLVM_DATA_DIR`
moves all of it under one root, except three writes: two templates smolvm expands
beside its own binary on first use, libkrun's eventfd files under `TMPDIR`, and an alias
under `/tmp` when a socket path is too long. A socket path is the root as written, 44
bytes and the socket's name, at most 103 bytes in all, so the root as written may be at
most 42 bytes. Kept in the worktree, under a relative root as the spike ran it, that
state would be readable by the guest, registry tokens included, unless hidden by a mount
of its own against smolvm's limit on mounts, and every command would have to run from
the worktree's root (QS01's Open points 3, 4 and 14). Kept anywhere else, it is state
outside the worktree, which is why it needs a record.

## Decision

### smolvm, pinned and installed

`tools/smolvm/smolvm.txt` pins smolvm: `version=`, `asset=`, the darwin-arm64 tarball of
that version, and `sha256=`, the archive's SHA-256, equal to its line in the release's
`checksums.sha256`. The scripts read it with `sed` and never source it. Gate 2,
`just lock-check`, runs `scripts/check-smolvm-pin.sh`, which reads only that file and
fails, offline, unless it holds exactly those three keys in their form, printing
`tools/smolvm/smolvm.txt: <key>: <reason>`. No Renovate manager reads it; it is moved by
hand.

`just install-smolvm` runs `scripts/install-smolvm.sh`. It refuses any host but macOS on
arm64, a pin that fails the gate's check, and a symbolic link or anything but a
directory at `.tools` or `.tools/smolvm`. It takes the install lock, `.tools/smolvm.lock`,
and refuses at once if another process holds it. It skips, with no network, when the
stamped install passes the skip test below. Otherwise it downloads the tarball over
HTTPS alone into a new temporary directory under `.tools/`, refuses it unless its
SHA-256 is the pin's, checks every member's name, unpacks it with the archive's modes,
compares the unpacked tree entry by entry with the archive's members, checks the files
the release's own `checksums.txt` lists, checks `smolvm-bin` with
`codesign --verify --strict` and reads the entitlement from its signature, writes the
stamp, and only then moves the tree into `.tools/smolvm/`. It computes both SHA-256
checks with the pixi Python's `hashlib`, not `/usr/bin/shasum`, a Perl script that reads
`PERL5OPT`, and runs `curl -q`, which reads no `~/.curlrc`; it refuses an archive member
named `.pachinko-stamp` and makes the stamp new without following a link. It never runs
the binary, never signs it or removes its signature, and never touches an extended
attribute.
`just initialize` runs it after `just install-apalache` on macOS on arm64, and on any
other host prints that smolvm and Studio are skipped and goes on.

The stamp, `.tools/smolvm/.pachinko-stamp`, records `archive=`, the pinned hash, and
`tree=`, a digest over one record for every entry of the tree: its type, its mode, its
content's SHA-256 or a symbolic link's target, and its path. The digest leaves out the
stamp and exactly two top-level files, `overlay-default.ext4` and
`storage-template.ext4`, the templates smolvm expands beside its binary on first use, so
a first boot leaves the stamp good. `scripts/install-smolvm.sh --check`, offline and
read-only, applies the same skip test: the stamp, the digest recomputed now, `smolvm` and
`smolvm-bin` executable, and both `codesign` reads, on every call.

### The launcher

`scripts/smolvm.sh` is the one way smolvm runs here. `just smolvm <args>` runs it in its
`run` mode and `just smolvm-purge` in its `purge` mode, and the later tickets' scripts
call it directly, without `just`, as `/bin/sh <path>/scripts/smolvm.sh` or as the
executable it is. The recipes, like `just install-smolvm` and `lock-check`'s pin line,
start it as `/usr/bin/env -u SHELLOPTS -u BASH_ENV -u ENV -u PS4 /bin/sh`, so none of
those can make the script's shell skip or trace it; the recipe's own `sh` has read them
already, which that does not undo. In one shell process, `run`:

1. fixes `PATH`, refuses an exported shell function, and names every helper by its
   absolute path;
2. takes the install lock, then runs `--check`, so no install replaces the tree between
   the check and the run;
3. refuses a caller's `SMOLVM_*`, `DYLD_*`, `XDG_CACHE_HOME`, `XDG_DATA_HOME`,
   `XDG_CONFIG_HOME` or `DOCKER_CONFIG`, a `HOME` other than the user database's, and a
   `--state-dir` before any `--`, since each would move smolvm's state or change what it
   loads;
4. takes the state lock, and under both locks checks, or makes, the state below;
5. prints `smolvm launcher: running the stamped smolvm` on standard error and runs
   `.tools/smolvm/smolvm` by path, with a cleared environment that holds the fixed
   `PATH`, `TERM`, `HOME` and `SMOLVM_DATA_DIR` set to the state link, `TMPDIR` to the
   state's `tmp/` and `DOCKER_CONFIG` to its empty `docker-config/`, reached through the
   link as it is written.

Everything the launcher prints goes to standard error, so smolvm's standard output is
smolvm's alone. It holds both locks until smolvm ends and closes their descriptors for
smolvm, so a machine that goes on running after its command returns holds neither. Every
mode traps HUP, INT and TERM before its first lock and waits for any smolvm it starts;
only `kill -9` of the launcher alone frees the locks while smolvm still runs. A second smolvm command for the same worktree, or
its purge, is refused while the locks are held, naming the process that holds them; a
reinstall is refused too, naming what kinds of command can hold the install lock but
not the process. A command that lasts a session, as QS05's `just studio mcp` does, holds
both locks for its whole run.

### Where the state lives, and what removes it

Ruling 5 puts the machine's state outside the worktree, in a durable directory of its
own for each worktree, reached through a short link in `/tmp`. Each path:

- **The state directory**, `~/Library/Caches/pachinko/smolvm/<worktree>-<hash>/`.
  `<worktree>` is the worktree's directory name lowercased, with every character outside
  `a-z`, `0-9` and `-` replaced by `-`; `<hash>` is the first eight hex digits of the
  SHA-256 of the worktree's physical path. Its parents below the home directory are
  made with mode 0700 when absent, and each, from the home directory down, must be a
  real directory owned by the user, writable by neither group nor others, with no ACL
  entry that allows access; the two the launcher owns, `~/Library/Caches/pachinko` and
  its `smolvm/`, must have mode 0700 exactly, and any other mode is refused, naming the
  `chmod 700` that mends it. The state directory is made 0700; smolvm sets it to 0755 on
  first use, so the launcher holds it to the parents' rule, and its parent, 0700, keeps
  everyone else out. It holds the marker `.pachinko-state`, written at once after the
  directory is made, recording the worktree's physical path (`path=`, absolute), a
  random id (`id=`, 32 lowercase hex digits) and the pin's hash (`pin=`, 64), each once
  and nothing else; `tmp/` and `docker-config/`, each 0700, the second kept empty and
  either made again when missing; and smolvm's own `Library/` tree, with its database,
  usage journal, image caches, registry tokens and machines. A state directory that is
  wholly empty, left by a creation interrupted before its marker, is removed and, by
  `run`, made again. A symbolic link anywhere under it is refused, since smolvm would
  write through it.
- **The worktree's id file**, `.tools/smolvm-state-id`, inside the worktree and ignored.
  State is reused only when the marker's `path=` is this worktree's physical path and
  its `id=` is the id file's, so two worktrees whose hashes collide never share state,
  and a worktree made again at an old path does not adopt the old one's.
- **The state link**, `/tmp/pachinko-smolvm-<hash>`, 29 bytes, within smolvm's 42. It
  must be the user's own symbolic link to exactly the state directory; anything else
  at that name is refused and never followed. macOS empties `/tmp` on a restart, and
  the launcher makes the link again.
- **The state lock**, `~/Library/Caches/pachinko/smolvm/<worktree>-<hash>.lock`, beside
  the state directory, and **the install lock**, `.tools/smolvm.lock`, inside the
  worktree. Each is a regular file locked with `lockf`; no tool ever removes either
  entry, because two callers that found and missed a removed entry would hold two
  locks. A user may delete a stale one by hand while no pachinko smolvm command runs.

`just smolvm-purge` removes the state link and the state directory and nothing else.
Like the launcher, it makes the parents and the state lock's entry when they are
missing, and its orphan form makes an orphan's state link again before it removes it.
It needs the stamped install, takes both locks, checks the state as the launcher does,
and takes smolvm's own listing of the machines there; it refuses, removing nothing,
when the listing fails or lists any machine, naming each and how to delete it. It then
walks the state directory and refuses a mount point under it, renames the directory to
`~/Library/Caches/pachinko/smolvm/.purging-<hash>-<pid>` beside it, checks that what
it renamed is the directory it checked (the same device and inode, still holding the
marker), removes the state link, and removes the renamed directory. A removal that fails
part way leaves only that `.purging-*` directory, which nothing uses and which is
removed by hand. These checks hold against mistakes and against other users, not
against a process of the same user that swaps or mounts something in the state between
a check and the removal: the trusted writers of the state are the user and root
(the maintainer's ruling of 2026-11-26, recorded in QS02's hand-back). The listing
runs in the foreground, so the purge's trap holds both locks until smolvm's listing
ends. With no state it says so, removing a state link left pointing at the absent
directory. It keeps the lock entry, the parents and the id file.
`just smolvm-purge --orphan <name>` does
the same for the state of a worktree that is gone, `<name>` being the state directory's
name: the marker's recorded worktree must no longer exist or no longer hold the
marker's id, and the state directory's name must be the one that path forms.
`--orphan <name> --delete <machine>` deletes one machine that the orphan's listing has
just listed, matched exactly; an empty name or one starting with `-` is refused. Studio's
data with its sign-in is not this state: it lives beside it, as Consequences says, and
purging this state does not remove it.

A state directory whose marker records another pin is accepted for `machine ls`,
`machine stop` and `machine delete` alone, and by the purge, because an old state can
supply a new release with an old release's expanded templates, from its `.smolvm/` and
`Library/Caches/smolvm/`, and with an old database; the templates are read from smolvm's
source, and the upgrade was not run. Whoever moves the pin purges first,
with the old install in place; a worktree that receives a moved pin installs it, deletes
its machines and purges. [Maintain dependencies](../how-to/maintain-dependencies.md#moving-the-smolvm-pin)
gives both orders.

### The guest's access

QS04's `just studio` implements this section. Ruling 2, as amended: the worktree is
mounted read-only, with a few writable subdirectories that QS04 names; the common git
directory is mounted read-only (ruling 7); the guest has open egress, with host loopback
and private ranges blocked. Where in the guest the worktree is mounted is not part of
the ruling: QS02 mounted it at its own host path, and QS04 mounts it there too. The
read-only mount, the writable subdirectories and the network flags are arguments given
to smolvm, not something the launcher adds. So the boundary below holds for the
configuration QS04 runs, and for smolvm's own state, which the launcher fixes.
`just smolvm` passes its arguments through, and what a developer mounts by hand with it
is theirs.

What the guest cannot write: anything in the worktree outside the writable
subdirectories. QS02 showed it from the guest in two runs, which its hand-back records.
By hand, at its step 3, writes to the common git directory and to `target/` were
refused. Through `just smolvm`, at its step 7, a write in a writable subdirectory nested
in the read-only worktree succeeded and the host saw it, while writes to the tracked
`Justfile`, to the worktree's `.git` and to `.tools/`, and renames of the writable
subdirectory and of its parent, were refused, the host's copies unchanged. So the guest
cannot change the `Justfile`, the scripts, or any ignored tree the host runs or loads.
QS04 showed the same on the machine `just studio` runs. What it writes in a writable
subdirectory is tracked or ignored as `.gitignore` says, and for a tracked file the
control is the maintainer reading the diff.

What the guest can read, and send: the whole worktree, except what ruling 6 hides, which
Consequences lists as the maintainer ruled, and the common git directory, which is the
primary checkout's whole `.git`. Its egress is open, so what it can read it can send
out. Published ports bind `127.0.0.1` and `[::1]` by smolvm's default, which the
launcher keeps by refusing `SMOLVM_PUBLISH_ADDR` with every other `SMOLVM_*` variable.
By smolvm's source, turning a machine's networking off and on again clears its
private-range block and its deny rules; nothing here does that.

### Studio's pin, and what it does not cover

Ruling 1: QS03 pins Studio's AppImage by its observed SHA-256, and a new upstream build
fails the install until it is pinned again. That detects drift; it does not make
installs reproducible.

`tools/quint-studio/studio.txt` is the pin, with four keys. `url=` is the moving
`stable/latest` URL of the Linux x86_64 AppImage, the only URL upstream publishes for
it, with no checksum. `version=` is the version named by the final URL that
`stable/latest` redirected to when the pin was made, the path segment in
`/dl/stable/<version>/`, because the build prints no version (`--version` is refused, QS01 claim 12). It is recorded, in the
pin, the stamp and the installer's messages, and never checked against the build.
`sha256=` is the SHA-256 of the build the maintainer reviewed, and `reviewed=` the date
of that review. The scripts read the file with `sed` and never source it. Gate 2,
`just lock-check`, runs `scripts/check-quint-studio-pin.sh`, which reads only that file,
refuses a symbolic link at `tools`, `tools/quint-studio` or the file, and fails, offline,
unless every byte of the file is printable ASCII, a tab or a newline, which it checks
before reading anything else, so that no NUL, carriage return or other control byte
reaches a later test, and unless it holds exactly those four keys, once each: `url=`
`https://` followed by no whitespace, control character, `[`, `]`, `{` or `}`;
`version=` of the form `x.y.z`;
`sha256=` 64 lowercase hex digits; and `reviewed=` a calendar date, `YYYY-MM-DD`. It
prints `tools/quint-studio/studio.txt: <key>: <reason>` and never reads the clock, so its
answer does not change from day to day. It proves the pin's form, not that the hash is
any build's. No Renovate manager reads the file; it is moved by hand, as
[Maintain dependencies](../how-to/maintain-dependencies.md#quint-studio) describes.

The pin names 0.3.0, reviewed on 2026-11-30. QS01 ran 0.2.11; by the time QS03 pinned,
`stable/latest` had moved to 0.3.0. The maintainer reviewed 0.3.0 in two ways: a static
comparison with QS01's 0.2.11, of the two AppImages' strings and byte counts, which
showed no host in the new main binary that the old one lacks; and a guest smoke test,
which ran 0.3.0 in a smolvm machine as QS01 ran 0.2.11 and found the same packages, help
texts, refusal of `--version`, token check on the server and MCP endpoint, whose tool
list gained one tool and lost none. Neither shows what 0.3.0 does when it signs in,
upgrades, checks for updates, reports telemetry or downloads an executable.

`just install-quint-studio` runs `scripts/install-quint-studio.sh`, on macOS on arm64
alone. It refuses any other host, a pin that fails the gate's check, a symbolic link or
anything but a directory at `.tools` or `.tools/quint-studio`, and a symbolic link or
anything but a regular file at `.tools/quint-studio/quint-studio.AppImage` or at its
stamp, `.tools/quint-studio/.pachinko-stamp`. It takes the install lock,
`.tools/quint-studio.lock`, by the protocol of smolvm's install lock, and refuses at once
while another process holds it. It skips, with no network, when the skip test passes:
the tree holds exactly the AppImage and the stamp; the stamp holds exactly the pinned
`version=` and `sha256=`; the AppImage is a regular file, the user's, with one link and
mode exactly 0555; and its SHA-256, recomputed on every call, is the pin's. Otherwise it
downloads `url=` into a new temporary directory under `.tools/`, with `curl -q`, which
reads no `~/.curlrc`, over HTTPS alone, with no URL globbing and a 1 GiB cap, and hashes
it with the pixi Python's `hashlib`. On a mismatch it prints both hashes, the final URL
the download reached, the version that URL names and where the re-pin procedure is, and
installs nothing. On a match it installs whatever version the final URL names, or none,
with a note when that differs from `version=`: the hash alone decides. It makes the
AppImage mode 0555, writes the stamp, moves the old tree aside into the temporary
directory, moves the new one into place and runs the skip test again. It never runs the
AppImage. `just initialize` does not run it, by the maintainer's ruling of 2026-11-30.

`scripts/install-quint-studio.sh --check`, offline and read-only, makes the same
refusals and then the skip test, and exits 0 only when it passes. `just studio` runs
it. It takes no lock: its caller takes the install lock by the same protocol before it
runs `--check` and holds it while it reads the install, so that no install moves the
tree under it. `just studio` holds it for each action's whole run, and `mcp` for its
whole session, so `just install-quint-studio` is refused while one runs. The caller runs it as the recipes
run the installer,
`/usr/bin/env -u SHELLOPTS -u BASH_ENV -u ENV -u PS4 /bin/sh
scripts/install-quint-studio.sh --check`: macOS `/bin/sh` is bash, which reads
`SHELLOPTS` from the environment, and an inherited `SHELLOPTS=noexec` makes it exit 0
without running a line, so a bare `sh scripts/install-quint-studio.sh --check` can
report a pass that checked nothing.

The install's limits. A run leaves at `.tools/quint-studio` the old tree, its new tree
or none; a new tree that fails the skip test after the move stays there, and any wrong
tree fails the next `--check`. The temporary directory, made writable first, is removed
before an install is reported and on every other exit the shell traps. When it cannot
be, as with an immutable file in an old tree moved into it, the run exits 1, saying
that the install is in place and passed its check and naming the directory to remove
by hand. An uncatchable kill, or a signal between `mktemp` making the directory and
returning its name, can leave one `.tools/install-quint-studio.*`, which nothing reuses
and which is removed by hand. The installer runs the pin's check, then reads the values
with `sed`, and the stamp records `version=` and `sha256=`: an edit of either while it
runs fails the next `--check`, while an edit of `url=` or `reviewed=` does not, and gate
2 checks the new values. `.tools` and the worktree are assumed writable only by
the user, as for smolvm's installer: a process of the same user, or root, that races the
script between a check and its use is outside what it guards.

The limit of ruling 1. The installer fetches only `stable/latest`, so it cannot rely on
fetching an older build once that URL has moved. A stamped install keeps passing its
skip test offline, while a worktree without one, or with one that fails it, cannot
install until the pin is moved to the build `stable/latest` now serves.

Ruling 9: Studio is not hermetic, and the pin covers none of what it does at run time.
QS01's Open point 7, observed on 0.2.11 and not observed again on 0.3.0, records that it
downloads an executable into its data directory, has an `upgrade` command, checks for
updates, queues telemetry and carries a crash-report client. Egress stays as ruling 2
has it.

### The other rulings, and who implements them

- Ruling 3: wiring agents to Studio's MCP endpoint, QS05, whose route, configuration
  and callers are under Consequences.
- Ruling 6: hiding a project-managed ignored tree from the guest under an empty
  directory mounted over it, QS04. That such trees share one parent, so one mount hides
  them all, is the lead's reading of the maintainer's answer, not its words; the list
  the maintainer ruled is under Consequences.
- Ruling 7: the wrapper around the guest's `git` that sends the objects Studio adds to
  the machine's own disk, comparing the common directory with the exact mounted path
  before it redirects, QS04.
- Ruling 8: a host port searched for each worktree, QS04; the host port is never 7000,
  whether searched for or set by hand.
- Ruling 9: what the pin does not cover, stated above by QS03.
- Ruling 10: the guest's packages from a dated `snapshot.debian.org` timestamp, QS04,
  with QS06 to find out whether the guest image can be built and hosted on GitHub.

QS03's particulars are above, and QS04's under Consequences.

### The supported host

Ruling 4: macOS on arm64 is the only supported host, and Linux is recorded as untested.
The installer refuses any other host, and `just initialize` skips smolvm there; Studio's
installer refuses any other host too. CI never installs smolvm or boots a machine, since
no runner offers the hypervisor, and `just check` runs neither smolvm nor either
installer.

## Consequences

Machine state now lives outside the worktree, and deleting a worktree leaves it behind.
`just smolvm-purge` removes it from its own worktree, and `--orphan` removes it once the
worktree is gone; each marker names its worktree, so an orphan can be traced.
[Develop locally](../how-to/develop-locally.md#smolvm) says how. Lock entries and the
parents stay for good unless removed by hand. Even `just smolvm --version` makes the
state. smolvm's sparse templates beside the binary, of 10 GB and 20 GB apparent size,
and its image caches in the state, take disk.

The stamp follows Apalache's model. It detects drift and damage in a tree the installer
wrote; it does not detect a stamp rewritten by hand to match a changed tree. It does not
vouch for the two first-use templates it leaves out, and smolvm uses a plain template at
either name as it finds it, so every install starts from a new, empty directory and
never carries old ones. The repair for a damaged template is to remove
`.tools/smolvm/overlay-default.ext4` and `storage-template.ext4`: smolvm expands them
again on its next use, and `--check` still passes. The ad hoc signature shows that `smolvm-bin` is intact against
its own embedded hashes and says nothing of who built it; the release's checksum is the
only provenance. Every `--check`, so every `just smolvm`, runs both `codesign` reads.
macOS's `/usr/bin/tar`, which the installer runs, ignores `TAR_OPTIONS`; the installer
unsets it and its BSD and GNU siblings anyway.

Unlike Apalache's, this install is locked against its users: a reinstall is refused
while any smolvm command of the worktree runs, and a command is refused while a
reinstall runs. The cost is that a command lasting a session blocks every other smolvm
command for that worktree, its purge and its reinstall, until it ends; the launcher's
and the purge's refusals name the process to end.

The evidence that the state link is used as it is written is narrower than first asked
for. The kernel's sandbox log did not record smolvm-bin's refusals on this host, so the
evidence is smolvm's own error and the relink: under a sandbox profile that refused
every new name in `/tmp`, a 60-byte root failed at the alias for its agent socket,
named by smolvm's own error, while roots of 11 and 29 bytes booted, served and listed,
and a machine was found again, with a file its guest wrote before the stop, after the
link was removed and made again.
So a state link within the limit makes no fatal alias attempt. That smolvm never
attempts an alias at all is not shown.

By its source, not run, smolvm does not refuse to make a machine on a host without
Rosetta (QS01 claim 3), and the launcher does not test for it: whatever makes a machine tests first, as `just studio up` does. smolvm
keeps its usage journal, on by default and uploaded only when its configuration says
so, inside the state directory, and the purge removes it with the rest.

The guest reads the worktree and the primary checkout's `.git`, and can send what it
reads anywhere egress reaches. That is accepted under ruling 2; ruling 6's hiding is the
only narrowing, and covers what the next paragraphs list.

QS04's `just studio` mounts, from `tools/quint-studio/Smolfile` and the flags
`scripts/studio.sh` adds: the worktree read-only at its own path; one writable
subdirectory, `quint-specs/`, read-write, a tracked file there included, which `up`
makes when absent; the common git directory read-only, which `up` refuses to mount when
it lies inside the worktree; Studio's data directory read-write; and the empty directory
`.tools/studio-empty/`, ignored, mode 0555, over each hidden path, `ai_tmp/`, `.claude/`
and `.codex/`. At each start `up` refuses any file in `quint-specs/` or the data
directory with more than one name, a hard link, even when both names lie inside it, and
its refusal says to break the link by copying rather than by deleting a name. `.claude/`
and `.codex/` are hidden whole, so Git inside the guest sees their tracked files as
deleted. By the maintainer's ruling, the guest may read everything else, later contents
included: every tracked file but those under the hidden paths, whose committed content
the common git directory still carries; the ignored trees `.tools/` (the installs, their
stamps, `smolvm-state-id` and the locks), `.pixi/`, `.quint/`, `target/`,
`fuzz/target/`, `loadgen/target/`, `tools/quint/node_modules/` and `.lycheecache`, and
any other ignored path not hidden; the whole common git directory, with every worktree's
path and index, the reflogs, local branches, stashes and every object; Studio's data
directory; and Apple's Rosetta runtime at `/mnt/rosetta`. Nothing private may be staged,
committed or stashed in any worktree of this repository, since the guest reads it there.
`up` refuses while a `.env` or `.env.*` other than `.env.example` sits at the worktree's
root, naming it, and while a `.cache` does; one made while Studio runs is readable at
once.

The Smolfile asks smolvm for `block_private` and denies `127.0.0.0/8` and `::/0`. QS04
showed every IPv4 address of the host and its network that an undenied control reached
refused, and a public HTTPS host reached. smolvm accepted the IPv6 entry, but its effect
was not observable on a network that gave the guest no IPv6 route; it is meant to close
all guest IPv6, public included, untested, narrowing ruling 2's open egress to IPv4. `up`
therefore also refuses, before every `serve` and at every confirmation, a guest with an
IPv6 default route or a global or unique-local IPv6 address. A guest with only a
link-local address passes that check, and whether it can reach the host over link-local
rests on the untested denial.

Studio's data directory lives outside the worktree, in
`~/Library/Caches/pachinko/studio/<worktree>-<hash>/data/`, named as the state directory
is, beside its identity record `identity`, which records the worktree's physical path
and its id from `.tools/smolvm-state-id` and is never mounted. After sign-in it holds a
credential: the Quint session and the AI provider's keys, with the executable
`bin/quint-loops` Studio downloads, which `up` lists by name, and its telemetry salt. It
is used only while its identity record names this worktree, and never adopted otherwise;
one whose worktree is gone is deleted by hand, since no tool deletes it. An `up`
interrupted while making it can leave the directory without `data/`, empty or holding
`identity` or the sidecar `identity.new` that `identity` is written through; `up` and
`down` refuse it, and the refusal names the removal by hand, which nothing runs for the
user. `up` makes the parent `~/Library/Caches/pachinko/studio/` when absent, mode 0700,
held to the same rule as `smolvm/`, and `down` checks it the same way. `down` deletes
the machine and its records, `.pachinko-studio-digest` and `.pachinko-studio-port` in
the state directory, keeps the data directory, and prints the command that deletes it,
guarded by the device and inode of the directory and its `data/` and crossing no mount
point; it never runs it. The line is for that moment alone: a later `up` reuses the same
directory, which the guard does not tell apart, so `down`'s lead-in on standard error
says to run the line only before any later `up`. What `down` loses is the machine's
disk: the guest's packages, the extraction, the provisioning records, the objects the
guest's git wrote, its call record and Studio's code graph cache, which the next scan
rebuilds. The call record keeps each argument of every call that reaches the wrapper as
given, until `down`, so a credential must never be passed on a git command line in
Studio. `up` refuses while the host's `instances/` under the data directory is not
empty, since Studio's instance record holds a token, and prints the recovery, which
keeps the sign-in. In the guest a tmpfs covers `instances/`, and `serve`'s log, which
holds the token, is on tmpfs too.

The port lock, `~/Library/Caches/pachinko/studio/ports.lock`, is one for every worktree,
held from the port search until the started machine is seen listening, and, like the
other lock entries, never removed by a tool. `up` searches 7100 to 7199 for a new
machine; `STUDIO_UI_PORT` sets any port from 1024 to 65535 but 7000 instead, never
searched around. A machine keeps its recorded port; when another process holds it, `up`
refuses rather than move it. Ports are read with `lsof` as the user, which cannot see a
listener of root or another user: smolvm may then bind beside it or fail with
`Address already in use`, and `up`'s refusal names that listener as possible and
`STUDIO_UI_PORT` as the way out.

The guest's packages come from the `snapshot.debian.org` timestamp in
`tools/quint-studio/snapshot.txt`, with no fallback, over HTTP with apt's signatures
checked and their expiry not, so an older genuinely signed index can be replayed by
someone on the network path until QS06's image ends it. A change to that file, the
Smolfile, `provision.sh`, the wrapper, either pin or `STUDIO_UI_PORT` changes the
machine's digest, and `up` refuses the machine until `down` and `up`.

`up` refuses drift of its own inputs and of what smolvm's listing and the publisher's
listeners show, before and after every start and `serve`. The listing does not show
everything, and the launcher releases its locks between `just studio`'s calls, so
changing a Studio machine by hand with `just smolvm`, or running `just smolvm` on it
while `just studio` runs, is unsupported; `just studio down`, then `up`, is the way
back. The guest's extraction stamp records which AppImage the extraction came from; `up`
compares it with the pin but does not hash the extracted tree again, so a change made to
the tree inside the guest is not seen. When the launcher refuses every call, as with a
failing stamp or a busy lock, a refused `up` cannot stop the machine: it says the
machine may still be serving and names `just studio stop`. [Run Quint
Studio](../how-to/run-quint-studio.md) is the procedure.

QS05 wires agents to Studio's MCP server by a launcher, `just studio mcp`, a command
Claude Code starts and talks to on standard input and output. It checks this worktree's
machine as `status` does, reading no token, and that the `serve` `up` started for this
worktree is running; then it runs Studio's own `mcp` command in the guest through the
launcher's `machine exec -i`, with its standard input passed on. No port is published
for it, and nothing listens on the host for MCP; QS04's UI port, the machine's contract
and its digest are unchanged. Before it starts anything it refuses in one line on
standard error, exit 1, with nothing on standard output, making, booting and changing
nothing: when `CLAUDE_PROJECT_DIR`, which Claude Code sets for the server, is unset or
names another directory than the worktree it runs in; when the machine or its state is
absent, the machine is not running, or `serve` is not running as `up` started it; when
the machine was made from other inputs; when a lock is busy; and when any other check
fails. A refusal of the launcher's is passed on as it is. [Run Quint
Studio](../how-to/run-quint-studio.md#connect-claude-code) quotes the lines.

The configuration is per session, by the maintainer's ruling:
`claude --mcp-config '{"mcpServers":{"quint-studio":{"command":"just","args":["studio","mcp"]}}}'`
names the one server, with no port and no credential. Nothing is registered, so a
session has Studio's tools only when it is started with the flag, and the same flag
serves every worktree. A committed `.mcp.json` was not taken: Claude Code loads one
without asking in `claude -p` runs, Agent SDK sessions and cloud sessions, so every such
session in a worktree would start `just studio mcp` with no task asking for it, and the
first would hold the locks below while Studio runs. Local scope,
`claude mcp add --scope local`, was not taken either: it writes Claude Code's
configuration in the home directory, outside the worktree, and the registration stands
for every later session of that contributor in that project until it is removed.

Who can call the tools. On the host, any process of the user's that can run
`just studio mcp` in this worktree while the machine runs and passes the checks, and
every Claude Code session started there with the flag, which asks for no approval. In
the guest, any process that reaches Studio's own operator endpoint,
outside the launcher's locks. Listing the tools needs no sign-in; a call needs Studio's
sign-in, made in the UI, and acts as the signed-in user. The calls reach what the mounts
give Studio, the worktree read-only, `quint-specs/` and the data directory read-write,
the common git directory read-only and the hidden paths not at all, and the guest's
egress. The one narrowing is time: the server answers only while `up`'s machine and
`serve` run.

The session holds the locks. The launcher holds the install lock and the state lock for
the session, as for any smolvm command, and `just studio mcp` takes
`.tools/quint-studio.lock` before its checks and keeps it through the session, so that
no `just studio` action and no second session acts between its checks and the
launcher's locks. While a session is connected, `just studio up`, `status`, `stop` and
`down`, `just smolvm`, its purge, a second session, `just install-smolvm` and
`just install-quint-studio` are refused; all but the two installers name the processes
that hold the lock. The maintainer accepted that hold. The locks free when the session
closes the server's input.

What stays open, of which the maintainer accepted the first two, the bound and
`SHELLOPTS`:

- The launcher makes or repairs its state under its own locks, which `just studio mcp`
  cannot hold across its calls. So a purge that wins after `down`, between the check of
  the state and the first launcher call, or the `/tmp` link removed then, has the state
  made again before the refusal; and smolvm's exec may record a running machine whose
  agent it cannot reach as unreachable.
- After the exec, standard error is the launcher's: its own refusal, or its sentinel and
  then smolvm's own error when `machine exec` fails, as for a machine stopped by hand.
  Neither is one line of `just studio mcp`'s.
- A `serve` that hangs, or exits after the checks, gives a session whose listing answers
  and whose calls answer `[unavailable]` or time out. Only a tool call tells, and a
  refusal starts nothing.
- The bound of 30 seconds, Claude Code's default startup timeout, is a target measured
  at QS05; nothing times a check out, so a stalled `machine ls`, `--check` or `lsof` is
  unbounded.
- An exported `SHELLOPTS=noexec` makes the recipe's shell exit 0 without running the
  script, so nothing refuses.
- The check binds the server's working directory, where `just` finds its `Justfile`, to
  `CLAUDE_PROJECT_DIR`, not to the worktree the session started in. If Claude Code gave
  another checkout, such as the primary one, as both, the server would reach that
  checkout's machine. In QS05's session it gave the worktree.

## Alternatives

- **State inside the worktree**, as the spike ran it with a relative root: the guest
  would see it, registry tokens included, unless hidden by a mount of its own, against
  smolvm's limit on mounts, and every command would have to run from the worktree's
  root. Ruling 5 took it out.
- **A plain directory in `/tmp`**: short enough, but a restart empties it.
- **`--state-dir`**: smolvm always makes it absolute, so a root inside a worktree
  overruns the limit.
- **pixi or `tools.txt`**: neither can hold smolvm (QS01 claim 14). smolvm also ships on
  PyPI as `smolmachines`, which claim 14 did not cover and this record has not weighed.
- **The launcher in the recipe's body**: the later tickets call it without `just`, and
  their callers read smolvm's standard output alone.
- **Waiting for a busy lock**: a busy lock is refused at once instead, naming its holder
  where it can.
- **Removing a lock entry** after use: two callers that found and missed a removed entry
  would hold two locks.
- **The tree's digest committed in the pin file**, so a hand-written stamp would fail:
  it changes the pin's three keys and every bump, and was not taken.
- **The installer expanding both templates itself**, so the digest covers them: it needs
  a zstd decompressor macOS does not ship, a new dependency.
- **The launcher refusing a mount outside the worktree**: it ties the launcher to
  smolvm's argument syntax and still allows a writable mount of the whole worktree.
- **Studio's MCP endpoint on a published port**, in place of QS05's launcher: the
  endpoint listens on guest loopback on a port that changes at every start of `serve`
  (QS01's Facts for QS05), so `-p`, which needs a fixed port on `0.0.0.0`, cannot
  publish it without a forwarder in the guest. By smolvm's help, not tried,
  `--auto-ports` publishes every guest listener at the same port on host loopback: the
  host port would be Studio's random one, never searched for or set by hand as QS04's port rule requires, and a taken host
  port is skipped silently, leaving whatever holds it to answer. The approved layout
  has `auto_ports = false`. The maintainer gave no leave for a proof, and the route
  was not built.

## What would reopen this

smolvm in a registry pixi or cargo-binstall can install from with a checksum the
lockfile holds, which would retire the installer and the pin file. A Developer ID
signature on its releases, which would give the binary a provenance beyond the release
checksum. A smolvm whose socket paths no longer limit the root, which would retire the
state link. A CI runner that offers the hypervisor, or a supported Linux host. Upstream
publishing Studio itself with a checksum, which would reopen QS03's pin.

## Related pages

- [Decision 0021: A project-managed Quint CLI](0021-project-managed-quint-cli.md)
- [Decision 0011: Tool manager](0011-tool-manager.md)
- [Develop locally](../how-to/develop-locally.md)
- [Run Quint Studio](../how-to/run-quint-studio.md)
- [Maintain dependencies](../how-to/maintain-dependencies.md)
- [Security model](../explanation/security-model.md)
