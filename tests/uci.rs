use std::io::{BufRead, BufReader, Write};
use std::process::{Command, Stdio};

/// Sends `input` to the engine and returns what it printed up to `bestmove`.
fn engine(input: &str) -> Vec<String> {
    let mut child = Command::new(env!("CARGO_BIN_EXE_stardust"))
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()
        .unwrap();
    let mut stdin = child.stdin.take().unwrap();
    stdin.write_all(input.as_bytes()).unwrap();
    stdin.flush().unwrap();
    let mut out = Vec::new();
    for line in BufReader::new(child.stdout.take().unwrap()).lines() {
        let line = line.unwrap();
        let done = line.starts_with("bestmove ");
        out.push(line);
        if done {
            break;
        }
    }
    writeln!(stdin, "quit").unwrap();
    child.wait().unwrap();
    out
}

/// Perft finishes without a bestmove. Read through quit to catch stray search output.
fn perft_output(input: &str) -> String {
    let mut child = Command::new(env!("CARGO_BIN_EXE_stardust"))
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()
        .unwrap();
    writeln!(child.stdin.as_mut().unwrap(), "{input}\nquit").unwrap();
    let out = child.wait_with_output().unwrap();
    assert!(out.status.success());
    let text = String::from_utf8(out.stdout).unwrap();
    assert!(!text.lines().any(|line| line.starts_with("bestmove ")), "{text}");
    text
}

#[test]
fn perft_counts_each_root_without_playing_a_move() {
    let out = perft_output("position startpos\ngo perft 0\ngo perft 1\ngo perft 2\nisready");
    let mut lines = out.lines();
    assert_eq!(lines.next(), Some("Nodes searched: 1"));
    for count in [1, 20] {
        let mut moves = Vec::new();
        for _ in 0..20 {
            let (mv, n) = lines.next().unwrap().split_once(": ").unwrap();
            assert_eq!(n, count.to_string());
            moves.push(mv);
        }
        moves.sort_unstable();
        moves.dedup();
        assert_eq!(moves.len(), 20);
        assert!(moves.contains(&"e2e4") && moves.contains(&"g1f3"));
        assert_eq!(lines.next().unwrap(), format!("Nodes searched: {}", 20 * count));
    }
    assert_eq!(lines.next(), Some("readyok"));
    assert_eq!(lines.next(), None);
}

#[test]
fn perft_uses_chess960_castling_notation() {
    let out = perft_output(
        "setoption name UCI_Chess960 value true\nposition fen 4k3/8/8/8/8/8/8/4K2R w K - 0 1\ngo perft 1",
    );
    assert!(out.lines().any(|line| line == "e1h1: 1"), "{out}");
    assert!(!out.contains("e1g1:"));
}

#[test]
fn perft_rejects_bad_depths_without_starting_a_search() {
    let out = perft_output("go perft\ngo perft two\ngo perft -1\ngo perft 4294967295\nisready");
    let mut lines = out.lines();
    for _ in 0..4 {
        assert!(lines.next().unwrap().starts_with("info string error: "), "{out}");
    }
    assert_eq!(lines.next(), Some("readyok"));
    assert_eq!(lines.next(), None);
}

#[test]
fn multipv_option_prints_one_line_per_rank() {
    let out = engine("uci\nsetoption name MultiPV value 3\nposition startpos\ngo depth 5\n");
    assert!(out.iter().any(|l| l == "option name MultiPV type spin default 1 min 1 max 256"));
    let last: Vec<&String> = out.iter().filter(|l| l.starts_with("info depth 5 ")).collect();
    assert_eq!(last.len(), 3, "{out:?}");
    for (k, line) in last.iter().enumerate() {
        assert!(line.contains(&format!(" multipv {} ", k + 1)), "{line}");
    }
    let best = out.last().unwrap().split_whitespace().nth(1).unwrap();
    assert_eq!(last[0].split(" pv ").nth(1).unwrap().split_whitespace().next(), Some(best));
}

#[test]
fn default_output_has_no_multipv_field() {
    let out = engine("uci\nposition startpos\ngo depth 3\n");
    assert!(out.iter().any(|l| l.starts_with("info depth 3 ")));
    assert!(!out.iter().any(|l| l.contains(" multipv ")));
}

#[test]
fn uci_advertises_the_supported_options() {
    let out = engine("uci\ngo depth 1\n");
    let end = out.iter().position(|line| line == "uciok").expect("missing uciok");
    for expected in [
        "option name Hash type spin default 256 min 1 max 65536",
        "option name Threads type spin default 1 min 1 max 256",
        "option name MultiPV type spin default 1 min 1 max 256",
        "option name Move Overhead type spin default 30 min 0 max 5000",
        "option name Ponder type check default false",
        "option name UCI_Chess960 type check default false",
        "option name EvalFile type string default <empty>",
        "option name PruningFile type string default <empty>",
        "option name Careful type check default false",
        "option name SyzygyPath type string default <empty>",
        "option name Clear Hash type button",
    ] {
        assert!(out[..end].iter().any(|line| line == expected), "missing {expected}: {out:?}");
    }
}

#[test]
fn setoption_accepts_hash_threads_and_clear_hash() {
    let out = engine(
        "setoption name Hash value 16\n\
         setoption name Threads value 2\n\
         setoption name Clear Hash\nisready\ngo depth 1\n",
    );
    assert!(out.iter().any(|line| line == "readyok"), "{out:?}");
    assert!(!out.iter().any(|line| line.starts_with("info string error")), "{out:?}");
}

#[test]
fn setoption_reports_a_bad_thread_count() {
    let out = engine("setoption name Threads value many\ngo depth 1\n");
    assert!(out.iter().any(|line| line == "info string error: bad thread count"), "{out:?}");
}

#[test]
fn position_applies_moves_to_the_supplied_fen() {
    let out = engine(
        "position fen rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq e3 0 1 \
         moves e7e5 g1f3\nd\ngo depth 1\n",
    );
    let expected = "rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2";
    assert!(out.iter().any(|line| line == expected), "{out:?}");
}

#[test]
fn go_nodes_reports_progress_and_a_best_move() {
    // The depth cap keeps the test finite even if the node limit is ignored.
    let out = engine("position startpos\ngo nodes 1000 depth 10\n");
    let reports: Vec<_> = out.iter().filter(|line| line.starts_with("info depth ")).collect();
    assert!(!reports.is_empty(), "{out:?}");
    for line in reports {
        let (_, rest) = line.split_once(" nodes ").expect("missing node count");
        let nodes: u64 = rest.split_whitespace().next().unwrap().parse().unwrap();
        assert!((1..=1000).contains(&nodes), "{line}");
    }
    let best = out.last().unwrap().strip_prefix("bestmove ").unwrap();
    assert!(
        matches!(best.as_bytes(), [b'a'..=b'h', b'1'..=b'8', b'a'..=b'h', b'1'..=b'8', ..]),
        "{best}"
    );
}
