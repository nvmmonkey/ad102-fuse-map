#!/usr/bin/env python3
"""
Decode one or more collected dumps into a human-readable configuration report,
and self-check the decode against the card's published shipping spec.

    python3 ad102_decode.py ../data/*.json
    python3 ad102_decode.py --json ../data/*.json > report.json
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ad102_fusemap import (AD102, DEVICE_IDS, EXPECTED, SUBSYSTEM_VENDORS,  # noqa: E402
                           TPC_DISABLE, decode, popcount)


def hexmask(v, width):
    on = [str(i) for i in range(width) if v >> i & 1]
    return f"0x{v:03X}" + (f"  [{','.join(on)}]" if on else "  []")


def report(path):
    d = json.load(open(path))
    r = decode(d["readable"])
    sv = int(d["pci"]["subsystem_vendor"], 16)
    dev = r["device_id"]
    geo = AD102

    print("=" * 78)
    print(os.path.basename(path))
    print(f"  {DEVICE_IDS.get(dev, '?')}   board partner: "
          f"{SUBSYSTEM_VENDORS.get(sv, f'{sv:04x}')}"
          f" ({d['pci']['subsystem_vendor']}:{d['pci']['subsystem_device']})")
    print(f"  nvidia-smi : {d.get('nvidia_smi')}")
    print(f"  PMC_BOOT_0 : {d['PMC_BOOT_0']}   rev {d['pci']['revision']}"
          f"   PDI {r['pdi']}")
    print(f"  PTOP       : {d['topology']}  "
          f"(full die {geo['gpc']} GPC x {geo['tpc_per_gpc']} TPC, {geo['fbp']} FBP)")

    print("\n  floorsweep")
    print(f"    OPT_GPC_DISABLE      {hexmask(r['gpc_disable'], 12)}"
          f"   -> {r['gpc_enabled']}/12 GPC on")
    print(f"    OPT_FBP_DISABLE      {hexmask(r['fbp_disable'], 6)}"
          f"   -> {r['fbp_enabled']}/6 FBP on")
    print("    STATUS_OPT_TPC_GPCn  " +
          " ".join(f"{r['tpc_status'][i]:02X}" for i in range(12)) +
          f"   -> {r['derived']['tpc_enabled']}/72 TPC on")
    raw = r["tpc_disable_raw"]
    print("    OPT_TPC_GPCn_DISABLE " +
          " ".join("--" if TPC_DISABLE[i] is None else f"{raw[i] & 0x3F:02X}"
                   for i in range(12)))
    print("    OPT_L2SLICE_FBPn_DIS " +
          " ".join(f"{r['l2slice_disable'][i]:02X}" for i in range(6)) +
          f"   -> {r['derived']['l2_slices']}/48 slices on")

    dv = r["derived"]
    print("\n  configuration reconstructed from fuses alone")
    print(f"    SM {dv['sm_enabled']}   CUDA {dv['cuda_cores']}   "
          f"bus {dv['bus_width_bits']}-bit   VRAM {dv['vram_gb']} GB   "
          f"L2 {dv['l2_mb']} MB   ROP {dv['rops']}")
    exp = EXPECTED.get(dev)
    if exp:
        bad = {k: (dv[k], v) for k, v in exp.items() if dv[k] != v}
        if bad:
            print("    SELF-CHECK FAILED vs published spec: " +
                  ", ".join(f"{k}: got {g}, expected {e}" for k, (g, e) in bad.items()))
        else:
            print("    self-check: matches the published shipping spec exactly")

    m = r["defect_and_probe_markers"]
    print("\n  defect / chip-probe markers that are non-zero")
    if not m:
        print("    (none readable)")
    else:
        for k in sorted(m):
            print(f"    {k:<34} 0x{m[k]:08X}   {popcount(m[k])} bit(s) set")
    return {"file": os.path.basename(path), **r}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    out = []
    for f in sorted(a.files):
        if a.json:
            d = json.load(open(f))
            out.append({"file": os.path.basename(f), **decode(d["readable"])})
        else:
            report(f)
    if a.json:
        print(json.dumps(out, indent=2, default=str))


if __name__ == "__main__":
    main()
