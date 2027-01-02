//! The board.

use std::collections::BTreeMap;

use pocket::{NewRecord, Pocket, PocketPublished, ShedVersion};

use crate::answer::{PublishOutcome, Refusal};
use crate::clock::{Clock, Timestamp, earliest_timestamp};
use crate::config::{Config, ConfigError};
use crate::discard::Discard;
use crate::payload::Payload;
use crate::record_name::check_record_name;

/// A deployment's board: its pockets, its time and its discards.
///
/// A clone is a board of its own, with a clone of the clock. The clones of a
/// [`FakeClock`](crate::FakeClock) are one clock.
///
/// ```
/// use libpachinko::{Board, Config, FakeClock, Payload, PublishOutcome};
///
/// let mut board = Board::start(Config::default(), FakeClock::new())?;
/// let created = board.publish("tenant/a", "k1", 7, Payload::new(b"v1".to_vec(), None));
/// assert_eq!(created, Ok(PublishOutcome::Created));
/// # Ok::<(), libpachinko::ConfigError>(())
/// ```
#[derive(Clone, Debug)]
pub struct Board<C> {
    config: Config,
    clock: C,
    /// The next free number of the one counter that places pockets and records.
    next_position: i64,
    latest: Timestamp,
    pockets: BTreeMap<String, Pocket<Payload>>,
    /// In the order they were made.
    discards: Vec<Discard>,
}

impl<C: Clock> Board<C> {
    /// Starts a deployment with an empty board. This does not read the clock.
    ///
    /// # Errors
    ///
    /// [`ConfigError::ConfigRefused`] if the config breaks a bound.
    ///
    /// ```
    /// use libpachinko::{Board, Config, FakeClock};
    ///
    /// assert!(Board::start(Config::default(), FakeClock::new()).is_ok());
    /// ```
    pub fn start(config: Config, clock: C) -> Result<Self, ConfigError> {
        config.check()?;
        Ok(Self {
            config,
            clock,
            next_position: 0,
            latest: earliest_timestamp(),
            pockets: BTreeMap::new(),
            discards: Vec::new(),
        })
    }

    /// Publishes a version of a record, and makes its pocket if there is none.
    ///
    /// The version replaces the record's if its rank is higher, and is shed as stale if it is lower.
    /// The one that loses becomes a discard. Only then is the clock read.
    ///
    /// # Errors
    ///
    /// [`Refusal::InvalidRecordName`] if the keys are no
    /// [`valid_record_name`](crate::valid_record_name). Then [`Refusal::EqualRank`] if the rank
    /// equals the highest one that the pocket has accepted for this key.
    ///
    /// ```
    /// use libpachinko::{Board, Config, FakeClock, Payload, PublishOutcome, Refusal};
    ///
    /// let mut board = Board::start(Config::default(), FakeClock::new())?;
    /// let mut publish = |rank| board.publish("tenant/a", "k1", rank, Payload::new(vec![], None));
    /// assert_eq!(publish(1), Ok(PublishOutcome::Created));
    /// assert_eq!(publish(2), Ok(PublishOutcome::Superseded));
    /// assert_eq!(publish(2), Err(Refusal::EqualRank));
    /// assert_eq!(publish(1), Ok(PublishOutcome::Stale));
    /// # Ok::<(), libpachinko::ConfigError>(())
    /// ```
    pub fn publish(
        &mut self,
        pocket_key: &str,
        record_key: &str,
        rank: i64,
        payload: Payload,
    ) -> Result<PublishOutcome, Refusal> {
        check_record_name(pocket_key, record_key).map_err(Refusal::InvalidRecordName)?;
        let record = NewRecord::new(record_key.to_owned(), rank, payload);
        match self.pockets.get_mut(pocket_key) {
            None => self.create(pocket_key, record),
            Some(pocket) => {
                let published = pocket.publish(record, self.next_position);
                Ok(self.settle(pocket_key, published.map_err(refused)?))
            }
        }
    }

    fn create(
        &mut self,
        pocket_key: &str,
        record: NewRecord<Payload>,
    ) -> Result<PublishOutcome, Refusal> {
        let key = pocket_key.to_owned();
        // With `None` the pocket remembers the rank of every key.
        let created = Pocket::create(key.clone(), self.next_position, record, None);
        let created = created.map_err(refused)?;
        self.pockets.insert(key, created.pocket);
        self.spend(created.used);
        Ok(PublishOutcome::Created)
    }

