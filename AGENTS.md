# Instructions for agents

pachinko is a small in-memory work queue served over HTTP/JSON: publishers put keyed, ranked
records into pockets, and each consumer works through one pocket at a time under an exclusive
lease. [README.md](README.md) is the specification: it states the behaviour, the wire and the
limits. Read it before changing anything, and change it in the same commit as the behaviour.

## Prime directive: keep it simple

This is an MVP, and its smallness is a feature.

- A change that adds a concept, a message, a route, a flag, a dependency or a file must show that
  the MVP is broken without it. Prefer deleting and merging to adding.
- Objects in the Alan Kay sense: `Queue` is the one deep object. It hides its state, its lock,
  its clock and lease expiry behind a handful of messages. `http` only translates requests into
  those messages and replies into JSON. Nobody reaches into another object's state.
- Prefer a well-maintained dependency to code we own.
- Behaviour, its test and its README text land together.

## Layout

- `src/queue.rs`: the domain. Every rule lives here, with its unit tests.
- `src/http.rs`: the wire, with its wire-shape tests.
- `src/main.rs`: flags, bind, serve.

## Check

A change is done when all three pass:

```sh
cargo fmt --check
cargo clippy --all-targets --locked -- -D warnings
cargo test --locked
```

Never weaken a check or skip a test to make a run pass.

## Authority

Authority stops at the worktree. Pushing, opening or merging a pull request, tagging, releasing
and changing repository settings each need the maintainer's explicit authorization, and approval
for one action is not approval for the next. Never read, print or commit a credential.
