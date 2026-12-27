# Version 4: the research, and what we will build

Started 26 December 2026. This is the working document for the next network and search. It says what other people have found, with sources, what we measured ourselves, and what is still a guess. Earlier surveys are in [LEARNINGS.md](LEARNINGS.md); what our own 87 branches taught us is in [BRANCHES.md](BRANCHES.md).

## The idea in one paragraph

Every engine at the top runs one network that does the same work at every position. But a position has parts that change at very different speeds. In our own search, the pawns and kings of the position being evaluated have usually been seen moments before; only the pieces around them differ. So v4 has **two networks on two clocks**. A slow, larger one (the *Tide*) reads only the pawns and kings, and its answers are kept in a small table. It does not give a score. It **writes the settings of the fast network** (the *Wave*), which runs at every position: how strongly each first-layer signal counts, part of the weights of the hidden layers, and a table that says which quiet moves suit this structure. The fast network can then be small, because it is always already specialised for the structure on the board.

## What we measured: how often the slow part has been seen before

Our search at depth 18 on the six bench positions: 9.7 million nodes, 7.0 million network evaluations. The table is direct-mapped and starts empty.

| What the table is keyed by | 1,024 entries | 8,192 entries | 65,536 entries |
|---|---|---|---|
| Pawns | 10.6% missing | 6.8% | 4.4% |
| **Pawns and kings** | 21.2% | **15.5%** | 10.8% |
| Pawns, kings, number of each piece | 40.5% | 33.7% | 27.0% |
| Pawns, kings, rooks, queens | 64.2% | 58.9% | 52.8% |
| Kings and number of each piece | 6.6% | 2.9% | 1.4% |
| All of one side's pieces | 46.3% | 38.4% | 30.0% |

A network keyed by pawns and kings runs at about one evaluation in six. If it takes 1,000 ns, it adds about 155 ns to each evaluation; at 500 ns, 78 ns. Our plain network takes 107 ns on the same machine, and the two-hidden-layer one 260 ns. So the slow network must stay under about 500 ns, and the fast one must get cheaper to pay for it.

### The first version was too slow, and what changed

The engine can now run such a network (`SDNNUE08`), and `scripts/tide_check.py` shows that trainer and engine agree to within 0.7 centipawns on 1,000 positions. To measure only the cost, a slow network that changes nothing was added to a two-hidden-layer network: the tree stays the same, node for node. 300,000 nodes a position, Apple M2 with other programs running, so the figures are good to about 10%.

| Slow network | Middlegame 1 | Middlegame 2 | Pawn endgame |
|---|---:|---:|---:|
| none | 1.26M nodes/s | 1.14M | 1.59M |
| first version: reads pawns and kings, writes factors and all of L3's weights | 0.26M | 0.21M | 0.27M |
| second: reads **pawns only**, writes factors and 96 scales | 0.81M | 0.77M | 1.28M |
| second, scales only | 1.02M | 0.93M | 1.40M |

The first version was hopeless for two reasons. In short searches 30 to 38% of the lookups missed, twice the figure in the table above, which came from long searches and a larger table. And writing 1,056 weights cost more than everything else together. So the slow network now reads the pawns alone (the fast network's first layer already knows its own king's square), and writes a factor for each of L2's 32 outputs and L3's 32 sums, plus 32 shifts. That still costs about a third of the speed in the middlegame. Factors stored and added as whole numbers should remove most of it; that work waits until training shows what the slow network is worth.

## What others have found that bears on it

