//! The pocket.

use record_queue::{HeldView, PublishOutcome, PullOutcome, RankMemoryKind, RecordQueue};

use crate::answer::{HoldEnded, NewRecord, Place, PocketFate, PocketPublished, Refusal};

/// One pocket, with payloads of type `P` and the notes of nacks of type `N`. It reads neither.
///
/// | State | Records | Position |
/// | --- | --- | --- |
/// | queued | one or more | yes |
/// | held | one or more, some of them held | yes |
/// | idle | none | no |
/// | parked | any number | no |
///
/// The caller keeps the count: each number it gives comes from one counter, and is above every
/// number used before. It may offer one again that was not used. A pocket cannot check this.
///
/// ```
/// use pocket::{NewRecord, Place, Pocket, PocketFate};
///
/// let first = NewRecord::new("k1".to_owned(), 1, "v1");
/// let mut pocket = Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
/// let held = pocket.pull(10)?;
/// assert_eq!(held[0].payload, "v1");
/// pocket.ack("k1")?;
/// assert_eq!(pocket.end_hold(Place::Keep)?.fate, PocketFate::Idle);
/// # Ok::<(), pocket::Refusal>(())
/// ```
#[derive(Clone, Debug)]
pub struct Pocket<P, N = ()> {
    key: String,
    records: RecordQueue<P, N>,
    /// The last number that placed the pocket, or `None` while it is parked. An idle pocket keeps
    /// its number here, but has no position.
    place: Option<i64>,
}

/// The answer to an accepted create.
///
/// ```
/// use pocket::{NewRecord, Pocket};
///
/// let first = NewRecord::new("k1".to_owned(), 1, "v1");
/// let created = Pocket::<&str>::create("p".to_owned(), 0, first, None)?;
/// assert_eq!((created.pocket.position(), created.used), (Some(0), 2));
/// # Ok::<(), pocket::Refusal>(())
/// ```
#[derive(Clone, Debug)]
#[non_exhaustive]
pub struct PocketCreated<P, N = ()> {
    /// The new pocket.
    pub pocket: Pocket<P, N>,
    /// How many numbers were used, starting with the one offered. It is 2: the pocket takes the
    /// first and its record the second.
    pub used: u8,
}

impl<P, N> Pocket<P, N> {
    /// Creates a pocket at `next_number`, with a first record at the number after it.
    ///
    /// `rank_memory` says which ranks the pocket remembers of the keys that leave it, and `None`
    /// stands for [`RankMemoryKind::EveryKey`].
    ///
    /// # Errors
    ///
    /// [`Refusal::NumberOutOfRange`] if `next_number` is `i64::MAX`.
    ///
    /// ```
    /// use pocket::{NewRecord, Pocket, Refusal};
    ///
    /// let first = NewRecord::new("k1".to_owned(), 1, "v1");
    /// let refused = Pocket::<&str>::create("p".to_owned(), i64::MAX, first, None);
    /// assert_eq!(refused.err(), Some(Refusal::NumberOutOfRange));
    /// ```
    pub fn create(
        key: String,
        next_number: i64,
        record: NewRecord<P>,
        rank_memory: Option<RankMemoryKind>,
    ) -> Result<PocketCreated<P, N>, Refusal> {
        let arrival = next_number
            .checked_add(1)
            .ok_or(Refusal::NumberOutOfRange)?;
        let mut pocket = Self::new(key, rank_memory);
        pocket
            .records
            .publish(record.key, record.rank, arrival, record.payload)
            .map_err(from_record_queue)?;
        pocket.place = Some(next_number);
        Ok(PocketCreated { pocket, used: 2 })
    }

    /// Makes a pocket with no records and no place.
    fn new(key: String, rank_memory: Option<RankMemoryKind>) -> Self {
        Self {
            key,
            records: rank_memory.map_or_else(RecordQueue::new, RecordQueue::with_rank_memory),
            place: None,
        }
    }

