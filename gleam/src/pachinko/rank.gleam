//// A rank: the publisher's order between the versions of one key.
//// docs/specs/pachinko.allium, Vocabulary, "Rank".

/// A Gleam integer has no bound, so what takes one from outside asks
/// `valid_rank` first.
pub type Rank =
  Int

const lowest = -9_223_372_036_854_775_808

const highest = 9_223_372_036_854_775_807

/// Whether the integer fits in signed 64 bits.
pub fn valid_rank(rank: Rank) -> Bool {
  rank >= lowest && rank <= highest
}
