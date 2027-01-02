# The Gleam service: tickets

A second, complete implementation of the Pachinko service, written mainly in Gleam, on the
BEAM. It lives on the branch `feature/gleam-service` and never goes into `main`. The
specifications and `docs/reference/` decide how it behaves, as they do for the Rust
service. Where they leave a question open, the [Oracle](ORACLE.md) ruled.

| Ticket | Delivers | After |
| --- | --- | --- |
| GS01 | Toolchain, project skeleton that answers `GET /healthz`, recipes, gate, CI | |
| GS02 | The pocket, pure | GS01 |
| GS03 | Values, wire forms, flags, pure | GS01 |
| GS04 | The board, pure, with a model-based test | GS02, GS03 |
| GS05 | The board's owner: process, supervision, ticker, full inbox | GS04 |
| GS06 | The HTTP routes | GS03, GS05 |
| GS07 | `serve`: start, signals, shutdown, logs | GS06 |
| GS08 | Black-box tests, the start page, what is not covered | GS07 |

## Working rules

These stand beside `.scratch/tickets/CONVENTIONS.md`. Where the two differ, this page
wins for the GS tickets.

- **Branch.** Branch from `origin/feature/gleam-service`, never from `main`. Each pull
  request has the base `feature/gleam-service`. Read the base back before you open it and
  before you merge it. Do not stack pull requests.
- **Order.** Write the tests that the ticket names first, and see them fail.
- **Prove first.** A ticket marks claims about tools that nobody has run. Run the small
  experiment before you build on one, and write the result into the hand-back notes.
- **Gate.** `just check` passes before a pull request opens, with the last line quoted in
  the hand-back notes. Nothing in the gate is weakened, skipped or given a lower bound.
- **Dependencies.** GS01 adds them all. Another one needs a ruling of the Oracle.
- **Open question.** Ask the Oracle through the lead. Do not decide it in code.

## Reviews

Each ticket, and the tickets themselves, get three reviewers. None of them wrote what they
review.

| Reviewer | Looks for |
| --- | --- |
| Codex (`gpt-6.2-sol`) | Where the change differs from the specification and the ticket |
| Neon (`gemini-4-neon-high`) | How the tests could pass while the claim is false, and code that does not earn its place |
| Opus, in its own worktree | Faults that show when the code runs: it writes and runs its own attempts to break it |

Someone who did not write the code checks each finding before anybody acts on it. A second
round runs only when a serious finding was right, and looks at the fix.
