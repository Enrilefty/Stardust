# Records

Results and games of the Kaggle runs whose output we kept, collected on 27 December 2026. The conclusions are elsewhere: [HISTORY.md](../HISTORY.md) and [BRANCHES.md](../archive/BRANCHES.md) for search ideas, [EXPERIMENTS.md](../EXPERIMENTS.md) for networks and training runs, [SEARCH.md](../SEARCH.md) for measurements of the tree, [SPENDING.md](../SPENDING.md) for money.

- `games/`: games against Stockfish, as PGN, and most of the engines' own logs (`.log.gz`). The name gives our commit, the opponent and its strength, and where in the opening book the set starts.
- `games/2026-12-15-*`: older local games: ten against full Stockfish, and 1,403 between two versions.
- `training/`: logs of our network trainings, from the first ones on Kaggle to the three paid ones of 26 December. Later trainings are described in EXPERIMENTS.md.
- `stockfish-*.txt`: the score, how the games ended, and depth and speed for each of those matches.
- `*-report.txt`: how good the picked moves are, judged by a deeper search (`tools/regret.py`).
- `ladder*.txt`: positions needed for each depth next to Stockfish (`tools/ladder.py`).

- `v5/`: version 5 and the small network of 30 December, written by `tools/record_v5.py`:
  - `results.csv`: every match by network, format and opponent: wins, draws, losses, average depth, time a move and speed of both sides, losses on time.
  - `ratings.csv`: our estimated ratings with their 95% ranges.
  - `training.csv`: error on unseen positions and learning rate after every epoch.
  - `*.pgn.gz`: all games. The name gives the folder and the format.

  Folders called `ten-20b` are the 20 billion network against rated engines, `50b-20b` one v5 network against an older one, `small-5b-games` the small network; `ten` is 2.5 billion, `1b` and `1h` the first hours. Formats: `blitz` 2 min + 1 s, `long` 40 moves in 15 minutes, `two` 40 moves in 2 minutes in Chess960, `ccrl` 40 moves a minute, `fast` 10 s + 0.1 s, `equal` 30,000 positions a move. A few games cut short by a restart are left out. Moves and speeds were measured with many games running on the processor.

## Matches between versions

60 s + 0.6 s, one thread. Wins/draws/losses are for the first version. **A range that includes zero shows no difference.** "Finished" means the statistical test stopped the match, which overstates a gain somewhat; "time limit" means the 12 hours ran out; "last score in the log" may not be the final score.

