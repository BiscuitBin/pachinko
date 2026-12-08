---
title: "Run Quint Studio"
kind: "how-to"
audience: [contributor, maintainer, agent]
canonical_for: [quint_studio_workflow]
requires: []
---

# Run Quint Studio

`just studio` runs Quint Studio's headless server, `serve`, from the AppImage
`tools/quint-studio/studio.txt` pins, inside this worktree's own smolvm machine,
publishes its UI on host loopback for your browser, and, as `just studio mcp`, serves
Studio's MCP tools to a Claude Code session.
[Decision 0023](../decisions/0023-quint-studio-machine.md) is the record: what the
machine may read, write and reach, and why. It runs on macOS on Apple silicon alone, and
from a worktree of this repository, never from the primary checkout.

## Before the first run

Check for Rosetta, and install it with `softwareupdate --install-rosetta` if the test
fails; then install both pins. Each install reaches the network unless its stamped
install is already in place:

```console
test -e /Library/Apple/usr/libexec/oah/RosettaLinux/rosetta
just install-smolvm
just install-quint-studio
```

`just initialize` runs `just install-smolvm` but not `just install-quint-studio`.
`just studio up` refuses, before it boots anything, without either stamped install, on a
host without Rosetta, from the primary checkout (whose `.git` is a directory, which the
machine would mount whole) or from a worktree whose common git directory lies inside it,
and while a `.env` or `.env.*` other than `.env.example`, or a `.cache`, sits at the
worktree's root. Move such a file or directory out of the worktree, then run `up` again.

## Start, check, stop and remove

```console
just studio up
just studio status
just studio stop
just studio down
```

`up` makes this worktree's machine, `pachinko-studio-<worktree>-<hash>`, from
`tools/quint-studio/Smolfile`, starts it, provisions it once and starts `serve`. The first
`up` pulls the image and installs the guest's packages, which takes minutes. A later
`up` starts a stopped machine on its recorded port, and confirms a running one and
reuses it. Before it prints anything, `up` confirms the machine: its listing, its port
record, the checks inside the guest, every listener on the port its own, 401 without
the token and 200 with it. Then it prints two lines on standard output:

```text
just studio: open http://127.0.0.1:<port>/?token=<token>
just studio: port <port>
```

Everything else it says goes to standard error. The token is new at every start of
`serve`. `just studio` writes it to no file and passes it in no argument, so do not
redirect standard output to a file or a log. A browser keeps the URL in its history and
the cookie in its profile until you clear them, so open the URL in a private window and
close it when done. The token dies when `serve` stops.

`status` says whether the machine exists and runs, with the pinned Studio version and,
while it runs, the same URL, the port and the publisher's pid, after the same
confirmation. It makes nothing and never starts or stops anything. After a restart of
the Mac the launcher's link in `/tmp` is gone, and `status` refuses until `up` makes it
again; it refuses too while the launcher's state lock beside the state directory is
missing, which the launcher would otherwise make.

`stop` stops the machine and keeps it, its records and Studio's data. `down` deletes the
machine and its records, keeps Studio's data directory, and prints on standard output
the command that deletes that directory, guarded by its device and inode; `down` never
runs it. Run it only straight after that `down`, before any later `up`: the guard proves
the directory is the same one, not that Studio is stopped, and `up` reuses the
directory, so the line would then delete the sign-in and projects that `up` serves.

