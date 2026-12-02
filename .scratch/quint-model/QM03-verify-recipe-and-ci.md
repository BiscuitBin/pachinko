---
id: QM03
title: "The verify recipe and its required CI job"
status: done
depends_on: [QM02]
parallel_with: []
branch: ticket/qm03-verify-recipe-and-ci
estimated_size: M
---

# QM03: The verify recipe and its required CI job

## Context

After QM02 the repository holds `quint/pachinko.qnt` (created by QM02): the module
`pachinko` with three rules, six invariants, the ghosts, `guard_<Rule>`, `effect_<Rule>`
and `witness_<Rule>` for each rule, `FiredMatchesGuards`, `Canary`, and the instance
`pachinko_walk`. `just check-quint` (created by QM02) typechecks it inside `just check`.
QM02 also ran, by hand, the loop that ruling 4 of `.scratch/quint-model/README.md` calls
"verified": `Canary` violated, a bounded `just quint verify` that passes, one witness and
one mutant. Those runs are quoted in QM02's hand-back notes and nothing repeats them.

What is missing is the recipe that repeats them for every instance, witness and mutant,
and the CI job that makes a red run block a merge. Ruling 2 fixes both: `verify-quint`
runs locally and in its own CI job, and that job joins `needs` of the one required
`check` job from the day it lands. Every later model ticket (QM04 to QM09, QM13) adds
rules, witnesses and mutants, and shared rule 6 makes `just verify-quint` their evidence.
So this ticket decides what a green run means for the rest of the series.

A naive recipe is wrong in five ways. Each was read in the pinned CLI's source, under
`tools/quint/node_modules/@informalsystems/quint/dist/src/`, and none was run for this
ticket unless a line says so:

- **The exit status says little.** `outputResult` (`cliCommands.js`, from line 638) exits
  0 on any right result and 1 on any left one. A syntax error, a type error, an unknown
  name, a counterexample, a deadlock and a witness that is not reached are all left
  results. `handleVerificationFailure` (`apalache.js`, from line 129) turns Apalache's
  `Deadlock` into `reached a deadlock` with a trace, and `processApalacheResult`
  (`cliReporting.js`, from line 230) reports anything with a trace as `[violation]`. A
  mutant "caught" by exit status 1 may be a typo.
- **A pass can check nothing.** `getInvariants` (`cliHelpers.js`, from line 117) checks
  the names given with `--invariant` or `--invariants`; without one it falls back to the
  definitions the main module declares with the `invariant` qualifier
  (`declaredProperties`, line 91), and it drops the literal `true`. With neither, no
  `q::inv` is compiled (`cliCommands.js`, line 493) and the run passes. The model
  declares no `invariant` definition (README, "Properties are named apart from
  everything else"), so a `verify` that names no property checks nothing.
- **A witness needs the right flag.** One `--observation` stops the run when reached and
  fails when it is not (`verify.js`, `verifyWithApalacheBackend`, from line 176).
  `--search-observations` only prints a warning for an observation it does not reach
  (`searchObservationsOnceVerified`, from line 133). An invariant violation outranks a
  reached observation (`apalacheStoppedBy`, from line 269), so a witness run that also
  checks a false property reports a violation.
- **The server that answers may not be this worktree's.** `connect` (`apalache.js`, from
  line 490) first tries a server on the endpoint, whose default is `localhost:8822`
  (`cli.js`, line 376), and uses whatever answers. Decision 0021,
  `docs/decisions/0021-project-managed-quint-cli.md`, says the guard "cannot see which
  Apalache such a server runs". AP01's hand-back notes in
  `.scratch/apalache/AP01-java-and-verify.md` (Departures, item 4, and Open points,
  "Port 8822") record what was run, with the port free: at `--verbosity=4` a run's log
  holds Quint's own spawn lines. With a server already there it would hold
  `Connecting with existing Apalache server` in their place, which is read and not run.
- **A mutant is a patch with context lines.** A context line for a blank line of the
  model is one space, and every context line starts one column to the right of the
  model's own indentation. `.editorconfig` sets `trim_trailing_whitespace = true` and
  `indent_size = 2` for every file, `editorconfig-checker` reads every text file
  (`.pre-commit-config.yaml`, `types: [text]`), and the `trailing-whitespace` fixer in
  `.pre-commit-fix.yaml` would rewrite a patch under `just fix`.

Read these:

- `.scratch/quint-model/README.md` in full. "Design fixed before QM01", both blocks;
  "Names every ticket uses"; "Claims the tickets check", rows 1 and 7 to 12; shared rules
  5, 6, 10 and 11.
- QM02's ticket, `QM02-tracer-claim-and-release.md` in `.scratch/quint-model/` (the
  README's index names it): its hand-back notes, for the by-hand commands, their output
  and the maintainer's rulings on its design points.
- `quint/pachinko.qnt` (created by QM02) and the decision 0022 record QM02 created under
  `docs/decisions/`. QM02 takes another number if 0022 was taken, so find the record by
  its key: `rg -l '^canonical_for: \[decision_quint_model\]' docs/decisions` prints its
  path, and exactly one. Read "0022" in this ticket as that record's number.
- `docs/specs/pachinko.allium`: `PullClaimsFrontPocket`, `PullFindsNoPocket`,
  `ReleaseRequeuesPocket`, and the invariants `OneActiveLeasePerPocket` and
  `OneActiveLeasePerConsumer`, each with the comments above it.
- `Justfile`: the `QUINT_HOME` comment, `install-quint`, `install-apalache`, `quint`,
  `check-clean`, and how `fix` calls another recipe. `scripts/install-apalache.sh`: the
  `home` function, which refuses a run that does not start at the repository's root, and
  the `--check` mode.
- `.github/workflows/ci.yml`: the comment over `check`, the `loadgen` job and its
  comment, and each job's `timeout-minutes`. `.github/actions/setup/action.yml`.
- `docs/decisions/0021-project-managed-quint-cli.md`, whole.
- `.scratch/apalache/README.md`, "Out of scope for both"; AP01's and AP02's hand-back
  notes on port 8822 (`.scratch/apalache/AP01-java-and-verify.md`,
  `.scratch/apalache/AP02-checksummed-apalache.md`).
- `.editorconfig`, `.pre-commit-config.yaml`, `.pre-commit-fix.yaml`, `_typos.toml`.
- The CLI source named above: `verify.js`, `cli.js`, `cliHelpers.js`, `cliCommands.js`,
  `cliReporting.js`, `apalache.js`.
- `tickets/CONVENTIONS.md` §11 and §14.

## Goal

`just verify-quint` verifies the model and fails closed. For every instance module of
`quint/pachinko.qnt` it shows `Canary` violated, then every property passing at the
bound `quint/verify.txt` states, each property named on the command line. It reaches
every rule's witness, and it applies every mutant under `quint/mutants/` to a scratch
copy and shows the mutant caught by the property it names. Zero instances, a list that
disagrees with the model, a witness not reached, a patch that does not apply, a mutant
that does not typecheck, survives, deadlocks or is caught only by another property, a
run that errors, a listener on the run's own port before or after it, and a run whose
log does not show Quint starting its own server each fail it. Point 4 says what that
leaves open. It leaves the worktree unchanged and reaches no network.

The CI job `quint` installs the CLI, Apalache and the evaluator, runs the recipe and
`just check-clean`, and is in `needs` of `check` in the same change. Decision 0021 is
amended, decision 0022 says what a green run shows and does not show, and the handbook
names the recipe wherever it lists recipes, gates and CI jobs. The first two mutants are
committed, and the witnesses of QM02's three rules run in the recipe.

### Owns

| Kind | Names |
| --- | --- |
| Rules | none |
| Invariants | none |
| Guarantees | none |
| Partial or extended, not counted | none. The recipe runs the three witnesses and every property QM02 stated; it adds no definition to the model |

## Design proposed in this ticket

These are proposals. The maintainer confirms or changes them at the **Stop** in step 4,
with checkpoint 1's findings in hand, and the hand-back records the ruling. After that
the builder does not reopen them. Points 1 to 4 are the four rows of the README's
"Design points a ticket settles" that name QM03; the rest are choices those four force.
The later tickets are written against the recommended answers.

1. **How a witness is run** (README row). Recommended: one run per witness,
   `--no-invariant --observation=witness_<Rule>`. The run passes only if it exits 0 and
   its log holds `[observed] Observed witness_<Rule>, which stopped the run`
   (`cliReporting.js`, line 115). The comma after the name keeps one rule's name from
   matching as the prefix of another's. `--no-invariant` is there because a violated
   invariant outranks an observation. The README forbids the `invariant` qualifier in
   the model, so the flag changes nothing while that holds, and keeps a witness run
   meaning the same if a definition gains the qualifier by mistake. What the line
   shows: the CLI looks for the witness in every state of the trace Apalache returned
   and does not read why the run stopped (`verify.js`, lines 269 to 317), so a trace
   returned for a deadlock gives the same line and exit status. The witness is reached
   either way, since the trace is one the model has. What the line does not show is
   that the model has no deadlock. The pass, which runs first on the same instance at
   the same bound, reports a deadlock only as claim F found: Apalache 0.62.4 reported
   one when every path was stuck, and printed `[ok]` on a copy where a stuck state is
   reachable and other paths go on. The model's freedom from deadlock rests on reading
   `step` (README, "Every step is total"; ruling 3, recorded in decision 0022). No
   probe hands a
   witness run a deadlock's trace, so this branch stays read and not run (Open points,
   "A witness on a deadlock's trace"). Alternative: a
   negated invariant, `--invariant='not(witness_<Rule>)'`, that must be violated; it
   goes through the violation path, so it needs the same evidence as a mutant and prints
   the witness's trace as a counterexample. Rejected: `--search-observations`, which
   warns and passes.
2. **What counts as a mutant caught by its named property** (README row). Recommended,
   all of these, in this order:
   1. The patch has exactly one `# instance:` line and one `# property:` line before its
      first `---` line (point 5), the instance is one the model has, and the property is
      any one the recipe checks on it (shared rule 6), never `Canary`.
   2. The patch names `a/quint/pachinko.qnt` and `b/quint/pachinko.qnt` and no other
      file, applies with exact context to a scratch copy, and the copy differs from the
      model (`cmp` exits 1).
   3. `just quint typecheck` passes on the copy.
   4. `just quint verify`, naming only that property, on that instance at its bound,
      exits 1, and its log holds all three of: `[violation] Found an issue`
      (`cliReporting.js`, line 246); `error: found a counterexample` and not
      `error: reached a deadlock` (`apalache.js`, lines 144 and 146, printed by
      `outputResult`); and exactly one line made of two spaces, the cross mark U+274C,
      a space and a name, that name being the property (`cliReporting.js`, line 171).
      The script writes the cross mark as `printf '\342\235\214'` and matches the whole
      line with `grep -Fx`, so the script itself stays ASCII.
   5. The property is in the list the instance's pass named, and that pass, on the
      unchanged model at the same bound, printed `[ok] No violation found` (line 234).
      This is what shared rule 6 asks for: the pass checks the conjunction that holds
      the property, so it shows the property to hold unchanged, and no further run per
      property is made. The pass runs before any mutant.
   6. The patched copy defines the named property as the model does. The helper of
      point 6 compares that one definition in the two parsed files, ids and source
      positions aside, and a patch that changes it fails with
      `changes the property it names`. It is a static check: it runs with items 1 to
      3, after the copy typechecks and before any run (point 7). A mutant may edit
      module `pachinko` and the values of an instance's constants, and nothing else
      (ruling 15): every module of the copy other than `pachinko` must equal the
      model's, ids, the order of declarations and overrides, and the values the
      instance's import gives its constants aside, or the patch fails with
      `changes the instance <name>`. So the named property is resolved through the
      same import, and no patch replaces, adds or removes an instance or changes one of
      its helpers; QM05's zero-batch mutant, which sets a constant's value, passes.
      Without this, a patch
      that replaces the property's body by `false` is "caught" and no action was
      mutated. Write the comparison over a named set of definitions, here a set of
      one, so that QM13, which compares every definition but one for its weakened
      invariant, adds a case and no second comparer. The check does
      not follow the definitions the property calls: a mutant may change a definition
      an action and a property share, and checkpoint 2, and each later ticket's
      review, asks whether a mutant is caught for the Allium's reason. Alternative: no
      such check, with the question left to review. QM13's weakening edits an
      invariant on purpose; it is a run of another kind, and QM13 states its rule.

   The set of mutants is the directory: the recipe runs every `*.patch` under
   `mutants/`, and nothing lists the patches that must be there. The helper of point 6
   reads the directory, and refuses an unreadable directory, a name outside
   `[A-Za-z0-9._-]` (a `.patch` name must match `[a-z0-9][a-z0-9-]*\.patch`) and any
   entry that is not a regular file, a subdirectory included (checkpoint 3), or not a
   `*.patch` file (the Neon review), so every
   `.patch` in the directory runs exactly once and none is skipped in silence. A patch deleted by a
   later change leaves the recipe green with one mutant fewer, unless it was the last:
   zero mutants fails the recipe (ruling 5). The counts in the first
   and last lines, which every hand-back quotes, and the diff under review are what
   show it. Alternative: one line per mutant in `quint/verify.txt`, compared with the
   directory, which every later ticket that adds a mutant would then edit.

   A mutant whose run prints `[ok]` survives. Any other outcome is an error, not a
   catch. A mutant that another property would catch survives too: its run names one
   property, so the recipe cannot tell the two apart, and its message says so.
   Alternatives for the evidence in 4: the `--out` JSON, whose `status` is `violation`
   for a deadlock as well, since `pickOutputStage` (`cliReporting.js`, line 292) keeps
   neither the message nor the violated name, and `--out` sets the verbosity to 0
   (`deriveVerbosity`, `cliHelpers.js`, line 252), which also hides the server lines of
   point 4; or `--out-itf` and a second evaluation of the property on the trace's last
   state, which does not depend on the reporter and costs another tool. Alternative for
   5: a run of the property alone on the unchanged model, which shows nothing the pass
   does not and costs one full-depth run per property.
3. **`quint/verify.txt`, `--max-steps` and the timeout** (README row).
   - The file holds comment lines starting with `#`, blank lines, and one line per
     instance: the module's name, one space, `max-steps=<n>`. Today that is the single
     line `pachinko_walk max-steps=8` (ruling 1). The recipe reads it with `sed` and
     never sources
     it. It fails on a malformed line, a name given twice, an instance of the model with
     no line, a line whose module the model does not have, and a NUL byte anywhere in
     the file, which `read` would drop with the rest of its row; a last line with no
     newline is read like any other. A line of a kind it does
     not know fails by name (point 5, last paragraph). Alternative: `key=value`
     pairs as `tools/quint/apalache.txt` has, which cannot carry a second field per
     instance.
   - `--max-steps` for `pachinko_walk`: 8, always written out (ruling 1). Step 2
     measured the pass at 6, 8 and 10 steps; at 10 it alone broke point 8's limit, and
     12 was not run (Departures). The rule stays: the largest measured bound that fits
     point 8's head-room, and never less than the deepest witness's depth plus two.
     Every run on an instance uses its bound.
     Alternative: the smallest bound that reaches every witness, which is cheap and
     leaves a later ticket nothing to raise from.
   - `timeout-minutes: 20` for the job, the most any job in `ci.yml` has today (`rust`,
     `coverage` and `image`).
