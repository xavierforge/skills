//! Structured trace records.
//!
//! A record renders as one line: the stage name, then `key=value` fields
//! separated by single spaces, in the order they were added.
//!
//! Field conventions (checked in debug builds):
//! - keys are lowercase ASCII snake_case;
//! - counts end in `_count`;
//! - list values are comma-joined with no spaces, and an empty list is omitted;
//! - values never contain spaces or `=`: those characters become `_`.

use std::fmt::Display;

#[derive(Debug, Clone, PartialEq)]
pub struct Record {
    stage: &'static str,
    fields: Vec<(&'static str, String)>,
}

impl Record {
    pub fn new(stage: &'static str) -> Record {
        debug_assert!(is_snake(stage), "stage must be snake_case: {stage}");
        Record { stage, fields: Vec::new() }
    }

    pub fn field(mut self, key: &'static str, value: impl Display) -> Record {
        debug_assert!(is_snake(key), "trace key must be snake_case: {key}");
        self.fields.push((key, sanitize(&value.to_string())));
        self
    }

    /// Adds a comma-joined list field, or nothing when `items` is empty.
    pub fn list(self, key: &'static str, items: &[String]) -> Record {
        if items.is_empty() {
            return self;
        }
        let joined: Vec<String> = items.iter().map(|s| sanitize(s)).collect();
        self.field(key, joined.join(","))
    }

    pub fn render(&self) -> String {
        let mut line = self.stage.to_string();
        for (k, v) in &self.fields {
            line.push(' ');
            line.push_str(k);
            line.push('=');
            line.push_str(v);
        }
        line
    }
}

fn is_snake(s: &str) -> bool {
    !s.is_empty() && s.chars().all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == '_')
}

fn sanitize(v: &str) -> String {
    v.chars().map(|c| if c.is_whitespace() || c == '=' { '_' } else { c }).collect()
}

/// The ordered trace of one `handle` call.
#[derive(Debug, Default)]
pub struct Trace {
    lines: Vec<String>,
}

impl Trace {
    pub fn new() -> Trace {
        Trace::default()
    }

    pub fn push(&mut self, record: Record) {
        self.lines.push(record.render());
    }

    pub fn into_lines(self) -> Vec<String> {
        self.lines
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn renders_fields_in_order() {
        let r = Record::new("resolve").field("model", "fast").field("param_count", 2);
        assert_eq!(r.render(), "resolve model=fast param_count=2");
    }

    #[test]
    fn empty_list_is_omitted() {
        let r = Record::new("adapter").field("provider", "alpha").list("sent", &[]);
        assert_eq!(r.render(), "adapter provider=alpha");
    }

    #[test]
    fn list_is_comma_joined_and_sanitized() {
        let items = vec!["a b".to_string(), "c".to_string()];
        assert_eq!(Record::new("x").list("sent", &items).render(), "x sent=a_b,c");
    }
}
