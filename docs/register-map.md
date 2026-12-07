# AD102 `NV_FUSE` shadow-register map

All offsets are byte offsets into **BAR0**, read as little-endian 32-bit words.
The fuse shadow window is `0x00820000`–`0x00825FFF` (6 KiB of words).

Machine-readable version: [`../data/ad102_fuse_map.json`](../data/ad102_fuse_map.json).

**Name provenance.** The names are NVIDIA's own, taken from a decoded GA102
(Ampere) `dev_fuse.h` hardware reference header published in
[`Aubrey3281/90hx-vfi`](https://github.com/Aubrey3281/90hx-vfi)
(`artifacts/maps/ga102_fuse_map.json`, header string
`vendor/hwref/ampere/ga102/dev_fuse.h`). They are reused here because every
offset listed as `validated` or `named` behaves on AD102 exactly as the GA102
name predicts. NVIDIA publishes no Ada equivalent, and a search of GitHub found
no AD102 fuse map, so the AD102-specific offsets below appear to be new.

The upstream `ga102_fuse_map.json` is described by its own authors as derived
from a leaked NVIDIA SDK header; it is **not** imported here. Only the naming
convention is followed — every value in this repository is independently
measured from the read-only dumps in [`../data/`](../data/) and reproduced by
the scripts, so the content rests on the measured data, not on any derived map.

**Confidence levels.**

| level | meaning |
|---|---|
| `validated` | the offset reproduces the published shipping spec on all seven samples |
| `named` | carries a GA102 header name and behaves consistently, but no sample exercises it |
| `inferred` | position and behaviour are consistent, meaning not pinned down |
| `not located` | the field must exist on AD102 but no offset was found |

---

## Die geometry (AD102, full)

| | |
|---|---|
| `PMC_BOOT_0` (BAR0 `0x0`) | `0x192000A1` on all seven samples |
| GPC | 12 |
| TPC per GPC | 6 (72 TPC, 144 SM, 18432 CUDA) |
| FBP | 6 × 64-bit = 384-bit, 24 GB |
| LTC | 2 per FBP (12), `OPT_LTC_DISABLE` is 12 bits |
| L2 slices | 8 per FBP (48), 2 MB each = 96 MB |
| ROP partitions | 2 per GPC, 8 ROP each (192 ROP) |

Topology is also readable directly from `PTOP`, outside the fuse window:
`0x00022430` GPC, `0x00022434` TPC per GPC, `0x00022438` FBP, `0x0002243C`
FBPA, low 5 bits each.

## Scalar registers

| offset | name | width | unit | confidence |
|---|---|---|---|---|
| `0x008204D8` | `OPT_PCIE_DEVIDA` | 16 | PCI device id | validated |
| `0x0082056C` | `OPT_PCIE_DEVIDB` | 16 | alt device id | validated |
| `0x00820344` | `OPT_PDI_0` | 32 | die id, low | named |
| `0x00820348` | `OPT_PDI_1` | 32 | die id, high | named |
| `0x00820350` | `OPT_GPC_DISABLE` | 12 | GPC | validated |
| `0x00820364` | `OPT_FBP_DISABLE` | 6 | FBP | validated |
| `0x0082036C` | `OPT_FBIO_DISABLE` | 6 | FBP | validated |
| `0x008202C4` | `OPT_LTC_DISABLE` | 12 | LTC | validated |
| `0x00821108` | `OPT_ROP_DISABLE` | 24 | 2 bits per GPC | validated |
| `0x0082035C` | `OPT_ZCULL_DISABLE` | 12 | GPC | named |
| `0x00820690` | `OPT_PES_DISABLE` | — | PES | named |
| `0x00820394` | `OPT_PCIE_LANE_DISABLE` | — | lane | named |
| `0x00820C1C` | `STATUS_OPT_GPC` | 12 | GPC | validated |
| `0x00820D38` | `STATUS_OPT_FBP` | 6 | FBP | validated |
| `0x00820C14` | `STATUS_OPT_FBIO` | 6 | FBP | validated |
| `0x008205C4` | `OPT_GPC_DEFECTIVE` | 12 | GPC | validated |
| `0x008205CC` | `OPT_FBP_DEFECTIVE` | 6 | FBP | named |
| `0x008205D4` | `OPT_FBIO_DEFECTIVE` | 6 | FBP | named |
| `0x008205E8` | `OPT_LTC_DEFECTIVE` | 12 | LTC | named |
| `0x00821114` | `OPT_ROP_DEFECTIVE` | 24 | 2 bits per GPC | validated |
| `0x00820698` | `OPT_PES_DEFECTIVE` | — | PES | named |
| `0x0082022C` | `OPT_GPC_DISABLE_CP` | 12 | GPC | validated |
| `0x00820234` | `OPT_FBP_DISABLE_CP` | 6 | FBP | validated |
| `0x00820460` | `OPT_FBIO_DISABLE_CP` | 6 | FBP | named |
| `0x008202E4` | `OPT_LTC_DISABLE_CP` | 12 | LTC | validated |
| `0x00821110` | `OPT_ROP_DISABLE_CP` | 24 | 2 bits per GPC | validated |

`_CP` is the chip-probe (wafer test) copy of a disable field. `_DEFECTIVE`
marks units found bad. `STATUS_OPT_*` is the effective post-resolution view,
and is what matches the shipping configuration.

Fuse-controller state, reported by the decoder for completeness only — this
project does not document writing anything in this block:

| offset | name | all seven samples |
|---|---|---|
| `0x00820040` | `EN_SW_OVERRIDE` | `0x1` |
| `0x00820078` | `ENABLE_FUSE_PROGRAM_STATUS` | `0x1` |
| `0x00820084` | `DISABLE_SW_OVERRIDE_STATUS` | `0x1` |
| `0x008203F0` | `OPT_FEATURE_FUSES_OVERRIDE_DISABLE` | `0x0` |
| `0x0082048C` | `OPT_SECURE_FUSE_WDATA_WR_SECURE` | `0x1` |

## Per-GPC arrays, 6 bits each (one bit per TPC)

### `STATUS_OPT_TPC_GPCn` — `0x00820C38 + 4n`, n = 0..11 — **validated**

The authoritative view. Summing the set bits and subtracting from 72 gives the
shipping TPC count exactly on all seven samples.

This array is new on AD102. On GA102 the `STATUS_OPT_*` block runs
`0x00820C00`–`0x00820C34`, ending at `STATUS_OPT_FB_CONFIG`; AD102 appends a
12-wide TPC array immediately after it.

It has a CTRL pair at `0x00820838 + 4n` (per #328): the driver writes CTRL and
polls STATUS until equal (cf. nvgpu `tpc_gv11b.c`), so this bank is
driver-sourced, not fuse-only. We read it only, and STATUS is what matches the
shipping spec.

### `OPT_TPC_GPCn_DISABLE` — the raw disable fuse

| n | offset | note |
|---|---|---|
| 0–7 | `0x00820760 + 4n` | GA102 names 0–6; AD102 continues to `0x0082077C` for GPC 7 |
| 8, 9 | **not located** | `0x00820780`/`0x00820784` read 0 on all samples, including ones where `STATUS_OPT_TPC_GPC8` shows a cut |
| 10 | `0x00820BA0` | validated: the MSI 4090 cuts GPC 10 and only this register carries `0x3F` |
| 11 | `0x00820BA4` | validated: ZOTAC sample 5 cuts GPC 11 and only this register carries `0x3F` |

GPC 10 and 11 had to move because GA10x already uses `0x00820788` and
`0x0082078C` for `OPT_TPC_GPC0_RECONFIG` / `GPC1_RECONFIG`.

### `OPT_TPC_GPCn_DEFECTIVE`, `_DISABLE_CP`, `_RECONFIG`

GA102 names only GPC 0–6, at irregular offsets. On AD102 those seven offsets
behave as named; GPC 7–11 are **not located**.

| n | `_DEFECTIVE` | `_DISABLE_CP` | `_RECONFIG` |
|---|---|---|---|
| 0 | `0x008205C8` | `0x00820230` | `0x00820788` |
| 1 | `0x00820508` | `0x00820504` | `0x0082078C` |
| 2 | `0x0082050C` | `0x008205F4` | `0x00820790` |
| 3 | `0x00820514` | `0x008205A0` | `0x00820794` |
| 4 | `0x00820564` | `0x008204C4` | `0x00820798` |
| 5 | `0x008205AC` | `0x008204CC` | `0x0082079C` |
| 6 | `0x00820B84` | `0x00820B8C` | `0x00820B94` |
| 7–11 | not located | not located | not located |

## Per-FBP arrays, 8 bits each (one bit per L2 slice)

| array | offsets | confidence |
|---|---|---|
| `OPT_L2SLICE_FBPn_DISABLE` | `0x00821200 + 4n`, n = 0..5 | validated |
| `OPT_L2SLICE_FBPn_DISABLE_CP` | `0x00821220 + 4n` | named |
| `OPT_L2SLICE_FBPn_DEFECTIVE` | `0x00821240 + 4n` | named |

At 2 MB per slice this reproduces 72 MB on the 4090 and 48 MB on the 4070 Ti
SUPER. It also cross-checks `OPT_FBP_DISABLE`: a disabled FBP shows `0xFF` in
its slice mask, and in the Gigabyte sample those `0xFF` entries sit at index
2 and 3 exactly as `OPT_FBP_DISABLE = 0x0C` predicts.

## Unnamed AD102 per-GPC arrays

Three further 12-wide arrays have no GA102 header name. Each tracks
`OPT_GPC_DISABLE` one-for-one on all seven samples. Two were identified by the
`nv-uefi-unlocker` maintainer cross-checking this map (issue #328):

| base | stride | bits set per disabled GPC | identity | confidence |
|---|---|---|---|---|
| `0x00820DBC` | 4 | `0x7` (3 bits) | per-GPC `PES_STATUS` (GA100-era), after `STATUS_OPT_NVLINK` at `0x00820DB8` | named (#328) |
| `0x00822880` | 4 | `0x3` (2 bits) | per-GPC ROP partition, **STATUS/effective copy of `0x00822000`** under the `+0x880` Page-2 rule (`0x00822000` = sw/CTRL copy) | named (#328) |
| `0x00822200` | 4 | `0x7` (3 bits) | per-GPC CPC (guess) | inferred |

## Reading the `0xBADFxxxx` words

Roughly 4348 words in the fuse window read back `0xBADFxxxx` rather than data.
That is NVIDIA's "priv access blocked" pattern: those words sit behind a
privilege-level mask and are not visible to a host read at PL0. The count was
identical on all seven samples, so it is a property of the die and driver state,
not of the card. Nothing in this map needs them.

If *every* word reads `0xFFFFFFFF`, the device is in runtime suspend (D3cold).
Run `nvidia-smi` once to wake it, or enable driver persistence mode.
