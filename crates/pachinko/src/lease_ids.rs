//! The real lease-id source: [`libpachinko::lease_ids::LeaseIds`] producing
//! strictly rising RFC 9562 version 7 UUIDs seeded once at start from the
//! operating system's random source (decisions 0008, 0019 and 0025).

use libpachinko::lease_ids::{LeaseIds, next_uuid_v7};
use libpachinko::{LeaseId, LeaseIdError, Timestamp};

use crate::ServeError;

/// Version 7 UUID lease ids seeded once at start from the operating system's
/// random source (layout L4, `r = 64, z = 9`).
///
/// The 74 variable bits (`rand_a` 12 bits, `rand_b` 62 bits, around `var = 0b10`)
/// form one `+1` counter reset at each new encoded millisecond to
/// `0 (guard bit) || rand_64 (64 startup bits) || 0^9` (`seed << 9`). Two runs
/// started with no log between them keep disjoint id sets up to 512 grants per
/// shared encoded millisecond unless their 64-bit startup draws collide, and
/// collide with probability 0 across disjoint encoded timestamps. No random draw
/// occurs after start, and `Queue` hands [`LeaseIds::next`] the claim's held
/// time `at` (`max(clock.now(), queue.latest)`, which is `granted_at`) and
/// `last_lease_id`, so `UuidV7LeaseIds` is stateless across calls.
///
/// ```
/// use libpachinko::lease_ids::LeaseIds;
/// use libpachinko::{LeaseId, Timestamp};
///
/// let ids = pachinko::UuidV7LeaseIds::new()?;
/// let now = Timestamp::from_millis(1_645_557_742_000);
/// let first = ids.next(now, LeaseId::from_u128(0))?;
/// let second = ids.next(now, first)?;
/// assert!(first.is_uuid_v7());
/// assert!(second > first);
/// assert_eq!(first.to_string().len(), 36);
/// # Ok::<(), Box<dyn std::error::Error>>(())
/// ```
#[derive(Clone, Copy, Debug)]
#[non_exhaustive]
pub struct UuidV7LeaseIds {
    seed: u64,
}

impl UuidV7LeaseIds {
    /// Draws 64 random startup bits from the operating system's random source.
    ///
    /// # Errors
    ///
    /// [`ServeError::RandomSource`] when the random source fails; the service then
    /// refuses to start rather than fall back to a zero seed.
    ///
    /// ```
    /// use libpachinko::lease_ids::LeaseIds;
    /// use libpachinko::{LeaseId, Timestamp};
    ///
    /// let ids = pachinko::UuidV7LeaseIds::new()?;
    /// let first = ids.next(Timestamp::from_millis(1_000), LeaseId::from_u128(0))?;
    /// assert!(first.is_uuid_v7());
    /// assert_eq!(first.as_u128() >> 80, 1_000);
    /// # Ok::<(), Box<dyn std::error::Error>>(())
    /// ```
    pub fn new() -> Result<Self, ServeError> {
        Self::drawn(getrandom::u64())
    }

    /// The source over the 64-bit startup `draw`.
    fn drawn(draw: Result<u64, getrandom::Error>) -> Result<Self, ServeError> {
        let seed = draw.map_err(|error| ServeError::RandomSource(error.to_string()))?;
        Ok(Self { seed })
    }

    /// A deterministic source with startup seed `seed`, for unit tests.
    #[cfg(test)]
    pub(crate) const fn seeded(seed: u64) -> Self {
        Self { seed }
    }
}

impl LeaseIds for UuidV7LeaseIds {
    fn next(&self, now: Timestamp, last: LeaseId) -> Result<LeaseId, LeaseIdError> {
        next_uuid_v7(now, last, self.seed)
    }
}

#[cfg(test)]
mod tests {
    use libpachinko::lease_ids::LeaseIds;
    use libpachinko::{LeaseId, LeaseIdError, Timestamp};

    use super::UuidV7LeaseIds;
    use crate::ServeError;

    const MAX_TS_48: u64 = (1u64 << 48) - 1;

