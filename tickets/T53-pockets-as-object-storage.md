---
id: T53
title: "Explore referring to pockets the way an object store refers to objects, and put the upsides and downsides to the maintainer"
status: todo
depends_on: [T43]
parallel_with: []
branch: ticket/t53-pockets-as-object-storage
estimated_size: M
---

# T53: Explore referring to pockets the way an object store refers to objects, and put the upsides and downsides to the maintainer

## Context

A pocket is one entry of the deployment's queue. A publisher names it by a pocket key
and names a record in it by a record key. A consumer never names a pocket: it is handed
the pocket at the front of the pocket order, and from then on it names a lease.
`docs/specs/pachinko.allium` types both keys as `String` and says nothing more about
them.

While `tickets/T43-caller-contract.md` was being worked (the caller contract: what each
action answers, the lease's id, and the named refusals), the maintainer left this note:

> Maybe model pockets kind of like object storage? At least in the way the are
> referenced. Let's consider the upsides and downsides.

The note is quoted as written. T43's hand-back notes name it without quoting it, so
this ticket is where its text is recorded. On 2026-12-07 the maintainer was asked
whether the note belonged in T43 and answered "A ticket of its own (Recommended)". T43's
hand-back notes carry that answer in the table under "The maintainer's answers (step
5)", and say there that "(Recommended)" marks the executor's suggestion in the question
dialog. This is that ticket.

This ticket explores. It rules nothing. It changes no behaviour, no test and no line of
`docs/specs/pachinko.allium`, `crates/`, `double/` or `quint/`. It asks the maintainer
which reading of the note is meant, reads primary sources on the object stores that
reading names, writes what they say into the handbook's prior-art page beside this
queue's own facts, sets out the upsides and downsides of each confirmed reading, puts
the options to the maintainer, records the ruling, and names what a follow-up would
change. It ends there.

Nothing in this ticket re-opens a ruling. Where a reading meets a ruling or a stated
exclusion, the section and the hand-back say so and the conflict goes to the maintainer
as a question, never into text that assumes the ruling has moved.

### What the note leaves open

Three things, and step 3 asks all three before any research starts:

1. **What is referred to, and by whom.** The note says pockets. A reference in this
   queue is one of several things today: a publisher's reference to a pocket, a
   publisher's reference to a record in a pocket, a consumer's reference to a record it
   holds, and a consumer's reference to its lease. An operator's reference to a shed
   entry is ruled and not built (`tickets/T39-decide-q2-q6.md`).
2. **Which trait of object storage.** The note's "in the way the are referenced" has
   at least the five readings set out under "The readings" below. They are not
   exclusive.
3. **Which object store.** The maintainer named none, so which ones are read is part of
   the question.

### The rulings and exclusions that bound this ticket

Re-read each at step 2. Each was true when this ticket was written.

- **One queue per deployment.** The module's Excludes list has "Topics: a deployment is
  one queue; separate concerns run separate deployments", and the same list sends worker
  pools and priority classes to separate deployments. A reading that puts a namespace
  above the pocket meets this line.
- **A rank is not called a version.** The module's Vocabulary says "A version is one
  publish of a key and its rank orders it; the rank itself is never called a version",
  and of a position, "Never timestamp". `docs/project/terminology.md` gives each domain
  word one meaning and the words to avoid; for a pocket those are "Never group,
  partition or primary-queue entry". It also says "A ticket that adds a domain word to a
  specification adds its row here".
- **Where the pocket order lives** (decision 0023,
  `docs/decisions/0023-pocket-order.md`, ruled 2026-12-05 and 2026-12-06): "Model B1
  (`Pocket.position: Integer when status = queued | leased`) is adopted", and
  `tickets/T49-pocket-position-when-active.md` has landed it.
  `tickets/T40-pocket-order-model.md`
  wrote the record. Its scope was "Pockets only": how a pocket's records are ordered was
  out of it.
- **The width of a rank** (`tickets/T44-rank-width-research.md`, ruled 2026-12-05):
  "Option A: 64-bit signed (`-2^63` to `2^63 - 1`), bare JSON number as built", landing
  in `tickets/T48-bound-rank-to-signed-64-bit.md`.
- **The caller contract** (T43). Ruled on 2026-11-24: a lease has an id in the
  specification and "The id is a UUIDv7". Answered on 2026-12-07, each quoted from T43's
  hand-back: how an action names its lease, "By id, looked up (Recommended)"; the id's
  text form, "9.3a. Hyphenated, lower case only (Recommended)"; "never reused", "9.2b. A
  count: ids only rise (Recommended)"; the id's type in the module, "Integer
  (Recommended)"; what a publish answers, "1b. The Rust's four (Recommended)"; one lease
  refusal or two, "4b. Two refusals (Recommended)"; the names of today's six refusals,
  "Confirm all six (Recommended)"; and the wire table's row "The lease view gains a
  `lease_id` field." T43 writes these into `docs/decisions/0025-caller-contract.md`,
  which was still being rewritten when this ticket was written and is not quoted here.
  Step 2 reads the merged record.
- **Joining is dropped** (`tickets/T45-drop-joining.md`, ruled 2026-11-24). A
  caller-supplied consumer id stays, accepted on first use. T45 records that the new
  shape of the two publish routes that carry a publisher id is not ruled.
- **An operator lists both shed queues, read-only** (T39, ruled 2026-11-24): "An
  operator lists both shed queues, read-only. There is no replay and no consuming."
  T39 leaves undecided "Whether a listing covers the whole deployment or one pocket."

### What exists today

Re-read each at step 2; these were true when the ticket was written, on the branch
`ticket/t43-caller-contract` at `1fdeee1`, whose base is `origin/quint-spec`. They were
re-read at `2c55524`, after that base was merged in with T49, for every file the merge
changed; one item moved, the Quint model's `Pocket` type. They are cited by item, not
by line.

The specification, `docs/specs/pachinko.allium`:

- **The words.** The Vocabulary has "Pocket: one entry of the queue, named by a pocket
  key; owns its records." and "Record: the one slot a record key has in a pocket,
  carrying the latest rank and payload."
- **The keys.** `entity Pocket` has `key: String`. `entity Record` has `pocket: Pocket`
  and `key: String`, and so do `entity SupersededRecord` and `entity DeadLetter`. The
  invariant `OnePocketPerKey` says of any two pockets `a != b implies a.key != b.key`,
  and `OneRecordPerKeyPerPocket` says of any two records
  `a != b and a.pocket = b.pocket implies a.key != b.key`. So a pocket key is unique in
  the deployment and a record key is unique in its pocket. A read of the whole module
  found no invariant, rule or comment that bounds a key's length, its alphabet or its
  structure. The Vocabulary calls a payload
  "the opaque bytes a record carries; pachinko never reads them" and says nothing of the
  kind about a key.
- **A publish names both keys.** The trigger is
  `Publish(publisher, pocket_key, record_key, rank, payload)`. A pocket comes to exist
  by its first publish: `PublishIntoNewPocket` requires
  `not exists Pocket{key: pocket_key}` and creates the pocket and its first record. The
  other four Publish rules look the pocket up as `Pocket{key: pocket_key}` and the
  record as `Record{pocket: pocket, key: record_key}`. No trigger creates a pocket
  without a record.
- **No rule removes a pocket.** A search of the module at `1fdeee1`, and again at
  `2c55524`, finds `ensures: not exists` four times: two on a `record`, one on `shed`
  and one on `letter`. A pocket whose records are all gone is `idle`
  (`IdleHasNoRecords`), and `ReviveIdlePocket` queues it again on a publish. So a pocket
  key, once used, names the same pocket for the life of the deployment. That is a search
  and a reading of the rules, not a stated guarantee.
- **A publish is decided by rank, and the caller states no condition.** `Supersede` and
  `DeferBehindHeldVersion` each require `rank > record.rank`, `DropStalePublish`
  requires `rank < record.rank`, and the Publish comment says "No rule covers rank =
  stored rank, so that publish is rejected and changes nothing". The comment also says
  "The stored rank is the newest version's, not the held one's."
- **A consumer never names a pocket.** The trigger is `Pull(consumer, limit)`.
  `PullClaimsFrontPocket` takes `min_by(free, p => p.position)`, and each pull rule
  that hands records out answers a `Batch` naming the consumer, the lease, the pocket
  and the records. The `Consuming` surface exposes `lease.pocket.key` to the consumer
  that holds the lease.
- **A consumer names a held record by its lease and the record key, never by rank.** The
  trigger is `Ack(consumer, lease, record_key)`, and nack is the same. The rule finds
  the record as `Record{pocket: pocket, key: record_key}`, where `pocket` is
  `lease.pocket`. Which version is meant follows from the held set: the guarantee
  `NothingLostWhileHeld` ends "An ack or a nack marks only the version handed out."
- **The lease is what makes an old reference fail.** The guarantee
  `ActionsNameTheirLease` says an action "naming an ended lease is rejected rather than
  landing on a successor lease over the same pocket".
- **Positions are the queue's, and no caller sees one.** `Pocket.position` and
  `Record.position` are allotted from `Queue.next_position`. No trigger carries a
  position. The `Publishing` surface exposes nothing, and the `Consuming` surface
  exposes the pocket key, `expires_at` and, for each held record, its key, `held_rank`,
  `held_payload` and `mark`.
- **Nothing lists pockets or records.** No trigger and no `exposes` reads a pocket or a
  record by key, or enumerates either. The module's one remaining read of that kind is
  its open question on the shed queues, which T39 lands.

The HTTP API, `docs/reference/http-api.md`:

- "keys travel in the path, percent-encoded". The single publish is
  `PUT /pockets/{pocket_key}/records/{record_key}`, so the route already addresses a
  record at two levels, a pocket and a key in it. The batch publish,
  `POST /publishers/{publisher_id}/publish`, carries `pocket_key` and `record_key` in
  each row of its body.
- `POST /consumers/{consumer_id}/pull` names no pocket. The batch it answers carries
  `"pocket_key": "tenant-a"`, a `lease_id`, and for each record its `record_key`, `rank`
  and `payload`.
- The four lease routes name the lease in the path, `POST /leases/{lease_id}/ack` among
  them, and an ack's body is `{"consumer_id": "c1", "record_key": "k1"}`.
- The page says "`lease_id` is 32 lower-case hexadecimal digits"; T43's answers replace
  that form.
- The only `GET` routes are `/consumers/{consumer_id}/lease`, `/healthz` and `/readyz`.
  No route reads a pocket or a record by key, and none lists either.
- Scenario S020, "Payload bytes and keys round-trip unchanged", is tagged `wire` in
  `docs/reference/testing.md`. Its driver `round_trip` in
  `crates/pachinko/tests/http.rs` publishes a pocket key and a record key that each hold
  a space, a `/` and letters outside ASCII, each percent-encoded, and reads both back
  unchanged. So a `/` in a key is a character like any other and carries no structure.

The library, `crates/libpachinko/src/`:

- `PocketKey` and `RecordKey` in `ids.rs` are newtypes over `String`, declared by one
  macro. Their doc comments read "A pocket's key, unique in the queue
  (`OnePocketPerKey`)." and "A record's key, unique in its pocket
  (`OneRecordPerKeyPerPocket`)." The constructor's doc comment is "The name, from any
  string." Neither validates anything.
- `LeaseId` in `ids.rs` is `pub struct LeaseId(u128)`, and the module's opening comment
  calls it the "fencing token every ack, nack, renew and release carries back". `Rank`
  is `pub struct Rank(i64)`. `Position` in `records.rs` is `pub struct Position(u64)`.
