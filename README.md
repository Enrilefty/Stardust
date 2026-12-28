<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/stardust-logo-white.png">
  <img src="assets/stardust-logo-black.png" alt="Stardust's logo, a spiral galaxy" width="128">
</picture>

<h1>Stardust</h1>

A free and strong UCI chess engine, written from scratch in Rust.
<br>
Also known as **Starbreaker**, its name for the CCRL rating lists.

**[Play it in your browser »](https://stardustchess.online)**

[Download](https://github.com/farilyaz/Stardust/releases/latest)
·
[Paper](PAPER.md)
·
[Documentation](docs/README.md)
·
[Report a bug](https://github.com/farilyaz/Stardust/issues/new/choose)

[![Build](https://img.shields.io/github/actions/workflow/status/farilyaz/Stardust/ci.yml?branch=main&style=for-the-badge&label=build)](https://github.com/farilyaz/Stardust/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-GPL--3.0-blue?style=for-the-badge)](LICENSE)
[![Release](https://img.shields.io/github/v/release/farilyaz/Stardust?style=for-the-badge&label=release)](https://github.com/farilyaz/Stardust/releases/latest)
[![Stars](https://img.shields.io/github/stars/farilyaz/Stardust?style=for-the-badge)](https://github.com/farilyaz/Stardust/stargazers)

</div>

## Overview

Stardust looks ahead with an alpha–beta search and judges positions with its own neural network. The network gives two answers: **who is better, and how sure it is.** Where it is unsure, the search looks more carefully.

Its newest version, **v5**, is in training now. We estimate it at **about 3640 Elo in blitz**. That is our own estimate, from 110 games against ten rated engines at 2 min + 1 s. It is not an official CCRL rating.

![Estimated rating of version 5 as it trains](assets/paper/v5-strength.svg)

## Versions

| Version | Date | Elo (our estimates) | What is new |
|:---|:---|---:|:---|
| **5** (current, in training) | not released yet | **about 3640**, blitz | 150,210 inputs: attacks, exchanges, pawns and material as well as pieces. The version we will submit to CCRL |
| 4 | ended, not released | below version 3 | Three compact networks with hidden layers |
| 3 | not released | about 3510, 40 moves a minute | Trained longer, with a new, leaner search |
| [**2.0.0**](https://github.com/farilyaz/Stardust/releases/tag/v2.0.0) (latest download) | 26 December 2026 | about 3400 * | Trained on Leela Chess Zero's public data, much faster, better use of the clock |
| [1.0.0](https://github.com/farilyaz/Stardust/releases/tag/v1.0.0) | 12 December 2026 | about 3320 * | First release: 1,024 neurons, pruning tuned by self-play |

\* Rougher numbers on another scale, Stockfish's `UCI_Elo` setting, so compare them only loosely with versions 3 and 5. Measured directly, 2.0.0 beat 1.0.0 by +152 ± 36.

Every change is in the [changelog](CHANGELOG.md), and every result, failures included, in the [paper](PAPER.md).

## Install

**Linux and macOS:** this puts the right build for your processor into `~/.local/bin`.

```bash
curl -fsSL https://raw.githubusercontent.com/farilyaz/Stardust/main/install.sh | sh
```

**Windows, or by hand:** download your platform's file from [Releases](https://github.com/farilyaz/Stardust/releases/latest). Take the `avx2` build if your processor has AVX2, as most since 2015 do.

**From source**, with [Rust](https://rustup.rs) 1.95 or newer:

```bash
cargo install --locked --git https://github.com/farilyaz/Stardust
```

Put `RUSTFLAGS="-C target-cpu=native"` in front for a faster build. Check any install with `stardust bench`.

## Use it

Stardust speaks [UCI](https://backscattering.de/chess/uci/) and has no board of its own. Add the `stardust` program as a new engine in a chess GUI such as Cute Chess, Arena, Banksia, En Croissant, Nibbler or Fritz.

| Option | Default | Meaning |
|:---|---:|:---|
| `Hash` | 256 | Memory for remembered positions, in MB |
| `Threads` | 1 | Processor threads |
| `MultiPV` | 1 | How many best lines to show |
| `SyzygyPath` | none | Folder with Syzygy endgame tables |
| `Ponder` | off | Think on the opponent's time |
| `UCI_Chess960` | off | Fischer random chess |

<details>
<summary>From Python, or in engine matches</summary>

With [python-chess](https://python-chess.readthedocs.io/en/latest/engine.html):

```python
import chess, chess.engine

with chess.engine.SimpleEngine.popen_uci("stardust") as engine:
    board = chess.Board()
    print(engine.play(board, chess.engine.Limit(time=1.0)).move)
```

With [cutechess-cli](https://github.com/cutechess/cutechess):

```bash
cutechess-cli -engine cmd=stardust name=Stardust -engine cmd=stockfish \
  -each proto=uci tc=40/60 option.Hash=256 -rounds 10 -games 2 -repeat -pgnout games.pgn
```

</details>

To run the website on your own computer, use `cargo run --release -- serve` and open <http://localhost:8080>.

## Files

| Folder | What it holds |
|:---|:---|
| [`src`](src) | The engine |
| [`nets`](nets) | The networks built into it |
| [`kaggle`](kaggle), [`tools`](tools), [`books`](books) | Training, testing and opening books |
| [`web`](web), [`wasm`](wasm) | The website and the browser build |
| [`docs`](docs/README.md) | Notes, experiments, costs and match records |

The downloads also include `starwanderer`, an experimental and weaker engine from an idea that [did not work out](PAPER.md#82-learning-decisions-five-failures).

## Contributing

People and AI agents are both welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md); [AGENTS.md](AGENTS.md) is a map of the code. Everyone who has helped is in [AUTHORS](AUTHORS).

## Support

The [$STARDUST coin on pump.fun](https://pump.fun/coin/6VUqHfZfeFt1aTf1neNcstCFktr1XrJG2Scv2AdJpump) helps pay for training. [Every dollar spent is listed](docs/SPENDING.md). It is a community memecoin, not an investment product and not financial advice. Memecoins are highly volatile and can lose all their value. The engine is free either way.

## License

Stardust is free software under the [GNU General Public License, version 3](LICENSE). You may use, change and share it. If you pass on a changed version, you must share its source code under the same license. Versions up to 2.0.0 were released under the [MIT license](docs/licenses/MIT-until-2.0.0.txt), and those copies stay under it.

Endgame tables are read through [Fathom](https://github.com/jdart1/Fathom) (MIT). The pieces are the Cburnett set ([BSD](docs/licenses/pieces-BSD.txt)).

## Acknowledgements

The networks are trained on [public data from the Leela Chess Zero project](https://lczero.org/blog/2021/06/the-importance-of-open-data/), available under the Open Database License (ODbL 1.0). Much of it was rescored with newer Leela networks and published by [xushawn](https://huggingface.co/xushawn) under the same license. Thank you both for sharing it. Stockfish's evaluations are never used for training.
