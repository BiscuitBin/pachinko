//! Lease ids: the fencing token a batch names, the lease read exposes, and every
//! ack, nack, renew and release carries back (decision 0025).
//!
//! Drawing random startup bits is randomness, an effect the library never performs
//! itself (decision 0008). A [`Queue`](crate::Queue) is built with a
//! [`LeaseIds`] source; the `pachinko` service supplies one seeded once at start
//! from the operating system's random source (decision 0019 as superseded by
//! decision 0025), and tests supply [`CountingLeaseIds`], which shares the same
//! pure `UUIDv7` arithmetic with seed `0`.

use std::fmt::Debug;

use crate::error::LeaseIdError;
use crate::ids::LeaseId;
use crate::timestamp::Timestamp;

/// Largest 48-bit Unix-epoch millisecond timestamp a `UUIDv7` holds (`2^48 - 1`).
const MAX_TS_48: u128 = (1u128 << 48) - 1;
/// Largest 74-bit counter across `rand_a` (12 bits) and `rand_b` (62 bits).
const MAX_COUNTER_74: u128 = (1u128 << 74) - 1;
/// Mask for the 12-bit `rand_a` field.
const RAND_A_MASK: u128 = 0xfff;
/// Mask for the 62-bit `rand_b` field.
const RAND_B_MASK: u128 = (1u128 << 62) - 1;

/// Packs a 48-bit millisecond timestamp and a 74-bit counter into an RFC 9562
/// version 7 (`ver = 0b0111`), variant `0b10` UUID.
const fn compose_v7(ts_ms: u128, counter: u128) -> LeaseId {
    let rand_a = (counter >> 62) & RAND_A_MASK;
    let rand_b = counter & RAND_B_MASK;
    let bits = (ts_ms << 80) | (7u128 << 76) | (rand_a << 64) | (2u128 << 62) | rand_b;
    LeaseId::from_u128(bits)
}

/// Smallest `UUIDv7` stamped `ts_ms` strictly above `last`, if one exists, for any
/// 128-bit `last` whose top 48 bits equal `ts_ms`.
const fn smallest_v7_above_at(ts_ms: u128, last: u128) -> Option<LeaseId> {
    let ver = (last >> 76) & 0xf;
    if ver < 7 {
        return Some(compose_v7(ts_ms, 0));
    }
    if ver > 7 {
        return None;
    }
    let rand_a = (last >> 64) & RAND_A_MASK;
    let var = (last >> 62) & 0x3;
    let rand_b = last & RAND_B_MASK;
    match var {
        0 | 1 => Some(compose_v7(ts_ms, rand_a << 62)),
        2 => {
            let counter = (rand_a << 62) | rand_b;
            if counter < MAX_COUNTER_74 {
                Some(compose_v7(ts_ms, counter + 1))
            } else {
                None
            }
        }
        _ => {
            if rand_a < RAND_A_MASK {
                Some(compose_v7(ts_ms, (rand_a + 1) << 62))
            } else {
                None
            }
        }
    }
}

/// Computes the next strictly rising version 7 UUID for claim time `now` after
/// `last`, using one 74-bit counter over `rand_a || rand_b` reset at each new
/// encoded timestamp to `0 || seed (64 bits) || 0^9` (T50 layout L4, `r = 64,
/// z = 9`).
///
/// [`Queue`](crate::Queue) hands this function the claim's held time `at`
/// (`max(clock.now(), queue.latest)`, which is `granted_at`). The id's 48-bit
/// timestamp is `now` whenever `compose_v7(now, seed << 9) > last`. Otherwise it
/// keeps `last`'s timestamp with the smallest `UUIDv7` strictly above `last`, or
/// steps to `last_ts + 1` reset to `seed << 9` when no `UUIDv7` stamped
/// `last_ts` is above `last`.
///
/// # Errors
///
/// - [`LeaseIdError::TimestampOutOfRange`] when `now.as_millis() >= 2^48`.
/// - [`LeaseIdError::Exhausted`] when no version 7 UUID exists strictly above
///   `last` (`last` is at or above the largest version 7 UUID at `2^48 - 1`).
///
/// ```
/// use libpachinko::lease_ids::next_uuid_v7;
/// use libpachinko::{LeaseId, Timestamp};
///
/// let t = Timestamp::from_millis(1_000);
/// let first = next_uuid_v7(t, LeaseId::from_u128(0), 0x42)?;
/// let second = next_uuid_v7(t, first, 0x42)?;
/// assert!(first.is_uuid_v7());
/// assert!(second.is_uuid_v7());
/// assert!(second > first);
/// assert_eq!(first.as_u128() >> 80, 1_000);
/// assert_eq!(second.as_u128() - first.as_u128(), 1);
/// # Ok::<(), libpachinko::LeaseIdError>(())
/// ```
pub fn next_uuid_v7(now: Timestamp, last: LeaseId, seed: u64) -> Result<LeaseId, LeaseIdError> {
    let now_ms = u128::from(now.as_millis());
    if now_ms > MAX_TS_48 {
        return Err(LeaseIdError::TimestampOutOfRange(now));
    }
    let seed_74 = u128::from(seed) << 9;
    let last_bits = last.as_u128();
    let fresh = compose_v7(now_ms, seed_74);
    if fresh.as_u128() > last_bits {
        return Ok(fresh);
    }
    let last_ts = last_bits >> 80;
    if let Some(id) = smallest_v7_above_at(last_ts, last_bits) {
        return Ok(id);
    }
    if last_ts < MAX_TS_48 {
        return Ok(compose_v7(last_ts + 1, seed_74));
    }
    Err(LeaseIdError::Exhausted)
}

