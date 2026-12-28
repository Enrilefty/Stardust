# Ideas and propositions

Proposals only, recorded on 2026-12-16 at the author's request. **Do not implement any of these without the author's go-ahead.** The common thread: several tiny networks (about 128–256 neurons each) working together instead of one wide one. Accumulator updates cost in proportion to total width, so a team of tiny nets, of which only some are updated per move, can buy back depth.

| # | Idea | How it works | Speed | Why it might help |
|---|---|---|---|---|
| 1 | Phase specialists | One tiny net per kind of position (opening and middlegame, simplified middlegame, endgame), chosen by piece count; only the one in charge is evaluated and updated, refreshed when the phase changes | about 4–5× fewer updates than the 1024 | each net learns a narrower job; captures change the phase rarely along a line |
| 2 | Team by feature | Separate tiny nets for pieces, pawn structure and king safety (attacks on the king zone), outputs summed like classical terms | pawn net cached by pawn hash, nearly free | a learned version of the material / pawns / king-safety split |
| 3 | Disagreement as doubt | 2–3 tiny nets on the same inputs, trained apart; average them, use their spread as uncertainty in the margins | slower; use only where it decides search effort | deep-ensemble spread is a well-tested uncertainty estimate; compare with the uncertainty head and \|correction\| |
| 4 | Cascade | A tiny net everywhere; a second tiny net only near the search window or when the first is unsure | close to the tiny net's cost | spends evaluation effort only where it can change a decision |
| 5 | Gated mixture of experts | A very small gate net picks the top expert (or two) per position, instead of a fixed piece-count rule | close to one expert's cost if top-1 | lets the data decide the specialisation |
| 6 | Learned corrector | A tiny net trained on the main net's error (boosting), from material, pawns and king positions | cheap; can be cached | a learned form of correction history |
| 7 | Board-region nets with shared weights | One tiny net applied to each quadrant or king side, shared weights, outputs summed | small | weight sharing means more training signal per weight: data efficiency |
| 8 | Distil Nova into tiny nets | Use Nova as the teacher for the tiny nets | n/a (training only) | turns Nova's training into Elo without its slow head |
| 9 | Hard-example second net | Train net 2 mainly on positions net 1 gets most wrong (see issue #43), and add or route to it | as 4 or 5 | each net covers the other's blind spots |
| 10 | Endgame specialist for 8–12 pieces | A tiny net trained on positions near the tablebase range, with tablebase-derived labels where possible | as 1 | Syzygy covers 7 pieces and fewer; the step just above is where small engines misjudge |

First test, when the author asks for one: idea 1 (three 256-wide specialists on the Leela data) against the 1024 on held-out loss, nodes per second and depth on the same positions, then 60+0.6 games against Stardust 1.0.

### From other games

| # | Idea | Where it comes from | Chess version |
|---|---|---|---|
| 11 | N-tuple pattern tables | Logistello (Othello) and 2048 / Connect-4 programs: many small lookup tables, each indexed by the contents of a fixed group of squares, one set of tables per game stage | tables over pawn chains, king shelters and files, summed; a lookup is faster than any network and could be the "pieces team" of idea 2 |
| 12 | Learning from later positions (TD(λ)) | TD-Gammon (backgammon) | train each position towards the evaluation a few moves later in the game, mixed with the result, instead of the result alone |
| 13 | Auxiliary targets | KataGo (Go): ownership and final-score heads made training several times more data-efficient | predict which side controls each square, whether a pawn promotes, the material change over the next plies (issue #42) |
| 14 | Pessimistic leaf with several opponents | Pluribus (poker): leaves are valued against several continuation strategies, not one | score a quiet leaf as the minimum over two tiny nets (or the main net and a pessimistic one), at critical nodes only |
| 15 | Guaranteed structures | Hex programs' "virtual connections", proven before search | detect proven patterns (unstoppable passed pawn, known fortress, wrong-bishop draw) and return or clamp the score before searching |
| 16 | Exploiter training | AlphaStar's league (StarCraft): agents trained only to beat the main one | search for positions where our eval is most wrong (against a deeper search or Leela's score) and add them to training (issue #43) |
| 17 | Mate prover inside search | Shogi engines' df-pn mate search (issue #40) | a bounded proof-number probe at nodes with forcing moves |
| 18 | Solved data as the teacher | Chinook (checkers) endgame databases | train the endgame specialist on tablebase results (issue #44) |

### From large-model (LLM) work

| # | Idea | LLM origin | Chess version |
|---|---|---|---|
| 19 | Sparse mixture of experts with a balancing loss | MoE language models (top-1 or top-2 routing) | the gated team of idea 5, with a loss that keeps every expert in use |
| 20 | Speculative search | Speculative decoding: a small model drafts, the big one checks | a tiny net searches a few plies ahead to propose the best move and order moves; the main search verifies |
| 21 | Early exit | Mixture-of-depths and early-exit transformers | skip the hidden layers when the first output is already far outside the window |
| 22 | Very low-bit weights | BitNet-style 1.58-bit and int4 models; quantization-aware training | ternary or int4 first-layer weights: a smaller cache footprint and faster accumulator updates |
| 23 | Pruning dead neurons | Lottery-ticket and structured-pruning work | measure how often each of the 1024 neurons fires and drop the rarely used ones, then fine-tune: a narrower, faster net with the same loss |
| 24 | Low-rank adapters | LoRA | one shared base net plus a tiny low-rank adapter per phase: specialists at almost no extra size |
| 25 | Compute-optimal size | Chinchilla scaling laws; Jones (2021) on board games | a small sweep of widths against data size to pick the width our data can actually fill |
| 26 | Weight averaging | EMA, stochastic weight averaging, model soups | average the weights of the last epochs, or of runs started differently; free accuracy at no inference cost |
| 27 | Learning from comparisons | Preference learning (Bradley-Terry, as in RLHF reward models) | train on "after move A is better than after move B" pairs from searches, alongside scores |
| 28 | Self-supervised pretraining | BERT-style masked prediction | pretrain the first layer to predict hidden pieces in unlabelled positions, then fine-tune on scores: more data efficiency |
| 29 | Data quality over quantity | Filtering and deduplicating web data (issue #20) | drop duplicate, trivial and badly scored Leela positions before training |
| 30 | More thinking where it is hard | Test-time compute in reasoning models | spend extra time when the eval is uncertain or the best move keeps changing (issue #39) |

The ideas that would cost the least to test: 23 (drop rarely used neurons), 26 (weight averaging), 29 (data filtering) and 11 (pattern tables for pawns).