- `Publication` in `queue/types.rs` carries `pocket_key: PocketKey`,
  `record_key: RecordKey`, `rank` and `payload`. `Queue::publish` in `queue/publish.rs`
  takes a publisher id and a `Publication`; `Queue::pull` in `queue/pull.rs` takes
  `consumer_id: &ConsumerId, limit: i64` and no pocket.
- `queue/pockets.rs` keeps the pockets in `by_key: BTreeMap<PocketKey, Pocket<R>>` and
  the pocket order in `order: BTreeSet<(Position, PocketKey)>`.
  `records/memory.rs` keeps a pocket's records in `records: BTreeMap<RecordKey, Entry>`.
  So both maps are held in key order already. That is read, not run, and nothing
  exposes either order.

The double, `double/pachinko_double/`:

- In `model.py`, `Pocket` has `key: str`, and `Record` has `pocket: str` and `key: str`:
  a record refers to its pocket by the pocket's key.
- In `queue.py`, `publish` takes
  `publisher_id: str, pocket_key: str, record_key: str, rank: int, payload: bytes`,
  `pull` takes `consumer_id: str, limit: int`, and `ack` takes
  `consumer_id: str, lease_id: str, record_key: str`.

The Quint model, `quint/pachinko.qnt`:

- The state holds `pockets: str -> Pocket`, a map from the pocket key, and
  `type Pocket = { status: PocketStatus, position: PocketPosition }` has no key field.

The handbook:

- `docs/project/purpose-and-scope.md` says "`libpachinko` holds one queue of pockets"
  and, under what the project does not do, "**No persistence, authentication or TLS.**"
  It also says "A behaviour that no module states is not the library's yet".
- `docs/explanation/prior-art.md` is registered in `docs/manifest.yml` with
  `canonical_for: ["prior_art"]`. Its Verdict table says "No queue found makes an older
  version that arrives late lose. Only stores do: Elasticsearch external versioning,
  DynamoDB conditional writes and PostgreSQL's `ON CONFLICT ... WHERE`". A search of
  the page for "object stor" and "bucket" found nothing: it surveys no object store.
  Its introduction dates its two readings, 2026-11-12 and 2026-12-05, and says "No
  candidate was installed or run". It ends with "What this page does not establish".
  `docs/reference/documentation-contract.md` ("Links that leave the repository") governs
  its outward links.

**Not verified when this ticket was written:** what the service answers to a publish
whose pocket key or record key is empty; what it answers when a key is sent with a `/`
that is not percent-encoded; whether anything bounds a key's length other than the
limits on a request; and how the double stores its pockets. Step 3 establishes, once
the maintainer has answered, each one a confirmed reading needs.

### The readings

Each is a reading to confirm at step 3. None is the maintainer's until the maintainer
says so, and the list may lack the one that was meant. Under each, "Today" is this
repository's fact from the list above. "The object store" is what the comparison assumes
of object storage: it is written from memory, it is **unverified**, and step 4 either
finds it in a store's own documentation or drops it. Every path and body under
"Example" that does not exist today is an illustration for the question, not a proposal.

1. **A pocket addressed by a key within a namespace.**
   - *The object store (unverified):* an object is addressed by two parts, the name of a
     container (often called a bucket) and a key within it.
   - *Today:* a deployment is one flat namespace of pocket keys (`OnePocketPerKey`), and
     a record is addressed at two levels already,
     `PUT /pockets/{pocket_key}/records/{record_key}`.
   - *Two forms, to tell apart at step 3.* In the first, the pocket is the namespace and
     the record is the object; that is today's shape, and the reading changes words or
     nothing. In the second, a new level sits above the pocket.
   - *What the second form would change:* the scope of `OnePocketPerKey`; every trigger
     and route that carries a pocket key; whether a pull names a namespace or draws from
     one pocket order across all of them; whether a namespace is created by a first
     publish, as a pocket is, or by an action of its own.
   - *Example:* today `PUT /pockets/tenant-a/records/k1`, which is the module's
     `Publish(publisher, pocket_key, record_key, rank, payload)` with `tenant-a` unique
     in the deployment (`OnePocketPerKey`). Under the second form, something like
     `PUT /spaces/billing/pockets/tenant-a/records/k1`: a `Publish` with one more
     argument, and an `OnePocketPerKey` that holds within a space, so that `tenant-a`
     could exist again under another.
   - *Runs into:* "Topics: a deployment is one queue; separate concerns run separate
     deployments"; decision 0023's single pocket order; T49.
2. **Keys with prefixes that can be listed.**
   - *The object store (unverified):* keys are flat strings; a listing takes a prefix
     and a delimiter and answers the matching keys in the order of their bytes, a page
     at a time; what looks like a folder is that convention and nothing more.
   - *Today:* nothing lists, and a `/` in a key carries no structure (S020).
   - *What it would change:* a new read on a surface that exposes nothing today, for a
     publisher or an operator; a second order beside the pocket order, by key where the
     queue's is by position; a stated key alphabet if a delimiter is to mean anything;
     T39's undecided listing scope, if the two listings are to agree.
   - *Example:* today no request answers "which pockets exist", and in the module the
     `Publishing` surface has no `exposes` and the `Consuming` surface exposes only the
     consumer's own lease. Under this reading, something like
     `GET /pockets?prefix=tenant-` answering `tenant-a` and `tenant-b`, and an `exposes`
     on some surface that reads the pockets by `key`.
   - *Runs into:* the service has no authentication (`docs/project/purpose-and-scope.md`),
     so a listing shows every key to every caller; the queue is in memory and is not a
     store.
3. **A pocket's key as an opaque name the caller chooses, with no structure.** This is
   close to today.
   - *The object store (unverified):* a key is a string the store never interprets, with
     a stated bound on its length and stated rules on its characters.
   - *Today:* `key: String`, "The name, from any string.", carried percent-encoded in a
     path. The module says a payload is opaque and does not say so of a key, and no
     bound on a key is stated anywhere.
   - *What it would change:* perhaps only words. The specification could say that a key
     is opaque and state its bounds, which would give each implementation the same
     edge and would add a refusal for a key outside them.
   - *Example:* today a publish to a pocket key with a space and a `/` in it succeeds
     (S020); in the module `PublishIntoNewPocket` asks only that no pocket has that key.
     What an empty key or a very long one is answered is not verified. Under this
     reading each has a stated answer: an invariant or a `requires` on `key` in the
     module, and a refusal on the route.
   - *Runs into:* the refusal names T43 fixed, since a key outside its bounds would be
     one more; T48, which adds a bound of the same kind for a rank.
