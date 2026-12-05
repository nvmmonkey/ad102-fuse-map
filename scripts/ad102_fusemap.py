#!/usr/bin/env python3
"""
AD102 (NVIDIA Ada Lovelace) NV_FUSE shadow-register map.

READ-ONLY. This module is a lookup table plus pure decoding helpers. It never
touches hardware. See ../SCOPE.md.

Provenance of the names
-----------------------
The register *names* come from a decoded GA102 (Ampere) `dev_fuse.h` hardware
reference header published in Aubrey3281/90hx-vfi
(`artifacts/maps/ga102_fuse_map.json`, header string
"vendor/hwref/ampere/ga102/dev_fuse.h").

The *AD102 offsets* below were confirmed by differential comparison of five
read-only BAR0 dumps taken from five physical Ada AD102 cards (2x RTX 4090
`10de:2684`, 3x RTX 4070 Ti SUPER `10de:2689`) and validated by reconstructing
each card's published shipping configuration (SM count, bus width, VRAM, L2
size, ROP count) purely from the fuse bits. See ../docs/methodology.md.

Confidence levels used in MAP entries:
  "validated"  - offset reproduces the shipping spec on all five samples
  "named"      - offset carries a GA102 header name and behaves consistently
  "inferred"   - position/behaviour is consistent but not fully pinned down
  "unknown"    - offset not located on AD102
"""

# ---------------------------------------------------------------- die geometry
AD102 = {
    "name": "AD102",
    "arch": "Ada Lovelace",
    "pmc_boot_0": 0x192000A1,          # identical on all five samples
    "gpc": 12,
    "tpc_per_gpc": 6,
    "sm_per_tpc": 2,
    "cuda_per_sm": 128,
    "fbp": 6,
    "bits_per_fbp": 64,                # 384-bit total
    "gb_per_fbp": 4,                   # 24 GB total at 2 GB per 32-bit channel
    "ltc_per_fbp": 2,                  # OPT_LTC_DISABLE is 12 bits wide
    "l2slice_per_fbp": 8,              # 48 slices, 2 MB each -> 96 MB full die
    "mb_per_l2slice": 2,
    "rop_partitions_per_gpc": 2,       # OPT_ROP_DISABLE is 2 bits per GPC
    "rops_per_partition": 8,
}

# PCI device IDs seen in the wild for this die.
DEVICE_IDS = {
    0x2684: "GeForce RTX 4090 (AD102)",
    0x2689: "GeForce RTX 4070 Ti SUPER (AD102 variant)",
    # for the identify script only - these are NOT AD102:
    0x2705: "GeForce RTX 4070 Ti SUPER (AD103 variant) - different die",
}

SUBSYSTEM_VENDORS = {
    0x1043: "ASUS", 0x1458: "Gigabyte", 0x1462: "MSI", 0x19DA: "ZOTAC",
    0x10DE: "NVIDIA", 0x1569: "Palit", 0x196E: "PNY", 0x10B0: "Gainward",
    0x1B4C: "GALAX/KFA2", 0x7377: "Colorful", 0x1DA2: "Sapphire",
}