    /// Publishes a version of a record, which also revives an idle or a parked pocket.
    ///
    /// The version replaces the newest one of the record if its rank is higher, and is shed as stale
    /// if it is lower. Behind a held version it waits. If the key has no record, its rank is compared
    /// with the one at which the key last left.
    ///
    /// The record takes `next_number` if it is new, or if this is the first version to wait behind a
    /// held one. A pocket out of line takes the number after that, or `next_number` if the record
    /// took none. A stale version revives nothing, and a pocket in line keeps its position.
    ///
    /// # Errors
    ///
    /// [`Refusal::NumberOutOfRange`] if the pocket is idle or parked and `next_number` is `i64::MAX`.
    /// Then [`Refusal::EqualRank`] if the rank equals the one it is compared with.
    ///
    /// ```
    /// use pocket::{NewRecord, Place, Pocket};
    ///
    /// let first = NewRecord::new("k1".to_owned(), 1, "v1");
    /// let mut pocket = Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
    /// pocket.pull(1)?;
    /// pocket.end_hold(Place::Park)?;
    /// let published = pocket.publish(NewRecord::new("k2".to_owned(), 1, "v2"), 2)?;
    /// assert_eq!((published.revived, published.used), (true, 2));
    /// assert_eq!(pocket.position(), Some(3));
    /// # Ok::<(), pocket::Refusal>(())
    /// ```
    pub fn publish(
        &mut self,
        record: NewRecord<P>,
        next_number: i64,
    ) -> Result<PocketPublished<P, N>, Refusal> {
        let out_of_line = self.position().is_none();
        if out_of_line && next_number == i64::MAX {
            return Err(Refusal::NumberOutOfRange);
        }
        let answer = self
            .records
            .publish(record.key, record.rank, next_number, record.payload)
            .map_err(from_record_queue)?;
        // A record takes a number exactly when nothing is shed: neither a version that the new one
        // replaces, nor the new one itself.
        let used_by_record = u8::from(answer.shed.is_none());
        let revived = out_of_line && answer.outcome != PublishOutcome::Stale;
        if revived {
            self.place = Some(next_number + i64::from(used_by_record));
        }
        Ok(PocketPublished {
            outcome: answer.outcome,
            shed: answer.shed,
            revived,
            used: used_by_record + u8::from(revived),
        })
    }

    /// Hands out up to `limit` more queued records, oldest first.
    ///
    /// The first record handed out opens the hold. A limit below 1 hands out none.
    ///
    /// # Errors
    ///
    /// [`Refusal::PocketNotClaimable`] if the pocket is idle or parked, whatever the limit.
    ///
    /// ```
    /// use pocket::{NewRecord, Pocket};
    ///
    /// let first = NewRecord::new("k1".to_owned(), 1, "v1");
    /// let mut pocket = Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
    /// assert_eq!(pocket.pull(0)?.len(), 0);
    /// assert_eq!(pocket.pull(5)?.len(), 1);
    /// assert_eq!(pocket.pull(5)?.len(), 0);
    /// # Ok::<(), pocket::Refusal>(())
    /// ```
    pub fn pull(&mut self, limit: i64) -> Result<Vec<HeldView<P>>, Refusal>
    where
        P: Clone,
    {
        if self.position().is_none() {
            return Err(Refusal::PocketNotClaimable);
        }
        if let Some(held_set) = self.records.open_held_set() {
            let more = self.records.pull_more(&held_set, Some(limit));
            return more.map_err(from_record_queue);
        }
        match self.records.pull(Some(limit)).map_err(from_record_queue)? {
            PullOutcome::Held { records, .. } => Ok(records),
            _ => Ok(Vec::new()),
        }
    }

