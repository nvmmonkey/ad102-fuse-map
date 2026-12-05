# Methodology / 方法

## The problem

NVIDIA publishes no Ada `dev_fuse.h`. `NVIDIA/open-gpu-kernel-modules` contains
no `NV_FUSE_OPT_GPC_DISABLE` or `OPT_TPC_GPCn_DISABLE` definitions, and a GitHub
search for an AD102 fuse map returns nothing. So the offsets have to come from
somewhere else.

## The method: differential comparison against known-good ground truth

The trick is that you already know the answer for each card. NVIDIA publishes
the shipping configuration of every SKU — SM count, bus width, VRAM, L2 size,
ROP count. So:

1. **Start from a neighbouring architecture's names.** A decoded GA102
   `dev_fuse.h` is public (see [references](references.md)). GA102 is Ampere,
   7 GPC, 6 FBP. Ada reuses most of the fuse block layout, so GA102 names give
   you candidate offsets for everything that is not GPC-count-dependent.

2. **Dump the whole window, read-only.** `ad102_collect.py` reads every 32-bit
   word in `0x00820000`–`0x00825FFF` and records the non-zero ones. About 4348
   words come back as `0xBADFxxxx` (priv-blocked) and are skipped; roughly
   750–775 carry real values.

3. **Bucket the offsets across samples.** `ad102_diff.py` splits the union of
   all offsets three ways:

   - *identical on every sample* (592 offsets) — architecture constants,
     feature enables, PLM masks;
   - *constant within a SKU, different between SKUs* (28 offsets) — SKU identity
     and the product-tier parts of the floorsweep;
   - *different between two cards of the same SKU* (198 offsets) — die id,
     per-die calibration, and crucially the *position* of the floorsweep.

   The third bucket is where the per-GPC and per-FBP arrays reveal themselves:
   two cards of the same SKU cut a different GPC, so exactly the registers that
   encode "which GPC" move, and they move together.

4. **Close the accounting.** This is the actual proof. Take only the candidate
   floorsweep registers and compute the shipping configuration from them:

   ```
   TPC enabled   = 72 - popcount(STATUS_OPT_TPC_GPC0..11)
   SM            = TPC enabled × 2
   CUDA          = SM × 128
   bus width     = (6 - popcount(OPT_FBP_DISABLE)) × 64 bits
   VRAM          = (6 - popcount(OPT_FBP_DISABLE)) × 4 GB
   L2            = (48 - popcount(OPT_L2SLICE_FBP0..5_DISABLE)) × 2 MB
   ROP           = (12 - popcount(OPT_GPC_DISABLE)) × 16
   ```

   If the map is wrong, these will not land on 128 SM / 16384 CUDA / 384-bit /
   24 GB / 72 MB / 176 ROP for a 4090 and 66 SM / 8448 CUDA / 256-bit / 16 GB /
   48 MB / 96 ROP for a 4070 Ti SUPER. They do, on all five samples, with no
   fitted constants. `ad102_decode.py` runs this check automatically and prints
   `self-check: matches the published shipping spec exactly`.

5. **Cross-validate between families.** Independent fields must agree with each
   other, not just with the spec sheet:

   - the `0xFF` entries in the L2 slice array must land on the FBP indices that
     `OPT_FBP_DISABLE` names — on the Gigabyte card the cut moves from FBP 4,5
     to FBP 2,3 and the `0xFF` pair moves with it;
   - `OPT_LTC_DISABLE` must light 2 bits per disabled FBP — `0xF0` for FBP 2,3
     and `0xF00` for FBP 4,5, which is what the samples show;
   - `OPT_ROP_DISABLE` must light 2 bits per disabled GPC — the ZOTAC sample
     that cuts GPC 0–4 and 11 reads `0x00C003FF`, i.e. bits 0–9 and 22–23,
     exactly.

   Three independent fields agreeing on the same floorsweep is what turns a
   plausible map into a validated one.

6. **Locate the relocations.** A field that must exist but is not where GA102
   puts it has to be found by elimination: find a sample that exercises it, then
   look for the only register in the window carrying the expected value. GPC 10
   and 11's `OPT_TPC_GPCn_DISABLE` were found this way — the MSI 4090 fully cuts
   GPC 10, and `0x00820BA0` is the only unexplained register holding `0x3F`.

