# Contributing

## Adding a sample

1. Confirm the host exposes real PCIe: `python3 scripts/gpu_identify.py`
   (non-zero exit means the GPU is virtualised and BAR0 cannot be read).
2. `sudo python3 scripts/ad102_collect.py --out-dir data/`
3. `python3 scripts/ad102_decode.py data/<your file>.json` and check that it
   prints `self-check: matches the published shipping spec exactly`. If it does
   not, say so in the issue — a mismatch is more interesting than a match.
4. Open an issue with the JSON attached, plus the board model if you know it.

The `pdi` field is a per-die serial number. Delete it from the JSON if you would
rather not publish it; everything else still decodes. Do not include hostnames,
IP addresses, or anything else about the machine.

A sample is useful when its **cut pattern** differs from the ones already in
`data/`. Another card with an identical fuse configuration adds nothing. The
gaps worth filling are listed in the README under "Open questions".

## Out of scope

Read [SCOPE.md](SCOPE.md) first. Issues and pull requests about fuse
programming, fault injection, VBIOS modification, or board-level hardware
modification will be closed. This repository documents how to read a card's
configuration, not how to change it.
