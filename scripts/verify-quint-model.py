"""Read the Quint model and receipts for `just verify-quint` (scripts/verify-quint.sh).

Run as `python -I -B scripts/verify-quint-model.py <subcommand> ...`, on pixi's
Python, by the runner and `just check-quint-ceiling`. Standard library only.
Thirteen subcommands:

- `lists <model.json> <out>`: reads the model `quint parse --out` wrote and
  writes to <out> the lines `instance <module>`, `rule <Rule>`,
  `witness witness_<Rule>` and `property <name>`, the properties in source
  order. It classifies by name, as the README of the Quint model series fixes
  the naming (decision 0022), and refuses anything that breaks it.
- `files <dir>`: <dir> holds `pachinko.qnt`, a regular file, and no other
  `*.qnt` entry, a hidden one included.
- `same <a.json> <b.json> <name>...`: each named definition of module
  `pachinko` is the same in both parsed models, ids aside, and so is every
  other module but for the values its import gives the constants (QM05's
  zero-batch mutant sets one) and the order of its declarations and
  overrides, so the property a mutant names is the one the pass checked,
  resolved through the same import. <b.json> is a patched copy,
  so it is first held to the one-file and module-name rules of `lists`.
- `mutants <dir> <out>`: writes to <out> the names of the `*.patch` files in
  <dir>, less `.patch`, sorted, one per line; any entry that is not a regular
  file, a subdirectory included, is refused, and so is any that is not a
  `*.patch` file.
- `cut [--slugs] [--costs <costs-file> [--all-slugs <all-slugs-file>]] <list>
  <n> <dir>`: cuts the names (or, with `--slugs`, mutant slugs) in <list>, one
  per line, into <n> shards, and writes them to <dir>/1 to <dir>/<n>. Without
  `--costs`, items are dealt by position: the item at position j, counting from
  1, goes to shard ((j - 1) mod n) + 1. With `--costs <costs-file>`, properties
  (or, with `--slugs`, mutant slugs) are dealt by measured cost under decision
  0031: cost descending then input order (source order for properties, sorted
  slug order for mutants), each to the lightest shard then lowest shard number,
  with any unmeasured property counting as the dearest listed property row and
  any unmeasured mutant counting as the dearest listed mutant row of that
  instance, or 1 if that instance has none (scoped to <list>, while
  `--all-slugs <all-slugs-file>` validates all `mutant` rows against the whole
  mutant directory), and each shard written in input order. <dir> must be empty, and <n> no more than the items, so no
  shard is empty. If a write fails it removes the shards it wrote, as far as it
  can, and refuses.
- `partition [--slugs] <list> <shard>...`: refuses unless the shard files hold
  every name (or, with `--slugs`, mutant slug) of <list> once each between
  them, and nothing else. It writes nothing. It is apart from `cut`, and reads
  only the files it is given.
- `digests <out> <key> <path>...`: hashes each regular file <path> with SHA-256
  and writes `<key> <sha256>` lines to <out>.
- `patch-digests <mutants-dir> <slugs> <out>`: hashes `<mutants-dir>/<slug>.patch`
  with SHA-256 for each slug in <slugs> and writes `<slug> <sha256>` lines to <out>.
- `check-digests <expected> <key> <path>...`: re-hashes each fixed file <path>
  with SHA-256 and refuses, naming the file, if any differs from <expected> or
  is no longer a readable regular file.
- `check-patch-digests <mutants-dir> <slugs> <expected>`: re-hashes
  `<mutants-dir>/<slug>.patch` for each slug in <slugs> and refuses, naming the
  file, if any differs from <expected> or is no longer a readable regular file.
- `write-receipt <dest> <digests> <body> <seconds>`: writes one complete
  version-2 receipt atomically to <dest> without overwriting an existing entry;
  refuses with `already holds` if <dest> already exists.
- `join --costs <costs-file> <receipts> <dir> <digests> <bounds> <shards>
  <cut> <mutant-shards> <mutant-cut> <properties> <witnesses> <mutants> <out>`:
  reads every `*.receipt` file in <receipts> and refuses unless every part,
  pass shard, canary, witness, mutant shard, digest (including `costs`) and run
  count derived from the model, bounds, costs table and patches is present
  exactly once, in the join's fixed check order, with both pass and mutant
  shards matching the cost cut; writes `runs`, `receipts` and `seconds` to <out>.
- `ceiling <name> <start-file> [--now <epoch>]`: reads the Unix epoch seconds
  written to <start-file> by a Quint CI job's first step and refuses a missing,
  symlinked, empty, malformed or future start time, or elapsed seconds >=
  LEG_CEILING_SECONDS (1170 s: decision 0022's 20-minute ceiling less a 30 s
  buffer for GitHub's own job setup and post steps); on success prints one
  `verify-quint:` line naming <name>, elapsed seconds and the limit.

Every subcommand writes its result only on success, `cut` after a failed write
apart, to the path given, and prints nothing on stdout but a refusal (except
`ceiling`, which prints its one summary line on success): one
`verify-quint: FAILED:` line, then detail lines, and exit status 1. Any error,
a bad argument or an unreadable file included, is such a refusal.
"""

import hashlib
import json
import os
import re
import signal
import stat
import sys
import tempfile
import time

PREFIX = "verify-quint:"
# Decision 0022's 20-minute ceiling (1200 s) less a 30 s buffer for GitHub's
# own job setup and post steps (ruled 2026-12-15 under T67 Stop 1).
LEG_CEILING_SECONDS = 1170
# Receipt format bumped from 1 to 2 when the `costs` digest joined DIGEST_KEYS
# beside `bounds` (decision 0031), so version-1 receipts are refused at line 1.
RECEIPT_VERSION = "2"
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
INSTANCE = re.compile(r"pachinko_[a-z0-9_]+")
ENTRY = re.compile(r"[A-Za-z0-9._-]+")
SLUG = re.compile(r"[a-z0-9][a-z0-9-]*")
PATCH = re.compile(r"[a-z0-9][a-z0-9-]*\.patch")
COUNT = re.compile(r"[1-9][0-9]*")
NONNEG = re.compile(r"0|[1-9][0-9]*")
HEX64 = re.compile(r"[0-9a-f]{64}")
RULE_PREFIXES = ("guard_", "effect_", "witness_")
REQUIRED = ("Canary", "FiredMatchesGuards", "UnansweredStepChangesNothing")
DIGEST_KEYS = ("model", "bounds", "costs", "runner", "helper")
RECEIPT_KINDS = frozenset({
    "verify-quint-receipt",
    "model",
    "bounds",
    "costs",
    "runner",
    "helper",
    "part",
    "canary",
    "pass",
    "witness",
    "mutant",
    "seconds",
})
USAGE = (
    "usage: verify-quint-model.py lists <model.json> <out> | files <dir> | "
    "same <a.json> <b.json> <name>... | mutants <dir> <out> | "
    "cut [--slugs] [--costs <costs-file> [--all-slugs <all-slugs-file>]] <list> <n> <dir> | "
    "partition [--slugs] <list> <shard>... | "
    "digests <out> <key> <path>... | patch-digests <mutants-dir> <slugs> <out> | "
    "check-digests <expected> <key> <path>... | "
    "check-patch-digests <mutants-dir> <slugs> <expected> | "
    "write-receipt <dest> <digests> <body> <seconds> | "
    "join --costs <costs-file> <receipts> <dir> <digests> <bounds> <shards> <cut> "
    "<mutant-shards> <mutant-cut> <properties> <witnesses> <mutants> <out> | "
    "ceiling <name> <start-file> [--now <epoch>]"
)


class Refused(Exception):
    """A refusal: the FAILED line's text, then detail lines."""

    def __init__(self, message, *details):
        super().__init__(message)
        self.message = message
        self.details = details


def load(path):
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as error:
        raise Refused(f"cannot read the parsed model {path}: {error}") from error
    if not isinstance(data, dict) or not isinstance(data.get("modules"), list):
        raise Refused(f"cannot read the parsed model {path}: it has no list of modules")
    if data.get("errors"):
        raise Refused(
            f"the parsed model {path} records errors",
            *(str(error.get("explanation", error)) for error in data["errors"]),
        )
    return data


def check_files(data):
    """Every module is in the one file: no import, instance or export from another."""
    for module in data["modules"]:
        for decl in module["declarations"]:
            if decl.get("kind") in ("import", "instance", "export") and "fromSource" in decl:
                raise Refused(
                    f"{module['name']} takes {decl.get('protoName')} from another file: "
                    f"{decl['fromSource']}"
                )