## Sampling strategy

What makes a sample useful is not the card but the *cut pattern*. Two cards with
identical fuses add nothing. The five samples here were chosen (and in two cases
discovered by luck) to vary:

| sample | what it contributes |
|---|---|
| 4090 with GPC 2 cut | anchors the low end of every per-GPC array |
| 4090 with GPC 10 cut | locates GPC 10's relocated registers; proves the arrays are indexed, not fixed |
| 4070 Ti SUPER, GPC 0–5 / FBP 4,5 | the common `10de:2689` recipe |
| 4070 Ti SUPER, GPC 0–5 / FBP 2,3 | moves the FBP cut, validating the FBP/LTC/L2 chain |
| 4070 Ti SUPER, GPC 0–4+11 / FBP 4,5 | moves the GPC cut within the SKU; locates GPC 11 |

Note the practical filter: on a rental, check `nvidia-smi --query-gpu=vbios_version`
first. `95.02.*` is AD102, `95.03.*` is AD103 and worthless here. Most RTX 4070
Ti SUPER stock is AD103, so expect to discard several instances.

## Host requirements

Mapping BAR0 needs the GPU to appear in `/sys/bus/pci/devices/` with a
`resource0` file. That rules out:

- Docker/container GPU rentals without PCIe passthrough — `nvidia-smi` works,
  `/sys/bus/pci/devices/` has no GPU;
- WSL2 and Hyper-V GPU-PV hosts — the device list shows `MSFT1000:00` instead of
  `0000:xx:00.0`.

`gpu_identify.py` returns non-zero on those, in about a second. Run it before
paying for an instance. Datacentre multi-GPU nodes are usually native Linux;
single-card consumer hosts are the ones most likely to be Windows + WSL2.

## 中文摘要

NVIDIA 没有公开 Ada 的 `dev_fuse.h`，`open-gpu-kernel-modules` 里也没有这些熔丝
定义，GitHub 上搜不到 AD102 的熔丝地图。所以偏移只能自己推。

做法是**用已知答案做差分**：每张卡的出厂规格（SM 数、位宽、显存、L2、ROP）都是
公开的，所以

1. 先拿邻近架构（GA102，Ampere，7 GPC）公开的头文件名字当候选偏移；
2. 只读 dump 整个 `0x820000`–`0x825FFF` 窗口；
3. 把所有偏移按「五张全同 / SKU 内相同但 SKU 间不同 / 同 SKU 内也不同」分三桶，
   第三桶里会自己浮现出 per-GPC 和 per-FBP 数组——因为同 SKU 两张卡切的 GPC 不同，
   编码「切哪一组」的那些寄存器会一起动；
4. **对账**：只用候选的屏蔽寄存器把出厂规格算回来。地图错了就对不上 4090 的
   128 SM / 384-bit / 72 MB / 176 ROP 和 4070 Ti SUPER 的 66 SM / 256-bit /
   48 MB / 96 ROP。五张全对，没有拟合任何系数；
5. **交叉验证**：L2 切片数组里的 `0xFF` 必须落在 `OPT_FBP_DISABLE` 指定的 FBP 上，
   `OPT_LTC_DISABLE` 每关一组 FBP 必须亮 2 位，`OPT_ROP_DISABLE` 每关一组 GPC 必须
   亮 2 位。三个互不相干的字段指向同一套屏蔽，地图才算验证过；
6. **找搬家的寄存器**：用排除法。GPC 10/11 的 `OPT_TPC_GPCn_DISABLE` 就是这么找到
   的——微星那张 4090 整组切掉 GPC 10，而 `0x00820BA0` 是窗口里唯一一个还没有解释、
   值刚好是 `0x3F` 的寄存器。

样本有没有用，不看卡，看**切割图案**。两张熔丝完全一样的卡等于没加样本。

租机器时先看 `nvidia-smi --query-gpu=vbios_version`：`95.02.*` 是 AD102，
`95.03.*` 是 AD103（这里没用）。市面上大多数 4070 Ti SUPER 是 AD103，要做好连退
几台的准备。另外没做 PCIe 直通的容器、以及 WSL2 / Hyper-V 宿主机（设备列表里是
`MSFT1000:00`）都读不到 BAR0，`gpu_identify.py` 一秒就能判断，**租之前先跑**。
