---
id: T53
title: "Explore referring to pockets the way an object store refers to objects, and put the upsides and downsides to the maintainer"
status: done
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
mkdir -p ai_tmp && git diff --no-renames --name-only "${base}...HEAD" -- docs/specs crates double quint >| ai_tmp/t53-protected.txt; rc=$?; echo "git diff: exit $rc"
if [ "$rc" -eq 0 ] && [ ! -s ai_tmp/t53-protected.txt ]; then echo "exit 0"; else echo "exit 1"; fi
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
git diff --no-renames --name-only "${base}...HEAD" >| ai_tmp/t53-names.txt; rc=$?; echo "git diff: exit $rc"
if [ "$rc" -eq 0 ] && [ -s ai_tmp/t53-names.txt ]; then echo "exit 0"; else echo "exit 1"; fi
if [ "$rc" -eq 0 ] && [ -s ai_tmp/t53-names.txt ]; then rg -n -v "^(${allowed})\$" ai_tmp/t53-names.txt; if [ "$?" -eq 1 ]; then echo "exit 0"; else echo "exit 1"; fi; else echo "exit 1"; fi
just check; echo "exit $?"
status_out=$(git status --short) && [ -z "$status_out" ]; echo "exit $?"
```

## Hand-back notes

### Baseline (step 1)

Run on `2026-12-09`. Worktree created on branch `ticket/t53-pockets-as-object-storage` from base `origin/quint-spec` at `1fe682d` (`<base> = origin/quint-spec`, where `double/`, `quint/pachinko.qnt`, T43's hand-back answers, `docs/decisions/0025-caller-contract.md`, T45 and T49 live).

`just initialize` (authorised by step 1) succeeded (`exit 0`).

Baseline `just check` on the untouched worktree at `1fe682d` (`2026-12-09`, `exit 0`):

```text
==> just check-quint
sh scripts/check-quint.sh
sh scripts/install-apalache.sh --check -- "$@"
sh scripts/install-quint-evaluator.sh --check -- "$@"
env -u APALACHE_JAR -u NODE_OPTIONS -u grpc_proxy -u http_proxy -u https_proxy -u GRPC_PROXY -u HTTP_PROXY -u HTTPS_PROXY -u BASH_ENV -u CDPATH -u JVM_ARGS -u JVM_GC_ARGS -u JAVA_TOOL_OPTIONS -u JDK_JAVA_OPTIONS -u _JAVA_OPTIONS TMPDIR="${TMPDIR:-/tmp}" PATH='/Users/scutting/.supacode/repos/pachinko/ticket/t53-pockets-as-object-storage/.pixi/envs/default/lib/jvm/bin':"$PATH" tools/quint/node_modules/@informalsystems/quint/dist/src/cli.js "$@"
check-quint: 1 .qnt file(s) typecheck with Quint 0.34.0

==> just check-clean
bg-project-check clean "$1"
The worktree matches the check baseline.

All checks passed and the worktree is unchanged.
```

### The re-read (step 2)

Re-read against `origin/quint-spec` at `1fe682d` on `2026-12-09` (read-only, under `plan-change`):

#### "The rulings and exclusions that bound this ticket"

1. **One queue per deployment (`docs/specs/pachinko.allium` Excludes):** **confirmed** (`"Topics: a deployment is one queue; separate concerns run separate deployments"`, and worker pools and priority classes run as separate deployments).
2. **A rank is not called a version (`docs/specs/pachinko.allium` Vocabulary, `docs/project/terminology.md`):** **confirmed** (`"A version is one publish of a key and its rank orders it; the rank itself is never called a version"`, `"Never timestamp"` on position, `"Never group, partition or primary-queue entry"` on pocket, and `"A ticket that adds a domain word to a specification adds its row here"`).
3. **Where the pocket order lives (`docs/decisions/0023-pocket-order.md`, `tickets/T40-pocket-order-model.md`, `tickets/T49-pocket-position-when-active.md`):** **confirmed** (`Model B1 (Pocket.position: Integer when status = queued | leased) is adopted`; both `T40` and `T49` are `status: done` in `tickets/README.md`; scope `"Pockets only"`).
4. **The width of a rank (`tickets/T44-rank-width-research.md`, `tickets/T48-bound-rank-to-signed-64-bit.md`):** **confirmed** (`T44` is `status: done` with `"Option A: 64-bit signed (-2^63 to 2^63 - 1), bare JSON number as built"`; `T48` is registered in `tickets/README.md` with `status: todo`, unmerged at `1fe682d`).
5. **The caller contract (`tickets/T43-caller-contract.md`, `docs/decisions/0025-caller-contract.md`, `tickets/T50-lease-id.md`, `tickets/T51-answers.md`, `tickets/T52-refusals.md`):** **corrected (merged since T53 was written)** — `tickets/T43-caller-contract.md` is now `status: done` and `docs/decisions/0025-caller-contract.md` is merged as `Status: accepted (ruled 2026-12-07 under tickets/T43-caller-contract.md)`, recording all quoted answers (lease id `UUIDv7`, `"By id, looked up"`, `"9.3a. Hyphenated, lower case only"`, `"9.2b. A count: ids only rise"`, `Integer` in the module, publish answering the Rust's four outcomes, two lease refusals, the six refusal names plus `RankOutOfRange`, and `lease_id` on the lease view). Its three follow-up tickets exist in `tickets/README.md` and are all `status: todo` (none merged at `1fe682d`): `tickets/T50-lease-id.md`, `tickets/T51-answers.md` and `tickets/T52-refusals.md`.
6. **Joining is dropped (`tickets/T45-drop-joining.md`, `docs/decisions/0027-no-joining.md`):** **corrected (merged since T53 was written)** — `tickets/T45-drop-joining.md` is now `status: done` and `docs/decisions/0027-no-joining.md` is merged as `Status: accepted`. Caller-supplied consumer id stays accepted on first use, and the publish routes are now ruled and landed: `PUT /pockets/{pocket_key}/records/{record_key}` takes `{"rank", "payload"}` (no `publisher_id`; unknown JSON fields are ignored until `tickets/T54-reject-unknown-fields.md`, `status: todo` at `1fe682d`; since the merge at `504de39`, `T54` is `done` and every JSON request body refuses an unknown field, `publisher_id` included, with 400 `bad_request`), and batch publish moved from `POST /publishers/{publisher_id}/publish` to `POST /records`.
7. **An operator lists both shed queues, read-only (`tickets/T39-decide-q2-q6.md`):** **confirmed** (`tickets/T39-decide-q2-q6.md` is `status: deferred`; the ruling stands and `"Whether a listing covers the whole deployment or one pocket"` remains undecided).

#### "What exists today"

- **The specification (`docs/specs/pachinko.allium`):**
  1. *The words:* **confirmed** (exact Vocabulary definitions of `Pocket` and `Record`).
  2. *The keys:* **confirmed** (`entity Pocket` has `key: String`; `entity Record`, `entity SupersededRecord` and `entity DeadLetter` have `pocket: Pocket` and `key: String`; `OnePocketPerKey` and `OneRecordPerKeyPerPocket` hold as quoted; no invariant, rule or comment bounds a key's length, alphabet or structure; `Payload` is defined as `"the opaque bytes a record carries; pachinko never reads them"` with nothing similar for keys).
  3. *A publish names both keys:* **corrected (merged in T45)** — the trigger is now `Publish(pocket_key, record_key, rank, payload)` with `publisher` removed (`docs/specs/pachinko.allium` lines 327, 358, 381, 411, 428, 1094 at `1fe682d`; at `504de39`: lines 430, 461, 484, 516, 533, 1284). `PublishIntoNewPocket`, lookup in the other four `Publish` rules, and no trigger creating a pocket without a record are confirmed.
  4. *No rule removes a pocket:* **confirmed** (`ensures: not exists` appears four times at `1fe682d`: lines 872 and 912 on `record`, line 949 on `shed`, line 954 on `letter`; at `504de39`, still four: lines 1015, 1055, 1105, 1112; `IdleHasNoRecords` and `ReviveIdlePocket` leave a pocket key naming the same pocket for the life of the deployment).
  5. *A publish is decided by rank, and the caller states no condition:* **confirmed** (`Supersede`, `DeferBehindHeldVersion`, `DropStalePublish` and both quoted comments).
  6. *A consumer never names a pocket:* **confirmed** (`Pull(consumer, limit)`, `PullClaimsFrontPocket` taking `min_by(free, p => p.position)`, `Batch`, and `Consuming` exposing `lease.pocket.key`).
  7. *A consumer names a held record by its lease and the record key, never by rank:* **confirmed** (`Ack(consumer, lease, record_key)`, `Nack(consumer, lease, record_key)`, `Record{pocket: pocket, key: record_key}` with `pocket = lease.pocket`, and `NothingLostWhileHeld`).
  8. *The lease is what makes an old reference fail:* **confirmed** (`ActionsNameTheirLease`).
  9. *Positions are the queue's, and no caller sees one:* **confirmed** (`Pocket.position`, `Record.position`, `Queue.next_position`, `Publishing` exposing nothing, and `Consuming` exposing `lease.pocket.key`, `expires_at`, `key`, `held_rank`, `held_payload` and `mark`).
  10. *Nothing lists pockets or records:* **confirmed** (no trigger or `exposes` reads by key or enumerates either; open question 2 on shed queues awaits `T39`).
- **The HTTP API (`docs/reference/http-api.md`):**
  1. *Single and batch publish routes:* **corrected (merged in T45)** — `"keys travel in the path, percent-encoded"` and `PUT /pockets/{pocket_key}/records/{record_key}` (now body `{"rank": 1, "payload": "aGVsbG8="}` without `publisher_id`) are confirmed, while batch publish is now `POST /records` (carrying `pocket_key`, `record_key`, `rank` and `payload` in each row of `"records"`), replacing `POST /publishers/{publisher_id}/publish`.
  2. *Pull route:* **confirmed** (`POST /consumers/{consumer_id}/pull` names no pocket and answers `"pocket_key"`, `"lease_id"` and `"records"` with `"record_key"`, `"rank"` and `"payload"`).
  3. *Four lease routes:* **confirmed** (`POST /leases/{lease_id}/ack`, `/nack`, `/renew` and `/release`; ack body `{"consumer_id": "c1", "record_key": "k1"}`).
  4. *`lease_id` hex form:* **confirmed** (`docs/reference/http-api.md` still reads `"lease_id is 32 lower-case hexadecimal digits"` at `1fe682d` because `tickets/T50-lease-id.md` has not merged yet).
  5. *`GET` routes:* **confirmed** (only `/consumers/{consumer_id}/lease`, `/healthz` and `/readyz`; under `T45` / `docs/decisions/0027-no-joining.md`, `/consumers/{consumer_id}/lease` now answers `204` for any consumer id that holds no lease; no route reads or lists pockets or records).
  6. *Scenario S020:* **confirmed** (tagged `wire` in `docs/reference/testing.md`; `round_trip` in `crates/pachinko/tests/http.rs` publishes percent-encoded pocket and record keys containing a space, `/` and non-ASCII UTF-8 and reads both back unchanged).
- **The library (`crates/libpachinko/src/`):**
  1. *`PocketKey` and `RecordKey` in `ids.rs`:* **confirmed** (newtypes over `String` from one macro, quoted doc comments, `"The name, from any string."`, no validation).
  2. *`LeaseId`, `Rank` and `Position`:* **confirmed** (`LeaseId(u128)` with `"fencing token every ack, nack, renew and release carries back"`, `Rank(i64)`, `Position(u64)`).
  3. *`Publication`, `Queue::publish` and `Queue::pull`:* **corrected (merged in T45)** — `Publication` and `Queue::pull` are confirmed, while `Queue::publish` in `crates/libpachinko/src/queue/publish.rs` now takes `publication: Publication` alone (`PublisherId` removed).
  4. *`BTreeMap` and `BTreeSet` storage:* **confirmed, with `testing`-feature and records-seam notes** — `queue/pockets.rs` holds `by_key: BTreeMap<PocketKey, Pocket<R>>` and `order: BTreeSet<(Position, PocketKey)>`, and `records/memory.rs` holds `records: BTreeMap<RecordKey, Entry>`. Neither the HTTP service nor `Queue`'s methods and outcomes expose either key order or any position. The public records seam (`records::PocketRecords`) does carry record positions: `insert_queued` receives the queue-assigned `Position`, and `lookup` returns `RecordView.position`. Under `#[cfg(feature = "testing")]`, `crates/libpachinko/src/queue/inspect.rs` exposes `Queue::snapshot()` with `BTreeMap`-ordered `Snapshot.pockets` and `PocketView.records`, `PocketView.position`, `RecordView.position` and `Snapshot.pocket_order`.
- **The double (`double/pachinko_double/`):**
  1. *`model.py`:* **confirmed** (`Pocket.key: str`, `Record.pocket: str` and `key: str`).
  2. *`queue.py`:* **corrected (merged in T45)** — `publish` now takes `pocket_key: str, record_key: str, rank: int, payload: bytes` (no `publisher_id: str`); `pull` and `ack` are confirmed.
- **The Quint model (`quint/pachinko.qnt`):**
  1. *`pockets` state and `Pocket` type:* **confirmed** (`pockets: str -> Pocket` and `type Pocket = { status: PocketStatus, position: PocketPosition }`, alongside `records: (str, str) -> Record`).