def split_modules(data):
    """Returns the module `pachinko` and the instance modules, by name."""
    bases = [m for m in data["modules"] if m["name"] == "pachinko"]
    instances = []
    for module in data["modules"]:
        name = module["name"]
        if name == "pachinko":
            continue
        if not INSTANCE.fullmatch(name):
            raise Refused(
                f"module {name} is neither pachinko nor an instance named pachinko_<name>"
            )
        instances.append(module)
    if len(bases) != 1:
        raise Refused(f"the model has {len(bases)} modules named pachinko, not one")
    if not instances:
        raise Refused("no instance module: the model has no module named pachinko_<name>")
    return bases[0], instances


def check_instance(module):
    name = module["name"]
    imports = [
        d for d in module["declarations"]
        if d.get("kind") == "instance" and d.get("protoName") == "pachinko"
    ]
    if len(imports) != 1:
        raise Refused(f"{name} holds {len(imports)} imports of pachinko, not one")
    for decl in module["declarations"]:
        if decl is imports[0]:
            continue
        defined = decl.get("name", decl.get("protoName", decl.get("kind")))
        if (
            decl.get("kind") != "def"
            or not defined[:1].islower()
            or defined.startswith(RULE_PREFIXES)
            or decl.get("qualifier") in ("invariant", "observation", "temporal")
        ):
            raise Refused(
                f"{defined} in an instance ({name}): an instance holds its import of "
                "pachinko and lower-case helpers only, and the lists are read from "
                "pachinko alone, so the recipe would never name it"
            )


def strip_ids(value):
    if isinstance(value, dict):
        return {k: strip_ids(v) for k, v in value.items() if k != "id"}
    if isinstance(value, list):
        return [strip_ids(v) for v in value]
    return value


def witness_body(rule):
    return {
        "kind": "app",
        "opcode": "contains",
        "args": [{"kind": "name", "name": "fired"}, {"kind": "name", "name": rule}],
    }


def is_parameterless_val(decl):
    return (
        decl.get("kind") == "def"
        and decl.get("qualifier") == "val"
        and decl.get("expr", {}).get("kind") != "lambda"
    )


def read_lists(data):
    """Returns (instances, rules, witnesses, properties) of a parsed model."""
    check_files(data)
    base, instances = split_modules(data)
    for module in instances:
        check_instance(module)

    decls = sorted(base["declarations"], key=lambda d: d["id"])
    constructors = set()
    rules = None
    for decl in decls:
        if decl.get("kind") != "typedef":
            continue
        kind = decl.get("type", {}).get("kind")
        if kind != "sum":
            continue
        variants = [f["fieldName"] for f in decl["type"]["fields"]["fields"]]
        constructors.update(variants)
        if decl["name"] == "Rule":
            rules = variants
    if rules is None:
        raise Refused("the model has no sum type Rule, whose variants are the rules")

    found = {}
    upper = []
    prefixed = {prefix: {} for prefix in RULE_PREFIXES}
    for decl in decls:
        if decl.get("kind") == "typedef":
            continue
        name = decl.get("name", decl.get("protoName", decl.get("kind")))
        qualifier = decl.get("qualifier")
        if qualifier in ("invariant", "observation"):
            raise Refused(f"{name} uses the {qualifier} qualifier, which the README forbids")
        if name in constructors:
            continue
        if name[:1].isupper():
            if not is_parameterless_val(decl):
                raise Refused(
                    f"{name} is an upper-case definition that is not a parameterless val: "
                    "the README keeps upper-case names for properties"
                )
            found[name] = decl
            if name != "Canary":
                upper.append(decl)
            continue
        for prefix in RULE_PREFIXES:
            if name.startswith(prefix):
                if name[len(prefix):] not in rules:
                    raise Refused(f"{name} names no rule: Rule has {' '.join(rules)}")
                prefixed[prefix][name[len(prefix):]] = decl
    for rule in rules:
        for prefix, word in (("guard_", "guard"), ("effect_", "effect"), ("witness_", "witness")):
            if rule not in prefixed[prefix]:
                raise Refused(f"{rule} has no {word}: the model lacks {prefix}{rule}")
    for decl in sorted(prefixed["witness_"].values(), key=lambda d: d["id"]):
        rule = decl["name"][len("witness_"):]
        if decl.get("qualifier") != "val" or strip_ids(decl.get("expr")) != witness_body(rule):
            raise Refused(
                f"witness_{rule} is not fired.contains({rule}): the README's witness "
                "is that and nothing else, so that reaching it shows the rule fired"
            )
    for name in REQUIRED:
        if name not in found:
            raise Refused(f"the model has no {name}, which every run needs")

    properties = sorted(upper + list(prefixed["effect_"].values()), key=lambda d: d["id"])
    names = (
        [m["name"] for m in instances]
        + rules
        + [d["name"] for d in properties]
    )
    for name in names:
        if not NAME.fullmatch(name):
            raise Refused(f"{name!r} is not a plain name")
    return (
        [m["name"] for m in instances],
        rules,
        [f"witness_{rule}" for rule in rules],
        [d["name"] for d in properties],
    )


def write(path, lines):
    try:
        with open(path, "w", encoding="utf-8") as handle:
            handle.writelines(line + "\n" for line in lines)
    except OSError as error:
        raise Refused(f"cannot write {path}: {error}") from error


def cmd_lists(model, out):
    instances, rules, witnesses, properties = read_lists(load(model))
    write(
        out,
        [f"instance {n}" for n in instances]
        + [f"rule {n}" for n in rules]
        + [f"witness {n}" for n in witnesses]
        + [f"property {n}" for n in properties],
    )


def definition(data, name):
    base = next(m for m in data["modules"] if m["name"] == "pachinko")
    matches = [d for d in base["declarations"] if d.get("name") == name and d.get("kind") != "typedef"]
    return strip_ids(matches[0]) if len(matches) == 1 else None


def constants_aside(module):
    """The module, ids aside, each constant's value in an import blanked, and
    order aside: the parser sorts declarations by their dependencies, so a new
    value naming a helper moves it, and overrides keep their source order."""
    module = strip_ids(module)
    for decl in module["declarations"]:
        if decl.get("kind") == "instance":
            decl["overrides"] = sorted(
                ([name, None] for name, _ in decl.get("overrides", [])),
                key=lambda override: json.dumps(override, sort_keys=True),
            )
    module["declarations"] = sorted(
        module["declarations"], key=lambda decl: json.dumps(decl, sort_keys=True)
    )
    return module


def others(data):
    """Every module but `pachinko`, by name, as `constants_aside` gives it."""
    return {m["name"]: constants_aside(m) for m in data["modules"] if m["name"] != "pachinko"}


def cmd_same(model, copy, names):
    a = load(model)
    b = load(copy)
    check_files(b)
    split_modules(b)
    split_modules(a)
    left, right = others(a), others(b)
    for name in sorted(set(left) | set(right)):
        if left.get(name) != right.get(name):
            raise Refused(
                f"changes the instance {name}: a mutant edits module pachinko and, in an "
                "instance, the values of its constants alone, so that the property it "
                "names is the one the pass checked"
            )
    for name in names:
        left = definition(a, name)
        if left is None or left != definition(b, name):
            raise Refused(f"changes the property it names: {name}")


def shown(path, name):
    return path if ENTRY.fullmatch(name) else repr(path)


def cmd_files(directory):
    model = os.path.join(directory, "pachinko.qnt")
    found = False
    try:
        with os.scandir(directory) as entries:
            for entry in entries:
                name = entry.name
                if not name.endswith(".qnt"):
                    continue
                path = os.path.join(directory, name)
                if name != "pachinko.qnt":
                    raise Refused(
                        f"{shown(path, name)} is a second .qnt file in {directory}: "
                        "the model is pachinko.qnt alone"
                    )
                if not stat.S_ISREG(entry.stat(follow_symlinks=False).st_mode):
                    raise Refused(f"{model} is not a regular file")
                found = True
    except OSError as error:
        raise Refused(f"cannot read {directory}: {error}") from error
    if not found:
        raise Refused(f"{model}: pachinko.qnt is missing")