    /// Acks a held record: the end of the hold consumes its held version.
    ///
    /// A repeated ack changes nothing.
    ///
    /// # Errors
    ///
    /// [`Refusal::NotHeld`] if no hold is open, then [`Refusal::RecordNotHeld`] if the pocket does not
    /// hold this record, then [`Refusal::MarkConflict`] if it is nacked.
    ///
    /// ```
    /// use pocket::{Mark, NewRecord, Pocket};
    ///
    /// let first = NewRecord::new("k1".to_owned(), 1, "v1");
    /// let mut pocket = Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
    /// pocket.pull(1)?;
    /// pocket.ack("k1")?;
    /// assert_eq!(pocket.held_records()[0].mark, Mark::Acked);
    /// # Ok::<(), pocket::Refusal>(())
    /// ```
    pub fn ack(&mut self, record_key: &str) -> Result<(), Refusal> {
        let held_set = self.records.open_held_set().ok_or(Refusal::NotHeld)?;
        let marked = self.records.ack(&held_set, record_key);
        marked.map_err(from_record_queue)
    }

    /// Nacks a held record: the end of the hold sheds its held version, with `note`.
    ///
    /// A repeated nack changes nothing, so the first note stands, and so does the lack of one.
    ///
    /// # Errors
    ///
    /// [`Refusal::NotHeld`] if no hold is open, then [`Refusal::RecordNotHeld`] if the pocket does not
    /// hold this record, then [`Refusal::MarkConflict`] if it is acked.
    ///
    /// ```
    /// use pocket::{NewRecord, Place, Pocket};
    ///
    /// let first = NewRecord::new("k1".to_owned(), 1, "v1");
    /// let mut pocket = Pocket::<&str, &str>::create("p".to_owned(), 0, first, None)?.pocket;
    /// pocket.pull(1)?;
    /// pocket.nack("k1", Some("bad"))?;
    /// assert_eq!(pocket.end_hold(Place::Keep)?.shed[0].note, Some("bad"));
    /// # Ok::<(), pocket::Refusal>(())
    /// ```
    pub fn nack(&mut self, record_key: &str, note: Option<N>) -> Result<(), Refusal> {
        let held_set = self.records.open_held_set().ok_or(Refusal::NotHeld)?;
        let marked = self.records.nack(&held_set, record_key, note);
        marked.map_err(from_record_queue)
    }

    /// Ends the hold and places the pocket.
    ///
    /// An acked version is consumed and a nacked one is shed. An unmarked one is queued again where it
    /// was, unless a newer version waits behind it: then it is shed. Every version that waited is
    /// queued.
    ///
    /// | Records left | [`Place::Keep`] | [`Place::Move`] | [`Place::Park`] |
    /// | --- | --- | --- | --- |
    /// | yes | queued, at its position | queued, at the new position | parked |
    /// | no | idle | idle, and the new position is not used | parked |
    ///
    /// # Errors
    ///
    /// [`Refusal::NotHeld`] if no hold is open.
    ///
    /// # Panics
    ///
    /// Panics if dropping the payload of an acked version does. That costs the answer and nothing
    /// else: the hold has ended, and the pocket stands where the table says.
    ///
    /// ```
    /// use pocket::{NewRecord, Place, Pocket, PocketFate};
    ///
    /// let first = NewRecord::new("k1".to_owned(), 1, "v1");
    /// let mut pocket = Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
    /// pocket.pull(1)?;
    /// assert_eq!(pocket.end_hold(Place::Move(2))?.fate, PocketFate::Queued);
    /// assert_eq!(pocket.position(), Some(2));
    /// # Ok::<(), pocket::Refusal>(())
    /// ```
    pub fn end_hold(&mut self, place: Place) -> Result<HoldEnded<P, N>, Refusal> {
        let held_set = self.records.open_held_set().ok_or(Refusal::NotHeld)?;
        // Before the records, because the record queue can panic after it has changed them.
        match place {
            Place::Keep => {}
            Place::Move(position) => self.place = Some(position),
            Place::Park => self.place = None,
        }
        let shed = self.records.end(&held_set).map_err(from_record_queue)?;
        let fate = match (self.place, self.records.is_empty()) {
            (None, _) => PocketFate::Parked,
            (Some(_), true) => PocketFate::Idle,
            (Some(_), false) => PocketFate::Queued,
        };
        Ok(HoldEnded { fate, shed })
    }

