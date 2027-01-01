//! One store of remembered ranks for both pockets.

use std::collections::BTreeMap;

#[derive(Clone, Debug, Default)]
pub struct Store(BTreeMap<(usize, String), i64>);

impl Store {
    pub fn last_rank(&self, pocket: usize, key: &str) -> Option<i64> {
        self.0.get(&(pocket, key.to_owned())).copied()
    }

    pub fn remember(&mut self, pocket: usize, key: &str, rank: i64) {
        self.0.insert((pocket, key.to_owned()), rank);
    }

    pub fn count(&self, pocket: usize) -> usize {
        self.0.keys().filter(|(of, _)| *of == pocket).count()
    }
}