    const fn v7_bits(ts_ms: u64, counter: u128) -> u128 {
        ((ts_ms as u128) << 80)
            | (7u128 << 76)
            | (((counter >> 62) & 0xfff) << 64)
            | (2u128 << 62)
            | (counter & ((1u128 << 62) - 1))
    }

    #[test]
    fn new_produces_rising_uuid_v7_ids_in_hyphenated_wire_form() {
        let ids = UuidV7LeaseIds::new().unwrap();
        let now = Timestamp::from_millis(1_700_000_000_000);
        let first = ids.next(now, LeaseId::from_u128(0)).unwrap();
        let second = ids.next(now, first).unwrap();
        assert!(first.is_uuid_v7());
        assert!(second.is_uuid_v7());
        assert!(second > first);
        assert_eq!(second.as_u128() - first.as_u128(), 1);
        let text = first.to_string();
        assert_eq!(text.len(), 36);
        assert_eq!(text.parse::<LeaseId>(), Ok(first));
    }

    #[test]
    fn seeded_source_pins_l4_bits_carry_rollback_and_rollover() {
        let seed: u64 = 0xdead_beef_cafe_babe;
        let ids = UuidV7LeaseIds::seeded(seed);
        let t = Timestamp::from_millis(0x017f_22e2_79b0);

        let first = ids.next(t, LeaseId::from_u128(0)).unwrap();
        let bits = first.as_u128();
        assert!(first.is_uuid_v7());
        assert_eq!(bits >> 80, 0x017f_22e2_79b0);
        assert_eq!((bits >> 75) & 1, 0, "guard bit is 0");
        assert_eq!((bits >> 64) & 0x7ff, u128::from(seed >> 53));
        assert_eq!(
            (bits >> 9) & ((1u128 << 53) - 1),
            u128::from(seed) & ((1u128 << 53) - 1)
        );
        assert_eq!(bits & 0x1ff, 0, "low 9 counter bits start at 0");

        // Clock behind last_ts keeps last_ts and increments by 1.
        let back = ids.next(Timestamp::from_millis(100), first).unwrap();
        assert_eq!(back.as_u128(), first.as_u128() + 1);

        // 512th grant stays inside the low 9 bits; 513th carries into bit 9 (seed + 1).
        let at_511 = LeaseId::from_u128(v7_bits(t.as_millis(), (u128::from(seed) << 9) + 511));
        let grant_513 = ids.next(t, at_511).unwrap();
        assert_eq!(
            grant_513,
            LeaseId::from_u128(v7_bits(t.as_millis(), (u128::from(seed) + 1) << 9))
        );

        // New higher tick reloads seed << 9.
        let later = Timestamp::from_millis(t.as_millis() + 1);
        let fresh = ids.next(later, grant_513).unwrap();
        assert_eq!(
            fresh,
            LeaseId::from_u128(v7_bits(later.as_millis(), u128::from(seed) << 9))
        );

        // Full 74-bit counter at T steps to T + 1 reloaded to seed << 9.
        let full = LeaseId::from_u128(v7_bits(t.as_millis(), (1u128 << 74) - 1));
        let rolled = ids.next(t, full).unwrap();
        assert_eq!(
            rolled,
            LeaseId::from_u128(v7_bits(t.as_millis() + 1, u128::from(seed) << 9))
        );
    }

    #[test]
    fn boundary_errors_report_out_of_range_and_exhausted() {
        let ids = UuidV7LeaseIds::seeded(1);
        let over = Timestamp::from_millis(1u64 << 48);
        assert_eq!(
            ids.next(over, LeaseId::from_u128(0)),
            Err(LeaseIdError::TimestampOutOfRange(over))
        );
        let max_v7 = LeaseId::from_u128(v7_bits(MAX_TS_48, (1u128 << 74) - 1));
        assert_eq!(
            ids.next(Timestamp::from_millis(MAX_TS_48), max_v7),
            Err(LeaseIdError::Exhausted)
        );
    }

    #[test]
    fn a_failed_random_source_refuses_to_start() {
        let refused = UuidV7LeaseIds::drawn(Err(getrandom::Error::UNSUPPORTED));
        assert!(
            matches!(refused, Err(ServeError::RandomSource(_))),
            "{refused:?}"
        );
    }
}
