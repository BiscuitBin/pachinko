import pachinko/rank

// Bounds from docs/specs/pachinko.allium, Vocabulary, "Rank".

pub fn a_rank_holds_every_signed_64_bit_integer_test() -> Nil {
  assert rank.valid_rank(-9_223_372_036_854_775_808)
  assert rank.valid_rank(-1)
  assert rank.valid_rank(0)
  assert rank.valid_rank(9_007_199_254_740_993)
  assert rank.valid_rank(9_223_372_036_854_775_807)
}

pub fn a_rank_outside_64_bits_is_not_valid_test() -> Nil {
  assert !rank.valid_rank(-9_223_372_036_854_775_809)
  assert !rank.valid_rank(9_223_372_036_854_775_808)
  assert !rank.valid_rank(-18_446_744_073_709_551_616)
  assert !rank.valid_rank(18_446_744_073_709_551_616)
}