/// The source of lease ids. Every claim of a pocket asks for one.
///
/// [`Queue`](crate::Queue) hands [`LeaseIds::next`] the claim's held time `at`
/// (`max(clock.now(), queue.latest)`, which is `granted_at`) and its
/// `last_lease_id` (starting at `0`). A sound source returns a version 7 UUID
/// (`ver = 0b0111`, `var = 0b10`) strictly above `last`, stamped with that held
/// time (or `last`'s timestamp or the next where no version 7 UUID stamped with
/// it is above `last`), and performs no second clock read (decisions 0025 and
/// 0026). [`Queue`](crate::Queue) checks both `id > last` and `id.is_uuid_v7()`.
///
/// ```
/// use libpachinko::lease_ids::{CountingLeaseIds, LeaseIds};
/// use libpachinko::{LeaseId, Timestamp};
///
/// let ids = CountingLeaseIds::default();
/// let t = Timestamp::from_millis(500);
/// let first = ids.next(t, LeaseId::from_u128(0))?;
/// assert!(first.is_uuid_v7());
/// assert_eq!(first.as_u128() >> 80, 500);
/// # Ok::<(), libpachinko::LeaseIdError>(())
/// ```
pub trait LeaseIds: Clone + Debug + Send + Sync + 'static {
    /// The next version 7 UUID lease id for the claim's held time `now`
    /// (`at = max(clock.now(), queue.latest)`, which is `granted_at`), strictly
    /// above `last` (`LeaseId::from_u128(0)` before any grant).
    ///
    /// # Errors
    ///
    /// - [`LeaseIdError::TimestampOutOfRange`] when `now` does not fit 48 bits.
    /// - [`LeaseIdError::Exhausted`] when no version 7 UUID exists above `last`.
    ///
    /// ```
    /// use libpachinko::lease_ids::{CountingLeaseIds, LeaseIds};
    /// use libpachinko::{LeaseId, Timestamp};
    ///
    /// let ids = CountingLeaseIds::default();
    /// let t = Timestamp::from_millis(1);
    /// let first = ids.next(t, LeaseId::from_u128(0))?;
    /// let second = ids.next(t, first)?;
    /// assert!(second > first);
    /// # Ok::<(), libpachinko::LeaseIdError>(())
    /// ```
    fn next(&self, now: Timestamp, last: LeaseId) -> Result<LeaseId, LeaseIdError>;
}

/// The deterministic fake lease-id source: [`next_uuid_v7`] with seed `0` and no
/// random draw.
///
/// At each new encoded millisecond `ts`, the 74-bit counter starts at `0` and
/// counts up by 1 within that millisecond; when the held time `now` handed in is
/// behind `last`'s timestamp (after a stepped id), it keeps `last`'s timestamp
/// and increments the counter, stepping to `last_ts + 1` only when all 74
/// counter bits are `1`. Because `Queue` owns `last_lease_id`,
/// `CountingLeaseIds` holds no mutable state.
///
/// ```
/// use libpachinko::lease_ids::{CountingLeaseIds, LeaseIds};
/// use libpachinko::{LeaseId, Timestamp};
///
/// let ids = CountingLeaseIds::default();
/// let t = Timestamp::from_millis(10);
/// let first = ids.next(t, LeaseId::from_u128(0))?;
/// let second = ids.next(t, first)?;
/// assert_eq!(first.as_u128() >> 80, 10);
/// assert_eq!(second.as_u128() - first.as_u128(), 1);
/// # Ok::<(), libpachinko::LeaseIdError>(())
/// ```
#[derive(Clone, Debug, Default)]
#[non_exhaustive]
pub struct CountingLeaseIds {}

