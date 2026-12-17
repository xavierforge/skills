//! `relay <config.txt> <session.txt>`: for each request, prints the status,
//! the body, then one trace line per record, and a blank line.

use std::process::ExitCode;

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();
    if args.len() != 2 {
        eprintln!("usage: relay <config.txt> <session.txt>");
        return ExitCode::from(2);
    }
    let mut texts = Vec::new();
    for path in &args {
        match std::fs::read_to_string(path) {
            Ok(t) => texts.push(t),
            Err(e) => {
                eprintln!("{path}: {e}");
                return ExitCode::from(2);
            }
        }
    }
    for out in relay::run_session(&texts[0], &texts[1]) {
        println!("{}", out.status);
        println!("{}", out.body_json);
        for line in &out.trace_lines {
            println!("{line}");
        }
        println!();
    }
    ExitCode::SUCCESS
}