def cmd_mutants(directory, out):
    try:
        mode = os.lstat(directory).st_mode
    except FileNotFoundError:
        raise Refused(f"no mutant in {directory}: it does not exist") from None
    except OSError as error:
        raise Refused(f"cannot read {directory}: {error}") from error
    if not stat.S_ISDIR(mode):
        raise Refused(f"cannot read {directory}: it is not a directory")
    slugs = []
    try:
        with os.scandir(directory) as entries:
            for entry in entries:
                name = entry.name
                if not ENTRY.fullmatch(name) or (
                    name.endswith(".patch") and not PATCH.fullmatch(name)
                ):
                    raise Refused(f"{name!r} is not a valid name in {directory}")
                # Every entry, not only a *.patch one: a patch in a subdirectory
                # would otherwise never run, with nothing to say so.
                if not stat.S_ISREG(entry.stat(follow_symlinks=False).st_mode):
                    raise Refused(f"{directory}/{name} is not a regular file")
                # And nothing but a *.patch file: a mutant saved as `.diff` or
                # left as `.patch.bak` would otherwise never run either.
                if not name.endswith(".patch"):
                    raise Refused(
                        f"{directory}/{name} is not a *.patch file: "
                        "the directory holds mutants and nothing else"
                    )
                slugs.append(name[: -len(".patch")])
    except OSError as error:
        raise Refused(f"cannot read {directory}: {error}") from error
    if not slugs:
        raise Refused(f"no mutant in {directory}: it holds no *.patch file")
    write(out, sorted(slugs))


def read_text_lines(path, label):
    """Reads a non-empty UTF-8 LF-terminated file with no NUL bytes."""
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            text = handle.read()
    except (OSError, ValueError) as error:
        raise Refused(f"cannot read {label} {path}: {error}") from error
    if "\x00" in text:
        raise Refused(f"{path} holds a NUL byte")
    if not text:
        raise Refused(f"{path} is empty")
    if not text.endswith("\n"):
        raise Refused(f"{path} does not end with a newline")
    return text[:-1].split("\n")


def read_names(path, pattern=NAME, kind_label="plain name"):
    """The items in a file, one per line, each matching `pattern`."""
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            text = handle.read()
    except (OSError, ValueError) as error:
        raise Refused(f"cannot read the names in {path}: {error}") from error
    if not text:
        raise Refused(f"{path} holds no name")
    if not text.endswith("\n"):
        raise Refused(f"{path} does not end with a newline")
    names = text[:-1].split("\n")
    for number, name in enumerate(names, 1):
        if not pattern.fullmatch(name):
            raise Refused(f"{path} line {number} is not a {kind_label}: {name!r}")
    return names


def read_list(path, pattern=NAME, kind_label="plain name"):
    """The list a cut is made from, which names nothing twice."""
    names = read_names(path, pattern=pattern, kind_label=kind_label)
    seen = set()
    for name in names:
        if name in seen:
            raise Refused(f"{name} is twice in the list {path}")
        seen.add(name)
    return names


def read_costs_file(path):
    """Read `property <name> <seconds>` and `mutant <slug> <seconds>` rows (decision 0031)."""
    if not path:
        raise Refused("no costs file given")
    try:
        mode = os.lstat(path).st_mode
    except OSError as error:
        raise Refused(f"cannot read costs {path}: {error}") from error
    if not stat.S_ISREG(mode):
        raise Refused(f"{path} is not a regular file")
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            text = handle.read()
    except (OSError, ValueError) as error:
        raise Refused(f"cannot read costs {path}: {error}") from error
    if "\x00" in text:
        raise Refused(f"{path} holds a NUL byte")
    if "\r" in text:
        raise Refused(f"{path} holds a carriage return")
    if not text:
        raise Refused(f"{path} is empty")
    if not text.endswith("\n"):
        raise Refused(f"{path} does not end with a newline")

    property_costs = {}
    property_lines = {}
    mutant_costs = {}
    mutant_lines = {}
    for lineno, line in enumerate(text[:-1].split("\n"), 1):
        if not line or line.startswith("#"):
            continue
        parts = line.split(" ")
        if len(parts) != 3 or not COUNT.fullmatch(parts[2]):
            raise Refused(
                f"{path} line {lineno} is not 'property <name> <positive integer>' "
                f"or 'mutant <slug> <positive integer>': {line!r}"
            )
        kind, item, raw_cost = parts
        try:
            cost = int(raw_cost)
        except ValueError as error:
            raise Refused(
                f"{path} line {lineno} has an invalid cost: {raw_cost!r}"
            ) from error
        if kind == "property":
            if not NAME.fullmatch(item):
                raise Refused(
                    f"{path} line {lineno} is not 'property <name> <positive integer>': {line!r}"
                )
            if item in property_costs:
                raise Refused(f"property {item} is twice in {path}")
            property_costs[item] = cost
            property_lines[item] = lineno
        elif kind == "mutant":
            if not SLUG.fullmatch(item):
                raise Refused(
                    f"{path} line {lineno} is not 'mutant <slug> <positive integer>': {line!r}"
                )
            if item in mutant_costs:
                raise Refused(f"mutant {item} is twice in {path}")
            mutant_costs[item] = cost
            mutant_lines[item] = lineno
        else:
            raise Refused(
                f"{path} line {lineno} is not 'property <name> <positive integer>' "
                f"or 'mutant <slug> <positive integer>': {line!r}"
            )
    if not property_costs and not mutant_costs:
        raise Refused(f"{path} holds no cost")
    return property_costs, property_lines, mutant_costs, mutant_lines


def read_property_costs(path, properties):
    """Read `property` rows from `path` and refuse any name absent from `properties`."""
    property_costs, property_lines, _mutant_costs, _mutant_lines = read_costs_file(path)
    if not property_costs:
        raise Refused(f"{path} holds no property cost")
    properties_set = set(properties)
    for prop in property_costs:
        if prop not in properties_set:
            raise Refused(f"{prop} (in {path} line {property_lines[prop]}) is not a property")
    return property_costs


def read_mutant_costs(path, instance_slugs, all_slugs=None):
    """Read `mutant` rows for `instance_slugs`, checking all rows against `all_slugs`."""
    _property_costs, _property_lines, mutant_costs, mutant_lines = read_costs_file(path)
    valid_slugs = set(instance_slugs) if all_slugs is None else set(all_slugs)
    if all_slugs is not None:
        for slug in instance_slugs:
            if slug not in valid_slugs:
                raise Refused(f"{slug} is not in the mutant list")
    for slug in mutant_costs:
        if slug not in valid_slugs:
            raise Refused(f"{slug} (in {path} line {mutant_lines[slug]}) is not a mutant patch")
    return {slug: mutant_costs[slug] for slug in instance_slugs if slug in mutant_costs}


def cost_cut(names, shards, costs):
    """Deal `names` into `shards` bins dearest-first to the lightest shard (decision 0031)."""
    default_cost = max(costs.values(), default=1)
    order = {name: idx for idx, name in enumerate(names)}
    ranked = sorted(names, key=lambda name: (-costs.get(name, default_cost), order[name]))
    totals = [0] * shards
    bins = [[] for _ in range(shards)]
    for name in ranked:
        best = min(range(shards), key=lambda idx: (totals[idx], idx))
        bins[best].append(name)
        totals[best] += costs.get(name, default_cost)
    if any(not bucket for bucket in bins):
        raise Refused(f"cost cut left an empty shard across {shards} shards")
    return [sorted(bucket, key=lambda name: order[name]) for bucket in bins]


def cmd_cut(source, count, directory, slugs=False, costs_file=None, all_slugs_file=None):
    pattern = SLUG if slugs else NAME
    kind_label = "mutant slug" if slugs else "plain name"
    plural = "slugs" if slugs else "names"
    names = read_list(source, pattern=pattern, kind_label=kind_label)
    if not COUNT.fullmatch(count):
        raise Refused(f"the shard count {count!r} is not a whole number from 1 up")
    # By length first: int() refuses a string of thousands of digits.
    if len(count) > len(str(len(names))) or int(count) > len(names):
        raise Refused(f"{count} is more shards than the {len(names)} {plural} in {source}")
    shards = int(count)
    if costs_file is not None:
        if slugs:
            all_slugs = None
            if all_slugs_file is not None:
                all_slugs = read_list(all_slugs_file, pattern=SLUG, kind_label="mutant slug")
            costs = read_mutant_costs(costs_file, names, all_slugs=all_slugs)
        else:
            costs = read_property_costs(costs_file, names)
        shard_lists = cost_cut(names, shards, costs)
    else:
        shard_lists = [names[shard::shards] for shard in range(shards)]
    written = []
    try:
        if os.listdir(directory):
            raise Refused(f"{directory} is not empty: a cut writes its shards to an empty directory")
        for shard, items in enumerate(shard_lists):
            path = os.path.join(directory, str(shard + 1))
            with open(path, "x", encoding="utf-8") as handle:
                # Only once it is this cut's own: a refusal removes these.
                written.append(path)
                handle.writelines(name + "\n" for name in items)
    except OSError as error:
        for path in written:
            try:
                os.unlink(path)
            except OSError:
                pass
        raise Refused(f"cannot write the shards to {directory}: {error}") from error


