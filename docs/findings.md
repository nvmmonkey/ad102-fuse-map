# Findings

Five AD102 cards, collected 2026-12-04/05. Raw dumps in
[`../data/`](../data/), generated tables in
[`../results/summary.md`](../results/summary.md). Every number below is
reproducible with `scripts/ad102_decode.py` and `scripts/ad102_diff.py`.

---

## 1. `10de:2689` is the same AD102 silicon as `10de:2684`, with the same fuse layout

| | RTX 4090 `10de:2684` | RTX 4070 Ti SUPER `10de:2689` |
|---|---|---|
| samples | 2 (ASUS, MSI) | 3 (Gigabyte, ZOTAC ×2) |
| `PMC_BOOT_0` | `0x192000A1` | `0x192000A1` |
| PCI revision | `0xa1` | `0xa1` |
| `PTOP` topology | 12 GPC × 6 TPC, 6 FBP, 6 FBPA | 12 GPC × 6 TPC, 6 FBP, 6 FBPA |
| priv-blocked words in the window | 4348 | 4348 |
| `OPT_PCIE_DEVIDA` / `DEVIDB` | `0x2684` / `0x26C4` | `0x2689` / `0x26C9` |

`PMC_BOOT_0` encodes architecture, implementation and revision; it is identical.
`PTOP` reports the *physical* floorplan, before fuses are applied, and reports
the full AD102 die on both SKUs. The priv-blocked word count being identical to
the word says the two SKUs expose the same privilege-level configuration.

Of 818 non-zero offsets in the union of all five dumps, 592 are identical on all
five cards. Only 28 differ strictly between SKUs, and of those, 4 are identity
fuses (`DEVIDA`, `DEVIDB`, and two feature bits) and the rest are the per-GPC and
per-FBP arrays carrying the different floorsweep. There is no register that
exists on one SKU and not the other.

The practical statement: **the AD102 RTX 4070 Ti SUPER is not "a 4090-family
die"; it is the same die, same stepping, same fuse block, with more of it turned
off.** This had been reported from board teardowns and die markings since 2024
but, as far as a GitHub and web search can tell, never shown at register level.

## 2. The floorsweep accounting closes exactly

Computed from fuse bits only, with no fitted constants:

| sample | SM | CUDA | bus | VRAM | L2 | ROP | matches published spec |
|---|---|---|---|---|---|---|---|
| 4090 ASUS | 128 | 16384 | 384-bit | 24 GB | 72 MB | 176 | yes |
| 4090 MSI | 128 | 16384 | 384-bit | 24 GB | 72 MB | 176 | yes |
| 4070 Ti S Gigabyte | 66 | 8448 | 256-bit | 16 GB | 48 MB | 96 | yes |
| 4070 Ti S ZOTAC #1 | 66 | 8448 | 256-bit | 16 GB | 48 MB | 96 | yes |
| 4070 Ti S ZOTAC #2 | 66 | 8448 | 256-bit | 16 GB | 48 MB | 96 | yes |

66 of 144 SM is 45.83 % and 4 of 6 memory partitions is 66.7 %, matching the
45.8 % / 66.7 % Tom's Hardware reported for this variant in 2024 — derived here
from the die rather than from a spec sheet.

Three independent register families agree on the same cut, which is what makes
this a validation rather than a coincidence:

- **GPC → ROP.** The ZOTAC card that cuts GPC 0–4 and 11 reads
  `OPT_ROP_DISABLE = 0x00C003FF`: bits 0–9 (GPC 0–4 × 2) and bits 22–23
  (GPC 11 × 2). The cards cutting GPC 0–5 read `0xFFF`. The 4090s read `0x30`
  (GPC 2) and `0x300000` (GPC 10).
- **FBP → LTC.** Two LTCs per FBP. Cards cutting FBP 4,5 read
  `OPT_LTC_DISABLE = 0xF00`; the Gigabyte card cutting FBP 2,3 reads `0xF0`.
- **FBP → L2 slices.** A disabled FBP shows `0xFF` in its 8-bit slice mask.
  On the ZOTAC cards the `0xFF` pair sits at index 4,5; on the Gigabyte card it
  sits at index 2,3. The slice masks are otherwise identical across all three
  (`81 42 24 18`), i.e. the SKU-level 48 MB cut is a fixed recipe and only its
  position follows the FBP cut.

## 3. A zero in `OPT_*_DEFECTIVE` is not a defect-free certificate

### What the 4090s show

Both 4090 samples carry coherent defect bookkeeping — the cut matches the
marker, at every granularity:

**ASUS (cuts GPC 2 entirely, plus one TPC each in GPC 0 and 1):**

```
OPT_GPC_DEFECTIVE        0x00000004   GPC 2
OPT_GPC_DISABLE_CP       0x00000004   GPC 2, disabled at wafer test
OPT_TPC_GPC2_DEFECTIVE   0x0000003F   all 6 TPCs of GPC 2
OPT_TPC_GPC2_DISABLE_CP  0x0000003F
OPT_ROP_DEFECTIVE        0x00000030   GPC 2's two ROP partitions
OPT_ROP_DISABLE_CP       0x00000030
OPT_TPC_GPC0_RECONFIG    0x00000001   the single TPC cut in GPC 0
OPT_TPC_GPC1_RECONFIG    0x00000001   the single TPC cut in GPC 1
```

