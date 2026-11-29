---
title: "Decision 0022: A Quint model of the queue"
kind: "decision"
audience: [contributor, maintainer, agent]
canonical_for: [decision_quint_model]
requires: []
---

# Decision 0022: A Quint model of the queue

## Context

`docs/specs/pachinko.allium` decides what the queue does
([decision 0002](0002-specs-are-the-source-of-truth.md)). Two implementations follow
it, the Rust crates and the Python double. Nothing checked the design itself. The
proptest walk samples random traces of the Rust, and the double is a second derivation
of the specification, not a proof of it. Decision 0002 says so: "nothing mechanical
holds the code to a clause".

Quint is a specification language with a model checker, Apalache, behind its `verify`
command. [Decision 0021](0021-project-managed-quint-cli.md) pins the CLI, Apalache and
the Rust evaluator, and promised a gate with the first module. A model of the queue is
a second formal text beside the Allium. Two texts about one behaviour can disagree, so
something has to say which one decides, what the second is for, and what a green run
of it does and does not show.

## Decision

**The Allium decides.** The model is derived from `docs/specs/pachinko.allium` and from
nothing else: not from the Rust, not from the double, and not from a page. It never
leads the specification. A counterexample has one of three causes. The model
transcribes the Allium wrongly, and the model is fixed. A property transcribes the
Allium wrongly, and the property is fixed against the Allium's text. Or the Allium is
wrong or silent, and that is a question for the maintainer: it is never answered by
weakening a property, narrowing a domain, dropping a rule, or changing the model alone.
The model never settles either `open question` in the Allium.

**A specification change carries the model.** A change to `docs/specs/pachinko.allium`
that touches a rule, an invariant or a guarantee the model has updates the model in
the same change and runs `just check-quint`. `AGENTS.md` and the `spec-change` skill
state the rule.

**Where it lives.** `quint/pachinko.qnt` holds one module, `pachinko`, that grows a
rule at a time, with its sections in the Allium's order. The domains and the
configuration are constants. A bound is an instance module at the foot of the file,
named `pachinko_<bound>`, that imports `pachinko` with its constants set. The first is
`pachinko_walk`, which carries the domains of the proptest walk. A behaviour the Allium
allows and the model does not have yet is one line in the file's header, under "Not yet
modelled", naming the change that adds it.

**What it holds.** The state is one record. Beside it are four variables no rule reads:
`fired`, the rules the last step fired; `last`, the step taken, with its arguments;
`answer`, what the step handed back; and `prev`, the state before the step. Every step
is total: a step no rule answers changes nothing and leaves `fired` empty.

**Which properties it checks.**

- Every invariant and every guarantee of the Allium the model has reached, as a
  property under its Allium name, transcribed whole.
- A part of a guarantee that is checked before the guarantee's owner lands, as a
  property of its own, named `<Guarantee>_<part>` or for what it says. The first
  under such a name is `ActionsNameTheirLease_release`.
- For each rule, three definitions under the rule's Allium name. `guard_<Rule>` is the
  rule's `requires`. `effect_<Rule>` says that when `fired` holds the rule, what its
  `ensures` say holds between `prev` and the state, and that nothing else changed. It
  is written from the Allium a second time, apart from the action. `witness_<Rule>`
  says the rule fired.
- `FiredMatchesGuards`: `fired` holds exactly the rules whose guard held for the step
  `last` names.
- `UnansweredStepChangesNothing`: when `fired` is empty the state equals `prev` and
  nothing was handed back.
- `Canary`, which is false on purpose after any step.

No definition uses Quint's `invariant` qualifier, so a `verify` checks only the
properties named on its command line, and a run that names none passes having checked
nothing. A pass on an instance therefore means something only after `Canary` was
violated through that same instance.

**What "verified" means.** Three things together, each at a stated bound. Through
every instance the file holds, none left out and each at the domains it sets, a
bounded `quint verify` that passes with every property but `Canary` named on its
command line, after a run through that same instance in which `Canary` alone is named
and is violated. A witness reached for every rule. And seeded mutants that the
checker catches: each mutant typechecks and is caught by the one property it names, a
property the unchanged model's pass shows to hold through the same instance at the
same bound. An error or a deadlock is not a catch, and neither is a violation of
another property; a pass through one instance says nothing of another. Today none of
that is a gate. Gate 21, `just check-quint`, proves only that every module under
`quint/` typechecks with the installed CLI, which it holds to the pin by the version
the package records. The rest was shown once, by hand, when the model landed, through
`pachinko_walk`, the only instance the file then held, at five steps: the canary
violated, the twelve other properties passing, a witness reached for each of the three
rules, and one mutant that typechecks caught by `OneActiveLeasePerPocket`, which that
pass names. A later change adds the recipe that repeats it on every run; until it
lands, a green `just check` says nothing about what the model verifies.

**What is excluded.**

- Liveness. `ExpiryRecoversWithinTtl` is checked only as safety fragments: the checker
  is run on bounded traces, and a bounded trace cannot show that something eventually
  happens.