impl LeaseIds for CountingLeaseIds {
    fn next(&self, now: Timestamp, last: LeaseId) -> Result<LeaseId, LeaseIdError> {
        next_uuid_v7(now, last, 0)
    }
}

#[cfg(test)]
mod tests {
    use super::{
        CountingLeaseIds, LeaseIds, MAX_COUNTER_74, MAX_TS_48, RAND_A_MASK, RAND_B_MASK,
        compose_v7, next_uuid_v7,
    };
    use crate::error::LeaseIdError;
    use crate::ids::LeaseId;
    use crate::timestamp::Timestamp;

    #[test]
    fn counting_source_starts_at_zero_per_tick_and_rises_within_a_tick() {
        let ids = CountingLeaseIds::default();
        let zero = LeaseId::from_u128(0);
        let at_epoch = ids.next(Timestamp::from_millis(0), zero).unwrap();
        assert_eq!(at_epoch, compose_v7(0, 0));
        assert!(at_epoch.is_uuid_v7());
        assert!(at_epoch > zero);

        let t1 = Timestamp::from_millis(1_000);
        let a = ids.next(t1, at_epoch).unwrap();
        let b = ids.next(t1, a).unwrap();
        let c = ids.next(t1, b).unwrap();
        assert_eq!(
            [a, b, c],
            [
                compose_v7(1_000, 0),
                compose_v7(1_000, 1),
                compose_v7(1_000, 2)
            ]
        );

        // Clock moves back behind last_ts: stays at last_ts and increments counter.
        let back = ids.next(Timestamp::from_millis(500), c).unwrap();
        assert_eq!(back, compose_v7(1_000, 3));

        // New higher tick resets the counter to 0.
        let next_tick = ids.next(Timestamp::from_millis(1_001), back).unwrap();
        assert_eq!(next_tick, compose_v7(1_001, 0));
    }

    #[test]
    fn seeded_l4_layout_places_guard_random_and_zero_low_bits_and_carries() {
        let seed: u64 = 0xfedc_ba98_7654_3210;
        let t = Timestamp::from_millis(0x017f_22e2_79b0);
        let first = next_uuid_v7(t, LeaseId::from_u128(0), seed).unwrap();
        let bits = first.as_u128();
        assert!(first.is_uuid_v7());
        assert_eq!(bits >> 80, 0x017f_22e2_79b0);
        // Bit 52 (MSB of rand_a, bit 75 from LSB) is the zero rollover guard.
        assert_eq!((bits >> 75) & 1, 0, "leftmost guard bit is 0");
        // rand_a low 11 bits hold upper 11 bits of seed.
        assert_eq!((bits >> 64) & 0x7ff, u128::from(seed >> 53));
        // rand_b upper 53 bits hold lower 53 bits of seed; low 9 bits are 0.
        assert_eq!(
            (bits >> 9) & ((1u128 << 53) - 1),
            u128::from(seed) & ((1u128 << 53) - 1)
        );
        assert_eq!(bits & 0x1ff, 0, "low 9 bits start at 0");

        // 512th grant (offset 511) stays inside the 9 zero bits; 513th carries into bit 9.
        let grant_512 = compose_v7(u128::from(t.as_millis()), (u128::from(seed) << 9) + 511);
        let grant_513 = next_uuid_v7(t, grant_512, seed).unwrap();
        assert_eq!(
            grant_513,
            compose_v7(u128::from(t.as_millis()), (u128::from(seed) + 1) << 9)
        );

        // Max u64 seed still keeps guard bit 0.
        let max_seed_first = next_uuid_v7(t, LeaseId::from_u128(0), u64::MAX).unwrap();
        assert_eq!((max_seed_first.as_u128() >> 75) & 1, 0);
        assert_eq!(max_seed_first.as_u128() & 0x1ff, 0);
    }

    #[test]
    fn counter_carries_across_variant_and_rolls_timestamp_only_when_full() {
        let t = Timestamp::from_millis(42);
        let seed: u64 = 0x1234;
        // Carry from rand_b = all 1s into rand_a + 1 while keeping var = 0b10.
        let before_var_carry = compose_v7(42, (5u128 << 62) | RAND_B_MASK);
        let after_var_carry = next_uuid_v7(t, before_var_carry, seed).unwrap();
        assert_eq!(after_var_carry, compose_v7(42, 6u128 << 62));
        assert!(after_var_carry.is_uuid_v7());

        // One below MAX_COUNTER_74 still stays at T.
        let one_below = compose_v7(42, MAX_COUNTER_74 - 1);
        let at_max = next_uuid_v7(t, one_below, seed).unwrap();
        assert_eq!(at_max, compose_v7(42, MAX_COUNTER_74));

        // All 74 counter bits 1 rolls to T + 1 reset to seed << 9.
        let rolled = next_uuid_v7(t, at_max, seed).unwrap();
        assert_eq!(rolled, compose_v7(43, u128::from(seed) << 9));
    }