Every refusal of these four exits 1 with a line beginning `just studio:`; `mcp`'s are
under [Connect Claude Code](#connect-claude-code). A refused `up` stops this
worktree's machine if smolvm lists it running, so nothing of the worktree is left
serving. When the launcher itself refuses that stop, as with smolvm's stamp failing, a
busy lock or a symbolic link under the state directory, `up` says the machine may still
be serving, passes the launcher's message on, prints no URL and names
`just studio stop`.

## Sign in and open the worktree

Open the printed URL. Studio sets its token as the cookie `quint_studio_token` for
`127.0.0.1`, then asks you to sign in to your Quint account and to an AI provider. The
worktree is mounted at its own path in the guest, and `serve` trusts that folder, so open
the worktree's path as your project there.

The cookie belongs to `127.0.0.1` whatever the port, so with two worktrees' Studios open
in one browser, each tab may sign the other out; open that worktree's printed URL again,
from `just studio status`. The token, and so the cookie, dies when `serve` stops.

The AI provider's sign-in once failed, with `[loops] auth.login failed` in Studio's log,
and after `just studio stop` and `just studio up` it worked. Its cause was not found.

## Connect Claude Code

`just studio mcp` is Studio's MCP server: a command Claude Code starts and talks to on
standard input and output. It runs Studio's own `mcp` command inside this worktree's
running machine, through the launcher, so no port is published for it and nothing
listens on the host for MCP. Nothing registers it, in the worktree or in your home
directory; you connect it for one session at a time. With `just studio up` done, start
Claude Code at the worktree's root, not in a directory below it, since
`CLAUDE_PROJECT_DIR` must name the root itself:

```console
claude --mcp-config '{"mcpServers":{"quint-studio":{"command":"just","args":["studio","mcp"]}}}'
```

Run `/mcp` in the session to see the server, `quint-studio`, and its tools. A session
started without the flag has no Studio server. The same line serves every worktree, and
`just` must be on the `PATH` Claude Code starts with. If `up` ran with `STUDIO_UI_PORT`
set, set the same value where you start Claude Code, as for `status`:

```console
STUDIO_UI_PORT=7300 claude --mcp-config '{"mcpServers":{"quint-studio":{"command":"just","args":["studio","mcp"]}}}'
```

Listing the tools needs no sign-in. A tool call needs the sign-in you made in Studio's
UI, and acts as the account signed in there; without it, calls answer
`[missing] sign in required`. So [sign in](#sign-in-and-open-the-worktree) first.

Before it starts Studio's command, `mcp` checks the machine as `status` does, without
reading the token, and checks that the `serve` `up` started for this worktree is
running. It makes, boots and changes nothing. A refusal exits 1, writes nothing on
standard output and is one line on standard error, and the session then has no Studio
server. To read the line, run the command yourself at the worktree's root, with its
input closed; if the checks pass, Studio's command starts and ends when it reads the end
of that input:

```console
CLAUDE_PROJECT_DIR="$PWD" just studio mcp </dev/null
```

The four lines below answer, in order: no machine, or its state incomplete, as after
`down`; the machine not running, `<state>` being smolvm's word for it, such as
`stopped`, or `running with no pid` when smolvm lists it running without its process;
`serve` not running as `up` started it; and `CLAUDE_PROJECT_DIR`, which Claude Code sets
to the session's project, naming another directory than this worktree's root, whose
physical path the line gives as `<path>`.

```text
just studio: refused: Quint Studio's MCP server needs this worktree's machine, and there is none or its state is incomplete; run just studio up
just studio: refused: Quint Studio's MCP server needs this worktree's machine running, and smolvm lists <name> as <state>; run just studio up
just studio: refused: Quint Studio's serve is not running in <name> as just studio up starts it, so its MCP server cannot answer; run just studio up
just studio: refused: CLAUDE_PROJECT_DIR does not name this worktree, <path>, so Quint Studio's MCP server was not started here; start Claude Code in the worktree whose machine it should reach
```

An unset `CLAUDE_PROJECT_DIR` is refused too, in a line that names the worktree to set it
to. A machine made from other inputs is refused naming `just studio down`, then
`just studio up`; if the input is `STUDIO_UI_PORT`, set it as above instead. While
another process holds this worktree's lock, the line names the lock and the processes
that hold it, such as another session's `/bin/sh` and `smolvm-bin`. Any other
failed check gives a line that names `just studio status` and then `just studio up`. A
refusal of the launcher's own is passed on as it is, beginning `smolvm launcher:
refused:`, as when `XDG_CONFIG_HOME` is set where Claude Code starts. Before any of
these checks, what refuses every `just studio` action refuses `mcp` too, in the same
line, beginning `just studio:` without `refused:`: pixi's Python missing, for example,
names `just initialize`. So does a hangup, interrupt or termination signal that reaches
`mcp`'s script before Studio's command starts: `just studio: interrupted by a signal`.

A connected session holds this worktree's locks: the launcher's two, as any smolvm
command does for its run, and `.tools/quint-studio.lock`. Until it ends,
`just studio up`, `status`, `stop` and `down`, `just smolvm`, `just smolvm-purge` and a
second session in this worktree are refused, each naming the processes that hold the
lock, and so are `just install-smolvm` and `just install-quint-studio`. Two of those
lines mislead: `status`'s ends `run just install-quint-studio`, and
`install-quint-studio`'s says another install holds the lock; in both the holder is the
session. So end the session before `stop`, `down` or `status`: quitting Claude Code
closes the server's input, and the launcher and smolvm then end and free the locks. If
the server's first process, `just`, is killed while that input stays open, the launcher
and smolvm go on and keep all three locks until it closes. Only `kill -9` of the
launcher itself frees its two early, as [decision
0023](../decisions/0023-quint-studio-machine.md) says; smolvm keeps
`.tools/quint-studio.lock` until it ends.

One session per worktree connects; a second is refused. Independent worktrees run side
by side, each session reaching its own worktree's machine.

[Decision 0023](../decisions/0023-quint-studio-machine.md#consequences) lists what is
left open. One case needs a step of yours: when the session lists Studio's tools but
its calls answer `[unavailable]` or time out, `serve` hung or exited after the checks.
End the session, run `just studio up`, and start a new one.

## Ports

`up` gives a new machine the first free port of 7100 to 7199, searched under a lock every
worktree shares, `~/Library/Caches/pachinko/studio/ports.lock`. `STUDIO_UI_PORT` sets the
port by hand instead: a decimal number from 1024 to 65535, never 7000, which is Studio's
own port in the guest. `up` never searches around it, and refuses it if another process
holds it.

```console
STUDIO_UI_PORT=7300 just studio up
STUDIO_UI_PORT=7300 just studio status
```

A machine keeps its port for good. If another process holds it at the next `up`, `up`
refuses: end that process, or run `just studio down`, then `up`. The value of
`STUDIO_UI_PORT` is one of the machine's inputs, so `status`, `mcp` and every later `up`
need the value the machine was made with, or none if it was made without one; with another,
they refuse the machine as made from other inputs. `stop` and `down` do not read it.

The UI is published on `127.0.0.1` and `[::1]` alone, and `up` and `status` refuse unless
those two listeners, and no others on the port, are the machine's. Ports are read with
`lsof` as you, which may not list a listener of another user's or root's process; such a
listener reads as free, and smolvm may bind beside it, or fail to bind with
`Address already in use` and no holder named. Then end that listener, or run
`just studio down` and `up` again with `STUDIO_UI_PORT` set to a free port. Another
process that listens on a searched port while `up` starts the machine there is a
collision: `up` deletes the new machine and searches on from the next port. On a port
set by hand it refuses.

## Where things live, and what deleting each loses

| Path | What it is | What removes it, and what that loses |
| --- | --- | --- |
| `~/Library/Caches/pachinko/studio/<worktree>-<hash>/data/` | Studio's data directory, mounted read-write at Studio's data path in the guest: your Quint sign-in, the AI provider's credentials, every project, the executable `bin/quint-loops` Studio downloads, and its telemetry files. | The guarded line `down` prints. Deleting it, or letting a cleanup tool empty `~/Library/Caches`, signs Studio out and loses every project. |
| `~/Library/Caches/pachinko/studio/<worktree>-<hash>/identity` | The identity record: the worktree's physical path and its id from `.tools/smolvm-state-id`. Never mounted. | The same line. |
| `~/Library/Caches/pachinko/studio/ports.lock` | The port lock every worktree shares. | No tool. Remove it by hand while no `just studio` runs: `/bin/rm -- ~/Library/Caches/pachinko/studio/ports.lock`. |
| `~/Library/Caches/pachinko/smolvm/<worktree>-<hash>/` | The worktree's smolvm state, [as Develop locally lists it](develop-locally.md#where-the-machines-state-lives), with the machine's disk and `up`'s two records, `.pachinko-studio-digest` and `.pachinko-studio-port`. | `down` deletes the machine and the two records; `just smolvm-purge` then removes the state. |
| `.tools/studio-empty/` | An empty directory of mode 0555, mounted over each hidden path. Ignored. | Nothing needs to; it goes with the worktree. |
| `quint-specs/` | The one writable subdirectory, made by `up` when absent. | Yours: Git sees what is written there. |

`down` loses what lives on the machine's disk: the guest's packages, the extracted
AppImage, the records of provisioning, the objects the guest's git wrote, its record of
git calls and Studio's code graph cache, which the next scan rebuilds. It keeps Studio's
data: after `down` and `up`, the sign-in, the provider, the project and its scan read as
before.

Studio's data directory is used only while its identity record names this worktree's
path and id; otherwise `up` refuses, mounts nothing and never adopts it. If the checkout
the record names is gone, delete the directory yourself: no tool does. An `up`
interrupted while making the directory can leave it without `data/`, holding nothing,
`identity` or `identity.new`; `up` and `down` then refuse it, and nothing removes it for
you. If `/bin/ls -la '<directory>'` shows no `data/` in it, nothing is in it to lose:
remove it with `/bin/rm -rfx -- '<directory>'`, then run `up` again. Once no worktree's
directory is left under `~/Library/Caches/pachinko/studio/`, remove `ports.lock` as the
table shows, then the parent with `/bin/rmdir ~/Library/Caches/pachinko/studio`.

Each `up` lists on standard error, by name, every executable file under the data
directory, since what Studio downloads there is outside the pin.

`up` refuses while the host's `instances/` under the data directory holds anything,
since Studio's instance record holds a token. In the guest a fresh tmpfs covers it at
every start, so Studio's records never reach the host; anything there was written
without that cover. The refusal prints the way out, with the data directory's full path
for `<data>`, and it keeps the sign-in. First stop the machine:

```console
just studio stop
```

Go on only once that prints `just studio: machine <name> stopped`:

```console
/bin/ls -la '<data>/instances'
/bin/rm -rfx -- '<data>/instances'
just studio up
```

A token found there is of a stopped `serve`, so dead, and worth reporting.

## What the guest can read, write and reach

The worktree is mounted read-only at its own path, and the common git directory, the
primary checkout's `.git`, read-only at its own. Of the host's files, the guest writes
only in `quint-specs/` and in Studio's data directory; a file it makes in `quint-specs/`
is yours on the host. At each start `up` refuses any file in either with more than one
name, a hard link, even when both names lie inside the directory; break the link by
copying, as the refusal shows, rather than by deleting a name. The guest cannot change a
tracked file outside `quint-specs/`, `.git`, the common git directory or any ignored
tree the host runs or loads. A tracked file inside `quint-specs/` it can change; read
the diff.

`ai_tmp/`, `.claude/` and `.codex/` are hidden: each lists as empty in the guest.
`.claude/` and `.codex/` hold tracked files, so Git inside the machine sees those files
as deleted. Never stage or commit from inside Studio.

Everything else the guest can read, and, its egress being open, send:

- every tracked file but those under the hidden paths, whose committed content the
  common git directory still carries;
- the ignored trees `.tools/` (the installs and their stamps, `smolvm-state-id` and the
  locks), `.pixi/`, `.quint/`, `target/`, `fuzz/target/`, `loadgen/target/`,
  `tools/quint/node_modules/` and `.lycheecache`;
- the whole common git directory: every worktree's path and index, the reflogs, local
  branches, stashes and every object it holds;
- Studio's own data directory, with its credentials;
- Apple's Rosetta runtime, at `/mnt/rosetta`;
- anything else that is not hidden, and every later content of each of these.

So never stage, commit or stash anything private in any worktree of this repository: the
common git directory carries it to the guest. A root `.env` or `.env.*` made while
Studio runs is readable at once, since `up` checks only at its start.

The guest reaches the public internet over IPv4. smolvm is asked to refuse its traffic
to private, internal and link-local destinations and to the host's loopback, and on the
day it was tested each such address of the host and its network was refused. The
Smolfile also denies every IPv6 destination. smolvm accepted that denial, but its effect,
public or link-local, was not observable on a network that gave the guest no IPv6 route,
and is unshown. So `up` also refuses a guest with an IPv6 default route or a global or
unique-local IPv6 address, before every `serve` and at every confirmation. A guest with
only a link-local address passes this check; whether it can reach the host over
link-local rests on that denial and on a probe that timed out.

Studio is not hermetic: the pin covers none of what it downloads, updates or sends once
it runs ([decision 0023](../decisions/0023-quint-studio-machine.md#studios-pin-and-what-it-does-not-cover)).

## Git inside the machine

The guest's `git` is `tools/quint-studio/git-wrapper.sh`, in front of the real one. For a
call on the mounted repository, its new objects go to `/root/.pachinko-git-objects` on
the machine's disk, and the mounted objects are read beside them; the mounted common git
directory is read-only, so nothing reaches the host's repository either way. Any other
repository is left alone, `init` and `clone` are never redirected, and an object
directory the caller sets is kept. Every call that reaches the wrapper is recorded on
the machine's disk, with each argument as given, until `down`, so never pass a
credential on a git command line in Studio. If the wrapper cannot append the record
line, the call exits 125.

Git aliases are outside that guarantee. Inside an alias git puts its own directory first
on `PATH`, so the `git` a `!git ...` alias runs is the real one, not the wrapper, and it
inherits the redirect. A shell alias that named another repository wrote its object to
the guest's redirect directory, not to that repository, and an `init` run through an
alias made a repository with no `objects/` of its own. The host's common git directory
was never written: it is mounted read-only.

Studio's scan of this repository made about 4,000 git calls. Each exited 0, except those
that exit the same on a host checkout in the same state: `ls-files --error-unmatch` for
an untracked path, and `merge-base HEAD @{upstream}` on a branch without an upstream.

## The guest's packages

Provisioning installs the guest's packages from the one `snapshot.debian.org` timestamp
`tools/quint-studio/snapshot.txt` names, with no fallback to a live mirror, and records
each package's origin. The image has no CA certificates, so the snapshot is fetched over
HTTP, with apt's Release signatures still checked and their expiry not, since a fixed
snapshot's lapses. An older index Debian genuinely signed could therefore be replayed by
someone on the network path. QS06 looks at building the guest's image instead, which
would end that.

A change to that file, the Smolfile, `provision.sh`, the wrapper, either pin or
`STUDIO_UI_PORT` changes the machine's digest, and `up` refuses the machine until
`just studio down` and `just studio up` make it again, keeping Studio's data.

## What is not supported

Changing a Studio machine by hand with `just smolvm`, such as `machine update`,
`mount add` or a purge, or running `just smolvm` on it while `just studio` runs, is
unsupported. `up` checks its own inputs, the Smolfile, smolvm's listing and the
publisher's listeners, which do not show every change; `just studio down`, then `up`, is
the way back. The extraction's stamp records which AppImage the extraction came from;
`up` does not hash the extracted tree again, so a change made to it inside the guest is
not seen.

Every `just studio` action runs smolvm through the launcher, so it is refused, naming the
holder, while another smolvm command holds this worktree's launcher locks, such as a
connected `just studio mcp`. `just studio` holds `.tools/quint-studio.lock` for each
action's whole run, and `mcp` for its whole session, so `just install-quint-studio` is
refused meanwhile.

## Related pages

- [Decision 0023: A project-managed machine for Quint Studio](../decisions/0023-quint-studio-machine.md)
- [Develop locally](develop-locally.md)
- [Commands](../reference/commands.md)
- [Configuration](../reference/configuration.md)
- [Security model](../explanation/security-model.md)