| Finding | Source | What we take from it |
|---|---|---|
| Stockfish's network is 1024 → 32 → 32 → 1, with 131,952 inputs and 192 output stacks. Going from 8 stacks to 192, and choosing the input block by the heavy pieces left, both gained | [Stockfish ff7cee4](https://github.com/official-stockfish/Stockfish/commit/ff7cee4244ec96ea488c402669e3674c0574dce6), [2664727](https://github.com/official-stockfish/Stockfish/commit/2664727) | Specialising the network to the position pays. They do it by keeping many copies and choosing one; we want to **write** the right one |
| Triumviratus gives each side a first layer chosen by the material it faces (8 copies), and reports being level with Stockfish 19 at 60+0.6 (+0.3 ± 3.3, its own test). It also adds a cached pawn-king network, used only in near-pawn endgames | [releases](https://github.com/Tors3/Triumviratus/releases) | Same direction, again by a fixed rule. One person's engine can reach the top |
| Thrawn's network (December 2026) has a pawn encoder, 101 → 64 → 384, kept in a table, whose output is **added** inside one half of the pairwise product. 20% of lookups missed after a hash fix | [pull request 31](https://github.com/feftywacky/thrawn/pull/31) | The closest relative of our idea, and it works in a strong engine. No measurement of the encoder alone is given. Ours multiplies, is larger, and also writes weights and move tables |
| Winter kept a small pawn network's output in a table in 2020 | [TalkChess](https://talkchess.com/viewtopic.php?t=74531) | Caching itself is old. We must not claim it |
| FiLM: one network steering another by scaling and shifting its signals. Without scaling 95.9%, without shifting 96.9%, both 97.4%. Replacing the learned scales by their average cost 65 points; the shifts, 1 point | [arXiv 1709.07871](https://arxiv.org/abs/1709.07871) | **Multiply, don't add**; start at "no change"; don't squash the factor into 0 to 1 |
| Rapfi (Gomoku champion): a big network turned into a lookup table, and a policy layer whose weights the network itself writes. Without written weights: −145, −113, −88 Elo in tree search, −8 to −61 in alpha-beta | [arXiv 2503.13178](https://arxiv.org/abs/2503.13178) | Written weights are proven in a CPU game engine |
| Clockwork networks compute slowly changing layers seldom | [arXiv 1608.03609](https://arxiv.org/abs/1608.03609) | The general principle, from video |
| KataGo's training gained 1.65 times in efficiency from extra targets, and more from a policy target that names likely moves | [arXiv 1902.10565](https://arxiv.org/abs/1902.10565) | The move table is also an extra lesson for the slow network |
| Wider first layers need far more data and stop paying in long games: 3072 wide −32.6 at long time, 2560 wide −0.2 | [Viridithas notes](https://github.com/cosmobobak/viridithas/blob/master/notes/networkhistory.txt) | Do not go wider than 1024 |
| Logic-gate networks answer in a few ns, but reach only 62% on CIFAR-10 with 5 million gates, and their speed is reported with 64 inputs packed together | [arXiv 2210.08277](https://arxiv.org/abs/2210.08277) | Not for one position at a time |

We found no engine that writes hidden-layer weights or a move-ordering table from a cached network. That is absence from a search of a few hours, not proof that nobody has.

## Search

[SEARCH.md](SEARCH.md) compares our search with Stockfish's rule by rule, and [BRANCHES.md](BRANCHES.md) shows that about thirty separate search rules gave us almost nothing. So v4 does not collect more rules. It changes what the rules are told.

**What others found, December 2026**

| Finding | Source | What we take from it |
|---|---|---|
| StormBreaker scales its pruning margins by expected error: +25.6 ± 9.9 with an estimate from the correction tables, then +21.3 ± 9.2 more with a trained output. Scaling late-move reductions the same way lost (−29.9 ± 29.6, 256 games). Its own tests at 8 s + 0.08 s, not confirmed in longer games | [StormBreaker](https://github.com/Stermere/StormBreakerEngine) | Independent support for our uncertainty output in margins. Leave it out of reductions |
| Stockfish learns more from surprises: when the evaluation missed the best move, move histories count one ply more. Passed at short and long time | [cc5e425](https://github.com/official-stockfish/Stockfish/commit/cc5e425) | Worth testing. StormBreaker's version of surprise weighting did not gain (−1.4 ± 11.9) |
| Stockfish splits capture history by whether the target square is defended, and the pawn correction by whether queens are on. Both passed | [eb0403f](https://github.com/official-stockfish/Stockfish/commit/eb0403f), [7f531dc](https://github.com/official-stockfish/Stockfish/commit/7f531dc) | The second fits our idea: what a pawn structure is worth depends on what else is there |
| Each of these needed 100,000 to 450,000 games to show | same commits | We cannot find gains of this size one at a time. Only larger changes are worth our testing time |
| No engine we found reports a measured gain from a learned move-ordering network inside alpha-beta | search of 27 December | Open ground, and a risk |

**What v4's search will do differently**

1. **Moves ordered by the pawn structure from the first node.** Today the move histories start empty and learn during the search. The slow network writes a table of 768 numbers (piece and from-square, piece and to-square) as a starting opinion. Reading it costs two additions a move. Training reports how often the table's first quiet move is the one that was played.
2. **Margins set from measured mistakes.** We already have counters that search a random sample of what each rule cut, at full depth. They showed that most of our rules are too careful: 0.2 to 0.5% wrong, where Stockfish accepts 0.8 to 2.1%. Instead of guessing each of the 41 settings, set each margin, as a multiple of the network's own expected error, so that every rule makes the same share of mistakes for the work it saves. The rules stay written by hand; the numbers come from measurement. One setting, the accepted risk, is then tuned with games.
3. **Refit after every new network.** Our clearest lesson: a new network with a different score scale loses until the margins fit it. With point 2 this becomes one measuring run instead of a long tuning.

None of the three has been shown to gain yet.

### Measured: the expected error should set the margin, not the depth

`stardust margins` takes positions, plays up to three random moves on each (a search is full of such positions), and compares the static score with searches of 1 to 10 plies. 8,414 positions, the plain network trained on the rented machine. The table shows the margin that would have been wrong in 2% of them: how far the search's score fell below the static one.

| The network's own expected error | 1 ply | 3 plies | 5 plies | 7 plies | 10 plies |
|---|---:|---:|---:|---:|---:|
| 0–14 (surest fifth) | 15 | 27 | 34 | 33 | 34 |
| 15–26 | 28 | 57 | 66 | 67 | 71 |
| 27–43 | 43 | 83 | 93 | 96 | 113 |
| 44–83 | 85 | 121 | 140 | 176 | 202 |
| 84–400 (least sure fifth) | 152 | 240 | 268 | 293 | 414 |

From the surest to the least sure fifth the safe margin grows 12 times at 10 plies. From 3 to 10 plies it grows by a fifth to two thirds. Our rule for positions far above the target (and, as far as we have read, everyone's) does the reverse: it grows in proportion to the depth, with the expected error as a small extra. The rank correlation between expected and real error rises from 0.43 at 1 ply to 0.51 at 10, against 0.35 and 0.44 for simply using the size of the score.

The opposite direction, a search ending far *above* the static score, does not fit such a line: the random moves leave pieces hanging, and winning them dominates. So this measurement supports a new margin for one rule only.

The new margin is `k × (10 + error × (1.2 + 0.17 × depth))`, behind weights that are off by default.

**In games it lost.** 300 games each at 40,000 positions a move, same network: with the rule reaching deeper −49.0 ± 26.1 and −52.5 ± 23.7 (`k` = 1 and 0.7), at its old reach −17.4 ± 22.5. For quiet moves, where the measurement did not support it, +6.9 ± 22.3.

The measurement is right, and the conclusion drawn from it was not. It took the same share of mistakes, 2%, at every depth, but a wrong cut with ten plies left throws away much more than one with two plies left, and our present rule is wrong in only 0.1 to 0.7% of its cuts. The growth with depth in everyone's margins is the price of a mistake, not the size of the error. The next form keeps it and lets the expected error **scale** the whole margin.

> **Correction, 27 December.** Every match in this file played at 40,000 positions a move used the built-in book of 50 openings. With fixed positions per move an opening always gives the same game, so each of those matches holds at most 100 different games and the rest are copies. The true error margins are 1.7 times (300 games) to 2 times (400 games) those printed. That leaves −49 ± 45 and −52.5 ± 41 for the deeper margins, and **no result** for the others: −24 ± 32, −38 ± 41, +3.5 ± 41, +10.4 ± 31, +6.9 ± 39. A 1,000-game "confirmation" of +10.4 was the same 100 games again. The matches that matter are being replayed from 1,000 varied openings, and the tool now refuses to repeat games. Kaggle matches already use the varied openings.

**That form lost too, but the test was not clean.** 400 games each at 40,000 positions a move: margin × (error / 45)^0.5 scored −24.4 ± 16.1, and with power 1 −38.4 ± 20.3. The usual (median) expected error is 36, not 45, so on a typical position the margins were also 12 to 22% smaller (at 2 to 7 plies). The games cannot say which of the two lost. Replayed with the typical size matched (400 new games each), the loss was gone: +3.5 ± 20.7 with power 0.5 and +10.4 ± 15.6 with power 1. So the smaller margins lost, not the scaling. Whether the scaling gains was then still undecided. **Replayed with 600 different games: −6.4 ± 16.0**, so there is no sign of a gain. The setting stays off; it can be tried again when the final network has its own expected errors. A third setting, meant to reach deeper, rounded to the same reach of 7 plies and repeated the first one's games, so it is not counted. For quiet moves, a second match gave +6.9 ± 19.3: still undecided.

## Language

Rust stays, with assembly-level instructions in the hot loops. A Rust port that is compared daily with Stockfish measured 0.93 to 0.98 of the C++ speed, and found the evaluation equally fast in both; the gap was in ordering and making moves ([issue 19](https://github.com/mnayeemdev/Nayeem-Chess-Engine/issues/19)). Reckless, third on the CCRL list, is Rust. A rewrite would cost weeks for a few percent. The larger gains on the CCRL machines are elsewhere: memory pages of 2 MB (Stockfish's documentation: usually 5 to 10%), and a network small enough to stay in the processor's own cache.

CCRL scales its clock to an Intel i7-4770K, a processor with AVX2 and 8 MB of shared cache, and no AVX-512 or VNNI ([conditions](https://kirill-kryukov.com/chess/discussion-board/viewtopic.php?p=12559)). Stockfish's network is over 100 MB. **Compact is therefore also fast**: our first layer with 16 king buckets is 24 MB; with one set of inputs for all king squares it is 1.5 MB. If the slow network can carry what the king buckets carried, v4 can drop them. That is one of the tests below.

## What is being tested

All shapes see the same 400 million positions in the same order, and are measured on a shard none of them trains on (`kaggle/shapes.ipynb`).

| Shape | Question |
|---|---|
| plain | Today's network, no hidden layers |
| two, three | Two or three ordinary hidden layers |
| both | The slow network writes factors and head weights |
| gate, head | Only one of the two |
| two-flat, both-flat | One set of inputs for all king squares: does the slow network make up for the buckets? |
| both-flat-1536 | The memory saved, spent on width |
| pawns, pawns-scales, pawns-flat | The faster second version: reads only pawns; factors and scales, scales alone, and without king buckets |
| moves-slow, moves-one | The move table, written by the slow network or the same for every position |

These runs are a comparison, not a verdict: no shape is dropped for losing at this length unless it loses clearly and we understand why.

### First results (27 December, runs still going)

Held-out error, 1024 neurons, 50 million positions an epoch, lower is better:

| Shape | Epoch 1 | Epoch 3 | Epoch 6 | Epoch 8 |
|---|---|---|---|---|
| plain | 0.00335 | 0.00302 | 0.00291 | 0.00290 |
| two | 0.00287 | 0.00255 | 0.00249 | 0.00248 |
| three | 0.00289 | 0.00256 | 0.00248 | 0.00248 |
| three-warm | 0.00264 | 0.00248 | 0.00245 | 0.00245 |
| both | 0.00289 | 0.00255 | 0.00246 | |
| both-flat | 0.00282 | 0.00253 | 0.00243 | |

- **Hidden layers cut the average error by 14%, but no gain in games has been shown** (see below).
- **The first, slow version of the slow network adds little so far**: 0.00246 against 0.00249 at the same epoch, one run each. It is also the version that was too slow in the engine.
- **Without king buckets the error is no worse, here slightly better.** `two-flat` will show whether the slow network is the reason. Buckets split the data, so they may gain more from a long training than this comparison shows.
- `three-warm` started from trained weights, so it is not a fair rival to the others.
- `two-flat` ends at 0.00242, the same as `both-flat`: so far the slow network explains none of the gain without king buckets.

### Lower error, fewer wins: networks must be judged where the search uses them

Games at 40,000 positions a move, 400 different games each:

| Match | Elo |
|---|---|
| two vs plain, same training | −34.9 ± 24.6 |
| two, outputs × 1.3, vs plain | −82.3 ± 25.4 |
| two, outputs × 0.8, vs plain | −34.9 ± 23.5 |
| two, outputs × 0.65, vs plain | −31.4 ± 24.3 |
| plain, outputs × 0.8, vs plain | −5.2 ± 20.2 |

Two older matches hold only 100 different games: two vs the network from the rented machine, −160 ± 51, and three layers vs two, 0 ± 46.

**What it is not.** Not the scale of the scores (table). Not a fault in the engine: it agrees with the trainer to 0.27 centipawns, and no evaluation inside test searches differed from a full recalculation. Not a weakness on unbalanced game positions: an earlier version of this section said so, from positions grouped by their label, which favours the more timid network. Grouped by a third network's score (600,000 positions), two layers are better in every group.

**What it is.** The search asks about other positions than those in games. 4,242 positions sampled from real searches; reference: a 40,000-node search by the rented machine's network; error of tanh(score / 800) × 10,000:

| Network | On game positions (×100,000) | Main search | Quiescence |
|---|---|---|---|
| plain | 223 | 915 | 920 |
| two | 198 | 1132 | 1118 |
| two-flat | 198 | 1117 | 1102 |
| rented machine (also the reference, which flatters it) | | 782 | 782 |

Hidden layers win by 11% on game positions and lose by 20 to 24% inside the search. With plain's own search as reference the order is the same; with two's own search as reference, two is slightly ahead of plain. The likely reason is the training data: `stardust convert` drops every position in check or whose best move is a capture, and strong players rarely leave pieces hanging. A search looks at such positions all the time, and a more flexible network can go further wrong where it was never trained. The test below checks that explanation.

**The remedy being tested.** `stardust gen-visited` searches from game positions, samples what the network was asked about, and scores each sample with a deeper search by our own engine (`kaggle/visited.ipynb`). In the first samples the median score is 182 centipawns from level. These positions become part of the training mixture, and **error inside the search (`scripts/visited_error.py`) joins held-out error as a test for every shape**, before games.

A second test was already running when this was found: `--unlevel 4` gives game positions 60 or more centipawns from level five times the weight (`stardust-shapes-4`).

**No architecture will be chosen by average error alone.** Every candidate also plays.

### What each part of the network is worth (27 December)

Measured in the engine on 20,000 Leela positions and 7,818 positions sampled inside searches. "Error" here is of the score alone.

**Half of the first hidden layer never worked.** In `two` and `two-flat`, 4 to 12 of each bucket's 16 L2 neurons give 0 for every position. Their weights still have the size of the random start (mean 0.0156, against 0.04 to 0.09 for the working ones): they stopped almost at once and learned nothing after that. The cause is in our trainer: hidden neurons started with a bias of 0, and a neuron below 0 for every position gets no gradient. It shows again in a small run at full width: neurons awake 100%, then 91%, 69%, 62%, 59% over the first four passes. `three-warm`, which started from a trained first layer, kept nearly all of them. The trainer now starts hidden neurons at 0.5 and lets clipped ones keep 1% of their gradient; in the same small run 100% stay awake. That run (0.6M positions) had a slightly higher error with the fix, 0.00470 against 0.00456, and is far too small to judge by. So every hidden-layer result above was measured on a half-asleep layer, and `shapes-5` repeats the comparison.

**The held-out error in the tables above mixes two skills:** the score, and how well the network predicts its own error (weight 0.05). Differences of a percent, such as `pawns-flat` against `two-flat`, may come from either. The trainer now prints them apart.

**What the second output costs.** In a network without hidden layers, 105 to 115 ns for both outputs against 85 to 90 ns for the score alone, about a fifth (quiescence already asks for the score alone). With hidden layers the difference is too small to measure: it is 64 multiplications at the very end.

**Nothing is plainly useless in the first layer.** Every pair of neurons is on in some positions. Removing the 32 weakest of 512 pairs costs 7 to 15% more error on Leela positions, and about nothing (−1 to +2%) on search positions. Holding the squared half of L2's outputs at its mean costs 55 to 58%, and holding all of L3 costs 34 to 38%: both layers earn their place. Single L3 neurons hardly matter, so 32 may be more than needed.

`shapes-5` (400 million positions each): the fix, the old start, first layers of 768 and 512 instead of 1,024, L2 of 8, and a network that does not learn its expected error at all.

## One rule for pruning: pay for risk, not for depth

Reckless, PlentyChess and Stockfish all prune with a dozen or more separate rules (futility, move count, history, exchange, reductions, each for quiet moves and captures), every one with its own thresholds, tuned by hundreds of thousands of games. We copied that shape with fewer games and got a weaker version of it. What follows is a different shape.

**The trials.** At a random share of late moves, a test build searches the move twice: once shortened by a *random* number of plies, once in full. 543,919 trials from 266 game positions, 400,000 positions a move, zero-window nodes with 2 to 14 plies left, not in check. Because the reduction is random, the result shows what a reduction costs, not what our rules happened to choose. (`scripts/risk-trials.patch`, `risk-collect.py`, `risk-parse.py`, `risk.py`.)

**What they show**, for moves our rules keep, with 3 plies or more left:

- 1.2% of late moves matter (the full search beats alpha). Which ones is quite predictable: a logistic fit on 19 signals ranks a mattering move above another 89.1% of the time (AUC, 67 positions held out). Today's reduction formula ranks them right 77.4% of the time.
- The estimate can be trusted as a number. On the held-out positions, predicted 0.047 / 0.25 / 1.6 / 7.7% was 0.026 / 0.24 / 1.6 / 8.0%.
- The strongest signals, by what the fit loses without them: loses material, distance below alpha, place in the order, cut node, good history, distance above alpha, depth. **The network's own expected error is among the weakest.** Near alpha, moves matter 6.1, 6.3, 6.1, 5.8 and 5.2% of the time from the surest positions to the least sure (3 plies or fewer).
- A search one ply shorter misses 16 to 30% of the moves that matter; three plies shorter 38 to 55%.

**The rule.** Let P be the chance that a move matters. If a ply less saves a fixed share of the work, and the misses grow with the plies taken, the best reduction is a straight line in ln(depth) and −ln P:

    plies = A + B ln(depth) + C (−ln P)

Three dials instead of dozens of thresholds. P is measured, so a new network needs one measuring run of minutes, not weeks of tuning games. Skipping a move is the same rule carried to its end: when nothing of its depth is left, it is not searched.

**What is old and what may be new.** Depth counted in −ln of a move's probability is Realization Probability Search (Tsuruoka and others, shogi, 2002), which used the chance that a strong player plays the move. ProbCut (Buro, 1995) sets cuts from measured errors of shallow searches, and RankCut (Lim and Lee, 2006) from a move's place. What we have not found elsewhere is the chance measured by randomised trials inside the engine's own search, for its own window, and used for every reduction. A short search is no proof that nobody has done it.

**Limits.** The trials change the hash table for the search around them, the positions come from our own games, and only moves that today's rules keep were fitted. Better ranking is not yet more strength: every learned decision we tried before lost in games. Matches are running.

**First games, 40,000 positions a move, 200 each: both lost.** With C = 0.6 the rule scored −40.1 ± 29.7 against today's rules, and with C = 1.0 −45.4 ± 29.3 (the same openings, so the two are not independent). Average reductions were matched to today's. The first versions also shorten good captures and the second move, which today's rule leaves alone; three variants that keep those protected are queued. The other suspect is that P counts how often a cut is wrong, not how much it costs.

**The other settings** (200 games each at 40,000 positions a move, the same openings, so not independent of each other). "Kept" leaves good captures and the second move alone, as today's rules do; "main line" also leaves the main line to today's rules.

| C | Everything | Kept | Kept, and main line |
|---:|---:|---:|---:|
| 0.4 | −77.7 ± 31.8 | not played | **0.0 ± 31.7** |
| 0.6 | −40.1 ± 29.7 | −52.5 ± 26.8 | −20.9 ± 29.6 |
| 1.0 | −45.4 ± 29.3 | not played | not played |

So three measured numbers play about as well as our tuned reduction formula, within a wide range, once the main line and good captures are protected. That is no gain. It says that ranking moves better by the chance they matter is not what our reductions lack.

### Half the width, the same error (27 December)

| Network | Held-out error | Error inside the search (main / quiescence) | Games against plain |
|---|---:|---:|---:|
| plain, 1024 | 0.00290 | 933 / 921 | – |
| three-warm, 1024 (hidden neurons awake) | 0.00244 | 1000 / 996 | −9.6 ± 25.5 |
| two, 1024 (half asleep) | 0.00248 | 1181 / 1157 | −34.9 ± 24.6 |
| two-flat, 1024 | 0.00242 | 1179 / 1147 | not played |
| **two-512** | 0.00250 | 1139 / 1127 | **−60.5 ± 25.4** |
| pawns-flat (Tide and Wave) | 0.00239 | 1205 / 1182 | not played |

- Halving the first layer cost almost nothing at 400 million positions, on either measure, and an evaluation takes 212 ns instead of 298 on an M2.
- The slow pawn network has the lowest held-out error and the highest error inside the search. So far it has not earned its cost.
- With three networks played, the error inside the search put them in the order of the games. The fourth, two-512, broke that: a lower error inside the search than two, and a worse result. Neither error can replace games.

### The network for the paid run: 768 neurons, checked (27 December)

768 x 2 clipped values, multiplied in pairs to 768 products, then 16 (value and square, 32 inputs) and 32 neurons, with a skip from the 16 to the outputs; one of 16 heads by piece count and queens; no king buckets. 1.45 MB.

`scripts/verify_net.py` on networks trained for a minute with the final code, with and without king buckets:

- Trainer and engine agree on 4,500 positions from inside searches: 0.28 centipawns apart on average, 1.3 at worst.
- Sums fit their integers with room to spare. The largest possible sum of the second layer is 12.4 million of 2,147 million. In a fully trained 1024 network the first layer's worst case is 6,330 of 32,767.
- All of the first hidden layer's neurons and 99% of the second's work. The same check fails the networks trained before the fix (44 to 54%).
- Rounding the weights changes the loss by less than 2% either way.

Search cost on an M2 is in the table of the next section. (A first figure here, +6% for 768, came from barely trained networks whose trees differ, and was wrong.) Leaving king buckets out makes the file 13 times smaller, and at 400 million positions the flat 1024 network also had the lower error (0.00242 against 0.00248).

The trainer now reads one entry a piece instead of one a square, with the same loss and gradients.

## Products across the two sides: the clash network (27 December)

![The clash network](assets/paper/clash.png)

An NNUE keeps two first layers, the board as each side sees it. Networks with hidden layers multiply the low half of a side's neurons by the high half **of the same side**, then put the two results next to each other. So a product can say "I have this and that", but never "I have this while they have that": the sides first meet in the 16 neurons, which can only add them up.

The clash network also multiplies the low half of each side by the high half **of the other**. The first layer, the costly part to widen, is reused. Two forms:

- **Half**: half of the pairs stay within a side, half cross. As many products as an ordinary network of the same width, so the same cost.
- **All**: both kinds for every neuron, twice the products. At 512 wide it costs what an ordinary 768 costs.

File format SDNNUE09, `--clash 2` and `--clash 1` in the trainer. Trainer and engine agree to 0.28 centipawns on 4,500 search positions (`scripts/verify_net.py`).

| Network, no king buckets | Products | Cycles a searched position, against today's | File |
|---|---:|---:|---:|
| today's (no hidden layers, 1024) | – | 0% | 12.7 MB |
| ordinary, 1024 | 1024 | +35% | 1.9 MB |
| ordinary, 768 | 768 | +17% | 1.5 MB |
| **clash half, 768** | 768 | not measured apart: the same work as ordinary 768 | 1.5 MB |
| clash all, 768 | 1536 | +41% | 1.7 MB |
| ordinary, 512 | 512 | −2% | 1.0 MB |
| **clash all, 512** | 1024 | +16% | 1.1 MB |

Three middlegames, 150,000 positions each, best of eight, cycles counted by the processor (`scripts/cycles.py`). The networks are narrowed copies of one trained network; in the "all" rows the crossed products weigh nothing, so the tree is that of the ordinary network and only the cost differs.

**Prior work.** The documentation of Stockfish's trainer, its feature-transformer code, the multi-layer example of the bullet trainer and the Chess Programming Wiki all describe products within a side followed by putting the sides next to each other; none has a product across them. Multiplying two views of the same input is old in general (bilinear and factorisation models). Not finding it in these places does not prove that no engine has tried it.

**Not known yet: whether it plays better.** The first runs, 0.6 million positions, are far too small to judge. `shapes-6` trains clash half 768, clash all 768, clash all 512 and a 768 with king buckets on the same 400 million positions as `shapes-5`, which has the ordinary 768 and 512. The error inside the search and then games decide.

### Against Stockfish 19: size and speed

Stockfish 19 as installed by Homebrew, one thread, Apple M2, four positions of 200,000 nodes, best of six, start-up cost taken off (`scripts/speed-against-stockfish.py`).

| | Network in memory | Cycles a node | Against Stockfish |
|---|---:|---:|---:|
| Stockfish 19 (1024 → 32 → 32 → 1) | 109 MB | 6,343 | 1.0x |
| Stardust, ordinary 768 (the same work as clash half 768) | 1.5 MB on disk | 1,783 | 3.6x faster |
| Stardust, clash all 512 | 1.1 MB on disk | 1,763 | 3.6x faster |

Two cautions. This is the whole search, not the network alone, and the engines do not count nodes in the same way or do the same work at each. And more nodes a second is not more strength: Stockfish prunes better and its network judges better.

### Checks before money is spent

1. Clash half 768 against the ordinary 768 on the same 400 million positions, from two random starts each. The difference must be larger than between two starts.
2. The same with a tenth of the positions from inside the search.
3. Clash half 768 with 32 neurons in the first hidden layer instead of 16; and an ordinary 768 with king buckets.
4. Error inside the search, then 400 games of the best against today's network and the ordinary 768.

## Deeper, wider, and a first layer that only counts (27 December)

**What others measured about depth.**

- Stockfish doubled its first hidden layer from 16 to 32 neurons in SFNNv13 ([commit](https://github.com/official-stockfish/Stockfish/commit/a6d055d7e27ab3e29a42e8b94215102824760057)). It failed in fast games and passed in long ones, so thicker heads pay when there is time.
- Viridithas ([notes](https://github.com/cosmobobak/viridithas/blob/master/notes/networkhistory.txt)) tried a third hidden layer with a skip connection (−1.3 ± 2.4 at fixed nodes, with other changes), a skip from the first layer (−10.2 ± 2.6) and 64 neurons in the second (−2.8 ± 2.4 at fixed nodes). Simply adding ordinary layers has not paid there, nor in our own three layers against two (0 ± 46).
- In theory one more layer can be worth exponentially many neurons for some functions ([Eldan and Shamir](https://arxiv.org/abs/1512.03965)); that is a proof about constructed functions, not about chess.
- On tables of features, networks of residual blocks rank ahead of plain stacks of layers ([Gorishniy and others](https://arxiv.org/abs/2106.11959): average rank 3.3 against 4.8 on 11 data sets). Layers that multiply two halves beat ordinary ones at equal size in Transformers ([Shazeer](https://arxiv.org/abs/2002.05202)).
- In Hex, ten times the training compute replaced about fifteen times the search ([Jones](https://arxiv.org/abs/2104.03113)). It does not separate depth from width.

So depth here comes as **gated residual blocks**, not as more plain layers: s becomes clip(s + clip(Us + b) · (Vs + c)). V starts at zero, so a block adds nothing until it has learned something. Four blocks make eight more layers, ten in all after the first. In int8 a block costs about 125 cycles a node.

**A first layer that only counts.** The first layer has never needed multiplication: a move adds and subtracts rows. What costs is moving 16-bit numbers. Stockfish's documentation explains that its running sums cannot be bytes, because they would overflow ([nnue.md](https://github.com/official-stockfish/nnue-pytorch/blob/master/docs/nnue.md)). If every weight is a whole number of steps from −3 to 3 (three bits), 32 pieces add up to at most 96, and with a bias of at most 31 to 127: a byte always holds it. Each neuron has its own step size, learned. Then 2,048 neurons take the memory traffic of 1,024. With −1, 0, 1 a neuron only counts pieces for and against. Three-valued weights are known from language models ([BitNet on processors](https://arxiv.org/abs/2410.16144)); in a short search we found no chess or shogi network with a byte accumulator or such a first layer. For the later layers three values bring no speed: one instruction already multiplies and adds 16 bytes.

First runs, 256 neurons, 1.8 million positions, far too few to judge: held-out error 0.00533 with ordinary weights, 0.00537 with three bits, 0.00552 with three values. The engine agrees with the trainer to 0.33 centipawns on all three.

**Cost of the whole search**, cycles a node on an M2 (`scripts/speed-against-stockfish.py`; widened copies of one network, so the tree is the same):

| Network | Cycles a node | Against Stockfish 19 |
|---|---:|---:|
| Stockfish 19 | 6,424 | 1.0x |
| today's | 1,560 | 4.1x faster |
| two hidden layers, 1,024 | 2,050 | 3.1x |
| **deep 1,024**: 32, 32 and four blocks | 3,010 | 2.1x |
| 2,048: 32 and 32 | 4,187 | 1.5x |
| **deep 2,048** | 4,713 | 1.36x |

The byte accumulator is not in the engine yet; these figures use 16-bit sums. Deep 2,048 takes three times the time of today's network, so it must judge much better to win games on a clock.

**Test.** `shapes-6`: clash half 768, clash all 512, 768 with king buckets, and clash half 768 with 32 neurons in the first hidden layer. `shapes-7`: deep 1,024, the same without blocks, deep 2,048, deep 2,048 with three bits. `shapes-8`: deep 2,048 with three values, clash half 1,024, deep 1,024 without products across the sides, deep 1,024 from a second start. 400 million positions each.

## Ten thousand neurons that only count (27 December)

How large can the first layer be at Stockfish's speed? The byte accumulator is now in the engine (`SDNNUE11`), with three more changes that make width cheap:

1. **Counts.** Weights are whole steps from −3 to 3, or −1 to 1. The sums fit in a byte (at most 127), so an update is additions and subtractions of bytes.
2. **Shifts.** Each neuron's step is a power of two. Its value is the count shifted left, not multiplied. Multiplying the steps had been the largest cost at this width.
3. **Pooled products.** Four neighbouring products are added up into one input of the next layer: one instruction for sixteen products, and a quarter of the weights after it. Sums of products of learned projections are known from joining images and questions ([Yu and others](https://arxiv.org/abs/1708.01471), factorized bilinear pooling). We have not seen them in a chess network, after a short search.
4. **Panels.** The first layer can be cut into slices, each read by its own 16 hidden neurons.

All these networks contain the same small network, padded to size (`scripts/widen.py`), so all search the same tree and only the cost differs. Cycles a node for the whole search on an M2, best of four runs, two hidden layers of 32 and four gated blocks:

| Neurons a side | Cycles a node | Against Stockfish 19 | File |
|---|---:|---:|---:|
| today's 1,024, no hidden layers | 1,474 | 4.2x faster | |
| 2,048 | 2,777 | 2.2x | 2.1 MB |
| 4,096 | 4,005 | 1.54x | 4.0 MB |
| 4,096, two panels | 3,584 | 1.72x | |
| 8,192 | 6,795 | 0.91x | 7.7 MB |
| 8,192, two panels | 5,637 | 1.09x | |
| 10,240 | 7,914 | 0.78x | 9.5 MB |
| **10,240, two panels** | 6,662 | **0.92x** | 8.8 MB |
| 16,384, two panels | 9,587 | 0.64x | 14.0 MB |

Stockfish's own network is 109 MB. The first version, with 10,240 products read one by one and in four panels, ran at 0.57x to 0.62x.

What these numbers do not say:

- **Strength.** The networks are padded, not trained. 10,240 neurons cost 4.5 times today's network a node, which must be won back by judging better.
- **Other processors.** An M2 has 16 MB of fast shared cache. The first-layer table of 10,240 neurons is 7.9 MB; tournament machines with small caches may slow down much more. Not measured. The Intel and AMD version passes the same tests, under emulation.
- Engines count nodes differently.

**Agreement.** Trained for minutes, networks with three bits (512 wide, pooled) and three values (1,024 wide, pooled, two panels) score the same in engine and trainer to 0.25 centipawns on 4,500 positions.

**Training.** With one king bucket there are only 768 inputs, so the trainer now computes the first layer as one matrix product instead of adding up 32 rows a position. Speed on a graphics card is not measured yet.

**Two results against earlier ideas**, 400 million positions each, one start each: products across the sides do not lower the held-out error at 768 neurons (0.00245 against 0.00243 without them); 1,024, 768 and 512 neurons reach 0.00239, 0.00243 and 0.00248. Width pays; the clash needs longer training before a verdict.

**What each choice costs**, measured locally in one session, pooled counting networks, cycles a node (best of five; Stockfish 19 took 6,739 here and 6,153 to 6,915 across sessions, so differences under 10% between sessions mean little). Networks with fewer than four blocks score differently, so their trees differ too.

| Hidden neurons, blocks | 4,096 | 8,192 | 10,240 |
|---|---:|---:|---:|
| 32, none | 3,383 | 5,480 | 6,501 |
| 32, 2 blocks | 3,287 | 5,642 | 6,614 |
| **32, 4 blocks** | 3,413 | 5,810 | 6,770 |
| 32, 8 blocks | 4,203 | 6,308 | 7,341 |
| 64 in four panels, 4 blocks | 4,202 | 6,354 | 7,278 |
| 64 in two panels, 4 blocks | 4,290 | 7,294 | 8,518 |

Depth is nearly free in a wide network: at 10,240 neurons four blocks, eight layers, cost 4%.

**Next runs**: `count-10k` and `count-4k`, three bits each. Speed is only measured locally.