    /// Does the board's part of a publish that a pocket accepted.
    fn settle(&mut self, pocket_key: &str, published: PocketPublished<Payload>) -> PublishOutcome {
        // This reads the clock, so it comes before any change to the board.
        let discard = published.shed.map(|shed| self.discard(pocket_key, shed));
        self.spend(published.used);
        if let Some(discard) = discard {
            self.latest = discard.shed_at;
            self.discards.push(discard);
        }
        match published.outcome {
            pocket::PublishOutcome::NewKey => PublishOutcome::NewKey,
            pocket::PublishOutcome::Stale => PublishOutcome::Stale,
            // The pocket has one more outcome, and its enum asks for a wildcard.
            _ => PublishOutcome::Superseded,
        }
    }

    /// Stamps a version that a pocket shed.
    fn discard(&self, pocket_key: &str, shed: ShedVersion<Payload>) -> Discard {
        let shed_at = self.clock.now().max(self.latest);
        Discard {
            pocket_key: pocket_key.to_owned(),
            key: shed.key,
            rank: shed.rank,
            payload: shed.payload,
            reason: shed.reason,
            shed_at,
            expires_at: shed_at.saturating_add(self.config.discard_ttl),
        }
    }

    /// Moves the counter on. It saturates only past the limit in the specification.
    fn spend(&mut self, used: u8) {
        self.next_position = self.next_position.saturating_add(i64::from(used));
    }

    /// Returns the board's time: the latest clock reading that it used, or the earliest time before
    /// the first one. It never goes back.
    ///
    /// ```
    /// use libpachinko::{Board, Config, FakeClock, earliest_timestamp};
    ///
    /// let board = Board::start(Config::default(), FakeClock::new())?;
    /// assert_eq!(board.latest(), earliest_timestamp());
    /// # Ok::<(), libpachinko::ConfigError>(())
    /// ```
    #[must_use]
    pub const fn latest(&self) -> Timestamp {
        self.latest
    }

    /// Returns the discards of the whole board, in the order they were made.
    ///
    /// That is no order of versions: the ranks give that. Nothing removes a discard yet, so one
    /// stays after its `expires_at`.
    ///
    /// ```
    /// use libpachinko::{Board, Config, FakeClock};
    ///
    /// let board = Board::start(Config::default(), FakeClock::new())?;
    /// assert_eq!(board.discards().count(), 0);
    /// # Ok::<(), libpachinko::ConfigError>(())
    /// ```
    pub fn discards(&self) -> impl Iterator<Item = &Discard> {
        self.discards.iter()
    }
}

#[cfg(feature = "testing")]
impl<C> Board<C> {
    /// Returns the next free number of the board's counter.
    ///
    /// ```
    /// use libpachinko::{Board, Config, FakeClock};
    ///
    /// let board = Board::start(Config::default(), FakeClock::new())?;
    /// assert_eq!(board.next_position(), 0);
    /// # Ok::<(), libpachinko::ConfigError>(())
    /// ```
    #[must_use]
    pub const fn next_position(&self) -> i64 {
        self.next_position
    }

    /// Returns the key of each pocket and its place in line, in the order of the keys.
    ///
    /// ```
    /// use libpachinko::{Board, Config, FakeClock, Payload};
    ///
    /// let mut board = Board::start(Config::default(), FakeClock::new())?;
    /// assert!(board.publish("tenant/a", "k1", 1, Payload::new(vec![], None)).is_ok());
    /// assert!(board.pocket_positions().eq([("tenant/a", Some(0))]));
    /// # Ok::<(), libpachinko::ConfigError>(())
    /// ```
    pub fn pocket_positions(&self) -> impl Iterator<Item = (&str, Option<i64>)> {
        let pockets = self.pockets.values();
        pockets.map(|pocket| (pocket.key(), pocket.position()))
    }
}

/// The two calls that a board makes on a pocket refuse an equal rank or a number out of range.
///
/// `docs/reference/spec-layer-map.md` rules out the second while `next_position` is at most
/// `2^63 - 3` before a publish. Past that the specification promises nothing, and this does not
/// panic.
const fn refused(_: pocket::Refusal) -> Refusal {
    Refusal::EqualRank
}