**MSI (cuts GPC 10 entirely, one TPC in GPC 2, one TPC in GPC 0):**

```
OPT_GPC_DEFECTIVE            0x00000400   GPC 10
OPT_ROP_DEFECTIVE            0x00300000   GPC 10's two ROP partitions
OPT_TPC_GPC2_DEFECTIVE       0x00000002   TPC 1 of GPC 2
OPT_TPC_GPC2_DISABLE_CP      0x00000002
OPT_L2SLICE_FBP5_DEFECTIVE   0x00000002   one L2 slice in FBP 5
OPT_L2SLICE_FBP5_DISABLE_CP  0x00000002
OPT_TPC_GPC0_RECONFIG        0x00000001
```

Note that the MSI card's defect markers do not coincide with the ASUS card's —
`OPT_TPC_GPC2_DEFECTIVE` is `0x3F` on one and `0x02` on the other — so these are
genuinely per-die, not an SKU constant. The mechanism works, and we can see it
working.

### What the 4070 Ti SUPERs show

All three: **every readable `*_DEFECTIVE` register is zero**, while 6 of 12 GPCs
and 2 of 6 FBPs are fused off. `OPT_GPC_DEFECTIVE`, `OPT_FBP_DEFECTIVE`,
`OPT_FBIO_DEFECTIVE`, `OPT_LTC_DEFECTIVE`, `OPT_ROP_DEFECTIVE`,
`OPT_PES_DEFECTIVE`, `OPT_TPC_GPC0..6_DEFECTIVE`, `OPT_L2SLICE_FBP0..5_DEFECTIVE`
— all zero. Every `_RECONFIG` is zero too.

Taken alone that reads as "pristine die, pure product segmentation", and that is
what enthusiast forums are currently concluding about these cards.

### Why that conclusion does not hold

**(i) One of the three dies carries wafer-test disables.** The Gigabyte sample:

```
OPT_FBP_DISABLE_CP           0x00000008   FBP 3
OPT_LTC_DISABLE_CP           0x000000C0   FBP 3's two LTCs
OPT_L2SLICE_FBP3_DISABLE_CP  0x000000FF   all 8 L2 slices of FBP 3
```

FBP 3 was disabled at chip probe, and FBP 3 is one of the two FBPs that card
cuts (`OPT_FBP_DISABLE = 0x0C`, FBP 2 and 3). So on this die something about
FBP 3 was decided at wafer test — while `OPT_FBP_DEFECTIVE` stayed zero. A zero
there therefore demonstrably fails to record a real wafer-test event.

**(ii) The cut position varies within the SKU.** Three `10de:2689` cards, three
different patterns:

| sample | GPC cut | FBP cut |
|---|---|---|
| Gigabyte | 0,1,2,3,4,5 | 2,3 |
| ZOTAC #1 | 0,1,2,3,4,5 | 4,5 |
| ZOTAC #2 | 0,1,2,3,4,11 | 4,5 |

If every `10de:2689` die were whole, a single fixed recipe would do. Varying
*which* GPC and *which* FBP per die is what defect-driven harvesting looks like.
This is suggestive rather than conclusive — NVIDIA may rotate patterns for other
reasons — but it removes the basis for asserting the dies are clean.

**(iii) Half the die is unobservable at TPC granularity.** `OPT_TPC_GPCn_DEFECTIVE`
is only locatable for GPC 0–6 (GA102 names no more). On a `10de:2689` the
*enabled* GPCs are 6–11 or 5–10 — precisely the range where we cannot read
TPC-level defect markers. A defect in an enabled GPC's TPC would be invisible
to this method.

### Conclusion

Two readings survive and the data cannot separate them:

- **(a)** the dies genuinely have no GPC/FBP-level defects and the cut is
  product segmentation;
- **(b)** the `10de:2689` binning flow does not populate `*_DEFECTIVE`, so a
  zero there carries no information.

(b) is the safer assumption, given (i)–(iii). **Do not treat
`0x008205C4 == 0` as evidence that an AD102 RTX 4070 Ti SUPER is a whole die,
and do not pay a premium on that basis.**

Settling this needs more samples — see the open-questions list in the
[README](../README.md).

> **Update (2026-12-06): settled.** The 7th die (ZOTAC, GPC 11 cut) populates
> `OPT_GPC_DEFECTIVE` / `OPT_ROP_DEFECTIVE`, so reading (b) as stated is wrong —
> the flow *does* write `*_DEFECTIVE`. Refined reading: **populated for
> defect-driven cuts, zero for probe/segmentation cuts.** The "zero is not a
> clean certificate" warning stands and is strengthened (Gigabyte = zero-DEF +
> non-zero chip-probe). Detail in the two dated updates below.

### Update 2026-12-06 — a sixth sample (ZOTAC `0bee`) confirms reading (b)

