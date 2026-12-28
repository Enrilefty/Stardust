# Competitive analysis

What the strongest chess engines do, what is unusual in each, and what Stardust can learn from them. Written on 27 December 2026; second, deeper reading of the source code on 28 December.

**The rule for using this file: ideas only.** Most of these engines are under the GPL or AGPL and Stardust is MIT, so no code, tuned number, network or evaluation is taken from any of them, MIT ones included. We read, understand why something works, then design and measure our own.

**How it was made.** The list is the 35 different engines on a CCRL 40/15 page (4 CPU and 1 CPU entries, late December 2026). For 30 of them we read the public repository: the authors' notes, the network layout and the comments and selected parts of the search. On 28 December we went back to the search code of all 30: the main search function of Stockfish, Reckless and PlentyChess in full, most of it for Viridithas and Cinder, the rules and comments of 19 others, and only notes or keyword searches for ShashChess, Gaia, Coda, Triumviratus, Tony and Hobbes's helpers. Not every line of every engine. Four are closed (Torch, Dragon, Fritz, Ginkgo), so only published statements are used. For SugaR AI we found old forks but not the current source. "Measured" means the engine's own author measured it, in that engine. A gain there is not a gain here.

## The short version

1. **The networks have converged.** Stockfish, Triumviratus, PlentyChess, Gaia, Coda, Integral, Cinder, Hobbes, Alexandria, Stormphrax, Viridithas, Quanticade, Raphael, PZChessBot, Devre, Igel, Icarus and Tony use a first layer of about 768 to 1,024 neurons a side, followed by two small layers. Most also give the network **threat inputs** (which piece attacks which) and many **pawn-pair inputs**. The width is the same as ours. What we lack is the small layers and those inputs.
2. **Wider has not paid at equal time for them.** Viridithas tried 2,048, 2,560 and 3,072 neurons: about equal or better at equal positions, no better or much worse at equal time.
3. **The searches share one skeleton,** which Stardust has too. The differences that look worth learning from are about *information*: ordering moves by looking at the replies, knowing in which direction the evaluation is likely to be wrong, and knowing which pieces are attacked.
4. **CCRL has its own conditions,** and they reward a small network that shares its memory, a good AVX2 build and good use of a clock that resets every 40 moves.

## The engines

"Layout" is neurons a side in the first layer, then the small layers. T = threat inputs, P = pawn-pair inputs.

### Open source