4. **References that carry a version or a generation.**
   - *The object store (unverified):* some stores keep each overwrite of a key as a
     version under an id the store assigns, or number an object's generations, and a
     request may name one.
   - *Today:* the module has versions already, in its own sense: "A version is one
     publish of a key and its rank orders it". Four things each play part of the role
     assumed above. A rank orders the versions of one key and the publisher supplies
     it. A position is the queue's, unique, and shown to nobody. A lease id names one
     grant of a pocket, and an action naming an ended lease is rejected. `held_rank` is
     the rank of the version a consumer was handed, and a batch and the
     lease read carry it. A pocket has no generation: its key names the same pocket for
     the deployment's life.
   - *What it would change:* a reference that names its version, such as an ack that
     carries the rank it acks, a batch that carries something that tells one claim of a
     pocket from the next beyond the lease id, or a publish answer that carries the
     stored rank.
   - *Example:* today `POST /leases/{lease_id}/ack` with
     `{"consumer_id": "c1", "record_key": "k1"}`, the module's
     `Ack(consumer, lease, record_key)`, marks whichever version of `k1` the lease
     holds. Under this reading the body might add `"rank": 1` and a mismatch be
     refused. The guarantee `HeldSetStableUntilLeaseEnds` already fixes the held version
     for the lease's life, so step 5 says what such a check could catch that the lease
     does not.
   - *Runs into:* "the rank itself is never called a version"; T43's answers on the
     lease id and on what each action answers; the rank width T48 lands.
5. **Conditional operations on a reference.**
   - *The object store (unverified):* a write or a read may carry a precondition, such
     as "only if nothing is stored at this key" or "only if the stored version is this
     one", and a failed precondition has an answer of its own.
   - *Today:* a publish has one built-in condition and the caller states none. The rank
     sent is compared with the stored rank, and the answer is `created`, `new_key`,
     `superseded` or `stale`, or the refusal 409 `equal_rank`. A lease action succeeds
     only while its lease is active and the consumer's. The prior-art page already
     names stores' conditional writes among the places it found an older version that
     arrives late losing (its Verdict row, quoted above).
   - *What it would change:* a condition the caller states, as one more argument of
     `Publish` or of a lease action; a named refusal for a condition that fails; what
     the condition compares when a newer version is deferred behind a held one, since
     "The stored rank is the newest version's, not the held one's."
   - *Example:* today a publish of `k1` at rank 4 over a stored rank 3 answers
     `superseded`, whoever stored rank 3. Under this reading the publish might say "only
     if the stored rank is 3" and be refused when another publisher has stored rank 5,
     where today it answers `stale`. In the module the choice between `Supersede` and
     `DropStalePublish` is `rank > record.rank` against `rank < record.rank`; a stated
     condition would be one more `requires` beside them.
   - *Runs into:* the answers and the refusals T43 fixed; the equal-rank ruling of
     2026-11-16, which the Publish comment records.

### Nothing here about an object store is evidence yet

Every sentence above marked "the object store" is recollection. None was checked, and
none may reach a handbook page or an option as it stands. The rules for the research:

- **Every claim about an object store cites its primary source**: the store's official
  API reference or user guide, a specification it publishes, or its source code, with
  the URL fetched and the date it was read. A blog post, a forum answer, a secondary
  summary or an assistant's recollection is not a source.
- **A claim that cannot be sourced is reported as unverified, never asserted.** It goes
  into the hand-back and, if it matters to an upside or a downside, into the page as
  "not found" or "not verified", in the page's existing sense.
- **This ticket gives no URLs and names no store as the one to read.** Step 3 asks the
  maintainer which stores. The executor finds each store's own page and records the URL
  it actually fetched. A URL typed from memory is the same defect as a fact typed from
  memory.
- **One store's statement is that store's.** Whether the stores agree is not known
  until they are read, so a statement found in one store's pages is recorded as that
  store's, never as "object storage does".
- **Fetching needs the network.** The reads are an authorised step of this ticket (step
  4), read-only, and they send nothing about this repository.

### The tickets a change would touch

If the maintainer rules for a change at step 7, these are re-read first. None is edited
by this ticket.

- **T43's follow-ups.** The maintainer chose "Three by theme (Recommended)" on
  2026-12-07 for how T43's follow-up work is cut. The three are T50
  (`tickets/T50-lease-id.md`, the lease's id), T51 (`tickets/T51-answers.md`, the
  answers) and T52 (`tickets/T52-refusals.md`, the refusals); step 2 reads
  `tickets/README.md` for whether they have merged. A reading that changes how a lease
  or a record is referred to meets T50; one that changes what a publish or a pull
  answers meets T51; one that adds a refusal, for a key outside its bounds or a failed
  condition, meets T52.
- **T40 and T49**, the pocket order. A namespace above the pocket, or a listing in key
  order, sits beside the order decision 0023 fixed.
- **T45**, dropping joining. It reshapes the publish routes, which are the routes that
  carry the pocket key and the record key.
- **T39**, the operator listing of the shed queues, whose scope is undecided; a listing
  of pockets would be a second listing with the same question.
- **T48**, the rank's bound, for a reading that treats a rank as a version or bounds a
  key the same way.

### Risks (`CONVENTIONS.md` §13)

- **A claim from memory in a handbook page.** The prior-art page's value is that each
  statement is a product's own documentation as read on a stated day. Every row of the
  new section has its URL and date, or says "not verified".