# ------------------------------------------------------------ scalar registers
# name -> (offset, width_in_bits, unit, confidence)
SCALARS = {
    # identity
    "OPT_PCIE_DEVIDA":      (0x8204D8, 16, "pci device id",      "validated"),
    "OPT_PCIE_DEVIDB":      (0x82056C, 16, "pci device id alt",  "validated"),
    "OPT_PDI_0":            (0x820344, 32, "die id low",         "named"),
    "OPT_PDI_1":            (0x820348, 32, "die id high",        "named"),

    # floorsweep - raw "disable" fuses
    "OPT_GPC_DISABLE":      (0x820350, 12, "gpc",      "validated"),
    "OPT_FBP_DISABLE":      (0x820364,  6, "fbp",      "validated"),
    "OPT_FBIO_DISABLE":     (0x82036C,  6, "fbp",      "validated"),
    "OPT_LTC_DISABLE":      (0x8202C4, 12, "ltc",      "validated"),
    "OPT_ROP_DISABLE":      (0x821108, 24, "rop part", "validated"),
    "OPT_ZCULL_DISABLE":    (0x82035C, 12, "gpc",      "named"),
    "OPT_PES_DISABLE":      (0x820690,  0, "pes",      "named"),
    "OPT_PCIE_LANE_DISABLE":(0x820394,  0, "lane",     "named"),

    # floorsweep - effective "status" view (post fuse resolution)
    "STATUS_OPT_GPC":       (0x820C1C, 12, "gpc", "validated"),
    "STATUS_OPT_FBP":       (0x820D38,  6, "fbp", "validated"),
    "STATUS_OPT_FBIO":      (0x820C14,  6, "fbp", "validated"),

    # defect markers (set at test time)
    "OPT_GPC_DEFECTIVE":    (0x8205C4, 12, "gpc",      "validated"),
    "OPT_FBP_DEFECTIVE":    (0x8205CC,  6, "fbp",      "named"),
    "OPT_FBIO_DEFECTIVE":   (0x8205D4,  6, "fbp",      "named"),
    "OPT_LTC_DEFECTIVE":    (0x8205E8, 12, "ltc",      "named"),
    "OPT_ROP_DEFECTIVE":    (0x821114, 24, "rop part", "validated"),
    "OPT_PES_DEFECTIVE":    (0x820698,  0, "pes",      "named"),

    # chip-probe (wafer test) disables - "_CP" in the GA102 header
    "OPT_GPC_DISABLE_CP":   (0x82022C, 12, "gpc",      "validated"),
    "OPT_FBP_DISABLE_CP":   (0x820234,  6, "fbp",      "validated"),
    "OPT_FBIO_DISABLE_CP":  (0x820460,  6, "fbp",      "named"),
    "OPT_LTC_DISABLE_CP":   (0x8202E4, 12, "ltc",      "validated"),
    "OPT_ROP_DISABLE_CP":   (0x821110, 24, "rop part", "validated"),

    # fuse-controller state. Read-only reporting only; this project does not
    # document or support writing anything in this block.
    "EN_SW_OVERRIDE":               (0x820040, 1, "flag", "named"),
    "ENABLE_FUSE_PROGRAM_STATUS":   (0x820078, 1, "flag", "named"),
    "DISABLE_SW_OVERRIDE_STATUS":   (0x820084, 1, "flag", "named"),
    "OPT_FEATURE_FUSES_OVERRIDE_DISABLE": (0x8203F0, 1, "flag", "named"),
    "OPT_SECURE_FUSE_WDATA_WR_SECURE":    (0x82048C, 1, "flag", "named"),
}

# --------------------------------------------------------------- array families
# Per-GPC TPC masks, 6 bits each (one bit per TPC).
#
# AD102 extends GA102's 7-GPC arrays to 12 GPCs. GA102 already uses
# 0x820788/0x82078C for OPT_TPC_GPC0/1_RECONFIG, so AD102 cannot simply
# continue the DISABLE array past 0x820784 - GPC10/11 are relocated.
TPC_DISABLE = {            # OPT_TPC_GPCn_DISABLE
    0: 0x820760, 1: 0x820764, 2: 0x820768, 3: 0x82076C,
    4: 0x820770, 5: 0x820774, 6: 0x820778, 7: 0x82077C,
    8: None,     9: None,                                  # NOT LOCATED on AD102
    10: 0x820BA0, 11: 0x820BA4,                            # relocated, validated
}
TPC_STATUS = {i: 0x820C38 + 4 * i for i in range(12)}      # STATUS_OPT_TPC_GPCn
TPC_DEFECTIVE = {          # OPT_TPC_GPCn_DEFECTIVE, GA102 names GPC0..6 only
    0: 0x8205C8, 1: 0x820508, 2: 0x82050C, 3: 0x820514,
    4: 0x820564, 5: 0x8205AC, 6: 0x820B84,
    7: None, 8: None, 9: None, 10: None, 11: None,
}
TPC_DISABLE_CP = {
    0: 0x820230, 1: 0x820504, 2: 0x8205F4, 3: 0x8205A0,
    4: 0x8204C4, 5: 0x8204CC, 6: 0x820B8C,
    7: None, 8: None, 9: None, 10: None, 11: None,
}
TPC_RECONFIG = {
    0: 0x820788, 1: 0x82078C, 2: 0x820790, 3: 0x820794,
    4: 0x820798, 5: 0x82079C, 6: 0x820B94,
    7: None, 8: None, 9: None, 10: None, 11: None,
}

# Per-FBP L2 slice masks, 8 bits each.
L2SLICE_DISABLE    = {i: 0x821200 + 4 * i for i in range(6)}
L2SLICE_DISABLE_CP = {i: 0x821220 + 4 * i for i in range(6)}
L2SLICE_DEFECTIVE  = {i: 0x821240 + 4 * i for i in range(6)}