- **The handbook:**
  1. *`docs/project/purpose-and-scope.md`:* **confirmed** (all three quoted sentences).
  2. *`docs/explanation/prior-art.md`:* **confirmed at `1fe682d`** (all quoted statements held before step 5's edit).
- **Corrections to the "Today" summaries inside Readings 4 and 5 (established with Neon's encoded-intent check before Stop 1):**
  1. *Reading 4 ("Today", rank bound and position visibility):* **corrected** — only `crates/` bounds `Rank(i64)` at `1fe682d`; `docs/specs/pachinko.allium` types `rank` as unbounded `Integer`, `double/pachinko_double/model.py` uses unbounded `int` (`N03` in `double/SPEC-NOTES.md`), and `tickets/T48-bound-rank-to-signed-64-bit.md` is `status: todo`. Also, `position` is shown to no caller outside `#[cfg(feature = "testing")]` (`crates/libpachinko/src/queue/inspect.rs`) beyond the record positions the public `records::PocketRecords` seam passes to a store's implementer.
  2. *Reading 5 ("Today", publish answers and equal-rank wire reply):* **corrected** — on batch `POST /records`, an equal rank is answered for its row alone as `"equal_rank"` inside `200 {"outcomes": [...]}` (`docs/reference/http-api.md`), whereas single `PUT` answers `409 equal_rank`; and at `1fe682d`, `Publish` in `docs/specs/pachinko.allium` and `quint/pachinko.qnt` answer nothing and name no refusal yet, and `double/` answers nothing (`Queue.publish` returns `None`) but raises `EqualRankRefused` on an equal rank (`double/pachinko_double/refusals.py`; S017 in `double/tests/test_publish.py`) (`tickets/T51-answers.md` and `tickets/T52-refusals.md` are `status: todo`), so only `crates/` returns those outcomes today.

### The maintainer's reading of the note, and the keys today (step 3)

#### Maintainer's Stop 1 answers (`2026-12-09`)

Stop 1 was put to the maintainer on `2026-12-09` before any external object-store research, any run of `target/debug/pachinko`, or any edit to `docs/explanation/prior-art.md`. The question dialogs (`AskUserQuestion`) were presented by the manager (Claude Code), with a visual artifact page (`https://claude.ai/artifact/WRFrRYsaxvuRVCBxNLCH7W`) and a Neon (`gemini-4-neon-high`) read of encoded intent (`ai_tmp/neon-stop1/findings.md`) shown first. Verbatim answers from `ai_tmp/stop-1-ruling.md` (`2026-12-09`):

```text
# T53 Stop 1 (step 3): the maintainer's answers, 2026-12-09

Round 1 (AskUserQuestion; page https://claude.ai/artifact/WRFrRYsaxvuRVCBxNLCH7W; Neon read ai_tmp/neon-stop1/findings.md)
- Q1 readings: "1a: pocket = bucket", with the note: "option 3 is kind of correct, kind of. the difference is that the pocket key provides the simulated folder structure. e.g. while in gcs gs://my-bucket/2026/invoices/receipt.pdf, `my-bucket` is the bucket and `2026/invoices/receipt.pdf` is the object name. For us we would do something more like `my-bucket/2026/invoices` for the pocket and `receipt.pdf` for the record. So the example kind of breaks down a little bit. Does that make sense? Right now we are not concerned with \"topics\" and \"access control\" but in the future this folder abstraction could be the foundation for adding such things in a way that might be more interesting and powerful."
- Q2 readings 4 and 5: "Neither (Recommended)"
- Q3 references: "I need more context, I'm not sure what is being asked. /show-me in a more visual way"
- Q4 stores: "Amazon S3, Google Cloud Storage, An open-source store", note: "especially for the open source option, look at what the performance considerations are for having a multi-part path key."

Round 2
- Q1 restatement ("The pocket key carries the folder path and the record key is the leaf ... A later ticket could build topics or access control on that, but neither is in scope now."): "Yes, that's it (Recommended)"
- Q2 which steps: "A, B, C; D as future (Recommended)" (A publish, B pull answer, C ack/nack; D a pull naming a folder recorded as future only)
- Q3 open-source store: "MinIO (Recommended), SeaweedFS, Garage"
- Q4 bounding rulings: "No; future noted (Recommended)"
```

Summary of what Stop 1 settled:

- **Confirmed readings:** **Reading 1a** (the pocket as the container and the record as the object, which is today's two-level shape) and **a new reading, "a pocket key as a folder path"** (absorbing parts of readings 2 and 3, covering steps A publish, B pull's batch and lease view, and C ack/nack, with step D — a pull naming a folder — recorded only as a future upside or downside for topics or access control).
- **Excluded readings:** Reading 1b (namespace above the pocket), Reading 4 (version or generation on a reference) and Reading 5 (caller-stated preconditions).
- **Stores to read:** Amazon S3, Google Cloud Storage, MinIO, SeaweedFS and Garage, with attention to multi-part `/` key performance on the open-source stores.
- **Bounding rulings:** none moves (`"No; future noted (Recommended)"`).

#### Write-up of the maintainer's added reading (before step 4)

- **A pocket key as a folder path (`pocket_key` carries `my-bucket/2026/invoices`, `record_key` carries `receipt.pdf`).**
  - *The object store (unverified before step 4):* in an object store such as Google Cloud Storage (`gs://my-bucket/2026/invoices/receipt.pdf`), the container is a single top-level bucket (`my-bucket`) and the simulated folder structure lives inside the `/`-delimited object name (`2026/invoices/receipt.pdf`), with `/` prefixes used for folder-like organisation, listing or access control, and with store-dependent performance and naming rules on multi-part `/` keys.
  - *Today (re-read from `1fe682d`):* `docs/specs/pachinko.allium` types `Pocket.key: String` (`OnePocketPerKey`) and `Record.key: String` (`OneRecordPerKeyPerPocket`) with no length, character or delimiter rule, creates a pocket on its first `Publish(pocket_key, record_key, rank, payload)` (`PublishIntoNewPocket`), never removes an `idle` pocket (`IdleHasNoRecords`, `ReviveIdlePocket`), hands the front pocket (`min_by(free, p => p.position)`, `docs/decisions/0023-pocket-order.md`) to `Pull(consumer, limit)` returning `lease.pocket.key` on `Consuming`, and settles held records by `Ack(consumer, lease, record_key)` and `Nack(consumer, lease, record_key)`. On HTTP (`docs/reference/http-api.md`), `PUT /pockets/{pocket_key}/records/{record_key}` carries both keys percent-encoded in the path, `POST /records` carries raw JSON strings `pocket_key` and `record_key`, `POST /consumers/{consumer_id}/pull` and `GET /consumers/{consumer_id}/lease` return `"pocket_key"` and `"record_key"`, and `POST /leases/{lease_id}/ack` and `/nack` carry `"record_key"` in JSON. Scenario S020 (`docs/reference/testing.md`, `crates/pachinko/tests/http.rs`) pins `/` as an ordinary character in both keys; `crates/libpachinko/src/queue/pockets.rs` stores pockets in `by_key: BTreeMap<PocketKey, Pocket<R>>` and `order: BTreeSet<(Position, PocketKey)>`, and `double/pachinko_double/queue.py` stores `dict[str, Pocket]` and `dict[tuple[str, str], Record]`.
  - *What it would change:* across steps A (publish), B (pull's batch and lease view) and C (ack and nack), callers place the simulated folder path in `pocket_key` (`my-bucket/2026/invoices`) and the leaf name in `record_key` (`receipt.pdf`). That may keep today's opaque string keys unchanged, or state key bounds, non-emptiness, `/` segment rules or path-versus-body wire rules in the specification and HTTP API. Step D (a future pull, listing or policy naming a folder prefix, out of scope now) would add a prefix parameter or surface read and an index or scan over matching pockets.
  - *Example:* today, single publish sends `PUT /pockets/my-bucket%2F2026%2Finvoices/records/receipt.pdf` with `{"rank": 1, "payload": "aGVsbG8="}` (or batch `POST /records` with `{"records": [{"pocket_key": "my-bucket/2026/invoices", "record_key": "receipt.pdf", "rank": 1, "payload": "aGVsbG8="}]}`), `POST /consumers/c1/pull` answers `"pocket_key": "my-bucket/2026/invoices"` and `"records": [{"record_key": "receipt.pdf", ...}]`, and `POST /leases/{lease_id}/ack` sends `{"consumer_id": "c1", "record_key": "receipt.pdf"}`. If a future ticket ever added step D, a consumer or policy might name a folder prefix such as `my-bucket/2026/`.
  - *Runs into:* on HTTP `PUT`, `{pocket_key}` sits ahead of `/records/{record_key}`, so raw `/` in a `PUT` path cannot match a single path segment. No rule removes an `idle` pocket, so fine-grained folder-path pockets live in memory for the deployment's life. Any new key or `/` segment bound refuses keys accepted today. Stated in the specification, it would on `docs/decisions/0025-caller-contract.md`'s `RankOutOfRange` precedent add a named refusal (`T52`) and parallel `T48`. A wire-only length check would be the transport's (0025 does not rule on keys). Step D (future only) meets `"Topics: a deployment is one queue; separate concerns run separate deployments"`, `docs/decisions/0023-pocket-order.md`'s single `Pocket.position` order, and `docs/project/purpose-and-scope.md`'s `"No persistence, authentication or TLS."`

#### The keys today (established after Stop 1)

All four unverified items in Context are needed by the confirmed readings (Reading 1a and the folder-path reading both depend on empty-key behaviour, unencoded `/` versus `%2F`, key length bounds on `PUT` versus `POST /records`, and how `double/` stores pockets), so none was skipped as not needed.

1. **Pinned crate and double source read (at `1fe682d`):**
   - `crates/pachinko/src/http.rs` lines 95–96 register `.route("/pockets/{pocket_key}/records/{record_key}", put(publish))` and `.route("/records", post(batch::publish_batch))`; `publish` extracts `Path((pocket_key, record_key)): Path<(String, String)>` (`impl From<PathRejection> for Refusal` in `crates/pachinko/src/http.rs` line 298 maps `PathRejection` to `400 bad_request`), while `batch::publish_batch` in `crates/pachinko/src/http/batch.rs` deserialises JSON `pocket_key: String` and `record_key: String`, refused as `413 body_too_large` by `BoundedJson` and `Refusal::from_json` in `crates/pachinko/src/http.rs` (lines 288 and 307), under `DefaultBodyLimit::max(limits.body_bytes)` (line 82; `16 * 1024 * 1024` bytes by default in `crates/pachinko/src/config.rs`).
   - `crates/pachinko/src/http/leases.rs` defines `SettleBody { consumer_id: String, record_key: String }` (lines 15–18 at `1fe682d`; 16–19 at `504de39`), taken as `BoundedJson<SettleBody>` at lines 76 and 92 (78 and 94 at `504de39`); `crates/pachinko/src/http.rs` line 71 notes `"The body limit replaces axum's default of 2 MiB on every route."`; and `crates/pachinko/src/http/lease_read.rs` defines `LeaseRecordReply { record_key: String, ... }` and `LeaseReply { pocket_key: String, ... }` (lines 18–23 and 50–54) (source read at `1fe682d`, not probed live for `GET /consumers/{id}/lease`, `/nack` or over-budget settle keys).
   - `matchit-0.8.4/src/tree.rs`: for `/pockets/{pocket_key}/records/{record_key}`, `NodeType::Param` matches up to the next `/` (`lines 564–605`), so `/pockets//records/k1` finds `/` at index 0 of `"/records/k1"` and binds `pocket_key = ""`, whereas `/pockets/p1/records/` matches the static child `b"/records/"` in full and leaves no bytes for `{record_key}`; that node holds no route value, so `at` returns `MatchError::NotFound` (`lines 491–506`, answered as `404 Not Found` with empty body). Any unencoded `/` inside `{pocket_key}` or `{record_key}` fails route matching the same way, and `insert` (`lines 372–374`) rejects catch-all parameters `{*...}` unless they are at the very end of the route pattern.
   - `axum-0.8.9/src/routing/url_params.rs` (`line 25`) and `axum-0.8.9/src/util.rs` (`PercentDecodedStr::new`, `lines 20–23`) percent-decode each matched parameter after `matchit` splits on `/`; `%2F` decodes to `'/'`, and non-UTF-8 percent-encoded bytes fail `PercentDecodedStr::new` -> `InvalidUtf8InPathParam` -> `PathRejection::FailedToDeserializePathParams` -> `400 bad_request`.
   - `hyper-1.12.0/src/proto/h1/role.rs` (`line 34` and `lines 190–192`) defines `const MAX_URI_LEN: usize = (u16::MAX - 1) as usize` (`65,534`, matching `const MAX_LEN: usize = (u16::MAX - 1) as usize` in `http-1.5.0/src/uri/mod.rs` `line 145`) and rejects any HTTP/1.1 request target with `len > MAX_URI_LEN` before `axum` runs, answering an empty `414 URI Too Long` (`Err(Parse::UriTooLong)`). Because `"/pockets/"` (9 bytes) + `"/records/"` (9 bytes) take 18 bytes, `{pocket_key}` and `{record_key}` share at most `65,516` wire-encoded bytes on `PUT` (with each `%2F` costing 3 bytes).
   - `double/pachinko_double/queue.py` (`lines 54–58`, `72–73` at `1fe682d`; `55–59`, `76–77` at `504de39`) stores pockets in `self._state.pockets: dict[str, Pocket]` (Python hash/insertion-ordered `dict` keyed by `pocket_key`) and records in `self._state.records: dict[tuple[str, str], Record]` keyed by `(pocket_key, record_key)`; `double/pachinko_double/inspection.py` (`lines 72–130` at `1fe682d`; `72–131` at `504de39`) materialises `Snapshot` tuples and per-pocket `MappingProxyType` views on read and guard checks, with no `/` splitting, character restriction or length cap. Confirmed against `double/pachinko_double/` via uncommitted `ai_tmp/probe_double.py` (`PYTHONPATH=double .pixi/envs/default/bin/python -B ai_tmp/probe_double.py`, run at `a7a1941` with uncommitted changes on `2026-12-10`, `exit 0`), calling `queue.publish("", "", 1, b"hello")` and `queue.publish("my-bucket/2026/invoices", "receipt.pdf", 2, b"hello")`:

     ```text
     _state.pockets: dict ['', 'my-bucket/2026/invoices']
     _state.records: dict [('', ''), ('my-bucket/2026/invoices', 'receipt.pdf')]
     snapshot.pockets: tuple [('', 'queued', 0), ('my-bucket/2026/invoices', 'queued', 2)]
     snapshot.records: tuple [('', '', 1), ('my-bucket/2026/invoices', 'receipt.pdf', 2)]
     ```

2. **Live verification against `target/debug/pachinko` after `just build` (at `1fe682d`, `2026-12-09`, driven by uncommitted `ai_tmp/probe_keys.py`, `exit 0`):**

   `<'x'*N>` stands for `N` repeated characters, sent raw in a `PUT` request target (`3a`, `3b` and `3d`) and JSON-quoted as a string literal in a `POST /records` body (`3c` and `3e`); each request also carried `Host`, `Connection: close` and `Content-Length`, which the client did not print.

```text
=== 1a. Empty pocket key on PUT ===
> PUT /pockets//records/k1 HTTP/1.1
> Content-Type: application/json
> {"rank":1,"payload":"aGVsbG8="}
< HTTP/1.1 200 OK
< content-type: application/json
< content-length: 21
< body: '{"outcome":"created"}'

=== 1a-verify. Pull pocket created by /pockets//records/k1 ===
> POST /consumers/c1/pull HTTP/1.1
> Content-Type: application/json
> {"limit":10}
< HTTP/1.1 200 OK
< content-type: application/json
< content-length: 170
< body: '{"outcome":"batch","lease_id":"04fdf5a1669e9d550000000000000001","pocket_key":"","expires_at":1796882644618,"records":[{"record_key":"k1","rank":1,"payload":"aGVsbG8="}]}'

=== 1b. Empty record key on PUT ===
> PUT /pockets/p1/records/ HTTP/1.1
> Content-Type: application/json
> {"rank":1,"payload":"aGVsbG8="}
< HTTP/1.1 404 Not Found
< content-length: 0
< body: ''

=== 1c. Empty pocket key and empty record key on PUT ===
> PUT /pockets//records/ HTTP/1.1
> Content-Type: application/json
> {"rank":1,"payload":"aGVsbG8="}
< HTTP/1.1 404 Not Found
< content-length: 0
< body: ''

=== 1d. Empty pocket_key and record_key on POST /records ===
> POST /records HTTP/1.1
> Content-Type: application/json
> {"records":[{"pocket_key":"","record_key":"","rank":1,"payload":"aGVsbG8="}]}
< HTTP/1.1 200 OK
< content-type: application/json
< content-length: 24
< body: '{"outcomes":["created"]}'

=== 1d-pull. Pull empty-key record ===
> POST /consumers/c1/pull HTTP/1.1
> Content-Type: application/json
> {"limit":10}
< HTTP/1.1 200 OK
< content-type: application/json
< content-length: 168
< body: '{"outcome":"batch","lease_id":"e9c6fab2142842c70000000000000001","pocket_key":"","expires_at":1796882644623,"records":[{"record_key":"","rank":1,"payload":"aGVsbG8="}]}'

=== 1d-ack. Ack empty record_key ===
> POST /leases/e9c6fab2142842c70000000000000001/ack HTTP/1.1
> Content-Type: application/json
> {"consumer_id":"c1","record_key":""}
< HTTP/1.1 200 OK
< content-type: application/json
< content-length: 19
< body: '{"outcome":"acked"}'

=== 2a. Unencoded '/' in pocket_key on PUT ===
> PUT /pockets/my-bucket/2026/invoices/records/receipt.pdf HTTP/1.1
> Content-Type: application/json
> {"rank":1,"payload":"aGVsbG8="}
< HTTP/1.1 404 Not Found
< content-length: 0
< body: ''

=== 2b. Unencoded '/' in record_key on PUT ===
> PUT /pockets/my-bucket/records/2026/receipt.pdf HTTP/1.1
> Content-Type: application/json
> {"rank":1,"payload":"aGVsbG8="}
< HTTP/1.1 404 Not Found
< content-length: 0
< body: ''

=== 2c. Unencoded '/records/' inside path on PUT ===
> PUT /pockets/a/records/b/records/c HTTP/1.1
> Content-Type: application/json
> {"rank":1,"payload":"aGVsbG8="}
< HTTP/1.1 404 Not Found
< content-length: 0
< body: ''

=== 2d. Percent-encoded '%2F' in pocket_key on PUT ===
> PUT /pockets/my-bucket%2F2026%2Finvoices/records/receipt.pdf HTTP/1.1
> Content-Type: application/json
> {"rank":1,"payload":"aGVsbG8="}
< HTTP/1.1 200 OK
< content-type: application/json
< content-length: 21
< body: '{"outcome":"created"}'

=== 2e. Unencoded '/' in pocket_key on POST /records supersedes '%2F' PUT ===
> POST /records HTTP/1.1
> Content-Type: application/json
> {"records":[{"pocket_key":"my-bucket/2026/invoices","record_key":"receipt.pdf","rank":2,"payload":"aGVsbG8="}]}
< HTTP/1.1 200 OK
< content-type: application/json
< content-length: 27
< body: '{"outcomes":["superseded"]}'

=== 2f. Pull folder-path pocket ===
> POST /consumers/c1/pull HTTP/1.1
> Content-Type: application/json
> {"limit":10}
< HTTP/1.1 200 OK
< content-type: application/json
< content-length: 202
< body: '{"outcome":"batch","lease_id":"74ca4acecb1af7410000000000000001","pocket_key":"my-bucket/2026/invoices","expires_at":1796882644629,"records":[{"record_key":"receipt.pdf","rank":2,"payload":"aGVsbG8="}]}'

=== 2g. Invalid UTF-8 percent-encoding on PUT ===
> PUT /pockets/%FF/records/k1 HTTP/1.1
> Content-Type: application/json
> {"rank":1,"payload":"aGVsbG8="}
< HTTP/1.1 400 Bad Request
< content-type: application/json
< content-length: 78
< body: '{"error":"bad_request","message":"Invalid URL: Invalid UTF-8 in `pocket_key`"}'

=== 3a. PUT at exact http::uri::MAX_LEN (65534-byte path, 65515-byte pocket_key) ===
> PUT /pockets/<'a'*65515>/records/k HTTP/1.1
> Content-Type: application/json
> {"rank":1,"payload":"aGVsbG8="}
< HTTP/1.1 200 OK
< content-type: application/json
< content-length: 21
< body: '{"outcome":"created"}'

=== 3b. PUT at http::uri::MAX_LEN + 1 (65535-byte path, 65516-byte pocket_key) ===
> PUT /pockets/<'a'*65516>/records/k HTTP/1.1
> Content-Type: application/json
> {"rank":1,"payload":"aGVsbG8="}
< HTTP/1.1 414 URI Too Long
< content-length: 0
< body: ''

=== 3c. POST /records with 70000-byte pocket_key (> 65534 URI bound, < 16 MiB body bound) ===
> POST /records HTTP/1.1
> Content-Type: application/json
> {"records":[{"pocket_key":<'b'*70000>,"record_key":"k","rank":1,"payload":"aGVsbG8="}]}
< HTTP/1.1 200 OK
< content-type: application/json
< content-length: 24
< body: '{"outcomes":["created"]}'

=== 3d. PUT attempting to supersede that 70000-byte pocket_key ===
> PUT /pockets/<'b'*70000>/records/k HTTP/1.1
> Content-Type: application/json
> {"rank":2,"payload":"aGVsbG8="}
< HTTP/1.1 414 URI Too Long
< content-length: 0
< body: ''

=== 3e. POST /records exceeding --max-body-bytes 200 via 200-byte pocket_key (server started with --max-payload-bytes 16 --max-body-bytes 200) ===
> POST /records HTTP/1.1
> Content-Type: application/json
> {"records":[{"pocket_key":<'c'*200>,"record_key":"k","rank":1,"payload":""}]}
< HTTP/1.1 413 Payload Too Large
< content-type: application/json
< content-length: 105
< body: '{"error":"body_too_large","message":"the request body is over the limit of 200 bytes (--max-body-bytes)"}'
```

### The sources: URL, date read and quoted text for each (step 4)

All 62 cited primary URLs below were fetched directly over HTTPS on `2026-12-09` (and `weed/command/s3.go` on `2026-12-10` during Round 1 fixes) into `ai_tmp/sources/` (uncommitted) and read in full without tool truncation or summarisation. Earlier sections of `docs/explanation/prior-art.md` were checked against these reads; none surveyed an object store and no existing claim conflicted.

#### Fate of every "the object store" sentence under "The readings"

- **Reading 1 (`tickets/T53-pockets-as-object-storage.md` lines 253–254):** *"an object is addressed by two parts, the name of a container (often called a bucket) and a key within it."* — **found and qualified:** all five stores address a live object by `(bucket, key)`, qualified by an optional version ID when bucket versioning is enabled (Amazon S3 `Welcome.html`, MinIO `objects-and-versioning`, SeaweedFS `Amazon-S3-API`) or by a store-assigned generation number (Google Cloud Storage `objects`), and in Garage one bucket ID may carry multiple global or access-key-local aliases (`features/`, `garage-admin-v2.json`).
- **Reading 2 (`tickets/T53-pockets-as-object-storage.md` lines 274–276):** *"keys are flat strings; a listing takes a prefix and a delimiter and answers the matching keys in the order of their bytes, a page at a time; what looks like a folder is that convention and nothing more."* — **corrected:** holds for Amazon S3 general-purpose buckets (`object-keys.html`, `using-prefixes.html`, `API_ListObjectsV2.html`); for Google Cloud Storage flat-namespace buckets it holds except for the comparator, since `objects` and `objects/list` document lexicographic order by name without stating byte order; and Garage rejects POSIX/filesystem emulation (`design/goals/`, though its `ListObjectsV2` ordering and paging details were not verified from source). False as a general rule across the stores read: Amazon S3 directory buckets maintain actual `/` directories and return unsorted `ListObjectsV2` results (`directory-buckets-overview.html`, `API_ListObjectsV2.html`); Google Cloud Storage hierarchical-namespace buckets create real folder resources with atomic rename and recursive `ls -r`-style listing traversal (`hns-overview`, `folders-overview`, `hns-buckets-best-practices`); MinIO in default safe mode maps `/` onto POSIX directories `<drive>/<bucket>/<object>/xl.meta` on disk (storing directory objects ending in `/` under a suffixed name) and documents parent/child key collisions as unsupported (`GET`/`HEAD` still work; `LIST` at the collision returns empty) (`objects-and-versioning`, `minio-limits.md`, `xl-storage.go`, `metacache-walk.go`); and SeaweedFS maps `/` onto Filer directory entries under `/buckets/<bucket>/`, creating missing parent directory rows on write (`Amazon-S3-API`, `Directories-and-Files`, `filer.go`).
- **Reading 3 (`tickets/T53-pockets-as-object-storage.md` lines 292–293):** *"a key is a string the store never interprets, with a stated bound on its length and stated rules on its characters."* — **corrected:** stated length bounds and character rules exist (S3 1–1,024 UTF-8 bytes; GCS flat 1–1,024 UTF-8 bytes, HNS 512-byte folder + 512-byte base and max depth 50; MinIO 1–1,024 bytes safe / 4,096 bytes extended and 255 bytes per `/` segment; SeaweedFS `MaxS3ObjectKeyLength = 1024` plus per-segment `MaxFilenameLength`; Garage on LMDB 479 bytes), whereas `"never interprets"` fails for S3 relative `../` segment counting, `"soap"` on virtual-hosted requests and directory-bucket `/` (`object-keys.html`, `directory-buckets-overview.html`), GCS `.` / `..` / `.well-known/acme-challenge/` rejections and HNS `/` (`objects`), MinIO `/` POSIX directory mapping and `.` / `..` / `//` / leading or trailing `/` checks (`object-api-utils.go`, `objects-and-versioning`), and SeaweedFS `/` Filer directories, `\`-to-`/` default normalisation and `.` / `..` rejection (`header.go`, `filer.go`).
- **Readings 4 and 5 (`tickets/T53-pockets-as-object-storage.md` lines 308–310 and 333–335):** **dropped (unconfirmed at Stop 1)** — the maintainer answered `"Neither (Recommended)"` on `2026-12-09`, so neither sentence was carried forward.
- **Maintainer's added folder-path reading (`ai_tmp/stop-1-ruling.md`):** *"in gcs gs://my-bucket/2026/invoices/receipt.pdf, `my-bucket` is the bucket and `2026/invoices/receipt.pdf` is the object name."* — **found** in Google Cloud Storage `https://docs.cloud.google.com/storage/docs/objects` (`"For example, if you create an object named folder1/file.txt in the bucket your-bucket, the path to the object is your-bucket/folder1/file.txt, and Cloud Storage has no folder named folder1 stored within it. From the perspective of Cloud Storage, the string folder1/ is part of the object's name."`).

#### 1. Amazon S3 (14 URLs, read `2026-12-09`)

- `https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html` (`2026-12-09`): `"A bucket is a container for objects."`; `"To store your data in Amazon S3, you first create a bucket and specify a bucket name and AWS Region. Then, you upload your data to that bucket as objects in Amazon S3. Each object has a key (or key name), which is the unique identifier for the object within the bucket."`; `"you can use S3 Versioning to keep multiple versions of an object in the same bucket"`; `"Amazon S3 provides strong read-after-write consistency for PUT and DELETE requests of objects in your Amazon S3 bucket in all AWS Regions."`
- `https://aws.amazon.com/s3/consistency/` (`2026-12-09`): `"After a successful write of a new object, or an overwrite or delete of an existing object, any subsequent read request immediately receives the latest version of the object. S3 also provides strong consistency for list operations, so after a write, you can immediately perform a listing of the objects in a bucket with any changes reflected."`
- `https://docs.aws.amazon.com/AmazonS3/latest/userguide/bucketnamingrules.html` (`2026-12-09`): `"Bucket names must be between 3 (min) and 63 (max) characters long."`; `"Bucket names can consist only of lowercase letters, numbers, periods (.), and hyphens (-)."`; `"specify the x-amz-bucket-namespace request header with the value set to account-regional along with specifying an account regional namespace formatted bucket name: customer-chosen-name-AWS-Account-ID-AWS-Region-an."`
- `https://docs.aws.amazon.com/AmazonS3/latest/userguide/create-bucket-overview.html` (`2026-12-09`): `"After you create a bucket, you can't change the bucket name, the bucket owner, or the Region."`; `"By default, Amazon S3 general purpose buckets exist in a global namespace. When you create a general purpose bucket, you can choose to create a bucket in the shared global namespace or you can choose to create a bucket in your account regional namespace. ... New general purpose buckets created in your account regional namespace are unique to your account and can never be re-created by another account."`
- `https://docs.aws.amazon.com/AmazonS3/latest/userguide/directory-bucket-naming-rules.html` (`2026-12-09`): `"base-name--zoneid--x-s3"`; `"Be unique within the chosen Zone (AWS Availability Zone or AWS Local Zone). Name must be between 3 (min) and 63 (max) characters long, including the suffix. Consists only of lowercase letters, numbers and hyphens (-)."`
- `https://docs.aws.amazon.com/AmazonS3/latest/userguide/VirtualHosting.html` (`2026-12-09`): `"Currently, Amazon S3 supports both virtual-hosted-style and path-style URL access in all AWS Regions. In Amazon S3, path-style URLs use the following format: https://s3.region-code.amazonaws.com/bucket-name/key-name"`, virtual-hosted format `"https://bucket-name.s3.region-code.amazonaws.com/key-name"`, and `"the SSL wildcard certificate matches only buckets that do not contain dots (.)."`
- `https://docs.aws.amazon.com/AmazonS3/latest/API/API_CreateBucket.html` (`2026-12-09`): `"Creates a new S3 bucket."`; `"There are two types of buckets: general purpose buckets and directory buckets."`; `"General purpose buckets exist in a global namespace, which means that each bucket name must be unique across all AWS accounts in all the AWS Regions within a partition."`; `x-amz-bucket-namespace`: `"Valid Values: account-regional | global"`.
- `https://docs.aws.amazon.com/AmazonS3/latest/API/API_DeleteBucket.html` (`2026-12-09`): `"Deletes the S3 bucket. All objects (including all object versions and delete markers) in the bucket must be deleted before the bucket itself can be deleted."`; `"Directory buckets - If multipart uploads in a directory bucket are in progress, you can't delete the bucket until all the in-progress multipart uploads are aborted or completed."`; `"Directory buckets - For directory buckets, you must make requests for this API operation to the Regional endpoint. These endpoints support path-style requests in the format https://s3express-control.region-code.amazonaws.com/bucket-name . Virtual-hosted-style requests aren't supported."`
- `https://docs.aws.amazon.com/AmazonS3/latest/API/API_PutObject.html` (`2026-12-09`): request syntax `"PUT /Key+ HTTP/1.1"`; parameter `Key`: `"Object key for which the PUT action was initiated."`, `"Length Constraints: Minimum length of 1."`, `"Required: Yes"`; `"Directory buckets - For directory buckets, you must make requests for this API operation to the Zonal endpoint. These endpoints support virtual-hosted-style requests in the format https://amzn-s3-demo-bucket.s3express-zone-id.region-code.amazonaws.com/key-name . Path-style requests are not supported."`
- `https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-keys.html` (`2026-12-09`): `"The object key name consists of a sequence of Unicode characters encoded in UTF-8, with a maximum length of 1,024 bytes"`; `"The prefix, the delimiter (/), and the name of the object are included in the 1,024 byte limitation for the object key name."`; `"Object key names with the value \"soap\" aren't supported for virtual-hosted-style requests."`; `"The Amazon S3 data model is a flat structure: You create a bucket, and the bucket stores objects. There is no hierarchy of subbuckets or subfolders."`; `"The Amazon S3 console implements folder object creation by creating a zero-byte object with the folder prefix and delimiter value as the key."`; Safe characters (`0-9`, `a-z`, `A-Z`, `!`, `-`, `_`, `.`, `*`, `'`, `(`, `)`); `"Characters that might require special handling"` (`"ASCII character ranges 00–1F hex (0–31 decimal) and 7F (127 decimal)"`, `&`, `$`, `@`, `=`, `;`, `/`, `:`, `+`, space, `,`, `?`); `"Characters to avoid"` (`\`, `{`, `"Non-printable ASCII characters (128–255 decimal characters)"`, `^`, `}`, `%`, `` ` ``, `]`, `"`, `>`, `[`, `~`, `<`, `#`, `|`); `"Object keys that contain relative path elements (for example, ../) are valid if, when parsed left-to-right, the cumulative count of relative path segments never exceeds the number of non-relative path elements encountered."`; `"we recommend avoiding period-only path segments in object key names."`; `"Amazon S3 sorts object keys, including prefixes, lexicographically by their UTF-8 encoded byte values."`
- `https://docs.aws.amazon.com/AmazonS3/latest/userguide/using-prefixes.html` (`2026-12-09`): `"You can think of prefixes as a way to organize your data in a similar way to directories. However, prefixes are not directories."`; `"Searching by prefix limits the results to only those keys that begin with the specified prefix. The delimiter causes a list operation to roll up all the keys that share a common prefix into a single summary list result."`; `"There is nothing unique about the slash (/) character, but it is a very common prefix delimiter."`
- `https://docs.aws.amazon.com/AmazonS3/latest/userguide/optimizing-performance.html` (`2026-12-09`): `"Amazon S3 supports at least 3,500 PUT/COPY/POST/DELETE or 11,000 GET/HEAD requests per second per partitioned prefix and automatically scales to higher request rates as your traffic grows."`; `"Amazon S3 does not treat the forward slash (/) as a special character, and a prefix does not need to end in /, so organizing keys into folder-like paths does not by itself increase your request rate."`
- `https://docs.aws.amazon.com/AmazonS3/latest/userguide/directory-buckets-overview.html` (`2026-12-09`): `"Directory buckets use a hierarchical namespace that organizes objects into directories and lets individual directories scale horizontally as your workload grows."`; `"In a directory bucket, the forward slash (/) is the only supported delimiter and defines directory boundaries within an object key. For example, uploading an object with the key dir1/dir2/file1.txt creates the directories dir1/ and dir1/dir2/ if they don't already exist, then stores file1.txt in dir1/dir2/."`; `"The directory bucket indexing model returns unsorted results for the ListObjectsV2 API operation."`
- `https://docs.aws.amazon.com/AmazonS3/latest/API/API_ListObjectsV2.html` (`2026-12-09`): `"Returns some or all (up to 1,000) of the objects in a bucket with each request."`; `"For general purpose buckets, ListObjectsV2 returns objects in lexicographical order based on their key names."`; `"For directory buckets, ListObjectsV2 does not return objects in lexicographical order."`; `"Directory buckets - For directory buckets, / is the only supported delimiter."`; `"All of the keys that roll up into a common prefix count as a single return when calculating the number of returns."` (`MaxKeys` counts both `Contents` and `CommonPrefixes`; pagination uses `continuation-token` and `NextContinuationToken`, and directory buckets require `prefix` ending in `/` when `delimiter` is `/`).

#### 2. Google Cloud Storage (12 URLs, read `2026-12-09`)

- `https://docs.cloud.google.com/storage/docs/buckets` (`2026-12-09`): `"unlike directories and folders, you cannot nest buckets."`; `"You cannot change the name of an existing bucket."`; `"Bucket names can only contain lowercase letters, numeric characters, dashes (-), underscores (_), and dots (.). Spaces are not allowed. Names containing dots require verification. Bucket names must start and end with a number or letter. Bucket names must contain 3-63 characters. Names containing dots can contain up to 222 characters, but each dot-separated component can be no longer than 63 characters."`; `"Bucket names reside in a single namespace that is shared by all Cloud Storage users. This means that: Every bucket name must be globally unique."`; `"If a new bucket with the same name is created in a different location and within 10 minutes of the old bucket's deletion, requests made to the new bucket during this 10 minute timeframe might fail with a 404-Bucket Not Found error."`
- `https://docs.cloud.google.com/storage/docs/objects` (`2026-12-09`): `"Two important pieces of object metadata common to all objects are the object's name and its generation number. When you add an object to a Cloud Storage bucket, you specify the object name and Cloud Storage assigns the generation number. Together, the name and generation uniquely identify the object within that bucket."`; `"Objects are immutable, which means that an uploaded object cannot change throughout its storage lifetime."`; `"Object names can contain any sequence of valid Unicode characters. Object names cannot contain Carriage Return or Line Feed characters."`; `"Object names cannot start with .well-known/acme-challenge/. Objects cannot be named . or ..."` (`"."` or `".."`); `"Object name size in a flat namespace bucket: 1-1024 bytes when UTF-8 encoded."`; `"The maximum size of the folder name segment is 512 bytes when UTF-8 encoded."` and `"The maximum size of the base name segment is 512 bytes when UTF-8 encoded."`; strongly discourages XML 1.0 control characters (`#x7F–#x84` and `#x86–#x9F`), `#`, `[`, `]`, `*`, `?`, `:`, `"`, `<`, `>`, `|` and `./` or `../`; `"For example, if you create an object named folder1/file.txt in the bucket your-bucket, the path to the object is your-bucket/folder1/file.txt, and Cloud Storage has no folder named folder1 stored within it. From the perspective of Cloud Storage, the string folder1/ is part of the object's name."`; `"Note that because objects reside in a flat namespace, deeply nested, directory-like structures don't have the performance that a native filesystem has when listing deeply nested sub-directories."`
- `https://docs.cloud.google.com/storage/docs/json_api/v1` (`2026-12-09`): method table rows: Buckets `insert | POST /b | Creates a new bucket. Required query parameters: project` and `delete | DELETE /b/BUCKET | Permanently deletes an empty bucket.`; Objects `get | GET /b/BUCKET/o/OBJECT`, `insert | POST https://storage.googleapis.com/upload/storage/v1/b/BUCKET/o and POST /b/BUCKET/o` and `list | GET /b/BUCKET/o`; Folders `list | GET /b/BUCKET/folders`; ManagedFolders `setIamPolicy | PUT /b/BUCKET/managedFolders/MANAGED_FOLDER/iam | Updates an IAM policy for the specified managed folder.`
- `https://docs.cloud.google.com/storage/docs/json_api/v1/buckets/delete` (`2026-12-09`): `"Deletes an empty bucket. The request fails if there are any live or noncurrent objects in the bucket, but the request succeeds if the bucket only contains soft-deleted objects or incomplete uploads, such as ongoing XML API multipart uploads. Does not delete soft-deleted objects. When this API is used to delete a bucket with a soft delete policy, the bucket becomes soft-deleted"` (`DELETE https://storage.googleapis.com/storage/v1/b/bucket`).
- `https://docs.cloud.google.com/storage/docs/request-endpoints` (`2026-12-09`): JSON API base `https://storage.googleapis.com/storage/v1/b/...`; XML API path-style `https://storage.googleapis.com/BUCKET_NAME/OBJECT_NAME` and virtual-hosted-style `https://BUCKET_NAME.storage.googleapis.com/OBJECT_NAME`; `"Virtual hosted-style endpoints cannot be used to access domain-named buckets."`; `"You can use gRPC, a high performance, open source universal RPC framework developed by Google, to interact with Cloud Storage."`; `"you should encode the following characters when they appear in either the object name or query string of a request URL: !, #, $, &, ', (, ), *, +, ,, /, :, ;, =, ?, @, [, ], and space characters."`; `"Note that not all of the listed characters must be encoded in every scenario."`
- `https://docs.cloud.google.com/storage/docs/consistency` (`2026-12-09`): bulleted list under `"Cloud Storage provides strong global consistency for the following operations:"` (`Bucket listing`, `Bucket read-after-create`, `Bucket read-after-metadata-update`, `Bucket read-after-delete`, `Object read-after-write`, `Object read-after-metadata-update`, `Object read-after-delete`, `Object listing`); `"Cloud Storage also offers read-after-create, read-after-metadata-update, read-after-delete, and listing consistency for resources such as folders and managed folders."`; bulleted list under `"The following operations are eventually consistent:"` (`Granting access to or revoking access from resources.`, `Recreating buckets after deletion.`), followed by `"Buckets that are recreated after deletion might take several minutes to become accessible."`
- `https://docs.cloud.google.com/storage/docs/json_api/v1/objects/list` (`2026-12-09`): `"Retrieves a list of objects matching the criteria, ordered in the list lexicographically by name."`; `delimiter` parameter description: `"Returns results in a directory-like mode, with / being a common value for the delimiter. items[] contains object metadata for objects whose names do not contain delimiter, or whose names only have instances of delimiter in their prefix."` (with truncated names after `delimiter` returned in `prefixes[]`; also documenting `prefix`, `matchGlob`, `startOffset`, `endOffset`, `includeFoldersAsPrefixes`, `pageToken`, `nextPageToken`, and `"The recommended upper value for maxResults is 1000 objects in a single response."`, counting objects and prefixes together).
- `https://docs.cloud.google.com/storage/docs/folder-types` (`2026-12-09`): `"Cloud Storage offers three folder types: simulated folders, managed folders, and folders in buckets with hierarchical namespace enabled."` (contrasting simulated prefix-only folders in flat buckets, IAM-scoped managed folders, and real folder resources in HNS buckets).
- `https://docs.cloud.google.com/storage/docs/folders-overview` (`2026-12-09`): `"Maximum folder name size: 512 bytes (UTF-8 encoded). Maximum folder depth: Buckets with hierarchical namespace enabled support a maximum folder depth of 50."`; `"while folder names can normally be nested up to 50 levels deep, managed folder names can only be nested up to 15 levels deep."`; `"The operation is an atomic, metadata-only change that updates the folder's path without physically copying or deleting the underlying objects."`; `"A single response page can contain a maximum of 1000 folders."`
- `https://docs.cloud.google.com/storage/docs/hns-overview` (`2026-12-09`): `"Buckets with hierarchical namespace enabled offer up to 8 times higher initial QPS limits for reading and writing objects compared to buckets without hierarchical namespace enabled."`; `"The renaming operation involves renaming every object using tools by copying every object to a destination location and deleting the original object from the source location."`; `"The rename folders operation helps you to atomically rename the path of a folder and its underlying folders without deleting any objects."`
- `https://docs.cloud.google.com/storage/docs/hns-buckets-best-practices` (`2026-12-09`): `"listing all objects for the entire bucket or with a prefix is resource-intensive as the operation must traverse each folder and subfolder, similar to the ls -r command in a file system. Consequently, if there are more folders in your bucket, the slower the object listing happens. A large number of empty folders can also negatively impact object listing performance."` (recommending object listing with `delimiter=/` inside a single folder for fast single-directory scans).
- `https://docs.cloud.google.com/storage/docs/request-rate` (`2026-12-09`): `"In order to provide consistent object listing, Cloud Storage maintains an index of object keys for each bucket."`; `"This index is stored in lexicographical order"`; `"Auto-scaling of an index range can be slowed when using sequential names, such as object keys based on a sequence of numbers or timestamp. This occurs because requests are constantly shifting to a new index range, making redistributing the load harder and less effective."`; `"when writing objects under a new prefix, you should ramp up the request rate gradually"`.

#### 3. MinIO (11 URLs, read `2026-12-09`)

- `https://docs.min.io/aistor/administration/objects-and-versioning/` (`2026-12-09`): `"With path-style lookups, applications specify the full path to a bucket, such as aistor.example.net/mybucket. With virtual-host lookups, applications specify the bucket as a subdomain, such as mybucket.aistor.example.net/."`; `"To enable virtual-host bucket lookup, you must set the MINIO_DOMAIN environment variable"`; `"automatically create a folder structure using prefixes"`; `"Each write adds a version. Nothing already stored is overwritten."`; `"Specifically, hardware using slower drives or network infrastructures tend to exhibit poor performance in buckets or prefixes with a flat hierarchy of objects."` (recommending 10,000 objects per prefix as a baseline on modest/budget hardware, while enterprise hardware handles millions); `"Applications must assign non-conflicting, unique keys for all objects. This includes avoiding creating objects where the name can collide with that of a parent or sibling object. MinIO returns an empty set for LIST operations at the location of the collision."`; `"While you can perform GET or HEAD operations against these objects, the name collision causes LIST operations to return an empty result set at the /invoices/2024/january path."`
- `https://docs.min.io/aistor/reference/aistor-server/thresholds/` (`2026-12-09`): table rows `Maximum length for bucket names | 63 bytes`, `Maximum length for each / separated segment of an object name | 255 bytes`, `Maximum objects per list request | 1,000` (Practical limit), `Maximum length for object names | 1024 bytes | 4096 bytes` (Safe mode vs Extended mode), `Maximum path segment length | 255 bytes | 255 bytes`, and `Write quorum` (`N - parity + 1` when data shards equal parity shards, otherwise `N - parity`); `"The names minio and aistor are reserved for internal use and cannot be used as bucket names or AIStor Tables warehouse names."`; `"The reservation is an exact, case-sensitive match on the full name."`; `"The .minio.sys bucket is also reserved as an internal metadata bucket and is not accessible through the S3 API."`; `"Object names in MinIO AIStor are restricted primarily by the local operating system and filesystem."`; `"MinIO recommends using a Linux operating system with an XFS based filesystem for production workloads."`; `"This behavior only applies to servers running the default object name mode. Clusters using the extended object naming mode do not have this behavior."`
- `https://docs.min.io/aistor/reference/aistor-server/extended-name-mode/` (`2026-12-09`): `"Use the --object-naming=extended parameter when starting up MinIO AIStor for the first time."`; documents encoding of leading `/` (`/myobject → ◖myobject`), double `//` (`my//object → my⫽/object`), trailing `/` (`myobject/ → myobject◗`), special characters, and appending terminal `◊` (`U+25CA`, table row `Prevents filesystem conflicts | All names end with ◊`).
- `https://docs.min.io/aistor/operations/core-concepts/erasure-coding/` (redirected from `https://docs.min.io/community/minio-object-store/operations/concepts/erasure-coding.html`, `2026-12-09`): `"The value K here is the write quorum for the deployment. The erasure set must therefore have at least K drives online to support write operations. When parity EC:M is exactly 1/2 the erasure set size, the write quorum is K+1 instead, as described below."`
- `https://raw.githubusercontent.com/minio/minio/master/docs/minio-limits.md` (`2026-12-09`): table rows `Maximum number of objects returned per list objects request | 1000`, `Maximum length for bucket names | 63`, `Maximum length for object names | 1024`, `Maximum length for '/' separated object name segment | 255`; `"Object name restrictions on MinIO are governed by OS and filesystem limitations."`; `"Objects must not have conflicting objects as parent objects, applications using this behavior should change their behavior and use non-conflicting unique keys, for example situations such as following conflicting key patterns are not supported."` followed by two `PUT` example blocks (`PUT <bucketname>/a/b/1.txt` then `PUT <bucketname>/a/b`, and the reverse).
- `https://raw.githubusercontent.com/minio/minio/master/cmd/api-router.go` (`2026-12-09`, source read): builds `apiRouter.Host("{bucket:.+}."+domainName).Subrouter()` for each configured `globalDomainNames` entry and a path-style fallback `apiRouter.PathPrefix("/{bucket}").Subrouter()`, then registers object routes with `.Path("/{object:.+}")` on those subrouters.
- `https://raw.githubusercontent.com/minio/minio/master/cmd/bucket-handlers.go` (`2026-12-09`, source read): `PutBucketHandler` validates the bucket name and creates the bucket explicitly via `objectAPI.MakeBucket(ctx, bucket, opts)`; `DeleteBucketHandler` parses `xhttp.MinIOForceDelete` (`x-minio-force-delete`, rejecting it when object locking or active replication rules apply) and calls `objectAPI.DeleteBucket(ctx, bucket, DeleteBucketOptions{...})`.
- `https://raw.githubusercontent.com/minio/minio/master/cmd/object-api-utils.go` (`2026-12-09`, source read): `minioMetaBucket = ".minio.sys"` (`isMinioMetaBucketName`); `IsValidBucketName` returns `true` early for `isMinioMetaBucketName(bucket)` and enforces `len(bucket) < 3 || len(bucket) > 63` and DNS label characters (`a-z`, `0-9`, non-leading/trailing `-`, `.` without adjacent dots or IPv4 form), while `isReservedOrInvalidBucket` separately rejects `isMinioMetaBucket` (`.minio.sys`) and `isMinioReservedBucket` (`minioReservedBucket`, commented as `'minio'`, with no `aistor` entry); `IsValidObjectName` rejects `len(object) == 0` and trailing `/` (a helper; `metacache-walk.go` lists directory objects ending in `/`) and calls `IsValidObjectPrefix`, which rejects bad path components (`.`, `..`), invalid UTF-8 (`!utf8.ValidString`), `//` and NUL (`0x00`); `checkObjectNameForLengthAndSlash` rejects `len(object) > 1024`, returns `ObjectNamePrefixAsSlash` when `HasPrefix(object, SlashSeparator)`, and on Windows (`runtime.GOOS == globalWindowsOSName`) rejects characters in `\:*?"|<>` (the 255-byte per-segment limit rests on `thresholds` and `minio-limits.md`).
- `https://raw.githubusercontent.com/minio/minio/master/cmd/bucket-listobjects-handlers.go` (`2026-12-09`, source read): `ListObjectsV2Handler` extracts `prefix, token, startAfter, delimiter, fetchOwner, maxKeys, encodingType`, validates via `validateListObjectsArgs`, and delegates to `objectAPI.ListObjectsV2`.
- `https://raw.githubusercontent.com/minio/minio/master/cmd/metacache-walk.go` (`2026-12-09`, source read): `xlStorage.WalkDir` lists each `/` directory via `s.ListDir`, restores directory-object names ending in `globalDirSuffixWithSlash` to a trailing `/` (`strings.TrimSuffix(entry, globalDirSuffixWithSlash) + slashSeparator`), sorts child names with `sort.Strings(entries)` (Go UTF-8 byte order), reads `<entry>/xl.meta`, and notes `"It is totally possible that xl.meta was overwritten while being concurrently listed at the same time in such scenarios the 'xl.meta' might get truncated"`, ignoring `io.EOF` / `errFileNotFound`.
- `https://raw.githubusercontent.com/minio/minio/master/cmd/xl-storage.go` (`2026-12-09`, source read): `xlStorageFormatFile = "xl.meta"`; `MakeVol` creates the bucket directory (`errVolumeExists` if present); `DeleteVol` calls `Remove(volumeDir)` when `!forceDelete`, mapping `isSysErrNotEmpty(err)` to `errVolumeNotEmpty`.

#### 4. SeaweedFS (17 URLs, read `2026-12-09` and `s3.go` read `2026-12-10`)

- `https://github.com/seaweedfs/seaweedfs/wiki/Amazon-S3-API` (`2026-12-09`): `"Each bucket is stored in one collection, and mapped to folder /buckets/<bucket_name> by default. A bucket can be deleted efficiently by deleting the whole collection."`; compatibility table rows `Same path for both a file and a folder | No` (AWS `Yes`), `Allows more than "/" as a delimiter | No` (AWS `Yes`), and `Object Versioning | Yes`.
- `https://github.com/seaweedfs/seaweedfs/wiki/Optimization-for-Many-Small-Buckets` (`2026-12-09`): list items `Volume size limit: 30 GB (-volumeSizeLimitMB=30000)` and `Volume growth count: 7 volumes pre-created per collection (for 000 replication)`; `"So each new bucket triggers creation of up to 7 volumes of 30 GB each."`; `"When -volumePreallocate=true, each volume reserves its full volumeSizeLimitMB on disk immediately. For many small buckets, keep it at the default (false)"`; `"If your application allows it, consolidating objects into fewer buckets (using key prefixes like tenant1/, tenant2/ for logical separation) is more efficient than thousands of separate buckets."`
- `https://github.com/seaweedfs/seaweedfs/wiki/Directories-and-Files` (`2026-12-09`): `"For one file retrieval, the (file_parent_directory, fileName)=>meta data lookup will be O(logN) for LSM tree or Btree implementations, where N is number of existing entries, or O(1) for Redis. For file listing under a particular directory, the listing is just a simple scan for LSM tree or Btree, or O(1) for Redis. For adding one file, the parent directories will be recursively created if not exists."`; `"For directory renaming, it will be O(N) operations, with N as the number of files and folders underneath the to-be-renamed directory. ... But still there are no change for the actual file content on volume servers."`
- `https://github.com/seaweedfs/seaweedfs/wiki/Filer-Stores` (`2026-12-09`): table rows comparing Filer metadata backends (`leveldb2`: `O(logN)` lookup, `"Similar to leveldb, part of the lookup key is 128bit MD5 instead of the long full file path"`; `Cassandra`: `O(logN)`; `Redis2`: `O(1)`, `"one directory's children are stored in one key~value entry"`; `Redis3`: `O(1)`, `"one directory's children are spread into multiple key~value entries"`).
- `https://github.com/seaweedfs/seaweedfs/wiki/Super-Large-Directories` (`2026-12-09`): `"If one super large directory has way too many files or sub folders, the file listing itself can be a challenge."`; for Cassandra (`PRIMARY KEY (directory, name)`), `"all the child entries are physically located in one Cassandra node"` (and one sorted set in Redis2, whereas Redis3 spreads children across multiple entries per `Filer-Stores`); configuring `superLargeDirectories` makes Cassandra use `"<full_path> as the partitioning key"` while for Redis `"SeaweedFS skips this operation, so the list of child entries are not stored"`, with downside `"The directory listing for this folder is not supported."`
- `https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/command/s3.go` (`2026-12-10`, source read; also fetched during `2026-12-09` Round 1 triage): comment `"Flags are registered in multiple commands: s3.go (standalone), server.go, filer.go, and mini.go."`; `s3StandaloneOptions.allowDeleteBucketNotEmpty = cmdS3.Flag.Bool("allowDeleteBucketNotEmpty", false, "allow recursive deleting all entries along with bucket")` and `s3StandaloneOptions.autoCreateBucket = cmdS3.Flag.Bool("autoCreateBucket", true, "create the bucket on upload if it does not exist, for admin identities only")`.
- `https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/s3api/s3_constants/buckets.go` (`2026-12-09`, source read): `DefaultBucketsPath = "/buckets"`.
- `https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/s3api/s3bucket/s3api_bucket.go` (`2026-12-09`, source read): `const reservedBucketName = "filemeta"`; `VerifyS3BucketName` enforces `len(name) < 3 || len(name) > 63`, rejects `reservedBucketName`, enforces `unicode.IsLower` / `unicode.IsNumber` characters, `.` or `-` (starting and ending with a letter or number, with a byte-length bound), and rejects `".."` adjacent dots, IP address form, `"xn--"` prefix and `"-s3alias"` suffix.
- `https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/s3api/s3api_bucket_handlers.go` (`2026-12-09`, source read): `PutBucketHandler` calls `VerifyS3BucketName` and creates `/buckets/<bucket>` exclusively; `autoCreateBucket` verifies `AutoCreateBucket` and `s3a.userCanAdminBucket(r, bucket)` before creating the missing bucket; `DeleteBucketHandler` checks `s3a.bucketHasUserObjects(bucket)` when `!s3a.option.AllowDeleteBucketNotEmpty`, returning `s3err.ErrBucketNotEmpty` if non-empty, then deletes `/buckets/<bucket>` and its collection (a shared collection is kept).
- `https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/s3api/s3api_server.go` (`2026-12-09`, source read): `const objectPath = "/{object:(?s).+}"`; `S3ApiServerOption` declares `AllowDeleteBucketNotEmpty bool` and `AutoCreateBucket bool // create the bucket on upload if it does not exist`; `registerRouter` registers virtual-host `{bucket:.+}.<domain>` (and domain path-style) routes when `DomainName` is set and always registers the fallback `apiRouter.PathPrefix("/{bucket}")` router with `objectPath`.
- `https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/s3api/s3_constants/header.go` (`2026-12-09`, source read): `MaxS3ObjectKeyLength = 1024`; `NormalizeObjectKey` converts `\` to `/` unless `allowBackslashInObjectKey` is enabled and strips one leading `/`; `IsValidObjectKey` rejects keys containing `.` or `..` path segments or NUL bytes (`\x00`).
- `https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/s3api/s3api_object_handlers_put.go` (`2026-12-09`, source read): `PutObjectHandler` checks `len(object) > s3_constants.MaxS3ObjectKeyLength` -> `s3err.ErrKeyTooLongError`, calls `handleAutoCreateBucket` on `ErrNoSuchBucket` when `AutoCreateBucket` is enabled (the default in `weed s3`, per `weed/command/s3.go`) and the caller may administer the bucket, and maps `filer_pb.ErrEntryNameTooLong` -> `s3err.ErrKeyTooLongError`, `filer_pb.ErrParentIsFile` / `ErrExistingIsFile` -> `s3err.ErrExistingObjectIsFile`, and `filer_pb.ErrExistingIsDirectory` -> `s3err.ErrExistingObjectIsDirectory`; a create that meets `ErrExistingIsDirectory` for a non-reserved name (outside table-bucket volume-verify keys) is first retried with `entry.MarkPrefixObject()` (`"stored on the directory they live under rather than refused"`).
- `https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/s3api/s3api_object_handlers_list.go` (`2026-12-09`, source read): `ListObjectsV2Handler` implements `prefix`, `continuation-token`, `start-after`, `delimiter`, `max-keys` and `encoding-type`, returning `ListBucketResultV2` in UTF-8 path order with `CommonPrefixes` sorted by `compareWithDelimiter` (delimiter ranked lowest) (and includes code paths for arbitrary `delimiter` strings despite the wiki table's `"No"`).
- `https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/s3api/s3api_object_handlers_list_recursive.go` (`2026-12-09`, source read): `listRecursiveFromStore` answers delimiter-less listings from one path range via `client.ListEntriesRecursive` (`recursiveListWindow = 1024`), falling back to directory-by-directory traversal when `Unimplemented` or encountering `.versions`.
- `https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/filer/filer.go` (`2026-12-09`, source read): `CreateEntry` checks `entry.FullPath.IsLongerFileName(maxFilenameLength)` (`filer_pb.ErrEntryNameTooLong`) and `entry.FullPath.HasDotSegment()` (NUL is rejected by `IsValidObjectKey` in `s3_constants/header.go`), writes synchronously to `f.Store.InsertEntry` / `UpdateEntry`, and after inserting a new entry calls `f.ensureParentDirectoryEntry` unless `skipCreateParentDir` (looking up and inserting missing parent directory entries recursively, and when an ancestor path is an existing file, promoting it: `"Promote the existing file to a directory, preserving its content/chunks so the original object data remains accessible"`); `EmptyFolderCleaner` runs asynchronously on deletes.
- `https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/filer/filer_list_recursive.go` (`2026-12-09`, source read): `"StreamListRecursiveEntries lists up to limit entries below p in path order with the store's RecursiveLister"`.
- `https://raw.githubusercontent.com/seaweedfs/seaweedfs/master/weed/filer/leveldb2/leveldb2_store.go` (`2026-12-09`, source read): `genKey` prefixes the file name with `hashToBytes(dir, ...)` (an MD5 of the directory path via `weed_util.NewMd5()`), so single-directory entries share one 16-byte prefix in LevelDB regardless of `/` path depth (and `leveldb2` does not implement `RecursiveLister`, so delimiter-less listings walk directories).

#### 5. Garage (8 URLs, read `2026-12-09`)

- `https://garagehq.deuxfleurs.fr/documentation/reference-manual/features/` (`2026-12-09`): `"Garage does not use RAFT or another consensus algorithm internally to order incoming requests"`; `"In Garage, a bucket may have several names, known as aliases. Aliases can easily be added and removed on demand: this allows to easily rename buckets if needed without having to copy all of their content"`; `"Garage also supports bucket aliases which are local to a single user: this allows different users to have different buckets with the same name, thus avoiding naming collisions."`
- `https://garagehq.deuxfleurs.fr/documentation/reference-manual/s3-compatibility/` (`2026-12-09`): High-level features table rows (`Garage` column): `URL path-style (eg. host.tld/bucket/key) | ✅ Implemented`, `URL vhost-style URL (eg. bucket.host.tld/key) | ✅ Implemented`, `Bucket versioning | ❌ Missing`; Core endpoints table rows (`Garage` column): `CreateBucket`, `DeleteBucket`, `GetObject`, `ListObjectsV2` and `PutObject` `✅ Implemented`; `ListObjects` `✅ Implemented (see details below)` (`"there isn't a very good specification of what encoding-type=url covers so there might be some encoding bugs"`).
- `https://garagehq.deuxfleurs.fr/documentation/reference-manual/configuration/` (`2026-12-09`): `consistency_mode`: `"consistent: The default setting. ... The read and write quorum will be determined so that read-after-write consistency is guaranteed."`; `db_engine`: table row `LMDB (since v0.8.0, default since v0.9.0) | "lmdb"`, `"Keys in LMDB are limited to 511 bytes. This limit translates to limits on object keys in S3 and sort keys in K2V that are limited to 479 bytes."`, `"Sqlite: Garage supports Sqlite as an alternative storage backend for metadata, which does not have the issues listed above for LMDB."`, `"Support for Fjall is experimental at this point"`; `allow_punycode`: `"Allow creating buckets with names containing punycode. ... Default to false."`; `[s3_api]` `root_domain`: `"The optional suffix to access bucket using vhost-style in addition to path-style request. Note path-style requests are always enabled, whether or not vhost-style is configured."`
- `https://garagehq.deuxfleurs.fr/documentation/reference-manual/known-issues/` (`2026-12-09`): section heading `"Metadata performance issues with many objects"` with linked issue titles `"#851 - Performances collapse with 10 millions pictures in a bucket"` and `"#1222 - Cluster Setup Write Performance Degraded After Writing 10 Million Object (200-300Kb per object)"`; section heading `"CreateBucket race condition"` with `"Also due to the lack of a consensus algorithm, there is no mutual exclusion between concurrent CreateBucket requests using the same bucket name."`; section heading `"Buckets are not sharded"` with `"For each bucket, the first metadata layer that contains an index of all objects is not sharded. This index, which includes the names and all metadata (size, headers, ...) for each object, is stored on $replication_factor nodes."`, `"Currently, we have no report of this being an issue in practice."`, and mitigation `"This can be solved by dividing your dataset among many buckets, using a client-side sharding strategy that you will have to design. Use at least as many buckets as you have nodes on your cluster."`
- `https://garagehq.deuxfleurs.fr/documentation/quick-start/` (`2026-12-09`): shell examples `export GARAGE_DEFAULT_BUCKET="default-bucket"` and `garage server --single-node --default-bucket`, and flag explanation `"the --default-bucket flag instructs Garage to create a default access key and a default bucket using the environment variables we defined above (it implies --default-access-key)."`
- `https://garagehq.deuxfleurs.fr/documentation/design/goals/` (`2026-12-09`): under Non-goals: `"POSIX/Filesystem compatibility: we do not aim at being POSIX compatible or to emulate any kind of filesystem. Indeed, in a distributed environment, such synchronizations are translated in network messages that impose severe constraints on the deployment."`
- `https://garagehq.deuxfleurs.fr/documentation/design/internals/` (`2026-12-09`): names Garage's internal data model foundations (`"The Dynamo ring"`, `"CRDTs"`, `"Consistency model of Garage tables"`).
- `https://garagehq.deuxfleurs.fr/api/garage-admin-v2.json` (`2026-12-09`): OpenAPI specification for Admin API v2: `POST /v2/CreateBucket`, `POST /v2/AddBucketAlias` (`"This can be either a global or a local alias, depending on which fields are specified."`), and `POST /v2/DeleteBucket` (`"Deletes a storage bucket. A bucket cannot be deleted if it is not empty."`, returning HTTP `400` if not empty).

### What could not be verified (step 4)

- **MinIO:**
  - *Post-`PUT` `ListObjectsV2` visibility statement in prose:* `https://docs.min.io/aistor/operations/core-concepts/erasure-coding/` and `https://docs.min.io/aistor/reference/aistor-server/thresholds/` state MinIO's synchronous write-quorum rules (`K` or `K+1`), and `cmd/metacache-walk.go` notes that an `xl.meta` concurrently overwritten during `WalkDir` can return `EOF` and be skipped, while an explicit prose statement in MinIO's docs specifically naming `ListObjectsV2` immediately after `PutObject` was not found on the pages read (`objects-and-versioning`, `thresholds`, `erasure-coding`, `minio-limits.md`).
  - *Any maximum `/` directory depth narrower than the total key length and 255-byte segment limit:* neither `thresholds`, `minio-limits.md`, `extended-name-mode`, nor `IsValidObjectName` in `cmd/object-api-utils.go` states a separate cap on the count of `/` segments beyond total UTF-8 byte length (`1,024` safe / `4,096` extended) and OS/XFS path handling.
- **SeaweedFS:**
  - *Multi-filer post-`PUT` `ListObjectsV2` consistency in prose:* `Filer.CreateEntry` (`weed/filer/filer.go`) writes synchronously to `f.Store.InsertEntry` / `UpdateEntry` on a single Filer, while no prose guarantee on `ListObjectsV2` visibility immediately after `PutObject` across multi-filer deployments was found on the SeaweedFS wiki pages read (`Amazon-S3-API`, `Directories-and-Files`, `Filer-Stores`).
  - *Wiki-versus-source disagreements at runtime (`ListObjectsV2` non-`/` delimiters and same-path file/folder coexistence):* `https://github.com/seaweedfs/seaweedfs/wiki/Amazon-S3-API` states `"Allows more than \"/\" as a delimiter | No"` and `"Same path for both a file and a folder | No"`, whereas `weed/s3api/s3api_object_handlers_list.go` contains code paths accepting arbitrary `delimiter` strings and `weed/s3api/s3api_object_handlers_put.go` (`MarkPrefixObject`) plus `weed/filer/filer.go` (`ensureParentDirectoryEntry` file-to-directory promotion) let ordinary keys coexist with longer keys beneath them; because nothing from an object store is installed or run under this ticket, runtime behaviour was not tested and both the wiki table and current source are reported.
- **Garage:**
  - *Source-only S3 implementation details:* `https://git.deuxfleurs.fr/api/v1/repos/Deuxfleurs/garage/contents/src` and web pages on `git.deuxfleurs.fr` returned an Anubis anti-bot proof-of-work challenge (`<title>Making sure you're not a bot!</title>`) to the executor's fetch on `2026-12-09`, which was neither solved nor bypassed via mirrors or caches. A reviewer's re-fetch of the same API URL the same day returned HTTP 200 JSON, so the source can be read; the items below stay not verified under this ticket. From `garagehq.deuxfleurs.fr` documentation (`features/`, `s3-compatibility/`, `configuration/`, `known-issues/`, `quick-start/`, `design/goals/`, `design/internals/`) and `garage-admin-v2.json` alone, the following remain **not verified**: (1) Garage's exact S3 bucket-name character and length rules beyond `allow_punycode = false`; (2) S3 `DeleteBucket` behaviour on a non-empty bucket and S3 writes to a missing bucket; (3) whether `/` in an S3 object key is encoded on the wire and whether Garage's S3 `PutObject` rejects an empty object key; (4) whether Garage restricts any UTF-8 characters in S3 object keys beyond LMDB's 479-byte key limit, or how a multi-segment key is stored internally; (5) exact S3 object-key length limits under `db_engine = "sqlite"` or `"fjall"` (the configuration manual states only that `sqlite` `"does not have the issues listed above for LMDB"`); (6) `ListObjectsV2` result ordering, `max-keys` cap, `delimiter` roll-up and `continuation-token` format; and (7) whether `consistency_mode = "consistent"`'s read-after-write quorum guarantee extends to `ListObjectsV2` immediately after `PutObject`.

### The section, and its adversarial review (step 5)

Added `## Evidence for how a pocket is referenced` to `docs/explanation/prior-art.md` (with subheadings `### How this queue refers to a pocket, a record and a lease today`, `### Reading 1a across the five object stores: container and key addressing`, `### A pocket key as a folder path across the five object stores: key rules, prefixes and multi-part / performance`, and `### Upsides and downsides of the confirmed readings`), reconciled the introduction's dates (`2026-11-12`, `2026-12-05` and `2026-12-09`), updated `## How to read the evidence` and `## What this page does not establish` (including `"Unverified points in the pocket-reference reading (2026-12-09)"`), and added `docs/decisions/0023-pocket-order.md`, `docs/decisions/0025-caller-contract.md`, `docs/decisions/0027-no-joining.md` and `docs/reference/testing.md` under `## Related pages`.

#### Round 1 (`2026-12-09`, over `1fe682d...a7a1941`)

- **Harness, model and triage:** Codex `gpt-6.2-sol` in place of the `gpt-6-astra` that `CONVENTIONS.md` §14 printed at the time (`T37` has since changed §14 to `gpt-6.2-sol`), by the maintainer's instruction (`"harness and model: Codex gpt-6.2-sol in place of the gpt-6-astra that CONVENTIONS section 14 prints, by the maintainer's instruction; triage by Claude subagents"`), running fresh-context conformance (`ai_tmp/review/T53-1/findings-conformance.md`) and breakage (`ai_tmp/review/T53-1/findings-breakage.md`) lenses; triaged on `2026-12-09` by three fresh Claude subagents in `ai_tmp/review/T53-1/verdicts.md`.
- **Network reachability and reader grades:** The breakage reviewer reached the network and re-fetched all cited URLs (all returning HTTP 200). Because every object-store row was revised in Round 1, all five store rows keep the `one reader` grade (with `source read` marked on MinIO and SeaweedFS source citations) entering Round 2.
- **Findings, verdicts and applied changes:**
  - `C1` (`PARTLY VALID`, low): moved the key-opacity/bounds upside and new-key-bound downside from Reading 1a into the folder-path reading's lists with `(optional)` in each lead.
  - `C2` (`VALID`, low): replaced `"removes an acked record when its lease ends"` in `docs/explanation/prior-art.md` with `"consumes an acked version when its lease ends (a newer version deferred behind it is then queued)"`.
  - `C3` (`PARTLY VALID`, low): specified `PullClaimsFrontPocket`, `PullWithinLease` and `PullFindsNoPocket` in the pull table row, and distinguished pull's handed-out `record_key` list, the lease view's full held set, and `no_pocket` / `204`.
  - `C4` (`VALID`, low): corrected the empty-`record_key` `matchit` explanation in `docs/explanation/prior-art.md` and this hand-back (the path matches `/records/` in full and runs out with no route value before `{record_key}`).
  - `C5` (`PARTLY VALID`, low): clarified in `docs/explanation/prior-art.md` that `/ack` and `/nack` succeed while the whole serialized body (`consumer_id` and `record_key` included) stays within `--max-body-bytes`.
  - `C6` (`PARTLY VALID`, low): clarified in `docs/explanation/prior-art.md` that `docs/decisions/0025-caller-contract.md`'s ruled answers are left as they are and not yet landed (`T50` to `T52`).
  - `C7` (`PARTLY VALID`, low): qualified the new-key-bound refusal downside in `docs/explanation/prior-art.md` (`RankOutOfRange` suggests a named refusal if specified in the module, whereas a wire-only length check falls on the transport's side as `400 bad_request`, and decision 0025 does not rule on keys).
  - `C8` (`PARTLY VALID`, low): named Garage's CLI, Admin API and `--default-bucket` creation paths, SeaweedFS's opt-in/default `AutoCreateBucket`, and GCS's live/noncurrent deletion rule in Reading 1a's lifecycle upside.
  - `C9` (`VALID`, medium): corrected the MinIO and SeaweedFS parent/child key collision descriptions in `docs/explanation/prior-art.md` and this hand-back (with `B1` and `B2`).
  - `C10` (`VALID`, medium): narrowed the raw-`/` `PUT` route comparison in `docs/explanation/prior-art.md` to Amazon S3 (`PUT /{Key+}`), MinIO (`/{object:.+}`) and SeaweedFS (`/{object:(?s).+}`), noted Garage's `host.tld/bucket/key` leaves `/` encoding unverified and GCS advises (`"should"`) encoding `/` across both APIs, and added Garage's raw-`/` question to unverified points.
  - `C11` (`VALID`, low): added scanning a prefix's contiguous `by_key` range for its smallest `Pocket.position` alongside a per-prefix index or scanning `order` in the folder-path reading's third downside.
  - `C12` (`INVALID`): skipped (the sentence names the whole `my-bucket/2026/invoices` string as `pocket_key`, matching `"1a: pocket = bucket"`).
  - `C13` (`VALID`, medium): updated `docs/explanation/prior-art.md` `"How to read the evidence"`, the today-table lead-in, and `"Nothing from another system was installed or run"` so local `pachinko` probe facts carry no external reader grade and do not contradict `"Nothing was run"`.
  - `C14` (`VALID`, low): corrected step 2's Reading 5 note to record that `double/` answers nothing (`None`) on `Queue.publish` while raising `EqualRankRefused` on an equal rank (`double/pachinko_double/refusals.py`, S017).
  - `C15` (`VALID`, low): corrected step 3's `crates/pachinko/src/http.rs` citations to `post(batch::publish_batch)`, `impl From<PathRejection> for Refusal`, and `BoundedJson` / `Refusal::from_json` under `DefaultBodyLimit::max(limits.body_bytes)`.
  - `C16` (`PARTLY VALID`, low): documented `<'x'*N>` elision and omitted headers before the probe transcript and added `(server started with --max-payload-bytes 16 --max-body-bytes 200)` to probe `3e`.
  - `C17` (`VALID`, low): ran uncommitted `ai_tmp/probe_double.py` against `double/pachinko_double/` and quoted its calls and output headed by `a7a1941` with uncommitted changes.
  - `C18` (`VALID`, low): reran `just check-docs` and headed the quoted output with its commit (`a7a1941` with uncommitted changes; with `B21`).
  - `B1` (`VALID`, high): replaced `"cannot collide"` / `"forbids"` for MinIO safe-mode parent/child key collisions in `docs/explanation/prior-art.md` and this hand-back with the documented behaviour (unsupported; `GET`/`HEAD` still read both objects while `LIST` at the collision returns empty, and neither source says the second `PUT` is refused).
  - `B2` (`VALID`, high): replaced SeaweedFS's unconditional `"cannot share the same path"` claim in `docs/explanation/prior-art.md` and updated this hand-back and unverified points to report both `putToFiler`'s `MarkPrefixObject` retry and `Filer.ensureParentDirectoryEntry`'s file-to-directory promotion alongside the `Amazon-S3-API` wiki table's `"No"` and the reserved-directory / table-bucket exclusions.
  - `B3` (`VALID`, medium): qualified the five-store bucket deletion and missing-bucket summaries in `docs/explanation/prior-art.md` (GCS ignores soft-deleted objects and incomplete uploads; SeaweedFS `AllowDeleteBucketNotEmpty` is configurable; Garage documents non-empty deletion refusal on its Admin API while S3 `DeleteBucket` emptiness and missing-bucket S3 writes are added to unverified points).
  - `B3-extra` (`VALID`, medium): recorded that SeaweedFS `autoCreateBucket` defaults to `true` for admin identities (`weed/command/s3.go`), updated `docs/explanation/prior-art.md` (`Reading 1a` intro, SeaweedFS row, and lifecycle upside) and this hand-back, and added `weed/command/s3.go` to the cited URLs (`62` total).
  - `B4` (`PARTLY VALID`, low): clarified in `docs/explanation/prior-art.md` that GCS JSON uploads post to `POST /upload/storage/v1/b/BUCKET/o` (ending at `/o`), added AWS's dotted-bucket HTTPS wildcard-certificate caveat and GCS's domain-named-bucket virtual-host caveat, and softened GCS `/` encoding to advisory (`"should"`).
  - `B5` (`PARTLY VALID`, low): qualified the folder-path table introduction in `docs/explanation/prior-art.md` so Garage's unsharded per-bucket object index is not claimed to be sorted.
  - `B6` (`VALID`, medium): distinguished MinIO Community safe-mode checks (`object-api-utils.go`, with `\:*?"|<>` restricted only on Windows), AIStor OS/filesystem guidance (`thresholds`), and AIStor extended-name-mode slash encodings in `docs/explanation/prior-art.md`, and changed `WalkDir`'s `<entry>/xl.meta` read from `"across drives"` to `"on each drive"`.
  - `B7` (`VALID`, medium): removed the unsourced `"UTF-8"` comparator attribution from GCS `Objects: list` in `docs/explanation/prior-art.md` and this hand-back (`"lexicographically by name"`, comparator for non-ASCII names not stated).
  - `B8` (`PARTLY VALID`, low): qualified SeaweedFS's default per-collection volume growth in `docs/explanation/prior-art.md` and this hand-back (`up to 7 volumes` with a `30 GB` size limit each for `000` replication, not preallocated on disk by default).
  - `B9` (`PARTLY VALID`, low): distinguished `Redis2` (one entry per directory) from `Redis3` (children spread across multiple entries) in `docs/explanation/prior-art.md` and this hand-back.
  - `B10` (`VALID`, medium): qualified SeaweedFS's key contract in the moved key-bounds upside in `docs/explanation/prior-art.md` (non-empty route and 1,024-byte cap, with no explicit UTF-8 check on `PUT` found in source).
  - `B11` (`VALID`, medium): restricted the `"not having LMDB's issues"` statement in `docs/explanation/prior-art.md` to `sqlite` (leaving `fjall`'s key limit unstated) and described the 10-million-object figure as two linked issue reports (`#851`, `#1222`) rather than a documented threshold.
  - `B12` (`VALID`, low): changed `git.deuxfleurs.fr` wording in `docs/explanation/prior-art.md` and this hand-back from present-tense `"is behind"` / `"presents"` to the historical `2026-12-09` executor fetch challenge and noted that the reviewer's same-day re-fetch of the API URL returned HTTP 200 JSON while the items stay unverified under this ticket.
  - `B13` (`PARTLY VALID`, low): separated AWS S3 `"Characters that might require special handling"` (`0x00–0x1F`, `0x7F`, `& $ @ = ; / : + , ?` and space) from `"Characters to avoid"` in `docs/explanation/prior-art.md` and this hand-back, and replaced the `ListObjectsV2` `CommonPrefixes` quote with the verbatim sentence.
  - `B14` (`VALID`, low): replaced paraphrased GCS quotes at `objects`, `objects/list`, `folders-overview`, `hns-overview`, `hns-buckets-best-practices` and `request-rate` with verbatim substrings and labelled `json_api/v1` and `consistency` extracts as table rows and bulleted lists.
  - `B15` (`VALID`, medium): replaced paraphrased MinIO quotes and imprecise code identifiers in this hand-back with verbatim text (`objects-and-versioning`, `thresholds` `"63 bytes"`, `erasure-coding`) and exact Go symbols (`Subrouter()` + `.Path("/{object:.+}")`, `objectAPI.MakeBucket`, `objectAPI.DeleteBucket`, and the split across `IsValidObjectName`, `IsValidObjectPrefix` and `checkObjectNameForLengthAndSlash`).
  - `B16` (`VALID`, medium): replaced paraphrased SeaweedFS quotes and imprecise code summaries in this hand-back with verbatim wiki text, attributed `reservedBucketName = "filemeta"` to `s3api_bucket.go`, and updated `filer.go`, `StreamListRecursiveEntries` (`filer_list_recursive.go`) and `hashToBytes` (`leveldb2_store.go`).
  - `B17` (`PARTLY VALID`, low): restored `(200-300Kb per object)` and labelled headings/issue titles on `known-issues/`, labelled `s3-compatibility/` cells as table rows, split the `quick-start/` command from its flag quote, and replaced the `design/goals/` ending with verbatim `"that impose severe constraints on the deployment."`
  - `B18` (`INVALID`): skipped (`docs/reference/documentation-contract.md` and T53's Risks already state that `just check` skips `https://` targets and assign content verification to step 5's review and link resolution to step 6).
  - `B19` (`INVALID`): skipped (the Verification block is pre-existing ticket text outside this diff and prints each command's exit status per `CONVENTIONS.md` §11).
  - `B20` (`PARTLY VALID`, low): added `crates/pachinko/src/http/leases.rs`, `crates/pachinko/src/http.rs` and `crates/pachinko/src/http/lease_read.rs` source-read citations to step 3 and labelled live-probed versus source-read items in `docs/explanation/prior-art.md` rows 2 and 3.
  - `B21` (`VALID`, low): headed the rerun `just check-docs` transcript below with its commit (`a7a1941` with uncommitted changes; with `C18`).

`just check-docs` at `a7a1941` with uncommitted changes (`2026-12-10`, `exit 0`):

```text
prek run --all-files markdownlint-cli2 typos lychee
markdownlint.............................................................Passed
typos....................................................................Passed
lychee...................................................................Passed
bg-validate-docs
Validated 57 pages and 58 canonical topics.
```

Because `B1` and `B2` were valid and high severity, Round 2 of step 5's `CONVENTIONS.md` §14 adversarial review (`REVIEW 5`) was run by the manager over the fix diff `a7a1941..3133289`.

#### Round 2 (`2026-12-10`, over fix diff `a7a1941..3133289`)

- **Harness, model and triage:** Codex `gpt-6.2-sol` in place of the `gpt-6-astra` that `CONVENTIONS.md` §14 printed at the time (`T37` has since changed §14 to `gpt-6.2-sol`), by the maintainer's instruction, reviewing fix diff `a7a1941..3133289` across fresh-context conformance (`ai_tmp/review/T53-1/findings-conformance-2.md`) and breakage (`ai_tmp/review/T53-1/findings-breakage-2.md`) lenses (`0` High findings; Round 1 High findings `B1` and `B2` confirmed resolved); triaged on `2026-12-10` by two fresh Claude subagents in `ai_tmp/review/T53-1/verdicts-2.md` (`18 VALID`, `4 PARTLY VALID`, `0 INVALID`).
- **Network reachability and reader grades:** The breakage reviewer reached the network and re-fetched all cited URLs on `2026-12-10` (all returning HTTP 200). Because every object-store entry or its associated section prose had qualifications applied across Rounds 1 and 2 and `CONVENTIONS.md` §14 caps each checkpoint at two rounds, all five object-store rows keep the `one reader` grade (with `source read` marked on MinIO and SeaweedFS source citations).
- **Findings, verdicts and applied changes (all 22 applied in place; 0 deferred to Open points):**
  - `C1` (`PARTLY VALID`, low): split Garage out of the `"creates a bucket only by an explicit act"` list in Reading 1a's lifecycle upside in `docs/explanation/prior-art.md` so it matches the unverified missing-bucket S3 write note (with `B22`).
  - `C2` (`VALID`, low): separated Google Cloud Storage's `"lexicographically by name"` order (comparator for non-ASCII names not stated) from UTF-8 byte order in `docs/explanation/prior-art.md` and step 4's Reading 2 summary (with `B26`).
  - `C3` (`VALID`, low): restricted the hypothetical `by_key` range scan in `docs/explanation/prior-art.md`'s folder-path fourth downside to queued pockets (`a leased pocket keeps its position`).
  - `C4` (`VALID`, low): recorded in step 2's library and Reading 4 notes that the public `records::PocketRecords` seam passes queue-assigned record `Position` values to `insert_queued` and exposes `RecordView.position` on `lookup`, while neither the HTTP service nor `Queue`'s methods and outcomes expose key order or positions.
  - `C5` (`VALID`, low): qualified `docs/explanation/prior-art.md` `"How to read the evidence"` for repository-own facts, added the `2026-12-10` `double/` run to the today-table lead-in and `"Nothing from another system was installed or run"`, and noted `weed/command/s3.go`'s `2026-12-10` read date there (with `B35`).
  - `C6` (`VALID`, low): clarified step 3's `<'x'*N>` probe elision note so `PUT` request targets (`3a`, `3b` and `3d`) send raw characters while `POST /records` bodies (`3c` and `3e`) send a JSON-quoted string literal (with `B34`).
  - `C7` (`PARTLY VALID`, low): aligned step 3's folder-path `*Runs into:*` refusal wording with `docs/explanation/prior-art.md` (`RankOutOfRange` precedent in decision 0025 for a specification-stated bound under `T52` / `T48`, versus a transport-side wire length check; 0025 does not rule on keys).
  - `C8` (`VALID`, low): narrowed SeaweedFS's `autoCreateBucket` default citation in `docs/explanation/prior-art.md` and step 4 to `weed s3` per `weed/command/s3.go` while quoting `s3.go`'s comment that `server.go`, `filer.go` and `mini.go` also register the flag (whose defaults were not read; with `B23`).
  - `B22` (`PARTLY VALID`, low): stopped counting Garage among stores proven to create buckets only explicitly in Reading 1a's lifecycle upside in `docs/explanation/prior-art.md` (with `C1`).
  - `B23` (`VALID`, low): scoped the cited `autoCreateBucket = true` flag default in `docs/explanation/prior-art.md` and step 4 to `weed s3` (`weed/command/s3.go`), noting the three unread command files `s3.go` lists (with `C8`).
  - `B24` (`VALID`, medium): corrected SeaweedFS `VerifyS3BucketName` in `docs/explanation/prior-art.md` (Reading 1a table row and bucket-naming downside) and step 4 (`s3api_bucket.go`) from ASCII `a-z`/`0-9` character count to a 3–63 byte-length bound over `unicode.IsLower` / `unicode.IsNumber` characters, `.` and `-`, starting and ending with a letter or number.
  - `B25` (`VALID`, low): noted in `docs/explanation/prior-art.md` (SeaweedFS folder-path row) and step 4 (`s3api_object_handlers_list.go`) that `ListObjectsV2` re-sorts `CommonPrefixes` with `compareWithDelimiter`, ranking a single-character delimiter below every other byte (`foo/` before `foo+1/`).
  - `B26` (`VALID`, low): removed the apposition equating Google Cloud Storage's `"lexicographically by name"` listing order with UTF-8 byte order in `docs/explanation/prior-art.md` (with `C2`).
  - `B27` (`VALID`, medium): clarified in `docs/explanation/prior-art.md` (MinIO folder-path row, columns 1 and 3) and step 4 (`object-api-utils.go`, `metacache-walk.go` and Reading 2 summary) that `IsValidObjectName` rejects trailing `/` as a helper while `WalkDir` restores and lists directory objects ending in `/` from `globalDirSuffixWithSlash`, and scoped POSIX directory mapping on disk to default safe mode.
  - `B28` (`VALID`, medium): distinguished Cassandra (`"<full_path> as the partitioning key"`) from Redis (`"SeaweedFS skips this operation, so the list of child entries are not stored"`) for SeaweedFS `superLargeDirectories` in `docs/explanation/prior-art.md` and step 4 (`Super-Large-Directories`).
  - `B29` (`VALID`, low): noted in `docs/explanation/prior-art.md` (SeaweedFS Reading 1a row) and step 4 (`s3api_bucket_handlers.go`) that `DeleteBucket` drops the bucket's collection unless that collection is shared with another bucket.
  - `B30` (`PARTLY VALID`, low): removed the unsourced `"Rather than mapping / levels to directories"` contrast in `docs/explanation/prior-art.md`'s Garage folder-path row and marked internal storage of multi-segment keys in Garage as not verified there, in `## What this page does not establish`, and in step 4.
  - `B31` (`VALID`, medium): separated Garage's `"Buckets are not sharded"` entry (quoting `"Currently, we have no report of this being an issue in practice"`) from `"Metadata performance issues with many objects"` (`#851` in one bucket; `#1222` giving no bucket count) in `docs/explanation/prior-art.md` and quoted the `"no report"` sentence in step 4 (`known-issues/`).
  - `B32` (`VALID`, low): restored `(.)` at the end of step 4's `VirtualHosting.html` quote, split step 4's `API_PutObject.html` `Key` parameter quotes and added `"PUT /Key+ HTTP/1.1"`, and changed `PUT /{Key+}` to `PUT /Key+` in `docs/explanation/prior-art.md`.
  - `B33` (`VALID`, low): updated step 4's `s3-compatibility/` extract to record `ListObjects` as `✅ Implemented (see details below)` with its `"encoding-type=url"` note.
  - `B34` (`VALID`, low): separated raw `PUT` path characters from JSON-quoted `POST /records` body strings in step 3's `<'x'*N>` elision note (with `C6`).
  - `B35` (`VALID`, low): added the `2026-12-09` `pachinko` and `2026-12-10` Python double run dates to `docs/explanation/prior-art.md` `"Nothing from another system was installed or run"` (with `C5`).

`just check-docs` at `3133289` with uncommitted changes (`2026-12-10`, `exit 0`):

```text
prek run --all-files markdownlint-cli2 typos lychee
markdownlint.............................................................Passed
typos....................................................................Passed
lychee...................................................................Passed
bg-validate-docs
Validated 57 pages and 58 canonical topics.
```

### The outward links (step 6)

- **Authorisation (`2026-12-10`):** Asked the maintainer whether the manager may run `just check-links-online` once, locally, after the Round 2 fixes, and quote its result. Maintainer answered on `2026-12-10` (`ai_tmp/stop-1-ruling.md`): `"Yes, run it (Recommended)"`.
- **Execution (`2026-12-10`):** Run by the manager at `b9c9dc3` with no uncommitted changes (`just check-links-online`, `exit 0`; `ai_tmp/links-online-b9c9dc3.log`):

```text
prek run --all-files --hook-stage manual lychee-online
Lychee online (manual)...................................................Passed
```

Full offline gate run by the manager at `b9c9dc3` with no uncommitted changes (`just check`, `2026-12-10`, `exit 0`; `ai_tmp/check-b9c9dc3.log`; superseded as the closing post-merge gate quote by step 9's Verification below):

```text
All checks passed and the worktree is unchanged.
```

### The ruling (step 7)

Stop 3 was put to the maintainer on `2026-12-10` in two rounds by the manager (and a third, Round 3, after step 9's hand-back) (Claude Code) via `AskUserQuestion`, after a visual artifact page (`https://claude.ai/artifact/Ds6UZDXWhVvEDYTeAL1N7A`), a Neon (`gemini-4-neon-high`) read of encoded intent, and the builder's briefing and questions (`ai_tmp/stop-3.md`). Between Round 1 and Round 2, the manager answered the maintainer's router and implementation questions and took one outside read from Codex `gpt-6.2-sol` (`ai_tmp/sol-stop3/advice.md`).

Verbatim ruling record from `ai_tmp/stop-3-ruling.md` (`2026-12-10`):

```text
# T53 Stop 3 (step 7): the maintainer's ruling, 2026-12-10

Put by the manager (Claude Code) with AskUserQuestion, after a page (https://claude.ai/artifact/Ds6UZDXWhVvEDYTeAL1N7A) and a Neon (gemini-4-neon-high) read of encoded intent; the builder's own questions and recommendations are in ai_tmp/stop-3.md. "(Recommended)" marks the suggestion in the question dialog.

## Round 1
- Q1, reading 1a (options A keep / B state what is true / C change what a caller sends or is answered / D defer; builder recommended A, Neon B, manager A). Answer, verbatim:
  "I would prefer C, I think C is closer to my intent. If we were to ignore the current implementation (which is going to be deleted and rewritten) and the overhead of changing the specs. Would that change the recommendation?  Or at least soften the objections to option c?  Also note that other than the user-facing API, once we get down into the implementation code, option C currently is no different than what we have today,  or at least, it doesn't need to be different (not yet). Will it cause any issues with the API framework we are using and its request router? "
- Q2, the folder path (same options; builder A, Neon B, manager B). Answer: the same text as Q1, verbatim.
- Q3, the six bounding rulings (one queue per deployment; decision 0023; the domain vocabulary; decision 0025's refusals; decision 0027's publish routes; no persistence, authentication or listing). Answer: "Keep all six (Recommended), Design: raw-path PUT route"
- Q4, a follow-up ticket. Answer: "T60 now, after T52 (Recommended)"

## The manager's answer to the maintainer's questions (in chat, 2026-12-10)
- Setting the implementation and the spec-change cost aside softens Neon's objections (S020, decision 0027's routes, "Keep things as simple as the goals allow"), which concern documents, not running code; what remains is sequencing: a key refusal must sit in T52's refusal order after T48's RankOutOfRange.
- Internally C need not differ from today: the pocket key stays one flat string in a flat map.
- The router: matchit 0.8.4, "Catch-all parameters are only allowed at the end of a route" (src/error.rs) and "They must always be at the **end** of the route" (src/lib.rs), so `PUT /pockets/{*path}/records/{key}` cannot be registered; workable shapes are one trailing catch-all name split at its last `/`, a catch-all with a marker segment parsed in the handler, or the record key in a query string. axum 0.8.9 percent-decodes path params after matching.
- Then one outside read: Codex gpt-6.2-sol, ai_tmp/sol-stop3/advice.md (it recommended `PUT /records/{*name}` split at the last `/`, refusing an encoded `%2F` inside a segment; JSON bodies keep the two keys; the 1,024-byte cap on the decoded full name; refuse empty segments, NUL, CR, LF and `.`/`..` segments; no normalisation; one new refusal `InvalidRecordName` between RankOutOfRange and EqualRank).

## Round 2
- Q1, option C as defined for both readings: "(1) Single publish becomes `PUT /records/{*name}`, e.g. `PUT /records/my-bucket/2026/invoices/receipt.pdf`, with the name split at its last `/` into pocket key and record key. (2) The spec states the key rules: a pocket key is one or more non-empty `/` segments; a record key is one non-empty segment; the whole name is at most 1,024 UTF-8 bytes; NUL, CR, LF, `.` and `..` segments and an encoded `%2F` are refused; nothing is normalised. (3) `POST /records` rows, pull answers, the lease view and ack/nack keep `pocket_key` and `record_key` as JSON fields. (4) Internally the pocket key stays one flat string; one queue and one pocket order." Answer: "Confirm as written (Recommended)"
- Q2, "C needs one new named refusal for a name outside the rules (Sol's name `InvalidRecordName`). It sits in the Publishing guarantee between T48's `RankOutOfRange` and `EqualRank`; on the wire, `400 bad_request` on a bad row of `POST /records`, checked before any row applies. That adds one entry to decision 0025's refusal list ... May T60 amend decision 0025 by adding this one refusal, with a decision record of its own?" Answer: "Yes, T60 adds it (Recommended)" (that option read: "Decision 0025's six refusals and their order otherwise stand. T60 writes a decision record, takes number 0030, and adds the seventh after T52 has landed the six.")

## Round 3 (after the hand-back, 2026-12-10)
- Q, put by the manager with AskUserQuestion: "Your Stop 3 confirmation said "ack/nack keep pocket_key and record_key as JSON fields", but the ack and nack bodies today carry only consumer_id and record_key (the lease supplies the pocket). T60 records this as "every JSON body keeps the fields it has now and gains no name field". Should that reading stand?" Options: "Keep current fields (Recommended)" (ack and nack stay consumer_id + record_key) / "Ack/nack gain pocket_key" (ack and nack bodies gain a pocket_key field). Answer, verbatim:
  "option 2, gain pocket_key. Because that's a more guaranteed/safer/more-durable way to uniquely reference the thing that is being ack/nack-ed that will be more robust to future evolution of the service."
```

Round 3 was asked after step 9's hand-back, when the manager's final report flagged the reading of Round 2 Q1's ack/nack clause as the one point to veto. It replaces that reading, which step 9's `C3` and `B8` entries record and keep as history. The manager applied Round 3 to this ticket and `T60`, and one Codex `gpt-6.2-sol` read of that diff (`ai_tmp/review-round3.md`, `2026-12-10`) found no surviving "record_key only" text and six issues (three medium: wording that closed options left to `T60`'s step 2; three low: conditional wording, two pre-existing attributions and this paragraph's round count). The manager applied all six.

Verbatim outside advice from Codex `gpt-6.2-sol` (`ai_tmp/sol-stop3/advice.md`, `2026-12-10`, read-only sandbox on this worktree; HEAD was `40dedf1`, derived from the files' 13:06 timestamps between `40dedf1` and `25cc9a5`, whether uncommitted changes were present not recorded; its line citations refer to that tree, where `docs/specs/pachinko.allium:516` is `rule PullClaimsFrontPocket`):

```text
1. **Use one trailing catch-all and split at the last `/`.** A one-segment record key makes that split unambiguous. I’d require literal `/` separators and percent-encode each segment once. Axum decodes after matching, so splitting its decoded capture would turn `/records/a/x%2Fy` into pocket `a/x`, record `y`. Reject encoded slashes where the raw path is still available. The catch-all requires a nonempty tail. `/records/receipt.pdf` reaches name validation, `PUT /records/` gets 404, and `PUT /records` gets 405 with the existing collection route. [matchit route rules](/Users/scutting/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/matchit-0.8.4/src/lib.rs:40), [Axum path dispatch](/Users/scutting/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/axum-0.8.9/src/routing/path_router.rs:388)

   - **Marker.** `/{*pocket}/records/{record}` fails route registration. A terminal catch-all can enforce `records` as the penultimate segment, at the cost of another segment and handler validation for missing or misplaced markers. Splitting at the first marker misparses pockets that contain `records`.
   - **Query.** `?record_key=…` works, but Axum routes by path alone. The extractor or handler must handle missing, empty, and duplicate values. Form decoding also turns `+` into a space unless escaped. The record address ends up in two places.

2. **Choose `PUT /records/{*name}`.** The target is a record, and `POST /records` already names its collection. Future `GET` and `DELETE` can share the item pattern. Reserve that subtree for record names. A static subroute can shadow a valid name even when its method differs, because Axum chooses the path before dispatching the method. [Axum path dispatch](/Users/scutting/.cargo/registry/src/index.crates.io-1949cf8c6b5b557f/axum-0.8.9/src/routing/path_router.rs:388)

3. **Keep the JSON fields split.** Batch rows make the intended pocket explicit and can flag a slash supplied in `record_key`. Pull and lease views carry the shared `pocket_key` once and a `record_key` per item. Ack and nack need only the lease ID, consumer ID, and record key. The lease supplies the pocket and identifies the held version. Every pocket still participates in the deployment’s single queue order. [Allium specification](/Users/scutting/.supacode/repos/pachinko/ticket/t53-pockets-as-object-storage/docs/specs/pachinko.allium:516)

4. **Keep the 1,024-byte cap on the decoded full name, including separators.** Reject empty segments, NUL, CR/LF, and exact `.` or `..` in any segment. Preserve case and Unicode bytes without trimming or normalization. Validate before building URLs because clients or proxies can resolve dot segments before Axum sees them. S3 and flat-namespace GCS cap object keys at 1,024 UTF-8 bytes. S3 permits some relative segments and advises avoiding them. GCS forbids CR/LF and whole names `.` or `..`, and advises against dot segments within names. [Prior art](/Users/scutting/.supacode/repos/pachinko/ticket/t53-pockets-as-object-storage/docs/explanation/prior-art.md:532), [S3 naming rules](https://docs.aws.amazon.com/AmazonS3/latest/userguide/object-keys.html), [GCS naming rules](https://docs.cloud.google.com/storage/docs/objects#naming)

5. **Amend 0025’s publish refusal list.** Put `InvalidRecordName` in the `Publishing` guarantee between `RankOutOfRange` and `EqualRank`. Keep URI decoding errors at the HTTP layer. I’d check all batch ranks, then all names before applying any row, returning `400 bad_request` with the offending row for an invalid name. Preserve `equal_rank` as a row outcome. On ack and nack, let an invalid key reach the existing `RecordNotHeld` check after lease activity and ownership checks. The proposal fits 0027’s `POST /records`, publisher-free requests, and first-use consumer IDs. [Decision 0025](/Users/scutting/.supacode/repos/pachinko/ticket/t53-pockets-as-object-storage/docs/decisions/0025-caller-contract.md:976), [Decision 0027](/Users/scutting/.supacode/repos/pachinko/ticket/t53-pockets-as-object-storage/docs/decisions/0027-no-joining.md:97)
```

Summary of what the `2026-12-10` ruling decided (nothing of it is applied by `T53` itself):

- **Option C chosen for both Reading 1a and "a pocket key as a folder path" (`"Confirm as written (Recommended)"`):**
  1. Single publish becomes `PUT /records/{*name}` (for example `PUT /records/my-bucket/2026/invoices/receipt.pdf`), replacing `PUT /pockets/{pocket_key}/records/{record_key}`, with `{*name}` split at its last `/` into `pocket_key` and `record_key`.
  2. `docs/specs/pachinko.allium` states the key rules: `pocket_key` is one or more non-empty `/` segments; `record_key` is one non-empty segment (no `/`); the decoded full name `pocket_key + "/" + record_key` is at most 1,024 UTF-8 bytes; NUL (`\0`), CR (`\r`), LF (`\n`), and `.` and `..` segments are refused, and on `PUT /records/{*name}` an encoded slash (`%2F` or `%2f`) in the raw request path is refused; nothing is normalised.
  3. **JSON bodies and replies stay split, and ack and nack gain `pocket_key`:** no JSON body or reply gains a `name` field. `POST /records` rows carry `pocket_key` and `record_key`. `pull` batch answers and the `lease` view carry the pocket's `pocket_key` once and each record's `record_key`. `ack` / `nack` bodies, which carry `consumer_id` and `record_key` today, gain `pocket_key` (Round 3, `"option 2, gain pocket_key"`, because it is `"a more guaranteed/safer/more-durable way to uniquely reference the thing that is being ack/nack-ed"`). Round 3 replaces the manager's earlier reading of Round 2 Q1's `"ack/nack keep pocket_key and record_key as JSON fields"`, which had kept `ack` / `nack` at `consumer_id` and `record_key` on item 3 of `ai_tmp/sol-stop3/advice.md`. What `pocket_key` on `ack` / `nack` leaves open (whether it is required, what a `pocket_key` other than the lease's pocket answers and where that sits in `LeaseActionRefusals`, whether the specification's `Ack` and `Nack` and the Quint model take it, and whether the key rules apply to it) is put to the maintainer at `T60`'s step 2.
  4. Internally `pocket_key` remains one flat string in a flat map under one queue and one pocket order.
- **Bounding rulings:** all six bounding rulings stand (`"Keep all six (Recommended), Design: raw-path PUT route"`), with `T60` explicitly authorised (`"Yes, T60 adds it (Recommended)"`) to write decision record `0030` amending `docs/decisions/0025-caller-contract.md` by adding one named publish refusal, `InvalidRecordName`, between `T48`'s `RankOutOfRange` and `T52`'s `EqualRank` (`400 bad_request` on the wire, checked across all rows of `POST /records` before any row applies), and amending `docs/decisions/0027-no-joining.md`'s single-publish route.
- **Follow-up ticket:** write one follow-up ticket `T60` now (`"T60 now, after T52 (Recommended)"`; `depends_on: [T48, T52, T53]` because `InvalidRecordName` sits directly after `T48`'s `RankOutOfRange` in `T52`'s refusal order, and `T53` holds the ruling it lands; no `T61`).

### What a follow-up would change (step 8)

Re-read against the live worktree at `40dedf1` on `2026-12-10` (branched from `origin/quint-spec` at `1fe682d`, with every specification, crate, double and Quint file identical to `1fe682d`; `origin/quint-spec` was merged in at `504de39` afterwards, bringing `T37`, `T54` and `T55`, and the line numbers below are re-cited at `504de39` where they moved, matching `tickets/T60-record-names-and-put-route.md`; noting that `T48`, `T50`, `T51` and `T52` merge before `T60` starts, so `T60` step 1 re-reads their landed text):

- **Decision record `0030` and cross-references (`docs/decisions/0030-record-names-and-put-route.md`, `docs/decisions/0025-caller-contract.md`, `docs/decisions/0027-no-joining.md`, `docs/decisions/README.md`, `docs/manifest.yml`, and `docs/README.md` if needed):**
  - Write `docs/decisions/0030-record-names-and-put-route.md` recording the `2026-12-10` ruling, its rationale and trade-offs (`PUT /records/{*name}` split at the last `/` under `matchit` 0.8.4's trailing-catch-all rule and `%2F`/`%2f` rejection read from the raw request URI, because Axum has already percent-decoded the `{*name}` capture during routing; the 1,024-byte decoded full-name cap and segment/character exclusions without normalisation; no `name` field on any JSON body or reply, and `pocket_key` added to the `ack`/`nack` body beside `consumer_id` and `record_key` (Round 3); flat internal `pocket_key` storage under one queue and decision 0023's single pocket order; and `InvalidRecordName` added between `RankOutOfRange` and `EqualRank`).
  - Add dated amendment notes to `docs/decisions/0025-caller-contract.md` (adding `InvalidRecordName` to `Publish`'s refusal order and table, and amending its `ack, nack` row as `T60`'s step 2 settles for `pocket_key`) and `docs/decisions/0027-no-joining.md` (replacing `PUT /pockets/{pocket_key}/records/{record_key}` with `PUT /records/{*name}` while keeping `POST /records`), and register `0030` in `docs/decisions/README.md` and `docs/manifest.yml`.
- **Specification (`docs/specs/pachinko.allium`, first per `AGENTS.md` invariant 1, with `docs/project/terminology.md` checked):**
  - *Vocabulary (`lines 41–102` at `504de39`) and `docs/project/terminology.md`:* state the key rules on `Pocket` (`pocket_key`: one or more non-empty `/` segments) and `Record` (`record_key`: one non-empty segment without `/`, with `pocket_key + "/" + record_key` at most 1,024 UTF-8 bytes, refusing NUL, CR, LF and `.` or `..` segments, and normalising nothing); keep `"bucket"`, `"object"` and `"folder"` out of domain terms, updating `docs/project/terminology.md` only if the specification's Vocabulary adds or revises a domain term row.
  - *Entities and invariants (`entity Pocket` lines 148–188, `entity Record` lines 200–247, `entity SupersededRecord` lines 253–265, `entity DeadLetter` lines 267–279, `OnePocketPerKey` and `OneRecordPerKeyPerPocket` lines 1158–1168 at `504de39`):* keep `Pocket.key: String` and `Record.key: String` (plus `SupersededRecord.key: String` and `DeadLetter.key: String`) as two-part keys under `OnePocketPerKey` and `OneRecordPerKeyPerPocket`, and state the record-name validity constraint in an Allium 3.6.1 form verified with `just check-specs` and `just analyse-specs`.
  - *`Publish` trigger and its five rules (`PublishIntoNewPocket`, `PublishNewKey`, `Supersede`, `DeferBehindHeldVersion`, `DropStalePublish`, lines 410–550 at `504de39`):* keep `Publish(pocket_key, record_key, rank, payload)` taking both keys, guard all five rules on a valid `(pocket_key, record_key)` pair (after `T48`'s signed 64-bit rank bound so an out-of-range rank with an invalid name refuses with `RankOutOfRange`), and align the `Publish` comment (`lines 411–427` at `504de39`) with `InvalidRecordName` and `EqualRank`.
  - *Surfaces (`Publishing` lines 1282–1318; `Consuming` lines 1320–1428 at `504de39`):* in `Publishing`'s `@guarantee PublishRefusals` (landed by `T52` and `T48`), place `InvalidRecordName` between `RankOutOfRange` and `EqualRank`. In `Consuming`, whether `Ack` and `Nack` take `pocket_key` (Round 3 adds it to the wire body) and what a `pocket_key` other than the lease's pocket answers are settled at `T60`'s step 2; `LeaseNotActive`, `LeaseNotYours`, `RecordNotHeld` and `MarkConflict` keep their order, so an invalid `record_key` on `Ack` or `Nack` reaches `RecordNotHeld` once the lease is active and the caller's and its `pocket_key` passes the checks `T60`'s step 2 settles.
- **Quint model (`quint/pachinko.qnt`, `quint/mutants/*.patch`, `quint/verify.txt`, `docs/decisions/0022-quint-model-of-the-queue.md`):**
  - `pockets: str -> Pocket` (`line 106` at `504de39`), `records: (str, str) -> Record` (`line 107` at `504de39`), `SupersededRecord` (`line 93` at `504de39`) and `Lease` (`line 100` at `504de39`) already store flat `str` pocket keys and `(str, str)` record keys.
  - Update `quint/pachinko.qnt` in the same change wherever it models what moved (`AGENTS.md`, decision 0022): align the four `guard_Publish*` definitions (`lines 274–314` at `504de39`) and `publish` refusal handling with what `T48` and `T52` merged (following `T52`'s answer on how Quint carries refusal names, and checking at `T60`'s Stop whether `pachinko_walk` at `lines 1590–1601` at `504de39` adds a multi-segment pocket key and/or an invalid key domain entry and mutant without exceeding `quint/verify.txt`'s `max-steps=5` budget, `pass-shards=10`), re-cut any broken `quint/mutants/*.patch`, regenerate trace fixtures and replays if `quint/traces/` exists on the landing base, and run `just check-quint` and `just verify-quint`.
- **Library (`crates/libpachinko/src/`, `crates/libpachinko/README.md`, `docs/reference/api.md`):**
  - `ids.rs` (`lines 10–90`): revise `PocketKey` and `RecordKey` doc comments (where `"The name, from any string."` at line 27 no longer describes valid published names; Note: `LeaseId` in `ids.rs` is untouched beyond what `T50` merged) and add the pure record-name validator enforcing non-empty `/` segments on `pocket_key`, a single non-empty `/`-free segment on `record_key`, `pocket_key.len() + 1 + record_key.len() <= 1024` UTF-8 bytes, no `\0` / `\r` / `\n`, no `.` or `..` segment, and no normalisation (settling at `T60`'s Stop whether `PocketKey` and `RecordKey` keep infallible construction and validate in `Queue::publish`, so `Queue::ack` and `Queue::nack` still accept any `RecordKey` and answer `LeaseNotActive` -> `LeaseNotYours` -> `RecordNotHeld`, or also expose fallible helpers/types).
  - `error.rs` (`lines 14–40`): add `PublishError::InvalidRecordName` ahead of `PublishError::EqualRank`.
  - `queue/types.rs` (`Publication` lines 19–55, `PullOutcome::Batch` lines 92–101, `LeaseView` lines 118–148), `queue/publish.rs` (`lines 56–70` at `504de39`), `queue/pockets.rs` (`by_key: BTreeMap<PocketKey, Pocket<R>>`, `order: BTreeSet<(Position, PocketKey)>`), and `records/memory.rs` (`records: BTreeMap<RecordKey, Entry>`): keep flat string-keyed maps and the single pocket order unchanged; check `InvalidRecordName` in `Queue::publish` before `EqualRank` and before `self.pockets.publish(...)`, whose stamp closure is the only clock read (`T55`, merged).
  - Update `crates/libpachinko/README.md` (`lines 42, 51`) and `docs/reference/api.md` for `PublishError::InvalidRecordName`.
- **Service and workspace callers (`crates/pachinko/src/`, `crates/pachinko/tests/`, `loadgen/src/client.rs`, `README.md`, `docs/how-to/test-and-debug.md`, `docs/reference/http-api.md`, `docs/reference/configuration.md`, `CHANGELOG.md`):**
  - `crates/pachinko/src/http.rs`: replace `.route("/pockets/{pocket_key}/records/{record_key}", put(publish))` (`line 95`) with `.route("/records/{*name}", put(publish))` beside `.route("/records", post(batch::publish_batch))` (`line 96`); inspect the raw request URI path rather than relying on Axum's decoded path parameter so `%2F` and `%2f` inside any segment are refused (`400 bad_request`), percent-decode each `/` segment as UTF-8 (`400 bad_request` when a decoded segment is not UTF-8, as today; how a malformed escape such as `%zz` is answered is put to the maintainer at `T60`'s Stop), split at the last literal `/` into `(pocket_key, record_key)` (a single segment with no `/`, such as `PUT /records/receipt.pdf`, has no pocket segment and fails `InvalidRecordName` with `400 bad_request`; `PUT /records` answers `405 Method Not Allowed` against `POST /records`; `PUT /records/` is settled at `T60`'s Stop), ensure body/rank validation (`RankOutOfRange`) precedes `InvalidRecordName`, and map `PublishError::InvalidRecordName` to `400 bad_request` in `Refusal::from_publish` (`lines 245–254`).
  - `crates/pachinko/src/http/batch.rs` (`lines 49–104` at `504de39`) and `crates/pachinko/src/actor.rs` (`lines 24–27, 65–69`): keep `BatchRow { pocket_key, record_key, rank, payload }` (with `T54`'s `#[serde(deny_unknown_fields)]`); check `InvalidRecordName` across every row (after `T48`'s `RankOutOfRange` check and before any row reaches the owner), refusing the whole batch with `400 bad_request` naming the 1-based row while keeping `equal_rank` as a per-row outcome inside `200 {"outcomes": [...]}`.
  - `crates/pachinko/src/http/leases.rs` (`SettleBody`, `consumer_id` and `record_key` with `T54`'s `#[serde(deny_unknown_fields)]`): add `pocket_key` to the body of `POST /leases/{lease_id}/ack` and `/nack` (Round 3), with `docs/reference/http-api.md`'s ack and nack rows, `loadgen/src/client.rs`'s ack request and the wire tests; whether the field is required and what a `pocket_key` other than the lease's pocket answers are settled at `T60`'s step 2.
  - `crates/pachinko/src/config.rs` (`lines 23–27`, `BATCH_ENVELOPE_BYTES = 88`) and `docs/reference/configuration.md` (`lines 28–33`): reconcile the shortest valid 1-row batch envelope with the longest rank literal (`"pocket_key":"","record_key":""` becomes invalid once both keys are non-empty, making `"a"` and `"k"` 90 bytes, put to `T60`'s Stop).
  - Update every single-publish path caller and example from `/pockets/{pocket_key}/records/{record_key}` to `/records/{pocket_key}/{record_key}`: `crates/pachinko/src/http.rs` (`lines 95, 357, 477, 700` at `504de39`), `crates/pachinko/src/serve.rs` (`line 437`), `crates/pachinko/tests/binary.rs` (`line 213`), `crates/pachinko/tests/batch_publish.rs` (`lines 100, 340`), `crates/pachinko/tests/http.rs` (`lines 92, 232, 344, 766` at `504de39`), `loadgen/src/client.rs` (`lines 22, 125, 292`), `README.md` (`line 123`), `docs/how-to/test-and-debug.md` (`line 88`), `docs/reference/http-api.md` (`lines 16, 24, 199–212, 282` at `504de39`), and both `Unreleased` sections of `CHANGELOG.md` (including `line 241` under `## pachinko [Unreleased]` at `504de39`).
- **Python double (`double/`):**
  - `double/pachinko_double/refusals.py` and `exceptions.py` (with `double/README.md` and `double/tests/test_interface.py`): add and export `InvalidRecordName`.
  - `double/pachinko_double/publish.py` (`model.py` and `queue.py` keep `Pocket.key: str`, `Record.pocket: str`, `Record.key: str`, `dict[str, Pocket]` and `dict[tuple[str, str], Record]`): validate `(pocket_key, record_key)` after `T48`'s `RankOutOfRange` and before the five `Publish` rules / `EqualRank`, raising `InvalidRecordName` with state and `queue.latest` unchanged; keep `ack` and `nack` (`settle.py`) checking `LeaseNotActive` -> `LeaseNotYours` -> `RecordNotHeld`, taking `pocket_key` as `T60`'s step 2 settles (Round 3).
  - `double/SPEC-NOTES.md`: record decision `0030` and `InvalidRecordName` under Finding 5 / N11 and the rulings table.
- **Scenario catalog and tests (`docs/reference/testing.md`, `crates/libpachinko/tests/queue/`, `crates/pachinko/tests/http.rs`, `double/tests/`):**
  - Revise **S020** (`Payload bytes and keys round-trip unchanged`): at `40dedf1`, `crates/libpachinko/tests/queue/publish.rs` (`line 284`; `line 286` at `504de39`) and `double/tests/test_publish.py` (`line 215`; `line 217` at `504de39`) put `\0` in `record_key`, and `crates/pachinko/tests/http.rs` (`line 232`) puts `/` in `record_key` (`"key with spaces/and slashes é"`) and percent-encodes `/` as `%2F` in `pocket_key`. Update S020 in all three suites and `docs/reference/testing.md` so S020 round-trips valid multi-segment Unicode/space `pocket_key` values (sent with literal `/` separators and per-segment percent-encoding on `PUT /records/{*name}`) and single-segment Unicode/space `record_key` values alongside all 256 payload bytes, with case and Unicode bytes unnormalised.
  - Check all other key-bearing scenarios (S011–S015, S021–S026 and the rest of the catalog: none uses literal empty, NUL, CR/LF, `.`/`..` or `/`-in-`record_key` keys at `40dedf1` or `504de39`), add new scenario(s) to `docs/reference/testing.md` covering `InvalidRecordName` across every rule boundary (empty keys and empty `/` segments, `/` in `record_key` on `POST /records` and library/double `publish`, single-segment `PUT /records/receipt.pdf`, `%2F` and `%2f` on `PUT`, `.` and `..` segments vs valid `.hidden` / `a.b`, NUL / CR / LF, 1,024-byte exact pass vs 1,025-byte refusal, check order `RankOutOfRange` -> `InvalidRecordName` -> `EqualRank`, whole-batch precheck on `POST /records` with zero rows applied on failure, invalid `record_key` on `ack`/`nack` reaching `LeaseNotActive` -> `LeaseNotYours` -> `RecordNotHeld`, and `ack`/`nack` with a missing `pocket_key` or one other than the lease's pocket answering as `T60`'s step 2 settles), update `SCENARIO_COUNT` in `double/tests/test_coverage.py`, and reconcile every obligation ID printed by `just plan-spec pachinko`.
  - Add a dated note in `docs/explanation/prior-art.md` (`"Evidence for how a pocket is referenced"`) pointing to decision `0030` once `T60` lands.

Per the maintainer's authorisation at step 7 (`"T60 now, after T52 (Recommended)"` and `"Yes, T60 adds it (Recommended)"`), one follow-up ticket was written at `tickets/T60-record-names-and-put-route.md` (`depends_on: [T48, T52, T53]`, decision `0030`) and registered in `tickets/README.md`. The row's graph edges (`T48`, `T52` and `T53` to `T60`) and one sentence in the index narrative were added with it, as `T42` and `T43` did for their follow-ups.

Changed files on this branch:

- `docs/explanation/prior-art.md`
- `tickets/README.md`
- `tickets/T53-pockets-as-object-storage.md`
- `tickets/T60-record-names-and-put-route.md`

### The whole diff, its adversarial review and the gate (step 9)

- **Merge of `origin/quint-spec` (`2026-12-10`):** The manager ran `git fetch origin` and merged `origin/quint-spec` at `947fa52` (bringing `T37`, `T54` and `T55`) into `ticket/t53-pockets-as-object-storage` as `504de39`, resolving the `tickets/README.md` conflict by keeping `T54` and `T55` as `done` alongside `T60`'s row. The merge did not touch `docs/explanation/prior-art.md`. Confirmed no probe or scratch file is tracked in the tree (all probes and notes stay gitignored under `ai_tmp/`).
- **Verification hardening at `4c72ec3` (`2026-12-10`, `C2`):** At `4c72ec3` the manager edited this ticket's Verification fence, outside the ticket file's Files-touched content (`status:` and hand-back notes). It applied `T37`'s handed-back `B8` (`tickets/T37-review-command-and-ticket-shell.md`, sent to this lane on the maintainer's ruling of `2026-12-09`): both emptiness checks now also require `git diff` to exit `0`. `B8`'s other half, that the block exits `0` after a failed `just check`, was not applied (see `C12` below and under Open points).
- **Post-merge staleness sweep (`2026-12-10`):** A read-only sweep at `4c72ec3` (`ai_tmp/review/T53-merge-sweep.md`) found 25 statements covering 42 locations made stale by `504de39` (14 items in `tickets/T60-record-names-and-put-route.md`, including rewriting its Verification fence to `bash` and `if ...; then echo "exit 0"; else echo "exit 1"; fi` for `T37`'s `shell-fences` hook; 11 items in this ticket's hand-back; 0 in `docs/explanation/prior-art.md`; 0 probe results changed). All 25 were applied in `eb871af`, where `just check` passed (`All checks passed and the worktree is unchanged.`, `ai_tmp/check-eb871af.log`).
- **Closing `CONVENTIONS.md` §14 adversarial review (`T53-2`, checkpoint 2, `2026-12-10`, over `origin/quint-spec...eb871af`):**
  - **Harness, model and triage:** Codex `gpt-6.2-sol` (used in place of the `gpt-6-astra` that `CONVENTIONS.md` §14 printed before `T37` updated §14 to `gpt-6.2-sol` at `504de39`, matching the maintainer's instruction), across fresh-context conformance (`ai_tmp/review/T53-2/findings-conformance.md`) and breakage (`ai_tmp/review/T53-2/findings-breakage.md`) lenses; triaged on `2026-12-10` by three fresh Claude subagents, merged in `ai_tmp/review/T53-2/verdicts.md` (`20 VALID`, `13 PARTLY VALID`, `4 INVALID`; `0` valid High findings — `B1` and `B8` lowered from high to medium — so no second round ran).
  - **Findings and one-line verdicts:**
    - `C1` (`PARTLY VALID`, low): `tickets/README.md` added graph edges and a design parenthetical beyond step 8's literal `"their rows"`; dropped the design parenthetical in `tickets/README.md` while keeping the graph edges and recording them in step 8 above (with `B13`).
    - `C2` (`VALID`, low): recorded `4c72ec3`'s edit to this ticket's Verification fence (`T37`'s handed-back `B8`) above and noted the unapplied fence-exit half (`C12`).
    - `C3` (`VALID`, medium): clarified in `tickets/T60-record-names-and-put-route.md` and steps 7–8 above that every JSON body and reply keeps the key fields it carries today (`ack`/`nack` carry `consumer_id` and `record_key` only; the lease supplies the pocket), citing the manager's `2026-12-10` clarification and item 3 of `ai_tmp/sol-stop3/advice.md` while leaving the verbatim ruling fence untouched (with `B8`). Superseded by step 7's Round 3: `ack`/`nack` gain `pocket_key`.
    - `C4` (`PARTLY VALID`, low): narrowed `T60`'s `/records/` shadowing rule to routes matching a non-empty tail so an explicit `/records/` route remains open at `T60` step 2 (with `B12`).
    - `C5` (`INVALID`, low): skipped (`InvalidRecordName` is a post-deserialization route check, where `1`-based `row N` follows `docs/reference/http-api.md`'s existing convention and is confirmed at `T60` step 2).
    - `C6` (`PARTLY VALID`, low): removed the unruled bad-percent-encoding promise from step 8's `http.rs` bullet and put malformed percent escapes (`%zz` / `%GG`) to the maintainer at `T60` step 2 (with `B10`).
    - `C7` (`PARTLY VALID`, low): added `"with the longest rank literal"` to `T60`'s 90-byte envelope calculation and made `BATCH_ENVELOPE_BYTES` edits conditional on `T60` step 2 (with `B16`).
    - `C8` (`VALID`, low): removed `T60`'s prose-only fallback for record-name rules in `docs/specs/pachinko.allium` in favour of trialling Allium 3.6.1 guard forms (such as black-box predicates) and stopping at `T60` step 2 if all fail `just check-specs`.
    - `C9` (`VALID`, medium): split `T60`'s decision `0030` registration check into separate `rg -c -F` calls on `docs/decisions/README.md` and `docs/manifest.yml` (with `B4`).
    - `C10` (`PARTLY VALID`, low): aligned `T60`'s zero-match `/pockets/` sweep comment with its searched paths and added an explicit `rg -n -F '/pockets/'` listing over `CHANGELOG.md` and `crates/pachinko/tests` (with `B5`).
    - `C11` (`VALID`, medium): rewrote `T60`'s zero-match `/pockets/` sweep to capture `out=$(rg ...); rc=$?` without `mkdir` or a scratch file so setup or redirect failures cannot pass as `"no match"` (with `B1`).
    - `C12` (`PARTLY VALID`, low, handed back): Verification fences exit `0` overall after a failed command because §11 inspects printed `exit N` lines; handed back to `tickets/CONVENTIONS.md` §11 under Open points.
    - `C13` (`VALID`, medium): moved `T60` step 8's Verification rerun and requote after checkpoint `T60-3`'s fixes and added the matching acceptance criterion.
    - `C14` (`VALID`, low): removed Garage from the flat-key-index parenthetical in `docs/explanation/prior-art.md` and aligned its sharding mitigation sentence with `known-issues/` (with `B19`).
    - `B1` (`VALID`, medium): eliminated the `mkdir -p ai_tmp && rg ...; rc=$?` false pass in `T60`'s Verification sweep (fixed via `C11`'s file-free `out=$(rg ...); rc=$?` capture).
    - `B2` (`PARTLY VALID`, low): guarded `T53`'s `rg -n -v` allowlist line in Verification on `[ "$rc" -eq 0 ] && [ -s ai_tmp/t53-names.txt ]` so a failed `git diff` prints `exit 1` on both lines.
    - `B3` (`INVALID`, low): skipped (no runner reads a Verification fence's overall shell status; `CONVENTIONS.md` §11 checks each command's printed `exit N`).
    - `B4` (`VALID`, medium): split `T60`'s `0030-record-names-and-put-route.md` registration check into one `rg -c -F` command per file (with `C9`).
    - `B5` (`PARTLY VALID`, medium): added a negative check on `CHANGELOG.md:241`'s stale current-route sentence and a `/pockets/` listing over `CHANGELOG.md` and `crates/pachinko/tests` in `T60`'s Verification, and specified both changelog edits in `T60` step 7 (with `C10`).
    - `B6` (`VALID`, medium): added `just test-loadgen` to `T60`'s step 6, Acceptance criteria and Verification.
    - `B7` (`PARTLY VALID`, low, handed back): `scripts/shell_fences.py` runs ShellCheck without executing fences and skips `status: done` tickets by `T37` decision B; handed back under Open points.
    - `B8` (`VALID`, medium): clarified `ack`/`nack` JSON fields across `T60` and steps 7–8 above (`consumer_id` and `record_key` only; the lease supplies the pocket), leaving the verbatim fences untouched (with `C3`). Superseded by step 7's Round 3: `ack`/`nack` gain `pocket_key`.
    - `B9` (`PARTLY VALID`, medium): scoped `%2F`/`%2f` rejection explicitly to the raw `PUT /records/{*name}` request path in `T60` and step 7's summary, and added `T60` step 2 confirmation and step 5 tests for decoded literal `"%2F"` keys (`"x%2Fy"` on `POST /records`, `x%252Fy` on `PUT`).
    - `B10` (`VALID`, medium): added malformed percent escapes (`%`, `%2`, `%GG`) and `k%GG` vs `k%25GG` non-aliasing to `T60` step 2, step 5, step 6 and Files touched (with `C6`).
    - `B11` (`PARTLY VALID`, low): corrected step 8's timing phrasing (`%2F`/`%2f` read from the raw request URI because Axum has already decoded `{*name}` during routing) and noted in `T60` Open detail 3 and step 5 that avoiding a bare `Path` extractor preserves `413` on an oversized body sent to `PUT /records/a/%FF`.
    - `B12` (`VALID`, low): qualified `T60`'s `/records/` subroute note so only non-empty tails shadow `{*name}` while exact `/records/` may coexist in `matchit` 0.8.4 (with `C4`).
    - `B13` (`PARTLY VALID`, low): added `T53` to `T60`'s `depends_on` (`[T48, T52, T53]`), `tickets/README.md` row, ASCII dependency graph and prose, `T60` step 0/step 1 wording, and steps 7–8 above (with `C1`).
    - `B14` (`VALID`, medium): added `crates/libpachinko/tests/queue/walk/model/trace.rs` and `"each path only where the landing tree holds it"` to `T60`'s conditional Quint/replay Files-touched row.
    - `B15` (`VALID`, low): added a test-local read-counting `Clock` in Rust (alongside `double/`'s `clock.reads`) to `T60`'s `T55` note and step 5 so `"reads no clock"` is pinned in both implementations.
    - `B16` (`VALID`, low): added `"with the longest rank literal"` (`-9223372036854775808`) to all three 90-byte batch-envelope statements across `T60` and step 8 (with `C7`).
    - `B17` (`PARTLY VALID`, low): refined Google Cloud Storage's row in `docs/explanation/prior-art.md` so `"strongly consistent globally"` applies to object (and bucket) listings while quoting folder and managed-folder read/listing consistency without `"global"`.
    - `B18` (`VALID`, low): distinguished AIStor's reserved names (`minio`, `aistor`, `.minio.sys` on `thresholds/`) from MinIO Community `object-api-utils.go` (`isReservedOrInvalidBucket` rejecting `.minio.sys` and `minioReservedBucket`, outside `IsValidBucketName`, with no `aistor`) in `docs/explanation/prior-art.md` and step 4 above.
    - `B19` (`VALID`, low): placed Garage outside the flat-index versus per-`/`-directory split in `docs/explanation/prior-art.md` because its multi-segment key storage and ordering are unverified (with `C14`).
    - `B20` (`VALID`, low): qualified Garage `#851` and `#1222` in `docs/explanation/prior-art.md` as issue titles on `known-issues/` (`#1222`'s body unread due to `git.deuxfleurs.fr`'s anti-bot challenge).
    - `B21` (`INVALID`, low): skipped (`https://docs.cloud.google.com/storage/docs/objects#naming` sits inside the verbatim `ai_tmp/sol-stop3/advice.md` `text` fence, which cannot be altered and is outside `docs/**/*.md`).
    - `B22` (`VALID`, low): added the worktree context and derived `40dedf1` HEAD commit note to the heading sentence outside step 7's `ai_tmp/sol-stop3/advice.md` fence.
    - `B23` (`INVALID`): skipped (step 9's post-merge Verification quote was not yet due at `eb871af`; marked step 6's `b9c9dc3` `just check` quote as superseded by the closing Verification quote below).
  - **Applied vs handed back:** 31 valid or partly valid findings applied across `docs/explanation/prior-art.md`, `tickets/README.md`, `tickets/T60-record-names-and-put-route.md` and `tickets/T53-pockets-as-object-storage.md`; 2 partly valid findings (`C12`, `B7`) handed back under Open points; 4 invalid findings (`C5`, `B3`, `B21`, `B23`) skipped.

#### How this ticket was run

A manager (Claude Code, `claude-opus-5-5`) ran the gates, the reviews and the maintainer's Stops; a builder (Antigravity `agy`, `gemini-4-carbon-high`) read, probed and drafted. The first builder ran as a remote agent (`agy --remote-agent`, conversation `1cbe73b6-9272-42d4-8f0b-4b9c037545b5`). It did step 2 and wrote Stop 1 on `2026-12-09`, but its push failed with HTTP `403` (the repository was not attached to its Antigravity project), and then its remote environment allowance ran out. So its commit `7899e2e` never reached `origin` and its text was lost. On the maintainer's choice ("Option 2 but you need to do your best to capture the work of the remote agent."), a local builder ran in this worktree from then on. It redid step 2 from the tree, using the remote builder's summary, which the manager captured from its terminal, only as a check. The maintainer answered Stop 1 before the switch, so nothing was asked twice. On `2026-12-10`, at the maintainer's request, the manager compared everything the capture holds with this hand-back: its five corrections are in step 2's list, the three "Today" facts it got wrong in Readings 4 and 5 are corrected there, and its Stop 1 text is the one the maintainer answered, so nothing of it needed saving. The 194-line body of `7899e2e` itself was not recovered.

#### Verification at `aa69d15`

Run by the manager on `2026-12-10` at `aa69d15` (after Round 3's edits; the earlier run at `c94ba47` printed the same lines) with no uncommitted changes, after `git fetch origin` showed `origin/quint-spec` still at `947fa52` (merged at `504de39`). The block ran under `bash` with `base=origin/quint-spec`, and with the values for the branch taken: `section=yes` (step 5 wrote the section) and `followups='tickets/T60-record-names-and-put-route\.md'` (the maintainer asked for `T60` at step 7). The script's own exit status was `0`. The printed lines, in order; `just check-docs` and `just check` are cut to their last lines:

```text
Validated 57 pages and 58 canonical topics.
exit 0
1
exit 0
1
exit 0
1
exit 0
git diff: exit 0
exit 0
git diff: exit 0
exit 0
exit 0
All checks passed and the worktree is unchanged.
exit 0
exit 0
```

Line by line: `just check-docs` exit `0`; the positive control finds this ticket in the diff (`1`, exit `0`); the section heading is found (`1`, exit `0`); the diff names the page (`1`, exit `0`); the protected-path read succeeds and lists nothing under `docs/specs`, `crates`, `double` or `quint` (exit `0` twice); the changed-names read succeeds and is not empty (exit `0` twice); no changed path falls outside the allowed set (exit `0`); `just check` ends `All checks passed and the worktree is unchanged.` (exit `0`); `git status --short` prints nothing (exit `0`).

## Open points

Settled during `T53`:

- **Which reading the note means, what is referred to and by whom, and which object stores are read:** settled by the maintainer at step 3 on `2026-12-09` (Reading 1a and "a pocket key as a folder path" across steps A, B and C, with step D as future only; Amazon S3, Google Cloud Storage, MinIO, SeaweedFS and Garage; Readings 1b, 4 and 5 excluded).
- **The ruling on each confirmed reading, whether any bounding ruling moves, and whether a follow-up ticket is written here:** settled by the maintainer at step 7 on `2026-12-10` (Option C as defined in Round 2 Q1 for both confirmed readings; all six bounding rulings kept, amending decision 0025's publish refusals only by adding `InvalidRecordName` between `RankOutOfRange` and `EqualRank`, and decision 0027's single-publish route, under decision `0030`; Round 3 adds `pocket_key` to the `ack` / `nack` body; one follow-up ticket `tickets/T60-record-names-and-put-route.md` written now, landing after `T48`, `T52` and `T53`).
- **The base branch and in-flight tickets:** worked from `origin/quint-spec` (`1fe682d` at baseline, merged with `origin/quint-spec` `947fa52` at `504de39`, bringing `T37`, `T54` and `T55`); `T48`, `T50`, `T51` and `T52` remain `status: todo` and are re-read at `T60` step 1 once merged.

Carried forward to `tickets/T60-record-names-and-put-route.md` (put to the maintainer at `T60` step 2):

- **Allium 3.6.1 guard form for the record-name rules**, **`libpachinko` key constructor boundary and `InvalidRecordName` fields**, **HTTP check order on `PUT /records/{*name}` and `POST /records` (including malformed percent escapes, decoded literal `"%2F"`, `PUT /records/` `404` vs `400`, and `BATCH_ENVELOPE_BYTES` `88` vs `90`)**, **Quint domain/mutant scope for `InvalidRecordName`**, and **`pocket_key` on `ack` / `nack` (Round 3): whether it is required, what a missing, mismatched or malformed one answers and where in `LeaseActionRefusals`, and whether the specification, Quint model, library and double carry it**.

Handed back from closing review `T53-2` (outside `T53`'s Files touched):

- **Verification fence overall exit status (`T53-2` `C12`, second half of `T37` `B8`):** a ticket's Verification `bash`/`sh` fence exits `0` overall even when an inner command (`just check` included) fails, because every command is followed by `echo "exit $?"` for `CONVENTIONS.md` §11's printed-status inspection. Changing `T60` alone would diverge from every other ticket; any repository-wide rule on a Verification fence's own process exit status belongs in `tickets/CONVENTIONS.md` §11.
- **`shell-fences` scope on logical false passes and `status: done` tickets (`T53-2` `B7`):** `scripts/shell_fences.py` runs ShellCheck statically without executing Verification commands and skips tickets whose frontmatter `status:` is `done` (`tickets/T37-review-command-and-ticket-shell.md`, decision B). Any change to execute fences or lint `done` tickets belongs in `scripts/shell_fences.py` and `T37`'s decision.
