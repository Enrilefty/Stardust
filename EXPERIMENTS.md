# Network experiments

Every network shape and training idea tried for version 4, what came out, and why we think so. Failures stay in: they decide where the next money goes, and the paper will need them. Details and method are in [RESEARCH-V4.md](https://github.com/farilyaz/Stardust/blob/v4/RESEARCH-V4.md) on branch `v4`; search experiments are in [AGENTS.md](AGENTS.md) and [BRANCHES.md](BRANCHES.md); money is in [SPENDING.md](SPENDING.md).

**How to read it.** "Error" is the held-out loss on game positions no network trained on; lower is better. Errors are only comparable within one table, because the test positions differ. Margins are 95%. Games at a fixed number of positions a move ignore speed, so a slow network does better in them than on a clock. A shape marked *paused* lost under the conditions given; it was not trained long enough to say what it could become.

## Where it stands (27 December 2026)

| Idea | Verdict | Why |
|---|---|---|
| 10,240 neurons, 3-bit weights, 27 hidden layers | paused | 0.30 times Stockfish's speed on Intel, and loses to v3 at equal positions after a short training |
| 4,096 neurons, the same | paused | 0.50 times Stockfish's speed; not played |
| 1,024 neurons, ordinary weights, 27 hidden layers | paused | 0.55 times Stockfish's speed: the hidden layers were the cost, not the width |
| Fitting the 3-bit step sizes | dropped | no lower error, −30 ± 23 Elo |
| Stretching the 10,240 network's scores to v3's scale | dropped | clearly worse |
| Training on positions from inside searches | **kept** | +44 ± 26 Elo |
| Two small hidden layers (compact) | **in training** | 1.3 to 1.6 times Stockfish's speed |

## 1. The 10,240-neuron network

**The idea.** A very wide first layer whose weights are whole numbers from −3 to 3 (three bits), so that every running sum fits in one byte. On top, a narrowing stack: 128, 64 and 32 neurons, with 12 gated layers at 64 and 12 at 32. Judging much better was meant to pay for being slower.

**Training.** One billion positions, about 1.4 hours on an RTX 4090. The two sizes saw the same positions:

| Error after | 125M | 500M | 1,000M |
|---|---:|---:|---:|
| 10,240 neurons | 0.00260 | 0.00237 | **0.00228** |
| 4,096 neurons | 0.00266 | 0.00244 | 0.00236 |

**Against v3's network, same engine and search** (rented Intel i5-14600KF):

| Match | Won, drawn, lost by the 10,240 network | Elo |
|---|---|---:|
| 30,000 positions a move each | 24, 35, 45 | −71 ± 39 |
| 30,000 against v3's 180,000, for v3's speed | 2, 30, 120 | about −360 |
| its scores stretched 1.4 times, 30,000 each | 27, 38, 103 | −169 ± 45 |

All three were stopped early, once the direction was clear, so the exact numbers are rough. Such short searches also make a speed gap count for more than it does in long games.

**It predicted better and played worse.** On 100,000 Leela positions its error was 0.00214 against v3's 0.00272 (it may have trained on some of them). On positions met inside searches the order turns round:

| Judge: a 40,000-position search by | 10,240 network, main search / quiescence | v3's network |
|---|---:|---:|
| v3's network | 1192 / 1103 | 903 / 828 |
| the 10,240 network itself | 852 / 731 | 680 / 646 |

Section 3 tests the cause.

**Speed: our own forecast was wrong.** An early shape measured about as fast as Stockfish on an Apple M2, and we said so. The deeper final shape was 0.6 to 0.7 times there, and **0.30 times on Intel**, where the later layers cost far more (section 4), and smaller caches may add to it. Three bits did not save multiplications, because an ordinary first layer has none: a move only adds and subtracts rows. They halve the bytes a neuron takes; ten times the neurons is still five times the work.

**What else went wrong**

- 27% of the first hidden layer's neurons ended silent for every position. Waking them every 500 steps, by raising their bias, kept 99 to 100% awake early in the next training, and 90% later on.
- 27% of the 3-bit neurons shrank to the smallest step size, and about half of all first-layer weights wanted to be larger than three steps, where they no longer learned. See section 2.

## 2. Fitting the 3-bit step sizes: no gain

Each 3-bit neuron has a step size, learned by its gradient. Since many ended stuck, we tried choosing the step that loses least of the neuron's weights, and letting weights beyond the limit keep learning. Applied to the finished 10,240 network, the share of the weights lost to rounding fell from 19.4% to 4.1%.

In training it did not help. Networks of 2,048 neurons, 160 million positions each, 400 games at 15,000 positions a move:

| | Error | Elo |
|---|---:|---:|
| learned steps (as before) | 0.00267 | |
| fitted steps | 0.00267 | **−30 ± 23** |

The change was taken back. The stuck steps are real, but they are not what made the wide network lose. The lesson: losing less of the weights is not the same as playing better.

## 3. Positions from inside the search: the first real gain

**Why.** Training positions come from games, without checks and without positions whose best move is a capture. A search asks about hanging pieces and half-finished exchanges all the time. Our networks with hidden layers had beaten plain ones by about 14% on game positions and lost to them in games (−35 ± 25, −61 ± 25).

**What.** `stardust gen-visited` starts searches from Leela game positions, samples what they visit, and scores each sample with a 2,000-position search by v3's network: 42 million positions, made on free Kaggle processors. They became 10% of the training. Same 2,048-neuron network as in section 2, 160 million game positions:

| | Error on 100,000 game positions | Error inside the search, main / quiescence | Elo, 400 games |
|---|---:|---:|---:|
| game positions only | 0.00255 | 1230 / 1170 | |
| with 10% from inside searches | 0.00275 | **782 / 728** | **+44 ± 26** |

Worse on calm positions, better where the search uses it, and stronger. **Error on game positions alone cannot choose a network.** Two cautions: v3's network scored both the added positions and the judge's searches, which flatters the error inside the search (the Elo does not depend on it); and the mixture saw 10% more positions. The games were short.

## 4. Speed against Stockfish 19 on Intel

Both engines built for the same i5-14600KF, one thread, 48 positions from inside searches, 200,000 positions each, while a training used the card and part of the processor. Two runs of the same v3 network differed by 6%.

| Network (first layer → hidden layers) | Positions a second | Against Stockfish 19 |
|---|---:|---:|
| v3: 1,024, none | about 2,170,000 | 2.1x |
| **1,024 → 16 → 32** | 1,633,000 | **1.6x** |
| **1,024 → 32 → 32**, products across the sides | 1,326,000 | **1.3x** |
| Stockfish 19 | 1,042,000 | 1.0x |
| 1,024 → 128 → 64 → 32, 24 gated layers | 559,000 | 0.55x |
| 4,096, 3 bits, the same layers | 512,000 | 0.50x |
| 10,240, 3 bits, the same layers | 308,000 | 0.30x |

**The rule from here on: the main network must be at least as fast as Stockfish on this kind of processor.** More positions a second is not strength by itself: v3 has twice Stockfish's and still loses to it.

## 5. Shapes compared earlier, on Kaggle

400 million positions each, all on the same data, one random start each, so differences of a percent or two mean little:

| Shape | Error |
|---|---:|
| 2,048, 32 and 32, four gated blocks | 0.00237 |
| 1,024 → 16 → 32 | 0.00239 |
| 1,024 → 32 → 32, products across the sides | 0.00240 |
| the same with four gated blocks (8 more layers) | 0.00240 |
| 768 → 16 → 32 | 0.00243 |
| 768 → 16 → 32, half the products across the sides | 0.00245 |
| 768 → 16 → 32 with king buckets | 0.00246 |
| 2,048 with 3-bit weights, four gated blocks | 0.00247 |
| 512, all products across the sides | 0.00248 |

- **Extra gated layers gained nothing at this length** and cost a lot of speed.
- 3-bit weights cost about 4% in error at the same size.
- Products across the two sides, the "clash", have not lowered the error so far.
- An earlier three-layer network was no better in games than a two-layer one (0 ± 46).

The first paid run's Doubletake (−20.0 ± 12.1 Elo) and Mentor (−45.5 ± 17.8) are in [SPENDING.md](SPENDING.md).

## 6. Running now: three compact networks

Side by side on one RTX 4090 for equal time, about 25 hours in all and at most $9: 2.4 billion Leela positions, and 10% from inside searches that the machine's idle processors keep adding to.

1. 1,024 → 16 → 32
2. 1,024 → 32 → 32, with products across the sides
3. 704 → 16 → 32 (704 rather than 700, because processors work in blocks of 32 or 64 neurons)

A smaller test runs beside them: 1,024 → 16 → 32 against a plain network with the same short training, each with and without positions from inside searches. It asks whether section 3 holds for this shape, and whether hidden layers then win games.

**What decides:** games against v3's network, first at equal positions, then at 60 s + 0.6 s. A lower error is not success.

## What we have learned

1. Judge a network where the search uses it, then by games. Error on game positions misled us repeatedly.
2. Measure speed on the kind of processor the games are played on, with the final shape. The Mac flattered the wide networks.
3. *What* a network trains on has so far moved strength more than its shape.
4. Extra depth must pay for its time. Two small layers cost about a quarter of v3's speed, 27 cost about three quarters.
5. Test a change alone, on a small network, before paying for it on a large one.
