#!/usr/bin/env python3
"""
Cross-sample differential. This is the method that produced the register map:
with no public AD102 header, you locate a field by collecting dumps from cards
whose shipping configuration you already know and watching which offsets move.

Every offset in the union of all dumps is placed in one of three buckets:

  identical   same value on every sample
  per-SKU     constant within each PCI device id, different between them
              -> SKU identity and product-tier floorsweep fuses live here
  per-chip    differs between two cards of the same SKU
              -> die id, calibration, and the *position* of the floorsweep

    python3 ad102_diff.py ../data/*.json
    python3 ad102_diff.py --bucket per-sku ../data/*.json
    python3 ad102_diff.py --correlate ../data/*.json   # find mask aliases
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ad102_fusemap import SUBSYSTEM_VENDORS  # noqa: E402


def load(files):
    cards = []
    for f in sorted(files):
        d = json.load(open(f))
        sv = int(d["pci"]["subsystem_vendor"], 16)
        dev = int(d["pci"]["device"], 16)
        name = (d.get("nvidia_smi") or "").split(",")[0].replace("NVIDIA GeForce ", "")
        cards.append({
            "label": f"{name or f'{dev:04x}'}-{SUBSYSTEM_VENDORS.get(sv, f'{sv:04x}')}"
                     f"-{d['pdi'][:4]}",
            "dev": dev, "readable": d["readable"], "file": os.path.basename(f),
        })
    cards.sort(key=lambda c: (c["dev"], c["label"]))
    return cards


def val(c, off):
    return int(c["readable"].get(off, "0x0"), 16)


def classify(cards):
    offs = sorted({o for c in cards for o in c["readable"]}, key=lambda x: int(x, 16))
    same, sku, chip = [], [], []
    for o in offs:
        vs = [val(c, o) for c in cards]
        if len(set(vs)) == 1:
            same.append(o)
            continue
        by = {}
        for c in cards:
            by.setdefault(c["dev"], set()).add(val(c, o))
        (sku if all(len(s) == 1 for s in by.values()) else chip).append(o)
    return same, sku, chip


def table(cards, offs, title):
    print(f"\n### {title}  ({len(offs)} offsets)")
    print("offset      " + "".join(f"{c['label'][:21]:>23}" for c in cards))
    for o in offs:
        print(o + "  " + "".join(f"{val(c, o):>23X}" for c in cards))


def correlate(cards):
    """Offsets whose value equals OPT_GPC_DISABLE / OPT_FBP_DISABLE on every
    sample - i.e. aliases or shadows of the same field."""
    for ref, name, width in ((0x820350, "OPT_GPC_DISABLE", 12),
                             (0x820364, "OPT_FBP_DISABLE", 6)):
        key = f"0x{ref:08X}"
        hits = []
        offs = sorted({o for c in cards for o in c["readable"]}, key=lambda x: int(x, 16))
        for o in offs:
            if o == key:
                continue
            if all(val(c, o) == val(c, key) for c in cards) and \
               any(val(c, key) for c in cards):
                hits.append(o)
        print(f"\n### offsets tracking {name} on all {len(cards)} samples")
        for h in hits:
            print("  " + h + "   " + " ".join(f"{val(c, h):#05x}" for c in cards))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--bucket", choices=["identical", "per-sku", "per-chip", "all"],
                    default="all")
    ap.add_argument("--correlate", action="store_true")
    a = ap.parse_args()
    cards = load(a.files)
    print(f"{len(cards)} samples: " + ", ".join(c["label"] for c in cards))
    same, sku, chip = classify(cards)
    print(f"identical={len(same)}  per-SKU={len(sku)}  per-chip={len(chip)}")
    if a.correlate:
        correlate(cards)
        return
    if a.bucket in ("per-sku", "all"):
        table(cards, sku, "differs only between SKUs")
    if a.bucket in ("per-chip", "all"):
        table(cards, chip, "differs within a SKU")
    if a.bucket == "identical":
        table(cards, same, "identical on all samples")


if __name__ == "__main__":
    main()
