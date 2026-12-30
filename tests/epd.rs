use std::{fs, process::Command};

#[test]
fn epd_honours_the_net_option() {
    let dir = std::env::temp_dir().join(format!("stardust-epd-{}", std::process::id()));
    fs::create_dir(&dir).unwrap();
    // Black has just one legal move, independent of search depth or evaluation.
    fs::write(dir.join("one.epd"), "k6R/2K5/8/8/8/8/8/8 b - - bm Ka7;\n").unwrap();
    let run = |options: &[&str]| {
        Command::new(env!("CARGO_BIN_EXE_stardust"))
            .current_dir(&dir)
            .args(["epd", "--file", "one.epd", "--movetime", "5"])
            .args(options)
            .output()
            .unwrap()
    };
    let default = run(&[]);
    let classic = run(&["--net", "classic"]);
    let missing = run(&["--net", "missing.nnue"]);
    fs::remove_file(dir.join("one.epd")).unwrap();
    fs::remove_dir(dir).unwrap();

    for result in [default, classic] {
        assert!(result.status.success(), "{}", String::from_utf8_lossy(&result.stderr));
        assert!(String::from_utf8_lossy(&result.stdout).contains("solved 1 / 1"));
    }
    assert!(!missing.status.success());
    assert!(String::from_utf8_lossy(&missing.stderr).contains("missing.nnue"));
}
