//! The board.

use std::collections::BTreeMap;

use pocket::{NewRecord, Pocket, ShedVersion};

use crate::clock::{Clock, Timestamp, earliest_timestamp};
use crate::config::{Config, ConfigError};
use crate::publish::{Discard, Payload, PublishOutcome, Refusal};
use crate::record_name;

/// What a pocket answers to a publish: the outcome, how many numbers it used, and what it shed.
type Answer = (PublishOutcome, u8, Option<ShedVersion<Payload>>);

/// The board of one deployment: pockets of records, and the versions that lost on rank.
///
/// A clone is a board of its own, with a clone of the clock.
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
    /// The next free number. Pockets and records take their places from this one counter.
    next_position: i64,
    latest: Timestamp,
    pockets: BTreeMap<String, Pocket<Payload>>,
    /// In the order they were made.
    discards: Vec<Discard>,
}

impl<C: Clock> Board<C> {
    /// Starts a deployment, with an empty board. This does not read the clock.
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
    /// A higher rank takes the place of the record's version, and a lower one is stale. The version
    /// that loses becomes a discard. Only then is the clock read.
    ///
    /// # Errors
    ///
    /// [`Refusal::InvalidRecordName`] if the keys are no
    /// [`valid_record_name`](crate::valid_record_name). Then [`Refusal::EqualRank`] if the rank
    /// equals the highest one that the pocket accepted for this key.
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
        record_name::check(pocket_key, record_key).map_err(Refusal::InvalidRecordName)?;
        let record = NewRecord::new(record_key.to_owned(), rank, payload);
        // The two calls refuse an equal rank or a number out of range. Number 2^63 - 3 and those
        // below it are never out of range (docs/reference/spec-layer-map.md). Above it the
        // specification promises nothing, and this does not panic.
        let answer = self.call_pocket(pocket_key, record);
        let (outcome, used, shed) = answer.map_err(|_| Refusal::EqualRank)?;
        // The pocket has changed by now, and nothing below is refused. The clock comes first: one that
        // panics, which is a defect, leaves the three fields below as they were.
        let discard = shed.map(|shed| self.discard(pocket_key, shed));
        self.next_position = self.next_position.saturating_add(i64::from(used));
        if let Some(discard) = discard {
            self.latest = discard.shed_at;
            self.discards.push(discard);
        }
        Ok(outcome)
    }

    /// Publishes to a pocket, or makes it. A refusal changes nothing.
    fn call_pocket(
        &mut self,
        pocket_key: &str,
        record: NewRecord<Payload>,
    ) -> Result<Answer, pocket::Refusal> {
        let number = self.next_position;
        let Some(pocket) = self.pockets.get_mut(pocket_key) else {
            let key = pocket_key.to_owned();
            // `None` is the memory that keeps the rank of every key.
            let created = Pocket::create(key.clone(), number, record, None)?;
            self.pockets.insert(key, created.pocket);
            return Ok((PublishOutcome::Created, created.used, None));
        };
        let published = pocket.publish(record, number)?;
        let outcome = match published.outcome {
            pocket::PublishOutcome::NewKey => PublishOutcome::NewKey,
            pocket::PublishOutcome::Stale => PublishOutcome::Stale,
            // There is one more, and its enum asks for a wildcard.
            _ => PublishOutcome::Superseded,
        };
        Ok((outcome, published.used, published.shed))
    }

    /// Stamps a version that was shed just now.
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
}

impl<C> Board<C> {
    /// Returns the board's time: the latest clock reading that it used, or the earliest time if it
    /// used none. It never goes back.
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
    /// That is not the order of their versions, which the ranks give. Nothing removes a discard yet,
    /// so one stays after its `expires_at`.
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

    /// Returns the next free number of the board's counter.
    ///
    /// ```
    /// use libpachinko::{Board, Config, FakeClock};
    ///
    /// let board = Board::start(Config::default(), FakeClock::new())?;
    /// assert_eq!(board.next_position(), 0);
    /// # Ok::<(), libpachinko::ConfigError>(())
    /// ```
    #[cfg(feature = "testing")]
    #[must_use]
    pub const fn next_position(&self) -> i64 {
        self.next_position
    }

    /// Returns the key and the position of each pocket, in the order of the keys.
    ///
    /// ```
    /// use libpachinko::{Board, Config, FakeClock, Payload};
    ///
    /// let mut board = Board::start(Config::default(), FakeClock::new())?;
    /// assert!(board.publish("tenant/a", "k1", 1, Payload::new(vec![], None)).is_ok());
    /// assert!(board.pocket_positions().eq([("tenant/a", Some(0))]));
    /// # Ok::<(), libpachinko::ConfigError>(())
    /// ```
    #[cfg(feature = "testing")]
    pub fn pocket_positions(&self) -> impl Iterator<Item = (&str, Option<i64>)> {
        let pockets = self.pockets.values();
        pockets.map(|pocket| (pocket.key(), pocket.position()))
    }
}