    /// Returns the key of the pocket.
    ///
    /// ```
    /// # let first = pocket::NewRecord::new("k1".to_owned(), 1, "v1");
    /// # let pocket = pocket::Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
    /// assert_eq!(pocket.key(), "p");
    /// # Ok::<(), pocket::Refusal>(())
    /// ```
    #[must_use]
    pub fn key(&self) -> &str {
        &self.key
    }

    /// Returns the pocket's place in line, smallest first, or `None` if it is idle or parked.
    ///
    /// ```
    /// # let first = pocket::NewRecord::new("k1".to_owned(), 1, "v1");
    /// # let pocket = pocket::Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
    /// assert_eq!(pocket.position(), Some(0));
    /// # Ok::<(), pocket::Refusal>(())
    /// ```
    #[must_use]
    pub fn position(&self) -> Option<i64> {
        self.place.filter(|_| !self.records.is_empty())
    }

    /// Returns whether the pocket stands in line with no open hold.
    ///
    /// ```
    /// # let first = pocket::NewRecord::new("k1".to_owned(), 1, "v1");
    /// # let mut pocket = pocket::Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
    /// assert!(pocket.is_queued());
    /// pocket.pull(1)?;
    /// assert!(!pocket.is_queued());
    /// # Ok::<(), pocket::Refusal>(())
    /// ```
    #[must_use]
    pub fn is_queued(&self) -> bool {
        self.position().is_some() && !self.is_held()
    }

    /// Returns whether the pocket has an open hold.
    ///
    /// ```
    /// # let first = pocket::NewRecord::new("k1".to_owned(), 1, "v1");
    /// # let mut pocket = pocket::Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
    /// assert!(!pocket.is_held());
    /// pocket.pull(1)?;
    /// assert!(pocket.is_held());
    /// # Ok::<(), pocket::Refusal>(())
    /// ```
    #[must_use]
    pub fn is_held(&self) -> bool {
        self.records.open_held_set().is_some()
    }

    /// Returns whether the pocket has no records and is not parked.
    ///
    /// ```
    /// # let first = pocket::NewRecord::new("k1".to_owned(), 1, "v1");
    /// # let mut pocket = pocket::Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
    /// pocket.pull(1)?;
    /// pocket.ack("k1")?;
    /// pocket.end_hold(pocket::Place::Keep)?;
    /// assert!(pocket.is_idle());
    /// # Ok::<(), pocket::Refusal>(())
    /// ```
    #[must_use]
    pub fn is_idle(&self) -> bool {
        self.place.is_some() && self.records.is_empty()
    }

    /// Returns whether the pocket is parked.
    ///
    /// ```
    /// # let first = pocket::NewRecord::new("k1".to_owned(), 1, "v1");
    /// # let mut pocket = pocket::Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
    /// pocket.pull(1)?;
    /// pocket.end_hold(pocket::Place::Park)?;
    /// assert!(pocket.is_parked());
    /// # Ok::<(), pocket::Refusal>(())
    /// ```
    #[must_use]
    pub const fn is_parked(&self) -> bool {
        self.place.is_none()
    }

    /// Returns how many keys have a record. Held records count.
    ///
    /// ```
    /// # let first = pocket::NewRecord::new("k1".to_owned(), 1, "v1");
    /// # let pocket = pocket::Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
    /// assert_eq!(pocket.len(), 1);
    /// # Ok::<(), pocket::Refusal>(())
    /// ```
    #[must_use]
    pub fn len(&self) -> usize {
        self.records.len()
    }