def cmd_ceiling(name, start_file, now_arg=None):
    """Fail if elapsed job seconds from `start_file` reach LEG_CEILING_SECONDS."""
    if not name or not ENTRY.fullmatch(name):
        raise Refused(f"job or part name {name!r} is not valid")
    if not start_file:
        raise Refused("no start time file given")
    try:
        mode = os.lstat(start_file).st_mode
    except OSError as error:
        raise Refused(f"cannot read start time {start_file}: {error}") from error
    if not stat.S_ISREG(mode):
        raise Refused(f"{start_file} is not a regular file")
    try:
        with open(start_file, encoding="utf-8", newline="") as handle:
            text = handle.read()
    except (OSError, ValueError) as error:
        raise Refused(f"cannot read start time {start_file}: {error}") from error
    if "\x00" in text:
        raise Refused(f"{start_file} holds a NUL byte")
    if "\r" in text:
        raise Refused(f"{start_file} holds a carriage return")
    if not text:
        raise Refused(f"start time file {start_file} is empty")
    body = text[:-1] if text.endswith("\n") else text
    if not body:
        raise Refused(f"start time file {start_file} is empty")
    if "\n" in body or not COUNT.fullmatch(body):
        raise Refused(f"start time in {start_file} is malformed: {body!r}")
    try:
        start = int(body)
    except ValueError as error:
        raise Refused(f"start time in {start_file} is malformed: {body!r}") from error
    if now_arg is None:
        now = int(time.time())
    else:
        if not COUNT.fullmatch(now_arg):
            raise Refused(f"--now value {now_arg!r} is not a positive whole number")
        try:
            now = int(now_arg)
        except ValueError as error:
            raise Refused(f"--now value {now_arg!r} is not a positive whole number") from error
    if start > now:
        raise Refused(f"{name}: start time {start} is in the future (now {now})")
    elapsed = now - start
    if elapsed >= LEG_CEILING_SECONDS:
        raise Refused(
            f"{name}: elapsed {elapsed} s reached the {LEG_CEILING_SECONDS} s ceiling "
            "(decision 0022)"
        )
    print(f"{PREFIX} {name}: elapsed {elapsed} s, under the {LEG_CEILING_SECONDS} s ceiling")


def check_partition_items(names, source, paths, pattern=NAME, kind_label="plain name"):
    listed = set(names)
    holder = {}
    for path in paths:
        for name in read_names(path, pattern=pattern, kind_label=kind_label):
            if name not in listed:
                raise Refused(f"{name}, in the shard {path}, is not in the list {source}")
            if holder.get(name) == path:
                raise Refused(f"{name} is twice in the shard {path}")
            if name in holder:
                raise Refused(f"{name} is in two shards, {holder[name]} and {path}")
            holder[name] = path
    missing = [name for name in names if name not in holder]
    if missing:
        raise Refused(
            f"{missing[0]} is in no shard, of the list {source}",
            *(f"nor is {name}" for name in missing[1:]),
        )


def cmd_partition(source, paths, slugs=False):
    pattern = SLUG if slugs else NAME
    kind_label = "mutant slug" if slugs else "plain name"
    names = read_list(source, pattern=pattern, kind_label=kind_label)
    check_partition_items(names, source, paths, pattern=pattern, kind_label=kind_label)


def sha256_file(path):
    try:
        mode = os.lstat(path).st_mode
    except OSError as error:
        raise Refused(f"cannot read {path}: {error}") from error
    if not stat.S_ISREG(mode):
        raise Refused(f"{path} is not a regular file")
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as handle:
            for chunk in iter(lambda: handle.read(1 << 20), b""):
                digest.update(chunk)
    except OSError as error:
        raise Refused(f"cannot read {path}: {error}") from error
    return digest.hexdigest()


def cmd_digests(out, pairs):
    if len(pairs) < 2 or len(pairs) % 2 != 0:
        raise Refused(USAGE)
    lines = []
    for index in range(0, len(pairs), 2):
        key, path = pairs[index], pairs[index + 1]
        if not NAME.fullmatch(key):
            raise Refused(f"digest key {key!r} is not a plain name")
        lines.append(f"{key} {sha256_file(path)}")
    write(out, lines)


def cmd_patch_digests(mutants_dir, slugs_file, out):
    raw = read_text_lines(slugs_file, "slugs")
    lines = []
    seen = set()
    for lineno, slug in enumerate(raw, 1):
        if not SLUG.fullmatch(slug):
            raise Refused(f"{slugs_file} line {lineno} is not a patch slug: {slug!r}")
        if slug in seen:
            raise Refused(f"{slug} is twice in {slugs_file}")
        seen.add(slug)
        lines.append(f"{slug} {sha256_file(os.path.join(mutants_dir, slug + '.patch'))}")
    write(out, lines)


def read_digests_file(path):
    raw = read_text_lines(path, "digests")
    if len(raw) != len(DIGEST_KEYS):
        raise Refused(f"{path} holds {len(raw)} digest lines, not {len(DIGEST_KEYS)}")
    digests = {}
    for expected_key, line in zip(DIGEST_KEYS, raw):
        parts = line.split(" ")
        if len(parts) != 2 or parts[0] != expected_key or not HEX64.fullmatch(parts[1]):
            raise Refused(f"{path}: expected '{expected_key} <sha256>', found {line!r}")
        digests[expected_key] = parts[1]
    return digests


def cmd_check_digests(expected_file, pairs):
    if len(pairs) < 2 or len(pairs) % 2 != 0:
        raise Refused(USAGE)
    expected = read_digests_file(expected_file)
    seen = []
    for index in range(0, len(pairs), 2):
        key, path = pairs[index], pairs[index + 1]
        if key not in expected:
            raise Refused(f"digest key {key!r} is not in {expected_file}")
        seen.append(key)
        try:
            current = sha256_file(path)
        except Refused as error:
            raise Refused(f"{path} changed while the recipe ran", error.message) from None
        if current != expected[key]:
            raise Refused(
                f"{path} changed while the recipe ran",
                f"was {expected[key]}, now {current}",
            )
    if tuple(seen) != DIGEST_KEYS:
        raise Refused(f"check-digests checked {seen!r}, not {list(DIGEST_KEYS)!r}")


def cmd_check_patch_digests(mutants_dir, slugs_file, expected_file):
    expected_lines = read_text_lines(expected_file, "patch digests")
    expected = {}
    for lineno, line in enumerate(expected_lines, 1):
        parts = line.split(" ")
        if len(parts) != 2 or not SLUG.fullmatch(parts[0]) or not HEX64.fullmatch(parts[1]):
            raise Refused(f"{expected_file} line {lineno} is not '<slug> <sha256>': {line!r}")
        if parts[0] in expected:
            raise Refused(f"{parts[0]} is twice in {expected_file}")
        expected[parts[0]] = parts[1]
    slugs = read_names(slugs_file, pattern=SLUG, kind_label="mutant slug")
    seen = set()
    for slug in slugs:
        if slug in seen:
            raise Refused(f"{slug} is twice in {slugs_file}")
        seen.add(slug)
        if slug not in expected:
            raise Refused(f"{slug} is not in {expected_file}")
        path = os.path.join(mutants_dir, slug + ".patch")
        try:
            current = sha256_file(path)
        except Refused as error:
            raise Refused(f"{path} changed while the recipe ran", error.message) from None
        if current != expected[slug]:
            raise Refused(
                f"{path} changed while the recipe ran",
                f"was {expected[slug]}, now {current}",
            )


