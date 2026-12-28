# Training Stardust

Stardust's network trains on Kaggle's free compute (5 CPU notebooks at a time, 30 GPU hours a week) or on a rented GPU. `kaggle/launch.py` drives everything from your own machine with the [Kaggle CLI](https://github.com/Kaggle/kaggle-api):

```bash
pip install kaggle && kaggle auth login
python3 kaggle/launch.py status
```

Use a Kaggle account with notebook Internet access and GPU access for the
training runs. Run the examples from the repository root.

## Data rule

Training data has three sources: Stardust's self-play, Lichess games scored by Stardust's own search (`score-games`; Lichess supplies only positions and results), and, from December 2026, Leela Chess Zero's public training data with Leela's own evaluations, the data Stockfish's networks are trained on. Leela data is far larger and more varied than anything Stardust can generate on free compute. Stockfish's evaluations are never used.

## Score Lichess games

The [games notebook](../kaggle/games.ipynb) streams one month of rated standard
games from the [Lichess open database](https://database.lichess.org) on a CPU.
A seed selects the month: `1` is January 2023, `2` is February 2023, and `13`
is January 2024. Only choose months already available in the database.

```bash
python3 kaggle/launch.py games 1 2
python3 kaggle/launch.py status
```

Each run feeds `FEN|result` lines to `stardust score-games`, which scores
positions using Stardust's own search. Lichess provides the games and results,
not the evaluations. Output parts are named `games-SEED-PART.bin`. Leave the
notebooks' outputs on Kaggle: `launch.py train` adds the completed `games`
and `gen` runs as notebook inputs for evaluation-network training.

To run the notebook manually, upload `kaggle/games.ipynb`, choose **Accelerator:
None**, turn **Internet** on, choose the `SEED` in the first code cell, and
select **Save Version → Save & Run All**. Use a new seed for a different month.

## Leela data

Leela-scored training files in Stockfish's `.binpack` format (for example
`xushawn/test80-bt4-relabel` or `vondele/linrock_relabel_1` on HuggingFace) become
Stardust records with `tools/binpack-text`, a separate program because the
`sfbinpack` crate it uses is GPL-3.0. It never goes into the engine:

```sh
cd tools/binpack-text && cargo build --release && cd ../..
tools/binpack-text/calibrate.sh month.binpack     # pick the scale with the lowest loss
tools/binpack-text/target/release/binpack-text --keep 4 --scale S month.binpack \
  | target/release/stardust convert --data - --out month.bin
```

It drops search-tree samples, positions without a score, the first 16 plies and
scores beyond 10000 raw units, and keeps one in `--keep` of the rest at random;
`convert` then drops positions in check and capture or promotion moves. One core
handles about 330,000 positions a second.

Calibrate every dataset: binpack scores are not centipawns, and the right
`--scale` differs between datasets (on nnue-pytorch's Stockfish-scored sample it
is about 450-500, not the 304 of Stockfish's own conversion). Wrong scales make
the targets too confident or too timid. Only Leela-scored files are used, never
Stockfish-scored ones (`nodes5000pv2_UHO`, `data_d9`, `dfrc_n5000`).

[Leela Chess Zero's data announcement](https://lczero.org/blog/2021/06/the-importance-of-open-data/)
links the ODbL 1.0 for the database and the Database Contents License for the
individual contents. Keep the ODbL and Leela Chess Zero attribution when
publishing converted datasets.

When releasing a network trained with this data, including a warm start from
a Leela-trained checkpoint, put the credit next to the network download or in
the release notes for the binary that embeds it. Name the actual data source
and link the Leela Chess Zero data notice. For example:

> This network was trained in part on public training data from the Leela
> Chess Zero project (ODbL 1.0):
> https://lczero.org/blog/2021/06/the-importance-of-open-data/

The research behind this is in the project's local notes
(`data/reports/NNUE training with Leela data.md`).

## The NNUE evaluator

```bash
python3 kaggle/launch.py gen 1 2          # self-play positions (CPU)
python3 kaggle/launch.py games 1          # a month of strong Lichess games, scored by Stardust (CPU)
python3 kaggle/launch.py train 8          # continue the installed network on all data so far (GPU hours)
```

Training starts from `nets/stardust.nnue`, so every hour improves an engine that is already strong.

## Testing and installing

Long games decide. Fast games are only screens: a result at 20 ms has reversed at longer time controls before.

```bash
tools/quick.sh new.nnue                       # vs the base network, 60+0.6, SPRT
SF=3190 tools/quick.sh                        # vs Stockfish at UCI_Elo 3190
```

Install a winner as `nets/stardust.nnue`, commit and push. After a new network, `tools/tune.sh` (or `launch.py tune`) retunes the 41 search settings in `nets/stardust.prune`.