- **An assumed reading.** The note is two sentences, and each reading above has an
  obvious attraction. Researching one before the maintainer confirms it is the failure
  step 3 exists to prevent.
- **An exploration that rules.** The section and the hand-back lay out upsides and
  downsides. If the executor gives a recommendation it is labelled as one, and no text
  outside this ticket says a reading has been adopted until the maintainer rules.
- **A ruling re-opened by analogy.** "Object stores do it" is not a reason to move one
  queue per deployment, the pocket order, the rank's width or T43's answers. A conflict
  is a question for step 7.
- **A borrowed word.** "Bucket", "object", "namespace" and "generation" are not this
  project's words. "Version" is, with a meaning of its own: one publish of a key, which
  its rank orders, and the rank itself is never called a version. The section keeps
  another system's words for that system, as the page already does, never lets a
  store's sense of "version" stand in for this one, and adds no domain word.
- **A queue described as a store.** This queue is in memory, hands its records out and
  removes an acked one when its lease ends, and the project's non-goals rule out
  persistence (`docs/project/purpose-and-scope.md`). The comparison is with how an
  object store refers to what it holds and with nothing else about one, and the section
  says so.
- **Statements the new section makes false.** The page's introduction dates its
  readings, and its evidence grades and "What this page does not establish" describe
  them. A section read on a later day must not be covered by those sentences as they
  stand.
- **Tickets in flight.** T45 and T43's follow-ups may each have merged, or not, when
  this ticket runs. T49 has landed, and the facts above were re-read against its merged
  text. The facts above are re-read against the base, and a fact a merge has moved is
  corrected in the hand-back.
- **A probe left in the tree.** Step 3 may run the service from a scratch client. None
  of it is committed.
- **The network at first run, none in `check`.** Step 4's reads need the network and are
  authorised there. `just check` resolves no `https://` link; `just check-links-online`
  does, and this ticket runs it only at step 6, where it is authorised.
- **lychee and typos over `tickets/`.** The hand-back writes paths and URLs as code
  spans, never as links. In the handbook page they are Markdown links, as the page's
  existing citations are.

## Goal

The maintainer has said which reading of the note is meant, and has ruled on each
confirmed reading with the evidence in front of them. `docs/explanation/prior-art.md`
holds a section that states how this queue refers to a pocket, a record and a lease
today, what each object store the maintainer named says of the same thing, with its URL
and the date read, or "not verified", and the upsides and downsides of each confirmed
reading for this queue. The ruling is quoted and dated in this ticket's hand-back, with
the list of what a follow-up would change. The specification, the crates, the double and
the Quint model are byte-for-byte what they were.

## Non-goals

- No ruling by this ticket, and no reading treated as the maintainer's before step 3.
- No edit to `docs/specs/pachinko.allium`, and none under `crates/`, `double/` or
  `quint/`. No edit to `docs/reference/http-api.md`, `docs/reference/testing.md` or
  `docs/project/terminology.md`.
- No ruling re-opened: one queue per deployment, decision 0023, the rank's width, the
  dropping of joining, T39's read-only listing, or any answer T43 records.
- No decision record. The ruling this ticket ends with is recorded in the hand-back; a
  follow-up that lands a change writes any record it needs.
- No follow-up ticket file unless the maintainer asks for one at step 7.
- No committed test or probe.
- Nothing installed and nothing run from an object store. The research reads
  documentation, specifications and, where they are the primary source, source files.
- Persistence, authentication and a store's durability: the project's non-goals stand
  (`docs/project/purpose-and-scope.md`).

## Files touched

| Path | Class | Content |
| --- | --- | --- |
| `docs/explanation/prior-art.md` | shared, own lines | The new section; the introduction's dates, "How to read the evidence" and "What this page does not establish", each reconciled with a section read on a later day; a line under "Related pages" only if the section cites a page not yet listed. Untouched if step 3's answer leaves no store to read |
| `tickets/README.md` | shared, own lines | T53's row if the base lacks it, its graph edge from T43, and its Status cell; a follow-up ticket's row, only if the maintainer asks for that ticket at step 7 |
| One or more new files under `tickets/` | new, only if the maintainer asks at step 7 | The follow-up tickets that land a ruled change |
| `tickets/T53-pockets-as-object-storage.md` | ticket | `status:` and hand-back notes |

`docs/manifest.yml` and `docs/README.md` do not change: the page keeps its path, title,
kind, audience and its one topic, `prior_art`, which covers how another system refers
to what it stores.

## Steps

The adversarial reviews below use the harness and model `CONVENTIONS.md` §14 prints,
unless the maintainer names another. If one is named, the hand-back quotes the
instruction and names the model used.

1. **The worktree and the baseline.** Create the branch and its worktree from `main`
   once T43 has merged there (`CONVENTIONS.md` §11), and run `just initialize` in it
   (network, authorised by this step). T43 itself was worked from `origin/quint-spec`,
   not from `main`. So if `main` lacks `double/`, `quint/pachinko.qnt`, T43's hand-back
   answers or `docs/decisions/0025-caller-contract.md`, stop and ask the maintainer
   which base to use. Any other item "What exists today" names may have been changed on
   purpose by a ticket that merged since: `tickets/T45-drop-joining.md` removes the
   publisher argument of `Publish`, and `tickets/T50-lease-id.md` the lease id of 32
   hexadecimal digits. That is not a wrong base, and step 2 records each such item as
   corrected. `<base>` below is the base this step settled. Run `just check` on
   the untouched worktree and quote its last line as the baseline.
2. **The re-read.** Use the `plan-change` skill. Re-read every item under "The rulings
   and exclusions that bound this ticket" and "What exists today", and record each as
   confirmed or corrected. Read what T43 merged: `docs/decisions/0025-caller-contract.md`
   and whichever follow-up tickets exist, by the ids `tickets/README.md` gives them. Read
   the merged state of T45 and T49. This step reads files and runs nothing. It comes
   before the question only so that the "Today" facts the maintainer is shown are true
   of the base.