def cmd_write_receipt(dest, digests_file, body_file, seconds):
    if not dest:
        raise Refused("no receipt path given")
    if not NONNEG.fullmatch(seconds):
        raise Refused(f"receipt seconds {seconds!r} is not a non-negative whole number")
    digests = read_digests_file(digests_file)
    body_lines = read_text_lines(body_file, "receipt body")
    parent = os.path.dirname(dest) or "."
    name = os.path.basename(dest)
    if not name or not ENTRY.fullmatch(name):
        raise Refused(f"receipt name {name!r} is not a valid file name")
    trimmed_parent = parent.rstrip("/") or "/"
    try:
        parent_mode = os.lstat(trimmed_parent).st_mode
    except OSError as error:
        raise Refused(f"cannot access receipts directory {parent}: {error}") from error
    if not stat.S_ISDIR(parent_mode):
        raise Refused(f"{parent} is not a directory")
    try:
        os.lstat(dest)
    except FileNotFoundError:
        pass
    except OSError as error:
        raise Refused(f"cannot check {dest}: {error}") from error
    else:
        raise Refused(f"{parent} already holds {name}")

    lines = (
        [f"verify-quint-receipt {RECEIPT_VERSION}"]
        + [f"{key} {digests[key]}" for key in DIGEST_KEYS]
        + body_lines
        + [f"seconds {seconds}"]
    )
    payload = ("\n".join(lines) + "\n").encode("utf-8")

    # Defer HUP/INT/TERM while staging, publishing and cleaning up so a stopped
    # process never leaves a published receipt or a stray staging file behind.
    signaled = []
    previous_handlers = {}
    for sig_name in ("SIGHUP", "SIGINT", "SIGTERM"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            previous_handlers[sig] = signal.getsignal(sig)
            signal.signal(sig, lambda signum, _frame: signaled.append(signum))

    tmp_path = None
    linked = False
    published = False
    try:
        if signaled:
            raise Refused(f"interrupted by signal {signaled[0]} before writing {dest}")
        fd, tmp_path = tempfile.mkstemp(prefix=".verify-quint-receipt.", dir=parent)
        try:
            handle = os.fdopen(fd, "wb")
        except Exception:
            os.close(fd)
            raise
        with handle:
            handle.write(payload)
        os.chmod(tmp_path, 0o644)
        if signaled:
            raise Refused(f"interrupted by signal {signaled[0]} before publishing {dest}")
        try:
            os.link(tmp_path, dest)
        except FileExistsError:
            raise Refused(f"{parent} already holds {name}") from None
        linked = True
        try:
            os.unlink(tmp_path)
        except OSError as error:
            failed_staging = tmp_path
            tmp_path = None
            raise Refused(f"cannot remove staging file {failed_staging}: {error}") from error
        tmp_path = None
        if signaled:
            raise Refused(f"interrupted by signal {signaled[0]} while publishing {dest}")
        published = True
    except BaseException as exc:
        cleanup_details = []
        if linked:
            try:
                os.unlink(dest)
            except OSError as rm_error:
                cleanup_details.append(
                    f"also could not remove published receipt {dest}: {rm_error}"
                )
        if tmp_path is not None:
            try:
                os.unlink(tmp_path)
            except OSError as rm_error:
                cleanup_details.append(
                    f"also could not remove staging file {tmp_path}: {rm_error}"
                )
        if isinstance(exc, Refused):
            if cleanup_details:
                raise Refused(exc.message, *exc.details, *cleanup_details) from exc
            raise
        if isinstance(exc, OSError):
            raise Refused(f"cannot write {dest}: {exc}", *cleanup_details) from exc
        if cleanup_details:
            raise Refused(
                f"interrupted while writing {dest}: {type(exc).__name__}: {exc}",
                *cleanup_details,
            ) from exc
        raise
    finally:
        if not published:
            for sig, handler in previous_handlers.items():
                signal.signal(sig, handler)


def read_instance_ints(path, label):
    raw = read_text_lines(path, label)
    ordered = []
    mapping = {}
    for lineno, line in enumerate(raw, 1):
        parts = line.split(" ")
        if len(parts) != 2 or not INSTANCE.fullmatch(parts[0]) or not COUNT.fullmatch(parts[1]):
            raise Refused(f"{path} line {lineno} is not '<instance> <n>': {line!r}")
        inst, val = parts[0], int(parts[1])
        if inst in mapping:
            raise Refused(f"{inst} is twice in {path}")
        ordered.append(inst)
        mapping[inst] = val
    return ordered, mapping


def read_expected_mutants(path):
    raw = read_text_lines(path, "expected mutants")
    slugs = []
    mapping = {}
    for lineno, line in enumerate(raw, 1):
        parts = line.split(" ")
        if (
            len(parts) != 4
            or not SLUG.fullmatch(parts[0])
            or not INSTANCE.fullmatch(parts[1])
            or not NAME.fullmatch(parts[2])
            or not HEX64.fullmatch(parts[3])
        ):
            raise Refused(f"{path} line {lineno} is malformed: {line!r}")
        slug, inst, prop, sha = parts
        if slug in mapping:
            raise Refused(f"{slug} is twice in {path}")
        slugs.append(slug)
        mapping[slug] = (inst, prop, sha)
    return slugs, mapping


def parse_receipt(path):
    """Parses one receipt file, refusing unknown kinds first, then structural errors."""
    raw_lines = read_text_lines(path, "receipt")
    tokenized = []
    for lineno, line in enumerate(raw_lines, 1):
        if not line or "\r" in line:
            raise Refused(f"{path} line {lineno} is blank or holds a carriage return")
        fields = line.split(" ")
        if "" in fields:
            raise Refused(f"{path} line {lineno} holds an extra space: {line!r}")
        kind = fields[0]
        if kind not in RECEIPT_KINDS:
            raise Refused(
                f"{path} line {lineno} is of a kind this recipe does not know, {kind!r}: {line!r}"
            )
        tokenized.append((lineno, line, fields))

    min_lines = len(DIGEST_KEYS) + 3
    if len(tokenized) < min_lines:
        raise Refused(f"{path} is truncated: it holds {len(tokenized)} lines")

    lineno, line, fields = tokenized[0]
    if fields != ["verify-quint-receipt", RECEIPT_VERSION]:
        raise Refused(
            f"{path} line {lineno} is not 'verify-quint-receipt {RECEIPT_VERSION}': {line!r}"
        )

    digests = {}
    for offset, expected_key in enumerate(DIGEST_KEYS, 1):
        lineno, line, fields = tokenized[offset]
        if len(fields) != 2 or fields[0] != expected_key or not HEX64.fullmatch(fields[1]):
            raise Refused(f"{path} line {lineno} is not '{expected_key} <sha256>': {line!r}")
        digests[expected_key] = fields[1]

    lineno, line, fields = tokenized[-1]
    if len(fields) != 2 or fields[0] != "seconds" or not NONNEG.fullmatch(fields[1]):
        raise Refused(f"{path} line {lineno} is not 'seconds <n>': {line!r}")
    seconds = int(fields[1])

    parts = []
    current_items = None
    for lineno, line, fields in tokenized[len(DIGEST_KEYS) + 1 : -1]:
        kind = fields[0]
        if kind == "part":
            if len(fields) != 2 or not ENTRY.fullmatch(fields[1]):
                raise Refused(f"{path} line {lineno} is not 'part <name>': {line!r}")
            current_items = []
            parts.append((fields[1], current_items))
            continue
        if current_items is None:
            raise Refused(f"{path} line {lineno}: {kind} appears before any 'part' line")
        if kind == "canary":
            if (
                len(fields) != 4
                or not NAME.fullmatch(fields[1])
                or not COUNT.fullmatch(fields[2])
                or not COUNT.fullmatch(fields[3])
            ):
                raise Refused(
                    f"{path} line {lineno} is not 'canary <instance> <bound> <count>': {line!r}"
                )
            current_items.append(("canary", fields[1], int(fields[2]), int(fields[3])))
        elif kind == "pass":
            if (
                len(fields) < 4
                or not NAME.fullmatch(fields[1])
                or not COUNT.fullmatch(fields[2])
                or any(not NAME.fullmatch(name) for name in fields[3:])
            ):
                raise Refused(
                    f"{path} line {lineno} is not 'pass <instance> <bound> <names>': {line!r}"
                )
            current_items.append(("pass", fields[1], int(fields[2]), tuple(fields[3:])))
        elif kind == "witness":
            if (
                len(fields) != 4
                or not NAME.fullmatch(fields[1])
                or not COUNT.fullmatch(fields[2])
                or not NAME.fullmatch(fields[3])
            ):
                raise Refused(
                    f"{path} line {lineno} is not 'witness <instance> <bound> <name>': {line!r}"
                )
            current_items.append(("witness", fields[1], int(fields[2]), fields[3]))
        elif kind == "mutant":
            if (
                len(fields) != 6
                or not SLUG.fullmatch(fields[1])
                or not NAME.fullmatch(fields[2])
                or not COUNT.fullmatch(fields[3])
                or not NAME.fullmatch(fields[4])
                or not HEX64.fullmatch(fields[5])
            ):
                raise Refused(
                    f"{path} line {lineno} is not "
                    f"'mutant <slug> <instance> <bound> <property> <sha256>': {line!r}"
                )
            current_items.append(
                ("mutant", fields[1], fields[2], int(fields[3]), fields[4], fields[5])
            )
        else:
            raise Refused(f"{path} line {lineno}: {kind} may not appear in the body of a receipt")

    if not parts:
        raise Refused(f"{path} holds no 'part' line")

    return {
        "path": path,
        "digests": digests,
        "parts": parts,
        "seconds": seconds,
    }


def list_receipt_paths(receipts_dir):
    if not receipts_dir:
        raise Refused("no receipts directory given")
    trimmed = receipts_dir.rstrip("/") or "/"
    try:
        mode = os.lstat(trimmed).st_mode
    except FileNotFoundError:
        raise Refused(f"no receipt in {receipts_dir}: it does not exist") from None
    except OSError as error:
        raise Refused(f"cannot read {receipts_dir}: {error}") from error
    if not stat.S_ISDIR(mode):
        raise Refused(f"cannot read {receipts_dir}: it is not a directory")
    paths = []
    try:
        with os.scandir(receipts_dir) as entries:
            for entry in entries:
                name = entry.name
                if not ENTRY.fullmatch(name):
                    raise Refused(f"{name!r} is not a valid name in {receipts_dir}")
                if not stat.S_ISREG(entry.stat(follow_symlinks=False).st_mode):
                    raise Refused(f"{receipts_dir}/{name} is not a regular file")
                if not name.endswith(".receipt"):
                    raise Refused(
                        f"{receipts_dir}/{name} is not a *.receipt file: "
                        "the directory holds receipts and nothing else"
                    )
                paths.append(os.path.join(receipts_dir, name))
    except OSError as error:
        raise Refused(f"cannot read {receipts_dir}: {error}") from error
    if not paths:
        raise Refused(f"no receipt in {receipts_dir}: it holds no *.receipt file")
    return sorted(paths)


def check_join_digests_and_bounds(receipts, expected_digests, bounds_map):
    """Check 1: model, bounds, costs, runner, helper digests and each run's instance bound."""
    for receipt in receipts:
        path = receipt["path"]
        for key in DIGEST_KEYS:
            if receipt["digests"][key] != expected_digests[key]:
                raise Refused(
                    f"{path}: {key} digest {receipt['digests'][key]} was made on another {key}"
                )
        for _part_name, items in receipt["parts"]:
            for item in items:
                kind = item[0]
                if kind == "mutant":
                    label = f"mutant {item[1]}"
                    inst, bound = item[2], item[3]
                else:
                    label = f"{kind} line"
                    inst, bound = item[1], item[2]
                if inst not in bounds_map:
                    raise Refused(
                        f"{path}: {label} names {inst}, which was made on another model"
                    )
                if bound != bounds_map[inst]:
                    raise Refused(
                        f"{path}: {label} for {inst} at bound {bound} was made on another bound"
                    )


def check_join_parts(receipts, expected_parts, part_info, dir_label):
    """Check 5, in the order of its sentence: foreign, missing, duplicate."""
    for receipt in receipts:
        for part_name, _items in receipt["parts"]:
            if part_name not in part_info:
                raise Refused(f"{part_name} (in {receipt['path']}) is not a part of {dir_label}")
    holders = {part_name: [] for part_name in expected_parts}
    for receipt in receipts:
        for part_name, _items in receipt["parts"]:
            holders[part_name].append(receipt["path"])
    for part_name in expected_parts:
        if not holders[part_name]:
            raise Refused(f"no receipt for {part_name}")
    for part_name in expected_parts:
        if len(holders[part_name]) > 1:
            raise Refused(
                f"two receipts for {part_name}: {', '.join(holders[part_name])}"
            )


def check_join_passes(receipts, instances, expected_properties, properties_set, dir_label):
    """Check 2: for each instance, pass lines partition the property list."""
    for inst in instances:
        holder = {}
        for receipt in receipts:
            path = receipt["path"]
            for _part_name, items in receipt["parts"]:
                for item in items:
                    if item[0] != "pass" or item[1] != inst:
                        continue
                    for prop in item[3]:
                        if prop not in properties_set:
                            raise Refused(f"{prop} (in {path}) is not a property of {dir_label}")
                        if prop in holder:
                            raise Refused(
                                f"{prop} for {inst} is in two pass receipts: "
                                f"{holder[prop]} and {path}"
                            )
                        holder[prop] = path
        missing = [prop for prop in expected_properties if prop not in holder]
        if missing:
            raise Refused(
                f"{missing[0]} for {inst} is in no pass receipt",
                *(f"nor is {prop}" for prop in missing[1:]),
            )


def check_join_canaries(receipts, instances, expected_canary_count):
    """Check 3: every receipt holding a pass line for an instance holds its canary with p + 1."""
    for receipt in receipts:
        path = receipt["path"]
        for inst in instances:
            has_pass = any(
                item[0] == "pass" and item[1] == inst
                for _part_name, items in receipt["parts"]
                for item in items
            )
            if not has_pass:
                continue
            canaries = [
                item
                for _part_name, items in receipt["parts"]
                for item in items
                if item[0] == "canary" and item[1] == inst
            ]
            if not canaries:
                raise Refused(f"{path} holds a pass and no canary for {inst}")
            if len(canaries) > 1:
                raise Refused(f"{path} holds {len(canaries)} canaries for {inst}, not 1")
            if canaries[0][3] != expected_canary_count:
                raise Refused(
                    f"{path}: canary for {inst} checked {canaries[0][3]} state invariants, "
                    f"not {expected_canary_count}"
                )


def check_join_witnesses(receipts, instances, expected_witnesses, witnesses_set, dir_label):
    """Check 4 (witnesses): every witness of every instance is in exactly one receipt."""
    for inst in instances:
        seen = {}
        for receipt in receipts:
            path = receipt["path"]
            for _part_name, items in receipt["parts"]:
                for item in items:
                    if item[0] != "witness" or item[1] != inst:
                        continue
                    wname = item[3]
                    if wname not in witnesses_set:
                        raise Refused(f"{wname} (in {path}) is not a witness of {dir_label}")
                    if wname in seen:
                        raise Refused(
                            f"two receipts for witness {wname} on {inst}: {seen[wname]} and {path}"
                        )
                    seen[wname] = path
        for wname in expected_witnesses:
            if wname not in seen:
                raise Refused(f"no receipt for witness {wname} on {inst}")


def check_join_patches(receipts, expected_mutant_slugs, expected_mutants, dir_label):
    """Check 4 (patches): every patch is in exactly one receipt with matching instance/prop/sha."""
    seen = {}
    for receipt in receipts:
        path = receipt["path"]
        for _part_name, items in receipt["parts"]:
            for item in items:
                if item[0] != "mutant":
                    continue
                _kind, slug, inst, _bound, prop, sha = item
                if slug not in expected_mutants:
                    raise Refused(f"{slug} (in {path}) is not a patch of {dir_label}")
                if slug in seen:
                    raise Refused(f"two receipts for mutant {slug}: {seen[slug]} and {path}")
                exp_inst, exp_prop, exp_sha = expected_mutants[slug]
                if (inst, prop, sha) != (exp_inst, exp_prop, exp_sha):
                    raise Refused(
                        f"{slug} (in {path}) was made on another patch "
                        f"(got {inst} {prop} {sha}, expected {exp_inst} {exp_prop} {exp_sha})"
                    )
                seen[slug] = path
    for slug in expected_mutant_slugs:
        if slug not in seen:
            raise Refused(f"no receipt for mutant {slug}")


def check_join_part_ownership(
    receipts,
    part_info,
    expected_shard_names,
    expected_witnesses,
    witnesses_set,
    expected_mutant_shard_slugs,
):
    """Check 7: each part holds what is its own, and nothing else."""
    for receipt in receipts:
        path = receipt["path"]
        first_pass_part = {}
        for part_name, _items in receipt["parts"]:
            info = part_info[part_name]
            if info[0] == "pass" and info[1] not in first_pass_part:
                first_pass_part[info[1]] = part_name
        for part_name, items in receipt["parts"]:
            info = part_info[part_name]
            if info[0] == "pass":
                _tag, inst, k, _n = info
                is_first = first_pass_part.get(inst) == part_name
                want_names = expected_shard_names[(inst, k)]
                want_set = set(want_names)
                seen_canary = False
                seen_pass = False
                pass_items = []
                for item in items:
                    kind = item[0]
                    if kind == "canary":
                        if item[1] != inst or not is_first:
                            raise Refused(
                                f"under {part_name} (in {path}), canary {item[1]} "
                                "belongs to another part"
                            )
                        if seen_pass:
                            raise Refused(
                                f"under {part_name} (in {path}), canary {item[1]} "
                                "follows pass (belongs to another part)"
                            )
                        if seen_canary:
                            raise Refused(
                                f"under {part_name} (in {path}), extra canary {item[1]} "
                                "belongs to another part"
                            )
                        seen_canary = True
                    elif kind == "pass":
                        if item[1] != inst:
                            raise Refused(
                                f"under {part_name} (in {path}), {item[3][0]} "
                                "belongs to another part"
                            )
                        for prop in item[3]:
                            if prop not in want_set:
                                raise Refused(
                                    f"under {part_name} (in {path}), {prop} "
                                    "belongs to another part"
                                )
                        seen_pass = True
                        pass_items.append(item)
                    elif kind == "witness":
                        raise Refused(
                            f"under {part_name} (in {path}), {item[3]} belongs to another part"
                        )
                    elif kind == "mutant":
                        raise Refused(
                            f"under {part_name} (in {path}), {item[1]} belongs to another part"
                        )
                if is_first and not seen_canary:
                    raise Refused(
                        f"under {part_name} (in {path}), missing canary for {inst} "
                        "(belongs to another part)"
                    )
                if len(pass_items) != 1:
                    raise Refused(
                        f"under {part_name} (in {path}), pass lines count is {len(pass_items)}, "
                        "not 1 (belongs to another part)"
                    )
                if pass_items[0][3] != want_names:
                    for got_prop, want_prop in zip(pass_items[0][3], want_names):
                        if got_prop != want_prop:
                            raise Refused(
                                f"under {part_name} (in {path}), {got_prop} is out of shard order "
                                f"(expected {want_prop}; belongs to another part)"
                            )
                    raise Refused(
                        f"under {part_name} (in {path}), pass properties do not match shard {k} "
                        "(belongs to another part)"
                    )
            elif info[0] == "witnesses":
                _tag, inst = info
                found_w = []
                for item in items:
                    kind = item[0]
                    if kind == "witness":
                        if item[1] != inst:
                            raise Refused(
                                f"under {part_name} (in {path}), {item[3]} belongs to another part"
                            )
                        found_w.append(item[3])
                    elif kind == "canary":
                        raise Refused(
                            f"under {part_name} (in {path}), canary {item[1]} "
                            "belongs to another part"
                        )
                    elif kind == "pass":
                        raise Refused(
                            f"under {part_name} (in {path}), {item[3][0]} belongs to another part"
                        )
                    elif kind == "mutant":
                        raise Refused(
                            f"under {part_name} (in {path}), {item[1]} belongs to another part"
                        )
                if len(found_w) != len(expected_witnesses) or set(found_w) != witnesses_set:
                    raise Refused(
                        f"under {part_name} (in {path}), witnesses do not match {inst} "
                        "(belongs to another part)"
                    )
            elif info[0] == "mutants":
                _tag, inst, k, _m = info
                want_slugs = expected_mutant_shard_slugs[(inst, k)]
                want_slug_set = set(want_slugs)
                found_m = []
                for item in items:
                    kind = item[0]
                    if kind == "mutant":
                        if item[1] not in want_slug_set:
                            raise Refused(
                                f"under {part_name} (in {path}), {item[1]} belongs to another part"
                            )
                        found_m.append(item[1])
                    elif kind == "canary":
                        raise Refused(
                            f"under {part_name} (in {path}), canary {item[1]} "
                            "belongs to another part"
                        )
                    elif kind == "pass":
                        raise Refused(
                            f"under {part_name} (in {path}), {item[3][0]} belongs to another part"
                        )
                    elif kind == "witness":
                        raise Refused(
                            f"under {part_name} (in {path}), {item[3]} belongs to another part"
                        )
                if len(found_m) != len(want_slugs) or set(found_m) != want_slug_set:
                    raise Refused(
                        f"under {part_name} (in {path}), mutants do not match {inst} shard {k} "
                        "(belongs to another part)"
                    )


def check_join_cost_cut(instances, expected_properties, shards_map, cut_dir, expected_shard_names, costs_file):
    """Verify every pass shard in `cut_dir` matches the cost cut from `costs_file`."""
    costs = read_property_costs(costs_file, expected_properties)
    for inst in instances:
        n_shards = shards_map[inst]
        expected_bins = cost_cut(expected_properties, n_shards, costs)
        for k, want_items in enumerate(expected_bins, 1):
            shard_path = os.path.join(cut_dir, inst, str(k))
            if expected_shard_names[(inst, k)] != tuple(want_items):
                raise Refused(
                    f"{shard_path} does not match the cost cut of {inst}'s properties"
                )


def check_join_mutant_cost_cut(
    instances,
    instance_mutants,
    expected_mutant_slugs,
    mutant_shards_map,
    mutant_cut_dir,
    expected_mutant_shard_slugs,
    costs_file,
):
    """Verify mutant rows name real patches and every mutant shard matches the cost cut."""
    _prop_costs, _prop_lines, mutant_costs, mutant_lines = read_costs_file(costs_file)
    all_slugs_set = set(expected_mutant_slugs)
    for slug in mutant_costs:
        if slug not in all_slugs_set:
            raise Refused(f"{slug} (in {costs_file} line {mutant_lines[slug]}) is not a mutant patch")
    for inst in instances:
        if not instance_mutants[inst]:
            continue
        inst_costs = {slug: mutant_costs[slug] for slug in instance_mutants[inst] if slug in mutant_costs}
        expected_bins = cost_cut(instance_mutants[inst], mutant_shards_map[inst], inst_costs)
        for k, want_slugs in enumerate(expected_bins, 1):
            m_shard_path = os.path.join(mutant_cut_dir, inst, str(k))
            if expected_mutant_shard_slugs[(inst, k)] != tuple(want_slugs):
                raise Refused(
                    f"{m_shard_path} does not match the cost cut of {inst}'s mutants"
                )


def cmd_join(
    receipts_dir,
    dir_label,
    digests_file,
    bounds_file,
    shards_file,
    cut_dir,
    mutant_shards_file,
    mutant_cut_dir,
    properties_file,
    witnesses_file,
    mutants_file,
    out,
    costs_file,
):
    expected_digests = read_digests_file(digests_file)
    instances, bounds_map = read_instance_ints(bounds_file, "bounds")
    shard_instances, shards_map = read_instance_ints(shards_file, "shards")
    if set(shard_instances) != set(instances):
        raise Refused(f"{shards_file} does not list the same instances as {bounds_file}")
    mutant_shard_instances, mutant_shards_map = read_instance_ints(
        mutant_shards_file, "mutant-shards"
    )
    expected_properties = read_list(properties_file)
    properties_set = set(expected_properties)
    expected_witnesses = read_list(witnesses_file)
    witnesses_set = set(expected_witnesses)
    expected_mutant_slugs, expected_mutants = read_expected_mutants(mutants_file)

    expected_shard_names = {}
    for inst in instances:
        n_shards = shards_map[inst]
        shard_paths = [os.path.join(cut_dir, inst, str(k)) for k in range(1, n_shards + 1)]
        cmd_partition(properties_file, shard_paths)
        for k, shard_path in enumerate(shard_paths, 1):
            expected_shard_names[(inst, k)] = tuple(read_list(shard_path))
    check_join_cost_cut(
        instances,
        expected_properties,
        shards_map,
        cut_dir,
        expected_shard_names,
        costs_file,
    )

    instance_mutants = {inst: [] for inst in instances}
    for slug in expected_mutant_slugs:
        m_inst = expected_mutants[slug][0]
        if m_inst not in instance_mutants:
            raise Refused(f"{slug} names {m_inst}, which is not in {bounds_file}")
        instance_mutants[m_inst].append(slug)

    for inst in mutant_shard_instances:
        if inst not in bounds_map:
            raise Refused(f"{mutant_shards_file} names {inst}, which is not in {bounds_file}")
        if not instance_mutants[inst]:
            raise Refused(
                f"{mutant_shards_map[inst]} is more shards than the 0 patches for {inst}"
            )

    expected_mutant_shard_slugs = {}
    for inst in instances:
        if not instance_mutants[inst]:
            continue
        if inst not in mutant_shards_map:
            raise Refused(f"{mutant_shards_file} does not list {inst}")
        m_shards = mutant_shards_map[inst]
        if m_shards > len(instance_mutants[inst]):
            raise Refused(
                f"{m_shards} is more shards than the {len(instance_mutants[inst])} patches "
                f"for {inst}"
            )
        m_shard_paths = [
            os.path.join(mutant_cut_dir, inst, str(k)) for k in range(1, m_shards + 1)
        ]
        check_partition_items(
            instance_mutants[inst],
            mutants_file,
            m_shard_paths,
            pattern=SLUG,
            kind_label="mutant slug",
        )
        for k, m_shard_path in enumerate(m_shard_paths, 1):
            shard_slugs = tuple(read_list(m_shard_path, pattern=SLUG, kind_label="mutant slug"))
            expected_mutant_shard_slugs[(inst, k)] = shard_slugs
    check_join_mutant_cost_cut(
        instances,
        instance_mutants,
        expected_mutant_slugs,
        mutant_shards_map,
        mutant_cut_dir,
        expected_mutant_shard_slugs,
        costs_file,
    )

    expected_parts = []
    part_info = {}
    for inst in instances:
        n_shards = shards_map[inst]
        for k in range(1, n_shards + 1):
            name = f"{inst}.pass-{k}of{n_shards}"
            expected_parts.append(name)
            part_info[name] = ("pass", inst, k, n_shards)
        w_part = f"{inst}.witnesses"
        expected_parts.append(w_part)
        part_info[w_part] = ("witnesses", inst)
    for inst in instances:
        if instance_mutants[inst]:
            m_shards = mutant_shards_map[inst]
            for k in range(1, m_shards + 1):
                m_part = f"{inst}.mutants-{k}of{m_shards}"
                expected_parts.append(m_part)
                part_info[m_part] = ("mutants", inst, k, m_shards)

    # Stage 0: list and parse every receipt (unknown kinds fail first).
    receipt_paths = list_receipt_paths(receipts_dir)
    receipts = [parse_receipt(path) for path in receipt_paths]

    # Stage 1 (Check 1): digests and instance bounds.
    check_join_digests_and_bounds(receipts, expected_digests, bounds_map)

    # Stage 2 (Check 5, in sentence order): foreign, missing, duplicate parts.
    check_join_parts(receipts, expected_parts, part_info, dir_label)

    # Stage 3 (Check 2): pass lines partition the properties for each instance.
    check_join_passes(receipts, instances, expected_properties, properties_set, dir_label)

    # Stage 4 (Check 3): every receipt with a pass line holds its instance's canary (p + 1).
    check_join_canaries(receipts, instances, len(expected_properties) + 1)

    # Stage 5 (Check 4, witnesses): every witness of every instance once.
    check_join_witnesses(receipts, instances, expected_witnesses, witnesses_set, dir_label)

    # Stage 6 (Check 4, patches): every patch once with matching instance, property, sha256.
    check_join_patches(receipts, expected_mutant_slugs, expected_mutants, dir_label)

    # Stage 7 (Check 7): each part holds what is its own, and nothing else.
    check_join_part_ownership(
        receipts,
        part_info,
        expected_shard_names,
        expected_witnesses,
        witnesses_set,
        expected_mutant_shard_slugs,
    )

    # Stage 8 (Check 6): total run count across all receipts.
    actual_runs = sum(
        len(items)
        for receipt in receipts
        for _part_name, items in receipt["parts"]
    )
    expected_canaries = sum(
        1
        for receipt in receipts
        for inst in instances
        if any(
            item[0] == "pass" and item[1] == inst
            for _part_name, items in receipt["parts"]
            for item in items
        )
    )
    expected_pass_runs = sum(shards_map[inst] for inst in instances)
    expected_witness_runs = len(instances) * len(expected_witnesses)
    expected_mutant_runs = len(expected_mutant_slugs)
    expected_runs = (
        expected_canaries + expected_pass_runs + expected_witness_runs + expected_mutant_runs
    )
    if actual_runs != expected_runs:
        raise Refused(
            f"receipts record {actual_runs} runs, not the {expected_runs} that {dir_label} needs"
        )

    total_seconds = sum(receipt["seconds"] for receipt in receipts)
    write(
        out,
        [
            f"runs {actual_runs}",
            f"receipts {len(receipts)}",
            f"seconds {total_seconds}",
        ],
    )


def main(argv):
    if len(argv) == 3 and argv[0] == "lists":
        cmd_lists(argv[1], argv[2])
    elif len(argv) == 2 and argv[0] == "files":
        cmd_files(argv[1])
    elif len(argv) >= 4 and argv[0] == "same":
        cmd_same(argv[1], argv[2], argv[3:])
    elif len(argv) == 3 and argv[0] == "mutants":
        cmd_mutants(argv[1], argv[2])
    elif len(argv) == 4 and argv[0] == "cut":
        cmd_cut(argv[1], argv[2], argv[3])
    elif len(argv) == 5 and argv[0] == "cut" and argv[1] == "--slugs":
        cmd_cut(argv[2], argv[3], argv[4], slugs=True)
    elif len(argv) == 6 and argv[0] == "cut" and argv[1] == "--costs":
        cmd_cut(argv[3], argv[4], argv[5], costs_file=argv[2])
    elif len(argv) == 7 and argv[0] == "cut" and argv[1] == "--slugs" and argv[2] == "--costs":
        cmd_cut(argv[4], argv[5], argv[6], slugs=True, costs_file=argv[3])
    elif (
        len(argv) == 9
        and argv[0] == "cut"
        and argv[1] == "--slugs"
        and argv[2] == "--costs"
        and argv[4] == "--all-slugs"
    ):
        cmd_cut(argv[6], argv[7], argv[8], slugs=True, costs_file=argv[3], all_slugs_file=argv[5])
    elif len(argv) >= 3 and argv[0] == "partition" and argv[1] != "--slugs":
        cmd_partition(argv[1], argv[2:])
    elif len(argv) >= 4 and argv[0] == "partition" and argv[1] == "--slugs":
        cmd_partition(argv[2], argv[3:], slugs=True)
    elif len(argv) >= 4 and argv[0] == "digests":
        cmd_digests(argv[1], argv[2:])
    elif len(argv) == 4 and argv[0] == "patch-digests":
        cmd_patch_digests(argv[1], argv[2], argv[3])
    elif len(argv) >= 4 and argv[0] == "check-digests":
        cmd_check_digests(argv[1], argv[2:])
    elif len(argv) == 4 and argv[0] == "check-patch-digests":
        cmd_check_patch_digests(argv[1], argv[2], argv[3])
    elif len(argv) == 5 and argv[0] == "write-receipt":
        cmd_write_receipt(argv[1], argv[2], argv[3], argv[4])
    elif len(argv) == 15 and argv[0] == "join" and argv[1] == "--costs":
        cmd_join(*argv[3:], costs_file=argv[2])
    elif len(argv) == 3 and argv[0] == "ceiling":
        cmd_ceiling(argv[1], argv[2])
    elif len(argv) == 5 and argv[0] == "ceiling" and argv[3] == "--now":
        cmd_ceiling(argv[1], argv[2], now_arg=argv[4])
    else:
        raise Refused(USAGE)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Refused as refusal:
        print(f"{PREFIX} FAILED: {refusal.message}")
        for detail in refusal.details:
            for line in str(detail).splitlines():
                print(f"{PREFIX}   {line}")
        sys.exit(1)
    except Exception as error:  # every error is a refusal, never a traceback
        print(f"{PREFIX} FAILED: the model helper failed: {type(error).__name__}: {error}")
        sys.exit(1)