    /// Returns whether no key has a record.
    ///
    /// ```
    /// # let first = pocket::NewRecord::new("k1".to_owned(), 1, "v1");
    /// # let pocket = pocket::Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
    /// assert!(!pocket.is_empty());
    /// # Ok::<(), pocket::Refusal>(())
    /// ```
    #[must_use]
    pub fn is_empty(&self) -> bool {
        self.records.is_empty()
    }

    /// Returns whether `record_key` has a record. A remembered rank is not a record.
    ///
    /// ```
    /// # let first = pocket::NewRecord::new("k1".to_owned(), 1, "v1");
    /// # let pocket = pocket::Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
    /// assert!(pocket.contains_key("k1") && !pocket.contains_key("p"));
    /// # Ok::<(), pocket::Refusal>(())
    /// ```
    #[must_use]
    pub fn contains_key(&self, record_key: &str) -> bool {
        self.records.contains_key(record_key)
    }

    /// Returns how many keys the pocket remembers a rank for, with a record now or not.
    ///
    /// ```
    /// # let first = pocket::NewRecord::new("k1".to_owned(), 1, "v1");
    /// # let mut pocket = pocket::Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
    /// pocket.pull(1)?;
    /// pocket.ack("k1")?;
    /// pocket.end_hold(pocket::Place::Keep)?;
    /// assert_eq!(pocket.remembered_key_count(), 1);
    /// # Ok::<(), pocket::Refusal>(())
    /// ```
    #[must_use]
    pub fn remembered_key_count(&self) -> usize {
        self.records.remembered_key_count()
    }

    /// Returns a view of every held record, oldest first.
    ///
    /// ```
    /// # let first = pocket::NewRecord::new("k1".to_owned(), 1, "v1");
    /// # let mut pocket = pocket::Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
    /// let handed_out = pocket.pull(1)?;
    /// assert_eq!(pocket.held_records(), handed_out);
    /// # Ok::<(), pocket::Refusal>(())
    /// ```
    #[must_use]
    pub fn held_records(&self) -> Vec<HeldView<P>>
    where
        P: Clone,
    {
        self.records.held_records()
    }

    /// Returns every stored payload once, in no promised order.
    ///
    /// This and [`notes`](Self::notes) are not in the specification. A Python binding needs them, to
    /// show its garbage collector what the pocket stores.
    ///
    /// ```
    /// # let first = pocket::NewRecord::new("k1".to_owned(), 1, "v1");
    /// # let pocket = pocket::Pocket::<&str>::create("p".to_owned(), 0, first, None)?.pocket;
    /// assert!(pocket.payloads().eq(&["v1"]));
    /// # Ok::<(), pocket::Refusal>(())
    /// ```
    pub fn payloads(&self) -> impl Iterator<Item = &P> {
        self.records.payloads()
    }

    /// Returns every stored note once, in no promised order.
    ///
    /// ```
    /// # let first = pocket::NewRecord::new("k1".to_owned(), 1, "v1");
    /// # let created = pocket::Pocket::<&str, &str>::create("p".to_owned(), 0, first, None)?;
    /// # let mut pocket = created.pocket;
    /// pocket.pull(1)?;
    /// pocket.nack("k1", Some("bad"))?;
    /// assert!(pocket.notes().eq(&["bad"]));
    /// # Ok::<(), pocket::Refusal>(())
    /// ```
    pub fn notes(&self) -> impl Iterator<Item = &N> {
        self.records.notes()
    }
}

/// The record queue's refusal as the pocket's.
const fn from_record_queue(refusal: record_queue::Refusal) -> Refusal {
    match refusal {
        record_queue::Refusal::EqualRank => Refusal::EqualRank,
        record_queue::Refusal::RecordNotHeld => Refusal::RecordNotHeld,
        record_queue::Refusal::MarkConflict => Refusal::MarkConflict,
        // The others say that a held set is not the open one of its queue. A pocket only ever passes
        // the open one of its own, so they cannot happen.
        _ => Refusal::NotHeld,
    }
}
