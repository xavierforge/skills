//! Token accounting per API key.
//!
//! Usage is tracked for every key, with or without a `tokens` limit, so a
//! limit added later in a session counts what the key already used.
//!
//! Invariant: each logical request charges its key at most once, and the
//! amount is exactly the usage the client was given: the body `usage` of a
//! 200 from upstream, the partial usage of a stream that broke after the
//! client received chunks, and nothing for cache hits, stale replies and
//! failures that delivered nothing. Retries and fallbacks never add to the
//! charge. `session::settle` is the only caller of `Ledger::charge`.

#[derive(Debug, Clone, Default)]
pub struct Ledger {
    used: Vec<(String, u64)>,
}

impl Ledger {
    pub fn used(&self, key: &str) -> u64 {
        self.used.iter().find(|(k, _)| k == key).map(|(_, u)| *u).unwrap_or(0)
    }

    /// Adds `tokens` to the key's usage and returns the new total.
    pub fn charge(&mut self, key: &str, tokens: u64) -> u64 {
        match self.used.iter_mut().find(|(k, _)| k == key) {
            Some(slot) => {
                slot.1 += tokens;
                slot.1
            }
            None => {
                self.used.push((key.to_string(), tokens));
                tokens
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn charges_accumulate_per_key() {
        let mut l = Ledger::default();
        assert_eq!(l.charge("a", 5), 5);
        assert_eq!(l.charge("a", 3), 8);
        assert_eq!(l.used("b"), 0);
    }
}
