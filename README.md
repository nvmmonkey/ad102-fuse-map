# ad102-fuse-map

A read-only fuse-shadow register map for NVIDIA's **AD102** (Ada Lovelace) die,
derived from seven physical cards, plus the tooling to reproduce it.

[中文说明 / Chinese](README.zh-CN.md) · [Scope and limits](SCOPE.md)

---

## What this answers

The RTX 4070 Ti SUPER ships in two silicon variants: the normal **AD103**
(`10de:2705`, VBIOS `95.03.*`) and a rarer **AD102** one (`10de:2689`, VBIOS
`95.02.*`) built on the same die family as the RTX 4090. The press reported the
die swap in 2024. What nobody had published is a register-level demonstration
that it is the *same die with the same fuse layout* as a 4090, together with the
offsets needed to read any AD102 card's configuration yourself.

This repository provides that, using only privilege-level-0 reads of the
`NV_FUSE` shadow window in BAR0.

### Three findings

**1. `10de:2689` is the same AD102 silicon as `10de:2684`, same fuse layout.**

All seven samples report `PMC_BOOT_0 = 0x192000A1`, PCI revision `0xa1`, and a
`PTOP` topology of 12 GPC × 6 TPC with 6 FBP — the full AD102 floorplan — on
both SKUs. Every floorsweep, identity, defect and chip-probe fuse sits at the
*same offset* on both, and the per-GPC/per-FBP arrays are the same arrays.

**2. The floorsweep accounting closes exactly, on both SKUs.**

The map is not guesswork; it is validated by reconstructing each card's
published shipping configuration from fuse bits alone:

| SKU | from fuses | published spec |
|---|---|---|
| RTX 4090 `10de:2684` | 128 SM / 16384 CUDA / 384-bit / 24 GB / 72 MB L2 / 176 ROP | identical |
| RTX 4070 Ti SUPER `10de:2689` | 66 SM / 8448 CUDA / 256-bit / 16 GB / 48 MB L2 / 96 ROP | identical |

Seven for seven, two SKUs, four board partners, seven distinct dies (2× 4090,
5× 4070 Ti SUPER). 8448 CUDA is 45.8 % of AD102's 18432 and 4 of 6 memory
partitions is 66.7 %, which is exactly what Tom's Hardware reported for this
variant in 2024 — now derived from the silicon instead of from a spec sheet.

**3. A zero in `OPT_*_DEFECTIVE` is not a defect-free certificate.**

On both RTX 4090 samples the defect fuses are coherent: the single cut GPC is
marked in `OPT_GPC_DEFECTIVE`, with matching `OPT_TPC_GPCn_DEFECTIVE`,
`OPT_ROP_DEFECTIVE` and `_DISABLE_CP` bits.

