**Version 5 of Stardust, under its name for the CCRL rating lists: Starbreaker 5.0.** Windows and Linux, network built in.

**About 3655 in blitz** (95% range 3624 to 3689) by our own estimate: 100 games at 2 min + 1 s against ten engines rated by CCRL, 22 wins, 65 draws and 13 losses. This is not a CCRL rating. All results, failures included, are in [EXPERIMENTS.md](https://github.com/farilyaz/Stardust/blob/main/docs/EXPERIMENTS.md).

## What is new since 2.0.0

- **A new network**, trained on about 100 billion positions. It has 150,210 inputs: the pieces, which piece attacks or protects which, how exchanges would end, pawns and material. Then 1,024 neurons a side and two hidden layers. It gives a score and how wrong that score may be ([design](https://github.com/farilyaz/Stardust/blob/main/docs/NETWORK-5.md)).
- **A leaner search** that reaches the same depth with fewer positions.
- **Better use of clocks with a fixed number of moves**, such as 40 moves in 15 minutes.
- **The licence is now the GNU GPL, version 3.**

## Which file

- **Windows:** `windows-x86-64-avx2` for processors from about 2013 on, otherwise `windows-x86-64`.
- **Linux:** `linux-x86-64-avx2`, or `linux-x86-64` for older processors.
- `starbreaker-5.nnue` is the network alone, for building from source: `STARDUST_NET=/path/to/starbreaker-5.nnue cargo build --release`.

It is a UCI engine: add it to a chess program such as Cute Chess, En Croissant or Banksia. Checksums are in `SHA256SUMS`. There are no Mac or ARM builds of this version yet; [2.0.0](https://github.com/farilyaz/Stardust/releases/tag/v2.0.0) has them, and the install script still installs 2.0.0.

## Credit

The network was trained on public data from the [Leela Chess Zero project](https://lczero.org/blog/2021/06/the-importance-of-open-data/), much of it rescored with newer Leela networks and published by [xushawn](https://huggingface.co/xushawn), all under the Open Database License (ODbL 1.0). Thank you both. Stockfish's evaluations were not used for training.
