# The learned move pruner (StarWanderer)

**Ended in December 2026, and removed from the engine on 29 December.** It never beat the hand-written rules. This page keeps how it worked and how it was trained; the results are in [EXPERIMENTS.md](../EXPERIMENTS.md#the-learned-move-pruner-starwanderer) and [section 8.2 of the paper](../../PAPER.md#82-learning-decisions-five-failures).

StarWanderer was Stardust with the hand-written move pruning (move count, futility, history and exchanges) switched off. A small second network decided alone which moves were searched. It shipped next to Stardust up to 2.0.0.

**The code** is in the git history. The last version that has it is commit [`b131ff2`](https://github.com/farilyaz/Stardust/blob/b131ff2/README.md): [`src/worth.rs`](https://github.com/farilyaz/Stardust/blob/b131ff2/src/worth.rs), [`src/variant.rs`](https://github.com/farilyaz/Stardust/blob/b131ff2/src/variant.rs), [`kaggle/train_worth.py`](https://github.com/farilyaz/Stardust/blob/b131ff2/kaggle/train_worth.py), the three `kaggle/worth*.ipynb` notebooks and the network `nets/starwanderer.worth` (408 KB).

```bash
git checkout b131ff2 && cargo build --release   # builds both engines
```

# How it was trained

The guide as it stood while the work was running. The commands need the commit above.

This model is the project's main lever. It looks at the position after each
candidate move and says **explore** or **prune**: pruned moves are not searched,
explored moves get the full search. Its value is the depth it buys in the lines
that matter. It gets most of the CPU: one Kaggle slot runs rounds, the other
four label moves. It is a separate model and label format, not another source
of evaluation-network positions.

The model improves in **rounds** of about two hours, each judged against the last, so the hypothesis is tested several times a day:

1. **Label moves** ([labelling notebook](https://github.com/farilyaz/Stardust/blob/b131ff2/kaggle/worth.ipynb), `launch.py harvest SEED...`,
   2 hours on CPU). `stardust gen-worth --decide 4` takes every 4th position of
   fast self-play games (not in check, not already decided), searches it to
   depth 16 (score V), then searches every legal move to depth 15 with a null
   window at V − 50. A move is *worth exploring* when it scores at least V − 50,
   that is, when a deep search keeps it within half a pawn of the best move;
   about one move in eight is. The position's search fills the hash table, so
   each move's search is cheap: about 240,000 labels an hour per core in
   openings, fewer in complex middlegames (a move needing more than 4 million
   nodes is left unlabelled). Records hold the position after the move and are
   tagged `0xE0 | depth` in byte 31.
2. **Run a round** ([round notebook](https://github.com/farilyaz/Stardust/blob/b131ff2/kaggle/worth-round.ipynb),
   `launch.py worth-round N`). It labels for another half hour itself, trains on its
   own move labels and every finished harvest and earlier round (at most 30
   million, 15 minutes, starting from the champion), checks each version's nodes and agreement with a
   deeper search at depth 13 on 40 positions, one version per core (`stardust depth-check --mode 6`,
   which also prints plain search one ply less as the bar to beat), screens the
   threshold versions against no model at 10+0.1, then plays the best at 60+0.6
   against round N-1's champion and against no model, with `WorthMode=6` (StarWanderer: the model instead of the hand-written move pruning; rounds up to 7 used mode 5).
   `results.txt` has the results; `best.worth` is the champion after the round.

```bash
python3 kaggle/launch.py harvest 1 2 3
python3 kaggle/launch.py worth-round 1
# Later rounds, once the last one completes:
python3 kaggle/launch.py worth-round 2
```

**At least a million labels.** A round labels for 30 minutes, then on until it
has a million move labels in all (its own plus every earlier round's and
harvest's), for at most 90 minutes. With fewer it neither trains nor judges, and
the champion stays: nothing is concluded from small data.

**Evolution.** Each round builds on the last champion in two ways.
*Inheritance:* training starts from the champion's weights (`train_worth.py
--init`), not from the evaluator's neurons again. *Co-evolution:* the champion
plays the labelling games and picks half the labelled positions from inside its
own short searches (`gen-worth --worth CHAMPION --tree 50`), so each generation
learns about the positions its parent's search really reaches. The labels
themselves still come from the plain depth-16 search, never from the pruner.
Harvest notebooks attach the newest finished round for its champion. A round's
model becomes champion only if it beats no model (and the last champion).

**Thresholds.** `kaggle/train_worth.py` sets the prune threshold so that at
most `--dead-miss` of the worth-exploring moves are pruned, and the explore
threshold so that `--recall` of them are explored (0 turns explore off).
`--grid` writes more versions for games to choose from.

**A small local gauge.** `tools/worth-small.sh` labels and trains a model
about 16 times smaller on this machine only, one core at a time: 32 neurons per
side instead of 512, then the same two hidden layers (32, 32) and one output
(about 225,000 weights against 3.6 million, a 409 KB file against 6.5 MB). It
answers quickly whether a label or threshold change helps at all before a
Kaggle round spends two hours on it.

**Earlier: node-level verdicts (retired).** The first designs judged whole
nodes, not moves: worthy (no pruning), dead (searched 1–2 plies shallower) or
unsure, with labels from `--decide 1` (one node per search), `2` (harvested
from iterative deepening; biased, because only about 5% of nodes are revisited
at both depths, the stable ones) and `3` (probed in place). In depth checks
every version did no better than cutting the same share of nodes at random,
and worse than plain search one ply less ([the first paper draft](PAPER-DRAFT-1.md)). `WorthMode` 0 to 4
and the older label kinds still work, as a baseline.

For manual runs, turn **Internet** on in both notebooks. For `worth.ipynb`,
use **Accelerator: None** and change `SEED` for each label run. For
`worth-train.ipynb`, use **Accelerator: None** and add the completed labelling notebook
outputs as inputs before it starts; otherwise the notebook cannot find any
`worth-*.bin` files.

Download `stardust.worth` from the training notebook's output. The notebook
ends with a fast screening match; use the same evaluation network for both
engines to isolate the effect of the worth model in a local long-game test:

```bash
BASE=nets/stardust.nnue tools/quick.sh nets/stardust.nnue stardust.worth
```

The candidate uses `WorthFile`; the baseline does not. The script defaults to
60 seconds plus 0.6 seconds per move. The default baseline in other invocations
is the archived 512-wide evaluation network.