- The eviction order under `NeverRefusedForCapacity`. The Allium has no rule for it and
  bounds no memory, so there is nothing to transcribe.
- Both `open question` blocks of the Allium. Each marks a product decision, and a model
  that took a side would lead the specification.

**What is true by representation.** An invariant may hold because the state cannot say
otherwise only where the Allium's own notion of identity makes it so. None of the six
invariants checked so far is one: leases are a list of entities, ended ones included,
so two active leases can name one pocket or one consumer, and a pocket's position is a
field two pockets can share. The state's shape does settle three invariants that are
not properties yet. In the Allium each is kept by a `not exists` guard and stated as
an invariant; in the model none can fail, so none checks that guard: a rule that
created a second entry would overwrite the first, or, in a set, change nothing. Two of
the three meet the criterion. The third does not, and is an exception this record
states and does not justify by it:

- `OnePocketPerKey`: the pockets are a map from a pocket key, because the Allium's
  vocabulary says a pocket is "named by a pocket key".
- `OneRecordPerKeyPerPocket`: the records are a map from a pocket key and a record key,
  because a record is "the one slot a record key has in a pocket".
- `UniqueConsumerId`: the joined consumers are a set of ids, and here the Allium's
  notion of identity does not make it so. `id` is a field of `Consumer`, the
  vocabulary names a consumer by what it does, and the invariant speaks of two
  consumers that share an id: two entities, where the set would hold one. A rule that
  joined an id already joined would leave the set as it was. The set is the shape the
  start needs while every consumer is joined there and no rule joins one. It stands
  until the joins are modelled; whether the consumers stay a set is decided with the
  rule that joins them, and this record is corrected then.

A lease has no such key in the Allium, so its identity is the model's own: its index in
the list, in the order of granting.

**What stands for a guarantee before its owner lands.** Two guarantees are checked in
part, each by properties of its own:

- `ExclusivePocket`, at the lease's level, by `OneActiveLeasePerPocket`,
  `OneActiveLeasePerConsumer`, `LeasedHasOneActiveLease` and
  `UnleasedHasNoActiveLease`. No record is handed out yet, so the guarantee's own
  words, "no other consumer is handed a record", have nothing to speak of.
- `ActionsNameTheirLease`, for a release, by `ActionsNameTheirLease_release`: when the
  step is a release and a rule fired, the lease it names was issued, active and that
  consumer's in `prev`. It reads `prev` and no `guard_` definition, and
  `UnansweredStepChangesNothing` says a release no rule answers changes nothing. One
  run by hand shows the case is reached: a release naming an ended lease while the
  same consumer holds the same pocket under a later lease was taken and refused. No
  gate repeats that run, and a release naming a lease never issued has no run of its
  own.

## Consequences

The design is checked for the first time, at small bounds, and every rule the model has
is known to be reachable there.

It costs a second text. A specification change that touches modelled behaviour is now
three edits: the Allium, the model, and the tests and code. Within the model a rule's
`ensures` are transcribed twice, in its action and in its effect, so that an action
cannot agree with itself; the two can still be wrong the same way if one is written by
reading the other. Its `requires` are transcribed once, in `guard_<Rule>`, which the
action and `FiredMatchesGuards` both read. That property holds the labels to the
guards. It does not hold a guard to the Allium. Three things do, each in part: a
reading; a witness, where the guard is too strong to fire at all; and a property that
states the same condition from `prev`, which only a release has, and which catches a
guard that is too weak and never one that is too strong.

None of the three catches a guard that refuses a step the Allium answers while its
rule still fires for other arguments. On a copy of the model, a claim whose guard also
asked for a limit of 0 passed every property and left every witness reached. No check
says that a step must be answered, so a guard that is too strong is held to the Allium
by reading alone.

It is bounds, not proof. A pass at five steps over three consumers says nothing about
six steps or four consumers, and nothing about the Rust: tying the model to the
implementations is later work.

`prev` is a second copy of the state in every state, so the checker carries the state
twice and a counterexample prints both.

`just check` now needs the Quint CLI. `just initialize` installs it, and a worktree
that has no CLI, or one that is not the pinned version, fails gate 21 until it runs
`just install-quint`, which reaches the network. The CI job that runs the gate and the release workflow install it
first. The gate reads the version the installed package records and refuses a linked
entry point; it does not hash the installed files.

The seed the model starts from, the properties it has and the lines under "Not yet
modelled" all move as the model grows. This record states the rules they move under,
and the file's header states where the model stands.

## What would reopen this

The model and the Allium drifting apart without a gate noticing, which would make the
second text a liability. A specification the pinned tools cannot check at the walk's
domains inside a CI job. Or the Allium gaining an executable semantics of its own,
which would make the transcription unnecessary.

## Related pages

- [Decision 0002: Specifications decide behaviour](0002-specs-are-the-source-of-truth.md)
- [Decision 0021: A project-managed Quint CLI](0021-project-managed-quint-cli.md)
- [Specifications](../explanation/specifications.md)
- [Work with the specifications](../how-to/work-with-the-specs.md)
- [Quality gates](../reference/quality-gates.md)
