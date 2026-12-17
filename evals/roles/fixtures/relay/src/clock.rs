//! The logical clock of one request.
//!
//! Nothing in the router sleeps. A request starts at its scripted arrival time
//! and the clock moves only when the retry engine waits.

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Clock {
    now: u64,
}

impl Clock {
    pub fn starting_at(now: u64) -> Clock {
        Clock { now }
    }

    pub fn now(&self) -> u64 {
        self.now
    }

    pub fn advance(&mut self, ms: u64) {
        self.now += ms;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn advances() {
        let mut c = Clock::starting_at(10);
        c.advance(5);
        assert_eq!(c.now(), 15);
    }
}