| Engine | Language, licence | Network layout | What is unusual or worth learning |
|---|---|---|---|
| [Stockfish](https://github.com/official-stockfish/Stockfish) | C++, GPL | 1,024 → 32 → 32, T, P, 192 sets of small layers | Engines running side by side share one copy of the network in memory. Huge public testing |
| [Triumviratus](https://github.com/Tors3/Triumviratus) | C++, GPL | 1,024 → 32 → 32, T, P, passed pawns | "Experts": the first layer's weights are chosen by the material each side faces. Corrects the evaluation from the *opponent's* last two moves. Publishes what failed, too |
| [Reckless](https://github.com/codedeliveryservice/Reckless) | Rust, AGPL | 768 → 16 → 32, T | Singular test at low depth without a search; reductions look at the distance from the last critical node; credits a quiet move from the score change it caused |
| [ShashChess](https://github.com/amchess/ShashChess) | C++, GPL | From Stockfish | Classifies positions by Shashin's theory (Tal, Capablanca, Petrosian) from win chances, and changes the search to suit; optional tree-sampling search on helper threads |
| [PlentyChess](https://github.com/Yoshie2000/PlentyChess) | C++, GPL | 1,024 → 16 → 32, T, P | More than 15 billion own positions, partly trained on its own larger networks' answers; separate reduction tables for quiet moves, captures and important captures |
| [Gaia](https://github.com/jromang/gaiachess) | Rust, GPL | 1,024 → 32 → gated 64, T, P, 192 sets | **Doubt outputs** and **looking at replies before ordering moves** (both below); small endgame tables built into the program |
| [pawnocchio](https://github.com/JonathanHallstrom/pawnocchio) | Zig, GPL | Small layers, T, P | Hobbes credits its author with inventing pawn-pair inputs; trains partly on games of a tree-sampling engine |
| [Coda](https://github.com/adamtwiss/coda) | Rust, GPL | 1,024 → 32 → 32, T | Written entirely by an AI under human direction; history split by whether a move leaves or enters an attacked square; bonuses for escaping threats, discovered attacks and safe checks |
| [Integral](https://github.com/aronpetko/integral) | C++, own terms | 768 in its notes, 1,024 in current code → 16 → 32, T, P | The fifty-move counter is an *input* of the network, so it learns when a position is drifting to a draw |
| [Cinder](https://github.com/brunocodutra/cinder) | Rust, GPL | 1,024 → 32 → 64, T, P | A king bucket for every square; neurons reordered so that more work can be skipped; trained on Leela data, as ours is |
| [Hobbes](https://github.com/kelseyde/hobbes-chess-engine) | Rust, MIT | 1,024 → 16 → 32, T, P | A public diary of 49 networks with the gain of each step (below) |
| [Obsidian](https://github.com/gab8192/Obsidian) | C++, GPL | 1,536 → 16 → 32 | Strong without threat inputs; trained on Leela data. Last public change October 2025 |
| [Alexandria](https://github.com/PGG106/Alexandria) | C++, GPL | 1,024 → 16 → 32, T, P | Trained on Leela data; prunes by the depth a move would have after its reduction |
| [Stormphrax](https://github.com/Ciekce/Stormphrax) | C++, GPL | 1,024 → 32 → 64, T, P | Fast threat updates; a skip connection past a small layer; only its own data |
| [Caissa](https://github.com/Witek902/Caissa) | C++, MIT | 768 → 16 → 32, T | Triumviratus credits it with starting correction history (October 2023); drops its older games from training; 16 sets of small layers by pieces and queens; tuned for very fast games |
| [Viridithas](https://github.com/cosmobobak/viridithas) | Rust, AGPL | 1,024 → 32 → 32, T, P | A long public diary of failed and successful networks (below); removes threat inputs that say little |
| [Astra](https://github.com/h1me01/Astra) | C++, GPL | 1,536 → 16 → 32 | Moved from Leela data to 12 billion own positions over 21 networks |
| [Berserk](https://github.com/jhonnold/berserk) | C, GPL | **512** → 16 → 32 → 32, T | The narrowest first layer here, still in the top 20; reductions in 1/1024 of a ply |
| [Tarnished](https://github.com/Bobingstern/Tarnished) | C++, GPL | 1,792 → 16 → 32 → 32 | Relabels its positions with a 4,096-neuron teacher network |
| [Halogen](https://github.com/KierenP/Halogen) | C++, GPL | 768 → 16 → 32, T | After a null move cut, a check that keeps null moves off for part of the subtree; threads vote on stopping |
| [PZChessBot](https://github.com/kevlu8/PZChessBot) | C++, AGPL | 1,024 → 16 → 32, T | By two high-school students. Corrections kept separately for pawns, other, minor and major pieces |
| [Quanticade](https://github.com/Quanticade/Quanticade) | C, GPL | 1,024 → 32 → 32, T, P | The low-depth singular test without a search, as in Reckless |
| [Clover](https://github.com/lucametehau/CloverEngine) | C++, GPL | 1,280, **no small layers** | The nearest to our design: one wide layer, no threat inputs. Last public change September 2025 |
| [Raphael](https://github.com/Orbital-Web/Raphael) | C++, AGPL | 1,024 → 32 → 32, T | From about 1,970 to 3,716 on CCRL Blitz in a year and a half, by its own table |
| [Horsie](https://github.com/liamt19/Horsie) | C++, GPL | 2,048 → 16 → 32 | The same search as Lizard in another language: +26 ± 7 at 8+0.08 from speed alone |
| [Devre](https://github.com/OmerFarukTutkun/Devre) | C++, GPL | 1,024 → 32 → 32, T, P | A compact, readable engine; more time while the best move keeps changing |
| [Crownd](https://github.com/thomashuijbregts/Crownd) | C++, GPL | 768 → small layers, T | **Stability reductions**: searches one ply less where the score has hardly moved along the line |
| [Icarus](https://github.com/Sp00ph/icarus) | Rust, AGPL | 1,024 → 16 → 32 | Drops the king's own redundant inputs; several builds for different processors |
| [Tony](https://github.com/cturan/Tony) | Own language "T", MIT | 1,024 → 32 → 16 | The author wrote the *compiler* too. Its positions are relabelled with a separate two-billion-weight model |
| [Igel](https://github.com/vshcherbyna/igel) | C++, GPL | 1,024 → 16 → 32, T | Evaluation corrections shared by all threads |

### Closed or not found

| Engine | What is public |
|---|---|
| Torch | Chess.com's engine, announced in 2023 by authors of Ethereal, Koivisto, Berserk and Dragon. No released program, no published network layout |
| Dragon by Komodo | An efficiently updated network trained on Komodo's games, plus much hand-written knowledge; an optional tree-sampling mode meant for setting humans problems. Version 3.3 (October 2023) was expected to be the last |
| Fritz 20 and 21 | Fritz 21 offers playing styles (aggressive, positional, risk-taking). No technical description found |
| Ginkgo | By Frank Schneider; it was the engine in Fritz 17. No technical description found |
| SugaR AI | Derived from Stockfish. Only old copies found, so not analysed |

## Ideas worth learning from

### 1. Look at the replies before ordering the moves (Gaia)

When a position has no remembered best move, most engines order quiet moves by history alone. Gaia looks up what is already stored about the position *after* each quiet move and uses it in the ordering. At deeper nodes with no remembered move, it also evaluates the position after a few of the best-looking quiet moves.

**Why it matters to us:** in our own measurements about 80% of full searches have no remembered move, and the first move is then right less often (84% of cutoffs against 90%). It is the largest gap we know of in our search. We found no measured gain published.

### 2. Doubt with a direction (Gaia)

Two small network outputs estimate how far a short search will land *below* and *above* the evaluation. The first widens margins where we stop because we are winning, the second where we give up because we are losing. The values are centred, so the average margin stays the same.

**Why it matters to us:** Stardust already has an uncertainty output, but with one size and no direction. Our tests found it a weak signal. Direction and centring may be what is missing.

### 3. Know which pieces are attacked (Coda, Reckless, Viridithas, Stormphrax and others)

Move history is kept separately for moves that leave or enter an attacked square, and escaping an attack gets a bonus. We tried it on 27 December in our own form: separate history for moves that leave or enter an attacked square gave a tree of ×0.94 ± 6%, not a clear saving, and points for escaping an attack gave ×1.03. Both are off.

### 4. Credit a quiet move for the score change it causes (Alexandria, Reckless, PlentyChess, Astra)

Alexandria's code notes about +6 Elo. Already on our `search-lab` branch in our own form. Our first version saved about a third of the work to depth 15, but mostly by penalising nearly every quiet move, because a quiet move lowers the score by about 50 points on average. A version measured against that average is being tested.

### 5. Fewer plies where nothing is happening (Crownd)

If the evaluation has stayed within a narrow band for several plies, search one ply less. Cheap to try. The risk is missing slow plans.

### 6. Corrections with more context (Triumviratus)

- Correct the evaluation from the opponent's last two moves, "a fragment of their plan": **measured +2.7 ± 2.2**.
- Keep the corrections separately by how much material is left: +3.2 ± 3.8, so not proven.

### 7. See a repetition coming (most of the top engines)

A small table tells at once whether the side to move can repeat a position, so the draw is seen a move earlier. An early version of ours lost 12.3 ± 10.6 Elo in December (branch `cycle`). A new one is in the main search since 27 December and seems to save about 5% of the positions to depth 15 (5.6 ± 5.0%), so it is on probation.

### 8. Found in the second reading: rules we had never tried

Each is described as an idea; the versions we test are our own, with our own numbers.

| Idea | Seen in | Why it may help us |
|---|---|---|
| A null move that *almost* reaches beta: search the node one ply shallower | Stockfish, Stormphrax, Hobbes, Caissa | A real move is usually better than passing, so the node probably fails high anyway |
| A stored result may end a node only if it fits the kind of node expected there, unless many plies are left | Stockfish, Reckless, Astra, Obsidian, Alexandria, Integral, Cinder | Protects quality: a surprising result deserves a look |
| The *first* move is reduced too at expected cut nodes with no remembered move | Stockfish, Reckless | We only reduce from the third move on. Most of our full searches have no remembered move |
| One ply less when the stored search is much shallower than the one asked for | Viridithas, Hobbes, Tarnished, PlentyChess, Devre, Clover and others | We do it only when there is no remembered move at all |
| ProbCut goes shallower the more the capture wins | Reckless, Viridithas | Same proof, less work |
| No null move when a stored result already says it will fail | Viridithas, in another form Reckless | Saves a search that is known to be useless |
| Giving up on hopeless nodes at any depth, with a margin that grows with the square of the depth | Reckless; Stockfish at any depth | We stop at 3 plies |
| More reduction when the stored score is already at or below alpha | Reckless, PlentyChess | The node is likely to fail low |
| "The score is rising" counts only if none of our pieces hangs | Berserk, Caissa, PlentyChess, pawnocchio, Integral | A rising score means less when we are about to lose a piece |
| A stored score one ply too shallow still counts if it is far beyond the bound | Coda | Saves shallow work, where we are still behind Stockfish |
| In quiescence, a capture must win back what is missing to alpha | Stockfish | Fewer hopeless captures |
| A refutation by several moves also teaches the score corrections | Stockfish, PlentyChess | More to learn from, at no cost |
| A coming repetition teaches the corrections | Viridithas, Integral | The evaluation was wrong if a losing side can force a draw |
| Depth counted in fractions of a ply | Cinder (decimals), PlentyChess and Icarus (hundredths or similar) | Small reductions add up instead of being rounded away. Our own version of carrying the rest (`carry`) lost clearly on 27 December |
| A learned table for how conditions act *together* on a reduction | Hobbes, Tarnished, pawnocchio, Gaia, Cinder | Our reductions only add conditions one by one. It fits our own tools for learning from search logs |

**Two warnings from Coda's notes,** which record tests of rules everyone uses: history-based pruning lost 7 to 9 Elo in three different forms, because history was already used in ordering and reductions; and its losing-capture pruning (−26 without it), hindsight (−18) and exchange pruning of moves (−17) were the ones that mattered most.

### 9. Useful failures

- Triumviratus tried long-term plans in the search (−8.5 ± 8.7 in one form) and knight outposts in the ordering (+0.2 ± 3.9). The network already knew most of it.
- Triumviratus removed a cleverer history update: its gain was within the noise and it cost 1% of the time.
- Viridithas replaced its training scores with those of a stronger teacher network: about −3, no gain. Tarnished does use a teacher, so this is unsettled.

## What the network diaries show

Gains measured by **Hobbes** at 40 s + 0.4 s, each over its previous network:

| Step | Gain |
|---|---:|
| One wide layer (1,280) → the same with two small layers after it | +24.3 ± 7.8 |
| Threat inputs added, even with the first layer cut from 1,536 to 512 | +23.7 ± 7.7 |
| First layer from 512 to 768 | +10.1 ± 4.9 |
| Pawn-pair inputs added | +16.6 ± 6.3 |
| First layer from 768 to 1,024 | +3.6 ± 2.3 |
| Training data balanced by score | +5.8 ± 3.1 |

Neighbouring networks can also differ in data, so each gain may not come from the design alone.

Width in **Viridithas** (no threat inputs in these tests):

| First layer | Equal positions | Equal time |
|---|---:|---:|
| 2,048 | −2.3 ± 2.7, and +21.8 ± 7.1 in another test | −3.1 ± 2.7 |
| 2,560 | +19.0 ± 6.6 | −0.2 ± 1.3 |
| 3,072 (with another kind of output) | −1.2 ± 2.2 | **−32.6 ± 3.4** |

A penalty that keeps more neurons silent, so that more work is skipped, was worth **+5.9 ± 3.1** there.

**What this means for Stardust:**

- We have 1,024 neurons with **no small layers, threat inputs or pawn pairs**. Those are the steps that paid most elsewhere.
- Our own threat test lost (−11.6 ± 9.5) although its error was lower, but it was a different design: only pieces under real danger, no small layers, and 14% slower. The engines above list every attack that matters, in one-byte weights, and update only what a move changes.
- The very wide networks now in training (4,096 and 10,240 neurons) go against this evidence. Their three-bit weights and grouped reading are new, so they may behave differently, but **they must win at equal time, not only at equal positions**.

## Playing for CCRL's conditions

### What is known

| Condition | Source |
|---|---|
| 40 moves in 15 minutes, repeating, scaled to an Intel i7-4770K. Some testers use 15 min + 10 s, one reports 12 min + 8 s | [CCRL conditions](https://computerchess.org.uk/ccrl/4040/about.html), [announcement, November 2026](https://talkchess.com/viewtopic.php?t=87032), [CCRL forum](http://kirill-kryukov.com/chess/discussion-board/viewtopic.php?t=1486&start=100) |
| The scaling is done with **Stockfish 10**, which has no neural network | Same |
| **"All of our current testing uses AVX2 compiles where available"** | The announcement |
| Thinking on the opponent's time is off, books of at most 12 moves, learning off | CCRL conditions |
| Hash 256 or 512 MB, up to four times that for 4 CPUs | CCRL conditions |
| Endgame tables: "4, 5 or 6 pieces" on one page, "3-4-5" on another | CCRL's own pages disagree |
| Testers play many games at once: up to 10 on an i9-10900, 7 on an 8-core machine | Forum posts from 2022, so possibly out of date |

**Not known:** the testers' present machines, whether they use large memory pages, and how they end drawn or lost games early. We found no list.

### How CCRL turns games into a rating

Read on 28 December: [Bayeselo](https://www.remi-coulom.fr/Bayesian-Elo/) by Rémi Coulom, and nine topics of the [CCRL forum](https://kirill-kryukov.com/chess/discussion-board/viewforum.php?f=7) (its first two pages of 64). The forum names Bayeselo for the Chess960 list; we did not find a statement for the main list on the pages we read.

| Fact | Source | What it means for us |
|---|---|---|
| Win, draw and loss each get a chance from the rating difference, the advantage of White (about 33 Elo) and how likely draws are (about 97) | Bayeselo's page | A draw against a stronger engine helps, one against a weaker engine costs. The rating is fitted to all games at once |
| Ratings are pulled together at first: 10 wins out of 10 give only 169 Elo, where one win gives 41 | Bayeselo's page | The first rating of a strong new engine can be too low. It settles with more games, not with better play |
| About 30 games for a pair of engines, up to 100; opponents more than about 400 Elo apart are avoided | [Testing conditions](https://kirill-kryukov.com/chess/discussion-board/viewtopic.php?t=1486) | Opponents will be near our own strength. Scoring well against engines of 3300 to 3600 matters more than crushing weak ones |
| At least 200 games for a version to be in the "pure" list | [Update topic](https://kirill-kryukov.com/chess/discussion-board/viewtopic.php?t=2808) (a post of 2010) | A new version starts from zero: submit seldom, and only when clearly stronger |
| General books of at most 12 moves a side, own book and learning off, no thinking on the opponent's time | Testing conditions | Test from varied openings, never from the start position only |
| Windows programs with AVX2; 256 MB hash and one core as defaults are welcome | [How to get tested](https://kirill-kryukov.com/chess/discussion-board/viewtopic.php?t=11975) | 2.0.0 already has these defaults |
| A one-line answer says engines "built around Stockfish" are no longer tested in the Amateur Series; AI-assisted engines are welcome | [Amateur Series](https://kirill-kryukov.com/chess/discussion-board/viewtopic.php?t=19511) | Our rule of taking no code pays off here too |
| There is another engine called **Stardust Quasar**, already tested there | [Our topic](https://kirill-kryukov.com/chess/discussion-board/viewtopic.php?t=19603) | Our next submission must make clear which Stardust it is |

**What "optimising for CCRL" therefore means:** strength at about 15 minutes for 40 moves on one core with 256 MB, on an AVX2 processor shared with other games, against engines within 400 Elo, from ordinary openings. There is no trick in the rating formula to exploit.

**Where the marks are** (CCRL 40/15, one processor, list of 24 December 2026): the best one-processor entry has 3629 and Stockfish 19 has 3628. A rating of 3400 is about place 150 on the complete list, 3500 about place 94 and 3550 about place 70. That list counts several versions of the same engine.

**When to submit the next version** (proposal, 28 December). Wait for a clearly stronger one, and submit it when all of these hold: about 3500 or more in our own rating test (`python3 kaggle/launch.py gauntlet REF`, games against six engines that CCRL has rated), a clear win over 2.0.0 under CCRL's conditions, and no crash, illegal move or loss on time in at least 500 games, some at the real 40 moves in 15 minutes.

**Main in that test (28 December):** about 3510 ± 19 with v3's network (`a5a770e6`), 420 games at 40 moves a minute: Halogen 12 +24 =53 −7, Carp 3.0.1 +29 =49 −6, BlackMarlin 9.0 +12 =63 −9, Halogen 13 +10 =64 −10, Velvet 8.1.1 +10 =50 −24. The sixth, Stormphrax 5.0.0, stopped with an illegal move in every set and is left out. This is our own estimate, not a CCRL rating; the margin covers the games only, not errors in the opponents' ratings.

**What was wrong in our own tests, and is fixed since 28 December:** no match had ever used a repeating clock; the engine wasted 6 to 7% of one and rushed its time into the last moves; the book was lopsided; the hash was 64 or 128 MB; most matches had no endgame tables; and games ran on every core at once.

### Where the edge could be

1. **A small network under load.** Triumviratus measured one engine losing **46% of its speed** with 18 others running on the same processor, because every copy competes for the same cache. Its network was about 245 MB and Gaia's is 142 MB. Ours is **12 MB**. Ours lost **29%** with 10 copies running on an i5-14600KF (2.62 to 1.87 million positions a second each). The two are not directly comparable: the number of copies and the processor differ, a training was running on ours at the time, and that processor mixes fast and slow cores, which alone lowers the average. Still to do: the same test for Stockfish on the same machine.
2. **Share the network between games.** Stockfish and Triumviratus wrote special code for it. On our `light` branch the network is read directly from the program file, so the operating system should share it between games by itself. The version released today makes a private copy. *To be confirmed with several engines running.*
3. **AVX2 first.** The newer AVX-512 instructions matter little if testers use AVX2 builds. Triumviratus and Gaia ship **one program that picks the best code for the processor**, so a tester cannot choose the slow file. We ship a separate AVX2 file.
4. **Speed compared with Stockfish 10.** The clock is set by Stockfish 10's speed. An engine whose speed depends on wide vector instructions gains on a processor that is relatively better at them. So speed work should be timed on recent Intel and AMD processors, not on a Mac. *This is our reasoning, not a CCRL statement.*
5. **The 40-move clock.** We checked ours: over three games of 40 moves in 30 seconds a side, 3% to 29% of the time was left at move 40, about 10% on average. A small gain is possible by spending it.
6. **Time by effort.** Many engines stop early when nearly all the work went into one move, and think longer when it did not. Stardust uses only how stable the best move and score are.
7. **Do not count on large pages.** On Windows they need a permission that is off by default, so the engine must be fast without them.

**What not to do:** detect the tester or the opponent and behave differently. That would be cheating the list. Everything above makes the engine better for everyone who runs several games at once.

## What Stardust should do, in order

| # | Step | Kind | How we will know |
|---|---|---|---|
| 1 | Order quiet moves by what is known about the replies, in our own design | Search | First-move success without a remembered move (84% today), work to depth 15, move quality |
| 2 | Attack-aware move history and ordering | Search | The same |
| 3 | Speed alone and with several engines running, `light` against the release | CCRL | Positions per second per engine on Kaggle's Intel processors |
| 4 | One program that picks its code for the processor | CCRL | The same moves on every path, no speed lost |
| 5 | Time by effort, and use of the last 10% of the 40-move clock | Clock | Time left at move 40, then long games |
| 6 | See repetitions coming | Search | Drawn positions solved earlier, no speed lost |
| 7 | Two-sided doubt from the network | Network and search | Error of each side on held-out positions first |
| 8 | 1,024 neurons with small layers, full threat inputs and pawn pairs | Network | Long games at equal time against today's network |

Step 8 has the strongest evidence behind it of anything here, but it needs a training run and belongs to the network work. Steps 1 and 2 come first in the search.

**A warning that applies to all of it:** ideas that gain in one engine often do nothing in another. None of these has been shown to help Stardust yet.

## Other sources

[Triumviratus: what is new](https://github.com/Tors3/Triumviratus/blob/main/docs/project/NOVELTIES.md) and [its networks](https://github.com/Tors3/Triumviratus/blob/main/docs/networks/NETWORKS.md) · [Hobbes's network diary](https://github.com/kelseyde/hobbes-chess-engine/blob/main/network_history.txt) · [Viridithas's network diary](https://github.com/cosmobobak/viridithas/blob/master/notes/networkhistory.txt) · [Stockfish's shared network memory](https://github.com/official-stockfish/Stockfish/pull/6988) · [Torch announcement](https://www.chess.com/news/view/torch-chess-engine) · [Dragon 3.3](https://komodochess.com/dragon-3.3.htm) · [Fritz 21](https://en.chessbase.com/post/fritz-21-is-here)
