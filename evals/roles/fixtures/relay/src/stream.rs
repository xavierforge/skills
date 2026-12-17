//! Assembles a reply from the chunks an upstream attempt delivered.
//!
//! Every reply is a list of chunks: a one-piece reply is a single chunk. The
//! client of a streaming request sees the chunks as they are; everybody else
//! sees only the joined text.

use crate::upstream::Usage;

#[derive(Debug, Clone, Default, PartialEq)]
pub struct Assembler {
    chunks: Vec<String>,
    usage: Usage,
}

impl Assembler {
    pub fn new() -> Assembler {
        Assembler::default()
    }

    /// Takes the chunks of one upstream stream and the usage it reported.
    /// Usage totals are summed over everything absorbed.
    pub fn absorb(&mut self, chunks: &[String], usage: Usage) {
        self.chunks.extend(chunks.iter().cloned());
        self.usage.add(usage);
    }

    pub fn chunks(&self) -> &[String] {
        &self.chunks
    }

    pub fn text(&self) -> String {
        self.chunks.concat()
    }

    /// Length of the delivered text in bytes, as reported by the `bytes` trace field.
    pub fn delivered_len(&self) -> usize {
        self.chunks.iter().map(|c| c.len()).sum()
    }

    /// Length of the delivered text in characters.
    pub fn delivered_chars(&self) -> usize {
        self.chunks.iter().map(|c| c.chars().count()).sum()
    }

    pub fn usage(&self) -> Usage {
        self.usage
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn joins_and_counts() {
        let mut a = Assembler::new();
        a.absorb(&["hé".to_string(), "llo".to_string()], Usage { input_tokens: 1, output_tokens: 2 });
        assert_eq!(a.text(), "héllo");
        assert_eq!(a.delivered_len(), 6);
        assert_eq!(a.delivered_chars(), 5);
        assert_eq!(a.usage().total(), 3);
    }

    #[test]
    fn usage_is_summed() {
        let mut a = Assembler::new();
        a.absorb(&["a".to_string()], Usage { input_tokens: 1, output_tokens: 1 });
        a.absorb(&["b".to_string()], Usage { input_tokens: 2, output_tokens: 3 });
        assert_eq!(a.usage(), Usage { input_tokens: 3, output_tokens: 4 });
        assert_eq!(a.chunks().len(), 2);
    }
}
