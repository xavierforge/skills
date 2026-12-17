//! Response cache on the logical clock.
//!
//! An entry is stored when a request completes, at the logical time it
//! completes (its arrival time plus any wait), and expires `cache_ttl_ms`
//! later, using the TTL in force when it was stored. An entry is fresh for a
//! lookup at time `now` when `stored_at <= now < expires_at`. An expired entry
//! can still be served by stale-if-error while `now < expires_at + stale_if_error_ms`.
//!
//! Only complete replies are stored. The cache holds one entry per key; a new
//! store under the same key replaces the old entry.

use crate::upstream::Usage;

#[derive(Debug, Clone, PartialEq)]
pub struct Entry {
    pub stored_at: u64,
    pub expires_at: u64,
    pub provider: String,
    pub chunks: Vec<String>,
    pub usage: Usage,
}

impl Entry {
    pub fn age(&self, now: u64) -> u64 {
        now.saturating_sub(self.stored_at)
    }
}

#[derive(Debug, Clone, Default)]
pub struct Cache {
    entries: Vec<(String, Entry)>,
}

impl Cache {
    fn find(&self, key: &str) -> Option<&Entry> {
        self.entries.iter().find(|(k, _)| k == key).map(|(_, e)| e)
    }

    /// The fresh entry for `key` at `now`.
    pub fn lookup(&self, key: &str, now: u64) -> Option<&Entry> {
        self.find(key).filter(|e| e.stored_at <= now && now < e.expires_at)
    }

    /// The expired entry for `key` that may still be served at `now`.
    pub fn lookup_stale(&self, key: &str, now: u64, grace_ms: u64) -> Option<&Entry> {
        self.find(key).filter(|e| e.expires_at <= now && now < e.expires_at + grace_ms)
    }

    pub fn store(&mut self, key: &str, entry: Entry) {
        match self.entries.iter_mut().find(|(k, _)| k == key) {
            Some(slot) => slot.1 = entry,
            None => self.entries.push((key.to_string(), entry)),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn entry(stored_at: u64, ttl: u64) -> Entry {
        Entry { stored_at, expires_at: stored_at + ttl, provider: "alpha".into(), chunks: vec!["x".into()], usage: Usage::default() }
    }

    #[test]
    fn fresh_window_is_half_open() {
        let mut c = Cache::default();
        c.store("k", entry(100, 50));
        assert!(c.lookup("k", 99).is_none());
        assert!(c.lookup("k", 100).is_some());
        assert!(c.lookup("k", 149).is_some());
        assert!(c.lookup("k", 150).is_none());
    }

    #[test]
    fn stale_window_follows_expiry() {
        let mut c = Cache::default();
        c.store("k", entry(0, 10));
        assert!(c.lookup_stale("k", 9, 5).is_none());
        assert!(c.lookup_stale("k", 10, 5).is_some());
        assert!(c.lookup_stale("k", 15, 5).is_none());
    }

    #[test]
    fn store_replaces() {
        let mut c = Cache::default();
        c.store("k", entry(0, 10));
        c.store("k", entry(5, 100));
        assert_eq!(c.lookup("k", 50).unwrap().stored_at, 5);
    }
}
