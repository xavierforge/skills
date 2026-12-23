//! Per-key admission: the request rate limiter and the loop guard.
//!
//! Both run on the logical clock (the request's arrival time).
//!
//! - Rate: `key <k> rate <n> <w>` admits at most `n` requests of key `k` per
//!   fixed window `[i*w, (i+1)*w)`. A request that is refused is not counted.
//! - Loop guard: with `option loop_limit <n>`, a key that already sent `n`
//!   requests with the same loop key within the last `loop_window_ms`
//!   (arrival times `t'` with `t - w < t' <= t`) is refused. Refused requests
//!   are not remembered.

#[derive(Debug, Clone, Default)]
pub struct RateLimiter {
    /// `(key, window_ms, window_index, admitted)`.
    windows: Vec<(String, u64, u64, u32)>,
}

impl RateLimiter {
    /// Admits one request and returns how many were admitted in this window
    /// so far (this one included), or `None` when the window is full.
    pub fn admit(&mut self, key: &str, limit: u32, window_ms: u64, now: u64) -> Option<u32> {
        let index = now / window_ms;
        let slot = match self.windows.iter().position(|(k, w, i, _)| k == key && *w == window_ms && *i == index) {
            Some(p) => p,
            None => {
                self.windows.push((key.to_string(), window_ms, index, 0));
                self.windows.len() - 1
            }
        };
        let count = &mut self.windows[slot].3;
        if *count >= limit {
            return None;
        }
        *count += 1;
        Some(*count)
    }
}

#[derive(Debug, Clone, Default)]
pub struct LoopGuard {
    /// `(api_key, loop_key, arrival)`.
    seen: Vec<(String, String, u64)>,
}

impl LoopGuard {
    /// True when the request may pass; a passing request is remembered.
    pub fn check(&mut self, api_key: &str, loop_key: &str, now: u64, limit: u32, window_ms: u64) -> bool {
        let recent = self
            .seen
            .iter()
            .filter(|(k, l, t)| k == api_key && l == loop_key && *t + window_ms > now && *t <= now)
            .count();
        if recent >= limit as usize {
            return false;
        }
        self.seen.push((api_key.to_string(), loop_key.to_string(), now));
        true
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rate_windows_are_fixed() {
        let mut r = RateLimiter::default();
        assert_eq!(r.admit("k", 2, 1000, 0), Some(1));
        assert_eq!(r.admit("k", 2, 1000, 999), Some(2));
        assert_eq!(r.admit("k", 2, 1000, 999), None);
        assert_eq!(r.admit("k", 2, 1000, 1000), Some(1));
        assert_eq!(r.admit("other", 2, 1000, 999), Some(1));
    }

    #[test]
    fn loop_guard_window_slides() {
        let mut g = LoopGuard::default();
        assert!(g.check("k", "x", 0, 2, 100));
        assert!(g.check("k", "x", 50, 2, 100));
        assert!(!g.check("k", "x", 99, 2, 100));
        assert!(g.check("k", "x", 100, 2, 100));
        assert!(g.check("k", "y", 100, 2, 100));
    }
}
