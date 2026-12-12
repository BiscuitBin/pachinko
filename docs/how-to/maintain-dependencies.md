---
title: "Maintain dependencies"
kind: "how-to"
audience: [maintainer, agent]
canonical_for: [dependency_maintenance]
requires: []
---

# Maintain dependencies

The manifests write full `x.y.z` caret ranges, and `Cargo.lock` is the pin: committed and
marked `linguist-generated`. Every recipe that builds, tests, lints or documents the
workspace passes `--locked`, so it fails rather than rewrite the lockfile; `just
deps-unused` does not pass the flag, and the snapshot recipes run `just lock-check` first
and then run offline. This is [decision 0007](../decisions/0007-dependency-policy.md), a
stated deviation from the games' exact-pin rule, because a library that writes `=1.2.3`
poisons every downstream resolution: two crates pinning different patch releases of one
dependency cannot be built together. The tools are the other way round: `pyproject.toml`
pins each one exactly, and `pixi.lock`, committed beside it, records the resolution.
Renovate reads the pins ([decision 0018](../decisions/0018-renovate.md)) and lists every
pending move on its dependency dashboard, an issue in this repository. Nothing opens
until you approve that move there, with one exception: once vulnerability alerts are
enabled on the repository, a vulnerability-fix pull request opens without approval.
Renovate never merges. What it does not read is below, under
[What the updater proposes and what stays manual](#what-the-updater-proposes-and-what-stays-manual).

## What the updater proposes and what stays manual

`renovate.json` at the repository root names every pin Renovate reads, and every rule
in it waits for a dashboard click while `:dependencyDashboardApproval` is in its
`extends`, vulnerability fixes excepted. An approved pull request runs the same jobs as
any branch, with `contents: read` and no secret. Read its diff as you would anyone's;
the security model lists what the app itself may do
([Security model](../explanation/security-model.md)).

After editing `renovate.json`, validate it from the repository root with no file
argument, which makes the validator find the file and check it as repository
configuration; given the path, it checks it as global configuration instead:

```console
npx --yes --package renovate@44.181.1 -- renovate-config-validator --strict
```

The version is pinned in the command because a bare `--package renovate` can resolve a
cached release too old to read the file. It needs Node's `npx` and reaches the network.
By the maintainer's choice on 2026-10-24 it stays this ad-hoc pinned command rather
than a `Justfile` recipe, and outside `just check`.

| Group | What moves |
| --- | --- |
| `crates` | `Cargo.lock`, `fuzz/Cargo.lock` and `loadgen/Cargo.lock` within the caret ranges, or a range itself when a release falls outside it, which is the diff to read |
| `github actions` | each remote action's SHA with its version comment, in the workflows and the `setup` action |
| `rust toolchain` | `channel`, `rust-version` in the three manifests, and the `Dockerfile`'s build-stage `rust` tag and digest |
| `distroless base` | the run stage's digest under its `nonroot` tag |
| `pixi bootstrap` | `requires-pixi` in `pyproject.toml` and `pixi-version` in the `setup` action, together |
| `cargo-nextest` | the pin in `pyproject.toml` and `nextest-version` in `.config/nextest.toml`, together |
| `hook revs` | every hook SHA and comment in both prek configurations, but lychee's |
| `quint` | the `@informalsystems/quint` pin in `tools/quint/package.json`, with `tools/quint/package-lock.json` relocked on the same branch |
| one per pin | the other tool pins in `pyproject.toml`, each line of `tools.txt` and `tools-source.txt`, and the `biscuit-games-tooling` tag |
| lock-file maintenance | the transitive closure of the lockfiles, in three pull requests: `Cargo.lock`, `fuzz/Cargo.lock` and `loadgen/Cargo.lock` together under the `crates` group, `pixi.lock`, and `tools/quint/package-lock.json` under the `quint` group |

Major updates open in a pull request of their own beside their group's, because
Renovate's `separateMajorMinor` is on and takes precedence over a group. A branch that
moves a pixi pin carries its own `pixi.lock` relock, which `just lock-check` and CI's
setup verify like anyone's.

Five moves stay with you:

- **lychee.** `LYCHEE_VERSION` in both of its argument lists must match its rev comment,
  and its tags are prefixed `lychee-v`, so `renovate.json` disables it. Move all three
  together, as [Hook pins](#hook-pins) describes.
- **The allium binary.** Its version and checksums are inside `biscuit-games-tooling`;
  they move when that tag moves ([Moving the Allium binary](#moving-the-allium-binary)).
- **`requires-python`.** pixi owns Python, so `renovate.json` disables the `pep621`
  manager's reading of this floor in `pyproject.toml`; move it with the `python` pin.
- **smolvm.** No manager reads `tools/smolvm/smolvm.txt`, and its machine state has to
  be purged around the move ([Moving the smolvm pin](#moving-the-smolvm-pin)).
- **Quint Studio.** No manager reads `tools/quint-studio/studio.txt`, and upstream
  publishes no checksum, so the maintainer reviews each new build
  ([Quint Studio](#quint-studio)).

A toolchain pull request is a prompt, not a finished change. clippy's lint set moves with
the release, so a red `rust` job on that branch is often new lints, but the job runs
formatting, tests, snapshots and documentation as well: read which step failed. For a lint
failure, check the branch out, run `just clippy`, fix what it finds and push. No manager
reads the version the crate READMEs and the `Dockerfile`'s first comment repeat; update
those on the same branch.
`rust-version` moves only on a minor release; a patch release leaves `1.99` correct. All
three places take their versions from the `rust` image's `-slim-bookworm` tags on Docker
Hub, so the channel never moves to a release that has no image yet.

## Check that the lockfiles still match

```console
just lock-check
```

This runs `cargo update --workspace --locked --offline`, once for the workspace and once
each with `--manifest-path fuzz/Cargo.toml` and `--manifest-path loadgen/Cargo.toml`, `pixi lock --check --offline --dry-run`,
`npm ci --dry-run --offline --prefix tools/quint` for the Quint CLI's lock, and
`scripts/check-apalache-pin.sh`, which fails unless the `quint=` line of
`tools/quint/apalache.txt` is the Quint CLI version both npm files pin
([Moving the Apalache pin](#moving-the-apalache-pin)),
`scripts/check-quint-evaluator-pin.sh`, which fails unless the `quint=` line of
`tools/quint/evaluator.txt` is that version too and the file holds one hash for each
platform `pyproject.toml` lists ([Moving the evaluator pin](#moving-the-evaluator-pin);
a platform added to pixi also needs its asset mapped in `scripts/install-quint-evaluator.sh`),
`scripts/check-smolvm-pin.sh`, which fails unless `tools/smolvm/smolvm.txt` holds
exactly its three keys in their form, reading that file alone
([Moving the smolvm pin](#moving-the-smolvm-pin)), and
`scripts/check-quint-studio-pin.sh`, which fails unless
`tools/quint-studio/studio.txt` holds exactly its four keys in their form, reading that
file alone and never the clock ([Quint Studio](#quint-studio)). None
rewrites a lockfile, installs a package or fetches anything; npm creates its cache and
log directories if they are missing and writes its log there, wherever its configuration
puts them (by default `~/.npm`, outside the worktree). It is gate 2 of
`just check`, so a manifest edited without relocking fails the gate rather than
drifting. Being offline, it fails on a cold Cargo cache rather than fetching the
registry index; `just sync` fills the cache. The npm check needs no cache: a lock that
satisfies `tools/quint/package.json` passes cold, and one that does not fails, as out of
sync on a warm cache and as not cached on a cold one.

## Fetch what the lockfiles name

```console
just sync
```

This runs `cargo fetch --locked` for the workspace, for `fuzz/Cargo.toml` and for
`loadgen/Cargo.toml`, and `pixi install --frozen`: all four lockfiles, exactly as committed, and it never rewrites
any. The fifth lockfile, `tools/quint/package-lock.json`, is `just install-quint`'s
([The Quint CLI](#the-quint-cli)). It reaches the network, so run it while the
network is there, before the offline gates need the sources.

## Update deliberately

```console
just lock            # relock after a manifest edit
just lock-upgrade    # move every crate to the newest version its range admits
```

`just lock` relocks the workspace and the excluded `fuzz/` and `loadgen/` crates against what the
manifests state, then runs `pixi lock` and relocks `tools/quint/package-lock.json` with
`npm install --package-lock-only`. It is not a no-op: a dependency whose range was
edited, or that is new, resolves to the newest version its range admits, not to the
version the range names.
`just lock-upgrade` moves every crate in `Cargo.lock`, `fuzz/Cargo.lock` and `loadgen/Cargo.lock`,
transitive ones included, to the newest version its range admits, which under caret
ranges changes plenty, runs `pixi update`, and runs `npm update --package-lock-only` over
the Quint CLI's transitive packages. Every tool pin is exact, so that moves
transitive packages and one direct one: Python, pinned `3.14.*`, whose patch release can
move. Both recipes reach the network. Read every lockfile diff before accepting them.

## Adding or upgrading a crate

The one normal workspace dependency is still the service's path dependency on
`libpachinko`, and libpachinko gains its first when the specifications define a domain
that needs one. The first external dependencies are harnesses: divan and proptest,
libpachinko's development dependencies for its benchmark and its invariant walk,
libfuzzer-sys in the excluded `fuzz/` crate, and ureq and serde_json in the excluded
`loadgen/` crate ([decision 0007](../decisions/0007-dependency-policy.md)).

1. A version lives in one place: the root `Cargo.toml`'s `[workspace.dependencies]`
   table, and a member crate names the dependency with `workspace = true`. Edit the range
   there. The excluded `fuzz/` and `loadgen/` crates cannot inherit that table and name their
   own, the exception decision 0007 records.
2. Run `just lock`, then read the `Cargo.lock`, `fuzz/Cargo.lock` and `loadgen/Cargo.lock` diffs before
   accepting them.
3. Run `just sync`, so the new sources are fetched while the network is there.
4. Run `just deny`: licences, bans and sources, answered offline.
5. Run `just deps-unused`. It runs cargo-shear, which fails on a dependency no crate
   uses, so a dependency lands with the code that uses it, not before.
6. Run `just check`. A clippy or rustdoc upgrade usually surfaces new findings; fix them
   rather than pinning back, unless the finding is wrong for this project.
7. Run `just audit` for security advisories. It needs the RustSec database over the
   network, which is why it sits outside `just check`; the scheduled `audit.yml` workflow
   runs it too.

A new crate, rather than a new version of one, carries a decision-0007 note, written
beside its range in the manifest and stated in the pull request: what it is for, and why
the crate that takes it cannot do without it. No dependency is added without one.

## The tools in `pyproject.toml`

The `[tool.pixi.dependencies]` table pins every tool, prek among them, exactly, and Python
to `3.14.*`, so its patch release moves with `just lock-upgrade`; `pixi.lock` records the
resolution for each platform
([decision 0011](../decisions/0011-tool-manager.md)). To move one, edit its line, relock
that one package, read the lockfile diff, and commit `pixi.lock` with the manifest:

```console
pixi update <name>
```

Two lists hold what conda-forge lacks, one `name@version` per line, and
`just install-tools` reads both into `.tools/bin`, which Git ignores. It reaches the
network, and skips a version already installed.

- `tools.txt` (cargo-hack, cargo-release and cargo-fuzz today) is binary-only: its pass
  never compiles (`--disable-strategies compile`), so a tool with no prebuilt binary
  fails loudly rather than building at bootstrap. Renovate resolves a `tools.txt` bump on
  crates.io, which does not prove the release archives this pass needs exist, so before
  approving one on the dashboard, check that the tool's release has an archive for
  Ubuntu and for macOS. CI runs `just install-tools` on Linux only, so it catches a
  missing Linux archive after approval and a missing macOS one never.
- `tools-source.txt` (rustqual today) is for a tool with no prebuilt binary at all. Its
  pass may compile, from crates.io source with `--locked`, or take a signed
  cargo-quickinstall build, but never an unsigned upstream release asset
  (`--disable-strategies crate-meta-data`). A line goes here only on a
  decision record that accepts the source build, as
  [decision 0012](../decisions/0012-metrics-gate.md) does for rustqual.

Bump either by editing the line and running `just install-tools`. Move a
`tools-source.txt` pin one release at a time and run `just check` on each, because the
tool is a gate: a rustqual release can move what `just metrics` reports.

Outside both files sit the bootstrap pins: pixi's own version, a floor in `requires-pixi`
in `pyproject.toml` and an exact `pixi-version` on the `setup-pixi` step in
`.github/actions/setup/action.yml`. They move together.

## The toolchain

`channel` in `rust-toolchain.toml`, `rust-version` in the root and fuzz `Cargo.toml`, and
the `Dockerfile`'s build-stage `rust` tag move in Renovate's one `rust toolchain` pull
request, `rust-version` only on a minor release. On its branch run `just
install-toolchain`, then `just clippy`, because the lint set moves with the release and
`-D warnings` turns every new lint into a failure.

## Hook pins

Every remote hook in `.pre-commit-config.yaml` and `.pre-commit-fix.yaml` is pinned to a
full commit SHA, with the release tag as a comment. lychee also carries `LYCHEE_VERSION`
at the head of both its argument lists, which must match the comment; the comment beside
the hook says why. The `builtin` hygiene hooks carry no pin.

Renovate's `hook revs` group moves every hook but lychee. To move lychee, or any pin by
hand, resolve the release's commit and replace both the SHA and the comment, in every
file that names the hook. Tags are often annotated, so ask for the commit: the
SHA a tag reference answers with names the tag object, which neither a `rev:` nor a
`uses:` line accepts. For typos, the worked example:

```console
gh api repos/crate-ci/typos/commits/<tag> --jq .sha
```

The same line, as `gh api repos/<owner>/<repo>/commits/<tag> --jq .sha`, resolves any hook
or action.

## Moving the tooling package

The documentation, agent and specification gates, the allium installer and the runner
behind `just check` are console scripts of `biscuit-games-tooling`, which
`[tool.pixi.pypi-dependencies]` in `pyproject.toml` pins to a release tag of
`steven-cutting/biscuit_games_tooling`. `pixi.lock` records the commit behind the tag, and
`just lock-check` fails when the tag moves without a relock.

1. Read the package's `CHANGELOG.md` in that repository for the release you are taking, and
   the level its README gives the change. A Major release can fail a tree that passed.
2. Edit the `tag` in the `biscuit-games-tooling` line of `pyproject.toml`, then relock that
   one package and read the lockfile diff before committing `pixi.lock`:

   ```console
   pixi update biscuit-games-tooling
   ```

3. Run `just sync`, because the lock installs nothing, and `just install-allium`, which
   replaces the binary if the release moved its pin.
4. Run `just check` before committing, whatever the release level. The package supplies
   the gate runner and the validators, and the hooks that read `pyproject.toml`, among
   them `check-specs` and `analyse-specs`, re-run the contracts and the specifications
   but not `lock-check` or the whole gate.

A tag the package has released is never moved, so relocking without editing the tag
changes nothing.

## Moving the Allium binary

`allium` is a checksummed binary, not a package, so no lockfile accounts for it and
`just lock-check` cannot speak for it. The `biscuit-games-tooling` package holds the
version and the SHA-256 of each supported artefact; see
[decision 0005](../decisions/0005-project-managed-allium-cli.md). Moving the allium pin is
a release of that package, and this repository takes it by moving the package pin, as the
section above describes. The package's README carries the recomputation of the checksums,
because upstream publishes none for these files.

After taking a release that moves it, reinstall and confirm:

```console
just install-allium
just check-specs
```

Reinstalling is always safe to retry. The download lands beside the installed copy under a
temporary name and is asked for both its checksum and its version there, so a failed
download, a mismatched checksum or a binary that will not run leaves the working
installation exactly where it was. `just install-allium` also replaces a binary that no
longer runs, so an installation damaged by other means repairs itself rather than needing
`.tools/` cleared by hand.

A version change can move what the checker reports, in both directions. After moving the
pin, run `just check-specs` and `just analyse-specs`: a new version can report something
the modules were clean of, and it can also stop needing a waiver they carry. The modules
carry one, `allium.externalEntity.missingSourceHint` on `external entity Consumer` in
`pachinko.allium`. It, and any waiver added later, must be re-verified on the commit that
moves the pin, dropped where the new version no longer needs it, and its count and shape
updated in [Work with the specifications](work-with-the-specs.md) in that same commit.
Moving the package pin in `pyproject.toml` is itself a trigger for both specification
hooks, so the gate re-reads the modules against the new version on the commit that moves
the pin, but only after `just install-allium` has actually installed it.

## The Quint CLI

`@informalsystems/quint` is an npm package, so neither pixi nor cargo-binstall can hold it
([decision 0021](../decisions/0021-project-managed-quint-cli.md)). pixi pins Node, and
`tools/quint/` is a private npm project of its own: `package.json` names the CLI at an
exact version, and `package-lock.json`, which is committed, holds every package's
integrity hash. `just install-quint` installs it into `tools/quint/node_modules/`, which
Git ignores, through the environment's npm. It reaches the network.

To move the pin, edit the version in `tools/quint/package.json`, keeping it exact, then
relock, reinstall and confirm:

```console
just lock
just install-quint
just quint --version
```

`just lock-check` now fails until the Apalache pin and the evaluator pin have been
reviewed against the new CLI, as [Moving the Apalache pin](#moving-the-apalache-pin) and
[Moving the evaluator pin](#moving-the-evaluator-pin) describe. Read the
`package-lock.json` diff before committing it with the manifest and both pin files.
`just lock` uses the pixi environment's npm, so no global Node is needed.

### Moving the evaluator pin

`tools/quint/evaluator.txt` pins the Rust evaluator that `run`, `test`, the REPL and a
`verify` that reports a violation or an observation run: `quint=` names the Quint CLI version it was
reviewed against, `evaluator=` the CLI's `QUINT_EVALUATOR_VERSION`, `v` included, and
each `sha256.<platform>=` the SHA-256 of that pixi platform's release archive. Renovate
does not track it. After `just install-quint` has installed the new CLI, read the
evaluator version it runs:

```console
grep QUINT_EVALUATOR_VERSION tools/quint/node_modules/@informalsystems/quint/dist/src/rust/binaryManager.js
```

If it is the `evaluator=` version, only `quint=` changes, provided the new CLI still looks
for the executable where this one does: the installer and the `quint` recipe's guard
compare the lines of `binaryManager.js` that name the constant, and the lines of
`config.js` and `binaryManager.js` that build `.quint/rust-evaluator-<version>/quint_evaluator`,
with the ones Quint 0.34.0 has, and refuse a CLI whose lines differ. When they refuse, read
those lines in the new CLI; if it still looks in that directory for that file, update the
lines `scripts/install-quint-evaluator.sh` expects in the same change, and if it looks
elsewhere the installer needs more than a pin edit. Those lines are text, and a release
can change where the CLI looks without changing them, so read `getRustEvaluatorPath`
and `inferAssetAndExecutableNames` in `binaryManager.js`, and `rustEvaluatorDir` and
`quintConfigDir` in `config.js`, on every bump, even when the guard accepts the new
CLI. If the evaluator version moved, read the release's
assets from
`https://api.github.com/repos/quint-co/quint/releases/tags/evaluator/<version>` and
find, in the new `binaryManager.js`, the asset the CLI names for each platform
`pyproject.toml` lists (`quint_evaluator-x86_64-unknown-linux-gnu.tar.gz` for `linux-64`,
`quint_evaluator-aarch64-apple-darwin.tar.gz` for `osx-arm64` at `v0.8.0`). Download each
from `https://github.com/quint-co/quint/releases/download/evaluator/<version>/<asset>`
into an empty directory under `ai_tmp/`, hash it with both `sha256sum` and
`shasum -a 256`, and compare both with the asset's `digest` in the API's answer. Upstream
publishes no checksum file, and that digest comes from the same host as the download, so
agreement rules out a damaged download, not a replaced release. List each archive with
`tar -tvzf`, whose first column gives each member's type: it must hold one regular file
(`-`), `quint_evaluator`, and nothing else, or the installer refuses it. Then run the
installer's own member check on each, which also refuses what `tar` lists without
complaint, such as a trailing metadata record:

```console
just check-quint-evaluator-archive ai_tmp/<dir>/<asset>
```

Only when all of that agrees, edit `evaluator=` and every
`sha256.<platform>=`, then `quint=`, and install; once the Apalache pin has been
reviewed too, check both:

```console
just install-quint-evaluator
just lock-check
```

`just install-quint-evaluator` refuses a pin the installed CLI's constant disagrees with,
or a CLI that names another asset or release, and replaces the old directory.
`just lock-check` checks only that `quint=` was edited and that every platform has a hash,
not that the constant was read, so the review is the maintainer's. The installer runs
only on the machine's own platform; the other platform's hash is checked the first time
someone installs there.

### Moving the Apalache pin

`tools/quint/apalache.txt` pins the Apalache that `verify` and `compile --target tlaplus`
run: `quint=` names the Quint CLI version it was reviewed against, `apalache=` the
Apalache version, and `sha256=` the SHA-256 of that release's `apalache.tgz`. Renovate
does not track it. After the CLI moves, read the Apalache version the new CLI expects:

```console
grep DEFAULT_APALACHE_VERSION_TAG tools/quint/node_modules/@informalsystems/quint/dist/src/apalache.js
```

If it is the `apalache=` version, only `quint=` changes. If it moved, download
`https://github.com/apalache-mc/apalache/releases/download/v<version>/apalache.tgz` and
the same release's `sha256sum.txt` into an empty directory under `ai_tmp/`, hash the
archive with both `sha256sum apalache.tgz` and `shasum -a 256 apalache.tgz`, and compare
both with the `apalache.tgz` line of `sha256sum.txt`. Only when all three agree, edit
`quint=`, `apalache=` and `sha256=`, then install and check:

```console
just install-apalache
just lock-check
```

`just install-apalache` refuses a pin the installed CLI's tag disagrees with, and replaces
the old tree. `just lock-check` checks only that `quint=` was edited, not that the tag was
read, so the review is the maintainer's.

Apalache runs on the `openjdk` that `pyproject.toml` pins exactly, so `just lock-upgrade`
never moves it: edit the version by hand, like pixi's other exact pins, then `just lock`
and `just sync`. A Quint release whose Apalache needs a newer Java needs this pin moved
with it; run `just quint verify` on a module once to confirm.

Renovate's `quint` group proposes the same move, and gate 2 fails on its branch until the
Apalache pin and the evaluator pin are reviewed. Approve it on the dashboard and check the
branch out. Run `just install-quint` first, so the tag and the constant you read are the
new CLI's and not the ones installed before; then read both and edit both pin files as
above, run `just install-apalache`, `just install-quint-evaluator` and `just lock-check`,
and run the Quint commands you use before merging.

## smolvm

`tools/smolvm/smolvm.txt` pins smolvm, the microVM that runs Quint Studio
([decision 0024](../decisions/0024-quint-studio-machine.md)): `version=`, `asset=`, the
release's darwin-arm64 tarball, and `sha256=`, its SHA-256. Renovate does not track it,
and `just lock-check` checks only its form.

### Moving the smolvm pin

To read a new release's hash, download
`https://github.com/smol-machines/smolvm/releases/download/v<version>/smolvm-<version>-darwin-arm64.tar.gz`
and the same release's `checksums.sha256` into an empty directory under `ai_tmp/`, hash
the tarball with `shasum -a 256`, and compare it with the tarball's line in
`checksums.sha256`; never copy a hash from a page or a chat. Read the release's notes
for any new variable or option that moves smolvm's state or changes what it loads,
which `scripts/smolvm.sh` must refuse as it refuses the others.

A machine's state, kept outside the worktree, can supply a new release with the old
one's expanded templates and its database, as smolvm's source reads, so purge it before
the first boot under a new pin. The purge needs a stamped install that matches the pin in the checkout, which
sets the order. In the worktree that moves the pin, purge first, with the old pin and
its install still in place:

```console
just smolvm machine ls
just smolvm machine delete -f --name <machine>
just smolvm-purge
```

Then edit `version=`, `asset=` and `sha256=` together, and check and install:

```console
just lock-check
just install-smolvm
just smolvm --version
```

`just install-smolvm` unpacks the new release into a new, empty directory before it
replaces the old tree, so no template from the old install survives.

Every other worktree that receives the moved pin with state already made installs
first, then deletes its machines and purges, before any other smolvm command:

```console
just install-smolvm
just smolvm machine ls
just smolvm machine delete -f --name <machine>
just smolvm-purge
```

Under a state made with another pin, `just smolvm` runs only `machine ls`,
`machine stop` and `machine delete`, and the purge accepts that state, so those are
the commands that work there until it is purged. If the new release cannot read the
old state, so that its listing or its delete fails, put the old pin back in
`tools/smolvm/smolvm.txt`, run `just install-smolvm`, delete the machines and purge,
then restore the new pin and run `just install-smolvm` again.

## Quint Studio

`tools/quint-studio/studio.txt` pins Quint Studio's Linux AppImage, which runs in the
smolvm machine: `url=`, upstream's moving `stable/latest` URL, `version=`, `sha256=`, the
SHA-256 of the build the maintainer reviewed, and `reviewed=`, the date of that review.
Renovate does not track it, and `just lock-check` checks only its form.
[Decision 0024](../decisions/0024-quint-studio-machine.md#studios-pin-and-what-it-does-not-cover)
records what the pin checks and what it does not. Upstream publishes no checksum, and
the installer fetches only `stable/latest`. Once that URL moves to a new build, an
install that passes its skip test still skips, offline, and exits 0; but every run that
has to download, because there is no install or the one there fails its skip test,
fails with a checksum mismatch, printing both hashes, the final URL the download
reached and the version that URL names, until the pin is moved.

To move it, download `stable/latest` into a new, empty directory under `ai_tmp/` with the
installer's own `curl` flags, which print the final URL the redirect reached, then hash
the download; never copy a hash from a page, a chat or the installer's message:

```console
mkdir -p ai_tmp &&
mkdir ai_tmp/quint-studio-repin &&
curl -q -fsSL --proto '=https' --proto-redir '=https' --tlsv1.2 -g --max-filesize 1073741824 -o ai_tmp/quint-studio-repin/quint-studio.AppImage -w '%{url_effective}' -- https://studio.quint.sh/dl/stable/latest/appimage-x86_64 &&
shasum -a 256 ai_tmp/quint-studio-repin/quint-studio.AppImage
```

The commands are joined with `&&`, so a failed `mkdir` or `curl` stops them before
anything is hashed, and no earlier file or partial download is hashed in its place.
`mkdir` refuses a directory that exists; pick another name rather than reuse one. Take
the version from the final URL, the segment after `/dl/stable/` in a URL of the form
`https://<host>/dl/stable/<version>/linux-x86_64-appimage/<file>`, never from the build,
which prints none. Then review what changed against the pinned build.
[Decision 0024](../decisions/0024-quint-studio-machine.md#studios-pin-and-what-it-does-not-cover)
records how 0.3.0 was reviewed; no committed tool makes that comparison, and the pin
covers none of what Studio does at run time. Only then edit `version=`, `sha256=` and `reviewed=` together, leaving
`url=` as it is, and check and install:

```console
just lock-check
just install-quint-studio
```

`just install-quint-studio` downloads `stable/latest` again and installs it only if its
SHA-256 is the new pin's, replacing the old tree. If `stable/latest` has moved again
meanwhile, it fails with the mismatch, and the procedure starts over.

## Actions in the workflows

Every workflow under `.github/workflows/` and the composite `setup` action pin every
remote action in a `uses:` line to a full commit SHA with its version comment, never to
a tag. The one exception is the local `uses: ./.github/actions/setup`, a path in this
repository that moves with the commit that calls it. Renovate's `github actions` group
moves the SHAs and comments; by hand, the same `gh api` line resolves a tag to the commit
to paste. The toolchain the jobs build with is not pinned here: the setup action runs
`just install-toolchain`, so CI reads `rust-toolchain.toml` like everyone else.

`actionlint` runs inside `just lint`, so a malformed workflow fails locally.

## Related pages

- [Configuration](../reference/configuration.md)
- [Quality gates](../reference/quality-gates.md)
- [Maintenance](../operations/maintenance.md)
- [Decision 0007: dependency policy](../decisions/0007-dependency-policy.md)
