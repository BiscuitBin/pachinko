---
title: "Work with the specifications"
kind: "how-to"
audience: [contributor, maintainer, agent]
canonical_for: [specification_workflow]
requires: []
---

# Work with the specifications

The Allium specifications under `docs/specs/` decide what pachinko does. Today the sole
module, the root, specifies the queue domain; `src/queue.rs` implements it and
`src/http.rs` serves it. This page is the procedure;
[Specifications](../explanation/specifications.md) is the reasoning.

## Find the module that owns the behaviour

| Module | Owns |
| --- | --- |
| `pachinko.allium` | The root, and the queue domain: publishers, consumers, pockets, records, leases, superseded records and dead letters; publish and supersede; pull, ack, nack, renew, release and lease expiry; parking after consecutive expiries; decay. It imports nothing. |

Each module opens with Scope, Includes and Excludes. Read the whole module before
editing it. A behaviour listed under its Excludes belongs outside that module;
find or define its owner before proceeding.

## Change behaviour

1. Change the specification first: state the rule, its triggers, guards and outcomes.
2. Check every module that imports it. Changes to shared entities and triggers can
   change what dependent modules require.
3. Derive tests from the changed clauses and confirm they fail before implementing.
   A test already green may be covered already or may prove nothing.
4. Implement until the tests pass without weakening them.
5. Run `just check-specs`, then `just analyse-specs`. Fix diagnostics and findings
   at their root; the narrow waiver terms below apply only to checker errors and to
   the one party case they name.