Across the five RTX 4070 Ti SUPER dies the picture is more telling. Four read
**zero** in every `*_DEFECTIVE` register even though 6 of 12 GPCs and 2 of 6 FBPs
are fused off. The fifth — the ZOTAC that cuts GPC 0,1,2,4,5,11 — carries
**non-zero** `OPT_GPC_DEFECTIVE` (`0x800`, GPC 11) and `OPT_ROP_DEFECTIVE`
(`0xC00000`, GPC 11's two partitions). So the `10de:2689` binning flow *does*
write `*_DEFECTIVE` — on defect-driven cuts.

That resolves the earlier question: **`*_DEFECTIVE` is populated for genuine
defects and left zero for probe/segmentation cuts.** A zero therefore does not
mean the die is clean — only that this bank recorded nothing. The Gigabyte die
proves the gap directly: zero in every `*_DEFECTIVE` register, yet
`OPT_FBP_DISABLE_CP = 0x08` / `OPT_LTC_DISABLE_CP = 0xC0` /
`OPT_L2SLICE_FBP3_DISABLE_CP = 0xFF` show FBP3 was disabled at wafer test, and
FBP3 is one of the two FBPs that card cuts (a second ZOTAC shows the same shape
on FBP5). The warning is, if anything, strengthened.

It is blunted further by a blind spot: `OPT_TPC_GPCn_DEFECTIVE` for GPC 7–11 is
not locatable on AD102, so TPC-granularity defects in the half of the die that
stays enabled are invisible to this method regardless.

**Practical consequence: do not price an AD102 RTX 4070 Ti SUPER as a latent
RTX 4090.** A zero in `0x008205C4` does not say the die is whole.

---

## Quick start

No root needed for triage; root is needed only to open `resource0`.

```sh
# 1. Is this host even usable, and which die is it?
python3 scripts/gpu_identify.py

# 2. Collect a read-only dump (one JSON per GPU)
sudo python3 scripts/ad102_collect.py --out-dir data/

# 3. Decode it, with a self-check against the published spec
python3 scripts/ad102_decode.py data/ad102_card_*.json

# 4. Compare samples - this is how the map was built
python3 scripts/ad102_diff.py data/*.json
python3 scripts/ad102_diff.py --correlate data/*.json
```

`gpu_identify.py` exits non-zero when the host hides PCIe. That covers Docker
without passthrough, WSL2 and Hyper-V GPU-PV (`MSFT1000:00` in the device list),
and most sandboxed GPU-rental runtimes. On those hosts `nvidia-smi` works while
`/sys/bus/pci/devices/` has no GPU, and BAR0 work is impossible — check this
before paying for an instance. You need bare metal or a VM with real VFIO
passthrough.

## Repository layout

| path | contents |
|---|---|
| `scripts/ad102_fusemap.py` | the map itself, as data, plus decoding helpers |
| `scripts/gpu_identify.py` | host and die triage, no root, no hardware access |
| `scripts/ad102_collect.py` | read-only BAR0 collector → JSON |
| `scripts/ad102_decode.py` | JSON → configuration report + spec self-check |
| `scripts/ad102_diff.py` | cross-sample differential |
| `data/*.json` | the seven raw dumps behind every claim here |
| `data/ad102_fuse_map.json` | the map in machine-readable form |
| `docs/register-map.md` | the offset table, with confidence levels |
| `docs/findings.md` | the full analysis ([中文](docs/findings.zh-CN.md)) |
| `docs/methodology.md` | how to reproduce and extend the map |
| `docs/references.md` | sources and prior art |
| `results/` | generated reports (`decode.txt`, `diff.txt`, `summary.md`) |

## Sample set

| # | SKU | partner | VBIOS | GPC cut | FBP cut | defect markers |
|---|---|---|---|---|---|---|
| 1 | RTX 4090 | ASUS | `95.02.3C.80.13` | GPC 2 | — | coherent, GPC 2 |
| 2 | RTX 4090 | MSI | `95.02.3C.C0.5F` | GPC 10 | — | coherent, GPC 10 |
| 3 | RTX 4070 Ti SUPER | Gigabyte | `95.02.6C.00.32` | GPC 0–5 | FBP 2,3 | none, **but** FBP3 probe-disabled |
| 4 | RTX 4070 Ti SUPER | ZOTAC | `95.02.6C.00.68` | GPC 0–5 | FBP 4,5 | none |
| 5 | RTX 4070 Ti SUPER | ZOTAC | `95.02.6C.00.68` | GPC 0–4, 11 | FBP 4,5 | none |
| 6 | RTX 4070 Ti SUPER | ZOTAC | `95.02.6C.00.68` | GPC 0–5 | FBP 4,5 | none, **but** FBP5 probe-disabled |
| 7 | RTX 4070 Ti SUPER | ZOTAC | `95.02.6C.00.68` | GPC 0,1,2,4,5,11 | FBP 4,5 | **DEFECTIVE: GPC11 + its ROP; TPC in GPC4,5** |

All seven were short-lived rentals on hosts with real PCIe passthrough. Full
tables: [`results/summary.md`](results/summary.md).

## Open questions — samples wanted

Adding a dump is cheap and the gaps are specific:

1. **`OPT_TPC_GPC7..11_DEFECTIVE` / `_DISABLE_CP` / `_RECONFIG` offsets.** The
   GA102 header only names GPC 0–6. A card with a *partial* TPC cut in GPC 7–11
   and a defect marker for it would pin these down.
2. **`OPT_TPC_GPC8_DISABLE` and `GPC9_DISABLE`.** `0x820780`/`0x820784` read 0
   on all five samples even where `STATUS_OPT_TPC_GPC8` shows a cut, so the raw
   disable fuse for those two GPCs is somewhere else. This is also why one TPC
   per 4070 Ti SUPER die appears in the STATUS view but in no raw array we can
   read.
3. **Does `10de:2689` ever write `*_DEFECTIVE`? — Resolved: yes.** The fifth die
   (ZOTAC, GPC 11 cut) populates `OPT_GPC_DEFECTIVE` / `OPT_ROP_DEFECTIVE`, so
   the bank is written for defect-driven cuts and left zero for segmentation
   cuts. Still open: `OPT_FBP_DEFECTIVE` has never read non-zero on any sample,
   so the defect-vs-segmentation case for a *memory partition* specifically is
   not fully closed.
4. **Sibling SKUs on the same die**: RTX 4090D (`10de:2685`), RTX 6000 Ada, L40,
   and the reported AD102-based RTX 4080. Each is another floorsweep point.
5. **The unnamed 12-wide per-GPC arrays.** Two are now identified (per the
   nv-uefi-unlocker maintainer, issue #328): `0x820DBC` is the per-GPC
   `PES_STATUS` array, and `0x822880` is the STATUS/effective copy of `0x822000`
   (per-GPC ROP partition). `0x822200` (likely per-GPC CPC) is still unconfirmed.

To contribute: run `ad102_collect.py`, confirm `ad102_decode.py` self-checks
against your card's published spec, and open an issue with the JSON. The PDI is
a per-die serial number — drop it if you would rather not publish it, the
decode works without it.

## Scope

Read-only, by design. See [SCOPE.md](SCOPE.md): this project documents how to
*read* a card's configuration and does not contain, and will not accept,
fuse-programming, fault-injection or unlock procedures. Fuses are one-time
programmable; nothing here makes any claim that any configuration can be
changed, and the register map is not evidence that it can.

## Credit

The register *names* come from a decoded GA102 `dev_fuse.h` hardware reference
header published in [`Aubrey3281/90hx-vfi`](https://github.com/Aubrey3281/90hx-vfi)
(`artifacts/maps/ga102_fuse_map.json`). That map covers Ampere GA102; the AD102
offsets, the 12-GPC extension, the relocations and all five samples here are
this repository's own work. Further prior art in
[`docs/references.md`](docs/references.md).

**Provenance / independence.** That upstream `ga102_fuse_map.json` is described
by its own authors as derived from a leaked NVIDIA SDK header, and this
repository does **not** import it. Only the field *names* (labels) follow the
GA102 convention; every *value* here is independently measured from this
repository's own read-only BAR0 dumps and reproduced by the scripts. The content
stands on the measured data alone — the names are labels, not imported content.

## License

MIT for the code and documentation. The dumps in `data/` are measurements of
hardware, published as data.
