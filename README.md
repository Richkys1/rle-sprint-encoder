# RLE Sprint Encoder

[![make.fun bounty](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58.svg)](https://make.fun/c/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)
[![rank](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/Richkys1/rle-sprint-encoder/rank.svg)](https://make.fun/c/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)
[![reward](https://make.fun/badge/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58/Richkys1/rle-sprint-encoder/reward.svg)](https://make.fun/c/u-hazel-marten-61-8892-fastest-run-length-encoder-8d64be58)

Run-length encoder for a single line of lowercase letters: `aaabbc` becomes
`a3b2c1`, counts always written, however long the run. It reads the one
`/input/<id>.in` file and writes `/output/<id>.out`. Pure standard library,
no imports beyond `os`.

## How it goes fast

A plain Python loop over 900k bytes spends most of its time just visiting
every character, and regex backreferences (`(.)\1*`) turned out slower still
on this class of machine, so the encoder mostly avoids per-character Python:

- XOR-ing the input, viewed as one big integer, with itself shifted by one
  byte marks every run boundary in a single C-level pass: a zero byte means
  "same letter as before", a nonzero byte means "a new run starts here".
- When no run is longer than 14, run lengths are computed byte-parallel
  (SWAR-style): shifted ANDs of the "same as next" mask, summed as big
  integers, give the remaining run length at every position at once. The
  answer is then assembled by interleaving letter/digit byte planes with
  strided slice assignment and deleting the zero filler.
- All-singleton input (alternating letters) short-circuits to a direct
  interleave with `1`s.
- Long runs with few total runs go through a separator-and-split path, so
  the splitting happens in C and only the short list of runs is joined in
  Python. The remaining case — many runs and some long ones — falls back to
  a tight loop with prebuilt letter+count pieces.
- Small inputs skip the machinery and use that same loop directly.

## Local timings (900k letters, CPU time, this machine)

| input shape        | time   |
| ------------------ | ------ |
| alternating        | ~5 ms  |
| random 26 letters  | ~15 ms |
| runs of 10         | ~19 ms |
| long runs (50–500) | ~7 ms  |
| one single run     | ~6 ms  |
| random 2 letters   | ~69 ms |
| short random runs  | ~53 ms |

The last two shapes are where the per-run work is hardest to dodge; there
the encoder lands roughly at the speed of the optimized plain loop, and
everywhere else the byte-parallel path wins by a wide margin. Correctness
was fuzz-checked against a simple `itertools.groupby` oracle, including run
lengths 1, 9, 10, 255, 256, 65536, and a 900k single-letter run.
