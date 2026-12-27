# Spending

Money for Stardust comes from its community, so every payment is written down here: before it is made as a plan, afterwards with what it really cost and what it bought. Payments are made by the author.

**So far: $10.00 paid in, $9.07 of it used, $0.93 left** (RunPod's own balance, 26 December, 23:15 IST). All three trainings are finished, copied and checked. The machine was deleted the same evening, with the 2.0 billion prepared positions on its disk; preparing them again took 1.9 hours and $0.67 the first time.

## Payments

| Date | Paid to | For | Planned | Actual | Result |
|---|---|---|---:|---:|---|
| 2026-12-25 | RunPod | Deposit for one RTX 4090 for about 20 hours: Basic, Doubletake and Mentor trained on the same data, Basic for longer | $10.00; about $9.20 of it used | $10.00 paid in; $9.07 used | Three rented machines had cards that could not compute (CUDA error 999) and were deleted within two minutes each; the fourth works, rented 25 December 21:52 IST |

Transfer and exchange fees get their own rows. Money left on an account is not spent, but cannot come back from RunPod (its deposits are not refundable), so it is noted under the payment.

**Not recorded at the time:** Nova's first training (December 2026) used a rented 4-core cloud machine. Its cost still has to be filled in.

## Free resources

Kaggle: all matches, tuning and the network trainings of rounds 1 to 4, within its free weekly hours. Leela Chess Zero's public training data (ODbL).

## What the first paid run bought

The card and its disk cost $0.36 an hour. The split is worked out from the hours in the training log; the total is RunPod's.

| Part | Hours | Cost | What came out of it |
|---|---:|---:|---|
| Three machines that did not work | 0.04 | $0.02 | Deleted within two minutes each |
| Preparing 2.0 billion Leela positions | 1.9 | $0.67 | One data set, used by all three trainings |
| Basic, the main network | 10.8 | $3.88 | Error on unseen positions 0.00328 to 0.00308. Games so far: +7.1 ± 11.8 Elo at 60+0.6 (832 games), not yet a proven gain |
| Doubletake | 6.2 | $2.22 | Error 0.00312 to 0.00298. **+33.4 ± 19.1 Elo** over Basic at equal positions a move (376 games); inside v3 it costs about 27% of the speed on an M2, so its long games decide |
| Mentor | 6.15 | about $2.21 | Error 0.00253, the lowest of the three, from a random start. Games inside v3 started on 26 December |

## Plan for the v4 run (not paid yet)

One network: 768 neurons a side, two hidden layers (16 and 32), format SDNNUE05, on about 5 billion Leela positions. One RTX 4090 at $0.34 an hour with 240 GB of disk, about $0.375 together. `scripts/train-v4.sh` trains while the data is converted, so preparation costs little extra time.

| Part | Hours | Cost |
|---|---:|---:|
| Setting up, first data, a short training checked against the engine | about 0.5 | $0.19 |
| Training, with the data still arriving for the first hours | about 24.5 | $9.20 |
| Copying the results | up to 0.75 | $0.28 |
| **Total** | **about 26** | **about $9.70** |

The script ends the training at $9.60 at the latest and the machine then stops itself. It needs a deposit of $10; $0.93 is left from the first run.

Success: at 60+0.6 the new network beats the installed one, both with the search settings unchanged. Lower error alone is not success.

Before paying: the free rehearsal of the whole script passes; the comparison with king buckets and the test of training on search positions are in.

## Plan for the first paid run

One RTX 4090 at $0.34 an hour, with 120 GB of disk about $0.36. The author chose a larger share for the main network.

| Part | Hours | Cost |
|---|---:|---:|
| Checks and preparing the data | about 1 | $0.36 |
| Basic, the main network | about 11 | $4.00 |
| Doubletake | about 6.3 | $2.30 |
| Mentor | about 6.3 | $2.30 |
| Copying the results | up to 0.75 | $0.27 |
| **Total** | **about 25.5** | **about $9.20** |

The training script stops at $9.10, and RunPod is told to stop the machine before $9.50.

## Rules for paid machines

Before paying:

1. The whole job has run from start to end on a free machine, with the version that will be used.
2. The plan is in the table above: what it buys, the most it may cost, and how success will be judged.
3. Deposit only what the plan needs plus a margin. Automatic top-ups are off.
4. Crypto: the coin and the network are the same on both sides, and a small transfer has arrived before the rest is sent.

While it runs:

5. `scripts/train-three.sh` (branch `lab`) tries every training for half a minute before anything slow, counts what is spent, ends at its limit, and stops the machine by itself when the work ends or fails.
6. Results are copied off the machine during the run, not only at the end. **At a balance of zero RunPod deletes a machine without a network volume, with everything on it.**
7. No keys, passwords or private files go on the machine.

Afterwards:

8. Results copied and checked, then the machine is deleted, not only stopped: a stopped one still pays for its disk.
9. The real cost and the result go into the table the same day, also when it failed.
