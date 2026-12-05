# References and prior art

## Register names

- **[`Aubrey3281/90hx-vfi`](https://github.com/Aubrey3281/90hx-vfi)** —
  `artifacts/maps/ga102_fuse_map.json` is a decoded GA102 `dev_fuse.h` hardware
  reference header (1053 register names with offsets, access flags and PLM
  pointers, header string `vendor/hwref/ampere/ga102/dev_fuse.h`). This is where
  every `NV_FUSE_*` name used in this repository comes from. The rest of that
  repository is Ampere hardware-modification work and is out of scope here
  (see [../SCOPE.md](../SCOPE.md)).

- **[`NVIDIA/open-gpu-kernel-modules`](https://github.com/NVIDIA/open-gpu-kernel-modules)** —
  NVIDIA's open kernel driver. Checked and does *not* contain
  `NV_FUSE_OPT_GPC_DISABLE`, `OPT_TPC_GPCn_DISABLE` or equivalents for any
  architecture, so it is not a source for this map.

- A GitHub code search for an AD102 / Ada `dev_fuse` map returned no results, so
  the Ada offsets in [`register-map.md`](register-map.md) appear to be new.

## AD102 and the RTX 4070 Ti SUPER die variant

- [TechPowerUp GPU database: GeForce RTX 4070 Ti SUPER AD102](https://techpowerup.com/gpu-specs/geforce-rtx-4070-ti-super-ad102.c4215)
  — lists the variant as `AD102-225-A1`, 8448 CUDA, 16 GB on a 256-bit bus.
- [Tom's Hardware: Nvidia's latest RTX 4070 Ti Super AD102 GPUs are in stores now](https://www.tomshardware.com/pc-components/gpus/nvidia-latest-rtx-4070-ti-super-ad102-gpus-are-in-stores-now)
  — 45.8 % of AD102's SMs and 66.7 % of its memory interfaces enabled. Both
  figures are reproduced from fuses in [`findings.md`](findings.md) §2.
- [Tom's Hardware: RTX 4070 Ti Super using AD102 GPU appears](https://www.tomshardware.com/pc-components/gpus/nvidia-rtx-4070-ti-super-using-ad102-gpu-appears-a-fresh-variant-surfaces-with-a-harvested-rtx-4090-die)
  — describes the variant as a harvested 4090 die.
- [VideoCardz: MSI unveils GeForce RTX 4070 Ti SUPER with AD102 GPU](https://videocardz.com/newz/msi-unveils-geforce-rtx-4070-ti-super-with-ad102-gpu)
  and [Colorful confirms GeForce RTX 4070 Ti SUPER with AD102 GPUs](https://videocardz.com/newz/colorful-confirms-geforce-rtx-4070-ti-super-with-ad102-gpus)
  — first reports of the die swap, 2024.
- [ComputerBase: 4070 Ti Super mit um 54 Prozent gestutzter GPU bestätigt](https://www.computerbase.de/2024-06/geforce-rtx-mit-ad102-4070-ti-super-mit-um-54-prozent-stillgelegter-gpu-gesichtet/)
  — the 54 % figure is the complement of the 45.8 % above.

**Identification note.** The PCI device id `10de:2689` for the AD102 variant is
asserted here from the dumps themselves: `nvidia-smi` reports "NVIDIA GeForce
RTX 4070 Ti SUPER" on a device whose PCI config space and `OPT_PCIE_DEVIDA` fuse
both read `0x2689`, with a `95.02.*` VBIOS and the AD102 `PMC_BOOT_0`. No public
PCI id database entry was found to corroborate it, and the 96 ROP figure in
[`findings.md`](findings.md) is derived (6 enabled GPC × 16 ROP), not
independently re-sourced.

## Related read-only tooling

- **[`physicsdolphin/nv-uefi-unlocker`](https://github.com/physicsdolphin/nv-uefi-unlocker)** —
  ships an `ssdiag` diagnostic that can read fuse rows and topology registers on
  Windows as well as Linux, useful if you cannot boot Linux on the card. The
  rest of that project is modification tooling and out of scope here.

## Projects referenced for context only

These are hardware-modification and compute-unlock projects. They are listed
because readers will have seen them and will ask how this repository relates to
them: it does not. Nothing here depends on them, uses their techniques, or
supports them.

| project | what it is |
|---|---|
| [`Zagitta/gpu-unlock`](https://github.com/Zagitta/gpu-unlock) | GeForce tensor-rate unlock, 20/30/40 series |
| [`JustAResearcher/gpu-unlock-ada`](https://github.com/JustAResearcher/gpu-unlock-ada) | the Ada branch of the same idea |
| [`nlzy/turing-unlock`](https://github.com/nlzy/turing-unlock), [`KohakuBlueleaf/KohakUnlock`](https://github.com/KohakuBlueleaf/KohakUnlock) | Turing equivalents |
| [`kate-land/ga100vfi`](https://github.com/kate-land/ga100vfi), [`dalzyu/pico-ga100vfi`](https://github.com/dalzyu/pico-ga100vfi) | GA100 hardware fault-injection research |
| [`WildFlash1st/cmp90hx-unlock`](https://github.com/WildFlash1st/cmp90hx-unlock), [`1922708082/90HX-Studio`](https://github.com/1922708082/90HX-Studio) | CMP 90HX mining-card tooling |
| [`cmp.wiki`](https://cmp.wiki/) | community wiki for NVIDIA CMP mining cards |

The distinction that matters for anyone reading the map here: those projects are
about *changing* what a card does. This repository is about *reading* what a
card is. Compute-rate unlocks do not change the fuses documented in
[`register-map.md`](register-map.md), and nothing in this map says those fuses
can be changed.