| Version | Against | Games | W/D/L | Elo (95%) | Ended |
|---|---|---:|---:|---:|---|
| `017e8da4` Evaluation: scale the score from 1x with all material down to 0.75x with none | `c5d10b33` Trainer: optional hard-example weighting (--hard; launch.py v3 ... hard) | 760 | 101/604/55 | +21.1 ± 11.0 | finished |
| `082db628` Search: try the remembered move before generating the others (bench 678569) | `29b0deba` Merge tm-17: +16.3 ± 9.4 at 60+0.6, SPRT passed; margins x0.4 is no better than x0.6 | 942 | 105/741/96 | +3.3 ± 10.4 | last score in the log |
| `082db628` Search: try the remembered move before generating the others (bench 678569) | `29b0deba` Merge tm-17: +16.3 ± 9.4 at 60+0.6, SPRT passed; margins x0.4 is no better than x0.6 | 834 | 262/289/283 | -8.8 ± 11.8 | last score in the log |
| `0adeaac2` Quiescence in check: after one escape that holds, the other quiet ones are skipped | `c8b4c40a` Record the faster network code on Intel and AMD | 826 | 268/292/266 | +0.8 ± 11.4 | time limit |
| `116dbe11` Search limits that compare scores follow the Leela networks' smaller scale (bench 651270) | `d6094af6` Matches can play a book from a file; 1,000 varied openings for long tests; record tt-pv and mat-scale | 826 | 280/300/246 | +14.3 ± 12.1 | last score in the log |
| `11eac2c1` Search: a leaner tree: no blanket check extension, multi-cut on the real bound, remembered moves that are not  | `aed68d37` SEARCH.md: our search next to Stockfish 19's, rule by rule | 820 | 242/300/278 | -15.3 ± 11.8 | time limit |
| `150a1443` Search: late moves half a ply shorter (bench 306680) | `aed68d37` SEARCH.md: our search next to Stockfish 19's, rule by rule | 768 | 241/249/278 | -17.6 ± 11.4 | finished |
| `2313c1ea` Search settings retuned on Kaggle for the round-2 network (40,000 pairs; quick check +7.8 ± 14.6 before the ti | `d69df726` Round-2 Leela network (plain) for a check match | 942 | 86/736/120 | -12.5 ± 9.9 | finished |
| `2f4bf8cd` Layered networks: the first hidden layer takes four inputs at a time, evaluation 2.2 times faster on an M2 | `2f4bf8cd` Layered networks: the first hidden layer takes four inputs at a time, evaluation 2.2 times faster on an M2 | 246 | 56/71/119 | -91.0 ± 26.0 | finished |
| `300262f2` Try the round-4 Leela network: held-out loss 0.00261 to 0.00257 (bench 672163) | `bf53af06` Record tt-pv (+6.5 ± 9.5, undecided) and its second match | 952 | 109/750/93 | +5.8 ± 10.1 | last score in the log |
| `35935771` v3, safe candidate: v2's search and the newest network, pruning settings moved half a step along the measured  | `3dca81ec` Network trained 10.8 hours further on 2.0 billion Leela-scored positions (bench 579695) | 826 | 282/243/301 | -8.0 ± 10.6 | time limit |
| `35935771` v3, safe candidate: v2's search and the newest network, pruning settings moved half a step along the measured  | `aed68d37` SEARCH.md: our search next to Stockfish 19's, rule by rule | 266 | 100/78/88 | +15.7 ± 19.7 | last score in the log |
| `3c33969e` Match build: Mentor on from the start | `0790b889` v3 with Doubletake: the newest trained network looks a second time where it is unsure, +33.4 +/- 19.1 over Bas | 842 | 286/266/290 | -1.7 ± 11.3 | time limit |
| `3c33969e` Match build: Mentor on from the start | `35935771` v3, safe candidate: v2's search and the newest network, pruning settings moved half a step along the measured  | 278 | 76/90/112 | -45.5 ± 17.8 | finished |
| `3dca81ec` Network trained 10.8 hours further on 2.0 billion Leela-scored positions (bench 579695) | `aed68d37` SEARCH.md: our search next to Stockfish 19's, rule by rule | 832 | 293/263/276 | +7.1 ± 11.8 | time limit |
| `44469c56` Search limits that compare scores follow the Leela networks' smaller scale, on top of the narrower margins (be | `e08a2411` Pruning: narrow the fixed margins to 0.6 of their size, matching the Leela networks' smaller scores (bench 481 | 816 | 281/284/251 | +12.8 ± 11.7 | time limit |
| `4a3370d4` Ship the round-2 Leela network (+91.6 at 60+0.6) and material scaling (+21.1) | `c5d10b33` Trainer: optional hard-example weighting (--hard; launch.py v3 ... hard) | 274 | 83/169/22 | +79.4 ± 23.3 | finished |
| `4efe306a` Spend clock time by how much search effort went to the best move | `931afb81` Record the book-opening matches against Stockfish 3190 and full strength | 1014 | 106/794/114 | -2.7 ± 9.1 | last score in the log |
| `57fd8392` Improving: a score from a position in check is no score to compare with | `c8b4c40a` Record the faster network code on Intel and AMD | 828 | 272/266/290 | -7.6 ± 11.5 | time limit |
| `59b5af3e` Evaluation: halve the score in opposite-coloured bishop endings with only pawns besides | `c5d10b33` Trainer: optional hard-example weighting (--hard; launch.py v3 ... hard) | 1074 | 102/873/99 | +1.0 ± 8.3 | last score in the log |
| `5a500003` Pruning margins: scale the network's uncertainty by 1.5 | `26b9ec42` Record cut-negext (-8.1) and ocb-draw (+1.0): not merged | 1044 | 123/817/104 | +6.3 ± 9.6 | last score in the log |
| `63046523` Null move only where the parent expects a cutoff (bench 585020) | `e08a2411` Pruning: narrow the fixed margins to 0.6 of their size, matching the Leela networks' smaller scores (bench 481 | 830 | 277/283/270 | +2.9 ± 11.2 | last score in the log |
| `720c30dc` Search: the TT move gets two plies less at expected cut nodes when it is not singular | `c5d10b33` Trainer: optional hard-example weighting (--hard; launch.py v3 ... hard) | 1034 | 113/784/137 | -8.1 ± 9.9 | last score in the log |
| `864245a5` Piece values on the network's scale where they are added to its scores | `2156cc7d` Linux: big tables ask for 2 MB memory pages | 828 | 265/268/295 | -12.6 ± 11.1 | time limit |
| `9409d8fb` Experiment: in-game learning, a second output layer on the network's activations trained during the game from  | `b5f7a756` Long v3 rounds train on four Leela months; threats rounds continue the threats line | 1014 | 119/769/126 | -2.4 ± 9.4 | last score in the log |
| `952b98fd` Remove material scaling: it lost 9.7 ± 8.9 at 60+0.6 with the newer network (bench 694352) | `39f4c681` Record the match queue on the round-3 network | 1050 | 122/827/101 | +6.9 ± 8.9 | last score in the log |
| `97b6c9e8` Pruning margins: scale the network's uncertainty by 0.7 | `26b9ec42` Record cut-negext (-8.1) and ocb-draw (+1.0): not merged | 1058 | 103/842/113 | -3.3 ± 9.3 | last score in the log |
| `98823ebe` Attack tables from rays: the same tables, compiled four times faster | `e08a2411` Pruning: narrow the fixed margins to 0.6 of their size, matching the Leela networks' smaller scores (bench 481 | 818 | 276/284/258 | +7.6 ± 11.2 | time limit |
| `99bddbd7` Stored scores: reward the refuting move on a hit, and trust a wide lower bound from a shallower search (bench  | `e08a2411` Pruning: narrow the fixed margins to 0.6 of their size, matching the Leela networks' smaller scores (bench 481 | 828 | 262/279/287 | -10.5 ± 11.8 | last score in the log |
| `9b9c1068` Pruning: narrow the fixed margins to 0.6 of their size, matching the Leela networks' smaller scores (bench 481 | `b58477ef` Record the profile-guided release builds | 1050 | 135/824/91 | +14.6 ± 9.5 | last score in the log |
| `9b9c1068` Pruning: narrow the fixed margins to 0.6 of their size, matching the Leela networks' smaller scores (bench 481 | `b58477ef` Record the profile-guided release builds | 906 | 307/316/283 | +9.2 ± 11.5 | last score in the log |
| `a241110b` Cutoff scores are pulled towards beta | `66b65aae` Moves the pruning rules skip are no longer made first (same tree) | 582 | 170/204/208 | -22.7 ± 12.8 | finished |
| `a4059fa3` Experiment: also reduce good captures, one ply less than quiet moves | `d2ebfd7f` Neuron-pruning experiment: usage measurement, pruned networks, results so far | 1092 | 103/861/128 | -8.0 ± 9.0 | last score in the log |
| `a81b491e` Correction tables know which pieces stand where, not only which squares are taken | `2156cc7d` Linux: big tables ask for 2 MB memory pages | 826 | 272/284/270 | +0.8 ± 11.3 | time limit |
| `a88b839b` v3: pruning settings moved half a step along the measured slopes, +39.9 +/- 21.3 over plain v3 at 100k nodes ( | `35935771` v3, safe candidate: v2's search and the newest network, pruning settings moved half a step along the measured  | 840 | 279/254/307 | -11.6 ± 10.3 | time limit |
| `a88b839b` v3: pruning settings moved half a step along the measured slopes, +39.9 +/- 21.3 over plain v3 at 100k nodes ( | `aed68d37` SEARCH.md: our search next to Stockfish 19's, rule by rule | 322 | 113/103/106 | +7.6 ± 20.4 | last score in the log |
| `af7e25cb` Remember positions once on the main line: one ply less reduction, no reverse futility | `f3f7c0b4` Record tt-first (+10.6 ± 9.2, no pass yet) and its second match | 696 | 69/525/102 | -16.9 ± 11.2 | finished |
| `bc4e4004` v3 candidate: settings moved along slopes measured over 39,500 game pairs, on the newest network (bench 521610 | `aed68d37` SEARCH.md: our search next to Stockfish 19's, rule by rule | 776 | 261/254/261 | -0.0 ± 12.0 | last score in the log |
| `c7eb2b21` Match build: TreeNodes 2000 by default | `089750a4` Round-3 Leela network (plain) for a check match | 76 | 0/29/47 | -261.9 ± 65.8 | finished |
| `ca22f05e` Network values start on cache lines | `ef3c5dda` Record scale-rest-2: merged, two matches together LLR 3.00 | 340 | 139/115/86 | +54.0 ± 18.7 | finished |
| `ce084e24` Captures that cannot lift the score to alpha are skipped in the main search too | `2156cc7d` Linux: big tables ask for 2 MB memory pages | 814 | 275/257/282 | -3.0 ± 11.3 | time limit |
| `d16343c5` Search: a side that can repeat a position from this line at once has at least a draw (bench 615975) | `1fdea900` Record margins-06, the Blood port, the one-pass picker and the small-book limit | 820 | 256/279/285 | -12.3 ± 10.6 | last score in the log |
| `d69df726` Round-2 Leela network (plain) for a check match | `c5d10b33` Trainer: optional hard-example weighting (--hard; launch.py v3 ... hard) | 260 | 85/157/18 | +91.6 ± 25.5 | finished |
| `d69df726` Round-2 Leela network (plain) for a check match | `dfa32cb5` Try the v3 network after one 3-hour chunk on Leela data (checkpoint, not for merging) | 1044 | 154/794/96 | +19.3 ± 10.5 | last score in the log |
| `eaa4e8d6` pruning-slopes: which way each search setting should go, measured with the settings held still | `ba5e482f` README: strength result against Stockfish 3190 at 60+0.6, current design | 112 | 60/38/14 | +151.6 ± 36.2 | finished |
| `edc5b884` Time: plan for 13 more moves instead of 17 | `29b0deba` Merge tm-17: +16.3 ± 9.4 at 60+0.6, SPRT passed; margins x0.4 is no better than x0.6 | 928 | 76/750/102 | -9.7 ± 9.2 | last score in the log |
| `f227871d` v3, leaner search with Doubletake: both v3 candidates' gains together (bench 253593) | `0790b889` v3 with Doubletake: the newest trained network looks a second time where it is unsure, +33.4 +/- 19.1 over Bas | 842 | 267/281/294 | -11.1 ± 11.3 | time limit |
| `f227871d` v3, leaner search with Doubletake: both v3 candidates' gains together (bench 253593) | `a88b839b` v3: pruning settings moved half a step along the measured slopes, +39.9 +/- 21.3 over plain v3 at 100k nodes ( | 780 | 246/243/291 | -20.0 ± 12.1 | finished |

No score was kept for: `2117c20e-aed68d37-60p06-v`. Their results, where known, are in [HISTORY.md](../HISTORY.md).