    #[test]
    fn out_of_range_timestamp_and_end_of_ids_return_their_errors() {
        let over = Timestamp::from_millis(1u64 << 48);
        assert_eq!(
            next_uuid_v7(over, LeaseId::from_u128(0), 0),
            Err(LeaseIdError::TimestampOutOfRange(over))
        );
        let max_u64 = Timestamp::from_millis(u64::MAX);
        assert_eq!(
            next_uuid_v7(max_u64, LeaseId::from_u128(0), 0),
            Err(LeaseIdError::TimestampOutOfRange(max_u64))
        );

        let max_ts = Timestamp::from_millis(u64::try_from(MAX_TS_48).unwrap());
        let max_v7 = compose_v7(MAX_TS_48, MAX_COUNTER_74);
        assert_eq!(
            next_uuid_v7(max_ts, max_v7, 0),
            Err(LeaseIdError::Exhausted)
        );
        assert_eq!(
            next_uuid_v7(Timestamp::from_millis(1), max_v7, 0x99),
            Err(LeaseIdError::Exhausted)
        );
        // All-ones u128::MAX also has no UUIDv7 above it.
        assert_eq!(
            next_uuid_v7(max_ts, LeaseId::from_u128(u128::MAX), 0),
            Err(LeaseIdError::Exhausted)
        );
    }

    #[test]
    fn non_canonical_last_inputs_produce_the_smallest_higher_uuid_v7() {
        let t_val: u128 = 1_000;
        let t = Timestamp::from_millis(1_000);
        let earlier = Timestamp::from_millis(500);
        let seed: u64 = 7;

        // var = 0b11 with rand_a < 0xfff carries across variant into rand_a + 1, rand_b = 0.
        let var11_low =
            LeaseId::from_u128((t_val << 80) | (7u128 << 76) | (1u128 << 64) | (3u128 << 62));
        let next = next_uuid_v7(t, var11_low, seed).unwrap();
        assert_eq!(next, compose_v7(t_val, 2u128 << 62));
        assert!(next > var11_low && next.is_uuid_v7());

        // var = 0b11 with rand_a = 0xfff leaves no UUIDv7 at T, so steps to T + 1 (or Exhausted at MAX_TS_48).
        let var11_top =
            LeaseId::from_u128((t_val << 80) | (7u128 << 76) | (RAND_A_MASK << 64) | (3u128 << 62));
        assert_eq!(
            next_uuid_v7(t, var11_top, seed),
            Ok(compose_v7(t_val + 1, u128::from(seed) << 9))
        );
        let var11_max_ts = LeaseId::from_u128(
            (MAX_TS_48 << 80) | (7u128 << 76) | (RAND_A_MASK << 64) | (3u128 << 62),
        );
        assert_eq!(
            next_uuid_v7(t, var11_max_ts, seed),
            Err(LeaseIdError::Exhausted)
        );

        // var < 0b10 (0b00 or 0b01) with ver = 7 stays at same rand_a with var = 0b10, rand_b = 0.
        let var01 = LeaseId::from_u128(
            (t_val << 80) | (7u128 << 76) | (5u128 << 64) | (1u128 << 62) | RAND_B_MASK,
        );
        assert_eq!(
            next_uuid_v7(earlier, var01, seed),
            Ok(compose_v7(t_val, 5u128 << 62))
        );

        // ver > 7 at T leaves no UUIDv7 at T, so steps to T + 1 (or Exhausted at MAX_TS_48).
        let ver8 = LeaseId::from_u128((t_val << 80) | (8u128 << 76) | (2u128 << 62));
        assert_eq!(
            next_uuid_v7(t, ver8, seed),
            Ok(compose_v7(t_val + 1, u128::from(seed) << 9))
        );
        let ver8_max_ts = LeaseId::from_u128((MAX_TS_48 << 80) | (8u128 << 76) | (2u128 << 62));
        assert_eq!(
            next_uuid_v7(t, ver8_max_ts, seed),
            Err(LeaseIdError::Exhausted)
        );

        // ver < 7 at T: at now == T, fresh(T, seed) > last; at now < T, smallest v7 at T is counter 0.
        let ver4 = LeaseId::from_u128((t_val << 80) | (4u128 << 76) | (2u128 << 62) | 0xabc);
        assert_eq!(
            next_uuid_v7(t, ver4, seed),
            Ok(compose_v7(t_val, u128::from(seed) << 9))
        );
        assert_eq!(next_uuid_v7(earlier, ver4, seed), Ok(compose_v7(t_val, 0)));
    }
}