3. **Authorisation required: which reading.** Before any research, put to the
   maintainer:
   - the note, as quoted in Context;
   - the five readings, each with its "Today" facts and its example, and each labelled
     as a reading to confirm; the two forms of reading 1 apart;
   - these questions, none of which this ticket assumes an answer to: which reading or
     readings were meant, or what other reading; what is referred to, and by whom (the
     four references under "What the note leaves open"); which object stores to read;
     and whether any reading is meant to move one of the bounding rulings, which would
     be a new design.

   Stop until the maintainer answers. Quote the answer in the hand-back, dated. A
   reading the maintainer adds is written up as the five are, with its "Today" facts
   re-read from the tree, before step 4. If the maintainer withdraws the idea, steps 4
   to 8 do not run, no page is edited, and the ticket closes at step 9 with the answer
   quoted. If the answer leaves no store to read, as it may for reading 3 or the first
   form of reading 1, steps 4 to 6 do not run and step 7's upsides and downsides are
   written in the hand-back alone.

   **After the answer, the keys today.** Establish each fact Context lists as not
   verified that a confirmed reading needs: what the service answers to an empty pocket
   key and an empty record key, and to a key sent with an unencoded `/`; whether
   anything but the request limits bounds a key's length; how the double stores its
   pockets. Read the route and its extractor in the pinned source, and confirm with a
   run against `target/debug/pachinko` after `just build`, using a scratch client under
   `ai_tmp/`; quote each request and reply. Record a fact no confirmed reading needs as
   not needed. Nothing from this is committed.
4. **The sources. Network, authorised by this step**, read-only. For each store the
   maintainer named and each confirmed reading, find the store's own page and answer the
   questions below from that page alone. Record the URL fetched, the date, and the
   sentence or table row the answer rests on, quoted. Where a page arrives cut short or
   summarised by the tool that fetched it, say so, as the page's existing notes do. Raw
   fetches and notes stay in `ai_tmp/`.

   | Reading | Questions to answer from each store's own pages |
   | --- | --- |
   | 1, a key within a namespace | The parts of an object's address; the scope in which each part is unique; how a namespace comes to exist and whether it can be removed; how the address travels in a request |
   | 2, prefixes that can be listed | Whether a listing by prefix exists; what a delimiter does; the order of the result; how it is paged; what the source states about a listing made just after a write, if it states anything |
   | 3, an opaque name | The type of a key, its length bound, the characters it may hold and any it advises against; whether an empty key is allowed; whether the store interprets any part of a key |
   | 4, a version or a generation | Whether an overwrite keeps the earlier content under an id or a number; who assigns it and its form; how a request names one; what a reference to an overwritten or removed object answers |
   | 5, conditional operations | Which operations take a precondition; what each precondition compares; what a failed one answers; what the source states about two conditional writes that race, if it states anything |

   Any source that cannot be reached, or does not answer a question, is recorded as "not
   verified" with what was tried. Nothing is filled from memory, and each "the object
   store" sentence under "The readings" is recorded as found, corrected or dropped.
