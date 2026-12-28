# The v5 network: design

Decided on 28 December 2026. Goal: the strongest network we can train, at most 200 MB, first for 10 billion positions, then for 500 billion or more while it keeps improving. A plan, not a result: nothing here is trained yet.

## Layout

Every side sees the board as its own: own pieces first, mirrored when its king stands on files e to h.

| Input | Rows | At one byte a weight | Origin |
|---|---|---|---|
| Piece on a square, for each king square and each of 4 classes of opposing material | 90,112 | 92.3 MB | King squares: Stockfish and others. Material classes: Triumviratus, then Stockfish 18 to 20, each with its own classes |
| Attack pairs: which piece attacks or protects which, from where to where (`src/pairs.rs`) | 54,236 | 55.5 MB | Known in most top engines; the numbering is ours |
| Exchange verdicts: on this square, this piece is lost, or its exchange is even | 1,280 | 1.3 MB | **Ours**; grew out of our en-prise inputs of December |
| Pawn pairs on the same or neighbouring files, and passed pawns | about 4,700 | 4.8 MB | Pawn pairs: Pawnocchio. Passed pawns: Triumviratus |
| Material of both sides as a whole | about 2,000 | 2.0 MB | Proposed by lucario6607 for Stockfish in 2026 |
| **Total** | **about 152,000** | **about 156 MB** | |

Then 1,024 neurons a side, pairwise products, 32 neurons, 32 neurons, and two outputs: the score and **how wrong it may be**. The second steers our pruning and is ours. The small layers exist 32 times, chosen by the number of pieces and by who has a queen.

## Why 1,024 neurons and not more

More inputs cost little: only the rows that change are read. More neurons make every row and every evaluation longer. Triumviratus measured −11% speed for 1,536 neurons and −20% for 2,048, against −7.5% for four times the piece rows. Stockfish went from 3,072 back to 1,024 when it added attack inputs.

## What the attack pairs cost (measured)

40 positions, 100,000 positions searched each, hash 64 MB, Apple M2, best of 3. The attack rows held zeros, so every version searched the same positions.

| Network | Neurons the attack rows reach | Million positions a second | Time |
|---|---|---|---|
| Main (v3) | none | 1.96 | ×1.00 |
| Main | 256 | 1.49 | ×1.32 |
| Main | 512 | 1.39 | ×1.42 |
| Main | 1,024 | 1.21 | ×1.62 |
| 1,024 → 16 → 32 | none | 1.56 | ×1.00 |
| 1,024 → 16 → 32 | 1,024 | 1.07 | ×1.46 |

- Half of the cost is there at 256 neurons already: finding the changed pairs and fetching their rows. That is what to make faster first.
- ×1.62 time is about 1.7 plies at our rate of growth (56,000 positions to depth 14, 175,000 to depth 18).
- The network must repay it. In our move check, four times the positions are worth about 7 per 1,000 moves, so ×1.62 costs about 2.5. Stockfish's search with its own network chose moves 6 (our judge) to 12 (its judge) per 1,000 better than ours at equal positions, and most of that gap is the network.
- Not measured yet: PC processors, and several copies running at once. Both are harder on a large table.

## A cheap first look (measured, for later)

If the score from the pieces alone is already far enough above the window, the attack rows need not be read. Our network's own expected error says what "far enough" is. Counted on the 122,000 evaluations of the bench: a distance of 2 expected errors would settle 18.5% of them, 3 would settle 8.6%. Useful, but not the main lever.

## Tested elsewhere and left out

- Pinned pieces, the squares around the king and safe squares: none beat a placebo of equal size (lucario6607, nettest pull request 1).
- Attacks through a piece (x-rays): used by Coda; gain not published.

## What could be new enough for a paper

1. Exchange verdicts as inputs. We found no other engine with them, in the sources checked so far.
2. A network that states its own expected error, used by the pruning and by the first look.
3. An honest account of a small budget: strength against positions trained, and against speed.

## The first run: 10 billion positions

Two networks side by side on one card, the same except that one lacks the exchange verdicts. Their difference tests claim 1.

Before paying:

1. Engine and trainer give identical inputs and scores.
2. The speed on a PC processor is known, alone and with several copies running.
3. The whole script has run free on Kaggle, and the price per billion positions is measured.

**Success:** winning games at equal time against v3's network. Triumviratus's comparable network was still 86 Elo behind its own predecessor after 45 billion positions, so a loss after 10 billion would not end the plan. The slope decides: a checkpoint at 2.5, 5 and 10 billion, compared at equal positions and at equal time.