4. **What the recipe shows about the server that answers** (README row: what
   `verify-quint` shows about the Apalache server that answers, and what it cannot. It
   cannot make sure that the server is the one it started, and "What stays open" below
   says what is left). Recommended:
   - Before every run the script picks a free loopback port P from the OS (a bind to
     port 0) and probes it on each address `localhost` resolves to, and on `127.0.0.1`
     and `::1`; busy or inconclusive fails the recipe, naming the listener if `lsof` is
     present. P is picked afresh for each run, and an assigned 8822 is refused, so the
     recipe never uses 8822. The probe is pixi's
     Python, as `scripts/install-apalache.sh` already uses it, so it does not depend on
     `lsof`. A `localhost` that resolves to an address off loopback fails before
     anything connects to it. The probe, like the wait after a run, ends at one
     monotonic deadline 10 s away, which a stalled resolver cannot hold up, and a free
     result read after it is not free.
   - Every run is at `--verbosity=4`, and its log must hold exactly one each of
     `No running Apalache server found, launching...`,
     `Launching Apalache server on localhost:<P>`, `Started Apalache server on pid=<n>`
     and Apalache's `The Apalache server is running on port <P>. Press Ctrl-C to stop.`,
     and no `Connecting with existing Apalache server` (`apalache.js`, lines 495, 499
     and 515).
     That is the rule for a run that connects once, as every run the recipe makes
     does. A run that connects more than once in one invocation logs the connecting
     line when it meets the server it started itself: `--inductive-invariant` connects
     once for each of its phases (`verify.js`, lines 203 to 227), and
     `--search-observations` connects again for its search once the first call has
     passed (lines 257 to 261). The rule for such a run: the launching line and the
     started line come first, once each, and every connecting line comes after them.
     Step 2's probe of `--search-observations` (claim 9) is this ticket's one such
     run, by hand and outside the recipe, and its log is read by that rule. A ticket
     that adds such a run to the recipe states the rule in its row.
   - Every run has `grpc_proxy`, `https_proxy` and `http_proxy` unset. QM01 recommends
     that the `quint` recipe unset them, with their upper-case forms, for every command
     (QM01, "The proxy variables"), and step 1 quotes `just --show quint` to see. If
     the recipe does not, QM01's ruling was the alternative, and the script unsets the
     three itself with `env -u` before `just`. The CLI's gRPC client reads them, in
     that order and in lower case only, and sends a connection to `localhost:8822`
     through the proxy unless `no_grpc_proxy` or `no_proxy` names the host
     (`tools/quint/node_modules/@grpc/grpc-js/build/src/http_proxy.js`, lines 35 to 55
     and 160 to 190). The probe's raw socket ignores them, so with one set the probe and
     Quint would not be talking to the same port. The script itself unsets
     `GRPC_NODE_USE_ALTERNATIVE_RESOLVER`, with which the client resolves `localhost`
     through DNS servers instead of `getaddrinfo`, the probe's resolver
     (`resolver-dns.js`, line 250); the two lookups stay separate (Open points, "Two
     lookups of `localhost`").
   - After every run, whatever its outcome and before its log is read, the recipe waits
     for the port to be free against one monotonic deadline ten seconds away, and fails
     if it is not; a probe that ends after the deadline does not count as free.
   - It passes `--server-endpoint=localhost:<P>` and never `--apalache-config`,
     `--backend` or `--random-transitions`, and it never kills a process. A server left
     by an interrupted run keeps its own port, which no later run probes, so nothing
     finds it (Open points, "A leftover server").
   - The pages say a `just quint verify` by hand uses 8822 and is never run in two
     worktrees at once; the recipe needs no such rule.

   What stays open: Quint's gRPC connection is not tied to the process it spawned
   (AP01's Open points). The CLI logs the pid as soon as `spawn` returns and only then
   retries the connection to the endpoint (`apalache.js`, lines 490 to 531). A listener
   that binds P after the probe and before the spawned server does can answer that
   connection, and if it is gone again before the wait after the run, every line and
   every probe above is satisfied: Apalache's line does not narrow this, since the
   spawned server prints it before it binds. So the recipe shows that Quint found no
   server and started one, and that the port was free before and after; it does not
   show which process answered. Ruled at step 4 (ruling 6): a `--server-endpoint` on a
   free port per run, shared rule 10 amended to allow it; the lock is moot.
5. **A mutant's header.** Lines before the first `---` line are the header; `git apply`
   skips them (claim E). Three are required, in this form, and a line starting `#` with
   any other key fails. A NUL byte anywhere in a patch fails first, since `read` under
   dash drops it and `# prop<NUL>erty:` would read as `# property:` (checkpoint 3):

   ```text
   # mutant: a claim leaves the pocket queued, so a second consumer can claim it
   # instance: pachinko_walk
   # property: OneActiveLeasePerPocket
   ```

   The patch is cut with `diff -u` at three lines of context, with the labels
   `a/quint/pachinko.qnt` and `b/quint/pachinko.qnt`. The recipe copies the model to
   `<tmp>/<mutant>/quint/pachinko.qnt` and runs `git -C <tmp>/<mutant> apply` there,
   giving the patch by its absolute path, since `-C` changes where a relative one is
   looked for. `git apply` takes no fuzz. It and `git apply --numstat` run with Git's
   system, global and environment configuration neutralised and
   `apply.whitespace=nowarn` and `apply.ignoreWhitespace=no` set, since a developer's
   configuration made a drifted patch apply. Alternative: `patch -p1` with zero fuzz,
   whose flag differs between GNU and BSD `patch` (not read).

   Both formats grow by kinds. QM13 adds a second kind of line to `quint/verify.txt`
   and a second kind of patch header. So the reader of each tells a line's kind first
   and fails on a kind it does not know, naming it, which makes a new kind one case
   more and never a line read as something else; and point 2's check that a patch
   leaves its named property alone applies to the `# property:` kind only.
6. **How the recipe reads the model.** `just quint parse --out=<tmp>/model.json` (offline,
   and outside the guard's Apalache check), read by one helper,
   `scripts/verify-quint-model.py`, on pixi's Python. The README fixes the naming this
   rests on (shared rule 3, and "Properties are named apart from everything else"): a
   property is a `val` with no parameter whose name starts with an upper-case letter, or
   `effect_<Rule>`; every other definition starts with a lower-case letter; nothing uses
   the `invariant` qualifier. So the helper classifies by name, and fails on anything
   that breaks the naming:
   - an instance is a module named `pachinko_<bound>`; any other module beside `pachinko`
     fails, and so does a second `.qnt` file in the directory, a hidden one included,
     which the helper finds with `os.scandir`, as it reads `mutants/`;
   - an `import`, `instance` or `export` with a `from` source fails, in the model and in
     every patched copy, so each is one file; this check runs before the module-name
     check (ruling 2);
   - an instance holds its import of `pachinko`, which sets the constants, and beyond
     that only definitions that start with a lower-case letter and have no `guard_`,
     `effect_` or `witness_` prefix. A property, or a qualified definition, in an
     instance fails: the lists below are read from `pachinko` alone, so the recipe
     would never name it;
   - the rules are the variants of the sum type `Rule`, which holds the rules modelled
     so far and no other (QM02, "`Rule` grows with the model");
   - each rule has `guard_<Rule>`, `effect_<Rule>` and `witness_<Rule>`, and a definition
     with one of those prefixes whose suffix is not a rule fails;
   - each `witness_<Rule>`'s body is exactly `fired.contains(<Rule>)`, compared on the
     parsed `expr` (ruling 4);
   - `Canary`, `FiredMatchesGuards` and `UnansweredStepChangesNothing` exist;
   - a property is each `effect_<Rule>` and every top-level `val` of `pachinko` that
     takes no parameter and starts with an upper-case letter, except `Canary` and the
     variants of a sum type, which the parsed model lists as definitions too (claim C);
   - the properties are listed in source order, by declaration `id`, since `parse`
     writes the declarations topologically sorted (ruling 2);
   - a type declaration is not a definition for these rules. Quint requires a type's
     name to start with an upper-case letter, so `Rule`, `Step` and the state's types
     all do, and the parsed model gives each the kind `typedef`
     (`parsing/ToIrListener.js`, lines 293 to 322), apart from the constructors it
     generates for a sum type's variants (lines 375 to 425);
   - a definition with the `invariant` or `observation` qualifier fails, and so does
     any other definition that starts with an upper-case letter.

   The recipe prints the list for each instance, so a hand-back can quote it, and names
   it on the command line. A name the model lacks is refused by Quint as an argument
   error, which the recipe reports as an error. Alternative: the lists written by hand
   in `quint/verify.txt` and compared with a `sed` over the source, which reads layout
   where this reads the parsed model. A model the helper refuses is a **Stop**, not an
   edit to the model.
7. **The runs, in order.** The static checks first, so a broken list or patch fails in
   seconds; each run then probes the port it picked. The static checks: the model's
   lists, `quint/verify.txt`, every patch's header, apply, `cmp` and typecheck, and the
   comparison of point 2, item 6. Then, for each instance: the canary
   run, the pass, each witness. Then each mutant. Every `verify` has this shape, with
   the model's path first because `--invariants` is an array option that takes every
   word after it (`cli.js`, line 334; claim A):

   ```sh
   FORCE_COLOR=0 just quint verify <file> --main=<instance> --init=init --step=step \
     --max-steps=<n> --verbosity=4 --server-endpoint=localhost:<P> <property flags>
   ```

   | Run | Property flags | It passes when |
   | --- | --- | --- |
   | Canary | `--invariants <every property> Canary` | exit 1, and the evidence of point 2.4 with `Canary` as the one name |
   | Pass | `--invariants <every property>` | exit 0 and `[ok] No violation found` |
   | Witness | `--no-invariant --observation=witness_<Rule>` | exit 0 and the `[observed]` line of point 1 |
   | Mutant | `--invariants <its property>`, on the patched copy | exit 1, and the evidence of point 2.4 with its property as the one name |

   The canary run is the pass's own command with `Canary` appended, so it also shows
   that the last name of the list is read. A cross-mark line naming any property other
   than `Canary` is a real property violated on the unchanged model, and the recipe
   names each such property on its FAILED line, whether or not `Canary` is marked too:
   a property false in the first state is marked alone, because the trace stops at
   State 0, where `Canary` holds. The command line's property count must equal the
   helper's, the roster is printed from the command line, and Apalache's
   `State 0: Checking <k> state invariants` line must carry the count the command line
   carried: the properties for the pass, one more (`Canary`) for the canary run. The
   canary run stops at the first step, so it does not show that the pass itself
   carries the list:
   a pass built without its flags checks nothing and prints `[ok]`. Step 6's control
   "a property that fails late" shows it, with a property that holds until after the
   canary run has stopped. Output goes to
   a log per run under the temporary directory; on a failure the recipe prints the
   log's last 40 lines. The shape allows what later tickets add. A second instance,
   such as QM09's `pachinko_zero_ttl`, is one more line in `quint/verify.txt`, and gets
   its own canary, pass and every witness. A further kind of run, such as QM13's
   inductive one, is one more row of this table, with its own server rule where it
   connects more than once (point 4).
8. **The time budget.** The recipe prints each run's seconds and a last line with the
   total. The timeout covers the whole job: the setup action, the three installs, every
   run and `check-clean`. This ticket controls only the recipe, so its own limit is on
   that step: QM03 lands only if `just verify-quint` takes at most 5 minutes in CI, and
   the hand-back quotes the setup's and the installs' durations beside it. A later
   ticket whose additions bring the whole job over 15 of the 20 minutes stops and asks;
   it does not shrink a domain, lower a bound, drop a run or raise the timeout on its
   own (ruling 4, shared rule 5). Per instance the cost is one full-depth pass; the
   canary, the witnesses and the mutants each stop at the first trace that answers
   them. The levers are the maintainer's: a larger `timeout-minutes`, a cache for the
   installs, or a matrix over instances.
9. **The recipe's interface.** `just verify-quint` takes one optional argument, the
   model directory, which defaults to `quint` and holds `pachinko.qnt`, `verify.txt` and
   `mutants/`. The controls of step 6 pass a copy under `ai_tmp/qm03/`, so no control
   edits `quint/`. The first and last output lines name the directory, and only a run on
   `quint` is evidence; a directory that is itself a symbolic link fails, so a run on
   `quint` reads `quint` (checkpoint 3). The script refuses to start anywhere but the repository's root,
   as `scripts/install-apalache.sh` does, and never changes directory: `just quint` is
   refused elsewhere. Scratch copies live in a directory from
   `mktemp -d "${TMPDIR:-/tmp}/verify-quint.XXXXXX"`, which the script refuses if it is
   inside a Git worktree (claim E) and removes in a trap through `"${tmp:?}"`.
   Apalache's `_apalache-out/` lands in the repository's root, which `.gitignore`
   already covers.
10. **What the recipe prints.** Every line starts `verify-quint:`. A failure starts
    `verify-quint: FAILED:` and exits 1. The fragments below are what Verification
    matches, so they are part of the proposal. A row's first fragment is on the
    `verify-quint: FAILED:` line itself, which is where Verification looks for it, so
    that a name echoed in some earlier diagnostic does not count; what a row lists
    after that may follow on later lines:

    | Failure | The message holds |
    | --- | --- |
    | No model file | `pachinko.qnt is missing` |
    | No instance module | `no instance module` |
    | A second `.qnt` file, or a module that is neither `pachinko` nor an instance | the file's name, or the module's |
    | An instance without a bound | `is not in` and the path of `verify.txt` |
    | A bound without an instance | `which the model does not have` |
    | A NUL byte in `verify.txt` | `holds a NUL byte` |
    | A NUL byte in a patch | the patch's path and `holds a NUL byte` |
    | A model directory that is a symbolic link | `is a symbolic link` |
    | A rule without a witness, or a witness without a rule | `has no witness`, or `names no rule` |
    | A definition that breaks the README's naming | the definition's name, and the rule it breaks |
    | A property, or a qualified definition, in an instance | `in an instance` and the definition's name, both on the `verify-quint: FAILED:` line |
    | A witness whose body is not `fired.contains(<Rule>)` | `witness_<Rule> is not fired.contains(<Rule>)` |
    | A module taking from another file, in the model or in a patched copy | `takes <proto> from another file` |
    | No mutant | `no mutant in` |
    | A `mutants` that cannot be read | `cannot read` |
    | A model directory that cannot be read | `cannot read <dir>` |
    | An entry of `mutants/` that is not a regular file, a subdirectory included | `is not a regular file` |
    | A mutant file with an invalid name | `is not a valid name in` |
    | No port could be picked | `could not pick a free port` |
    | The run's port is taken before its run | `port <P>, just assigned by the OS, is in use`, the listener |
    | The probe cannot tell | `could not tell whether port <P> is free` |
    | The port still busy after a run | `is still in use 10 s after` |
    | A run that did not start its own server | `did not start its own Apalache server on localhost:<P>` |
    | The property arguments miscounted | `built <k> property arguments for <p> properties` |
    | Apalache checked another number of properties | `Apalache checked <found> state invariants, not <k>` |
    | The canary holds | `Canary was not violated` |
    | A canary run that errors | `the canary run is not a counterexample to Canary`, ending `: reached a deadlock` when the log says so |
    | A property fails on the unchanged model | `violated on the unchanged model: <names>`, the names on the FAILED line, and each cross-mark line |
    | A witness is not reached | `was not reached within <n> steps` |
    | A patch does not apply | `does not apply`, the output of `git apply`, and: re-cut it against the current model, keeping its mutation and its property (shared rule 11) |
    | A mutant edits the property it names | `changes the property it names` |
    | A mutant edits an instance beyond its constants' values | `changes the instance <name>` |
    | A mutant does not typecheck | `does not typecheck: an error, not a catch` |
    | A mutant survives | `survives: <property> held for <n> steps`, and: if another property catches it, the patch names the wrong one |
    | A mutant's run errors or deadlocks | `not a counterexample to <property>`, ending `: reached a deadlock` on the FAILED line when the log says so |

    A green run has this shape. The names are the model's and the figures are only
    an illustration:

    ```text
    verify-quint: quint: 1 instance, 11 properties, 3 witnesses, 2 mutants
    verify-quint: pachinko_walk: max-steps 10; properties: FiredMatchesGuards ...
    verify-quint: pachinko_walk: Canary violated (4 s)
    verify-quint: pachinko_walk: 11 properties hold for 10 steps (31 s)
    verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (5 s)
    verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (6 s)
    verify-quint: not mutation-tested: FiredMatchesGuards ...
    verify-quint: quint: verified in 62 s: 1 instance, 11 properties, 3 witnesses, 2 mutants, 7 runs
    ```

    The `not mutation-tested:` line lists the properties no mutant names, for shared
    rule 6's report.
11. **The patches and the hook gate.** `.editorconfig` gains a section
    `[quint/mutants/*.patch]` with `indent_size = unset` and
    `trim_trailing_whitespace = false`, as `[*.md]` has, and the `trailing-whitespace`
    hook in `.pre-commit-fix.yaml` excludes `^quint/mutants/.*\.patch$` beside
    `^tickets/.*\.md$`. `editorconfig-checker` v3.11.3 already skips `\.patch$` by
    default, so `just lint` never reports a patch, and the `.editorconfig` section is
    for editors (ruling 13). `typos` reads the patches like any text and nothing is
    excluded for it: a mutant's words obey it as the model's do. `check-quint` globs
    `.qnt` files, so no patch reaches it. Alternative: patches with no context lines,
    which have no trailing space and no way to notice that the model moved under them.
12. **The first two mutants.** Each is one edit to an action, never to a `guard_` or
    `effect_` definition, so that the transcribed properties stay what QM02 wrote. By
    QM02's ruling at its step 3 an action calls `guard_<Rule>` and writes no `requires`
    of its own, so the second mutant has no line of the action to delete: it replaces
    the claim's call to `guard_PullClaimsFrontPocket` with that guard's conditions
    written inline, less the one it drops:
    - `quint/mutants/qm03-claim-leaves-pocket-queued.patch`: the claim no longer sets
      `pocket.status = leased`, which `PullClaimsFrontPocket` ensures. A second consumer
      claims the same pocket. Property: `OneActiveLeasePerPocket`.
    - `quint/mutants/qm03-claim-ignores-held-lease.patch`: the claim no longer requires
      `not exists Lease{consumer: consumer, status: active}`. A consumer claims a second
      pocket. Property: `OneActiveLeasePerConsumer`.

    The slugs and the exact edits are settled at checkpoint 1 against QM02's text. QM02's
    by-hand mutant may be one of them.
13. **The CI job.** After `loadgen` in `.github/workflows/ci.yml`, with a comment that
    says it is a CI job and not a gate in `just check`, and why:

    ```yaml
    quint:
      name: quint
      runs-on: ubuntu-latest
      timeout-minutes: 20
      steps:
        - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
          with:
            persist-credentials: false
        - uses: ./.github/actions/setup
          with:
            cache-key: quint
        - run: just install-quint
        - run: just install-apalache
        - run: just install-quint-evaluator
        - run: just verify-quint
        - run: just check-clean
    ```

    The checkout line is copied from the other jobs as they are at the base, never from
    this ticket. `check`'s `needs` gains `quint` in the same commit. The job has no `if:`,
    because `check` fails on a skipped job. No cache holds `.quint/` or
    `tools/quint/node_modules/` yet: each install checks what it downloads, and point 8's
    measurement says whether a cache is worth its key.

## Claims this ticket checks

Numbered rows are the README's. Lettered rows are this ticket's own. Each is settled by
running the pinned CLI through `just quint` and quoting the output. An answer that
differs from the one stated is a design change: stop and bring it to the maintainer.

| # | Claim | Check |
| --- | --- | --- |
| 1 | A `verify` that passes does not start the Rust evaluator; one that names an invariant and reports a violation does, and so does an `--observation` that is reached. So the witness path of point 1 needs the evaluator QM01 installs (read in `verify.js` and `rust/invariantsReporter.js`, not run) | step 2: the logs of a pass, a violation and a reached witness; step 7: the whole recipe with the external network denied |
| 7 | The properties a `verify` checks are the ones named on its command line; with none named it falls back to the definitions declared with the `invariant` qualifier, and the model declares none. A run can therefore pass having checked nothing, so a pass means something only after `Canary` was violated through the same instance (read in `cliHelpers.js` lines 91 and 117 and `cliCommands.js` line 493, not run) | step 2: a `verify` with no property flag, and one with `--no-invariant`, each pass on a copy whose every property is false; step 6: the control "the canary holds" |
| 8 | Quint tries a server on `localhost:8822` before it starts its own (read in `apalache.js` from line 490; AP01 ran the half with the port free at `5b74af3`, and no record shows the connecting line printed) | step 2: the three log lines of point 4, on a run with the port free, and the connecting line matched in `apalache.js` itself, since shared rule 10 forbids a run against a server it did not start. Claim 9's `--search-observations` probe prints that line only on meeting the server its own first call started, which shows the spelling and not this claim; the recipe never uses 8822, so its runs say nothing of this claim; Verification's green control runs the recipe with a listener on 8822 (ruling 9) |
| 9 | One `--observation` passes when reached and fails when not; `--search-observations` only warns, and several `--observation` flags pass when one is reached (read in `verify.js` from lines 133 and 176, not run). `--search-observations` searches the definitions declared with the `observation` qualifier and nothing named with `--observation` (`cliCommands.js`, lines 497 to 498; `verify.js`, line 134) | step 2: a reached witness; an unreachable one; two `--observation` flags, one reached and one not; and `--search-observations` on a copy that declares the unreachable one with the `observation` qualifier. Each with its exit status and result line. The last connects more than once, so its log is read by point 4's rule for such a run, not by the rule against the connecting line |
| 10 | A syntax error, a type error and a counterexample all exit 1, and a deadlock is reported as a violation (read in `cliCommands.js` from line 638 and `apalache.js` from line 129, not run). The deadlock half holds only if Apalache reports a deadlock under the configuration Quint builds, which claim F settles first. If claim F finds that it reports none, this half has no run: record it as read and not run, with claim F's output, and put it to the maintainer at step 4's **Stop** (Open points, "A witness on a deadlock's trace") | step 2: the four runs and their exit statuses; step 6: the controls "ill-typed" and "deadlock" |
| 11 | The output names the violated invariant only when the reporter can evaluate the counterexample (read in `cliReporting.js` from line 261, not run) | step 2: the cross-mark line of a caught mutant, quoted byte for byte with `od -c`; its absence on the deadlock run, if claim F produced one (row 10) |
| 12 | The whole of `verify-quint` finishes inside the job's timeout, with the head-room of point 8 (not read) | step 7, locally; step 13, in CI, with the run's URL |
| A | `--invariants` takes every word after it, the input file included, so the file goes first (read in `cli.js` line 334 and the comment at line 60, not run) | step 2: the same run with the file last, quoted |
| B | `--no-invariant` with `--observation` is accepted and leaves the observation as the only thing checked (read in `cliHelpers.js` from line 171, not run) | step 2: the witness run on a copy whose `Canary` is declared `invariant` |
| C | `just quint parse --out` writes JSON whose modules list each definition's kind, qualifier and name, each sum type's variants, and each instance's module; a variant also appears as a definition (read in `parsing/ToIrListener.js` lines 379 to 423, not run) | step 2: the helper's output on the model, beside the model's text |
| D | With `FORCE_COLOR=0` and the output sent to a file, no line carries a colour code, locally and on the runner (not read) | step 2: a search for the escape byte in a log, after a positive control with `FORCE_COLOR=1`; step 13 for the runner, where the logs are gone after a green run: the evidence there is that every line the recipe matched whole was found, which a colour code inside one would have prevented, and nothing wider |
| E | `git apply`, run through `git -C` in a directory outside any worktree, skips leading header lines, applies only on exact context, and exits non-zero otherwise; inside a worktree's subdirectory it can skip a path silently (not read) | step 2: a patch that applies, one with a changed context line, and one run inside `ai_tmp/`, each with its exit status and a `cmp` |
| F | What Apalache 0.62.4 reports for a `step` that is never enabled, under the configuration `createConfig` builds, which sets no deadlock option (read in `apalache.js` from line 98; Apalache's side not read). And what a witness run prints when the trace returned for a deadlock holds a state the witness is true in: read in `verify.js`, lines 269 to 317, it is `[observed]` and exit 0 | step 2: the run, quoted; the control "deadlock" then expects that branch. Then the pass on a copy whose `step` stops being enabled after a few steps, quoted: it shows whether a deadlock fails a pass. The witness half is not probed: Quint asks Apalache for the negated observation (`verify.js`, lines 120 to 121), so a witness run meets the witness's state as an ordinary counterexample before any deadlock behind it, and no fixture hands it a deadlock's trace |
| G | The runner has what the recipe needs: `mktemp -d`, `git`, pixi's Python, and no exported bash function, which the `quint` recipe's guard refuses (`scripts/install-apalache.sh`, the `BASH_FUNC_` test) | step 13: the first CI run |
| H | A denial that blocks the external network and allows loopback lets a `verify` pass; on macOS a `sandbox-exec` profile, on Linux `unshare -rn` with `lo` brought up (not read, not run) | step 7: a loopback connection succeeds and §11's two `curl` commands fail inside the same denial |
| I | After each run the port is free again within the bounded wait (AP01 ran it on macOS at `5b74af3`; not run on Linux). The recipe waits for the port, not for the pid it read from the log: a process can outlive its listener, and nothing here shows the process gone | every run of step 5; step 13 for Linux, where a green run means every wait succeeded |
| J | A `verify` of a file outside the worktree leaves nothing in the worktree but `_apalache-out/` | step 7: a `find -cnewer` over the whole worktree, ignored directories included, after its positive control, a file rewritten with its modification time put back; and the root's own listing before and after, which the `find` leaves out. `git status --short --ignored` and `just check-clean` show only Git's view, in which an ignored directory such as `.quint/` is one line whatever changes inside it |
| K | `editorconfig-checker` reports a patch's context lines, for their odd indentation and for the single space that stands for a blank line, and the `trailing-whitespace` fixer rewrites that space (read in `.editorconfig`, `.pre-commit-config.yaml` and `.pre-commit-fix.yaml`, not run) | step 5: `just lint` and `just fix` on the patches, before point 11's two edits and after. Outcome: the fixer half holds; the lint half is false, since `editorconfig-checker` v3.11.3 skips `\.patch$` by default (ruling 13) |
| L | Each of QM02's three witnesses is reached on `pachinko_walk` at its bound. The seed queues two pockets for three consumers, so that `PullFindsNoPocket` can fire (README, under "What each ticket delivers") | step 2: each witness run at every measured bound, and the shallowest bound that reaches it |
| M | Quint launches and uses its own server on `--server-endpoint=localhost:<P>` for a free P (ruling 10) | step 2's two runs at `dc4ad8e` (a canary and a witness at `--max-steps=3` on one OS-assigned P), with the script and its output quoted in full in the hand-back. Outcome: launch shown (Quint's three lines for P and the spawned server's start-up line for P, once each, no joining line); "uses" not shown, since Apalache prints its line before it binds and Quint's connection is not tied to the spawned process (point 4). Repeat: step 5's green run |

## Non-goals

- No rule, invariant, guarantee, guard, effect or witness is added to the model, and
  `quint/pachinko.qnt` is not edited. If the recipe cannot read the model as QM02 landed
  it, stop and ask.
- No change to `just check`'s recipe list in `pyproject.toml`. `verify-quint` is slow
  and needs Apalache and the evaluator.
- No inductive invariant: QM13 adds that run.
- No trace fixtures. `just quint-traces`, and the regeneration-and-diff step it appends
  to `scripts/verify-quint.sh`, are QM10's.
- No second instance, which is QM09's, and no change to `pachinko_walk`'s domains or
  configuration.
- No change to the `quint` recipe's guard, to how Quint picks its endpoint, or to
  either installer.
- No pre-commit hook that runs Quint, and no `verify-quint` in
  `.github/workflows/release.yml`.
- No cache for the Quint installs in CI.
- No `CHANGELOG.md` entry. It records the crates' changes.

## Shared rules (QM01 to QM13)

1. **The Allium decides.** `docs/specs/pachinko.allium` is the source of truth for
   behaviour (decision 0002). The model is derived from it and from nothing else. Read
   each rule and invariant in the Allium at the ticket's base, never from a ticket's
   summary of it, a page or a chat. No ticket reads the Rust or the double to decide
   what the model does. A ticket may read them for names, for the walk's domains and
   configuration, and, in QM10 to QM12, to map steps and state.
2. **The model never leads.** A counterexample has one of three causes. The model
   transcribes the Allium wrongly: fix the model. The property transcribes the Allium
   wrongly: fix the property, against the Allium's text. The Allium is wrong or silent:
   stop, write the trace and the question under Open points, and ask the maintainer. Never
   weaken an invariant, narrow a domain, drop a rule or add a guard the Allium does not
   have to make a run pass. Never settle either `open question` in the Allium.
3. **Names are fixed.** The model is `quint/pachinko.qnt`, module `pachinko`. An
   instance is a module `pachinko_<bound>` at its foot; the first is `pachinko_walk`.
   The sum type `Rule` has one variant for each Allium rule the model has so far, spelt
   as the Allium spells it.
   A rule has `guard_<Rule>`, `effect_<Rule>` and `witness_<Rule>`. An Allium invariant
   or guarantee is a property under its Allium name; `FiredMatchesGuards` and
   `UnansweredStepChangesNothing` check the labels. The ghosts are `fired`, `last`,
   `answer` and `prev`. A mutant is `quint/mutants/<ticket>-<slug>.patch`. Top-level
   actions carry `WalkStep`'s names (`crates/libpachinko/tests/queue/walk.rs`) in lower
   camel case. The gate is `just check-quint`, the verify recipe is `just verify-quint`,
   and the trace fixtures live in `quint/traces/`.
4. **One action per cascade, and every step is total.** A pull with its `HoldRecord`
   steps is one action. A lease's end with its `Freed` rules is one action. A publish
   with the revival it causes is one action. A step that no rule answers changes
   nothing and leaves `fired` empty; from QM09, `advance` and a `tick` with nothing due
   move only the clock. No guard and no effect on the state reads a ghost.
5. **The domains are a ruling.** `pachinko_walk` has the walk's domains and
   configuration: 2 publishers, 3 consumers, 3 pockets, 3 record keys, ranks 0 to 3,
   pull limits -1 to 3 (-1 and 0 until QM05), `max_pull_batch` 2 and
   `max_consecutive_expiries` 2. A ticket
   that cannot verify at these inside the CI job's timeout stops and asks. It does not
   shrink a domain or drop an instance. QM03 sets each instance's `--max-steps`; a
   later ticket may raise it and never lowers it.
6. **Verified means this.** From QM03 on, `just verify-quint` shows all of it. `Canary`
   is violated on every instance. Every property passes on every instance, each named
   on the command line. Every rule the ticket owns has its witness reached. Every
   mutant the ticket lists typechecks and is caught by the one property it names, which
   may be any property the recipe checks, and which the unchanged model's pass on that
   instance shows to hold at the same bound. Each check fails closed: zero instances, a
   witness not reached, a patch that does not apply, a mutant that survives, a mutant
   caught by another property, and an error or a deadlock read as a catch are all
   failures. QM02 shows the same by hand for one witness and one mutant. An owned
   invariant that no listed mutant aims at is reported in the hand-back as checked and
   not mutation-tested.
7. **No clock before QM09.** QM02 to QM08 add no `now`, no timestamp field and no TTL.
   While the model has no clock, a specification change that only says when something
   is due changes nothing in the model, as long as the untimed lapse still covers it.
8. **What the model lacks is written down.** A behaviour the Allium allows and the
   model does not yet have is one line in the model's header comment, under "Not yet
   modelled", naming the ticket that adds it. That ticket deletes the line. A property
   that would fail only because of such a gap carries the gap as a named exception, and
   the same ticket removes the exception. A property is transcribed whole, conditions
   included, even where a condition is always true so far.
9. **Quint runs through the recipe.** Every Quint command is `just quint <args>`, run
   from the repository's root, never a bare `quint` on `PATH`. A claim about the CLI's
   behaviour is checked by running the pinned CLI and quoting its output, never from
   memory or from a page.
10. **The network is named, and the checker is the pinned one.** `just initialize`,
    `just install-quint`, `just install-apalache` and `just install-quint-evaluator`
    reach the network, and each is a named, authorised step in the ticket that runs it
    (`tickets/CONVENTIONS.md` §11, "Network"). `just check` reaches none. No step lets
    Quint download anything itself. Before any `verify` run by hand, show that nothing
    is listening on `localhost:8822`; never pass a `--server-endpoint` other than
    `verify-quint`'s own `localhost:<free port>`; never run a `verify`, or any other
    `just quint` command that needs the evaluator, while `just install-apalache` or
    `just install-quint-evaluator` runs; and never run a `verify` by hand while another
    worktree runs one by hand. `just verify-quint` picks and probes a free port of its
    own for each run (QM03, ruling 6). A `verify` talks to an Apalache server over the
    loopback interface, so a network denial used as evidence for a `verify` denies the
    external network and allows loopback, and its negative controls are §11's two `curl`
    commands.
11. **One change carries the model and what depends on it.** A change to
    `quint/pachinko.qnt` re-cuts every mutant patch it breaks, keeping the mutation and
    the property it names, and runs `just verify-quint` once QM03 has landed that recipe.
    Once `quint/traces/` exists it also regenerates the fixtures, before any gate runs,
    because `just check-quint` then compares the model's hash, and keeps both replays
    green: the Rust test in `just test` and, once QM12 has landed, `just python-double`. A
    field or a step the model gains is either mapped in each replay or added to that
    replay's list of what it does not compare, naming the ticket that will map it. A step
    on a replay's list ends that replay of every trace that holds it, so a ticket lists a
    step only with the maintainer's answer on which ticket maps it. The patches, the
    fixtures, their generator and the replays are in the Files touched of every ticket
    that changes the model, and the hand-back lists each patch re-cut. A change to
    `docs/specs/pachinko.allium` that touches a modelled rule, invariant or guarantee
    updates the model in the same change, runs `just check-quint`, and runs
    `just verify-quint` if the recipe exists.
12. **Files.** Edit only the files the ticket lists, plus its own `status:` line and
    hand-back notes. A shared file is listed as `shared, own lines`. A change needed
    elsewhere is handed back, not made (`tickets/CONVENTIONS.md` §11). Scratch goes in
    `ai_tmp/<ticket>/` and is never committed.
13. **Evidence, and the series base.** Each quoted output is headed by the commit it ran
    at and shows its exit status. A check that passes by printing nothing follows its
    positive control (`tickets/CONVENTIONS.md` §11, "Quoted evidence names its commit"
    and "Checks fail closed"). Where §11 says `main`, read the series base the
    maintainer named: for the worktree's start, for the closing fetch and merge, and
    for the evidence quoted afterwards. Pushing and opening a pull request are
    separately authorised.

## Adversarial review

This ticket runs `tickets/CONVENTIONS.md` §14 at each checkpoint it marks: its phases,
its two lenses, its two rounds at most, its scope guard and its record. These deltas
apply, and every ticket of the series carries them word for word.

- **Reviewer.** Codex, Sol, which is `codex exec -m gpt-6.2-sol`. The maintainer named
  Sol for this series on 2026-11-25, in place of the model §14 prints. Confirm
  `codex exec --help` on the day, as §14 asks. Fall back to a fresh-context
  `claude-opus-5-5` subagent only if `codex` is not on `PATH`, and say so in the
  hand-back notes.
- **A usage limit is not a clean review.** If a Codex log ends in a usage-limit error,
  the lens is incomplete. Stop and ask the maintainer whether to wait or to use the
  fallback. Never record it as "no findings".
- **Command.** Run this from the worktree, once per lens:

  ```sh
  dir="$PWD/ai_tmp/review/<id>-<n>"
  mkdir -p "$dir"
  codex exec -m gpt-6.2-sol -s read-only -C "$PWD" \
    -o "$dir/last-<lens>.md" "<brief>" \
    < /dev/null >| "$dir/log-<lens>.txt" 2>&1 &
  pid=$!
  wait "$pid"
  echo "exit $?"
  ```

  `<id>` is the ticket id, `<n>` the checkpoint's number, and `<lens>` the lens. A
  second round uses `<lens>-2` in all three names. `< /dev/null` closes stdin; without
  it the run waits forever. `-o` holds only the last message. `>|` is for a shell with
  `noclobber`. Under `-s read-only` Codex cannot write files, so the brief tells it to
  put its complete findings in its final message, and the runner copies
  `last-<lens>.md` to `findings-<lens>.md` under a first line `Source: last-message`.
  If §14 on the ticket's base already prints a command that redirects stdin from
  `/dev/null`, use §14's, with Sol's model.
- **Completion.** A lens is complete when its process, followed by the process id the
  command captured, has exited 0 and `last-<lens>.md` is not empty. Never wait on a
  file name or a `pgrep` pattern, which can match a run in another worktree. A lens
  that exits non-zero or leaves an empty file runs again, once; a second failure stops
  the ticket.
- **Lenses.** `conformance` and `breakage`, as §14 defines them. A checkpoint marked
  "with a design lens" adds a third reviewer, `design`: does the model say what the
  Allium says, is anything the Allium allows missing without being listed under "Not
  yet modelled", and could a property hold for a reason other than the one claimed.
- **Brief.** It gives the ticket's path, `tickets/CONVENTIONS.md`,
  `docs/specs/pachinko.allium`, the checkpoint's questions, and the artefact. At a plan
  checkpoint the artefact is the plan file. At a checkpoint on a model or a recipe it
  is the files the ticket names there, with the output of the controls run so far. At
  a diff checkpoint it is `git diff "$base"...HEAD` plus the uncommitted changes.
  `base` is the commit step 1 records. The brief never gives the author's reasoning or
  the hand-back's conclusions.
- **Triage and apply.** Separate fresh subagents check each finding by a command or a
  read and write `ai_tmp/review/<id>-<n>/verdicts.md`. They apply valid fixes one
  writer at a time. Before the lead runs `just check` or `just verify-quint`, it
  confirms every writer has stopped.
- **After the last checkpoint.** A merge or a rebase onto the series base, or a fix made
  after the last checkpoint, as after a red CI run, that changes a file under the
  ticket's Files touched was not reviewed. The agent shows that diff
  at the push stop and asks whether the last checkpoint runs over it first.
- **Network.** Each checkpoint authorises its model call (§11, "Network").

`<id>` is `QM03`. Checkpoints:

- 1, in step 3: the plan, `ai_tmp/qm03/plan.md`, before any tracked file changes. The
  **Stop** for the ruling on "Design proposed" follows it, in step 4.
- 2, in step 8: the recipe and its controls, before the CI job joins `needs`.
- 3, in step 11: the diff, before the final commit.

## Files touched

QM01 and QM02 edit several of these files before this ticket's base exists. Find each
sentence with `rg` at the base; the quotations in step 10 are from `cf1f3f3`.

| Path | Class | Content |
| --- | --- | --- |
| `scripts/verify-quint.sh` | new | the runner, POSIX `sh`, executable like the other scripts, with a header comment that states points 2, 4 and 7 |
| `scripts/verify-quint-model.py` | new | the helper of point 6; no shebang, run as `python -I -B`, as `scripts/diagrams.py` is run by its recipe |
| `quint/verify.txt` | new | the bounds, with a comment naming decision 0022 and shared rule 5's "never lowers" |
| `quint/mutants/qm03-claim-leaves-pocket-queued.patch` | new | the first mutant of point 12 |
| `quint/mutants/qm03-claim-ignores-held-lease.patch` | new | the second |
| `Justfile` | shared, own lines | `verify-quint`, with a comment; the sentence "Not a gate (decision 0021)" in the `quint` recipe's comment |
| `.editorconfig` | shared, own lines | the section of point 11, with a comment |
| `.pre-commit-fix.yaml` | shared, own lines | the `trailing-whitespace` hook's `exclude` |
| `.github/workflows/ci.yml` | shared, own lines | the `quint` job and its comment; `quint` in `check`'s `needs` |
| `docs/decisions/0021-project-managed-quint-cli.md` | shared, own lines | the amendment of step 10 |
| `docs/decisions/0022-<slug>.md` | shared, own lines | created by QM02, under the path step 1 finds by its `canonical_for` key, whatever its number: the recipe, its bounds, and what a green run shows and does not show |
| `docs/reference/commands.md` | shared, own lines | a `just verify-quint` row; the list of recipes outside `just check`; the `just quint <args>` row's sentence on gates |
| `docs/reference/quality-gates.md` | shared, own lines | "Outside the gate"; "In continuous integration": the job table, the counts of jobs, the paragraph "The mapping is not one to one"; "On `main`": the jobs `check` needs |
| `docs/reference/testing.md` | shared, own lines | one sentence that names `just verify-quint` and points at decision 0022 for what it proves and does not: beside QM02's sentence on the model's checks if QM02 added one (its row was conditional, and its author found no place for it), otherwise where the page says what checks the design |
| `docs/how-to/work-with-the-specs.md` | shared, own lines | run `just verify-quint` after a change to the model; how to cut and re-cut a mutant; a `just quint verify` by hand uses 8822, so never two at once across worktrees; the recipe picks its own port |
| `docs/how-to/develop-locally.md` | shared, own lines | "Quint": the recipe, and what it needs installed |
| `docs/explanation/security-model.md` | shared, own lines | the sentence "No gate runs those commands.", and that the recipe never uses 8822 and runs each `verify` on a free port of its own |
| `docs/reference/configuration.md` | shared, own lines | rows for `quint/verify.txt` and the two scripts; the `.editorconfig` and `.pre-commit-fix.yaml` rows |
| `docs/project/repository-map.md` | shared, own lines | the `scripts/` lines name the two scripts; `quint/` names `verify.txt` and `mutants/` |
| `AGENTS.md` | shared, own lines | `just verify-quint` in the same-change rule QM02 wrote; and the line of ruling 7 on by-hand runs and the recipe's own port |
| `.agents/skills/spec-change/SKILL.md` | shared, own lines | the same, in the skill's body; its frontmatter is frozen and its bridges are not touched |
| `.scratch/quint-model/QM03-verify-recipe-and-ci.md` | ticket | `status:`, the hand-back notes, a correction to Verification that a control shows is needed, and the lines of this ticket that step 4's ruling replaces (step 2's recount, point 12), each recorded under Departures |
| `.scratch/quint-model/README.md` | shared, own lines | QM03's Status cell; and, only if the maintainer rules against a recommended answer, the sentences that ruling changes there |
| `.scratch/quint-model/QM04-*.md` to `QM13-*.md` | shared, own lines | only if the maintainer rules against a recommended answer: the sentences that ruling changes, each listed under Design rulings |
| `tickets/T39-decide-q2-q6.md`, `tickets/T40-pocket-order-model.md`, `tickets/T42-clock-model.md`, `tickets/T43-caller-contract.md`, `tickets/T45-drop-joining.md`, `tickets/T46-no-claim-without-records.md`, `tickets/T47-start-rule-and-config-bounds.md` | shared, own lines | only if the maintainer's ruling differs from a recommended answer, and only in a ticket still `todo`: the paths and commands that its "The Quint model" paragraph and its `quint/pachinko.qnt` row take from this ticket, each listed in the hand-back |

## Steps

1. **Worktree and baseline.** Create the worktree on `ticket/qm03-verify-recipe-and-ci`
   from the series base the maintainer names, once QM02 has merged there, and record the
   base's full commit id as `base`. `git ls-files .scratch/quint-model/` must list the
   README and this ticket. Run `just initialize` (network, authorised). Run `just check`
   on the untouched worktree and quote its last line, headed by the commit. Then show that
   QM01 and QM02 are in the base, quoting each: `ls quint/pachinko.qnt`,
   `rg -l '^canonical_for: \[decision_quint_model\]' docs/decisions`, which must print
   one path, `just check-quint`, and `just --list` naming `install-quint-evaluator`. If
   one is missing, stop. The path `rg` prints is decision 0022's record even if QM02
   had to take another number; a file that merely starts `0022-` is not. Quote
   `just --show quint` and say whether its `env` unsets the proxy variables (point 4).
   Read QM01's and QM02's hand-back notes; where a ruling differs from the recommended
   answer this ticket assumes, list the difference in `ai_tmp/qm03/plan.md` and raise
   it at step 4.
2. **Read and probe before writing.** No tracked file changes in this step. Work in
   `ai_tmp/qm03/`, on copies of the model; each `verify` follows a probe that shows port
   8822 free, and the probe follows its own positive control (a listener on the port,
   started as this ticket's Verification starts one). Settle claims 1, 7, 8, 9, 10, 11, A,
   B, C, D, E and F as the table says, quoting each command, its output and its exit
   status. If step 1 found that the `quint` recipe does not unset the proxy variables,
   every `verify` run by hand in this ticket, here and in steps 5 to 7, runs under
   `env -u grpc_proxy -u https_proxy -u http_proxy`: the script's own unsetting covers
   only the runs it makes. Count the variants of `Rule` in the base's model: this
   ticket's text assumes three. If the count differs, a T ticket landed between QM02
   and this one: name it, and have the plan recompute the witnesses, their depths and
   the bound from the model as it is (README, "The T tickets that touch the model").
   The plan then also lists each line of point 12, of the acceptance criteria and of
   Verification that names a witness, a mutant or a count the base no longer has, with
   its replacement, and step 4 puts that list to the maintainer with the rest. Time
   the pass on
   `pachinko_walk` at `--max-steps` 6, 8, 10 and 12, and find the shallowest bound at
   which each witness of the base's model is reached (claim L; three witnesses, as
   this ticket was written). If one is
   reached at no measured bound, **stop** and bring the model's text and the runs to the
   maintainer: the recipe cannot be green, and neither a lower standard nor an edit to the
   model is this ticket's to choose. Otherwise write `ai_tmp/qm03/plan.md`:
   - the table of point 7 with the lines the runs really printed beside the lines this
     ticket expects;
   - `quint/verify.txt` in full, and the measurements behind its bound;
   - the outline of `scripts/verify-quint.sh` against points 2, 4, 7, 9 and 10, and of
     the helper against point 6, with the helper's lists for the model as it is;
   - each mutant as a diff, with the Allium's text it breaks beside it, the one
     property that must catch it, and the trace QM02's model gives;
   - each control of step 6 and how it is built;
   - the CI job, and the edit to each page in Files touched.
3. **Adversarial review** (checkpoint 1: conformance and breakage, per
   `tickets/CONVENTIONS.md` §14, over `ai_tmp/qm03/plan.md` with step 2's output).
   Questions:
   - Can the recipe print its last green line when a property of the model was never
     named on a command line, or a witness or a mutant was never run?
   - Can a mutant count as caught when its run ended in a type error, an argument error,
     a deadlock, or a violation of a property other than the one it names?
   - Can a run be answered by a server the recipe did not start, and the recipe not
     notice?
   - Does the helper's rule miss a definition of QM02's model, or take a helper, a
     constructor or a constant for a property? Does it refuse a type declaration, or
     pass a property that sits in an instance?
   - Is each expected line something step 2 saw printed, or only something read?
   - Is the body of each `witness_<Rule>` in the base's model `fired.contains(<Rule>)`
     and nothing else? The helper refuses any other body (ruling 4).
   - Does any step lower a bound, shrink a domain or edit `quint/pachinko.qnt`?
4. **Stop for the ruling.** **Stop** and put "Design proposed" to the maintainer, with
   the checkpoint's verdicts, step 2's measurements and any claim whose answer differed.
   Record the ruling on each of the thirteen points. If it changes a recommended
   answer, edit the sentences it changes in the README and in the later tickets, and
   list them under Design rulings. Where the ruling replaces a line of this ticket,
   one that step 2's plan listed after the recount or a slug or edit of point 12,
   make that replacement here too, in point 12, Files touched, the acceptance criteria
   and Verification, and quote each under Departures.
5. **The patches under the hooks, then the recipe, green.** Cut each patch with
   `diff -u` from a copy edited under `ai_tmp/qm03/`, never by hand, add both, and save
   them under `ai_tmp/qm03/saved/`. Red first (claim K): `just fix` changes a patch
   that has a blank context line (`cmp` against the saved copy exits 1); `just lint`
   reports no patch, since `editorconfig-checker` v3.11.3 skips `\.patch$` by default
   (ruling 13), so claim K's lint half is false; restore the patch from the saved
   copy. If neither patch has such a line, say so, and show it on a scratch patch that
   does. Keep that patch at `quint/mutants/qm03-scratch.patch`, untracked, with a saved
   copy of its own: `just fix` reads no file under `ai_tmp/` (the `exclude` at the head
   of `.pre-commit-fix.yaml`) and no untracked file Git ignores, so a patch kept under
   `ai_tmp/` is never rewritten and its `cmp` cannot exit 1. Then add the
   `.editorconfig` section and the `.pre-commit-fix.yaml` exclusion, and show the green
   half: `just fix`, then `just lint`, then `cmp` exits 0 for each patch, the scratch
   one included. Remove the scratch patch before the recipe first runs: the recipe
   takes every `*.patch` under `mutants/` for a mutant. Then add the helper,
   `quint/verify.txt`, the runner and the `Justfile` recipe.
   With the port probe green, run `just verify-quint` and quote its whole
   output and exit status, headed by the commit and "with uncommitted changes". Run
   `sh -n scripts/verify-quint.sh`, and run the recipe once under `/bin/sh` on macOS,
   which is bash 3.2: no array, no `local`, no `[[`.
6. **Red: every branch that fails closed.** Write `ai_tmp/qm03/make-controls.sh`, which
   takes a directory and builds in it each control marked "script" below, from `quint/`
   in the worktree as step 5 left it: the model, `verify.txt` and both patches, none of
   them committed yet. Verification runs the same script after step 12's commit, when
   that tree is the committed one. For each row run `just verify-quint <copy>`, and
   quote the failing line and the exit status. `quint/` is never edited.

   The recipe's static checks run first, so a control fails for its own reason only if
   everything before its branch still passes on its copy. A control that edits the
   model does so on lines no patch has in a hunk, the drifted patch apart. A control
   aimed at a witness or a mutant leaves every property true, so the canary run and the
   pass are green before its branch is reached. A control that trips an earlier check
   all the same does not pass: its row's message is missing from the log, and that is
   a control to rebuild, not a result.

   | Control | Built how | The recipe must print |
   | --- | --- | --- |
   | Empty directory | `mkdir` | `pachinko.qnt is missing` |
   | No instance | the model cut at `module pachinko_walk` | `no instance module` |
   | A second file | a copy of the model beside it, as `other.qnt` | `other.qnt` |
   | A hidden second file | a copy of the model beside it, as `.extra.qnt` | `.extra.qnt is a second .qnt file` |
   | An unreadable directory | `chmod 100 <dir>` on a copy, as a user who is not root. Positive control first: `/bin/ls -A <dir>` exits non-zero, and `test -d <dir>` and `test -e <dir>/pachinko.qnt` pass, so the run reaches the helper. Afterwards `chmod 755 <dir>` | `cannot read <dir>` |
   | A stray module | `module qm03_stray` appended to the model | `qm03_stray` |
   | Unlisted instance | `verify.txt` without its `pachinko_walk` line | `is not in` |
   | Stale bound | `verify.txt` with a line for `pachinko_none` | `which the model does not have` |
   | An unterminated bound | `verify.txt` with `pachinko_none max-steps=8` appended and no newline after it. Positive control: the file's last byte is `8` | `pachinko_none, which the model does not have` |
   | A NUL in a bound | `verify.txt` whose `pachinko_walk` row is followed by a NUL byte, and whose last row is a NUL byte and `pachinko_none max-steps=8`, made with `printf`. Positive control: `od -c` shows two NUL bytes | `verify.txt holds a NUL byte, which no row may hold` |
   | Malformed bound | `max-steps=ten` | a message naming the line |
   | The canary holds | script: `Canary`'s body replaced by `true` | `Canary was not violated` |
   | A new property | script: `val ScratchFalse = false` added to `pachinko` | `violated on the unchanged model`, naming `ScratchFalse` |
   | A property that fails late | script: `val ScratchLate` added to `pachinko`, true at the start and after any one step and false after two, such as "fewer than two leases were ever granted" | `Canary violated`, then `violated on the unchanged model`, naming `ScratchLate`: the pass reported it, not the canary run |
   | A property in an instance | script: `val ScratchInstance = false` added to `pachinko_walk` | `in an instance`, naming `ScratchInstance` |
   | A rule without a witness | script: one `witness_` definition removed | `has no witness` |
   | A witness without a rule | script: `val witness_Nothing = true` added | `names no rule` |
   | A definition that breaks the naming | script: `invariant ScratchQualified = true` added | `ScratchQualified` |
   | A witness that is always true | script: `witness_ReleaseRequeuesPocket`'s body replaced by `true` | `witness_ReleaseRequeuesPocket is not fired.contains(ReleaseRequeuesPocket)` |
   | A witness of another rule | script: `witness_PullFindsNoPocket`'s body `fired.contains(PullFindsNoPocket)` replaced by `fired.contains(PullClaimsFrontPocket)` | `witness_PullFindsNoPocket is not fired.contains(PullFindsNoPocket)` |
   | An unreachable witness | script: the copy's `verify.txt` bound set to 2, below `witness_PullFindsNoPocket`'s depth of 3; the model untouched | `witness_PullFindsNoPocket was not reached within 2 steps` |
   | A patch that does not apply | a hunk whose removed line the model lacks | `does not apply` |
   | A drifted patch | script: one context line of the first mutant changed in the model | `does not apply`, and the re-cut advice |
   | A drift a lax Git configuration accepts | script: one context line of the first mutant, in no hunk of the second, given one interior space more, plus a file `drifted-ws.gitconfig` beside the copy holding `[apply]` with `ignoreWhitespace = change` and `whitespace = fix`; run as `GIT_CONFIG_GLOBAL="$PWD/<dir>/drifted-ws.gitconfig" just verify-quint <dir>/drifted-ws`. Its positive control, quoted first: the first patch, applied by plain `git -C <a scratch copy outside any worktree> apply` under the same `GIT_CONFIG_GLOBAL`, exits 0 | `does not apply`, naming `qm03-claim-leaves-pocket-queued` |
   | A patch without a property | the first mutant minus its `# property:` line | a message naming the header |
   | A patch naming no property of the model | `# property: NoSuchProperty` | a message naming it |
   | A patch on another file | a hunk for `quint/verify.txt` | a message naming the file |
   | An ill-typed mutant | a module with a type error appended | `does not typecheck` |
   | A survivor | a comment appended | `survives` |
   | A mutant caught by another property | the first mutant renamed to a property it leaves alone | `survives` |
   | No mutants | a copy of `quint/` with its `mutants/` removed | `no mutant in` |
   | An empty `mutants/` | a copy whose `mutants/` exists and is empty, the two patches removed by name | `no mutant in` |
   | A `mutants` that is a file | `mutants/` removed, and a regular file written at that path | `cannot read <dir>/mutants` |
   | An unreadable `mutants/` | `chmod 000 <dir>/mutants` on a copy, as a user who is not root. Positive control first: `/bin/ls -A <dir>/mutants` exits non-zero. Afterwards `chmod 755 <dir>/mutants`, and `/bin/ls -A` exits 0 and lists both patches, before anything removes the copy | `cannot read <dir>/mutants` |
   | A directory named like a patch | `mkdir <dir>/mutants/qm03-dir.patch` beside the two patches | `qm03-dir.patch is not a regular file` |
   | A subdirectory of `mutants/` | `mkdir <dir>/mutants/next-ticket`, holding a copy of the first patch, beside the two patches | `next-ticket is not a regular file` |
   | A NUL in a patch's header | the first mutant with its `# property:` key written `# prop`, a NUL byte, `erty:`. Positive control: the patch holds one NUL byte | `qm03-claim-leaves-pocket-queued.patch holds a NUL byte` |
   | A model directory that is a symbolic link | a symbolic link to a full copy of `quint/`, on which the recipe passed before the check was added | `is a symbolic link` |
   | A file in `mutants/` that is no patch | a copy of the first patch as `<dir>/mutants/qm03-extra.diff`, beside the two patches, on which the recipe passed with two mutants before the check was added | `qm03-extra.diff is not a *.patch file` |
   | A `verify.txt` that is a symbolic link | `verify.txt` replaced by a link to a byte-equal copy outside the directory, which the recipe read through before the check was added. Positive control: `cmp` through the link exits 0 | `verify.txt is a symbolic link` |
   | A blank header value | the first mutant with its first line `# mutant:` and two spaces, on which the recipe passed before the check was added. Positive control: `python` reads that line back | `header line 1 gives '# mutant:' no value` |
   | A mutant name with a newline | the first patch copied beside itself as `extra`, a newline, `qm03-claim-leaves-pocket-queued.patch` (made with `printf`), so a line reader would see the real patch twice | `is not a valid name in <dir>/mutants`, with `'extra\nqm03-claim-leaves-pocket-queued.patch'` |
   | A mutant taking from another file | a third patch, `qm03-from-source.patch`, cut with `diff -u` from a copy whose `pachinko_walk` gains `import extra.* from "<path>"`, the path climbing to `/` with `..` and then naming, by its absolute path, a `.qnt` file outside the copy; its header names `OneActiveLeasePerPocket` | `pachinko_walk takes extra from another file:` and the path, from the check on the patched copy |
   | A model taking from another file | the copy's `pachinko.qnt` holds the instance alone, taking `pachinko` `from "../ext/base"`, and `ext/base.qnt` beside the copy, not inside it, holds `pachinko`, so the second-file check does not fire | `takes pachinko from another file: ../ext/base` |
   | A mutant that edits its property | script: the first mutant with one more hunk, which replaces the body of the property it names by `false` | `changes the property it names` |
   | A mutant that replaces its instance | script: a mutant that leaves `pachinko` alone and makes `pachinko_walk` a module of its own, whose `OneActiveLeasePerPocket` is `false`; the copy typechecks | `changes the instance pachinko_walk` |
   | A deadlock | script: a mutant whose `step` is never enabled | `not a counterexample to OneActiveLeasePerPocket`, ending `: reached a deadlock` (claim F) |
   | A canary run that deadlocks | script: the deadlock control's edit to `step` made in the model itself, not as a patch | `pachinko_walk: the canary run is not a counterexample to Canary: reached a deadlock` |

   The new-property row is also the green half of point 6: nothing but the model
   changed, and the recipe checked the new name. It is the canary run that reports
   `ScratchFalse`, so the row after it is the one that shows the pass carries the list.
   An unreachable witness is built from the bound, not from the witness's body, which
   the helper now checks, nor from the rule's guard: the
   control leaves every guard, action and property as it was, and by QM02's ruling at
   its step 3 the action calls `guard_<Rule>`, so a guard made false changes what the
   model does. `FiredMatchesGuards` does not notice that, because it reads the same
   guard: on QM02's draft, with `guard_ReleaseRequeuesPocket` false, it passed when
   named alone. Seven failing branches have no row, because none can be produced
   without a race, an OS failure or a test hook:

   1. `port <P>, just assigned by the OS, is in use`: needs a process to bind P between
      the pick and the probe.
   2. `did not start its own Apalache server on localhost:<P>`, each of its five
      conditions: needs Quint to meet a server on P, or Quint or Apalache to print
      otherwise.
   3. `port <P> is still in use 10 s after <label>`: needs a server to linger past the
      wait.
   4. `could not tell whether port <P> is free`, from the probe before a run and from
      the wait after it: needs a loopback connection to time out or fail with an
      error number the script does not list.
   5. `could not pick a free port`, and its form for an assigned 8822: needs a bind to
      port 0 to fail, to print something other than a port, or to return 8822.
   6. `built <k> property arguments for <p> properties`: needs a bug in the script's
      own `set --`; the helper admits only names matching `[A-Za-z_][A-Za-z0-9_]*`, so
      no model reaches it.
   7. `<inst>: Apalache checked <found> state invariants, not <k>`: needs the script's
      own call to drop or add an argument after the `$#` check, or Apalache to print
      otherwise; checkpoint 2 also reads the canary and pass calls, to see that they
      pass `"$@"` unchanged.

   Further failing branches have no row and were read, not run through the recipe
   (checkpoint 2):

   - `made <r> runs, not the <e> that <counts> need`: needs a bug in the script's own
     loops.
   - The `EXIT` trap's `stopped with status <n> before saying why` and
     `cannot remove the temporary directory <d>`: need a command `set -e` ends, or an
     OS failure. Smoked in isolation under dash and bash 3.2
     (`ai_tmp/qm03/triage2/onexit/`).
   - `cannot remove the temporary directory <d>` on the green path, after the
     `not mutation-tested:` line and before the last: a branch of its own, apart from
     the trap's, that needs an OS failure.
   - `cannot remove <tmp>/marks.lines`, `cannot read the clock`, and a `grep`, `sed`,
     `wc` or `cmp` that cannot read a file the script wrote itself: each needs an OS
     failure.
   - The NUL check's `cannot read <dir>/verify.txt`, when `tr` cannot read a
     `verify.txt` that exists (a copy's `chmod 000` would reach it; the `sed` after it
     gave the same line before the check), and its `cmp could not compare`, which
     needs an OS failure; and the same pair of the patch NUL check (checkpoint 3),
     `cannot read <patch>` and `cmp could not compare <patch> with its copy`.
   - `localhost resolves to <addresses>, not a loopback address`, the probe's and the
     wait's 10 s deadline, and a free result read after it: run in
     `ai_tmp/qm03/triage2/port-tests/` with a patched resolver, `connect` and clock,
     not through the recipe.
   - A missing `verify.txt`; a model that is not a regular file; a header naming an
     instance the model lacks; a header key given twice; `--numstat` naming another
     path; a patch that changes nothing; and the generic error arms of the pass and of
     a witness run. Step 5's dev runs (`ai_tmp/qm03/build.md`, "Dev runs") exercised a
     duplicate bound, a bound of 0, an unknown bound kind, an unknown header key and a
     mutant naming `Canary`; they are aids, not rows.

   Checkpoint 2 reads all of these branches in the script instead, and Open points
   says so. Last, run `just fix` and
   `just lint` once more, show `cmp` exits 0 for each patch against its saved copy, and
   show that `git status --short` lists only this ticket's files.
7. **Offline, clean and timed.** Run `just verify-quint` under a denial that blocks
   the external network and allows loopback on every port (claim H): on macOS a
   `sandbox-exec` profile, on Linux `unshare -rn` with `lo` up. Inside the same denial
   show one loopback connection succeed and §11's two `curl` commands fail, and quote
   all three exit statuses beside the recipe's last line. A sandbox that fails to launch
   is not evidence. For claim J, the positive control comes first, with a marker of its
   own. Create a file under `.quint/` and keep its times in a second file with
   `touch -r`; create `ai_tmp/qm03/marker`; wait a second; rewrite the file under
   `.quint/` and put its modification time back with `touch -r`. Show that the command
   below lists it, and that the same command with `-newer` does not; then remove the
   file. `-cnewer` reads the time the inode last changed, which a write moves and no
   `touch` can put back; `-newer` would miss a file rewritten that way. It is not in
   POSIX; GNU's and macOS's `find` both have it, and a `find` without it is a
   **stop**. The control changes `.quint/`'s own time, so the real probe starts
   afresh: create the marker again, wait a second, run the recipe, and quote this,
   which must print nothing:

   ```sh
   find . -cnewer ai_tmp/qm03/marker ! -path . \
     ! -path './.git' ! -path './.git/*' \
     ! -path './ai_tmp' ! -path './ai_tmp/*' \
     ! -path './_apalache-out' ! -path './_apalache-out/*'
   ```

   `find` reads ignored directories, which `git status --short --ignored` shows as one
   line each. A path it prints is something the recipe wrote in the worktree, so claim
   J's answer differs: record it and **stop**. The command leaves out `.` itself, so an
   entry removed from the root, an ignored `.DS_Store` for one, shows nowhere: the file
   is gone, and the directory that changed is the one left out. So compare the root's
   listing as well. Every comparison here saves each side through its own command,
   with its exit status quoted, and then compares the two files with `diff`, never
   `<command> | diff … -`: in a pipe the shell reports `diff`'s status alone, so a
   command that fails and prints nothing would compare equal to an empty baseline.
   Before the run, when the marker is created again, save the listing with
   `/bin/ls -A >| ai_tmp/qm03/root.before`, and Git's view with
   `git status --porcelain --untracked-files=all >| ai_tmp/qm03/status.before`.
   `/bin/ls` is named by its path, so no alias or function of an interactive shell
   stands in for it. To compare the root, save `/bin/ls -A >| ai_tmp/qm03/root.now`,
   pass each listing through `sed '/^_apalache-out$/d'` (`root.before` into
   `ai_tmp/qm03/root.before.f`, `root.now` into `ai_tmp/qm03/root.now.f`), and run
   `diff ai_tmp/qm03/root.before.f ai_tmp/qm03/root.now.f`. `_apalache-out/` is dropped
   on both sides because the recipe may create it, which claim J allows, so a fresh
   worktree, where the run creates it, compares the same as one where it already
   exists. Then its positive control, still before the run: the comparison exits 1
   while a scratch file sits in the root, and 0 once the file is removed. After the
   run the same comparison must exit 0 again. A difference is claim J's answer too:
   record it and **stop**. Then compare `git status --porcelain --untracked-files=all`
   with its copy from before the run, each side saved to a file by its own command and
   the files compared with `diff`, never through a pipe; `just check-clean` runs after
   step 12's commit. Its positive control rides on the root listing's: while the
   scratch file sits in the root, the status comparison exits 1, and 0 once it is
   removed. Run the recipe three times and quote
   each total and the per-run seconds: this is the local half of claim 12.
8. **Adversarial review** (checkpoint 2: conformance and breakage, per
   `tickets/CONVENTIONS.md` §14, over `scripts/verify-quint.sh`,
   `scripts/verify-quint-model.py`, `quint/verify.txt`, the two patches,
   `ai_tmp/qm03/make-controls.sh` and the output of steps 5 to 7). It runs before the CI
   job exists, because after that a wrong green blocks or admits every merge. Questions:
   - For each row of step 6, does the recipe fail for the stated reason, or for an
     earlier one that happens to print the same words?
   - Is there a failing branch of the script with no row?
   - Can a command in the script fail and the script go on: a pipeline, a command
     substitution, a `grep` whose miss is read as a pass, an unset variable in an
     `rm -rf`?
   - Would the script behave the same under dash on the runner as under bash 3.2 here?
   - Does the green output show, for each instance, the property list, the bound and
     the counts, so that a later ticket's hand-back can quote them?
   - Could the two mutants be caught for a reason other than the Allium's text they
     break?
9. **The CI job.** Add the `quint` job and put `quint` in `check`'s `needs`, in one
   commit. Run `just lint`, whose `actionlint` hook reads the workflow.
10. **Words.** Edit each page in Files touched, then run `just check-docs` and
    `just check-agents`. In `AGENTS.md` and `.agents/skills/spec-change/SKILL.md`, find
    the same-change rule QM02 wrote (shared rule 11's last sentence) and add the recipe
    to it: a change to the model, or to the Allium where it touches a modelled rule,
    invariant or guarantee, runs `just check-quint` and `just verify-quint`. Decision
    0021 says, at `cf1f3f3`:
    - under Decision, "No gate runs either command yet.";
    - under What would reopen this, "A gate that needs `quint verify`, which would
      reopen the question of Apalache's provenance only for a server the recipe did not
      start; the pinned Java it also needs is in place.";
    - under Consequences, "The guard cannot see which Apalache such a server runs".

    Amend it with a dated paragraph: `just verify-quint` now runs `verify`, CI's `quint`
    job runs the recipe and is among `check`'s `needs`, and no `just check` gate runs
    it. The reopening clause has happened. Say how the recipe answers it (point 4 as
    ruled), and what stays open: the connection is not tied to the spawned process; a
    server an interrupted run leaves is found by no later run; and two
    `just quint verify` runs by hand never run at once across worktrees. Extend
    decision 0022 with the recipe, the
    file of bounds, and this: a green run shows that no trace of up to the stated steps
    from `init`, at `pachinko_walk`'s domains, violates a named property; that each
    rule's witness is reached; and that each listed mutant is caught. It does not show
    safety beyond the bound or at other domains, liveness, that a property no mutant
    aims at would notice a wrong model, or anything about the Rust or the double.
11. **Adversarial review** (checkpoint 3: conformance and breakage, per
    `tickets/CONVENTIONS.md` §14, over `git diff "$base"...HEAD` plus the uncommitted
    changes, before the final commit). Questions:
    - Does `check` fail when `quint` fails, is cancelled or is skipped, and can a pull
      request merge while `quint` has not run?
    - Does the job run anything that is not a `Justfile` recipe, or install anything
      the three install recipes do not check?
    - Could Verification pass while the recipe verified nothing, or verified a
      directory other than `quint`?
    - Does `just check` stay offline and unchanged in length, and does `check-clean`
      pass after the recipe in CI?
    - Does every page in Files touched agree on what the recipe proves, what it needs
      installed and what stays open? Does a page outside the list still say that no
      gate runs `verify`?
    - Do the patches pass `just lint` and survive `just fix`?
12. **Commit, then stop for the push.** Commit the work. Run `git fetch origin`
    (network, authorised), merge or rebase onto the series base, rerun `just check`, and
    rerun Verification and quote it, headed by the full commit id. If the merge or
    rebase changed a file under Files touched, checkpoint 3 did not see that change:
    show its diff at the stop and ask whether it is reviewed before the push (the review
    deltas, "After the last checkpoint"). **Stop**: claim 12
    needs one CI run of the `quint` job, and that needs a push and either a dispatch of
    `ci.yml` on the branch or a draft pull request. Each is separately authorised
    (`tickets/CONVENTIONS.md` §11); ask for exactly the ones needed and wait.
13. **The CI measurement.** After the authorised run, record its URL, the commit it
    tested, the `quint` job's duration and each step's, and the recipe's own last line
    from the log. Settle claims D, G and I for the runner from the same log, each as
    far as its row says a green run goes: the per-run logs are removed with the
    temporary directory, so the job's log holds the recipe's lines and no raw output.
    If the
    `just verify-quint` step took more than 5 minutes, or the job failed for a reason
    the local runs did not show,
    **stop** and bring the figures to the maintainer (ruling 4); do not lower a bound.
    A fix is a new commit that checkpoint 3 did not see: show its diff and ask whether
    it is reviewed, as after a merge. Then a new Verification and a new run, whose push
    is authorised again.
14. **Hand back.** Set `status: done` here and in the README's index, write the
    hand-back notes, and commit the record. Then run `just check` once more, on the
    record's commit: the Verification quoted in the notes ran on the commit before, and
    the hook gate has not yet read the notes. Show its last line and an empty
    `git status --short` at the stop. If it fails, fix the notes, commit and run it
    again; never amend the work's commit. **Stop** before any further push, before
    marking a pull request ready and before a merge: each needs authorisation.

## Acceptance criteria

- `just verify-quint` exits 0 on the committed `quint/`, and its quoted output shows,
  for `pachinko_walk`: the bound from `quint/verify.txt`; the list of properties, which
  holds `FiredMatchesGuards`, `UnansweredStepChangesNothing`, the three `effect_`
  properties and QM02's six invariants; `Canary` violated; the pass; the three witnesses
  reached; both mutants caught, each by the property its header names, which the pass
  named; and the last line `verify-quint: quint: verified in`.
- Each of the forty-eight red controls of step 6 (twenty-eight in Verification's
  script, twenty in step 6 alone) makes the recipe exit 1 with the stated message,
  each quoted with its exit status. The late property is reported after the line
  `Canary violated`, and named on the FAILED line.
- Every `verify` the recipe ran used a port the OS had just assigned, passed as
  `--server-endpoint=localhost:<P>`, and logged Quint launching a server there and the
  spawned Apalache's start-up line for P, with the proxy variables unset by the recipe
  or by the script; the port was free before and after each,
  shown by the recipe's output; and the green run passed with a listener on 8822.
  Which process answered is not shown (point 4).
- `just verify-quint` passes with the external network denied and loopback allowed,
  with the loopback control passing and both `curl` controls failing.
- After a run, step 7's `find` prints nothing outside `_apalache-out/`, after its
  positive control; the root's listing is the same before and after, after its own
  control; `git status --porcelain --untracked-files=all` is the same before and after
  the run; and `just check-clean` passes after step 12's commit.
- Both patches are byte-identical after `just fix`, and `just lint` passes with them;
  before the `.pre-commit-fix.yaml` exclusion `just fix` rewrote a blank context line,
  as step 5 quotes.
- `.github/workflows/ci.yml` has the job `quint` with the three installs, the recipe,
  `check-clean` and `timeout-minutes: 20`, and `check`'s `needs` lists it, in one commit.
- The `quint` job passed in CI. The hand-back names the run's URL and the commit it
  tested, quotes the job's duration, each step's and the recipe's own total, shows the
  recipe's step at or under 5 minutes, and states the job's head-room against 20 minutes
  beside the three local totals.
- `pyproject.toml`'s recipe list and `quint/pachinko.qnt` are unchanged:
  `git diff "$base"...HEAD --stat` names neither.
- Decision 0021 carries the dated amendment and decision 0022 the recipe, the bounds
  and what a green run does and does not show. Every page in Files touched names the
  recipe, and `rg -n 'No gate runs' docs` finds no sentence that is no longer true.
- `AGENTS.md` and `.agents/skills/spec-change/SKILL.md` name `just verify-quint` in the
  same-change rule, and `just check-agents` passes.
- Each claim, 1 and 7 to 12 and A to M, has its outcome recorded with the output that
  settled it. A half its row says has no run is recorded as read and not run: claim
  8's server that the run did not start, and the deadlock half of claims 10 and 11 if
  claim F found that none is reported.
- The ruling on each of the thirteen design points is recorded, with every sentence it
  changed in the README and the later tickets.
- The three checkpoints are recorded as §14's Record asks, with the series' deltas.
- `just check` ends with `All checks passed and the worktree is unchanged.`, and
  `git status --short` prints nothing after the commit, and both hold again on the
  record's commit.

## Verification

Run from a file as one `sh` script, from the repository's root, with
`.pixi/envs/default/bin` first on `PATH` so that `python` is pixi's. `set -eu` stops it
at the first command that fails. `ai_tmp/qm03/make-controls.sh` is step 6's. `first` is
the first mutant of point 12 and `other` a property it leaves alone; change both if the
ruling changed the mutants. The three witness names and the count of two catches are
those of the base this ticket was written against; if step 2's count of `Rule`
differed, the lines the plan listed are replaced as ruled at step 4, and Departures
quotes each.

```sh
set -eu
git rev-parse HEAD
status=$(git status --short)
test -z "$status"
first=quint/mutants/qm03-claim-leaves-pocket-queued.patch
other=UniquePocketPosition
out=ai_tmp/qm03/verify
controls=$out/controls
mkdir -p "$out"
rm -rf "${controls:?}"
mkdir "$controls"

# Green, on the committed model, with a listener on 8822 that the recipe must not
# notice: it picks a free port of its own for every run and never touches 8822.
just check-quint
python -c 'import socket,time; s=socket.socket(); s.bind(("127.0.0.1",8822)); s.listen(); time.sleep(900)' &
listener=$!
trap 'kill "$listener" 2>/dev/null || true' EXIT
trap 'exit 1' INT TERM
sleep 2
python -c 'import socket; socket.create_connection(("127.0.0.1",8822),2).close()'
if just verify-quint >| "$out/green.log" 2>&1; then st=0; else st=$?; fi
echo "green: exit $st"
kill -0 "$listener"
python -c 'import socket; socket.create_connection(("127.0.0.1",8822),2).close()'
kill "$listener"
wait "$listener" || true
trap - EXIT INT TERM
test "$st" -eq 0
props='LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release'
run='\([0-9]+ s, port [0-9]+\)'
head -n 1 "$out/green.log" | grep -Fx 'verify-quint: quint: 1 instance, 12 properties, 3 witnesses, 2 mutants'
grep -Fx "verify-quint: pachinko_walk: max-steps 8; properties: $props" "$out/green.log"
grep -Ex "verify-quint: pachinko_walk: Canary violated $run" "$out/green.log"
grep -Ex "verify-quint: pachinko_walk: 12 properties hold for 8 steps $run" "$out/green.log"
for w in witness_PullClaimsFrontPocket witness_PullFindsNoPocket witness_ReleaseRequeuesPocket; do
    grep -Ex "verify-quint: pachinko_walk: $w reached $run" "$out/green.log"
done
grep -Ex "verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket $run" "$out/green.log"
grep -Ex "verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer $run" "$out/green.log"
test "$(grep -c ': caught by ' "$out/green.log")" -eq 2
test "$(grep -Ec ", port [0-9]+\)$" "$out/green.log")" -eq 7
if grep -F ', port 8822)' "$out/green.log"; then exit 1; else test "$?" -eq 1; fi
tail -n 1 "$out/green.log" | grep -Ex 'verify-quint: quint: verified in [0-9]+ s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs'

# Red. refuses <name> <text>: the recipe fails on the copy and says <text>.
refuses() {
    if just verify-quint "$controls/$1" >| "$controls/$1.log" 2>&1; then st=0; else st=$?; fi
    printf '%s: exit %s\n' "$1" "$st"
    test "$st" -eq 1
    grep '^verify-quint: FAILED:' "$controls/$1.log" >| "$controls/$1.failed"
    grep -F -- "$2" "$controls/$1.failed"
}
header() {
    printf '%s\n' '# mutant: a control, not a mutation of the queue' \
        '# instance: pachinko_walk' "# property: $1"
}
# appended <name> <line>: a copy of quint/ with a patch that appends <line> to the model.
appended() {
    cp -R quint "$controls/$1"
    cp quint/pachinko.qnt "$controls/$1.qnt"
    printf '%s\n' "$2" >> "$controls/$1.qnt"
    if diff -u quint/pachinko.qnt "$controls/$1.qnt" >| "$controls/$1.diff"; then exit 1; else test "$?" -eq 1; fi
    {
        header OneActiveLeasePerPocket
        printf '%s\n' '--- a/quint/pachinko.qnt' '+++ b/quint/pachinko.qnt'
        sed '1,2d' "$controls/$1.diff"
    } >| "$controls/$1/mutants/qm03-control.patch"
}

mkdir "$controls/empty"
refuses empty 'pachinko.qnt is missing'

cp -R quint "$controls/no-instance"
sed '/^module pachinko_walk/,$d' quint/pachinko.qnt >| "$controls/no-instance/pachinko.qnt"
refuses no-instance 'no instance module'

cp -R quint "$controls/second-file"
cp quint/pachinko.qnt "$controls/second-file/other.qnt"
refuses second-file 'other.qnt'

cp -R quint "$controls/hidden-file"
cp quint/pachinko.qnt "$controls/hidden-file/.extra.qnt"
refuses hidden-file '.extra.qnt is a second .qnt file'

cp -R quint "$controls/stray-module"
printf '%s\n' 'module qm03_stray { val one = 1 }' >> "$controls/stray-module/pachinko.qnt"
refuses stray-module 'qm03_stray'

cp -R quint "$controls/unlisted"
sed '/^pachinko_walk /d' quint/verify.txt >| "$controls/unlisted/verify.txt"
refuses unlisted 'is not in'

cp -R quint "$controls/stale-bound"
printf '%s\n' 'pachinko_none max-steps=10' >> "$controls/stale-bound/verify.txt"
refuses stale-bound 'which the model does not have'

cp -R quint "$controls/unterminated-bound"
printf '%s' 'pachinko_none max-steps=8' >> "$controls/unterminated-bound/verify.txt"
python -c 'import sys; sys.exit(open(sys.argv[1], "rb").read()[-1:] != b"8")' "$controls/unterminated-bound/verify.txt"
refuses unterminated-bound 'pachinko_none, which the model does not have'

cp -R quint "$controls/nul-bound"
{
    sed '/^pachinko_walk max-steps=8$/d' quint/verify.txt
    printf 'pachinko_walk max-steps=8\000\n\000pachinko_none max-steps=8\n'
} >| "$controls/nul-bound/verify.txt"
python -c 'import sys; sys.exit(open(sys.argv[1], "rb").read().count(b"\0") != 2)' "$controls/nul-bound/verify.txt"
refuses nul-bound 'verify.txt holds a NUL byte, which no row may hold'

cp -R quint "$controls/no-apply"
{
    header OneActiveLeasePerPocket
    printf '%s\n' '--- a/quint/pachinko.qnt' '+++ b/quint/pachinko.qnt' '@@ -1 +1 @@' \
        '-this line is not in the model' '+nor is this one'
} >| "$controls/no-apply/mutants/qm03-control.patch"
refuses no-apply 'does not apply'

appended ill-typed 'module qm03_control { val broken: int = "not an int" }'
refuses ill-typed 'does not typecheck'

appended survivor '// a comment changes nothing a property can see'
refuses survivor 'survives'

cp -R quint "$controls/wrong-property"
test -f "$first"
grep '^# property: ' "$first"
if grep -Fx "# property: $other" "$first"; then exit 1; else test "$?" -eq 1; fi
sed "s/^# property: .*/# property: $other/" "$first" >| "$controls/wrong-property/mutants/$(basename "$first")"
refuses wrong-property 'survives'

cp -R quint "$controls/no-mutants"
test -d "$controls/no-mutants/mutants"
rm -r "${controls:?}/no-mutants/mutants"
refuses no-mutants 'no mutant in'
cp -R quint "$controls/mutants-empty"
rm "$controls/mutants-empty/mutants/qm03-claim-leaves-pocket-queued.patch" \
  "$controls/mutants-empty/mutants/qm03-claim-ignores-held-lease.patch"
test -d "$controls/mutants-empty/mutants"
/bin/ls -A "$controls/mutants-empty/mutants" >| "$controls/mutants-empty.ls"
test ! -s "$controls/mutants-empty.ls"
refuses mutants-empty 'no mutant in'

sh ai_tmp/qm03/make-controls.sh "$controls"
refuses canary-true 'Canary was not violated'
refuses new-property 'violated on the unchanged model'
grep -F 'ScratchFalse' "$controls/new-property.failed"
refuses late-property 'violated on the unchanged model'
grep -F 'ScratchLate' "$controls/late-property.failed"
awk '/^verify-quint: pachinko_walk: Canary violated \(/ { c = NR } /^verify-quint: FAILED:/ && !f { f = NR } END { exit !(c && f && c < f) }' "$controls/late-property.log"
refuses instance-property 'in an instance'
grep -F 'ScratchInstance' "$controls/instance-property.failed"
refuses no-witness 'has no witness'
refuses stray-witness 'names no rule'
refuses witness-true 'witness_ReleaseRequeuesPocket is not fired.contains(ReleaseRequeuesPocket)'
refuses witness-other-rule 'witness_PullFindsNoPocket is not fired.contains(PullFindsNoPocket)'
refuses unreachable 'witness_PullFindsNoPocket was not reached within 2 steps'
refuses drifted 'does not apply'
grep -F 'qm03-claim-leaves-pocket-queued' "$controls/drifted.failed"
refuses edits-property 'changes the property it names'
refuses instance-replaced 'changes the instance pachinko_walk'
refuses deadlock 'not a counterexample to OneActiveLeasePerPocket'
grep -F 'reached a deadlock' "$controls/deadlock.failed"

just check-docs
just check-agents
just check
status=$(git status --short)
test -z "$status"
```

The first `test -z "$status"` shows the tree is clean before anything runs, so the
green run reads the commit `git rev-parse HEAD` names. The green run, made with a
listener on 8822, is both the green test and ruling 9's
control that 8822 does not disturb the recipe; every `refuses` line is a red test, and
prints its exit status. `just check-quint` runs before the listener starts, so its
failure cannot leave the listener holding 8822. The `EXIT` trap, set as soon as the
listener's pid is known, kills it when any later line stops the script under `set -eu`,
and `INT` and `TERM` exit through it; both traps are cleared once the listener is
reaped. The connection before the run shows 8822 busy; `kill -0` and the second
connection after it show the listener lived through the whole run, so the control is
not vacuous. The count of seven run lines ending `, port <P>)` is the positive control
for the silent `grep` for `port 8822)` after it. In the mutants-empty control, `test -d`
and the empty listing show the directory exists and is empty, so the control is not the
no-mutants case again; the listing goes to a file through a checked command, not
through `$(…)`, so a failed `ls` stops the script instead of passing as empty. In the
unterminated-bound control a `python` read shows that the file's last byte is `8`,
not a newline, and in the nul-bound control it counts the two NUL bytes, so neither
copy is a well-formed `verify.txt` again; each is one command, not a pipeline, so a
failed read exits non-zero and stops the script. A
control that fails to build is not a pass: if a
`sed` matches nothing, the copy is still a good model, the recipe passes on it, and
`refuses` exits 1. `refuses` looks for its text on the recipe's own
`verify-quint: FAILED:` line, not anywhere in the log, so it is positive evidence of the
reason, not only of the failure, and a name that an earlier diagnostic happens to echo
does not satisfy it. `grep '^# property: '` is the positive control for the `sed` that
follows it, and for the line between them, which stops the script if the patch already
names `other`. In the late-property control the `awk` exits 0 only if the line
`Canary violated` comes before the first `verify-quint: FAILED:` line, so the canary
run had passed and it was the pass that reported `ScratchLate`; an unreadable log
exits 2. The last `test -z "$status"`
is the last probe that passes by printing nothing, each other one is explained where it stands; `just check` before it ends with its own
line. The `|| true` after `wait` covers only the killed listener, and no claim rests on
it.

Step 6 holds the twenty controls this script leaves out, the `just fix` and
`just lint` evidence for the patches, and step 7 the network denial and the timings.
Step 13's CI run is quoted beside this script's output, not inside it.

## Hand-back notes

### Base and branch

- The series base is `quint-spec`, and `base` is `dc4ad8e7af3341d1991792c607b7bef404695eac`, the base the
  maintainer's rulings name. Nothing was merged or rebased: the work is one commit
  on `base`. Step 12's closing `git fetch origin` ran before the push and printed
  nothing; no log of it was kept. After it `origin/quint-spec` was still `base` and
  `git rev-list --count HEAD..origin/quint-spec` printed 0, so there was nothing to
  merge. The same two reads, from the local refs, were made again while these notes
  were written (below). CI checked out `25060c4d0c90a21a8f3e6341918a0b7c9ce6dfb2`, "Merge 055d8706b29d5d62214eb9d82546f6a384781969 into dc4ad8e7af3341d1991792c607b7bef404695eac", so the
  pull request's base was still `base` when the `quint` job ran (Time budget).
- The worktree is on `ticket/QM03-verify-recipe-and-ci`. By ruling 8 the local name
  stays and the push went to `ticket/qm03-verify-recipe-and-ci`.
- The work is one commit, `055d8706b29d5d62214eb9d82546f6a384781969`, "Add just verify-quint and the required quint CI
  job (QM03)": 33 files changed, 2632 insertions and 331 deletions against `base`.
- The maintainer authorised the push and a draft pull request at step 12's **Stop**.
  The draft is `https://github.com/BiscuitBin/pachinko/pull/60`, into `quint-spec`.
- Every local run was on Darwin arm64. The CI run was on GitHub's `ubuntu-26.04`
  image, Ubuntu 26.04.1 LTS, x64 (the job log's "Set up job" lines).
- In the outputs quoted in these notes the worktree's absolute path is written
  `<worktree>`; inside a path that climbs with `../` it stands for the same path less
  its leading slash. Spaces at the end of a quoted line are dropped, because
  `just fix` trims them in this file. No other character of a quote is changed. A
  quote cut from a longer file marks each gap with `...`; a quote that is a whole file says so.

The reads made while these notes were written (`ai_tmp/qm03/handback-reads.out`,
whole; its script is `ai_tmp/qm03/handback-reads.sh`). Each command's own status
follows it; for `grep -c`, 1 means no line matched:

```text
commit 055d8706b29d5d62214eb9d82546f6a384781969 (uncommitted: the record's two files)
$ git rev-parse origin/quint-spec
dc4ad8e7af3341d1991792c607b7bef404695eac
exit 0
$ git rev-list --count HEAD..origin/quint-spec
0
exit 0
$ git log -1 --format=%H%n%s 055d8706b29d5d62214eb9d82546f6a384781969
055d8706b29d5d62214eb9d82546f6a384781969
Add just verify-quint and the required quint CI job (QM03)
exit 0
$ git diff --shortstat dc4ad8e7af3341d1991792c607b7bef404695eac 055d8706b29d5d62214eb9d82546f6a384781969
 33 files changed, 2632 insertions(+), 331 deletions(-)
exit 0
$ uname -sm
Darwin arm64
exit 0
$ grep -c '' ai_tmp/qm03/ci-quint.log
1023
exit 0
$ grep -F -c '^[[' ai_tmp/qm03/ci-quint.log
225
exit 0
$ grep -F -c '^[[36;1mjust verify-quint^[[0m' ai_tmp/qm03/ci-quint.log
1
exit 0
$ grep -c 'verify-quint: ' ai_tmp/qm03/ci-quint.log
11
exit 0
$ grep 'verify-quint: ' ai_tmp/qm03/ci-quint.log | grep -F -c '^['
0
exit 1
$ grep -c FAILED ai_tmp/qm03/ci-quint.log
0
exit 1
$ grep -c '❌' ai_tmp/qm03/probes/F-never-enabled-3.log ai_tmp/qm03/probes/F-stops-all-paths-6.log
ai_tmp/qm03/probes/F-never-enabled-3.log:0
ai_tmp/qm03/probes/F-stops-all-paths-6.log:0
exit 1
$ grep -F -c '  ❌ ' ai_tmp/qm03/probes/1-canary-10.log ai_tmp/qm03/probes/11-mutant-queued-10.log
ai_tmp/qm03/probes/1-canary-10.log:1
ai_tmp/qm03/probes/11-mutant-queued-10.log:1
exit 0
```

### Baseline

At `base`, `dc4ad8e7af3341d1991792c607b7bef404695eac`, on the untouched worktree, before any tracked file changed.
`just initialize`, which step 1 authorises, ran first (`ai_tmp/qm03/initialize.log`,
cut). Its log holds no exit line; it ends with the recipe's own last two lines, which
it prints only on success:

```text
sh scripts/initialize.sh
✔ The default environment has been installed.
rustup toolchain install
...
✔ The default environment has been installed.
Secondary worktree: skipping install-hooks.
Run just install-hooks once from the primary checkout.

Ready. Next: just check.
Nothing has been formatted, staged, committed, tagged, or pushed.
```

`just check` then ran (`ai_tmp/qm03/baseline-check.log`, cut). Its log holds no
commit line and no exit line. Nothing was committed on the branch before the work
commit, whose parent is `base`, so `HEAD` was `base` for every run before it. The
evidence of the pass is the runner's own last line, which it prints only when every
recipe passed:

```text
bg-project-check run
...
==> just check-clean
bg-project-check clean "$1"
The worktree matches the check baseline.

All checks passed and the worktree is unchanged.
```

Step 1's facts, whole: `ai_tmp/qm03/baseline-facts.txt`, which carries no commit
line, then `ai_tmp/qm03/baseline-facts2.txt`, which opens with `base`.
`quint/pachinko.qnt` is QM02's model, decision 0022 carries `canonical_for`, and the
`quint` recipe's `env` already unsets the proxy variables, so no `verify` here needed
an `env -u` before `just`:

```text
$ ls quint/pachinko.qnt
quint/pachinko.qnt
exit 0
$ rg -l canonical_for
docs/decisions/0022-quint-model-of-the-queue.md
exit 0
$ just check-quint
sh scripts/install-quint-evaluator.sh --check -- "$@"
env -u APALACHE_JAR -u NODE_OPTIONS -u grpc_proxy -u http_proxy -u https_proxy -u GRPC_PROXY -u HTTP_PROXY -u HTTPS_PROXY -u BASH_ENV -u CDPATH -u JVM_ARGS -u JVM_GC_ARGS -u JAVA_TOOL_OPTIONS -u JDK_JAVA_OPTIONS -u _JAVA_OPTIONS TMPDIR="${TMPDIR:-/tmp}" PATH='<worktree>/.pixi/envs/default/lib/jvm/bin':"$PATH" tools/quint/node_modules/@informalsystems/quint/dist/src/cli.js "$@"
check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0
exit 0
$ just --list | grep install-quint-evaluator
    install-quint-evaluator            # the evaluator's directory is refused, not replaced (decision 0021).
$ just --show quint
# recipes; the upper-case forms go too, although that client reads none of them.
quint *args:
    sh scripts/install-apalache.sh --check -- "$@"
    sh scripts/install-quint-evaluator.sh --check -- "$@"
    env -u APALACHE_JAR -u NODE_OPTIONS -u grpc_proxy -u http_proxy -u https_proxy -u GRPC_PROXY -u HTTP_PROXY -u HTTPS_PROXY -u BASH_ENV -u CDPATH -u JVM_ARGS -u JVM_GC_ARGS -u JAVA_TOOL_OPTIONS -u JDK_JAVA_OPTIONS -u _JAVA_OPTIONS TMPDIR="${TMPDIR:-/tmp}" PATH={{ quote(justfile_directory() / ".pixi" / "envs" / "default" / "lib" / "jvm" / "bin") }}:"$PATH" tools/quint/node_modules/@informalsystems/quint/dist/src/cli.js "$@"
$ evaluator/apalache checks
usage: install-apalache.sh [--check -- <quint arguments>]
exit 0
```

```text
commit dc4ad8e7af3341d1991792c607b7bef404695eac (untouched)
$ just check-quint
exit 0
check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0
$ just quint verify --help (guard for verify)
exit 0
```

### Claims

Step 2's probes ran at `base`, `dc4ad8e7af3341d1991792c607b7bef404695eac`, with untracked scratch only, each through
`just quint` with `FORCE_COLOR=0`, one at a time and in the foreground (the passes at 8
and 10 aside: the harness moved that one call to the background at its 600 s limit,
and nothing else ran until its `.meta` recorded `exit=0`). Their raw files are under
`ai_tmp/qm03/probes/`, summarised in `ai_tmp/qm03/probes.md`. Each `<label>.meta`
holds the port probe before the run, the command after `cmd:`, the run's own exit
status as `exit=<n> seconds=<wall>`, and the port wait after it. The blocks below take
each `.meta`'s command and `exit=` line and the key lines of its `.log`, in order,
with `...` for each gap. The `== <label>.meta` and `== <label>.log` lines that
separate them are added here; no other line is changed. The port probe and its positive
control, and the 41 `.meta` files' before and after lines
(`ai_tmp/qm03/probes/D-and-port-scan.log`, whole):

```text
ESC scan over all logs:
60 D-color1-witness-1.log
meta: before-probe FREE count / total
      41
      41
meta: after-wait lines
   6 port free after 0s
  35 port free after 1s
```

So every probe found 8822 free before its run and free again within 1 s after it.
The probe's positive control, a listener on 8822, made it answer `BUSY` and exit 1
(`ai_tmp/qm03/probes/port-control.log`, quoted in `probes.md`).

**Claim 1: as claimed.** A pass, an unreached witness and a no-property run start no
Rust evaluator; a violation starts it once, and a reached witness two to four times.
The count is the CLI's own debug line `Starting Rust evaluator with command:
evaluate-at-state-from-stdin` at `--verbosity=4`, per log
(`ai_tmp/qm03/probes/1-8-lines-table.log`, whole; `launch`, `started` and `connect`
count claim 8's lines):

```text
1-canary-10 rust=1 launch=1 started=1 connect=0
10-syntax-3 rust=0 launch=0 started=0 connect=0
10-typeerr-3 rust=0 launch=0 started=0 connect=0
11-mutant-queued-10 rust=1 launch=1 started=1 connect=0
7-allfalse-control-3 rust=1 launch=1 started=1 connect=0
7-allfalse-noflag-3 rust=0 launch=1 started=1 connect=0
7-allfalse-noinvariant-3 rust=0 launch=1 started=1 connect=0
9-search-observations-3 rust=0 launch=1 started=1 connect=1
9-two-observations-3 rust=2 launch=1 started=1 connect=0
9-unreached-3 rust=0 launch=1 started=1 connect=0
A-file-last-3 rust=0 launch=0 started=0 connect=0
B-canaryinv-control-3 rust=1 launch=1 started=1 connect=0
B-canaryinv-witness-3 rust=2 launch=1 started=1 connect=0
D-color1-witness-1 rust=2 launch=1 started=1 connect=0
F-never-enabled-3 rust=1 launch=1 started=1 connect=0
F-stops-6 rust=0 launch=1 started=1 connect=0
F-stops-all-paths-6 rust=1 launch=1 started=1 connect=0
F-stops-noinvariant-6 rust=0 launch=1 started=1 connect=0
invalid-pass-6-unsplit-list rust=0 launch=0 started=0 connect=0
L-witness_PullClaimsFrontPocket-1 rust=2 launch=1 started=1 connect=0
L-witness_PullClaimsFrontPocket-10 rust=2 launch=1 started=1 connect=0
L-witness_PullClaimsFrontPocket-12 rust=2 launch=1 started=1 connect=0
L-witness_PullClaimsFrontPocket-6 rust=2 launch=1 started=1 connect=0
L-witness_PullClaimsFrontPocket-8 rust=2 launch=1 started=1 connect=0
L-witness_PullFindsNoPocket-1 rust=0 launch=1 started=1 connect=0
L-witness_PullFindsNoPocket-10 rust=4 launch=1 started=1 connect=0
L-witness_PullFindsNoPocket-12 rust=4 launch=1 started=1 connect=0
L-witness_PullFindsNoPocket-2 rust=0 launch=1 started=1 connect=0
L-witness_PullFindsNoPocket-3 rust=4 launch=1 started=1 connect=0
L-witness_PullFindsNoPocket-6 rust=4 launch=1 started=1 connect=0
L-witness_PullFindsNoPocket-8 rust=4 launch=1 started=1 connect=0
L-witness_ReleaseRequeuesPocket-1 rust=0 launch=1 started=1 connect=0
L-witness_ReleaseRequeuesPocket-10 rust=3 launch=1 started=1 connect=0
L-witness_ReleaseRequeuesPocket-12 rust=3 launch=1 started=1 connect=0
L-witness_ReleaseRequeuesPocket-2 rust=3 launch=1 started=1 connect=0
L-witness_ReleaseRequeuesPocket-6 rust=3 launch=1 started=1 connect=0
L-witness_ReleaseRequeuesPocket-8 rust=3 launch=1 started=1 connect=0
pass-10 rust=0 launch=1 started=1 connect=0
pass-6 rust=0 launch=1 started=1 connect=0
pass-8 rust=0 launch=1 started=1 connect=0
```

Step 7's half: under the macOS network denial the whole recipe, whose canary, three
witnesses and two mutants each need the evaluator, exited 0 (claim H).

**Claim 7: as claimed.** On a copy whose twelve properties are each redefined as
`false`, a `verify` with no property flag and one with `--no-invariant` both pass
having checked nothing; the same copy with one property named is violated:

```text
== 7-allfalse-noflag-3.meta
cmd: FORCE_COLOR=0 just quint verify ai_tmp/qm03/probes/copies/allfalse/pachinko.qnt --main=pachinko_walk --init=init --step=step --max-steps=3 --verbosity=4
exit=0 seconds=5
== 7-allfalse-noflag-3.log
...
No running Apalache server found, launching...
...
Launching Apalache server on localhost:8822
...
Started Apalache server on pid=66981
...
  > No invariant given. Only deadlocks will be checked            I@18:08:31.636
...
The outcome is: NoError                                           I@18:08:32.615
[ok] No violation found (4198ms).
You may increase --max-steps.
...

== 7-allfalse-noinvariant-3.meta
cmd: FORCE_COLOR=0 just quint verify ai_tmp/qm03/probes/copies/allfalse/pachinko.qnt --main=pachinko_walk --init=init --step=step --max-steps=3 --verbosity=4 --no-invariant
exit=0 seconds=5
== 7-allfalse-noinvariant-3.log
...
No running Apalache server found, launching...
...
Launching Apalache server on localhost:8822
...
Started Apalache server on pid=67110
...
  > No invariant given. Only deadlocks will be checked            I@18:08:37.892
...
The outcome is: NoError                                           I@18:08:38.900
[ok] No violation found (4226ms).
You may increase --max-steps.
...

== 7-allfalse-control-3.meta
cmd: FORCE_COLOR=0 just quint verify ai_tmp/qm03/probes/copies/allfalse/pachinko.qnt --main=pachinko_walk --init=init --step=step --max-steps=3 --verbosity=4 --invariants LeasedHasOneActiveLease
exit=1 seconds=4
== 7-allfalse-control-3.log
...
No running Apalache server found, launching...
...
Launching Apalache server on localhost:8822
...
Started Apalache server on pid=67225
...
The outcome is: Error                                             I@18:08:44.839
...
[violation] Found an issue (3833ms).
...
  ❌ LeasedHasOneActiveLease
error: found a counterexample
...
error: recipe `quint` failed on line 555 with exit code 1
```

The recipe's guard against this is the canary, violated through the same instance
before the pass is read (Verification's `canary-true` control).

**Claim 8: as claimed for the half that was run; the other half read and not run.**
With 8822 free, every `verify` that reached Apalache logged the launching and started
lines once and no connecting line (the table under claim 1: `connect=0` on every row
but `9-search-observations-3`, the run claim 9 reads by point 4's other rule). The
lines, from `ai_tmp/qm03/probes/pass-6.log`, cut:

```text
...
No running Apalache server found, launching...
Using existing Apalache distribution in .quint/apalache-dist-0.62.4/apalache/bin/apalache-mc
Launching Apalache server on localhost:8822
Spawning: .quint/apalache-dist-0.62.4/apalache/bin/apalache-mc
Started Apalache server on pid=27737
...
```

The connecting line was matched in the source only, because shared rule 10 forbids a
run against a server the run did not start (`ai_tmp/qm03/probes/8-apalache-source.log`,
`apalache.js`, cut):

```js
...
async function connect(serverEndpoint, apalacheVersion, verbosityLevel) {
    // Try to connect to Shai, and try to ping it
    const connectionResult = await tryConnect(serverEndpoint);
    // We managed to connect, simply return this connection
    if (connectionResult.isRight()) {
        (0, verbosity_1.debugLog)(verbosityLevel, 'Connecting with existing Apalache server');
        return connectionResult;
    }
    // Connection or pinging failed, download Apalache
    (0, verbosity_1.debugLog)(verbosityLevel, 'No running Apalache server found, launching...');
...
        (0, verbosity_1.debugLog)(verbosityLevel, `Launching Apalache server on ${serverEndpoint.hostname}:${serverEndpoint.port}`);
...
        if (apalache.pid) {
            // Apalache launched successfully
            (0, verbosity_1.debugLog)(verbosityLevel, `Started Apalache server on pid=${apalache.pid}`);
...
```

The recipe never uses 8822, so its runs say nothing of this claim. The green control
ran the whole recipe with a listener on 127.0.0.1:8822 and passed (Verification, the
control suite's `green` row and its notes).

**Claim 9: as claimed.** A reached witness exits 0 with `[observed]`; an unreachable
one exits 1 with `[not observed]` and `error: Observation not reached`; two
`--observation` flags pass when one is reached; and `--search-observations` on a copy
that declares the unreachable witness with the `observation` qualifier only warns and
exits 0. That last run connects twice, launching first and connecting after, which is
point 4's rule for such a run:

```text
== L-witness_PullClaimsFrontPocket-1.meta
cmd: FORCE_COLOR=0 just quint verify quint/pachinko.qnt --main=pachinko_walk --init=init --step=step --max-steps=1 --verbosity=4 --no-invariant --observation=witness_PullClaimsFrontPocket
exit=0 seconds=5
== L-witness_PullClaimsFrontPocket-1.log
...
No running Apalache server found, launching...
...
Launching Apalache server on localhost:8822
...
Started Apalache server on pid=60935
...
The outcome is: Error                                             I@18:05:42.403
...
[observed] Observed witness_PullClaimsFrontPocket, which stopped the run (4365ms).
...

== 9-unreached-3.meta
cmd: FORCE_COLOR=0 just quint verify ai_tmp/qm03/probes/copies/unreach/pachinko.qnt --main=pachinko_walk --init=init --step=step --max-steps=3 --verbosity=4 --no-invariant --observation=witness_Unreachable
exit=1 seconds=5
== 9-unreached-3.log
...
No running Apalache server found, launching...
...
Launching Apalache server on localhost:8822
...
Started Apalache server on pid=68551
...
The outcome is: NoError                                           I@18:09:14.714
[not observed] No trace of up to 3 steps reached witness_Unreachable (4364ms).
You may increase --max-steps.
error: Observation not reached
...
error: recipe `quint` failed on line 555 with exit code 1

== 9-two-observations-3.meta
cmd: FORCE_COLOR=0 just quint verify ai_tmp/qm03/probes/copies/unreach/pachinko.qnt --main=pachinko_walk --init=init --step=step --max-steps=3 --verbosity=4 --no-invariant --observation=witness_Unreachable --observation=witness_PullClaimsFrontPocket
exit=0 seconds=5
== 9-two-observations-3.log
...
No running Apalache server found, launching...
...
Launching Apalache server on localhost:8822
...
Started Apalache server on pid=68846
...
The outcome is: Error                                             I@18:09:20.825
...
[observed] Observed witness_PullClaimsFrontPocket, which stopped the run (4025ms).
...

== 9-search-observations-3.meta
cmd: FORCE_COLOR=0 just quint verify ai_tmp/qm03/probes/copies/obsq/pachinko.qnt --main=pachinko_walk --init=init --step=step --max-steps=3 --verbosity=4 --no-invariant --search-observations
exit=0 seconds=7
== 9-search-observations-3.log
...
No running Apalache server found, launching...
...
Launching Apalache server on localhost:8822
...
Started Apalache server on pid=69213
...
  > No invariant given. Only deadlocks will be checked            I@18:09:26.227
...
The outcome is: NoError                                           I@18:09:27.288
[ok] No violation found (4368ms).
You may increase --max-steps.
...
[Apalache] Searching for observations: witness_Unreachable
Connecting with existing Apalache server
...
The outcome is: NoError                                           I@18:09:28.271
[warning] No trace of up to 3 steps reached witness_Unreachable.
Observations:
witness_Unreachable was not observed
...
```

**Claim 10: as claimed, both halves run.** A syntax error, a type error, a
counterexample and a deadlock each exit 1, and the deadlock prints `[violation]`.
Claim F found that Apalache reports a deadlock under Quint's configuration, so the
deadlock half had its run:

```text
== 10-syntax-3.meta
cmd: FORCE_COLOR=0 just quint verify ai_tmp/qm03/probes/copies/syntax/pachinko.qnt --main=pachinko_walk --init=init --step=step --max-steps=3 --verbosity=4 --invariants LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
exit=1 seconds=0
== 10-syntax-3.log
...
 Error [QNT000]: mismatched input '}' expecting {'{', 'val', 'pure', '[', 'def', 'action', 'run', 'temporal', 'nondet', 'all', 'any', 'if', '_', STRING, BOOL, INT, 'and', 'or', 'iff', 'implies', 'leadsTo', 'match', '-', '(', 'Set', 'List', 'import', 'export', 'from', 'as', 'invariant', 'observation', LOW_ID, CAP_ID}
...
error: parsing failed
error: recipe `quint` failed on line 555 with exit code 1

== 10-typeerr-3.meta
cmd: FORCE_COLOR=0 just quint verify ai_tmp/qm03/probes/copies/typeerr/pachinko.qnt --main=pachinko_walk --init=init --step=step --max-steps=3 --verbosity=4 --invariants LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
exit=1 seconds=1
== 10-typeerr-3.log
...
 Error [QNT000]: Couldn't unify sum and int
...
error: typechecking failed
error: recipe `quint` failed on line 555 with exit code 1

== 11-mutant-queued-10.meta
cmd: FORCE_COLOR=0 just quint verify ai_tmp/qm03/probes/copies/mut-queued/quint/pachinko.qnt --main=pachinko_walk --init=init --step=step --max-steps=10 --verbosity=4 --invariants OneActiveLeasePerPocket
exit=1 seconds=6
== 11-mutant-queued-10.log
...
No running Apalache server found, launching...
...
Launching Apalache server on localhost:8822
...
Started Apalache server on pid=66363
...
The outcome is: Error                                             I@18:08:26.268
...
[violation] Found an issue (4390ms).
...
  ❌ OneActiveLeasePerPocket
error: found a counterexample
...
error: recipe `quint` failed on line 555 with exit code 1

== F-never-enabled-3.meta
cmd: FORCE_COLOR=0 just quint verify ai_tmp/qm03/probes/copies/fnever/pachinko.qnt --main=pachinko_walk --init=init --step=stuck --max-steps=3 --verbosity=4 --invariants LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
exit=1 seconds=6
== F-never-enabled-3.log
...
No running Apalache server found, launching...
...
Launching Apalache server on localhost:8822
...
Started Apalache server on pid=70943
...
Found a deadlock.                                                 E@18:10:18.062
The outcome is: Deadlock                                          I@18:10:18.064
...
[violation] Found an issue (4477ms).
...
error: reached a deadlock
...
error: recipe `quint` failed on line 555 with exit code 1
```

**Claim 11: as claimed.** The cross-mark line of a caught mutant is two spaces, U+274C,
a space and the property's name; the canary's is the same with `Canary`
(`ai_tmp/qm03/probes/11-crossmark-od.log`, whole; `od` prints the three-byte mark as
`❌` and two `**`):

```text
== 11-mutant-queued-10
0000000           ❌  **  **       O   n   e   A   c   t   i   v   e   L
0000020    e   a   s   e   P   e   r   P   o   c   k   e   t  \n
0000036
== 1-canary-10
0000000           ❌  **  **       C   a   n   a   r   y  \n
0000015
                  ❌  **  **       O   n   e   A   c   t   i   v   e   L
           20  20  e2  9d  8c  20  4f  6e  65  41  63  74  69  76  65  4c
           e   a   s   e   P   e   r   P   o   c   k   e   t  \n
           65  61  73  65  50  65  72  50  6f  63  6b  65  74  0a
```

Neither deadlock run prints a cross-mark line, and each violation run prints exactly
one (the reads above: `grep -c '❌'` gives 0 and 0 with exit 1, and
`grep -F -c '  ❌ '` gives 1 and 1).

**Claim 12: as claimed.** The whole recipe took 137 s in CI against the step's limit
of 5 minutes and the job's 20, and 119 s to 131 s locally at the work commit. Time
budget has the figures.

**Claim A: as claimed.** With the file after `--invariants`, the list takes it and the
CLI finds no input file, before any server line:

```text
== A-file-last-3.meta
cmd: FORCE_COLOR=0 just quint verify --main=pachinko_walk --init=init --step=step --max-steps=3 --verbosity=4 --invariants LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release quint/pachinko.qnt
exit=1 seconds=0
== A-file-last-3.log
...
Not enough non-option arguments: got 0, need at least 1
error: recipe `quint` failed on line 555 with exit code 1
```

**Claim B: as claimed.** On a copy whose `Canary` is declared `invariant`, a run with
no property flag is violated by it, and `--no-invariant` with `--observation` leaves
the observation as the only thing checked:

```text
== B-canaryinv-control-3.meta
cmd: FORCE_COLOR=0 just quint verify ai_tmp/qm03/probes/copies/canaryinv/pachinko.qnt --main=pachinko_walk --init=init --step=step --max-steps=3 --verbosity=4
exit=1 seconds=5
== B-canaryinv-control-3.log
...
No running Apalache server found, launching...
...
Launching Apalache server on localhost:8822
...
Started Apalache server on pid=69955
...
The outcome is: Error                                             I@18:09:34.850
...
[violation] Found an issue (3946ms).
...
  ❌ Canary
error: found a counterexample
...
error: recipe `quint` failed on line 555 with exit code 1

== B-canaryinv-witness-3.meta
cmd: FORCE_COLOR=0 just quint verify ai_tmp/qm03/probes/copies/canaryinv/pachinko.qnt --main=pachinko_walk --init=init --step=step --max-steps=3 --verbosity=4 --no-invariant --observation=witness_PullClaimsFrontPocket
exit=0 seconds=5
== B-canaryinv-witness-3.log
...
No running Apalache server found, launching...
...
Launching Apalache server on localhost:8822
...
Started Apalache server on pid=70075
...
The outcome is: Error                                             I@18:09:40.897
...
[observed] Observed witness_PullClaimsFrontPocket, which stopped the run (4001ms).
...
```

**Claim C: as claimed.** `just quint parse --out` wrote JSON in which each declaration
carries `kind` and `name`, each `def` its `qualifier`, a sum type its variants, an
instance its `protoName`, and each variant appears again as a `def`
(`ai_tmp/qm03/probes/C-properties.log`, cut, then `C-details.log`'s variant and
instance lines, each cut at 200 characters as `C-details.log` holds them whole):

```text
sum type Step 3 ['Init', 'Pull', 'Release']
sum type PocketStatus 4 ['PocketQueued', 'PocketLeased', 'PocketIdle', 'PocketParked']
sum type Answer 3 ['NoAnswer', 'Batch', 'NoPocketAvailable']
sum type RecordStatus 2 ['RecordQueued', 'RecordHeld']
sum type LeaseStatus 3 ['LeaseActive', 'LeaseReleased', 'LeaseExpired']
sum type Rule 3 ['PullClaimsFrontPocket', 'PullFindsNoPocket', 'ReleaseRequeuesPocket']
upper-case top-level defs (not typedef):
  ActionsNameTheirLease_release    qualifier=val    exprkind=app    variant=False
  Batch                            qualifier=def    exprkind=lambda variant=True
  Canary                           qualifier=val    exprkind=app    variant=False
  FiredMatchesGuards               qualifier=val    exprkind=app    variant=False
  Init                             qualifier=val    exprkind=app    variant=True
...
```

```text
VARIANT DEF: {"id": 93, "kind": "def", "name": "PullClaimsFrontPocket", "qualifier": "val", "typeAnnotation": {"id": 89, "kind": "const", "name": "Rule"}, "expr": {"id": 92, "kind": "app", "opcode": "
PULL def expr kind: lambda
INSTANCE: {"id": 1472, "kind": "instance", "protoName": "pachinko", "overrides": [[{"id": 1470, "name": "consumerIds"}, {"id": 1465, "kind": "app", "opcode": "Set", "args": [{"id": 1462, "kind": "str"
```

No definition carries the `invariant` or `observation` qualifier, and the twelve
properties point 6's rule finds are QM02's (`probes.md`, "Claim C").

**Claim D: as claimed, locally and on the runner as far as its row goes.** Locally,
the positive control with `FORCE_COLOR=1` printed 60 lines holding the escape byte,
the `[observed]` line among them, and every log made with `FORCE_COLOR=0` held none
(the first block under Claims: only `60 D-color1-witness-1.log` is listed). On the
runner the per-run logs are removed with the temporary directory. The job's log, as
saved, writes the escape byte as `^[`: 225 of its 1023 lines hold that form, among
them the step header `^[[36;1mjust verify-quint^[[0m`, which is the positive control.
None of the eleven `verify-quint:` lines holds it, and the recipe printed its green
line, which it prints only after matching every line it reads whole (the reads under
Base and branch). Nothing wider is shown.

**Claim E: as claimed, with a qualifier.** `git apply` through `git -C` outside any
worktree skips the three header lines, applies only on exact context and exits 1
otherwise (`ai_tmp/qm03/probes/E-apply.log`, whole). Inside a worktree's subdirectory
the silent skip needs a git-format patch, one with a `diff --git` line: a plain
`diff -u` patch, as point 5 cuts it, is applied there instead
(`ai_tmp/qm03/probes/E-apply-gitfmt.log`, whole). The recipe applies in a directory
under `$TMPDIR`, outside any worktree, with Git's configuration neutralised:

```text
dir=/var/folders/x3/_1vnt8qn6t35q6gngl9fn3s00000gn/T//qm03-e.Ppumi2
--- case 1: good patch outside worktree
apply exit=0
/var/folders/x3/_1vnt8qn6t35q6gngl9fn3s00000gn/T//qm03-e.Ppumi2/good/quint/pachinko.qnt <worktree>/quint/pachinko.qnt differ: char 9571, line 213
cmp vs model exit=1
cmp vs intended mutant exit=0
--- case 2: changed context line outside worktree
error: patch failed: quint/pachinko.qnt:210
error: quint/pachinko.qnt: patch does not apply
apply exit=1
cmp vs model exit=0
--- case 3: good patch inside the worktree's ai_tmp
apply exit=0
<worktree>/ai_tmp/qm03/probes/copies/E-inside/quint/pachinko.qnt <worktree>/quint/pachinko.qnt differ: char 9571, line 213
cmp vs model exit=1
--- case 3b: same with --verbose
Checking patch ai_tmp/qm03/probes/copies/E-inside/quint/pachinko.qnt...
Applied patch ai_tmp/qm03/probes/copies/E-inside/quint/pachinko.qnt cleanly.
apply exit=0
<worktree>/ai_tmp/qm03/probes/copies/E-inside/quint/pachinko.qnt <worktree>/quint/pachinko.qnt differ: char 9571, line 213
cmp vs model exit=1
--- git status of worktree model
status exit=0
rm exit=0
ls: /var/folders/x3/_1vnt8qn6t35q6gngl9fn3s00000gn/T//qm03-e.Ppumi2: No such file or directory
```

```text
--- case 3e: git-format patch (diff --git line) inside worktree subdir
apply exit=0
cmp vs model exit=0
Skipped patch 'quint/pachinko.qnt'.
apply --verbose exit=0
cmp vs model exit=0
status exit=0
--- case 1b: git-format patch outside any worktree (/var/folders/x3/_1vnt8qn6t35q6gngl9fn3s00000gn/T//qm03-e.d9KsHM)
apply exit=0
cmp vs intended mutant exit=0
rm exit=0
```

**Claim F: the first half as claimed; the second half differs.** A `step` that is
never enabled is reported as a deadlock, exit 1, and so is a `step` that stops on
every path after the first step. A `step` that stops on one path, two leases granted,
reachable at depth 2, while other paths go on, passes with `[ok]`; the stuck state is
reached, as the observation run shows. So a pass reports a deadlock only when every
path is stuck. That general rule is inferred from these runs; Apalache's source was
not read. The witness half was not probed, as the row says. Ruling 3 rests freedom
from deadlock on reading `step`, recorded in decision 0022:

```text
== F-never-enabled-3.meta
cmd: FORCE_COLOR=0 just quint verify ai_tmp/qm03/probes/copies/fnever/pachinko.qnt --main=pachinko_walk --init=init --step=stuck --max-steps=3 --verbosity=4 --invariants LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
exit=1 seconds=6
== F-never-enabled-3.log
...
No running Apalache server found, launching...
...
Launching Apalache server on localhost:8822
...
Started Apalache server on pid=70943
...
Found a deadlock.                                                 E@18:10:18.062
The outcome is: Deadlock                                          I@18:10:18.064
...
[violation] Found an issue (4477ms).
...
error: reached a deadlock
...
error: recipe `quint` failed on line 555 with exit code 1

== F-stops-all-paths-6.meta
cmd: FORCE_COLOR=0 just quint verify ai_tmp/qm03/probes/copies/fstopsall/pachinko.qnt --main=pachinko_walk --init=init --step=step --max-steps=6 --verbosity=4 --invariants LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
exit=1 seconds=6
== F-stops-all-paths-6.log
...
No running Apalache server found, launching...
...
Launching Apalache server on localhost:8822
...
Started Apalache server on pid=73895
...
Found a deadlock.                                                 E@18:11:01.384
The outcome is: Deadlock                                          I@18:11:01.387
...
[violation] Found an issue (5247ms).
...
error: reached a deadlock
...
error: recipe `quint` failed on line 555 with exit code 1

== F-stops-6.meta
cmd: FORCE_COLOR=0 just quint verify ai_tmp/qm03/probes/copies/fstops/pachinko.qnt --main=pachinko_walk --init=init --step=step --max-steps=6 --verbosity=4 --invariants LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
exit=0 seconds=12
== F-stops-6.log
...
No running Apalache server found, launching...
...
Launching Apalache server on localhost:8822
...
Started Apalache server on pid=71223
...
The outcome is: NoError                                           I@18:10:31.777
[ok] No violation found (11635ms).
You may increase --max-steps.
...

== F-stops-noinvariant-6.meta
cmd: FORCE_COLOR=0 just quint verify ai_tmp/qm03/probes/copies/fstops/pachinko.qnt --main=pachinko_walk --init=init --step=step --max-steps=6 --verbosity=4 --no-invariant
exit=0 seconds=7
== F-stops-noinvariant-6.log
...
No running Apalache server found, launching...
...
Launching Apalache server on localhost:8822
...
Started Apalache server on pid=72200
...
  > No invariant given. Only deadlocks will be checked            I@18:10:37.335
...
The outcome is: NoError                                           I@18:10:39.526
[ok] No violation found (5573ms).
You may increase --max-steps.
...

== F-stops-reached-6.meta
cmd: FORCE_COLOR=0 just quint verify ai_tmp/qm03/probes/copies/fstopsobs/pachinko.qnt --main=pachinko_walk --init=init --step=step --max-steps=6 --verbosity=4 --no-invariant --observation=stuckReached
exit=0 seconds=5
== F-stops-reached-6.log
...
No running Apalache server found, launching...
...
Launching Apalache server on localhost:8822
...
Started Apalache server on pid=79127
...
The outcome is: Error                                             I@18:15:36.362
...
[observed] Observed stuckReached, which stopped the run (4304ms).
...
```

**Claim G: as claimed, from the first CI run.** The job ran `just verify-quint` on the
runner to its green line with no FAILED line (Time budget, the recipe's CI output; the
reads under Base and branch count 0 `FAILED` lines). The recipe makes its temporary
directory with `mktemp -d`, applies the mutants with `git`, runs its helper with
pixi's Python, and refuses an exported bash function through the `quint` recipe's
guard, so each was present or absent as needed. Nothing wider is shown: the runner's
environment was not listed.

**Claim H: as claimed on macOS; not run on Linux.** Inside
`sandbox-exec -f ai_tmp/qm03/offline/deny-net.sb`, a profile that denies every
outbound connection except to `localhost` on any port and to local sockets, the system
resolver's socket denied, a loopback connection succeeded, both `curl` controls failed, with 6 and 7,
and `just verify-quint` exited 0. This ran at the work commit, `055d8706b29d5d62214eb9d82546f6a384781969`, with only
this record's two files uncommitted, as the file's first line says
(`ai_tmp/qm03/rerun-055d870.out`, its first line and its "Claim H" part, lines 1 to
26). An earlier run at `dc4ad8e7af3341d1991792c607b7bef404695eac` with uncommitted changes, before checkpoint 3's fixes,
gave the same results and is superseded:

```text
commit 055d8706b29d5d62214eb9d82546f6a384781969, uncommitted:  M .scratch/quint-model/QM03-verify-recipe-and-ci.md  M .scratch/quint-model/README.md
### Claim H
== inside the denial, pid 6722
$ .pixi/envs/default/bin/python -I -B ai_tmp/qm03/offline/loopback.py
loopback: port 54144 received loopback-ok
exit 0
$ curl -fsS --max-time 10 https://static.rust-lang.org
curl: (6) Could not resolve host: static.rust-lang.org
exit 6
$ curl --noproxy '*' -fsS --max-time 10 https://1.1.1.1
curl: (7) Failed to connect to 1.1.1.1 port 443 after 1 ms: Couldn't connect to server
exit 7
$ just verify-quint
verify-quint: quint: 1 instance, 12 properties, 3 witnesses, 2 mutants
verify-quint: pachinko_walk: max-steps 8; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
verify-quint: pachinko_walk: Canary violated (6 s, port 54146)
verify-quint: pachinko_walk: 12 properties hold for 8 steps (89 s, port 54159)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (5 s, port 54238)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (5 s, port 54272)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (5 s, port 54299)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (5 s, port 54313)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (5 s, port 54325)
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
verify-quint: quint: verified in 131 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
exit 0
sandbox-exec exit 0
...
```

**Claim I: as claimed, locally and on the runner as far as its row goes.** Locally,
every probe's port was free within 1 s after its run (the first block under Claims),
and every run of the recipe waited for its own port: a wait that fails stops the
recipe with a FAILED line, and every green run listed here printed its green line. On
the runner the job's green run means every wait succeeded, for the ports 52333,
40825, 34759, 56183, 45383, 40761 and 33277, one per run (Time budget). The recipe
waits for the port, not the pid; that a process outlives its listener is not
shown either way.

**Claim J: as claimed.** The `-cnewer` positive control found a file rewritten with
its modification time put back, which `-newer` missed; after the run `find` printed
nothing; the root's listing and Git's porcelain status each differed with a scratch
file in the root and matched without it, and matched again after the run. This ran at
`055d8706b29d5d62214eb9d82546f6a384781969`, with only this record's two files uncommitted (`rerun-055d870.out`, its
"Claim J" part, lines 27 to 124; its first line is quoted under claim H). It
supersedes an earlier run before checkpoint 3's fixes:

```text
...
### Claim J
== find is /usr/bin/find (the shell's 'find' is a function; named by path like /bin/ls)
== J positive control
$ printf "a
" >| .quint/qm03-cnewer-control
exit 0
$ touch -r .quint/qm03-cnewer-control ai_tmp/qm03/offline/control.times
exit 0
$ touch ai_tmp/qm03/marker
exit 0
$ sleep 1
exit 0
$ printf "b
" >| .quint/qm03-cnewer-control
exit 0
$ touch -r ai_tmp/qm03/offline/control.times .quint/qm03-cnewer-control
exit 0
$ stat -f "%N m=%Sm c=%Sc" -t %T .quint/qm03-cnewer-control ai_tmp/qm03/marker
.quint/qm03-cnewer-control m=01:55:44 c=01:55:45
ai_tmp/qm03/marker m=01:55:44 c=01:55:44
exit 0
$ find . -cnewer ai_tmp/qm03/marker ! -path . ...(step 7 exclusions)
./.quint/qm03-cnewer-control
exit 0
$ find . -newer ai_tmp/qm03/marker ! -path . ...(step 7 exclusions)
exit 0
$ rm .quint/qm03-cnewer-control
exit 0
== J real probe: marker afresh, saved sides
$ rm ai_tmp/qm03/marker && touch ai_tmp/qm03/marker
exit 0
$ /bin/ls -A >| ai_tmp/qm03/root.before
exit 0
$ git status --porcelain --untracked-files=all >| ai_tmp/qm03/status.before
exit 0
$ sed '/^_apalache-out$/d' ai_tmp/qm03/root.before >| ai_tmp/qm03/root.before.f
exit 0
== positive control: scratch file in the root (expect both diffs exit 1)
$ printf "x
" >| qm03-root-scratch
exit 0
$ /bin/ls -A >| ai_tmp/qm03/root.now
exit 0
$ sed '/^_apalache-out$/d' ai_tmp/qm03/root.now >| ai_tmp/qm03/root.now.f
exit 0
$ diff ai_tmp/qm03/root.before.f ai_tmp/qm03/root.now.f
39a40
> qm03-root-scratch
exit 1
$ git status --porcelain --untracked-files=all >| ai_tmp/qm03/status.after
exit 0
$ diff ai_tmp/qm03/status.before ai_tmp/qm03/status.after
2a3
> ?? qm03-root-scratch
exit 1
$ rm qm03-root-scratch
exit 0
== scratch removed (expect both diffs exit 0)
$ /bin/ls -A >| ai_tmp/qm03/root.now
exit 0
$ sed '/^_apalache-out$/d' ai_tmp/qm03/root.now >| ai_tmp/qm03/root.now.f
exit 0
$ diff ai_tmp/qm03/root.before.f ai_tmp/qm03/root.now.f
exit 0
$ git status --porcelain --untracked-files=all >| ai_tmp/qm03/status.after
exit 0
$ diff ai_tmp/qm03/status.before ai_tmp/qm03/status.after
exit 0
$ sleep 1
exit 0
== the run
$ just verify-quint
verify-quint: quint: 1 instance, 12 properties, 3 witnesses, 2 mutants
verify-quint: pachinko_walk: max-steps 8; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
verify-quint: pachinko_walk: Canary violated (6 s, port 54340)
verify-quint: pachinko_walk: 12 properties hold for 8 steps (88 s, port 54354)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (5 s, port 54457)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (5 s, port 54473)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (6 s, port 54486)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (5 s, port 54498)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (5 s, port 54512)
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
verify-quint: quint: verified in 129 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
exit 0
== after the run
$ find . -cnewer ai_tmp/qm03/marker ! -path . ...(step 7 exclusions)
exit 0
$ /bin/ls -A >| ai_tmp/qm03/root.now
exit 0
$ sed '/^_apalache-out$/d' ai_tmp/qm03/root.now >| ai_tmp/qm03/root.now.f
exit 0
$ diff ai_tmp/qm03/root.before.f ai_tmp/qm03/root.now.f
exit 0
$ git status --porcelain --untracked-files=all >| ai_tmp/qm03/status.after
exit 0
$ diff ai_tmp/qm03/status.before ai_tmp/qm03/status.after
exit 0
j.sh exit 0
...
```

**Claim K: the fixer half as claimed; the lint half false (ruling 13).** At
`dc4ad8e7af3341d1991792c607b7bef404695eac` with uncommitted changes, `editorconfig-checker` v3.11.3, the hook's pinned rev,
excludes `\.patch$` by default, so `just lint` never reports a patch, before point
11's edits or after. The `trailing-whitespace` fixer did rewrite the held-lease
patch's single-space blank context line, and after `.pre-commit-fix.yaml`'s exclusion
it skips both patches. From `ai_tmp/qm03/build.md`, sections 2 and 3, cut:

```text
...
$ just _prek-untracked .pre-commit-config.yaml    -> exit 0
EditorConfig.............................................................Passed
typos....................................................................Passed
...
$ ~/.cache/prek/hooks/golang-SVbjxMzIKZ0YwSN97Bnk/bin/editorconfig-checker -debug -verbose quint/mutants/qm03-claim-ignores-held-lease.patch
Exclude Regexp: ...|\.log$|\.patch$|\.(css|js)\.map$|min\.(css|js)$|~$
AddToFiles: investigating file quint/mutants/qm03-claim-ignores-held-lease.patch
Not adding quint/mutants/qm03-claim-ignores-held-lease.patch to be checked, it is excluded
0 errors found
0 files checked
...
$ just _fix-untracked        -> exit 0
trim trailing whitespace.................................................Failed
- hook id: trailing-whitespace
- exit code: 1
- files were modified by this hook
  Fixing quint/mutants/qm03-claim-ignores-held-lease.patch
$ cmp quint/mutants/qm03-claim-leaves-pocket-queued.patch ai_tmp/qm03/saved/...   -> exit 0
$ cmp quint/mutants/qm03-claim-ignores-held-lease.patch ai_tmp/qm03/saved/...
quint/mutants/qm03-claim-ignores-held-lease.patch ai_tmp/qm03/saved/qm03-claim-ignores-held-lease.patch differ: char 236, line 8
-> exit 1
diff (saved vs fixed), cat -e:  8c8 / <  $ / --- / > $
...
$ just _fix-untracked                                   -> exit 0 (trim trailing whitespace: Skipped, no files)
$ just _prek-untracked .pre-commit-config.yaml          -> exit 0 (0 Failed)
$ cmp quint/mutants/qm03-claim-leaves-pocket-queued.patch ai_tmp/qm03/saved/...   -> exit 0
$ cmp quint/mutants/qm03-claim-ignores-held-lease.patch ai_tmp/qm03/saved/...     -> exit 0
...
```

`build.md`'s addendum then ran the full `just fix` and `just lint` on the tree with the
ticket's markdownlint findings fixed: `just lint` exit 0, `just fix` exit 0, both
patches `cmp` exit 0 against their saved copies. Checkpoint 3 ran the full `just fix`
again on the final scripts, and both patches were unchanged (Checkpoint 3's re-run).

**Claim L: as claimed.** Each of the three witnesses is reached on `pachinko_walk` at
every measured bound from its shallowest: `witness_PullClaimsFrontPocket` at 1,
`witness_ReleaseRequeuesPocket` at 2 and `witness_PullFindsNoPocket` at 3. The bound
of 8 is therefore at least the deepest witness's depth plus two
(`ai_tmp/qm03/probes/L-shallow-summary.log` and `L-bounds-summary.log`, whole):

```text
exit=0 seconds=5
Starting Rust evaluator with command: evaluate-at-state-from-stdin
Starting Rust evaluator with command: evaluate-at-state-from-stdin
[observed] Observed witness_PullClaimsFrontPocket, which stopped the run (4365ms).
SHALLOWEST PullClaimsFrontPocket = 1
exit=1 seconds=5
error: Observation not reached
error: recipe `quint` failed on line 555 with exit code 1
exit=1 seconds=6
error: Observation not reached
error: recipe `quint` failed on line 555 with exit code 1
exit=0 seconds=5
Starting Rust evaluator with command: evaluate-at-state-from-stdin
Starting Rust evaluator with command: evaluate-at-state-from-stdin
Starting Rust evaluator with command: evaluate-at-state-from-stdin
Starting Rust evaluator with command: evaluate-at-state-from-stdin
[observed] Observed witness_PullFindsNoPocket, which stopped the run (4326ms).
SHALLOWEST PullFindsNoPocket = 3
exit=1 seconds=5
error: Observation not reached
error: recipe `quint` failed on line 555 with exit code 1
exit=0 seconds=6
Starting Rust evaluator with command: evaluate-at-state-from-stdin
Starting Rust evaluator with command: evaluate-at-state-from-stdin
Starting Rust evaluator with command: evaluate-at-state-from-stdin
[observed] Observed witness_ReleaseRequeuesPocket, which stopped the run (4320ms).
SHALLOWEST ReleaseRequeuesPocket = 2
```

```text
PullClaimsFrontPocket n=6 exit=0 seconds=5
port free after 1s | [observed] Observed witness_PullClaimsFrontPocket, which stopped the run (4141ms).
PullClaimsFrontPocket n=8 exit=0 seconds=4
port free after 1s | [observed] Observed witness_PullClaimsFrontPocket, which stopped the run (3975ms).
PullClaimsFrontPocket n=10 exit=0 seconds=5
port free after 1s | [observed] Observed witness_PullClaimsFrontPocket, which stopped the run (3966ms).
PullClaimsFrontPocket n=12 exit=0 seconds=5
port free after 1s | [observed] Observed witness_PullClaimsFrontPocket, which stopped the run (4000ms).
PullFindsNoPocket n=6 exit=0 seconds=5
port free after 1s | [observed] Observed witness_PullFindsNoPocket, which stopped the run (4355ms).
PullFindsNoPocket n=8 exit=0 seconds=5
port free after 1s | [observed] Observed witness_PullFindsNoPocket, which stopped the run (4287ms).
PullFindsNoPocket n=10 exit=0 seconds=6
port free after 1s | [observed] Observed witness_PullFindsNoPocket, which stopped the run (4283ms).
PullFindsNoPocket n=12 exit=0 seconds=5
port free after 1s | [observed] Observed witness_PullFindsNoPocket, which stopped the run (4385ms).
ReleaseRequeuesPocket n=6 exit=0 seconds=5
port free after 1s | [observed] Observed witness_ReleaseRequeuesPocket, which stopped the run (4238ms).
ReleaseRequeuesPocket n=8 exit=0 seconds=6
port free after 1s | [observed] Observed witness_ReleaseRequeuesPocket, which stopped the run (4295ms).
ReleaseRequeuesPocket n=10 exit=0 seconds=5
port free after 1s | [observed] Observed witness_ReleaseRequeuesPocket, which stopped the run (4256ms).
ReleaseRequeuesPocket n=12 exit=0 seconds=6
port free after 1s | [observed] Observed witness_ReleaseRequeuesPocket, which stopped the run (4233ms).
```

**Claim M: launch shown; binding and answering not shown (ruling 12).** Two runs at
`dc4ad8e7af3341d1991792c607b7bef404695eac`, a canary and a witness at `--max-steps=3`, on one OS-assigned port. Each log
holds Quint's launching lines for that port and the spawned server's start-up line
for it, once each, and no joining line. Apalache prints that line before it binds
(checkpoint 1, round 2, B01), and Quint's connection is not tied to the spawned
process (point 4), so neither binding nor answering is shown. The step-5 green runs
repeat the launch on a fresh port per run. The script, `ai_tmp/qm03/portprobe/run.sh`,
and its output, `run.out`, both whole:

```sh
set -u
py=.pixi/envs/default/bin/python
echo "commit $(git rev-parse HEAD)"
P=$($py -I -B -c 'import socket; s=socket.socket(); s.bind(("127.0.0.1",0)); print(s.getsockname()[1]); s.close()')
echo "chosen port $P"
for port in 8822 "$P"; do
  $py -I -B -c 'import socket,sys
p=int(sys.argv[1]); busy=False
for a in {i[4][0] for i in socket.getaddrinfo("localhost",p,type=socket.SOCK_STREAM)}|{"127.0.0.1","::1"}:
    fam=socket.AF_INET6 if ":" in a else socket.AF_INET
    s=socket.socket(fam); s.settimeout(1)
    try: s.connect((a,p)); busy=True; print(a,p,"answers")
    except OSError as e: print(a,p,type(e).__name__)
    finally: s.close()
sys.exit(1 if busy else 0)' "$port"; echo "probe $port exit $?"
done
for kind in canary witness; do
  if [ $kind = canary ]; then flags="--invariants OneActiveLeasePerPocket Canary"; else flags="--no-invariant --observation=witness_PullFindsNoPocket"; fi
  t0=$(date +%s)
  FORCE_COLOR=0 just quint verify quint/pachinko.qnt --main=pachinko_walk --init=init --step=step --max-steps=3 --verbosity=4 --server-endpoint="localhost:$P" $flags >| ai_tmp/qm03/portprobe/$kind.log 2>&1
  echo "$kind exit $? ($(( $(date +%s) - t0 )) s)"
  grep -E 'Apalache server|Connecting|launching|^\[|^error|❌' ai_tmp/qm03/portprobe/$kind.log
done
sleep 1
$py -I -B -c 'import socket,sys
s=socket.socket(); s.settimeout(1)
print("after: port", sys.argv[1], "free" if s.connect_ex(("127.0.0.1",int(sys.argv[1]))) else "BUSY")' "$P"
```

```text
commit dc4ad8e7af3341d1991792c607b7bef404695eac
chosen port 54385
::1 8822 ConnectionRefusedError
127.0.0.1 8822 ConnectionRefusedError
probe 8822 exit 0
127.0.0.1 54385 ConnectionRefusedError
::1 54385 ConnectionRefusedError
probe 54385 exit 0
canary exit 1 (5 s)
No running Apalache server found, launching...
Launching Apalache server on localhost:54385
Started Apalache server on pid=20211
The Apalache server is running on port 54385. Press Ctrl-C to stop.
[State 0]
[State 1]
[violation] Found an issue (4403ms).
  ❌ Canary
error: found a counterexample
Shutting down Apalache server
error: recipe `quint` failed on line 555 with exit code 1
witness exit 0 (6 s)
No running Apalache server found, launching...
Launching Apalache server on localhost:54385
Started Apalache server on pid=20593
The Apalache server is running on port 54385. Press Ctrl-C to stop.
[State 0]
[State 1]
[State 2]
[State 3]
[observed] Observed witness_PullFindsNoPocket, which stopped the run (4728ms).
Shutting down Apalache server
after: port 54385 free
```

### Design rulings

The maintainer ruled on 2026-11-30 at `base`,
`dc4ad8e7af3341d1991792c607b7bef404695eac`, before any tracked file changed, with
checkpoint 1's verdicts in hand. "Ruling N" in this ticket's body means the numbered
ruling below, except "ruling 4" in point 8 and step 13, which is ruling 4 of
`.scratch/quint-model/README.md`. "Unchanged" means no sentence outside this ticket
changed.

- **Ruling 1, the bound:** `pachinko_walk max-steps=8`, as point 3's rule recommends.
  Changed point 3's two bound sentences here. In QM08 (ruling 11) the sentences that
  assumed 10 follow from it.
- **Ruling 2, the thirteen design points:** all accepted as recommended, with
  checkpoint 1's tightenings; point 4 is changed by ruling 6. The tightenings changed
  point 4's wait after a run, point 5's `git apply` configuration, point 6's bullets on
  `from` sources and source order, point 7's cross-mark and invariant-count sentence,
  and point 10's rows for a property violated on the unchanged model and a mutant run
  that errors or deadlocks. Unchanged outside this ticket.
- **Ruling 3, claim F and the deadlock:** recorded in decision 0022 and Open points;
  freedom from deadlock rests on reading `step`, with no new check. Changed point 1's
  sentence on the pass reporting a deadlock and the Open point "A witness on a
  deadlock's trace". Unchanged outside this ticket.
- **Ruling 4, the witness body:** the helper refuses any `witness_<Rule>` whose body
  is not exactly `fired.contains(<Rule>)`, which differs from the plan's "no". The
  "unreachable witness" control lowers the copy's bound below
  `witness_PullFindsNoPocket`'s depth of 3, and a new control gives a witness the body
  `true`. Changed here: point 6 (a new bullet), point 10 (a row), step 3's question,
  step 6's unreachable row and its prose, two new rows, Verification, and the Open
  point "A witness that is true for another reason", now closed. Outside: the review
  question "The recipe reaches a witness and never reads its body." in QM04, QM05,
  QM06, QM07, QM08 and QM09.
- **Ruling 5, the mutant set:** the directory is the set, and zero mutants fails the
  recipe, which differs from point 2. Changed point 2's sentence on a deleted patch
  and the Open point "A deleted mutant", added point 10's "No mutant" row and the
  no-mutants and mutants-empty controls. Unchanged outside this ticket.
- **Ruling 6, the server: a per-run port.** Each run gets an OS-assigned free
  loopback port P, probed, and passed as `--server-endpoint=localhost:P`. The log must
  hold `Launching Apalache server on localhost:P` beside the launching and started
  lines. No lock. Shared rule 10 and decision 0021 are amended. This differs from point
  4's recommendation and from its rejected alternative. Changed outside this ticket:
  shared rule 10 in the README and QM03 to QM13 (word for word, and the sentence after
  it now says "an Apalache server" where it said "its own server"); the README's
  claim-8 row; QM04's two sentences sending a by-hand run to the recipe's command;
  QM06's witness sentence; and in QM06, QM07, QM08 and QM09 the sentence "each
  `verify`, by hand or through the recipe, follows the port probe". Also QM08's and
  QM09's "with the command(s) the recipe prints", and QM13's two sentences on the
  launch lines. Changed here: the Goal, point 4, point 7's order and shape, point 10's
  port rows, claim 8's check, Files touched (security-model), step 7's denial, step 10,
  the acceptance criteria, Verification's green block, and the Open points "Two
  worktrees", "A server already running" and "No watchdog". A new Open point, "A
  leftover server", was added.
- **Ruling 7, `AGENTS.md`:** a line saying a by-hand `just quint verify` uses 8822, so
  two such runs never run at once across worktrees; the recipe picks its own port.
  Changed point 4's pages bullet, the Files touched rows for work-with-the-specs and
  `AGENTS.md`, step 10 and the Open point "`AGENTS.md`". Outside, it is in amended
  shared rule 10's by-hand clause.
- **Ruling 8, corrections accepted:**
  - the deadlock control also greps `reached a deadlock`;
  - the green block pins the bound, the roster, each `caught by` pair and the last
    line;
  - `ScratchLate` is grepped on the FAILED line;
  - `refuses` prints the exit status;
  - step 7 compares `git status` before and after, and `check-clean` runs after the
    commit;
  - the branch stays `ticket/QM03-verify-recipe-and-ci`, and a push goes to the
    lower-case name;
  - the pass at 12 was not run;
  - decision 0021's "No gate runs either command yet." is reworded in place;
  - the `Justfile`'s "Not a gate" edit is a no-op;
  - no exception for a probe against a server started by hand.

  Changed step 7, the acceptance criteria, Verification and the Open point "A server
  already running". Unchanged outside this ticket.
- **Ruling 9, the "port busy" control:** no control can occupy an OS-assigned port in
  time, so that branch joins the branches without a control. A green control shows
  that a listener on 8822 does not disturb the recipe. Changed claim 8's check, step
  6's table (the row deleted) and its list of branches without a row (now seven), the
  acceptance criteria's count (thirty-seven red controls), Verification's first block
  and its prose, and the Open point now "Seven branches without a control". Unchanged
  outside this ticket.
- **Ruling 10, claim M:** Quint launches and uses its own server on
  `--server-endpoint=localhost:<P>` for a free P. Two runs at `dc4ad8e`: the canary
  exited 1 with a line of two spaces, the cross mark, a space and `Canary`, and the
  witness exited 0 with `[observed]`. Each log
  holds `Launching Apalache server on localhost:54385`, `Started Apalache server on
  pid=…` and `The Apalache server is running on port 54385.`. The port was free before
  and after, and 8822 was never touched. Added claim M's row and "A to M" in the
  acceptance criteria. Unchanged outside this ticket, beyond the README row ruling 6
  changed.
- **Ruling 11, QM08's bound:** QM08's sentences that assumed a bound of at least 10
  read "not lower than at base" (shared rule 5). QM08 raises the bound only if it fits
  the time budget, and otherwise stops and asks. Changed in QM08: the "Proposed"
  bullet under "`--max-steps`, and what it costs", the `quint/verify.txt` row of Files
  touched, the acceptance bullet on the bound, Verification's `test "$bound" -ge 10`,
  and the Open point "A bound per mutant".
- **Ruling 12, round 2's six confirm items,** all accepted:
  - the mutant set is read with `os.scandir`, and odd names, an unreadable directory
    and an empty one each fail;
  - one monotonic 10 s port deadline, with an OS-assigned 8822 refused;
  - the one-file check applies to patched copies too;
  - the `State 0: Checking <k> state invariants` count check;
  - three new FAILED texts;
  - claim M's outcome: launch shown, binding and answering not shown.

  Changed point 2 (how the directory is read), point 4 (the deadline, 8822 refused),
  point 6's `from` bullet, point 7's count sentence, point 10's rows, step 6's
  mutants-unreadable, mutant-bad-name and mutant-from-source rows, and claim M's
  outcome. Unchanged outside this ticket.
- **Ruling 13, claim K (step 5):** `editorconfig-checker` v3.11.3 excludes
  `\.patch$` by default, so `just lint` never reports a patch. The `.editorconfig`
  section stays for editors, with a comment that the checker already skips `.patch`,
  and claim K's lint half is recorded as false. Changed point 11, step 5's red half
  and the acceptance bullet on the patches. Unchanged outside this ticket.
- **Ruling 14, the state-invariant count (checkpoint 2, QM03-B03):** the exact
  `State 0: Checking <k> state invariants` equality stays for QM03. `<k>` counts
  Apalache's verification conditions, which a top-level conjunction splits, and the
  first ticket that adds a conjunctive property replaces the check. Added the Open
  point "The state-invariant count". Unchanged outside this ticket.
- **Ruling 15, what a mutant may edit (checkpoint 2, QM03-C01):** a mutant may edit
  module `pachinko` and the values of an instance's constants, and nothing else.
  Point 2 gains the rule in item 6, beside the comparison that enforces it. Unchanged
  outside this ticket: QM05's planned mutant sets a constant's value.
- **Ruling 16, the control builder (checkpoint 3, BREAKAGE-02):**
  `ai_tmp/qm03/make-controls.sh` is quoted whole in these notes (Verification, "The
  control builder"), and no tracked file is added. Changed here: Verification and the
  Open point "Verification from a fresh clone". Unchanged outside this ticket.
- **Ruling 17, branch protection (checkpoint 3, BREAKAGE-01):** `main`'s protection is
  left as it is. The limit stays in the Open point "What the required check proves at
  merge", now marked settled, and `docs/reference/quality-gates.md` states it. Unchanged outside this
  ticket.

### Checkpoint 1

**Harness and model.** Codex, Sol, through the review deltas' command
(this ticket's "Adversarial review", "Command"), once per lens: `codex exec` with
`-m gpt-6.2-sol` and `-s read-only`, stdin from `/dev/null`, its last message to
`last-<lens>.md` and its output to `log-<lens>.txt`, then `wait` on the process id it
captured. Each log's header reads `OpenAI Codex v0.172.0`, `model: gpt-6.2-sol` and
`sandbox: read-only`. Codex was on `PATH`, so the fallback was not used. The command
printed each lens's `exit <status>` to the session, every one `exit 0`; the statuses
were not kept in a file. What is on file: each `last-<lens>.md` is non-empty, its copy
`findings-<lens>.md` opens with `Source: last-message`, each log ends with the
reviewer's own closing message, and the only "usage limit" text in any log is the
brief's copy of the review deltas, not an error. `codex exec --help` was read on the
day, at step 1, with `codex-cli` 0.172.0, as the deltas ask; that read was not kept in
a file either.

**What was reviewed.** `ai_tmp/qm03/plan.md` and step 2's probe logs, at `base`,
`dc4ad8e7af3341d1991792c607b7bef404695eac`, before any tracked file changed; the lenses were conformance and breakage.
Round 1 had valid high findings, so a second round ran over the plan's fix diff
(`ai_tmp/review/QM03-1/plan-r2.diff`), with lens names ending `-2`. The raw files are
under `ai_tmp/review/QM03-1/`.

| Lens | Last message, bytes | Findings |
| --- | --- | --- |
| `conformance` | 11773 | 14: CONF-01 to CONF-14 |
| `breakage` | 18183 | 15: QM03-01 to QM03-15 |
| `conformance-2` | 15342 | 11: CONF-R2-01 to CONF-R2-11 |
| `breakage-2` | 9241 | 7: QM03-R2-B01 to B07 |

**Round 1.** 29 findings, 6 high by the reviewers' severities. Verdicts
(`verdicts.md`): 20 valid, each fixed in the plan, 6 of them also carrying an item for
the maintainer ("+M"); 6 for the maintainer; 3 invalid. Merging the five groups of duplicates leaves
24 issues.

| ID | Sev | Verdict | Reason |
| --- | --- | --- | --- |
| CONF-01 | High | valid | an unreadable `mutants/` and an unmatched glob both looked like zero mutants; a failed read is never a pass |
| CONF-02 | High | valid | a property false at State 0 is marked alone, so the canary run's branch must classify by names; merges with QM03-07 |
| CONF-03 | Med | valid +M | 12 steps not run, and the head-room figure assumed only the pass slows (ruling 1, ruling 8) |
| CONF-04 | Med | valid | the probe treated a timeout as free and its ten 1 s tries could pass 10 s; merges with QM03-09 |
| CONF-05 | Med | valid +M | the plan rebuilt the unreachable control from the guard, against the ticket; merges with QM03-01 (ruling 4) |
| CONF-06 | Med | valid +M | "only when every path is stuck" generalises from three runs; merges with QM03-04 (ruling 3) |
| CONF-07 | Med | valid +M | the deadlock control's text was also the generic error's; merges with QM03-08 (ruling 8) |
| CONF-08 | Med | valid | the out-of-script list named a control in the script and left out `qualified` |
| CONF-09 | Med | maintainer | Verification's green greps pinned too little, and `refuses` dropped statuses (ruling 8) |
| CONF-10 | Med | maintainer | a bare `just check-clean` at step 7 fails on uncommitted work (ruling 8) |
| CONF-11 | Med | maintainer | QM02's branch ruling names QM02's branch only (ruling 8) |
| CONF-12 | Low | valid | the drift line chosen could sit outside the hunk's context |
| CONF-13 | Low | valid | the seed's pockets are `a` and `b`, not `c` |
| CONF-14 | Low | valid +M | `just` echoes its recipe line; the Justfile's "Not a gate" is already there; four `No gate runs` sentences (ruling 8) |
| QM03-01 | High | maintainer | a witness body `true` with a false guard goes green (ruling 4) |
| QM03-02 | High | invalid | point 2 item 6 compares the named definition by design |
| QM03-03 | High | invalid | the spawn race is point 4's stated open limit |
| QM03-04 | High | maintainer | a reachable partial deadlock passes (claim F; ruling 3) |
| QM03-05 | Med | maintainer | deleted patches (ruling 5); a renamed lower-case property is by design |
| QM03-06 | Med | valid +M | the roster came from the helper, not the command line, and `ScratchLate` was grepped anywhere |
| QM03-07 | Med | valid | duplicate of CONF-02 |
| QM03-08 | Med | valid | duplicate of CONF-07 and CONF-08; the deadlock build was unprobed |
| QM03-09 | Med | valid | duplicate of CONF-04; no recorded result affected |
| QM03-10 | Med | valid | a developer's `apply.ignoreWhitespace` or `apply.whitespace` let a drifted patch apply |
| QM03-11 | Med | valid | an instance importing `from "../ext/base"` parses: the model could span files |
| QM03-12 | Med | invalid | "never lowers" is shared rule 5, policed by review |
| QM03-13 | Med | valid | `_apalache-out` appearing between the two listings broke the root comparison |
| QM03-14 | Low | valid | `parse` sorts by dependency, so properties are ordered by `id` |
| QM03-15 | Low | valid | "every run" logged the spawn lines; syntax and type errors do not |

Applied: seventeen fixes to the plan (`verdicts.md`, "Applied to `plan.md`").
Handed to the maintainer: the nineteen items of "For the maintainer", ruled at step 4
as rulings 1 to 11.

**Round 2** (the last). 18 findings, 2 high. All 18 valid, 11 of them +M, 2 in part, 3
duplicates (`verdicts-2.md`):

| ID | Sev | Verdict | Reason |
| --- | --- | --- | --- |
| CONF-R2-01 | High | valid +M | `ls -A` splits a name holding a newline, so one patch could run twice; merges with B02 |
| CONF-R2-02 | Med | valid +M | nothing enforces "no run reuses a port"; merges with B01 |
| CONF-R2-03 | Med | valid +M | the deadline was checked before a slow probe, and one failure skipped the wait; merges with B05 |
| CONF-R2-04 | Med | valid +M | a one-file patch could import a second file by a climbing path |
| CONF-R2-05 | Med | valid +M | no control for a failed directory read; ruled messages missing; merges with B04 |
| CONF-R2-06 | Med | valid | `diff` through a pipe tested only `diff`; `_apalache-out` belongs on both sides |
| CONF-R2-07 | Med | valid | rulings 1, 2 and 3 missing from the plan's list of sentences to change |
| CONF-R2-08 | Med | valid, in part | later tickets cite rule 10 for the recipe and copy commands it never prints; the README's "its own server" went to a lead item |
| CONF-R2-09 | Med | valid | T47's line is outside the permitted paragraph (handed back); citations of scratch removed |
| CONF-R2-10 | Low | valid | `ScratchFalse` grepped in the whole log; now on the FAILED line |
| CONF-R2-11 | Low | valid | a failed connection left the 8822 listener running; now an `EXIT` trap |
| B01 | High | valid +M | `javap` on the pinned JAR: the start-up banner is printed before the bind |
| B02 | Med | valid +M | duplicate of CONF-R2-01 |
| B03 | Med | valid +M | Apalache's `State 0: Checking <k> state invariants` carries the count; a check was added |
| B04 | Med | valid +M | an empty directory, and a `fail` inside `$(...)` that lost its line |
| B05 | Med | valid +M | duplicate of CONF-R2-03 |
| B06 | Low | valid +M | the evidence overclaimed, and "never uses 8822" depended on the host; `pick_port` refuses 8822 |
| B07 | Low | valid, in part | later tickets' stale sentences; QM13's `own_server` comment handed back |

Applied: the plan's sections 0 to 9 (`ai_tmp/review/QM03-1/plan-r3.diff`). Handed to
the maintainer: six confirm items, all accepted as ruling 12; four lead items, kept.
Handed back: T47's line and QM13's `own_server` comment (Handed back). **Re-run.**
Checkpoint 1 reviews a plan, so its re-run is round 2 itself, at `base` before any
tracked file changed; no command output belongs to it. The plan's executable halves
ran later as the build, quoted under Claims and Verification.

### Checkpoint 2

**Harness and model.** As checkpoint 1.

**What was reviewed.** The recipe and its controls before the CI job joined `needs`:
`scripts/verify-quint.sh`, `scripts/verify-quint-model.py`, `quint/verify.txt`, the
two patches, the `Justfile` recipe and the control outputs so far, at `base` with
uncommitted changes. Round 1 had a valid high finding, so a second round ran over the
fix diff (`ai_tmp/review/QM03-2/fix-r1.diff`). The raw files are under
`ai_tmp/review/QM03-2/`; the same log headers, non-empty last messages and absence of
a usage-limit error hold.

| Lens | Last message, bytes | Findings |
| --- | --- | --- |
| `conformance` | 11938 | 9: C01 to C09 |
| `breakage` | 14741 | 11: B01 to B11 |
| `conformance-2` | 5601 | 8: R2-C01 to R2-C08 |
| `breakage-2` | 6214 | 6: R2-B01 to R2-B06 |

**Round 1.** 20 findings, 14 after merging six pairs. Verdicts (`verdicts.md`):

| ID | Sev | Verdict | Reason |
| --- | --- | --- | --- |
| C01 | High | valid, fixed | `same` let a patch replace `pachinko_walk` with a module whose property is `false`; reproduced; the fix is ruling 15's rule |
| C02 / B02 | Med | valid, fixed | an unterminated last line of `verify.txt` was dropped by `read` |
| C03 / B06 | Med / Low | valid, fixed | the glob skipped a hidden `.extra.qnt` |
| C04 | Med | valid, fixed | the probe connected wherever `localhost` resolved, off loopback included |
| C05 / B04 | Med | valid, fixed | the 10 s deadline did not bound the wait: 30.0 s with a stalled resolver |
| C06 / B10 | Med / Low | valid, ticket text | the list of branches without a control was incomplete |
| C07 / B09 | Low | valid, fixed | a cleanup failure after the green line, and a status escaping as 2 |
| C08 / B07 | Low | valid, fixed (scratch) | `run-all.sh` exited 0 after a FAIL |
| C09 | Low | valid, ticket text | claim K's disproved lint half was still required (ruling 13) |
| B01 | Med | valid, fixed | a failed redirection read as a `grep` miss |
| B03 | Med | maintainer | the state-invariant count counts Apalache's verification conditions (ruling 14) |
| B05 | Med | invalid | point 2 item 6 leaves dependencies to review, by design |
| B08 | Low | valid, fixed (scratch) | two controls borrowed step 2's fixtures |
| B11 | Low | invalid | one instance today; the ticket that adds a second owns it |

Applied: the helper's `files` subcommand and its `same` over every module but
`pachinko`; the runner's off-loopback refusal, deadline thread, bounds loop, marks,
second clock and cleanup before the green line; four new controls. Handed to the
maintainer: B03, ruled as ruling 14, and C01's new rule, confirmed as ruling 15. C06
and C09 were ticket text, applied in round 2 (Departures, "Checkpoint 2's
replacements"); C09 carries ruling 13, which step 5 had already raised.

**Round 2** (the last). 14 findings, 10 after merging. Valid 9, invalid 1, none for
the maintainer (`verdicts-2.md`):

| ID | Sev | Verdict | Reason |
| --- | --- | --- | --- |
| R2-C01 / R2-B01, first half | Med | valid, fixed | `same` compared instance declarations in list order; the parser reorders them |
| R2-B01, second half | Med | invalid | changing an instance helper's value is outside ruling 15's rule; kept refused, with a test |
| R2-C02 | Med | valid, ticket text | point 2 item 6 gains ruling 15's rule |
| R2-C03 / R2-B06 | Med | valid, ticket text | step 6's inventory, the control count and the Open point |
| R2-C04 | Med | valid, fresh evidence | the offline, worktree and control evidence predated the runner's changes; rerun in `final-evidence.md` |
| R2-C05 / R2-B02 | Low / Med | valid, fixed | a NUL byte in `verify.txt` made a row vanish |
| R2-C06 / R2-B04 | Low | valid, fixed | `probe` accepted a free result read after its deadline |
| R2-C07 / R2-B05 | Low | valid, fixed (scratch) | `run-all.sh ''` ran nothing and exited 0 |
| R2-C08 | Low | valid, ticket text | claim K's lint half in point 11, step 5 and acceptance |
| R2-B03 | Med | valid, in part | `GRPC_NODE_USE_ALTERNATIVE_RESOLVER` is now unset; the two lookups stay an Open point |

Applied: `scripts/verify-quint-model.py` (order set aside), `scripts/verify-quint.sh`
(the gRPC variable, the NUL check, the late result), the ticket text Departures lists
under "Checkpoint 2's replacements". Left open: "Two lookups of `localhost`", "The
state-invariant count" and "Branches without a control". **Re-run.** At `dc4ad8e7af3341d1991792c607b7bef404695eac` with
uncommitted changes, on the final scripts of this checkpoint
(`ai_tmp/qm03/final-evidence.md`, its summary, whole; the full outputs are
`ai_tmp/qm03/final/`):

```text
...
- Helper tests 73 of 73, exit 0. Port tests 14 of 14, exit 0. `sh -n` and `dash -n` exit 0 on the runner, `make-controls.sh`, `run-all.sh` and Verification extracted from the ticket; `/bin/bash` 3.2 `-n` on the runner exit 0.
- Control suite: `red: 42 of 42 PASS, 0 FAIL; green: PASS`, `run-all exit 0`; the green control ran with a listener on 127.0.0.1:8822.
- Claim H: holds. Inside `sandbox-exec -f ai_tmp/qm03/offline/deny-net.sb`: loopback control exit 0, `curl` exits 6 and 7, `just verify-quint` exit 0 (`verified in 140 s`), `sandbox-exec exit 0`.
- Claim J: holds. `-cnewer` positive control listed the file, `-newer` nothing; after the run `find` printed nothing; root-listing and status diffs exit 1 with the scratch file, 0 without, 0 after the run; `j.sh exit 0`.
- Timings (claim 12, local): 140 s, 138 s, 143 s (`real` 139.26, 137.84, 143.30), each exit 0.
- `just lint` exit 0 (`just fix` not needed, not run). Both patches `cmp` exit 0 against `ai_tmp/qm03/saved/`. `git status --short --untracked-files=all` lists only the ticket's files. No `verify-quint.*` left under `$TMPDIR`.
...
```

These ran before checkpoint 3's fixes. The runs at `055d8706b29d5d62214eb9d82546f6a384781969` supersede them: the
control suite and the green run (Verification), and claims H and J and the three
timed runs (Claims, Time budget).

### Checkpoint 3

**Harness and model.** Two lenses as checkpoint 1, Codex, Sol, `codex-cli` 0.172.0
(`ai_tmp/review/QM03-3/log-*.txt`, headers as above), plus one pass of Claude Code's
`code-review` skill over the same diff. Its file, `findings-code-review.json`, holds a
one-line summary of the skill's seven findings, CR1 to CR7, not the skill's raw
output.

**What was reviewed.** `git diff "$base"...HEAD` plus the uncommitted changes, at
`base` with every change uncommitted (`ai_tmp/review/QM03-3/diff.txt`), before the work
commit. No finding was high, so there was one round.

| Lens | Last message, bytes | Findings |
| --- | --- | --- |
| `conformance` | 8028 | 7: C01 to C07 |
| `breakage` | 6717 | 7: B01 to B07 |
| `code-review` | (summary only) | 7: CR1 to CR7 |

**Verdicts** (`verdicts.md`): 21 findings. Valid and fixed 13 (CR1 and CR2 counted
here for their documentation halves), handed back 3, for the maintainer 2, invalid 3.

| ID | Sev | Verdict | Reason |
| --- | --- | --- | --- |
| C01 | Med | valid, fixed | a symbolic link given as the directory passed (red before: exit 0); the recipe now refuses one |
| C02 | Med | valid, fixed | under dash a NUL inside `# property:` vanished and the header read clean (red before: exit 0); the recipe now refuses a patch holding a NUL |
| C03 | Low | valid, fixed | Verification now checks with one `awk` that `Canary violated` precedes the first FAILED line |
| C04 | Low | split: handed back; invalid for later tickets | QM01:429 and QM02:645 are done tickets outside Files touched; later tickets' "8822 shown free" sentences were left on purpose at step 4 |
| C05 | Low | handed back | `ci.yml` 124 to 127 and `Justfile` 79 to 84 are not this ticket's lines |
| C06 | Low | valid, fixed | decision 0021, `commands.md` and `configuration.md` said a server started on P; now launched for P, not shown to bind it (rulings 12, 15) |
| C07 | Low | valid, closed by re-run | the full `just fix` was rerun on the final tree, both patches unchanged |
| B01 | Med | invalid as a defect; maintainer | `quality-gates.md` already states that `main` needs no up-to-date branch and does not bind administrators; the setting is the maintainer's (ruling 17) |
| B02 | Med | maintainer | true: Verification runs the gitignored `make-controls.sh`, which step 6 prescribed (ruling 16) |
| B03 | Med | valid, fixed | a `mutants/next-ticket/` subdirectory passed with "2 mutants" (red before); the helper refuses any entry that is not a regular file |
| B04 | Low | valid, fixed | Verification's two byte reads are each one `python -c` read, so a failed read stops the script |
| B05 | Low | valid in part, fixed | Verification checks a clean tree first; a bare `check-clean` adds nothing to `just check` |
| B06 | Low | valid in part, fixed | the how-to's "two worktrees can run it at once" and the Open point "A server already running" reworded; later tickets as C04 |
| B07 | Low | handed back | with C04 and C05, and `README.md:13` |
| CR1 | important | invalid as code; docs fixed | point 2 item 6 compares the named definition by design; decision 0022 now says the check does not follow callees |
| CR2 | important | invalid as code; docs fixed | points 8 and 13 make 5 minutes a landing criterion, not a job timeout; decision 0022 reworded |
| CR3 | nit | invalid | ruling 12 accepted `pick_port` refusing 8822 |
| CR4 | nit | invalid | inside `.git`, `rev-parse --is-inside-work-tree` prints `false` with exit 0, and the recipe then refuses that `TMPDIR`: it fails closed |
| CR5 | nit | invalid | already the Open point "No watchdog" |
| CR6 | nit | valid in part, fixed | "never edit a patch by hand" became "never edit a patch's hunks by hand"; "never invent a command" governs checks, not cutting a patch |
| CR7 | nit | valid, fixed | the `Justfile` comment and `commands.md` now name the temporary directory under `$TMPDIR` |

Applied: `ai_tmp/review/QM03-3/fix.diff`, to `scripts/verify-quint.sh`,
`scripts/verify-quint-model.py`, the `Justfile`'s own comment, decisions 0021 and
0022, `docs/reference/commands.md`, `docs/reference/configuration.md`,
`docs/how-to/work-with-the-specs.md` and this ticket (Departures, "Checkpoint 3's
fixes"); outside the tree, one helper test and three controls, so the suite holds 45
red. Handed back: C04, C05 and B07 (Handed back). For the maintainer: B01 and B02,
ruled as rulings 17 and 16. **Re-run.** At `dc4ad8e7af3341d1991792c607b7bef404695eac` with uncommitted changes, on the
final scripts: every control the fixes reach, in one `run-all.sh` call, then the whole
recipe (`ai_tmp/qm03/triage3/controls-all20.out`, its `===` and summary lines; and
`green-final.out`, whole):

```text
dc4ad8e7af3341d1991792c607b7bef404695eac
with uncommitted changes
=== empty: exit 1, 0 s, PASS
=== nul-bound: exit 1, 1 s, PASS
=== dir-unreadable: exit 1, 0 s, PASS
=== no-apply: exit 1, 2 s, PASS
=== no-mutants: exit 1, 1 s, PASS
=== mutants-empty: exit 1, 0 s, PASS
=== drifted: exit 1, 1 s, PASS
=== drifted-ws: exit 1, 2 s, PASS
=== edits-property: exit 1, 3 s, PASS
=== no-property-header: exit 1, 1 s, PASS
=== no-such-property: exit 1, 1 s, PASS
=== other-file: exit 1, 1 s, PASS
=== mutants-file: exit 1, 0 s, PASS
=== patch-dir: exit 1, 1 s, PASS
=== mutants-subdir: exit 1, 0 s, PASS
=== patch-nul: exit 1, 2 s, PASS
=== dir-link: exit 1, 0 s, PASS
=== mutant-bad-name: exit 1, 0 s, PASS
=== mutant-from-source: exit 1, 3 s, PASS
=== instance-replaced: exit 1, 4 s, PASS
red: 20 of 20 PASS, 0 FAIL; green: not run
```

```text
HEAD dc4ad8e7af3341d1991792c607b7bef404695eac with uncommitted changes (final script)
verify-quint: quint: 1 instance, 12 properties, 3 witnesses, 2 mutants
verify-quint: pachinko_walk: max-steps 8; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
verify-quint: pachinko_walk: Canary violated (6 s, port 49452)
verify-quint: pachinko_walk: 12 properties hold for 8 steps (96 s, port 49468)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (6 s, port 49562)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (5 s, port 49588)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (6 s, port 49622)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (5 s, port 49637)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (5 s, port 49650)
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
verify-quint: quint: verified in 138 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
verify-quint: exit 0
```

The full suite of 45 and the green run were then rerun at the work commit
(Verification), and checkpoint 3's `just fix` left both patches byte-identical, with
`just lint`, `just check-docs` and `just check-agents` each exit 0 (`verdicts.md`,
"Re-runs").

### Neon review

After the hand-back, with pull request 60 open and marked ready, the maintainer asked
for one more adversarial review, from a reviewer of another make, and then for its
findings to be validated and the valid ones fixed.

**Harness and model.** Antigravity's CLI, `agy` 1.5.21, model `gemini-4-neon-high`,
`--mode plan`, print mode, stdin closed (`ai_tmp/review/QM03-agy/`). The effort level
was the builder's choice. The first run exited 0 with an empty report: the model asked
for a shell command, which headless mode cannot approve, and `agy` then prints nothing.
The second run's prompt allowed file reads alone and gave the diff as a file; it
returned 113 lines (`findings.md`). The reviewer ran nothing.

**What was reviewed.** At `64268e0cf5449a4a45436d5134d74410ce1a558c`: the three files
this ticket adds under `quint/` (`verify.txt` and the two patches), with the model, the
Allium, the two scripts and decision 0022 as context (`prompt.md`).

**Validation.** Each claim was then run at
`64268e0cf5449a4a45436d5134d74410ce1a558c` on a clean tree, on scratch copies under
`ai_tmp/qm03/neon/v/` (`ai_tmp/qm03/neon/validate.sh`). Its output, `validate.out`,
is quoted less these lines: the three other run lines of each green recipe run; the
two file-header lines of `f8a`'s patch, printed before its run; three of the four
log lines under `f1b`; the two `od` lines that show `f8b`'s first line; and every
`error: recipe` line:

<!-- markdownlint-disable MD010 -->

```text
commit 64268e0cf5449a4a45436d5134d74410ce1a558c, status:
qm03-claim-ignores-held-lease.patch
qm03-claim-leaves-pocket-queued.patch
qm99-extra.diff
qm99-old.patch.bak
== f5: exit 0
verify-quint: ai_tmp/qm03/neon/v/f5: verified in 126 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
== f7: exit 1
verify-quint: FAILED: ai_tmp/qm03/neon/v/f7/verify.txt line 1 gives pachinko_walk a bound of 0: 'pachinko_walk max-steps=0'
== f8a: exit 1
verify-quint: FAILED: ai_tmp/qm03/neon/v/f8a/mutants/qm03-claim-leaves-pocket-queued.patch names another file than quint/pachinko.qnt, on line 4: --- a/quint/pachinko.qnt	2026-12-01 12:45:42
f1 verify.txt cmp 1
== f1: exit 0
verify-quint: ai_tmp/qm03/neon/v/f1: verified in 49 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
== f1b: exit 1
verify-quint: | error: Observation not reached
== f8b: exit 0
verify-quint: ai_tmp/qm03/neon/v/f8b: verified in 49 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
== f6-named-1 (max-steps=1, OneActiveLeasePerPocket): exit 0
[ok] No violation found (4201ms).
== f6-unleased-1 (max-steps=1, UnleasedHasNoActiveLease): exit 1
[violation] Found an issue (3975ms).
  ❌ UnleasedHasNoActiveLease
error: found a counterexample
== f6-effect-1 (max-steps=1, effect_PullClaimsFrontPocket): exit 1
[violation] Found an issue (4241ms).
  ❌ effect_PullClaimsFrontPocket
error: found a counterexample
== f3-fired-1 (max-steps=1, FiredMatchesGuards): exit 0
[ok] No violation found (4261ms).
== f3-fired-2 (max-steps=2, FiredMatchesGuards): exit 1
[violation] Found an issue (4448ms).
  ❌ FiredMatchesGuards
error: found a counterexample
195d194
<     consumer_active_leases(s, consumer).size() == 0,
== gap-probe-base (max-steps=4, Probe): exit 0
[ok] No violation found (4513ms).
== gap-probe-gap (max-steps=4, Probe): exit 1
[violation] Found an issue (4413ms).
  ❌ Probe
error: found a counterexample
== gap-all-8 (max-steps=8, LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release): exit 0
[ok] No violation found (89530ms).
status after:
```

<!-- markdownlint-enable MD010 -->

`f5` holds a copy of the first patch as `qm99-extra.diff` and as
`qm99-old.patch.bak`; `f7`'s `verify.txt` is a link to a file outside the copy that
holds a bound of 0, so the message shows the link was followed; `f8a`'s patch was cut
with `diff -u` and no labels; `f1` and `f1b` set the bound to 3 and to 2; `f8b` is
`f1` with the first patch's description two spaces. The `f6` and `f3` runs are by
hand, on a patched copy of the model, on port 8822 after a probe that it was free.
`gap` is the model with one line deleted and a scratch property, `Probe`, added, which
says no pull by a consumer that holds a lease in `prev` fires `PullFindsNoPocket`:
it holds on the model with `Probe` alone, so the deleted line is what breaks it, and
the twelve properties still hold on the copy that breaks it.

| ID | Neon | Verdict | Reason |
| --- | --- | --- | --- |
| F1 | High | maintainer | nothing in the recipe holds a bound up: green at 3, red at 2 (ruling 18); QM03-12 raised it at checkpoint 1 and triage called it invalid |
| F2 | High | maintainer | ten of the twelve properties have no mutant, as the recipe prints and decision 0022 says (ruling 19) |
| F3 | Med | invalid; one part true | point 12 forbids a mutant that edits a `guard_`; the second mutant does also break `FiredMatchesGuards` at step 2, and its run names one property by design; a later ticket that moves its context re-cuts it (shared rule 11) |
| F4 | Med | no change | ruling 1's known cost; a later ticket whose traces outgrow the bound stops and asks |
| F5 | Med | valid, fixed | a regular file in `mutants/` that was not `*.patch` was skipped and the run was green with two mutants (red before: `f5`, exit 0); the helper refuses it |
| F6 | Low | true, by design | the first mutant breaks two other properties at step 1; a mutant's run names one property (point 2) |
| F7 | Low | valid, fixed | a link at `verify.txt` was followed (red before: `f7`); the recipe refuses one. Gate 21 already refuses a link anywhere in `quint/`, so the hole was a scratch directory's |
| F8 | Low | half valid, fixed | a description of blanks passed (red before: `f8b`, exit 0); the recipe refuses a blank value. A patch cut without labels is refused, as the how-to's command implies |
| the guard gap | none given | valid, for QM05 | `guard_PullFindsNoPocket` less its held-lease condition passes all twelve properties at 8 steps; the model is not this ticket's to edit (ruling 20) |

**Rulings.**

- **Ruling 18, the bound's floor (F1).** Record the limit. "Never lowers" stays shared
  rule 5, held by review; decision 0022 says the recipe's own floor is its deepest
  witness or mutant, three steps today. Not chosen: a five-step mutant, which holds
  the bound above four and no higher; a recipe that compares the bounds with the
  base's in CI.
- **Ruling 19, more mutants (F2).** Leave them to later tickets. Neon's nine proposals
  are in `ai_tmp/review/QM03-agy/findings.md`, "Missing Mutants", and Handed back
  names them.
- **Ruling 20, the guard gap.** Record it here and add a design point to QM05's
  ticket (its point 11); `quint/pachinko.qnt` is not edited.
- **Ruling 21, delivery.** Fix F5, F7 and F8's blank value, with red controls, a Sol
  checkpoint and the evidence requoted, commit on this branch and push to pull
  request 60. No merge.

**Applied.** To `scripts/verify-quint-model.py` (`mutants` refuses an entry that is
not a `*.patch` file), `scripts/verify-quint.sh` (a `verify.txt` that is a symbolic
link, and a header value of blanks alone, each refused), decision 0022,
`docs/how-to/work-with-the-specs.md`, `docs/reference/configuration.md`,
`.scratch/quint-model/QM05-pull-and-held-set.md` (point 11) and this ticket (point 2,
step 6's table, Acceptance, Verification's prose, Handed back and this section).
Outside the tree: two helper tests changed and one added, since two had asserted that
a `README` and a `notes.txt` beside the patches are ignored; and three controls,
`mutants-other-file`, `bounds-link` and `header-blank`, so the suite holds 48 red.
A `.DS_Store` that Finder leaves in `quint/mutants/` now fails the recipe by name;
Git ignores it, so only a local run meets it.

**Checkpoint on the fix.** Codex, Sol, `codex exec -m gpt-6.2-sol -s read-only`, one
lens, breakage, over `git diff HEAD` at `64268e0cf5449a4a45436d5134d74410ce1a558c`
with the fix uncommitted (`ai_tmp/review/QM03-neon/`: `brief.txt`, `diff.txt`,
`log-breakage.txt`, `findings-breakage.md`). Seven findings, none high, so one round.
The ids are this checkpoint's own.

| ID | Sev | Verdict | Reason |
| --- | --- | --- | --- |
| B01 | Med | valid, fixed | QM05's point 11 recommended a mutant that no trace reaches once `PullWithinLease` is tested first; it now asks for an edit that lets the wrong branch win |
| B02 | Med | valid, fixed | QM05's Files touched and counts name eight mutants; point 11 now has step 4's ruling add the ninth |
| B03 | Low | valid, fixed in words | a description of U+00A0 alone passes, since the recipe runs under `LC_ALL=C`; decision 0022 and the comment say ASCII white space |
| B04 | Low | invalid | a hard link is the file itself under a second name; Git checks none out, and the recipe reads the directory as checked out |
| B05 | Low | valid, fixed | "and nowhere else" was false: the run's lines print the bound. QM05's point 10 still cites a bound of 10 (Handed back) |
| B06 | Low | valid, fixed | decision 0022 said `diff -u` and not the two labels the recipe requires; it names them |
| B07 | Low | by plan | the suite of 48 and this section followed the checkpoint; `f7`'s link before the fix was to another file than the control's, which is what shows it was followed |

Sol ran neither the recipe nor the suite. By shell probes of its own it found that
both bash 3.2 as `sh` and dash refuse the blank values and see the link; by reading,
that a hidden entry and a dangling link are refused and that no existing control's
message changes. The suite's rerun below is what shows the last.

No later ticket expects another file under `quint/mutants/` or a linked `verify.txt`:
a search of the series README, QM04 to QM13 and T47 for either found nothing.

**Re-run.** At `26493cf9be7df4686fc6c670b5997d52331ccc7a`, the commit that holds the fixes, on a clean tree, by one
script (`ai_tmp/qm03/neon/rerun.sh`; its own output is `rerun/driver.out`, whose
first line is `commit 26493cf9be7df4686fc6c670b5997d52331ccc7a, git status --short:` with nothing after it, and whose
last is `end: git status --short:`, the same). First the whole suite, `run-all.sh`
with no argument: its two heading lines, every `===` line and its summary
(`rerun/run-all.out`). `mutants-other-file`, `bounds-link` and `header-blank` are the
three new controls:

```text
26493cf9be7df4686fc6c670b5997d52331ccc7a
git status --short:
=== empty: exit 1, 0 s, PASS
=== no-instance: exit 1, 0 s, PASS
=== second-file: exit 1, 0 s, PASS
=== stray-module: exit 1, 1 s, PASS
=== unlisted: exit 1, 0 s, PASS
=== unterminated-bound: exit 1, 1 s, PASS
=== nul-bound: exit 1, 0 s, PASS
=== hidden-file: exit 1, 0 s, PASS
=== dir-unreadable: exit 1, 0 s, PASS
=== stale-bound: exit 1, 1 s, PASS
=== no-apply: exit 1, 2 s, PASS
=== ill-typed: exit 1, 3 s, PASS
=== no-mutants: exit 1, 0 s, PASS
=== mutants-empty: exit 1, 0 s, PASS
=== instance-property: exit 1, 0 s, PASS
=== no-witness: exit 1, 1 s, PASS
=== stray-witness: exit 1, 0 s, PASS
=== qualified: exit 1, 0 s, PASS
=== witness-true: exit 1, 1 s, PASS
=== witness-other-rule: exit 1, 0 s, PASS
=== drifted: exit 1, 1 s, PASS
=== drifted-ws: exit 1, 1 s, PASS
=== edits-property: exit 1, 3 s, PASS
=== malformed-bound: exit 1, 0 s, PASS
=== no-property-header: exit 1, 2 s, PASS
=== no-such-property: exit 1, 1 s, PASS
=== other-file: exit 1, 2 s, PASS
=== mutants-file: exit 1, 0 s, PASS
=== patch-dir: exit 1, 1 s, PASS
=== mutants-subdir: exit 1, 0 s, PASS
=== mutants-other-file: exit 1, 1 s, PASS
=== bounds-link: exit 1, 0 s, PASS
=== header-blank: exit 1, 1 s, PASS
=== patch-nul: exit 1, 2 s, PASS
=== dir-link: exit 1, 0 s, PASS
=== mutants-unreadable: exit 1, 0 s, PASS
=== mutant-bad-name: exit 1, 1 s, PASS
=== mutant-from-source: exit 1, 3 s, PASS
=== from-source: exit 1, 0 s, PASS
=== canary-true: exit 1, 87 s, PASS
=== new-property: exit 1, 9 s, PASS
=== late-property: exit 1, 16 s, PASS
=== unreachable: exit 1, 29 s, PASS
=== canary-deadlock: exit 1, 10 s, PASS
=== survivor: exit 1, 161 s, PASS
=== wrong-property: exit 1, 123 s, PASS
=== deadlock: exit 1, 128 s, PASS
=== instance-replaced: exit 1, 3 s, PASS
=== green: exit 0, 127 s, PASS
red: 48 of 48 PASS, 0 FAIL; green: PASS
```

The three new controls with the line each failed on, from the same file:

```text
=== mutants-other-file: exit 1, 1 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/mutants-other-file/mutants/qm03-extra.diff is not a *.patch file: the directory holds mutants and nothing else
=== bounds-link: exit 1, 0 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/bounds-link/verify.txt is a symbolic link: the bounds are a file of ai_tmp/qm03/controls/c/bounds-link itself
=== header-blank: exit 1, 1 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/header-blank/mutants/qm03-claim-leaves-pocket-queued.patch: header line 1 gives '# mutant:' no value
```

Then the ticket's Verification script, whole, as `ai_tmp/qm03/verification.sh`, which
`cmp` shows equal to the script above at that commit. It exited 0. Its own part,
whole, the worktree's path written `<worktree>` (`rerun/verification.out`, lines 1 to
82; the rest is the output of `just check-docs`, `just check-agents` and `just check`,
which ends `All checks passed and the worktree is unchanged.`):

```text
26493cf9be7df4686fc6c670b5997d52331ccc7a
sh scripts/check-quint.sh
sh scripts/install-apalache.sh --check -- "$@"
sh scripts/install-quint-evaluator.sh --check -- "$@"
env -u APALACHE_JAR -u NODE_OPTIONS -u grpc_proxy -u http_proxy -u https_proxy -u GRPC_PROXY -u HTTP_PROXY -u HTTPS_PROXY -u BASH_ENV -u CDPATH -u JVM_ARGS -u JVM_GC_ARGS -u JAVA_TOOL_OPTIONS -u JDK_JAVA_OPTIONS -u _JAVA_OPTIONS TMPDIR="${TMPDIR:-/tmp}" PATH='<worktree>/.pixi/envs/default/lib/jvm/bin':"$PATH" tools/quint/node_modules/@informalsystems/quint/dist/src/cli.js "$@"
check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0
green: exit 0
verify-quint: quint: 1 instance, 12 properties, 3 witnesses, 2 mutants
verify-quint: pachinko_walk: max-steps 8; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
verify-quint: pachinko_walk: Canary violated (6 s, port 57889)
verify-quint: pachinko_walk: 12 properties hold for 8 steps (81 s, port 57906)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (5 s, port 58008)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (5 s, port 58021)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (5 s, port 58033)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (5 s, port 58066)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (5 s, port 58047)
verify-quint: quint: verified in 122 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
empty: exit 1
verify-quint: FAILED: ai_tmp/qm03/verify/controls/empty/pachinko.qnt: pachinko.qnt is missing
no-instance: exit 1
verify-quint: FAILED: no instance module: the model has no module named pachinko_<name>
second-file: exit 1
verify-quint: FAILED: ai_tmp/qm03/verify/controls/second-file/other.qnt is a second .qnt file in ai_tmp/qm03/verify/controls/second-file: the model is pachinko.qnt alone
hidden-file: exit 1
verify-quint: FAILED: ai_tmp/qm03/verify/controls/hidden-file/.extra.qnt is a second .qnt file in ai_tmp/qm03/verify/controls/hidden-file: the model is pachinko.qnt alone
stray-module: exit 1
verify-quint: FAILED: module qm03_stray is neither pachinko nor an instance named pachinko_<name>
unlisted: exit 1
verify-quint: FAILED: pachinko_walk is not in ai_tmp/qm03/verify/controls/unlisted/verify.txt
stale-bound: exit 1
verify-quint: FAILED: ai_tmp/qm03/verify/controls/stale-bound/verify.txt line 7 names pachinko_none, which the model does not have
unterminated-bound: exit 1
verify-quint: FAILED: ai_tmp/qm03/verify/controls/unterminated-bound/verify.txt line 7 names pachinko_none, which the model does not have
nul-bound: exit 1
verify-quint: FAILED: ai_tmp/qm03/verify/controls/nul-bound/verify.txt holds a NUL byte, which no row may hold
no-apply: exit 1
verify-quint: FAILED: ai_tmp/qm03/verify/controls/no-apply/mutants/qm03-control.patch does not apply
ill-typed: exit 1
verify-quint: FAILED: qm03-control does not typecheck: an error, not a catch
survivor: exit 1
verify-quint: FAILED: qm03-control: survives: OneActiveLeasePerPocket held for 8 steps
# property: OneActiveLeasePerPocket
wrong-property: exit 1
verify-quint: FAILED: qm03-claim-leaves-pocket-queued: survives: UniquePocketPosition held for 8 steps
no-mutants: exit 1
verify-quint: FAILED: no mutant in ai_tmp/qm03/verify/controls/no-mutants/mutants: it does not exist
mutants-empty: exit 1
verify-quint: FAILED: no mutant in ai_tmp/qm03/verify/controls/mutants-empty/mutants: it holds no *.patch file
           leases: state.leases.append({ pocket: pocket, consumer: consumer, status: LeaseActive }),
-          pockets: state.pockets.setBy(pocket, p => { ...p, status: PocketLeased }),
make-controls: built 16 controls in ai_tmp/qm03/verify/controls
canary-true: exit 1
verify-quint: FAILED: pachinko_walk: Canary was not violated
new-property: exit 1
verify-quint: FAILED: pachinko_walk: violated on the unchanged model: ScratchFalse
verify-quint: FAILED: pachinko_walk: violated on the unchanged model: ScratchFalse
late-property: exit 1
verify-quint: FAILED: pachinko_walk: violated on the unchanged model: ScratchLate
verify-quint: FAILED: pachinko_walk: violated on the unchanged model: ScratchLate
instance-property: exit 1
verify-quint: FAILED: ScratchInstance in an instance (pachinko_walk): an instance holds its import of pachinko and lower-case helpers only, and the lists are read from pachinko alone, so the recipe would never name it
verify-quint: FAILED: ScratchInstance in an instance (pachinko_walk): an instance holds its import of pachinko and lower-case helpers only, and the lists are read from pachinko alone, so the recipe would never name it
no-witness: exit 1
verify-quint: FAILED: ReleaseRequeuesPocket has no witness: the model lacks witness_ReleaseRequeuesPocket
stray-witness: exit 1
verify-quint: FAILED: witness_Nothing names no rule: Rule has PullClaimsFrontPocket PullFindsNoPocket ReleaseRequeuesPocket
witness-true: exit 1
verify-quint: FAILED: witness_ReleaseRequeuesPocket is not fired.contains(ReleaseRequeuesPocket): the README's witness is that and nothing else, so that reaching it shows the rule fired
witness-other-rule: exit 1
verify-quint: FAILED: witness_PullFindsNoPocket is not fired.contains(PullFindsNoPocket): the README's witness is that and nothing else, so that reaching it shows the rule fired
unreachable: exit 1
verify-quint: FAILED: pachinko_walk: witness_PullFindsNoPocket was not reached within 2 steps
drifted: exit 1
verify-quint: FAILED: ai_tmp/qm03/verify/controls/drifted/mutants/qm03-claim-leaves-pocket-queued.patch does not apply
verify-quint: FAILED: ai_tmp/qm03/verify/controls/drifted/mutants/qm03-claim-leaves-pocket-queued.patch does not apply
edits-property: exit 1
verify-quint: FAILED: changes the property it names: OneActiveLeasePerPocket
instance-replaced: exit 1
verify-quint: FAILED: changes the instance pachinko_walk: a mutant edits module pachinko and, in an instance, the values of its constants alone, so that the property it names is the one the pass checked
deadlock: exit 1
verify-quint: FAILED: qm03-control: not a counterexample to OneActiveLeasePerPocket: reached a deadlock
verify-quint: FAILED: qm03-control: not a counterexample to OneActiveLeasePerPocket: reached a deadlock
```

Claims H and J and the three local totals, since the fixes changed both scripts
(`rerun/h.out`, `rerun/j.out`, `rerun/timed-<n>.out`). The driver's lines for them,
whole: inside the denial the loopback control passes, both `curl` commands fail and
the recipe passes; `j.sh` exits 0; and the three totals are 120 s, 124 s and 125 s.

```text
== 3. claim H
sandbox-exec exit 0
loopback: port 59149 received loopback-ok
exit 0
curl: (6) Could not resolve host: static.rust-lang.org
exit 6
curl: (7) Failed to connect to 1.1.1.1 port 443 after 0 ms: Couldn't connect to server
exit 7
verify-quint: quint: verified in 128 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
exit 0
== 4. claim J
j.sh exit 0
== 5. three timed runs
run 1 exit 0
verify-quint: quint: verified in 120 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
real 120.11
run 2 exit 0
verify-quint: quint: verified in 124 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
real 123.83
run 3 exit 0
verify-quint: quint: verified in 125 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
real 124.54
end: git status --short:
```

Claim J's probe after its run, from `rerun/j.out`; the positive controls before it
read as they do under Claim J. `find` prints nothing, and neither `diff` does:

```text
== after the run
$ find . -cnewer ai_tmp/qm03/marker ! -path . ...(step 7 exclusions)
exit 0
$ /bin/ls -A >| ai_tmp/qm03/root.now
exit 0
$ sed '/^_apalache-out$/d' ai_tmp/qm03/root.now >| ai_tmp/qm03/root.now.f
exit 0
$ diff ai_tmp/qm03/root.before.f ai_tmp/qm03/root.now.f
exit 0
$ git status --porcelain --untracked-files=all >| ai_tmp/qm03/status.after
exit 0
$ diff ai_tmp/qm03/status.before ai_tmp/qm03/status.after
exit 0
```

CI's run on the pushed commit is not quoted here: this record is what the push
carries.

### Time budget

**Locally, the pass alone** (step 2, at `dc4ad8e7af3341d1991792c607b7bef404695eac`; `ai_tmp/qm03/probes/pass-<n>.meta`):
22 s at 6 steps, 111 s at 8 and 530 s at 10, each exit 0. At 10 the pass alone broke
point 8's limit of 5 minutes, so 12 was not run (Departures) and ruling 1 set 8.

**Locally, the whole recipe** at 8 steps:

| Run | Commit | Total |
| --- | --- | --- |
| step 7, three timed runs (`ai_tmp/qm03/rerun-055d870.out`) | `055d8706b29d5d62214eb9d82546f6a384781969`, the record's two files uncommitted | 119 s, 123 s, 120 s (`real` 119.32, 122.50, 119.70) |
| claim H's run, under the network denial (same file) | `055d8706b29d5d62214eb9d82546f6a384781969`, the same | 131 s |
| claim J's run (same file) | `055d8706b29d5d62214eb9d82546f6a384781969`, the same | 129 s |
| Verification's green run (`ai_tmp/qm03/verify/green.log`) | `055d8706b29d5d62214eb9d82546f6a384781969` | 124 s |
| the control suite's green run, with a listener on 8822 (`ai_tmp/qm03/run-all-final.out`) | `055d8706b29d5d62214eb9d82546f6a384781969` | 126 s |

An earlier set of three timed runs, at `dc4ad8e7af3341d1991792c607b7bef404695eac` with uncommitted changes before
checkpoint 3's fixes, took 140 s, 138 s and 143 s; the runs above supersede it. The
three timed runs at the work commit (`ai_tmp/qm03/rerun-055d870.out`, lines 125 to
172):

```text
...
### Timed run 1
verify-quint: quint: 1 instance, 12 properties, 3 witnesses, 2 mutants
verify-quint: pachinko_walk: max-steps 8; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
verify-quint: pachinko_walk: Canary violated (6 s, port 54527)
verify-quint: pachinko_walk: 12 properties hold for 8 steps (79 s, port 54542)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (5 s, port 54644)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (5 s, port 54662)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (5 s, port 54674)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (5 s, port 54687)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (5 s, port 54699)
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
verify-quint: quint: verified in 119 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
real 119.32
user 11.95
sys 1.71
run 1 exit 0
### Timed run 2
verify-quint: quint: 1 instance, 12 properties, 3 witnesses, 2 mutants
verify-quint: pachinko_walk: max-steps 8; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
verify-quint: pachinko_walk: Canary violated (5 s, port 54718)
verify-quint: pachinko_walk: 12 properties hold for 8 steps (82 s, port 54731)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (5 s, port 54839)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (5 s, port 54855)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (6 s, port 54868)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (5 s, port 54881)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (5 s, port 54893)
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
verify-quint: quint: verified in 123 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
real 122.50
user 12.22
sys 1.84
run 2 exit 0
### Timed run 3
verify-quint: quint: 1 instance, 12 properties, 3 witnesses, 2 mutants
verify-quint: pachinko_walk: max-steps 8; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
verify-quint: pachinko_walk: Canary violated (6 s, port 54910)
verify-quint: pachinko_walk: 12 properties hold for 8 steps (79 s, port 54925)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (5 s, port 55028)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (5 s, port 55045)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (5 s, port 55059)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (4 s, port 55071)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (5 s, port 55083)
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
verify-quint: quint: verified in 120 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
real 119.70
user 11.91
sys 1.71
run 3 exit 0
```

**In CI.** Run `https://github.com/BiscuitBin/pachinko/actions/runs/46617175029`, job
`quint`, for the draft pull request: the job checked out `refs/remotes/pull/60/merge`.
It tested the merge commit `25060c4d0c90a21a8f3e6341918a0b7c9ce6dfb2`, "Merge 055d8706b29d5d62214eb9d82546f6a384781969 into dc4ad8e7af3341d1991792c607b7bef404695eac", whose tree is the
work commit's, since `base` is the work commit's parent. The job took 3 min 36 s,
09:30:42Z to 09:34:18Z, by the run's job and step timings on GitHub, which were read
from the run and not saved under `ai_tmp/`; the job's saved log starts at
09:30:43.49Z and its last line is at 09:34:15.26Z, which agree. The steps, by those
timings:

| Step | Duration |
| --- | --- |
| the setup action | 66 s |
| `just install-quint` | 1 s |
| `just install-apalache` | 3 s |
| `just install-quint-evaluator` | under 1 s |
| `just verify-quint` | 137 s, 09:31:55Z to 09:34:12Z |
| `just check-clean` | 1 s |

The step boundaries in the job's log (`ai_tmp/qm03/ci-quint.log`, the third
tab-separated field of each line, which holds GitHub's timestamp and the line; cut):

```text
2026-12-01T09:30:44.0186972Z Complete job name: quint
2026-12-01T09:30:44.0755390Z ##[group]Run actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1
2026-12-01T09:30:45.3240447Z HEAD is now at 25060c4 Merge 055d8706b29d5d62214eb9d82546f6a384781969 into dc4ad8e7af3341d1991792c607b7bef404695eac
2026-12-01T09:30:46.6014024Z ##[group]Run ./.github/actions/setup
2026-12-01T09:30:50.5900242Z ##[group]Run just install-toolchain
2026-12-01T09:31:04.6267593Z ##[group]Run just install-tools
2026-12-01T09:31:04.7035817Z ##[group]Run just sync
2026-12-01T09:31:06.3803290Z ##[group]Run just install-hooks
2026-12-01T09:31:51.8723810Z ##[group]Run just install-quint
2026-12-01T09:31:52.9873636Z ##[group]Run just install-apalache
2026-12-01T09:31:55.0947035Z ##[group]Run just install-quint-evaluator
2026-12-01T09:31:55.5758354Z ##[group]Run just verify-quint
2026-12-01T09:34:12.9352901Z ##[group]Run just check-clean
2026-12-01T09:34:13.0251294Z The Git worktree is clean.
2026-12-01T09:34:13.0380297Z Post job cleanup.
2026-12-01T09:34:15.2558882Z Cleaning up orphan processes
```

The recipe's whole output in the job, the same field of every line holding
`verify-quint:` (eleven lines, as the reads under Base and branch count):

```text
2026-12-01T09:31:59.0263415Z verify-quint: quint: 1 instance, 12 properties, 3 witnesses, 2 mutants
2026-12-01T09:31:59.0266100Z verify-quint: pachinko_walk: max-steps 8; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
2026-12-01T09:32:06.5594235Z verify-quint: pachinko_walk: Canary violated (7 s, port 52333)
2026-12-01T09:33:40.0649158Z verify-quint: pachinko_walk: 12 properties hold for 8 steps (94 s, port 40825)
2026-12-01T09:33:46.2293661Z verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (6 s, port 34759)
2026-12-01T09:33:53.1989568Z verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (7 s, port 56183)
2026-12-01T09:33:59.7918690Z verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (6 s, port 45383)
2026-12-01T09:34:06.2888617Z verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (7 s, port 40761)
2026-12-01T09:34:12.9193657Z verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (6 s, port 33277)
2026-12-01T09:34:12.9205071Z verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
2026-12-01T09:34:12.9279296Z verify-quint: quint: verified in 137 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
```

The recipe's own total is 137 s, at or under 5 minutes, and the job's 3 min 36 s
leaves about 16 minutes of head-room against `timeout-minutes: 20`. CI ran the recipe
in 137 s against 119 s to 131 s locally at the work commit, and its pass in 94 s
against 79 s to 89 s in those local runs, so the runner was somewhat slower than this
machine for the pass, and the head-room above still holds. `check-clean` then
printed `The Git worktree is clean.`.

### Departures

Step 4's replacements in this ticket, at `base`
`dc4ad8e7af3341d1991792c607b7bef404695eac`, each with the ruling that made it (old →
new). Additions with no old line are listed last.

- The pass at 12 steps was not run (ruling 8). At 10 the pass alone broke point 8's
  limit, so 12 could not fit. Point 3 says so.
- Goal (ruling 6): "a listener on port 8822 before or after a run" → "a listener on
  the run's own port before or after it".
- Point 1 (ruling 3): "is the run that would report one, if Apalache reports deadlocks
  at all under the configuration Quint builds: claim F settles that." → "reports a
  deadlock only as claim F found: Apalache 0.62.4 reported one when every path was
  stuck, and printed `[ok]` on a copy where a stuck state is reachable and other paths
  go on. The model's freedom from deadlock rests on reading `step` (README, "Every
  step is total"; ruling 3, recorded in decision 0022)."
- Point 2 (ruling 5): "A patch deleted by a later change leaves the recipe green with
  one mutant fewer." → "…with one mutant fewer, unless it was the last: zero mutants
  fails the recipe (ruling 5)."
- Point 3 (ruling 1): "Today that is the single line `pachinko_walk max-steps=10`." →
  "Today that is the single line `pachinko_walk max-steps=8` (ruling 1)."
- Point 3 (ruling 1): "`--max-steps` for `pachinko_walk`: 10, the CLI's default
  (`cli.js`, line 353), always written out. Step 2 measures 6, 8, 10 and 12. If 10
  does not fit point 8's head-room, the answer is the largest measured bound that
  does, and never less than the deepest witness's depth plus two." → "`--max-steps`
  for `pachinko_walk`: 8, always written out (ruling 1). Step 2 measured the pass at
  6, 8 and 10 steps; at 10 it alone broke point 8's limit, and 12 was not run
  (Departures). The rule stays: the largest measured bound that fits point 8's
  head-room, and never less than the deepest witness's depth plus two."
- Point 4 (ruling 6): "Before anything else, and again before every run, a probe
  connects to port 8822 on each address `localhost` resolves to, and on `127.0.0.1`
  and `::1`. Any answer fails the recipe, naming the listener if `lsof` is present." →
  "Before every run the script picks a free loopback port P from the OS (a bind to
  port 0) and probes it on each address `localhost` resolves to, and on `127.0.0.1`
  and `::1`; busy or inconclusive fails the recipe, naming the listener if `lsof` is
  present. P is picked afresh for each run, and an assigned 8822 is refused, so the
  recipe never uses 8822."
- Point 4 (ruling 6): "its log must hold `No running Apalache server found,
  launching...` and `Started Apalache server on pid=`, and must not hold `Connecting
  with existing Apalache server`" → "its log must hold exactly one each of `No running
  Apalache server found, launching...`, `Launching Apalache server on localhost:<P>`,
  `Started Apalache server on pid=<n>` and Apalache's `The Apalache server is running
  on port <P>. Press Ctrl-C to stop.`, and no `Connecting with existing Apalache
  server`".
- Point 4 (ruling 2): "After every run the recipe waits up to ten seconds for the port
  to be free, and fails if it is not." → "After every run, whatever its outcome and
  before its log is read, the recipe waits for the port to be free against one
  monotonic deadline ten seconds away, and fails if it is not; a probe that ends after
  the deadline does not count as free."
- Point 4 (ruling 6): "It never passes `--server-endpoint`, `--apalache-config`,
  `--backend` or `--random-transitions`, and it never kills a process." → "It passes
  `--server-endpoint=localhost:<P>` and never `--apalache-config`, `--backend` or
  `--random-transitions`, and it never kills a process."
- Point 4 (ruling 6): "A server left by an interrupted run is found by the next run's
  first probe; the message prints the listener and says to stop it by hand, because
  the recipe cannot tell its own leftover from another worktree's live run." → "A
  server left by an interrupted run keeps its own port, which no later run probes, so
  nothing finds it (Open points, "A leftover server")."
- Point 4 (ruling 7): "The pages say the recipe is never run in two worktrees at
  once." → "The pages say a `just quint verify` by hand uses 8822 and is never run in
  two worktrees at once; the recipe needs no such rule."
- Point 4 (ruling 6): "A listener that binds the port after the probe and before the
  spawned server does can answer that connection, and if it is gone again before the
  next probe, every line and every probe above is satisfied." → "A listener that binds
  P after the probe and before the spawned server does can answer that connection, and
  if it is gone again before the wait after the run, every line and every probe above
  is satisfied: Apalache's line does not narrow this, since the spawned server prints
  it before it binds."
- Point 4 (ruling 6): "Alternative: a machine-wide lock directory held for the whole
  recipe, which closes the race between two worktrees and leaves a stale lock after a
  kill. Rejected: a `--server-endpoint` on a free port, which shared rule 10 forbids."
  → "Ruled at step 4 (ruling 6): a `--server-endpoint` on a free port per run, shared
  rule 10 amended to allow it; the lock is moot."
- Point 5 (ruling 2): "`git apply` takes no fuzz." → "`git apply` takes no fuzz. It and
  `git apply --numstat` run with Git's system, global and environment configuration
  neutralised and `apply.whitespace=nowarn` and `apply.ignoreWhitespace=no` set, since
  a developer's configuration made a drifted patch apply."
- Point 7 (ruling 6): "The first port probe, then the static checks, so a busy port or
  a broken list or patch fails in seconds" → "The static checks first, so a broken list
  or patch fails in seconds; each run then probes the port it picked. The static
  checks".
- Point 7 (ruling 6): the shape's "`--max-steps=<n> --verbosity=4 <property flags>`" →
  "`--max-steps=<n> --verbosity=4 --server-endpoint=localhost:<P> <property flags>`".
- Point 7 (ruling 2): "A second cross-mark line in it is a real property violated on
  the unchanged model, and the recipe says which." → "A cross-mark line naming any
  property other than `Canary` is a real property violated on the unchanged model, and
  the recipe names each such property on its FAILED line, whether or not `Canary` is
  marked too: a property false in the first state is marked alone, because the trace
  stops at State 0, where `Canary` holds. The command line's property count must equal
  the helper's, the roster is printed from the command line, and Apalache's `State 0:
  Checking <k> state invariants` line must carry the count the command line carried:
  the properties for the pass, one more (`Canary`) for the canary run."
- Point 10 (ruling 6): the row "Something answers on port 8822 | `port 8822 is in
  use`, the listener, and the advice of point 4" → three rows: "No port could be picked
  | `could not pick a free port`", "The run's port is taken before its run |
  `port <P>, just assigned by the OS, is in use`, the listener", "The probe cannot
  tell | `could not tell whether port <P> is free`".
- Point 10 (ruling 6): "`did not start its own Apalache server`" → "`did not start its
  own Apalache server on localhost:<P>`".
- Point 10 (ruling 2): "`violated on the unchanged model`, and each cross-mark line" →
  "`violated on the unchanged model: <names>`, the names on the FAILED line, and each
  cross-mark line".
- Point 10 (ruling 2): "`not a counterexample to <property>`" → "`not a counterexample
  to <property>`, ending `: reached a deadlock` on the FAILED line when the log says
  so".
- Claim 8's check (rulings 6 and 9): "…; step 6: the control "port busy"" → "…; the
  recipe never uses 8822, so its runs say nothing of this claim; Verification's green
  control runs the recipe with a listener on 8822 (ruling 9)".
- Files touched, `docs/how-to/work-with-the-specs.md` (ruling 7): "never two worktrees
  at once" → "a `just quint verify` by hand uses 8822, so never two at once across
  worktrees; the recipe picks its own port".
- Files touched, `docs/explanation/security-model.md` (ruling 6): "what the recipe does
  about a server on `localhost:8822`" → "that the recipe never uses 8822 and runs each
  `verify` on a free port of its own".
- Files touched, `AGENTS.md` (ruling 7): "`just verify-quint` in the same-change rule
  QM02 wrote" → "…; and the line of ruling 7 on by-hand runs and the recipe's own
  port".
- Shared rule 10 (ruling 6): "Before any `verify`, show that nothing is listening on
  `localhost:8822`; never pass `--server-endpoint`; never run a `verify`, or any other
  `just quint` command that needs the evaluator, while `just install-apalache` or
  `just install-quint-evaluator` runs or while another worktree verifies. A `verify`
  talks to its own server over the loopback interface" → "Before any `verify` run by
  hand, show that nothing is listening on `localhost:8822`; never pass a
  `--server-endpoint` other than `verify-quint`'s own `localhost:<free port>`; never
  run a `verify`, or any other `just quint` command that needs the evaluator, while
  `just install-apalache` or `just install-quint-evaluator` runs; and never run a
  `verify` by hand while another worktree runs one by hand. `just verify-quint` picks
  and probes a free port of its own for each run (QM03, ruling 6). A `verify` talks to
  an Apalache server over the loopback interface", the same in the README and QM04 to
  QM13.
- Step 3 (ruling 4): "The recipe reaches a witness and never reads its body (Open
  points, "A witness that is true for another reason")." → "The helper refuses any
  other body (ruling 4)."
- Step 6 (ruling 9): the row "Port busy | a listener on 8822, on `quint` itself |
  `port 8822 is in use`" deleted.
- Step 6 (ruling 4): the row "An unreachable witness | script:
  `witness_ReleaseRequeuesPocket`'s body replaced by `false`, which leaves every
  guard, action and property as it was | `witness_ReleaseRequeuesPocket was not
  reached`" → "An unreachable witness | script: the copy's `verify.txt` bound set to 2,
  below `witness_PullFindsNoPocket`'s depth of 3; the model untouched |
  `witness_PullFindsNoPocket was not reached within 2 steps`".
- Step 6 (rulings 4, 5, 2 and 12): twelve rows added, so the table holds thirty-seven:
  a witness that is always true, a witness of another rule, a drift a lax Git
  configuration accepts, no mutants, an empty `mutants/`, a `mutants` that is a file,
  an unreadable `mutants/`, a directory named like a patch, a mutant name with a
  newline, a mutant taking from another file, a model taking from another file, and a
  canary run that deadlocks.
- Step 6 (ruling 4): "An unreachable witness is built from the witness and not from
  the rule's guard:" → "An unreachable witness is built from the bound, not from the
  witness's body, which the helper now checks, nor from the rule's guard:".
- Step 6 (ruling 9): "Two failing branches have no row, because neither can be
  produced without a race: a run whose log lacks Quint's spawn lines, and a port still
  busy ten seconds after a run. Checkpoint 2 reads both branches in the script
  instead" → "Seven failing branches have no row, because none can be produced without
  a race, an OS failure or a test hook:", the seven listed with their reasons, then
  "Checkpoint 2 reads all seven branches in the script instead".
- Step 7 (ruling 6): "With the port free, run `just verify-quint` under a denial that
  blocks the external network and allows loopback" → "Run `just verify-quint` under a
  denial that blocks the external network and allows loopback on every port".
- Step 7 (ruling 8): "save the listing with `ls -A >| ai_tmp/qm03/root.before`. Then
  its positive control, still before the run: `ls -A | diff ai_tmp/qm03/root.before -`
  exits 1 …" → each side saved through `/bin/ls -A` to its own file, `_apalache-out`
  dropped from both with `sed`, and the files compared with `diff`, never through a
  pipe. "Then run `just check-clean`, which shows Git's view." → "Then compare
  `git status --porcelain --untracked-files=all` with its copy from before the run,
  each side saved to a file by its own command and the files compared with `diff`,
  never through a pipe; `just check-clean` runs after step 12's commit."
- Step 10 (rulings 6 and 7): "the connection is not tied to the spawned process, and
  two worktrees must not verify at once" → "the connection is not tied to the spawned
  process; a server an interrupted run leaves is found by no later run; and two
  `just quint verify` runs by hand never run at once across worktrees".
- Acceptance (rulings 9, 4 and 5): "Each of the twenty-six controls of step 6 makes
  the recipe exit non-zero with the stated message, each quoted with its exit status.
  The late property is reported after the line `Canary violated`." → "Each of the
  thirty-seven red controls of step 6 (twenty-four in Verification's script, thirteen
  in step 6 alone) makes the recipe exit 1 with the stated message, each quoted with
  its exit status. The late property is reported after the line `Canary violated`, and
  named on the FAILED line."
- Acceptance (rulings 6 and 9): "Every `verify` the recipe ran logged that Quint
  started its own server, with the proxy variables unset by the recipe or by the
  script, and the port was free before and after each, shown by the recipe's output
  and by the "port busy" control." → "Every `verify` the recipe ran used a port the OS
  had just assigned, passed as `--server-endpoint=localhost:<P>`, and logged Quint
  launching a server there and the spawned Apalache's start-up line for P, with the
  proxy variables unset by the recipe or by the script; the port was free before and
  after each, shown by the recipe's output; and the green run passed with a listener
  on 8822."
- Acceptance (ruling 8): "`git status --short` lists nothing the run made; and
  `just check-clean` passes." → "`git status --porcelain --untracked-files=all` is the
  same before and after the run; and `just check-clean` passes after step 12's
  commit."
- Acceptance (ruling 10): "Each claim, 1 and 7 to 12 and A to L" → "…A to M".
- Verification (rulings 9 and 8): the block "# The port: with a listener on 8822 the
  recipe must refuse before any run." and the green block after it → one green block
  run with a listener on 8822 under an `EXIT` trap. It pins the first line, the bound
  and roster line, the canary, pass, witness and `caught by` lines, seven run lines
  ending `, port <P>)` and none ending `port 8822)`, and the last line.
- Verification (ruling 8): `refuses` "`then exit 1; fi`" → it records the status,
  prints `<name>: exit <status>` and asserts 1.
- Verification (rulings 5 and 12): the no-mutants and mutants-empty controls added
  after the wrong-property control.
- Verification (rulings 4, 8 and 12): "grep -F 'ScratchFalse'
  "$controls/new-property.log"" and the same for `ScratchLate` → each read from its
  `.failed` file. "refuses unreachable 'was not reached'" → "refuses unreachable
  'witness_PullFindsNoPocket was not reached within 2 steps'". "refuses deadlock 'not a
  counterexample'" → "… 'not a counterexample to OneActiveLeasePerPocket'" plus a grep
  of `reached a deadlock`. Added: `witness-true`, `witness-other-rule`, and a grep
  naming the drifted patch.
- Verification's prose (ruling 9): "The first `just verify-quint` after the listener
  and every `refuses` line are the red tests; `green.log` is the green one." → "The
  green run, made with a listener on 8822, is both the green test and ruling 9's
  control that 8822 does not disturb the recipe; every `refuses` line is a red test,
  and prints its exit status." The sentences on the listener's traps and on the
  mutants-empty listing were added after it.
- Verification's prose (ruling 3): "If claim F found that the deadlock mutant
  survives, the last `refuses` reads `survives`, and Departures says so." deleted:
  claim F found the deadlock reported.
- Verification's prose (ruling 9): "Step 6 holds the five controls this script leaves
  out" → "…the thirteen controls…".
- Open points (ruling 9): "Two branches without a control" → "Seven branches without
  a control", naming the seven.
- Open points (ruling 3): "If claim F finds that Apalache reports no deadlock … The
  maintainer decides at step 4's **Stop**, with claim F's output, whether that is
  enough or whether a later ticket sets Apalache's deadlock option." → "Claim F found
  that Apalache 0.62.4 reports a deadlock when every path is stuck and prints `[ok]`
  when a stuck state is reachable while other paths go on; the deadlock control reads
  `reached a deadlock`. Ruled (ruling 3): the model's freedom from deadlock rests on
  reading `step` (README, "Every step is total"), recorded in decision 0022; no new
  check."
- Open points (ruling 4): "A witness that is true for another reason" → "Closed by
  ruling 4: the helper refuses any body but `fired.contains(<Rule>)`; the unreachable
  control lowers the bound instead."
- Open points (ruling 6): "The lock of point 4 would close the race between worktrees.
  The maintainer decides at step 4." → "Ruled (ruling 6): each run takes a port the OS
  assigns, so two worktrees' recipes do not share a fixed port; the lock is moot. Two
  runs can still be assigned the same port, and then meet through point 4's race,
  which stays open. By-hand runs on 8822 stay one at a time (ruling 7)."
- Open points (rulings 6 and 8): "the recipe's refusal of a busy port is what keeps
  the case out. The maintainer decides whether one probe, against a server started by
  hand from this worktree's stamped install, is worth an exception." → "the recipe
  never uses 8822, so it never meets such a server; no exception (ruling 8)."
- Open points (ruling 5): "The maintainer decides at step 4." (A deleted mutant) →
  "Ruled (ruling 5): the directory is the set, and zero mutants fails the recipe."
- Open points (ruling 6): "locally the trap cleans up after an interrupt and the next
  run's probe finds a leftover server." → "locally the trap cleans up the temporary
  directory after an interrupt; a server the run spawned may be left on its own port,
  which no later run probes (Open points, "A leftover server")."
- Open points (ruling 7): "The maintainer decides at step 4; until then the row in
  Files touched adds the recipe's name only." → "Ruled (ruling 7): `AGENTS.md` says a
  by-hand `just quint verify` uses 8822, never two at once across worktrees, and that
  the recipe picks its own port."
- Added, with no old line:
  - claim M's row (ruling 10);
  - point 2's sentence on how the helper reads `mutants/` (ruling 12);
  - point 6's bullets on `from` sources, the witness body and source order (rulings
    2 and 4);
  - point 10's rows for a witness body, a `from` source, no mutant, an unreadable
    `mutants`, a non-regular entry, an invalid name, the port after a run, the
    property-argument count, the state-invariant count and a canary run that errors
    (rulings 2, 4, 5, 6 and 12);
  - the Open point "A leftover server" (ruling 6).

Checkpoint 2's replacements, from rulings 13 to 15 and the verdicts of its two triage
rounds (`ai_tmp/review/QM03-2/verdicts.md` and `verdicts-2.md`), old → new:

- Point 3 (QM03-C02/B02 and R2-C05/B02): "It fails on a malformed line, a name given
  twice, an instance of the model with no line, and a line whose module the model does
  not have." → "…, a line whose module the model does not have, and a NUL byte
  anywhere in the file, which `read` would drop with the rest of its row; a last line
  with no newline is read like any other."
- Point 6 (QM03-C03/B06): "and so does a second `.qnt` file in the directory;" → "and
  so does a second `.qnt` file in the directory, a hidden one included, which the
  helper finds with `os.scandir`, as it reads `mutants/`;".
- Point 11 (ruling 13): "`^tickets/.*\.md$`. `typos` reads" → "`^tickets/.*\.md$`.
  `editorconfig-checker` v3.11.3 already skips `\.patch$` by default, so `just lint`
  never reports a patch, and the `.editorconfig` section is for editors (ruling 13).
  `typos` reads".
- Step 5 (ruling 13): "Red first (claim K): `just lint` fails on a patch; quote the
  lines `editorconfig-checker` reports. `just fix` changes a patch …; restore it from
  the saved copy." → "Red first (claim K): `just fix` changes a patch …; `just lint`
  reports no patch, since `editorconfig-checker` v3.11.3 skips `\.patch$` by default
  (ruling 13), so claim K's lint half is false; restore the patch from the saved
  copy."
- Step 6 (QM03-C06/B10 and R2-C03/B06): "Checkpoint 2 reads all seven branches in the
  script instead" → a second list of further branches with no row, read and not run,
  then "Checkpoint 2 reads all of these branches in the script instead".
- Acceptance (QM03-C06 and R2-C05): "Each of the thirty-seven red controls of step 6
  (twenty-four in Verification's script, thirteen in step 6 alone)" → "Each of the
  forty-two red controls of step 6 (twenty-eight in Verification's script, fourteen
  in step 6 alone)".
- Acceptance (ruling 13): "before point 11's two edits `just lint` failed on them, as
  step 5 quotes." → "before the `.pre-commit-fix.yaml` exclusion `just fix` rewrote a
  blank context line, as step 5 quotes."
- Claim K's check (ruling 13): "before point 11's two edits and after |" → "before
  point 11's two edits and after. Outcome: the fixer half holds; the lint half is
  false, since `editorconfig-checker` v3.11.3 skips `\.patch$` by default (ruling
  13) |".
- Verification's prose: "Step 6 holds the thirteen controls this script leaves out"
  → "…the fourteen controls…".
- Open points (QM03-C06/B10 and R2-C03/B06): "Seven branches without a control" →
  "Branches without a control", naming step 6's two lists.
- Added, with no old line:
  - point 2 item 6's rule that a mutant may edit module `pachinko` and the values of
    an instance's constants, and nothing else, failing with
    `changes the instance <name>` (ruling 15; QM03-C01 and R2-C01/B01);
  - point 4's sentences on an address off loopback, the probe's deadline and a late
    result (QM03-C04, C05/B04 and R2-C06/B04), and on
    `GRPC_NODE_USE_ALTERNATIVE_RESOLVER` (QM03-R2-B03);
  - point 10's rows for a NUL byte in `verify.txt`, a model directory that cannot be
    read, and a mutant that edits an instance beyond its constants' values;
  - step 6's rows for a hidden second file, an unreadable directory, an unterminated
    bound, a NUL in a bound and a mutant that replaces its instance, so the table
    holds forty-two;
  - Verification's hidden-file, unterminated-bound, nul-bound and instance-replaced
    controls, and the sentence on their positive controls;
  - Design rulings 13 to 15, and the Open points "The state-invariant count" (ruling
    14) and "Two lookups of `localhost`" (QM03-R2-B03).

Checkpoint 3's fixes in this ticket (`ai_tmp/review/QM03-3/verdicts.md`), old → new:

- Acceptance (QM03-C01, C02, BREAKAGE-03): "Each of the forty-two red controls of
  step 6 (twenty-eight in Verification's script, fourteen in step 6 alone)" → "Each of
  the forty-five red controls of step 6 (twenty-eight in Verification's script,
  seventeen in step 6 alone)"; Verification's prose: "Step 6 holds the fourteen
  controls" → "…the seventeen controls…".
- Verification (BREAKAGE-04): `test "$(tail -c 1 …)" = 8` and
  `test "$(od -An -c … | grep -o '\\0' | wc -l | tr -d ' ')" = 2` → one `python -c`
  read each, so a failed read stops the script; the prose sentence ending "a failed
  `tail` or `od` leaves the test with the wrong text and stops the script" → "each is
  one command, not a pipeline, so a failed read exits non-zero and stops the script".
- Verification (QM03-C03): `grep -F 'Canary violated' "$controls/late-property.log"`
  → an `awk` that exits 0 only if `Canary violated` comes before the first
  `verify-quint: FAILED:` line; the prose sentence on the late-property control says
  so.
- Verification (BREAKAGE-05): after `git rev-parse HEAD`, `status=$(git status
  --short)` and `test -z "$status"`, with a prose sentence.
- Added, with no old line: point 2's refusal of any entry of `mutants/` that is not a
  regular file, a subdirectory included (BREAKAGE-03); point 5's NUL refusal
  (QM03-C02); point 9's refusal of a directory that is a symbolic link (QM03-C01);
  point 10's rows for a NUL byte in a patch and a symbolic-link directory, and its row
  "A `.patch` entry that is not a regular file" → "An entry of `mutants/` that is not
  a regular file, a subdirectory included"; step 6's rows for a subdirectory of
  `mutants/`, a NUL in a patch's header and a symbolic-link directory; step 6's
  read-not-run entry for the patch NUL check's two OS-failure lines.
- Open points, "A server already running" (BREAKAGE-06): "the recipe never uses 8822,
  so it never meets such a server; no exception (ruling 8)." → "The recipe never uses
  8822, so it never meets a server there, and a listener already on its own port fails
  the probe before the run; only point 4's race lets a run meet a server it did not
  start. No exception (ruling 8)."

Departures found in the run, beside the replacements above:

- **Claim F differs** in its second half: a `step` stuck on one path while other paths
  go on passes with `[ok]`, so a pass reports a deadlock only when every path is stuck
  (Claims). Ruling 3 rests freedom from deadlock on reading `step`.
- **Claim K's lint half is false**: `editorconfig-checker` v3.11.3 skips `\.patch$` by
  default, so the red half was shown for the fixer only (ruling 13).
- **The pass at 12 was not run** (the first item above, ruling 8).
- **The `Justfile`'s "Not a gate" edit is a no-op**: the `quint` recipe's comment
  already says "Not a gate (decision 0021)" (ruling 8).
- **The recipe passes `--server-endpoint=localhost:<P>`**, a port the OS assigns afresh
  for each run, where the ticket as drafted forbade the flag (ruling 6, which amended
  shared rule 10 and decision 0021).
- **`double/tests/test_rules.py` is rewritten by every `just fix`**: at `base` it ends
  with two newlines, and `end-of-file-fixer` strips one. `just check` does not catch it.
  The file is not this ticket's; each run's change was put back with `git checkout`,
  and it is handed back.
- **Markdownlint findings fixed in this ticket at step 5**, by the lead's leave: the
  MD038 code span with leading spaces at line 1437 of the file as it then stood, reworded as "a line of two spaces,
  the cross mark, a space and `Canary`", and the MD033 span wrapped with `<P>` at the
  start of a line at 1565 to 1567, rewrapped. Until then `just lint` and `just fix`
  stopped before their untracked passes, so step 5 ran those passes as their own
  recipes (`build.md`, departure 2).
- **Control counts.** `ai_tmp/qm03/controls/run-all.sh` runs 45 red controls and 1
  green; Verification's script runs 28 red controls through `refuses` and its green
  run, and step 6's other 17 run in the suite alone.
- **Claims H and J and the three local totals were rerun at the work commit.** Their
  first runs, at `base` with uncommitted changes, predated checkpoint 3's changes to
  `scripts/verify-quint.sh` and `scripts/verify-quint-model.py`, so they were run
  again at `055d8706b29d5d62214eb9d82546f6a384781969`, with only this record's two files uncommitted
  (`ai_tmp/qm03/rerun-055d870.out`), and the notes quote those runs.
- **Two quoted logs hold no exit line.** `just initialize`'s and the baseline
  `just check`'s logs were saved without one; their last lines are the recipes' own
  success lines (Baseline).
- **No lens's exit status is kept in a file.** The review deltas' command printed each
  to the session, every one 0, and not to the log (Checkpoint 1).
- **CI tested the merge commit** `25060c4d0c90a21a8f3e6341918a0b7c9ce6dfb2`, not the branch head, as a pull request's
  run does (Time budget).
- **The Neon review's fixes came after the hand-back** (Neon review), and changed
  this ticket's text: point 2, "any entry that is not a regular file, a subdirectory
  included (checkpoint 3), so every" → "…(checkpoint 3), or not a `*.patch` file (the
  Neon review), so every"; step 6's table, three rows added after "A model directory
  that is a symbolic link"; Acceptance, "forty-five red controls of step 6
  (twenty-eight in Verification's script, seventeen in step 6 alone)" → "forty-eight …
  twenty in step 6 alone"; Verification's prose, "the seventeen controls" → "the twenty
  controls". The suite now runs 48 red controls, 28 of them in Verification's script.
  The sections above this one quote the work commit of the hand-back,
  `055d8706b29d5d62214eb9d82546f6a384781969`, and stand as written; Neon review quotes
  the reruns at the commit that holds the fixes.

### Handed back

Not edited, because each is outside this ticket's Files touched or its scope guard:

- `.scratch/quint-model/QM01-evaluator-pin.md:429` and
  `.scratch/quint-model/QM02-tracer-claim-and-release.md:645`: shared rule 10's old
  blanket "never pass `--server-endpoint`". Ruling 6 amends every copy; both tickets
  are done.
- `.scratch/quint-model/README.md:13`: "no gate runs Quint", in the series intro.
- `.github/workflows/ci.yml`, lines 124 to 127, and the `Justfile`, lines 79 to 84:
  their comments name the old set of the Quint CLI's callers (the `documents` job and
  the release workflow), not the `quint` job.
- The `Justfile`'s `quint` recipe: it does not unset
  `GRPC_NODE_USE_ALTERNATIVE_RESOLVER` for runs by hand, as `scripts/verify-quint.sh`
  does. The Non-goals forbid a change to the `quint` recipe's guard.
- `double/tests/test_rules.py`: its extra trailing blank line, which every `just fix`
  strips (Departures).
- `tickets/T47-start-rule-and-config-bounds.md:427`: "with the command the model's
  verify recipe prints for that mutant", in T47's "Stop and ask" paragraph; the
  recipe prints no command. Proposed for T47's owner: "in the shape of QM03's point 7,
  less `--server-endpoint` (a run by hand uses 8822)".
- `.scratch/quint-model/QM13-inductive-exclusivity.md:946`, the `own_server` comment,
  "The server every check of a run used is the one that run started": the launch
  lines cannot show which server answered. Proposed: "The run's log shows it started
  one server, and joined none before that start; which server answered each check is
  not shown."
- `main`'s branch protection: left as it is (ruling 17).
- The nine mutants the Neon review proposes, which between them name all ten
  properties no mutant names, with the edit and the property that should catch
  each (`ai_tmp/review/QM03-agy/findings.md`, "Missing Mutants"; ruling
  19). None was run. Three edit `frontPocket`, `atBack` or a `guard_`, which point 12
  would have written as an edit to an action.
- `.scratch/quint-model/QM05-pull-and-held-set.md`, point 10: "QM03's ticket proposes
  a bound of 10 for `pachinko_walk`". Ruling 1 set 8.

### Verification

At `055d8706b29d5d62214eb9d82546f6a384781969`, the work commit, on a clean tree: the ticket's Verification script,
extracted to `ai_tmp/qm03/verification.sh`, ran whole, and `just check` after it. The
script's first lines print the commit and stop on a dirty tree. The run exited 0,
which the wrapper's last line records (`ai_tmp/qm03/verification.out`). The script's
part, whole: `green: exit 0` and the green lines are its greps of the green log, and
each `<name>: exit 1` line is a `refuses` line, followed by the FAILED line it matched
and any extra grep (28 of them):

```text
== Verification at 055d8706b29d5d62214eb9d82546f6a384781969
055d8706b29d5d62214eb9d82546f6a384781969
sh scripts/check-quint.sh
sh scripts/install-apalache.sh --check -- "$@"
sh scripts/install-quint-evaluator.sh --check -- "$@"
env -u APALACHE_JAR -u NODE_OPTIONS -u grpc_proxy -u http_proxy -u https_proxy -u GRPC_PROXY -u HTTP_PROXY -u HTTPS_PROXY -u BASH_ENV -u CDPATH -u JVM_ARGS -u JVM_GC_ARGS -u JAVA_TOOL_OPTIONS -u JDK_JAVA_OPTIONS -u _JAVA_OPTIONS TMPDIR="${TMPDIR:-/tmp}" PATH='<worktree>/.pixi/envs/default/lib/jvm/bin':"$PATH" tools/quint/node_modules/@informalsystems/quint/dist/src/cli.js "$@"
check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0
green: exit 0
verify-quint: quint: 1 instance, 12 properties, 3 witnesses, 2 mutants
verify-quint: pachinko_walk: max-steps 8; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
verify-quint: pachinko_walk: Canary violated (6 s, port 50218)
verify-quint: pachinko_walk: 12 properties hold for 8 steps (82 s, port 50234)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (5 s, port 50309)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (5 s, port 50321)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (5 s, port 50336)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (5 s, port 50367)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (5 s, port 50350)
verify-quint: quint: verified in 124 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
empty: exit 1
verify-quint: FAILED: ai_tmp/qm03/verify/controls/empty/pachinko.qnt: pachinko.qnt is missing
no-instance: exit 1
verify-quint: FAILED: no instance module: the model has no module named pachinko_<name>
second-file: exit 1
verify-quint: FAILED: ai_tmp/qm03/verify/controls/second-file/other.qnt is a second .qnt file in ai_tmp/qm03/verify/controls/second-file: the model is pachinko.qnt alone
hidden-file: exit 1
verify-quint: FAILED: ai_tmp/qm03/verify/controls/hidden-file/.extra.qnt is a second .qnt file in ai_tmp/qm03/verify/controls/hidden-file: the model is pachinko.qnt alone
stray-module: exit 1
verify-quint: FAILED: module qm03_stray is neither pachinko nor an instance named pachinko_<name>
unlisted: exit 1
verify-quint: FAILED: pachinko_walk is not in ai_tmp/qm03/verify/controls/unlisted/verify.txt
stale-bound: exit 1
verify-quint: FAILED: ai_tmp/qm03/verify/controls/stale-bound/verify.txt line 7 names pachinko_none, which the model does not have
unterminated-bound: exit 1
verify-quint: FAILED: ai_tmp/qm03/verify/controls/unterminated-bound/verify.txt line 7 names pachinko_none, which the model does not have
nul-bound: exit 1
verify-quint: FAILED: ai_tmp/qm03/verify/controls/nul-bound/verify.txt holds a NUL byte, which no row may hold
no-apply: exit 1
verify-quint: FAILED: ai_tmp/qm03/verify/controls/no-apply/mutants/qm03-control.patch does not apply
ill-typed: exit 1
verify-quint: FAILED: qm03-control does not typecheck: an error, not a catch
survivor: exit 1
verify-quint: FAILED: qm03-control: survives: OneActiveLeasePerPocket held for 8 steps
# property: OneActiveLeasePerPocket
wrong-property: exit 1
verify-quint: FAILED: qm03-claim-leaves-pocket-queued: survives: UniquePocketPosition held for 8 steps
no-mutants: exit 1
verify-quint: FAILED: no mutant in ai_tmp/qm03/verify/controls/no-mutants/mutants: it does not exist
mutants-empty: exit 1
verify-quint: FAILED: no mutant in ai_tmp/qm03/verify/controls/mutants-empty/mutants: it holds no *.patch file
           leases: state.leases.append({ pocket: pocket, consumer: consumer, status: LeaseActive }),
-          pockets: state.pockets.setBy(pocket, p => { ...p, status: PocketLeased }),
make-controls: built 16 controls in ai_tmp/qm03/verify/controls
canary-true: exit 1
verify-quint: FAILED: pachinko_walk: Canary was not violated
new-property: exit 1
verify-quint: FAILED: pachinko_walk: violated on the unchanged model: ScratchFalse
verify-quint: FAILED: pachinko_walk: violated on the unchanged model: ScratchFalse
late-property: exit 1
verify-quint: FAILED: pachinko_walk: violated on the unchanged model: ScratchLate
verify-quint: FAILED: pachinko_walk: violated on the unchanged model: ScratchLate
instance-property: exit 1
verify-quint: FAILED: ScratchInstance in an instance (pachinko_walk): an instance holds its import of pachinko and lower-case helpers only, and the lists are read from pachinko alone, so the recipe would never name it
verify-quint: FAILED: ScratchInstance in an instance (pachinko_walk): an instance holds its import of pachinko and lower-case helpers only, and the lists are read from pachinko alone, so the recipe would never name it
no-witness: exit 1
verify-quint: FAILED: ReleaseRequeuesPocket has no witness: the model lacks witness_ReleaseRequeuesPocket
stray-witness: exit 1
verify-quint: FAILED: witness_Nothing names no rule: Rule has PullClaimsFrontPocket PullFindsNoPocket ReleaseRequeuesPocket
witness-true: exit 1
verify-quint: FAILED: witness_ReleaseRequeuesPocket is not fired.contains(ReleaseRequeuesPocket): the README's witness is that and nothing else, so that reaching it shows the rule fired
witness-other-rule: exit 1
verify-quint: FAILED: witness_PullFindsNoPocket is not fired.contains(PullFindsNoPocket): the README's witness is that and nothing else, so that reaching it shows the rule fired
unreachable: exit 1
verify-quint: FAILED: pachinko_walk: witness_PullFindsNoPocket was not reached within 2 steps
drifted: exit 1
verify-quint: FAILED: ai_tmp/qm03/verify/controls/drifted/mutants/qm03-claim-leaves-pocket-queued.patch does not apply
verify-quint: FAILED: ai_tmp/qm03/verify/controls/drifted/mutants/qm03-claim-leaves-pocket-queued.patch does not apply
edits-property: exit 1
verify-quint: FAILED: changes the property it names: OneActiveLeasePerPocket
instance-replaced: exit 1
verify-quint: FAILED: changes the instance pachinko_walk: a mutant edits module pachinko and, in an instance, the values of its constants alone, so that the property it names is the one the pass checked
deadlock: exit 1
verify-quint: FAILED: qm03-control: not a counterexample to OneActiveLeasePerPocket: reached a deadlock
verify-quint: FAILED: qm03-control: not a counterexample to OneActiveLeasePerPocket: reached a deadlock
prek run --all-files markdownlint-cli2 typos lychee
markdownlint.............................................................Passed
typos....................................................................Passed
lychee...................................................................Passed
bg-validate-docs
Validated 50 pages and 51 canonical topics.
bg-validate-agents
Validated AGENTS.md, 2 adapters, and 14 skills.
```

`just check`'s part, cut to its first line, the `==>` line of each recipe it ran, and
its last lines:

```text
bg-project-check run
...
==> just check-toolchain
==> just lock-check
==> just lint
==> just fmt-check
==> just toml-check
==> just clippy
==> just metrics
==> just effects
==> just features
==> just test-doc
==> just coverage
==> just doc
==> just deny
==> just deps-unused
==> just check-docs
==> just check-agents
==> just check-specs
==> just analyse-specs
==> just snapshots-check
==> just test-doc-default
==> just check-quint
==> just check-clean
...
bg-project-check clean "$1"
The worktree matches the check baseline.

All checks passed and the worktree is unchanged.
verification exit 0
```

The green run's whole output (`ai_tmp/qm03/verify/green.log`, exit 0 as the block
above prints): the bound and roster, `Canary` violated, the pass, the three witnesses
reached, both mutants caught, each by the property its header names, which the pass
named, and the last line. The order of the two `caught by` lines in the block above is
the script's grep order, not the run's:

```text
verify-quint: quint: 1 instance, 12 properties, 3 witnesses, 2 mutants
verify-quint: pachinko_walk: max-steps 8; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
verify-quint: pachinko_walk: Canary violated (6 s, port 50218)
verify-quint: pachinko_walk: 12 properties hold for 8 steps (82 s, port 50234)
verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (5 s, port 50309)
verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (5 s, port 50321)
verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (5 s, port 50336)
verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (5 s, port 50350)
verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (5 s, port 50367)
verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
verify-quint: quint: verified in 124 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
```

The whole control suite, `sh ai_tmp/qm03/controls/run-all.sh`, at `055d8706b29d5d62214eb9d82546f6a384781969`
(`ai_tmp/qm03/run-all-final.out`, whole). Its second line is printed by the script
whatever the tree holds (`run-all.sh`, line 74), so it says nothing of the tree. The
green control ran the recipe with a listener on 127.0.0.1:8822, and its notes show the
listener answered before and after and no run used 8822:

```text
== run-all at 055d8706b29d5d62214eb9d82546f6a384781969
055d8706b29d5d62214eb9d82546f6a384781969
with uncommitted changes
PATH python: <worktree>/.pixi/envs/default/bin/python
=== empty: exit 1, 0 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/empty/pachinko.qnt: pachinko.qnt is missing
=== no-instance: exit 1, 1 s, PASS
    verify-quint: FAILED: no instance module: the model has no module named pachinko_<name>
=== second-file: exit 1, 0 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/second-file/other.qnt is a second .qnt file in ai_tmp/qm03/controls/c/second-file: the model is pachinko.qnt alone
=== stray-module: exit 1, 0 s, PASS
    verify-quint: FAILED: module qm03_stray is neither pachinko nor an instance named pachinko_<name>
=== unlisted: exit 1, 1 s, PASS
    verify-quint: FAILED: pachinko_walk is not in ai_tmp/qm03/controls/c/unlisted/verify.txt
=== unterminated-bound: exit 1, 0 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/unterminated-bound/verify.txt line 7 names pachinko_none, which the model does not have
    notes: the last byte of verify.txt is 8, not a newline;
=== nul-bound: exit 1, 1 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/nul-bound/verify.txt holds a NUL byte, which no row may hold
    notes: od -c shows 2 NUL bytes in verify.txt;
=== hidden-file: exit 1, 0 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/hidden-file/.extra.qnt is a second .qnt file in ai_tmp/qm03/controls/c/hidden-file: the model is pachinko.qnt alone
dir-unreadable positive control: /bin/ls -A <dir>: exit 1
=== dir-unreadable: exit 1, 0 s, PASS
    verify-quint: FAILED: cannot read ai_tmp/qm03/controls/c/dir-unreadable: [Errno 13] Permission denied: 'ai_tmp/qm03/controls/c/dir-unreadable'
    notes: /bin/ls -A before the run: exit 1; test -d and test -e pachinko.qnt passed on it; after chmod 755 listed 3 entries;
=== stale-bound: exit 1, 0 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/stale-bound/verify.txt line 7 names pachinko_none, which the model does not have
=== no-apply: exit 1, 3 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/no-apply/mutants/qm03-control.patch does not apply
=== ill-typed: exit 1, 3 s, PASS
    verify-quint: FAILED: qm03-control does not typecheck: an error, not a catch
=== no-mutants: exit 1, 0 s, PASS
    verify-quint: FAILED: no mutant in ai_tmp/qm03/controls/c/no-mutants/mutants: it does not exist
=== mutants-empty: exit 1, 1 s, PASS
    verify-quint: FAILED: no mutant in ai_tmp/qm03/controls/c/mutants-empty/mutants: it holds no *.patch file
    notes: test -d and an empty /bin/ls -A listing before the run;
           leases: state.leases.append({ pocket: pocket, consumer: consumer, status: LeaseActive }),
-          pockets: state.pockets.setBy(pocket, p => { ...p, status: PocketLeased }),
make-controls: built 16 controls in ai_tmp/qm03/controls/mc
=== instance-property: exit 1, 1 s, PASS
    verify-quint: FAILED: ScratchInstance in an instance (pachinko_walk): an instance holds its import of pachinko and lower-case helpers only, and the lists are read from pachinko alone, so the recipe would never name it
=== no-witness: exit 1, 0 s, PASS
    verify-quint: FAILED: ReleaseRequeuesPocket has no witness: the model lacks witness_ReleaseRequeuesPocket
=== stray-witness: exit 1, 0 s, PASS
    verify-quint: FAILED: witness_Nothing names no rule: Rule has PullClaimsFrontPocket PullFindsNoPocket ReleaseRequeuesPocket
=== qualified: exit 1, 1 s, PASS
    verify-quint: FAILED: ScratchQualified uses the invariant qualifier, which the README forbids
=== witness-true: exit 1, 0 s, PASS
    verify-quint: FAILED: witness_ReleaseRequeuesPocket is not fired.contains(ReleaseRequeuesPocket): the README's witness is that and nothing else, so that reaching it shows the rule fired
=== witness-other-rule: exit 1, 1 s, PASS
    verify-quint: FAILED: witness_PullFindsNoPocket is not fired.contains(PullFindsNoPocket): the README's witness is that and nothing else, so that reaching it shows the rule fired
=== drifted: exit 1, 1 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/drifted/mutants/qm03-claim-leaves-pocket-queued.patch does not apply
drifted-ws positive control: GIT_CONFIG_GLOBAL=<c>/drifted-ws.gitconfig git -C <scratch> apply <first>: exit 0
drifted-ws neutral apply (GIT_CONFIG_GLOBAL=/dev/null): exit 1
=== drifted-ws: exit 1, 2 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/drifted-ws/mutants/qm03-claim-leaves-pocket-queued.patch does not apply
    notes: positive control: plain git apply under the lax config exits 0; under /dev/null exits 1;
=== edits-property: exit 1, 3 s, PASS
    verify-quint: FAILED: changes the property it names: OneActiveLeasePerPocket
=== malformed-bound: exit 1, 0 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/malformed-bound/verify.txt line 6 is not '<module> max-steps=<n>': 'pachinko_walk max-steps=ten'
1
=== no-property-header: exit 1, 1 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/no-property-header/mutants/qm03-claim-leaves-pocket-queued.patch has no '# property:' header line
=== no-such-property: exit 1, 1 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/no-such-property/mutants/qm03-claim-leaves-pocket-queued.patch names the property NoSuchProperty, which the recipe does not check
=== other-file: exit 1, 1 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/other-file/mutants/qm03-claim-leaves-pocket-queued.patch names another file than quint/pachinko.qnt, on line 14: --- a/quint/verify.txt
=== mutants-file: exit 1, 0 s, PASS
    verify-quint: FAILED: cannot read ai_tmp/qm03/controls/c/mutants-file/mutants: it is not a directory
=== patch-dir: exit 1, 0 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/patch-dir/mutants/qm03-dir.patch is not a regular file
=== mutants-subdir: exit 1, 1 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/mutants-subdir/mutants/next-ticket is not a regular file
=== patch-nul: exit 1, 1 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/patch-nul/mutants/qm03-claim-leaves-pocket-queued.patch holds a NUL byte, which no header line or hunk may hold
    notes: the patch holds one NUL byte;
=== dir-link: exit 1, 0 s, PASS
    verify-quint: FAILED: ai_tmp/qm03/controls/c/dir-link is a symbolic link: give the directory itself, not a link to it
    notes: test -L passed on the link;
mutants-unreadable positive control: /bin/ls -A <dir>/mutants: exit 1
ls: ai_tmp/qm03/controls/c/mutants-unreadable/mutants: Permission denied
mutants-unreadable after chmod 755: /bin/ls -A: exit 0
qm03-claim-ignores-held-lease.patch
qm03-claim-leaves-pocket-queued.patch
=== mutants-unreadable: exit 1, 1 s, PASS
    verify-quint: FAILED: cannot read ai_tmp/qm03/controls/c/mutants-unreadable/mutants: [Errno 13] Permission denied: 'ai_tmp/qm03/controls/c/mutants-unreadable/mutants'
    notes: /bin/ls -A before the run: exit 1; after chmod 755: exit 0, both patches listed;
=== mutant-bad-name: exit 1, 0 s, PASS
    verify-quint: FAILED: 'extra\nqm03-claim-leaves-pocket-queued.patch' is not a valid name in ai_tmp/qm03/controls/c/mutant-bad-name/mutants
=== mutant-from-source: exit 1, 3 s, PASS
    verify-quint: FAILED: pachinko_walk takes extra from another file: ../../../../../../../../../../../../../../../../../../../../../../../../../../../../../../../..<worktree>/ai_tmp/qm03/controls/c/ext-extra/extra
  ).* from "../ext/base"
=== from-source: exit 1, 0 s, PASS
    verify-quint: FAILED: pachinko_walk takes pachinko from another file: ../ext/base
=== canary-true: exit 1, 106 s, PASS
    verify-quint: FAILED: pachinko_walk: Canary was not violated
=== new-property: exit 1, 9 s, PASS
    verify-quint: FAILED: pachinko_walk: violated on the unchanged model: ScratchFalse
=== late-property: exit 1, 16 s, PASS
    verify-quint: FAILED: pachinko_walk: violated on the unchanged model: ScratchLate
=== unreachable: exit 1, 29 s, PASS
    verify-quint: FAILED: pachinko_walk: witness_PullFindsNoPocket was not reached within 2 steps
=== canary-deadlock: exit 1, 9 s, PASS
    verify-quint: FAILED: pachinko_walk: the canary run is not a counterexample to Canary: reached a deadlock
=== survivor: exit 1, 155 s, PASS
    verify-quint: FAILED: qm03-control: survives: OneActiveLeasePerPocket held for 8 steps
# property: OneActiveLeasePerPocket
=== wrong-property: exit 1, 142 s, PASS
    verify-quint: FAILED: qm03-claim-leaves-pocket-queued: survives: UniquePocketPosition held for 8 steps
=== deadlock: exit 1, 123 s, PASS
    verify-quint: FAILED: qm03-control: not a counterexample to OneActiveLeasePerPocket: reached a deadlock
=== instance-replaced: exit 1, 3 s, PASS
    verify-quint: FAILED: changes the instance pachinko_walk: a mutant edits module pachinko and, in an instance, the values of its constants alone, so that the property it names is the one the pass checked
    notes: the patch typechecks: 0 'does not typecheck' lines;
=== green: exit 0, 126 s, PASS
    verify-quint: pachinko_walk: max-steps 8; properties: LeasedHasOneActiveLease UnleasedHasNoActiveLease OneActiveLeasePerPocket OneActiveLeasePerConsumer UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
    verify-quint: pachinko_walk: Canary violated (6 s, port 52612)
    verify-quint: pachinko_walk: 12 properties hold for 8 steps (85 s, port 52625)
    verify-quint: pachinko_walk: witness_PullClaimsFrontPocket reached (6 s, port 52710)
    verify-quint: pachinko_walk: witness_PullFindsNoPocket reached (5 s, port 52747)
    verify-quint: pachinko_walk: witness_ReleaseRequeuesPocket reached (5 s, port 52761)
    verify-quint: qm03-claim-ignores-held-lease: caught by OneActiveLeasePerConsumer (5 s, port 52775)
    verify-quint: qm03-claim-leaves-pocket-queued: caught by OneActiveLeasePerPocket (6 s, port 52794)
    verify-quint: not mutation-tested: LeasedHasOneActiveLease UnleasedHasNoActiveLease UniquePocketPosition PocketPositionsBelowNext effect_PullClaimsFrontPocket effect_PullFindsNoPocket effect_ReleaseRequeuesPocket FiredMatchesGuards UnansweredStepChangesNothing ActionsNameTheirLease_release
    verify-quint: quint: verified in 126 s: 1 instance, 12 properties, 3 witnesses, 2 mutants, 7 runs
    notes: connect before 0, kill -0 after 0, connect after 0, 7 run lines ending ', port <P>)', grep ', port 8822)' exit 1;
red: 45 of 45 PASS, 0 FAIL; green: PASS
run-all exit 0
```

The same run as a table, one row per `===` line above:

| # | Control | Exit | Seconds | Verdict |
| --- | --- | --- | --- | --- |
| 1 | `empty` | 1 | 0 | PASS |
| 2 | `no-instance` | 1 | 1 | PASS |
| 3 | `second-file` | 1 | 0 | PASS |
| 4 | `stray-module` | 1 | 0 | PASS |
| 5 | `unlisted` | 1 | 1 | PASS |
| 6 | `unterminated-bound` | 1 | 0 | PASS |
| 7 | `nul-bound` | 1 | 1 | PASS |
| 8 | `hidden-file` | 1 | 0 | PASS |
| 9 | `dir-unreadable` | 1 | 0 | PASS |
| 10 | `stale-bound` | 1 | 0 | PASS |
| 11 | `no-apply` | 1 | 3 | PASS |
| 12 | `ill-typed` | 1 | 3 | PASS |
| 13 | `no-mutants` | 1 | 0 | PASS |
| 14 | `mutants-empty` | 1 | 1 | PASS |
| 15 | `instance-property` | 1 | 1 | PASS |
| 16 | `no-witness` | 1 | 0 | PASS |
| 17 | `stray-witness` | 1 | 0 | PASS |
| 18 | `qualified` | 1 | 1 | PASS |
| 19 | `witness-true` | 1 | 0 | PASS |
| 20 | `witness-other-rule` | 1 | 1 | PASS |
| 21 | `drifted` | 1 | 1 | PASS |
| 22 | `drifted-ws` | 1 | 2 | PASS |
| 23 | `edits-property` | 1 | 3 | PASS |
| 24 | `malformed-bound` | 1 | 0 | PASS |
| 25 | `no-property-header` | 1 | 1 | PASS |
| 26 | `no-such-property` | 1 | 1 | PASS |
| 27 | `other-file` | 1 | 1 | PASS |
| 28 | `mutants-file` | 1 | 0 | PASS |
| 29 | `patch-dir` | 1 | 0 | PASS |
| 30 | `mutants-subdir` | 1 | 1 | PASS |
| 31 | `patch-nul` | 1 | 1 | PASS |
| 32 | `dir-link` | 1 | 0 | PASS |
| 33 | `mutants-unreadable` | 1 | 1 | PASS |
| 34 | `mutant-bad-name` | 1 | 0 | PASS |
| 35 | `mutant-from-source` | 1 | 3 | PASS |
| 36 | `from-source` | 1 | 0 | PASS |
| 37 | `canary-true` | 1 | 106 | PASS |
| 38 | `new-property` | 1 | 9 | PASS |
| 39 | `late-property` | 1 | 16 | PASS |
| 40 | `unreachable` | 1 | 29 | PASS |
| 41 | `canary-deadlock` | 1 | 9 | PASS |
| 42 | `survivor` | 1 | 155 | PASS |
| 43 | `wrong-property` | 1 | 142 | PASS |
| 44 | `deadlock` | 1 | 123 | PASS |
| 45 | `instance-replaced` | 1 | 3 | PASS |
| 46 | `green` | 0 | 126 | PASS |

#### The control builder

Ruling 16: `ai_tmp/qm03/make-controls.sh`, which Verification's script calls to build
its sixteen "script" controls, quoted whole, so that a fresh clone can write it back
at that path and rerun Verification. Its line 161 writes tab-indented Git configuration, so markdownlint's
hard-tab rule, MD010, is switched off for this block alone:

<!-- markdownlint-disable MD010 -->

```sh
# ai_tmp/qm03/make-controls.sh <dir>: builds in <dir> each control of QM03 step 6
# marked "script", from quint/ as it stands in the worktree (the model,
# verify.txt and both patches). Run from the repository's root as
# `sh ai_tmp/qm03/make-controls.sh <dir>`. It never edits quint/ and never runs
# just or quint. Every edit is followed by a cmp that must exit 1, so an edit
# that matched nothing stops the script; every line an edit aims at must occur
# exactly once in its source. Patches are cut with diff -u.
#
# The controls, one directory each (a full copy of quint/):
#   canary-true, new-property, late-property, instance-property, no-witness,
#   stray-witness, qualified, witness-true, witness-other-rule, unreachable,
#   drifted, drifted-ws (plus <dir>/drifted-ws.gitconfig), edits-property,
#   deadlock, canary-deadlock, instance-replaced (checkpoint 2, QM03-C01).
# Model edits stay outside both patches' hunks (base lines 204 to 216), the
# drifted controls apart.
set -eu

[ "$#" -eq 1 ] || { echo "usage: make-controls.sh <dir>" >&2; exit 2; }
out=$1
src=quint
model=$src/pachinko.qnt
first=$src/mutants/qm03-claim-leaves-pocket-queued.patch
test -d "$out"
test -f "$model"
test -f "$src/verify.txt"
test -f "$first"
test -f "$src/mutants/qm03-claim-ignores-held-lease.patch"

# once <line> <file>: the line occurs exactly once, whole, in the file.
once() {
    n=$(grep -cFx -- "$1" "$2" || true)
    if [ "$n" -ne 1 ]; then
        echo "make-controls: '$1' occurs $n times in $2, not once" >&2
        exit 1
    fi
}

# changed <a> <b>: cmp must exit 1 (the edit changed the file).
changed() {
    if cmp -s "$1" "$2"; then
        echo "make-controls: $2 is unchanged from $1: the edit matched nothing" >&2
        exit 1
    else
        cst=$?
        if [ "$cst" -ne 1 ]; then
            echo "make-controls: cmp $1 $2 exited $cst" >&2
            exit 1
        fi
    fi
}

# fresh <name>: a full copy of quint/ at <out>/<name>, which must not exist yet.
fresh() {
    if [ -e "$out/$1" ]; then
        echo "make-controls: $out/$1 exists already" >&2
        exit 1
    fi
    cp -R "$src" "$out/$1"
}

# replace <name> <old line> <new line>: the copy's model with that one line replaced.
replace() {
    fresh "$1"
    once "$2" "$model"
    awk -v old="$2" -v new="$3" '$0 == old { print new; next } { print }' "$model" >| "$out/$1/pachinko.qnt"
    changed "$model" "$out/$1/pachinko.qnt"
}

# before_canary <name> <line>: the copy's model with <line> inserted in pachinko,
# just before `val Canary`.
canary_line='  val Canary = last == Init'
before_canary() {
    fresh "$1"
    once "$canary_line" "$model"
    awk -v add="$2" -v at="$canary_line" '$0 == at { print add } { print }' "$model" >| "$out/$1/pachinko.qnt"
    changed "$model" "$out/$1/pachinko.qnt"
}

# cut <from> <to> <patch>: a header naming OneActiveLeasePerPocket and the diff
# -u from <from> to <to>, its labels a/quint/pachinko.qnt and b/quint/pachinko.qnt.
# $1 is the header's mutant line.
cut_patch() {
    if diff -u "$2" "$3" >| "$4.diff"; then
        echo "make-controls: diff -u $2 $3 found no difference" >&2
        exit 1
    else
        dst=$?
        if [ "$dst" -ne 1 ]; then
            echo "make-controls: diff -u $2 $3 exited $dst" >&2
            exit 1
        fi
    fi
    {
        printf '%s\n' "# mutant: $1" '# instance: pachinko_walk' '# property: OneActiveLeasePerPocket' \
            '--- a/quint/pachinko.qnt' '+++ b/quint/pachinko.qnt'
        sed '1,2d' "$4.diff"
    } >| "$4"
    rm "$4.diff"
}

# step_stuck <in> <out>: `step`'s `any {` becomes `all { false, any {`, and its
# closing `    }` (the first after it) becomes `    } }`.
any_line='    any {'
step_stuck() {
    once "$any_line" "$1"
    awk -v at="$any_line" '
        $0 == at { print "    all { false, any {"; open = 1; next }
        open && $0 == "    }" { print "    } }"; open = 0; next }
        { print }
    ' "$1" >| "$2"
    changed "$1" "$2"
    # Exactly the two lines changed.
    if diff "$1" "$2" >| "$2.d"; then exit 1; else test "$?" -eq 1; fi
    test "$(grep -c '^[<>]' "$2.d")" -eq 4
    rm "$2.d"
}

# --- the canary and the properties ---------------------------------------------

replace canary-true "$canary_line" '  val Canary = true'
before_canary new-property '  val ScratchFalse = false'
before_canary late-property '  val ScratchLate = state.leases.length() < 2'

# A property in an instance: before pachinko_walk's closing brace, the file's last line.
fresh instance-property
test "$(tail -n 1 "$model")" = '}'
once 'module pachinko_walk {' "$model"
sed '$d' "$model" >| "$out/instance-property/pachinko.qnt"
printf '%s\n' '  val ScratchInstance = false' '}' >> "$out/instance-property/pachinko.qnt"
changed "$model" "$out/instance-property/pachinko.qnt"

# --- the witnesses and the naming ------------------------------------------------

fresh no-witness
once '  val witness_ReleaseRequeuesPocket = fired.contains(ReleaseRequeuesPocket)' "$model"
awk '$0 != "  val witness_ReleaseRequeuesPocket = fired.contains(ReleaseRequeuesPocket)"' "$model" >| "$out/no-witness/pachinko.qnt"
changed "$model" "$out/no-witness/pachinko.qnt"

before_canary stray-witness '  val witness_Nothing = true'
before_canary qualified '  invariant ScratchQualified = true'
replace witness-true '  val witness_ReleaseRequeuesPocket = fired.contains(ReleaseRequeuesPocket)' \
    '  val witness_ReleaseRequeuesPocket = true'
replace witness-other-rule '  val witness_PullFindsNoPocket = fired.contains(PullFindsNoPocket)' \
    '  val witness_PullFindsNoPocket = fired.contains(PullClaimsFrontPocket)'

# An unreachable witness: the model untouched, the bound 2.
fresh unreachable
once 'pachinko_walk max-steps=8' "$src/verify.txt"
sed 's/^pachinko_walk max-steps=8$/pachinko_walk max-steps=2/' "$src/verify.txt" >| "$out/unreachable/verify.txt"
changed "$src/verify.txt" "$out/unreachable/verify.txt"
cmp "$model" "$out/unreachable/pachinko.qnt"

# --- drift ----------------------------------------------------------------------

# Base line 212: context of the first patch's hunk, in no hunk of the second.
lease_line='          leases: state.leases.append({ pocket: pocket, consumer: consumer, status: LeaseActive }),'
grep -Fx -- " $lease_line" "$first"
if grep -Fx -- " $lease_line" "$src/mutants/qm03-claim-ignores-held-lease.patch"; then exit 1; else test "$?" -eq 1; fi
replace drifted "$lease_line" "$lease_line // drift"
replace drifted-ws "$lease_line" '          leases:  state.leases.append({ pocket: pocket, consumer: consumer, status: LeaseActive }),'
printf '%s\n' '[apply]' '	ignoreWhitespace = change' '	whitespace = fix' >| "$out/drifted-ws.gitconfig"

# --- mutants --------------------------------------------------------------------

# A mutant that edits its property: the first mutant's edit, plus
# OneActiveLeasePerPocket's three-line body replaced by `false`.
fresh edits-property
claim_line='          pockets: state.pockets.setBy(pocket, p => { ...p, status: PocketLeased }),'
prop_line='  val OneActiveLeasePerPocket ='
grep -Fx -- "-$claim_line" "$first"
once "$claim_line" "$model"
once "$prop_line" "$model"
awk -v gone="$claim_line" '$0 != gone' "$model" >| "$out/edits-property.once.qnt"
changed "$model" "$out/edits-property.once.qnt"
# The first edit alone is the first mutant: its diff equals the patch's hunks.
cut_patch 'check' "$model" "$out/edits-property.once.qnt" "$out/edits-property.once.patch"
sed '1,5d' "$out/edits-property.once.patch" >| "$out/edits-property.once.hunks"
sed '1,5d' "$first" >| "$out/edits-property.first.hunks"
cmp "$out/edits-property.once.hunks" "$out/edits-property.first.hunks"
rm "$out/edits-property.once.patch" "$out/edits-property.once.hunks" "$out/edits-property.first.hunks"
awk -v at="$prop_line" '
    skip > 0 { skip--; next }
    $0 == at { print; print "    false"; skip = 3; next }
    { print }
' "$out/edits-property.once.qnt" >| "$out/edits-property.twice.qnt"
changed "$out/edits-property.once.qnt" "$out/edits-property.twice.qnt"
cut_patch 'a control, not a mutation of the queue' "$model" "$out/edits-property.twice.qnt" \
    "$out/edits-property/mutants/qm03-control.patch"
rm "$out/edits-property.once.qnt" "$out/edits-property.twice.qnt"

# A deadlock: a mutant whose `step` is never enabled.
fresh deadlock
step_stuck "$model" "$out/deadlock.qnt"
cut_patch 'a control, not a mutation of the queue' "$model" "$out/deadlock.qnt" \
    "$out/deadlock/mutants/qm03-control.patch"
rm "$out/deadlock.qnt"

# A canary run that deadlocks: the same edit in the model itself.
fresh canary-deadlock
step_stuck "$model" "$out/canary-deadlock/pachinko.qnt"

# A mutant that replaces its instance (checkpoint 2, QM03-C01): pachinko
# untouched, and pachinko_walk a module of its own, with its own init and step
# and a property of the name the header gives that is false from the start.
fresh instance-replaced
once 'module pachinko_walk {' "$model"
test "$(tail -n 1 "$model")" = '}'
sed '/^module pachinko_walk {$/,$d' "$model" >| "$out/instance-replaced.qnt"
printf '%s\n' 'module pachinko_walk {' '  var x: int' "  action init = x' = 0" "  action step = x' = x" \
    '  val OneActiveLeasePerPocket = false' '}' >> "$out/instance-replaced.qnt"
changed "$model" "$out/instance-replaced.qnt"
sed '/^module pachinko_walk {$/,$d' "$model" >| "$out/instance-replaced.head"
sed '/^module pachinko_walk {$/,$d' "$out/instance-replaced.qnt" >| "$out/instance-replaced.head2"
cmp "$out/instance-replaced.head" "$out/instance-replaced.head2"
rm "$out/instance-replaced.head" "$out/instance-replaced.head2"
cut_patch 'a control, not a mutation of the queue' "$model" "$out/instance-replaced.qnt" \
    "$out/instance-replaced/mutants/qm03-control.patch"
rm "$out/instance-replaced.qnt"

echo "make-controls: built 16 controls in $out"
```

<!-- markdownlint-enable MD010 -->

## Open points

- **Branches without a control.** Step 6 lists them in two lists, each with the
  reason no control reaches it. The first seven need a race, an OS failure or a bug in
  the script's own call: the chosen port busy before its run; a run whose log does not
  show Quint starting its own server on that port; the port still in use ten seconds
  after a run; a probe or a wait that cannot tell whether the port is free; no port
  picked; the property arguments miscounted; and Apalache checking another number of
  state invariants than the command line carried. The second list holds the rest,
  among them the run-count mismatch, the `EXIT` trap's two lines, the cleanup failure
  before the green line, the clock, the marks file, and the port program's
  off-loopback, deadline and late-result branches, which
  `ai_tmp/qm03/triage2/port-tests/` runs outside the recipe. Checkpoint 2 reviews them
  by reading. A test hook in the script would exercise them and would also be a way to
  switch them off. Nobody is assigned.
- **The state-invariant count.** Point 7's check that Apalache's
  `State 0: Checking <k> state invariants` line carries the command line's count
  compares verification conditions with properties: Apalache splits a property whose
  body is a top-level conjunction into one condition per conjunct, so one argument
  `and { a, b }` gave `Checking 2 state invariants` (`ai_tmp/qm03/triage2/b03/`).
  Today's twelve properties give twelve. Ruled (ruling 14): the exact equality stays
  for QM03, and the first ticket that adds a conjunctive property replaces the check.
- **Two lookups of `localhost`.** The probe resolves `localhost` with Python's
  `getaddrinfo` and then hands Quint the name, which its gRPC client resolves again
  with Node's `dns.promises.lookup`, also `getaddrinfo`. The script unsets
  `GRPC_NODE_USE_ALTERNATIVE_RESOLVER`, which would send that lookup to DNS servers
  instead (QM03-R2-B03), but the two are still separate lookups, and a hosts file
  changed between them is not seen. A literal address would close it and would change
  ruling 6's `localhost:<P>`. Nobody is assigned.
- **A witness on a deadlock's trace.** The CLI would print `[observed]` for a deadlock's
  trace that holds the witness's state (`verify.js`, lines 269 to 317), and no probe
  produces one: a witness run stops at the witness's state first. Claim F found that
  Apalache 0.62.4 reports a deadlock when every path is stuck and prints `[ok]` when a
  stuck state is reachable while other paths go on; the deadlock control reads
  `reached a deadlock`. Ruled (ruling 3): the model's freedom from deadlock rests on
  reading `step` (README, "Every step is total"), recorded in decision 0022; no new
  check.
- **A witness that is true for another reason.** Closed by ruling 4: the helper
  refuses any body but `fired.contains(<Rule>)`; the unreachable control lowers the
  bound instead.
- **How QM02 wrote the model.** This ticket was drafted before QM02 ran. Point 6's
  rule rests on the README's naming, but the edits of point 12 and the builds of step
  6's "script" controls depend on the model's text. The builder fits them at step 2,
  and the maintainer rules at step 4. A model the helper refuses is a **Stop**.
- **The CI figure needs a push.** Claim 12's CI half cannot be had without one, and the
  ticket cannot authorise it. The maintainer authorises it at step 12, or says that the
  ticket hands back with the CI figure open, which this ticket's acceptance criteria do
  not allow as written.
- **Two worktrees.** The recipe refuses a port that is busy before or after a run, and
  a run whose log shows no launch of its own; it does not prevent two recipes from
  racing for the port, and it does not show which process answered. Ruled (ruling 6):
  each run takes a port the OS assigns, so two worktrees' recipes do not share a fixed
  port; the lock is moot. Two runs can still be assigned the same port, and then meet
  through point 4's race, which stays open. By-hand runs on 8822 stay one at a time
  (ruling 7).
- **Quint's connection and the spawned process.** Carried from AP01's Open points: the
  log shows Quint spawned a server and found none before, not that its connection
  reached that process. Point 4 gives the race that every probe and log line passes.
  The wait after a run is for the port, not for the pid, so a spawned process that
  outlives its listener is not seen either. Nobody is assigned.
- **A run that connects more than once.** Point 4's rule against the connecting line
  fits every run the recipe makes in this ticket. Step 2's `--search-observations`
  probe, run by hand, is read by the other rule point 4 states. QM13's inductive run
  connects once for each phase and needs that rule in the recipe. Settled by QM13, in
  the recipe and in its own controls.
- **A server already running.** No record this ticket cites shows the pinned CLI run
  against an Apalache server that was already listening, and this ticket does not run
  it: shared rule 10 forbids a `verify` with the port in use. The connecting line is
  read in the source. The recipe never uses 8822, so it never meets a server there,
  and a listener already on its own port fails the probe before the run; only point
  4's race lets a run meet a server it did not start. No exception (ruling 8).
- **A deleted mutant.** Point 2 says what shows a patch removed by a later change, and
  the alternative. Ruled (ruling 5): the directory is the set, and zero mutants fails
  the recipe.
- **No watchdog.** Quint has no timeout, and the recipe adds none: POSIX `sh` has no
  portable one. The job's `timeout-minutes` bounds a hung run in CI; locally the trap
  cleans up the temporary directory after an interrupt; a server the run spawned may
  be left on its own port, which no later run probes (Open points, "A leftover
  server"). The maintainer decides whether that is enough when a later ticket's runs
  get long.
- **A leftover server.** A server an interrupted run spawned keeps its own port, which
  no later run probes; the recipe never kills a process, so it is stopped by hand.
  Nobody is assigned.
- **The denial on Linux.** Step 7's denial is run on the builder's machine. The CI run
  is not network-denied after its installs, so Linux has the recipe's own evidence and
  no OS-level denial unless the builder has a Linux machine. The maintainer decides
  whether that needs a step in the job.
- **Releases.** `.github/workflows/release.yml` runs `just check`, which does not
  verify. It checks that the tag's commit has reached `main` and never reads that
  commit's CI status. So a release is verified only as far as the required `check` job
  gated the merge that brought its commit to `main`, and a tag on a commit older than
  this ticket never ran the `quint` job. Whether a release should verify again is the
  maintainer's, outside this ticket.
- **`AGENTS.md`.** Whether the agent contract should say, beside QM02's same-change
  rule, that `just verify-quint` is never run in two worktrees at once. Ruled (ruling
  7): `AGENTS.md` says a by-hand `just quint verify` uses 8822, never two at once
  across worktrees, and that the recipe picks its own port.
- **Verification from a fresh clone.** Verification's script runs
  `ai_tmp/qm03/make-controls.sh`, which step 6 writes under the gitignored `ai_tmp/`,
  so a fresh clone cannot run it past the red controls the script builds itself
  (checkpoint 3, BREAKAGE-02). Settled by ruling 16: the script is quoted whole in the
  hand-back notes (Verification, "The control builder"), and no tracked file is added.
- **What the required check proves at merge.** `check` needs `quint`, but `main`'s
  protection does not require a branch to be up to date and does not bind
  administrators (`docs/reference/quality-gates.md`, "On `main`"), so a merge result
  can differ from the tree the `quint` job ran on (checkpoint 3, BREAKAGE-01). These
  are the repository's settings, chosen before this ticket. Settled by ruling 17: the
  protection is left as it is, so the limit stays, as `docs/reference/quality-gates.md`
  states.
- **Stale sentences outside this ticket's files.** Shared rule 10's unamended copy in
  QM01 and QM02 (both done), the series README's intro ("no gate runs Quint"), the
  `documents` job's comment in `.github/workflows/ci.yml` and the Justfile's setup
  comment on the CLI's callers predate the `quint` job and are not this ticket's lines
  (checkpoint 3, QM03-C04, C05, BREAKAGE-07). Handed back.
- **`_apalache-out/` grows.** Every `verify` leaves a run directory there. The recipe
  does not remove it, because other runs' output may be in it. Nobody is assigned.