# Three further 12-wide per-GPC arrays that have no GA102 header name. They
# track OPT_GPC_DISABLE one-for-one on all five samples. Widths differ, so they
# are most likely per-GPC CPC / PES / ROP-partition shadows, but the exact
# meaning is unconfirmed.
UNNAMED_PERGPC = {
    "AD102_PERGPC_0x820DBC": {"base": 0x820DBC, "mask": 0x7, "note": "3 bits/GPC"},
    "AD102_PERGPC_0x822200": {"base": 0x822200, "mask": 0x7, "note": "3 bits/GPC"},
    "AD102_PERGPC_0x822880": {"base": 0x822880, "mask": 0x3, "note": "2 bits/GPC"},
}

FUSE_WINDOW = (0x00820000, 0x00826000)


# ------------------------------------------------------------------- decoding
def popcount(v: int) -> int:
    return bin(v).count("1")


def bits(v: int, width: int):
    return [i for i in range(width) if v >> i & 1]


def decode(readable: dict) -> dict:
    """Decode one dump's {"0xOFFSET": "0xVALUE"} table into a config report."""
    def g(off):
        if off is None:
            return None
        return int(readable.get(f"0x{off:08X}", "0x0"), 16)

    geo = AD102
    gpc_dis = g(0x820350)
    fbp_dis = g(0x820364)
    tpc_status = {i: g(TPC_STATUS[i]) & 0x3F for i in range(12)}
    l2 = {i: g(L2SLICE_DISABLE[i]) & 0xFF for i in range(6)}

    tpc_off = sum(popcount(v) for v in tpc_status.values())
    tpc_on = geo["gpc"] * geo["tpc_per_gpc"] - tpc_off
    fbp_on = geo["fbp"] - popcount(fbp_dis)
    gpc_on = geo["gpc"] - popcount(gpc_dis)
    slices_on = geo["fbp"] * geo["l2slice_per_fbp"] - sum(popcount(v) for v in l2.values())

    defects = {}
    for n, (off, w, unit, _c) in SCALARS.items():
        if "DEFECTIVE" in n or n.endswith("_CP"):
            v = g(off)
            if v:
                defects[n] = v
    for i in range(12):
        for fam, tab in (("OPT_TPC_GPC%d_DEFECTIVE", TPC_DEFECTIVE),
                         ("OPT_TPC_GPC%d_DISABLE_CP", TPC_DISABLE_CP),
                         ("OPT_TPC_GPC%d_RECONFIG", TPC_RECONFIG)):
            v = g(tab[i])
            if v:
                defects[fam % i] = v
    for i in range(6):
        for fam, tab in (("OPT_L2SLICE_FBP%d_DEFECTIVE", L2SLICE_DEFECTIVE),
                         ("OPT_L2SLICE_FBP%d_DISABLE_CP", L2SLICE_DISABLE_CP)):
            v = g(tab[i])
            if v:
                defects[fam % i] = v

    return {
        "device_id": g(0x8204D8) & 0xFFFF,
        "pdi": f"{g(0x820348):08x}{g(0x820344):08x}",
        "gpc_disable": gpc_dis,
        "gpc_enabled": gpc_on,
        "fbp_disable": fbp_dis,
        "fbp_enabled": fbp_on,
        "tpc_status": tpc_status,
        "tpc_disable_raw": {i: g(TPC_DISABLE[i]) for i in range(12)},
        "l2slice_disable": l2,
        "derived": {
            "tpc_enabled": tpc_on,
            "sm_enabled": tpc_on * geo["sm_per_tpc"],
            "cuda_cores": tpc_on * geo["sm_per_tpc"] * geo["cuda_per_sm"],
            "bus_width_bits": fbp_on * geo["bits_per_fbp"],
            "vram_gb": fbp_on * geo["gb_per_fbp"],
            "rops": gpc_on * geo["rop_partitions_per_gpc"] * geo["rops_per_partition"],
            "l2_slices": slices_on,
            "l2_mb": slices_on * geo["mb_per_l2slice"],
        },
        "defect_and_probe_markers": defects,
    }


# Published shipping specs, for the self-check in ad102_decode.py.
EXPECTED = {
    0x2684: {"sm_enabled": 128, "cuda_cores": 16384, "bus_width_bits": 384,
             "vram_gb": 24, "l2_mb": 72, "rops": 176},
    0x2689: {"sm_enabled": 66, "cuda_cores": 8448, "bus_width_bits": 256,
             "vram_gb": 16, "l2_mb": 48, "rops": 96},
}
