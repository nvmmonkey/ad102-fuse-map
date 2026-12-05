#!/usr/bin/env python3
"""
Read-only collector for the NVIDIA NV_FUSE shadow-register window.

What it does
------------
Maps the GPU's BAR0 aperture with O_RDONLY + PROT_READ and reads the 32-bit
words in 0x00820000-0x00825FFF plus the PTOP topology registers. Writes one
JSON file per GPU. It performs no writes of any kind: the mapping is read-only
at the kernel level, so a write would fault rather than reach the device.

Usage (needs root to open resource0; nothing else):
    sudo python3 ad102_collect.py [--out-dir DIR] [--bdf 0000:01:00.0]

Interpreting the output
-----------------------
  readable  - a real non-zero value
  zero      - reads back 0x00000000
  badf      - reads back 0xBADFxxxx, NVIDIA's "priv access blocked" pattern;
              these words sit behind a privilege-level mask and are simply not
              visible to an unprivileged host read. Expect ~4348 of them.

If every word reads 0xFFFFFFFF the device is in runtime suspend (D3cold); run
`nvidia-smi` once first to wake it, or set the driver's persistence mode.
"""
import argparse
import glob
import json
import mmap
import os
import struct
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ad102_fusemap import FUSE_WINDOW, SUBSYSTEM_VENDORS, DEVICE_IDS  # noqa: E402

BAR0_LEN = 0x1000000          # 16 MiB
PTOP = {"GPC": 0x00022430, "TPC_PER_GPC": 0x00022434,
        "FBP": 0x00022438, "FBPA": 0x0002243C}


def sysfs(d, key):
    try:
        with open(os.path.join(d, key)) as f:
            return f.read().strip()
    except OSError:
        return None


def collect(d, out_dir):
    bdf = os.path.basename(d)
    pci = {k: sysfs(d, k) for k in ("vendor", "device", "subsystem_vendor",
                                    "subsystem_device", "revision")}
    try:
        smi = subprocess.check_output(
            ["nvidia-smi", "-i", bdf,
             "--query-gpu=name,vbios_version,pci.bus_id",
             "--format=csv,noheader"],
            stderr=subprocess.DEVNULL, text=True).strip()
    except Exception:
        smi = None

    res0 = os.path.join(d, "resource0")
    fd = os.open(res0, os.O_RDONLY | os.O_SYNC)
    try:
        mm = mmap.mmap(fd, BAR0_LEN, mmap.MAP_SHARED, mmap.PROT_READ)
    except OSError as e:
        os.close(fd)
        print(f"{bdf}: cannot map BAR0 ({e}).")
        return None

    def rd(off):
        return struct.unpack_from("<I", mm, off)[0]

    boot0 = rd(0x00000000)
    if boot0 == 0xFFFFFFFF:
        mm.close(); os.close(fd)
        print(f"{bdf}: BAR0 reads 0xFFFFFFFF - device suspended or hidden.")
        return None

    topology = {k: rd(v) & 0x1F for k, v in PTOP.items()}
    readable, zero, badf = {}, 0, 0
    for off in range(FUSE_WINDOW[0], FUSE_WINDOW[1], 4):
        v = rd(off)
        if v == 0:
            zero += 1
        elif v >> 16 == 0xBADF:
            badf += 1
        else:
            readable[f"0x{off:08X}"] = f"0x{v:08X}"

    pdi = f"{rd(0x00820348):08x}{rd(0x00820344):08x}"
    mm.close()
    os.close(fd)

    payload = {
        "bdf": bdf,
        "pci": pci,
        "nvidia_smi": smi,
        "PMC_BOOT_0": f"0x{boot0:08X}",
        "pdi": pdi,
        "topology": topology,
        "counts": {"readable_nonzero": len(readable), "zero": zero, "badf": badf},
        "readable": readable,
    }
    dev = int(pci["device"], 16)
    out = os.path.join(out_dir, f"ad102_card_{dev:04x}_{pdi}.json")
    with open(out, "w") as f:
        json.dump(payload, f, indent=2)

    sv = int(pci["subsystem_vendor"], 16)
    print(f"{bdf}  10de:{dev:04x} ({DEVICE_IDS.get(dev, '?')})  "
          f"{SUBSYSTEM_VENDORS.get(sv, f'{sv:04x}')}")
    print(f"  BOOT0={payload['PMC_BOOT_0']} pdi={pdi} topology={topology}")
    print(f"  readable={len(readable)} zero={zero} badf={badf}  ->  {out}")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-dir", default=".")
    ap.add_argument("--bdf", help="only this BDF, e.g. 0000:01:00.0")
    a = ap.parse_args()

    devs = []
    for d in sorted(glob.glob("/sys/bus/pci/devices/0000:*")):
        if sysfs(d, "vendor") != "0x10de":
            continue
        if not (sysfs(d, "class") or "").startswith("0x03"):
            continue
        if a.bdf and os.path.basename(d) != a.bdf:
            continue
        devs.append(d)

    if not devs:
        print("No native NVIDIA PCIe GPU found. Run gpu_identify.py first.")
        return 1
    os.makedirs(a.out_dir, exist_ok=True)
    ok = [collect(d, a.out_dir) for d in devs]
    return 0 if any(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