5. **The section.** Use the `review-docs` skill. Add one section to
   `docs/explanation/prior-art.md`, after "Evidence for the width of a rank" with its
   options and before "What this page does not establish"; a suggested heading is
   "Evidence for how a pocket is referenced". It holds:
   - why the question exists, in two or three sentences, with the note quoted and the
     reading or readings the maintainer confirmed, dated;
   - how this queue refers to a pocket, a record and a lease today, in a short table
     that links the specification and the HTTP API page and restates neither;
   - one table row or item for each store and confirmed reading from step 4: what the
     store's own page says, the link, and the date read; each link to a whole page,
     never to a heading (`docs/reference/documentation-contract.md`, "Links that leave
     the repository");
   - for each confirmed reading, its upsides and its downsides for this queue, each
     drawn only from this repository's facts and step 4's findings, and each naming the
     fact or the source it rests on. Start from the leads below and add or drop as the
     evidence requires. They are where to look, not findings, and a lead about what
     callers of an object store know or expect is a claim about that store, which needs
     step 4's source like any other:

     | Reading | Leads for an upside | Leads for a downside |
     | --- | --- | --- |
     | 1, a key within a namespace | The same pocket key could be used by two concerns in one deployment, where today each concern runs its own | It meets "a deployment is one queue"; one pocket order or several has to be decided; every route, trigger, test and the Quint model's `pockets` map carries the new part |
     | 2, prefixes that can be listed | A publisher or an operator could see which pockets exist; both maps in the library are in key order already | A surface that exposes nothing would expose every key, with no authentication; a second order beside the pocket order; a delimiter gives structure to keys that S020 pins as opaque; the double and the model gain a read |
     | 3, an opaque name | The specification would say what a key is, where each implementation decides for itself today; a stated bound gives each the same edge | A bound refuses keys that are accepted today; one more named refusal |
     | 4, a version or a generation | A reference could not land on a newer version by accident; a retry could tell which version it acted on | The lease id and the held set already fence a consumer's reference; a rank is not to be called a version; more for every caller to carry and every reply to hold |
     | 5, conditional operations | A publisher could refuse to overwrite a version it has not seen; it could require that a key be new, where today `created` and `new_key` report that after the fact | The rank rule already decides every publish; a second condition beside it needs an order of checks and new refusals; what it compares while a version is deferred has to be decided |

   - what was not verified, in the section or under "What this page does not
     establish".

   Then reconcile the sentences the section would make false: the introduction's dates
   and its "as read on its stated date"; "How to read the evidence", if the section's
   readings need a grade the list lacks; and "What this page does not establish". The
   section states its own date and method. It does not regrade or reword the earlier
   readings' claims; a conflict between an existing claim and what step 4 read is
   reported in the hand-back and put to the maintainer at step 7.

   Run `just check-docs`.

   **Adversarial review** (`CONVENTIONS.md` §14), over the section's diff and the
   hand-back's source list. The breakage reviewer re-fetches each cited URL and reports
   any row whose claim the page does not support, any statement about one store written
   as true of all, any link to a heading, and any claim with no source. **Network,
   authorised by this step** for that re-read alone. A row the reviewer re-read and
   upheld may carry the page's "second reader" grade. If no reviewer could reach the
   network, say so in the hand-back, and every row stays "one reader". The conformance
   reviewer checks the section against the readings the maintainer confirmed at step 3,
   that every statement about this repository matches the tree, that an upside or a
   downside names what it rests on, and that no text says a reading is adopted or a
   bounding ruling has moved.
6. **Authorisation required: the outward links.** The section adds `https://` links
   that `just check` does not resolve. Ask whether to run `just check-links-online`
   (network). If authorised, run it and quote its result; if not, say in the hand-back
   that it was not run.
7. **Authorisation required: the maintainer's ruling.** This step does not run if the
   maintainer withdrew the idea at step 3. If step 5 wrote a section, commit it on the
   ticket branch. If step 3's answer left no store to read, there is no section and
   nothing to commit: the upsides and downsides of each confirmed reading are written
   in the hand-back, each drawn from this repository's facts and naming the fact it
   rests on. Step 5's review did not run on this branch, so the adversarial review of
   `CONVENTIONS.md` §14 runs here, before the stop, over that hand-back text: both
   lenses, the conformance reviewer with the questions step 5 gives it, read for the
   hand-back in place of a section, and the breakage reviewer for any statement about
   this repository that the tree does not bear out. No source was fetched, so that
   review uses no network and grades no row. Then give the maintainer:
   - each confirmed reading with its upsides and downsides, from the section or from
     the hand-back, and what could not be verified;
   - step 3's answers on what the service does today with the keys it was asked about;
   - each place a reading meets a bounding ruling or exclusion, put as a question;
   - for each confirmed reading, these options, which are suggestions for the question
     and not rulings: keep today's reference as it is; state in the specification what
     is already true and change nothing a caller can do; change what a caller sends or
     is answered; or defer, naming what the decision waits on;
   - these questions, none of which this ticket assumes an answer to: which option for
     each reading; for an option that changes the specification, whether a follow-up
     ticket is written now, how the work is cut, and which of T43's follow-ups, T45, T39
     and T48 it waits on or lands with.

   Then stop until the maintainer answers. Quote the answer in the hand-back, dated. An
   answer that names something outside these points is a new design: record it and stop
   again. This ticket lands nothing the answer decides.
8. **What a follow-up would change.** Under the ruling, write in the hand-back the list
   a follow-up ticket would work from, re-read against the tree on the day. If every
   reading was kept as today or deferred, the list is empty and the hand-back says so.
   When this ticket was written, a change to how a pocket or a record is referred to
   would reach:
   - the specification, first (`AGENTS.md`, invariant 1): `entity Pocket`,
     `entity Record`, the two shed entities, `OnePocketPerKey`,
     `OneRecordPerKeyPerPocket`, the `Publish` trigger and its five rules, the two
     surfaces, and the Vocabulary, with `docs/project/terminology.md` for any word it
     adds;
   - the Quint model, `quint/pachinko.qnt`, in the same change wherever it models what
     moved (`AGENTS.md`), its `pockets` map among them;
   - the library, under `crates/libpachinko/src/`: `PocketKey`, `RecordKey` and
     `LeaseId` in `ids.rs`, `Publication` in `queue/types.rs`, and the maps in
     `queue/pockets.rs` and `records/memory.rs`;
   - the service: the routes in `crates/pachinko/src/http.rs`, their bodies and replies,
     and `docs/reference/http-api.md`;
   - the double: `double/pachinko_double/model.py`, `queue.py` and
     `double/SPEC-NOTES.md`;
   - the catalog, `docs/reference/testing.md`: S020 and each scenario that reads a key,
     and the new obligations `just plan-spec pachinko` reports;
   - a decision record, which the follow-up writes.

   If the maintainer asked at step 7 for a follow-up ticket to be written, that
   authorises the new file or files under `tickets/` and their rows in
   `tickets/README.md`; add them to the hand-back's list of changed files. Otherwise
   write none.
9. **Close.** Run `git fetch origin` (network, authorised by this step) and merge the
   base step 1 settled, or rebase onto it (`CONVENTIONS.md` §11): the remote-tracking
   branch as that fetch left it, `origin/main` or the `origin/` branch of another
   base, and never a local branch of the same name, which the fetch does not move.
   If the merge changed
   `docs/explanation/prior-art.md`, reconcile the section, the introduction, the
   evidence grades and "What this page does not establish" with what it brought, and
   re-read each "Today" fact that a ticket merged meanwhile has changed. Set
   `status: done` here and in `tickets/README.md`, and write the hand-back notes, each
   quoted output headed by its commit. Confirm no probe is left in the tree. Verification
   is rerun and requoted at the resulting commit, after the review below.

   **Adversarial review** (`CONVENTIONS.md` §14): the whole diff, both lenses. Does any
   text treat a reading as the maintainer's before step 3's answer, or as adopted before
   step 7's? Does a claim about an object store lack its source? Is a bounding ruling
   restated wrongly or moved? Then use the `project-check` skill and run `just check`.

   **Authorisation required:** pushing the branch and opening the pull request are each
   asked for separately.

## Acceptance criteria

- The baseline line of `just check` is quoted, headed by its commit.
- Each item under "The rulings and exclusions that bound this ticket" and "What exists
  today" is recorded as confirmed or corrected.
- The maintainer's answer at step 3 is quoted with its date, and no research, no run of
  the service and no page edit came before it.
- Each fact Context lists as not verified is quoted from a run made after that answer,
  or recorded as not needed, with the reason.
- Each "the object store" sentence of this ticket is recorded as found, with its
  source, corrected or dropped. No claim about an object store rests on a secondary
  source or on recollection.
- If a section was written: it covers every store and every reading the maintainer
  confirmed; each claim about a store has a link to that store's own page and the date
  it was read, or reads "not verified"; every outward link is to a whole page; each
  upside and downside names the fact or source it rests on; and the page's introduction,
  its evidence grades and "What this page does not establish" are true of the page as
  it now stands.
- No text says a reading is adopted. A recommendation, if given, is labelled as the
  executor's.
- `git diff <base>...HEAD` touches no path under `docs/specs/`, `crates/`, `double/` or
  `quint/`, and no path outside Files touched. It touches
  `docs/explanation/prior-art.md` only if step 5 ran, and a new file under `tickets/`
  only if the maintainer asked for that follow-up ticket at step 7.
- The maintainer's ruling at step 7 is quoted in the hand-back with its date, and
  nothing before it chose an option. The list of what a follow-up would change follows
  it, or the hand-back says why there is none. If the maintainer withdrew the idea at
  step 3, that answer is quoted in the ruling's place, steps 4 to 8 did not run and no
  page was edited. If step 3's answer left no store to read, no section was written and
  the upsides and downsides the ruling was given on are in the hand-back.
- `just check-links-online` was run with authorisation and its result quoted, or the
  hand-back says it was not run, or no outward link was added.
- Each adversarial review the branch taken reaches ran, and every valid finding is
  fixed or handed back: step 5's and the closing one where a section was written; the
  one before step 7's stop, over the hand-back, and the closing one where no store was
  read; the closing one alone after a withdrawal at step 3.
- The closing merge or rebase of step 9 ran, and Verification was rerun and requoted
  at the resulting commit.
- `just check` ends with `All checks passed and the worktree is unchanged.` and
  `git status --short` prints nothing.

## Verification

Each command's exit status is quoted (`CONVENTIONS.md` §11, "Checks fail closed").
Set `base` to the remote-tracking branch of the base step 1 settled,
`origin/main` unless the maintainer named another, as step 9's fetch left it. The
heading in the commands is the suggested one; use the heading step 5 chose. The two lines about the section apply only
if step 5 ran; the hand-back says so when it did not. Set `section` and `followups` as
the comment above them says, for the branch taken, and quote the values used.

```bash
set -o pipefail
base=origin/quint-spec
just check-docs; echo "exit $?"
# positive control: the diff against the base is read and names this ticket (exit 0)
git diff --no-renames --name-only "${base}...HEAD" | rg -c -F 'tickets/T53-pockets-as-object-storage.md'; echo "exit $?"
# if step 5 ran: the new section's heading is found, and the diff names the page
# (each exit 0)
rg -c '^## Evidence for how a pocket is referenced' docs/explanation/prior-art.md; echo "exit $?"
git diff --no-renames --name-only "${base}...HEAD" | rg -c -F 'docs/explanation/prior-art.md'; echo "exit $?"
# no behaviour file changed: the specification, the crates, the double and the Quint
# model are untouched. The diff is read into a file first, so a failed git read cannot
# pass as "no match": both lines must print "exit 0"
mkdir -p ai_tmp && git diff --no-renames --name-only "${base}...HEAD" -- docs/specs crates double quint >| ai_tmp/t53-protected.txt; echo "git diff: exit $?"
if [ ! -s ai_tmp/t53-protected.txt ]; then echo "exit 0"; else echo "exit 1"; fi
# every changed path is one the branch taken allows. The index and this ticket are
# always allowed. The page is allowed only if step 5 ran: set section=yes then, and
# leave it "no" after a withdrawal or an answer that left no store to read, so that
# an edit to the page fails there. A follow-up ticket is allowed only if the
# maintainer asked for it at step 7: set followups to its exact path, or to several
# joined by "|", each dot written "\.", and leave it empty otherwise. The list is read
# into a file first and must not be empty (exit 0 twice). The search then prints each
# path that is not allowed: it must print nothing and exit 1, so the last line prints
# "exit 0"
section=no
followups=''
allowed='tickets/README\.md|tickets/T53-pockets-as-object-storage\.md'
if [ "$section" = yes ]; then allowed="${allowed}|docs/explanation/prior-art\.md"; fi
if [ -n "$followups" ]; then allowed="${allowed}|${followups}"; fi
git diff --no-renames --name-only "${base}...HEAD" >| ai_tmp/t53-names.txt; echo "git diff: exit $?"
if [ -s ai_tmp/t53-names.txt ]; then echo "exit 0"; else echo "exit 1"; fi
rg -n -v "^(${allowed})\$" ai_tmp/t53-names.txt
if [ "$?" -eq 1 ]; then echo "exit 0"; else echo "exit 1"; fi
just check; echo "exit $?"
status_out=$(git status --short) && [ -z "$status_out" ]; echo "exit $?"
```

## Hand-back notes

### Baseline (step 1)

### The re-read (step 2)

### The maintainer's reading of the note, and the keys today (step 3)

### The sources: URL, date read and quoted text for each (step 4)

### What could not be verified (step 4)

### The section, and its adversarial review (step 5)

### The outward links (step 6)

### The ruling (step 7)

### What a follow-up would change (step 8)

### The whole diff, its adversarial review and the gate (step 9)

## Open points

- **Which reading the note means**, what is referred to and by whom, and which object
  stores are read: step 3's to settle. Nothing is researched before it.
- **The ruling on each confirmed reading** is step 7's to settle.
- **Whether a reading may move a bounding ruling**, one queue per deployment above all:
  asked at step 3 and again at step 7, and never assumed.
- **The base branch.** The facts in Context were read on `ticket/t43-caller-contract`,
  whose base is `origin/quint-spec`. If `main` does not hold them when this ticket
  starts, step 1 stops and asks.
- **T43's follow-up tickets** exist as files: `tickets/T50-lease-id.md`,
  `tickets/T51-answers.md` and `tickets/T52-refusals.md`. Whether each has merged, and
  what it merged, is re-read at step 2.
- **Whether a follow-up ticket is written here** is asked at step 7.