A sixth card, ZOTAC `10de:2689` PDI `0beea609...`, VBIOS `95.02.6C.00.68`, cuts
GPC 0–5 and FBP 4,5 (66 SM / 256-bit / 16 GB, matches spec). Its chip-probe
markers are **non-zero**:

```
OPT_FBP_DISABLE_CP           0x00000020   FBP 5
OPT_LTC_DISABLE_CP           0x00000C00   FBP 5's two LTCs
OPT_L2SLICE_FBP5_DISABLE_CP  0x000000FF   all 8 L2 slices of FBP 5
```

while every `*_DEFECTIVE` stays zero. This is the second `10de:2689` die (after
the Gigabyte one, which carried the same pattern on FBP 3) to record a wafer-test
disable on one of its two cut FBPs — and the first **ZOTAC** to do so, where the
earlier two ZOTAC samples were clean. So a clean `*_DISABLE_CP` / `*_DEFECTIVE`
on a ZOTAC `2689` is per-die luck, not a vendor trait; reading (b) holds and a
zero in those registers still carries no guarantee. Four `2689` dies now: **two
with a chip-probe FBP disable (Gigabyte FBP3, ZOTAC FBP5), two without; all four
with `*_DEFECTIVE` = 0.** The per-SKU offset set is unchanged at 28.

### Update 2026-12-06 (2) — a seventh sample answers "does 2689 record `*_DEFECTIVE`?"

A seventh card, ZOTAC `10de:2689` PDI `addc2931...`, VBIOS `95.02.6C.00.68`, has an
unusual floorsweep: GPC **0,1,2,4,5,11** disabled (it keeps GPC 3 and cuts GPC 11),
FBP 4,5 — still 66 SM / 256-bit / 16 GB. It is the **first `10de:2689` with non-zero
`*_DEFECTIVE`**:

```
OPT_GPC_DEFECTIVE       0x00000800   GPC 11
OPT_ROP_DEFECTIVE       0x00C00000   GPC 11's two ROP partitions
OPT_TPC_GPC4_DEFECTIVE  0x00000020   one TPC in GPC 4
OPT_TPC_GPC5_DEFECTIVE  0x00000020   one TPC in GPC 5
```

with coherent `_DISABLE_CP` mirrors, plus `OPT_FBP_DISABLE_CP = 0x10` (FBP 4).

So the earlier open question is answered: **the `10de:2689` binning flow does
populate `*_DEFECTIVE` when a unit is genuinely defective.** That refines reading
(b): a zero there is no longer "the flow may never record" — the flow *does*
record. On the cards whose cut FBP carries `DISABLE_CP` but **not** `DEFECTIVE`
(Gigabyte FBP3, ZOTAC-0bee FBP5), that absence now leans toward **product
segmentation of healthy silicon** rather than a defect — the reading one expects
when NVIDIA bins a whole AD102 down to a 4070 Ti SUPER.

Caveat, stated honestly: the defects recorded here are **compute units** (GPC /
ROP / TPC). `OPT_FBP_DEFECTIVE` has still never been observed non-zero on *any*
sample, 4090 included, so defect-vs-segmentation for a **memory partition
specifically** is not fully closed — but with defects demonstrably recorded
elsewhere on the same SKU, "the cut FBPs are segmented, not broken" is now the
better-supported reading.

Diff across all seven: identical 591, **per-SKU 22** (down from 28 — the six
defect / `_DISABLE_CP` offsets this die sets are no longer 4090-only), per-chip
212. Five distinct `2689` dies now: `*_DEFECTIVE` zero on four, non-zero on this
one; a cut-FBP `*_DISABLE_CP` on three of five (Gigabyte FBP3, ZOTAC-0bee FBP5,
this card's FBP4).

## 4. Incidental observations

- **One TPC per `10de:2689` die is accounted for only in `STATUS_OPT_TPC_GPCn`.**
  The status array shows three GPCs with a single TPC cut; the raw
  `OPT_TPC_GPCn_DISABLE` array accounts for two of them. The third comes from a
  `_RECONFIG` or `_DEFECTIVE` field for GPC 7–11 whose offset is not located, or
  from the unlocated `GPC8`/`GPC9` disable registers. Population is 39 in STATUS
  versus 38 in the raw array on all three cards, consistently.
- **PLM anomaly on one 4090.** The ASUS card reads `0x0004ABCF` at `0x00823800`
  and `0x00823B20` where the other four read `0xFFFFFF8F`. Not investigated.
- **Media engine fuses are SKU-independent here.** `OPT_NVDEC_DISABLE = 0x6`,
  `OPT_NVENC_DISABLE = 0x1`, `OPT_NVJPG_DISABLE = 0xF`, `OPT_OFA_DISABLE = 0x0`
  and `OPT_DISPLAY_DISABLE = 0x0` on all five samples, so the 4070 Ti SUPER
  keeps the same media block configuration as the 4090 on this die.
- **`OPT_PCIE_LANE_DISABLE = 0`** on all five: no lane reduction at fuse level on
  either SKU.