6. If the change touches a rule, an invariant or a guarantee the Quint model has, update
   `quint/pachinko.qnt` in the same change, run `just check-quint`, and run
   `just verify-quint` only when `just quint-needed` prints `verify-quint=true`
   ([Verify the Quint model](#verify-the-quint-model)). The model
   follows the specification and never leads it, and its header lists what it does not
   model yet; [decision 0022](../decisions/0022-quint-model-of-the-queue.md) holds the
   rules and [decision 0028](../decisions/0028-ci-quint-exempt-paths.md#amendment-of-2026-12-15-local-quint-verification)
   decides when local verification is owed.
7. Run `just test`, then `just check`.

Run `just plan-spec <module>` for an initial list of test obligations as raw JSON.
It plans that module alone and does not read imports; plan each imported module
separately. Treat the output as suggestions, outside the gate: an obligation for
excluded storage or unobservable behaviour can be struck with a reason, but a
clause the planner misses is still owed a test.

## Verify the Quint model

Local `just verify-quint` is owed exactly when `just quint-needed` prints
`verify-quint=true`, and not owed when it prints `verify-quint=false`
([decision 0028](../decisions/0028-ci-quint-exempt-paths.md#amendment-of-2026-12-15-local-quint-verification));
replace `origin/main` with your base branch:

```console
if v=$(just quint-needed branch origin/main) && [ "$v" = "verify-quint=false" ]; then echo "verify-quint: not owed"; else just verify-quint; fi; echo "exit $?"
```

Comment-only and whitespace-only edits under `quint/` still trigger a run (`[run-local]`).
To reuse a quoted green run from commit `<commit>` on a later tree (across a fix round,
base merge, rebase or sibling branch), quote `just quint-needed tree HEAD 2>&1` as
`verify-quint=false` beside the original run (without editing inputs while it runs); on
the later tree, run `just quint-needed tree <commit> 2>&1` itself and quote its two lines
(since the conditional captures the verdict), and run the same conditional with
`tree <commit>`. A fresh worktree needs
`just install-quint`, `just install-apalache` and `just install-quint-evaluator` first,
each of which reaches the network; the recipe itself runs offline. On the current
five-step bound with twenty-two pass shards and four mutant shards (both dealt by
measured cost from `quint/costs.txt`,
[decision 0031](../decisions/0031-quint-cost-cut-and-ceiling.md)) it takes forty
minutes or more whole and ends with a line of the form `verify-quint: quint: verified in
<seconds> s: 1 instance, 51 properties, 11 witnesses, 42 mutants, 76 runs, 1 receipt`. In
CI, whenever a pull request touches any path outside `scripts/quint-exempt-paths.txt`,
the `quint-part` matrix runs each of the 27 parts on its own runner (22 pass shards,
the witnesses and 4 mutant shards), `quint` joins their receipts (`97 runs, 27 receipts`),
both jobs enforce the 20-minute ceiling at 1170 s as their last step via
`just check-quint-ceiling` (leaving local runs untouched), and `check` needs both. Any
scratch copy of `quint/` passed as `<dir>` to `just verify-quint`,
`just verify-quint-part` or `just verify-quint-join` must hold `costs.txt` beside
`pachinko.qnt`, `verify.txt` and `mutants/`.
[Decision 0022](../decisions/0022-quint-model-of-the-queue.md) says what a green run
shows and does not, [decision 0031](../decisions/0031-quint-cost-cut-and-ceiling.md) how
pass and mutant shards are cut and bounded in CI, and [Commands](../reference/commands.md)
has the recipes.

Keep `quint/costs.txt` in step with the model and its patches. When you rename or remove
a checked property or a mutant patch, rename or remove its `property` or `mutant` row in
the same change: a `property` row that names no checked property or a `mutant` row that
names no patch under `quint/mutants/` fails `just check-quint` and `verify-quint` (pass
and witnesses parts read no patch, so they check the form of every row but not that a
`mutant` row names a patch). A new property or new mutant needs no row: an unmeasured
property counts as the dearest `property` row, and an unmeasured mutant counts as the
dearest `mutant` row of that instance (or 1 if that instance has no measured `mutant`
row), until you add its measured seconds. Changing a row can move properties or mutants between shards and makes
earlier receipts stale; it never changes what is checked.

To run one part of the verification in its own process — one pass shard with the whole
canary first (`<instance>.pass-<k>of<N>`), the instance's witnesses
(`<instance>.witnesses`), or one mutant shard (`<instance>.mutants-<k>of<M>`) — pass the part name
and a receipts directory outside the tree. Make a fresh one for each run, here with
`mktemp -d`, because a part refuses a directory that already holds its receipt and the join
would read an earlier run's receipts; the subshell stops at the first part that fails
without closing your shell:

```console
(
    set -e
    receipts=$(mktemp -d)
    for k in $(seq 1 22); do
        just verify-quint-part "pachinko_walk.pass-${k}of22" "$receipts"
    done
    just verify-quint-part pachinko_walk.witnesses "$receipts"
    for k in $(seq 1 4); do
        just verify-quint-part "pachinko_walk.mutants-${k}of4" "$receipts"
    done
    just verify-quint-join "$receipts"
)
```

A receipt (format version 2 under
[decision 0031](../decisions/0031-quint-cost-cut-and-ceiling.md)) is the plain-text record
a part writes atomically at `<receipts>/<part>.receipt` only after every run of that part
passes, holding the SHA-256 digests of `pachinko.qnt`, `verify.txt`, `costs.txt`,
`scripts/verify-quint.sh` and `scripts/verify-quint-model.py`, the runs the part made
(with each patch's SHA-256) and its elapsed seconds. The five fixed files are hashed before
`quint parse` and before `verify.txt` or `costs.txt` is read, and every patch is
hashed before its header is read; right before writing a receipt (in a part or in the
whole run) and before the join prints its verdict, the runner re-computes the five fixed
digests and — in the whole run, in a mutants part and in the join — the digests of the
patches that process used and (last) the listing of `mutants/`, failing naming the file or
directory and writing no receipt or verdict if any changed between its first hash and that
recheck; an edit made after the last recheck is not seen. A failed or interrupted part writes no receipt, and a green part ends `a receipt, not a verdict`: only
`just verify-quint-join` — or `just verify-quint`, which writes `whole.receipt` in its
temporary directory and ends in the same join — gives a verdict (`verified in`).
`just verify-quint-join` runs no `verify`, so it needs `just install-quint` alone.

Each `verify` that `just verify-quint` or `just verify-quint-part` makes runs on a free
port the OS assigns for that run, never 8822, so two worktrees or parts can run at once
without sharing a fixed port. Two concurrent runs can still be assigned the same port;
when they overlap, one can fail its probe, its launched server can fail to bind
(`did not start: the Apalache server Quint launched on localhost:<P> could not bind` —
run it again), or, in a narrow race, it can be answered by the other's server. A
`just quint verify` by hand uses Apalache's port 8822, and a second one would use the
first one's server, so never run two at once, in one worktree or across worktrees.
[Decision 0021](../decisions/0021-project-managed-quint-cli.md) says what stays open.

A mutant is a patch under `quint/mutants/` that breaks one action and names the one
property that must catch it. Cut it from two copies of the model under `ai_tmp/`, the
unchanged one and the one with the mutation, with three lines of context and the
model's own path as both labels:

```console
diff -u --label a/quint/pachinko.qnt --label b/quint/pachinko.qnt ai_tmp/<dir>/base.qnt ai_tmp/<dir>/mutant.qnt
```

Save the output as `quint/mutants/<slug>.patch`, the slug in lower case, digits and
hyphens, with this header above its first `---` line and no other line there:

```text
# mutant: what the edit breaks, in a sentence
# instance: pachinko_walk
# property: OneActiveLeasePerPocket
```

The property is one the recipe checks on that instance, never `Canary`. The directory
holds mutants alone: any other entry, a note or a patch under another extension
included, fails the recipe. Nothing lists a mutant shard's members by hand:
`mutant-shards` cuts each instance's sorted patch slugs by measured cost from
`quint/costs.txt` ([decision 0031](../decisions/0031-quint-cost-cut-and-ceiling.md)),
dealing an unmeasured mutant as the dearest mutant row of that instance (or 1 if that
instance has no measured `mutant` row) without changing what is checked. Edit module
`pachinko`, or the values an instance gives its constants, and nothing else, and leave
the named property's definition alone. Never edit a patch's hunks by hand: the editor
and the fixer leave its whitespace alone, and the recipe applies it with exact context.
When the model moves under a patch, the recipe fails with `does not apply`: re-cut it
the same way against the current model, keeping its mutation and its property.

## Add a module

Use the `spec-change` skill to define the behaviour before implementing it, then
`propagate` to derive its tests. If it belongs in the root's Scope, extend
`docs/specs/pachinko.allium`; otherwise add a module under `docs/specs/` with
`-- allium: 3` and Scope, Includes, Excludes, Dependencies and Vocabulary comments.
Import it from the root using `use "./<module>.allium" as <alias>`, replacing both
placeholders with its actual name and alias. Update the root's header and this
page's module table to reflect its new responsibility.

Record domain terms in [Terminology](../project/terminology.md). Run both spec
gates and plan the new module, then follow the test and implementation loop above.
The root's obligations are covered by the tests under `src/queue/tests/` and in
`src/http/tests.rs`, each named after the rule or guarantee it proves. A
change to the root updates those tests and names any new one the same way instead of
deriving a fresh suite with `propagate`.

## Handle an open question

An `open question` block records a product decision nobody has made yet. The root
carries two today, listed at its end. The maintainer has ruled on both, and each stays
until its ticket lands (below); neither is permission to invent an answer in code.

- If your change depends on an unanswered decision, raise it rather than answer in code.
- If a new gap appears, add an `open question` rather than guess.
- When a decision is made, state it in the specification and remove its question
  in the same commit. A decision that adds behaviour lands by ticket, with its code and
  tests, and its question stays until then.

The module numbers its questions in order, and the numbers do not compact. Question 8,
a late action before its lapse is processed, was closed by
[decision 0019](../decisions/0019-service-runtime-tokio-and-http.md). The maintainer
closed questions 9 and 10 on 2026-11-13, and
[decision 0020](../decisions/0020-held-set-until-lease-ends.md) records why: a record
stays held until its lease ends, so a key published again under the lease that acked or
nacked it is not a new record, and a supersede does not shed the version a consumer
holds. The maintainer closed question
11 on 2026-11-16: a stale publish does not touch its pocket, so it leaves a parked
pocket parked. The same day the maintainer closed question 1: a publish at the stored
rank is rejected, whatever its payload. On 2026-11-23 the maintainer closed questions 5
and 7: `lease_ttl` stays one fixed config value, and only a publish revives a parked
pocket. On 2026-11-24 they closed questions 3 and 4: for capacity, superseded records
are removed first and dead letters after them, oldest first, while no record is removed
or bounded and no publish is refused; and worker pools and priority classes run as
separate deployments. The two that remain:

- Question 2, who reads the superseded and dead-letter queues, and what an entry must
  carry.
- Question 6, a new pocket jumping the queue.

The maintainer has ruled on both, and `.scratch/tickets/T39-decide-q2-q6.md` records
the rulings. Each adds behaviour no implementation has, so its line stays in the module
until that ticket lands the specification, the code and the tests together.

## Tooling

The project owns a pinned, checksummed Allium 3.6.1 binary in the gitignored
`.tools/bin/`. `just initialize` installs it; `just install-allium` installs it
separately or after a version change. Both reach the network and require task
authorization. See [decision 0005](../decisions/0005-project-managed-allium-cli.md).

`just check-specs` checks syntax and references across the modules.
`just analyse-specs` repeats those diagnostics and adds process findings, including
reachability, deadlocks, conflicts and invariants. Reachability there means that some
rule produces the state or field a guard needs, not that the guard's condition can hold:
contradictory guards, such as two numeric bounds that cannot both be true, pass, so a
green `just analyse-specs` is not proof that every guard is satisfiable. Read the rule
and its tests for that. Use these recipes so the project's pin and report checks apply.

The following section is carried from libpawdoku at `ccdd001`, verbatim except for the
party waiver: the one further case its terms admit and the waiver the root module
carries, both added on 2026-12-08 by
[decision 0027](../decisions/0027-no-joining.md). Its historical module examples describe
that repository; this repository has only the root module listed above.

### Diagnostics and waivers

Both recipes are part of `just check`, and both run as hooks in the read-only gate, so a
commit that touches `docs/specs/` is held to them. That is what
[decision 0005](../decisions/0005-project-managed-allium-cli.md) records, and it means a
worktree needs `just install-allium` before `just lint` or `just check` will pass. Both are
clean on an untouched checkout: every module reports an empty `diagnostics` array and an
empty `findings` array, and both recipes print one JSON block per module and exit 0.

Neither recipe takes the exit code as its verdict, because neither exit code carries what
this project means by clean. `allium check` exits 0 on an `info` diagnostic — `allium.field.unused` is
one, so the waiver the modules used to carry for it was never what kept the recipe green —
and `allium analyse` keys its status on findings alone, so a module that does not parse
passes it with the `error` sitting in the JSON it has just printed.
`bg-run-allium` reads the arrays instead, and treats a non-zero status beside an
empty report as a fault in the tool, never as a pass.

Either recipe reporting anything at all is therefore a regression in the change under
review. Fix it at the root. A finding cannot be waived. A diagnostic can, but only when the
diagnostic itself is wrong — the construct is valid Allium that the pinned checker cannot
resolve — and then it is waived in place:

```text
-- Why the checker is wrong here, in a sentence.
-- allium-ignore allium.reference.unknownName
```

One further case is admitted, and it is one waiver, not a class of them:
`allium.externalEntity.missingSourceHint` on `external entity Consumer`, the party the
`Consuming` surface faces ([decision 0027](../decisions/0027-no-joining.md)). The reminder
asks for the governing specification to import, and a consumer is governed by no
specification. The diagnostic is not wrong there; it has nothing to name. A second
external party needs a ruling of its own before its diagnostic is waived.

The directive is a whole-line comment holding the full diagnostic code and nothing else —
prose on the directive line disables it, which is why the reason sits on its own line
above — and it covers only the line directly beneath it. One rule, one line, one stated
reason. Upstream documents none of this: the directive was found in the binary and
re-verified against 3.6.1, so every waiver must be re-verified whenever the pinned version
moves — see [Maintain dependencies](maintain-dependencies.md). The modules carry exactly
one waiver: `allium.externalEntity.missingSourceHint` on `external entity Consumer` in
`pachinko.allium`, the party the `Consuming` surface faces, with the reason "The reminder
asks for a governing import; such a party has none."

Where a shape can be retired rather than waived, that is the better route. A `related:`
clause that names a surface through a module alias is one the checker cannot resolve, and
the language reference cannot be read to sanction it either: rule 31 asks only that a
surface in `related:` be defined, and no example anywhere qualifies a surface name with an
alias. Where a waiver would assert that the checker is wrong, the honest form is prose —
state the adjacency in the guarantees of the surfaces concerned — and no waiver is written.

`allium.field.unused` counts uses within one module only, so a definition whose only
readers sit in another module is reported, although the language has always allowed a
module to read another's fields. It also does not count a use inside a projection's
`where` predicate, so a derived value read only as `moves where is_next_to_redo` is
reported as unused; `board.allium` answers that with an invariant that states a true
property of the value, which is the better route than a waiver. A waiver for it is
legitimate on these terms, but read the definition twice before writing one: the
diagnostic can be wrong about the language and still right that the declaring module has
something true to say about the field, such as the property its readers exist to
maintain. Waive only what the reference plainly permits, and only when there is nothing
truthful to say instead.

Two more gaps are handled without a waiver at all. The checker sees a `.created(...)` call
only when it stands alone as an ensures statement, at 3.6.1 exactly as at 3.5.3: bind the
creation — `let entity = Entity.created(...)`, or assign it straight into a field — and
both the status it sets and every field it establishes vanish from the checker's status
scan and from the analyser's producer search, so create unbound and let a `.created` rule
pick the entity up. And 3.6.1 resolves `alias/config.field` without checking the name behind
the dot, so a mistyped cross-module config reference draws nothing and is read by eye; a
local one is reported as `allium.config.undefinedReference` from a derived value, a rule or
a module-level invariant, but not from inside an entity-level `invariant` block, which is
read by eye too.

## Related pages

- [Specifications](../explanation/specifications.md)
- [Quality gates](../reference/quality-gates.md)
