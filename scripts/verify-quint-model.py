"""Read the Quint model for `just verify-quint` (scripts/verify-quint.sh).

Run as `python -I -B scripts/verify-quint-model.py <subcommand> ...`, on pixi's
Python, by the runner alone. Standard library only. Six subcommands:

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
- `cut <list> <n> <dir>`: cuts the names in <list>, one per line, into <n>
  shards by position, and writes them to <dir>/1 to <dir>/<n>: the name at
  position j, counting from 1, goes to shard ((j - 1) mod n) + 1. <dir> must be
  empty, and <n> no more than the names, so no shard is empty. If a write fails
  it removes the shards it wrote, as far as it can, and refuses.
- `partition <list> <shard>...`: refuses unless the shard files hold every name
  of <list> once each between them, and nothing else. It writes nothing. It is
  apart from `cut`, and reads only the files it is given.

Every subcommand writes its result only on success, `cut` after a failed write
apart, to the path given, and prints nothing on stdout but a refusal: one
`verify-quint: FAILED:` line, then detail lines, and exit status 1. Any error,
a bad argument or an unreadable file included, is such a refusal.
"""

import json
import os
import re
import stat
import sys

PREFIX = "verify-quint:"
NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
INSTANCE = re.compile(r"pachinko_[a-z0-9_]+")
ENTRY = re.compile(r"[A-Za-z0-9._-]+")
PATCH = re.compile(r"[a-z0-9][a-z0-9-]*\.patch")
COUNT = re.compile(r"[1-9][0-9]*")
RULE_PREFIXES = ("guard_", "effect_", "witness_")
REQUIRED = ("Canary", "FiredMatchesGuards", "UnansweredStepChangesNothing")
USAGE = (
    "usage: verify-quint-model.py lists <model.json> <out> | files <dir> | "
    "same <a.json> <b.json> <name>... | mutants <dir> <out> | "
    "cut <list> <n> <dir> | partition <list> <shard>..."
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


def read_names(path):
    """The names in a file, one per line, every line a plain name."""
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
        if not NAME.fullmatch(name):
            raise Refused(f"{path} line {number} is not a plain name: {name!r}")
    return names


def read_list(path):
    """The list a cut is made from, which names nothing twice."""
    names = read_names(path)
    seen = set()
    for name in names:
        if name in seen:
            raise Refused(f"{name} is twice in the list {path}")
        seen.add(name)
    return names


def cmd_cut(source, count, directory):
    names = read_list(source)
    if not COUNT.fullmatch(count):
        raise Refused(f"the shard count {count!r} is not a whole number from 1 up")
    # By length first: int() refuses a string of thousands of digits.
    if len(count) > len(str(len(names))) or int(count) > len(names):
        raise Refused(f"{count} is more shards than the {len(names)} names in {source}")
    shards = int(count)
    written = []
    try:
        if os.listdir(directory):
            raise Refused(f"{directory} is not empty: a cut writes its shards to an empty directory")
        for shard in range(shards):
            path = os.path.join(directory, str(shard + 1))
            with open(path, "x", encoding="utf-8") as handle:
                # Only once it is this cut's own: a refusal removes these.
                written.append(path)
                handle.writelines(name + "\n" for name in names[shard::shards])
    except OSError as error:
        for path in written:
            try:
                os.unlink(path)
            except OSError:
                pass
        raise Refused(f"cannot write the shards to {directory}: {error}") from error


def cmd_partition(source, paths):
    names = read_list(source)
    listed = set(names)
    holder = {}
    for path in paths:
        for name in read_names(path):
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
    elif len(argv) >= 3 and argv[0] == "partition":
        cmd_partition(argv[1], argv[2:])
    else:
        raise Refused(USAGE)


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
