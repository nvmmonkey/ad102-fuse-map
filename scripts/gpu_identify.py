#!/usr/bin/env python3
"""
One-second triage: is this host giving us a real PCIe device, and which die is it?

Run this FIRST on any machine (especially a rental) before paying for time.
It needs no root and touches no hardware beyond sysfs text files.

    python3 gpu_identify.py

Exit codes: 0 = a native NVIDIA PCIe GPU is visible; 1 = none visible
(container / WSL2 / Hyper-V GPU-PV hosts hide PCIe, so BAR0 work is impossible
there and you should release the instance).
"""
import glob
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ad102_fusemap import DEVICE_IDS, SUBSYSTEM_VENDORS  # noqa: E402


def read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


def main():
    found = []
    for d in sorted(glob.glob("/sys/bus/pci/devices/0000:*")):
        if read(f"{d}/vendor") != "0x10de":
            continue
        cls = read(f"{d}/class") or ""
        if not cls.startswith("0x03"):          # VGA / 3D controller only
            continue
        dev = int(read(f"{d}/device") or "0", 16)
        sv = int(read(f"{d}/subsystem_vendor") or "0", 16)
        sd = int(read(f"{d}/subsystem_device") or "0", 16)
        bar0 = os.path.exists(f"{d}/resource0")
        found.append((os.path.basename(d), dev, sv, sd, bar0))

    for bdf, dev, sv, sd, bar0 in found:
        print(f"{bdf}  10de:{dev:04x}  subsys {sv:04x}:{sd:04x}  "
              f"{SUBSYSTEM_VENDORS.get(sv, 'unknown vendor')}")
        print(f"            {DEVICE_IDS.get(dev, 'unrecognised device id')}")
        print(f"            BAR0 (resource0) present: {'yes' if bar0 else 'NO'}")

    try:
        smi = subprocess.check_output(
            ["nvidia-smi",
             "--query-gpu=name,vbios_version,pci.bus_id,memory.total",
             "--format=csv,noheader"],
            stderr=subprocess.DEVNULL, text=True).strip()
        print("\nnvidia-smi:")
        for line in smi.splitlines():
            print("  " + line)
            vbios = line.split(",")[1].strip()
            if vbios.startswith("95.02"):
                print("    -> VBIOS 95.02.* : Ada AD102 branch")
            elif vbios.startswith("95.03"):
                print("    -> VBIOS 95.03.* : Ada AD103 branch (NOT AD102)")
    except Exception:
        print("\nnvidia-smi: not available")

    if not found:
        print("\nNo native NVIDIA PCIe GPU in /sys/bus/pci/devices.")
        print("This host virtualises the GPU (Docker without PCIe passthrough,")
        print("WSL2 / Hyper-V GPU-PV, or a sandboxed container runtime).")
        print("BAR0 cannot be mapped here. Release the instance.")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
