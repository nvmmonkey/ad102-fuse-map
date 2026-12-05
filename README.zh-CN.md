# ad102-fuse-map

NVIDIA **AD102**（Ada Lovelace）核心的只读熔丝影子寄存器地图，由五张实卡的
dump 推导而来，并附上可复现的工具。

[English](README.md) · [项目边界](SCOPE.md)

---

## 这个仓库回答什么问题

RTX 4070 Ti SUPER 有两种芯片版本：常规的 **AD103**（`10de:2705`，VBIOS
`95.03.*`），以及少见的 **AD102** 版（`10de:2689`，VBIOS `95.02.*`）——后者和
RTX 4090 同一代核心。换核这件事媒体 2024 年就报道过。但一直没有人公开过**寄存器
层面的证据**，证明它和 4090 是**同一颗核心、同一套熔丝布局**，也没有人公开过能让
你自己读出任意 AD102 配置的偏移表。

这个仓库补上这两件事，全程只用 PL0 权限读 BAR0 里的 `NV_FUSE` 影子窗口。

### 三个结论

**1. `10de:2689` 和 `10de:2684` 是同一颗 AD102，熔丝布局完全一致。**

五张卡的 `PMC_BOOT_0` 全部是 `0x192000A1`，PCI revision 全部是 `0xa1`，`PTOP`
读出的拓扑全部是 12 GPC × 6 TPC + 6 FBP——也就是完整的 AD102 版图，两种 SKU 都
一样。所有屏蔽、身份、坏块、晶圆测试类熔丝都在**同一个偏移**上，per-GPC 和
per-FBP 的数组也是同一批数组。

**2. 屏蔽位的账能对平，两种 SKU 都对平。**

这张地图不是猜的，它是靠「只用熔丝位重建每张卡的官方出厂规格」验证的：

| SKU | 只用熔丝算出来 | 官方规格 |
|---|---|---|
| RTX 4090 `10de:2684` | 128 SM / 16384 CUDA / 384-bit / 24 GB / 72 MB L2 / 176 ROP | 完全一致 |
| RTX 4070 Ti SUPER `10de:2689` | 66 SM / 8448 CUDA / 256-bit / 16 GB / 48 MB L2 / 96 ROP | 完全一致 |

五张全中，两种 SKU，四个板卡厂，五颗不同的芯片。8448 CUDA 是 AD102 满血 18432 的
45.8%，4/6 个显存分区是 66.7%——和 Tom's Hardware 2024 年报道这个版本时给的数字
一模一样，只不过现在是从硅片上读出来的，不是从规格表上抄的。

**3. `OPT_*_DEFECTIVE` 读到 0，不等于这颗芯片没有坏块。**

这一条和现在论坛上关于这批卡的说法相反，也是这个仓库最值得看的一段。

两张 RTX 4090 的坏块熔丝是自洽的：被切掉的那一组 GPC 在 `OPT_GPC_DEFECTIVE` 里
有标记，`OPT_TPC_GPCn_DEFECTIVE`、`OPT_ROP_DEFECTIVE` 和对应的 `_DISABLE_CP` 位
也都对得上。而三张 RTX 4070 Ti SUPER **所有能读到的 `*_DEFECTIVE` 寄存器全部是
0**，尽管它们各切掉了 12 组 GPC 中的 6 组、6 组 FBP 中的 2 组。

看起来就是「完美良片，纯刀法分级」——直到你去读晶圆测试（chip probe）那一类熔丝。
技嘉那张卡上 `OPT_FBP_DISABLE_CP = 0x08`、`OPT_LTC_DISABLE_CP = 0xC0`、
`OPT_L2SLICE_FBP3_DISABLE_CP = 0xFF`：**FBP3 在晶圆测试阶段就被关掉了**，而 FBP3
正是这张卡切掉的两组 FBP 之一。所以三颗芯片里至少有一颗并不干净，只是
`*_DEFECTIVE` 这一组寄存器没有记录它。

两种解释都还站得住，现有数据分不开：

- **(a)** 这些芯片在 GPC / FBP 这个粒度上确实没有坏块，切核纯粹是产品分级；
- **(b)** `10de:2689` 这条打标流程根本不写 `*_DEFECTIVE`，所以那里读到 0 不含任何
  信息。

更稳妥的是 (b)，有三条理由：上面技嘉那张卡的晶圆测试熔丝；三张卡**切的位置不一样**
（GPC 0–5 对 GPC 0–4+11，FBP 2–3 对 FBP 4–5）——这是按片挑选的样子，不是一个固定
产品配方的样子；以及 GPC 7–11 的 `OPT_TPC_GPCn_DEFECTIVE` 在 AD102 上根本定位不
到，也就是说**保留下来的那半颗芯片里，TPC 粒度的坏块我们完全看不见**。

**实际结论：不要把 AD102 版 4070 Ti SUPER 当成一张「潜在的 4090」来定价。**
`0x008205C4` 读到 0，并不能证明这颗芯片是完整的。

---

## 快速开始

查型号不需要 root，只有打开 `resource0` 需要。

```sh
# 1. 这台机器能不能用，核心是哪一颗？
python3 scripts/gpu_identify.py

# 2. 采集一份只读 dump（每张卡一个 JSON）
sudo python3 scripts/ad102_collect.py --out-dir data/

# 3. 解码，并自动和官方规格对账
python3 scripts/ad102_decode.py data/ad102_card_*.json

# 4. 多卡对比——这张地图就是这么推出来的
python3 scripts/ad102_diff.py data/*.json
python3 scripts/ad102_diff.py --correlate data/*.json
```

当宿主机把 PCIe 藏起来时，`gpu_identify.py` 会返回非 0。这种情况包括：没做直通的
Docker、WSL2 和 Hyper-V GPU-PV（设备列表里能看到 `MSFT1000:00`），以及大多数做了
沙箱的租卡平台。在这些机器上 `nvidia-smi` 正常，但 `/sys/bus/pci/devices/` 里没有
显卡，BAR0 根本映射不了——**租之前先用这一步验货**。你需要裸金属，或者带真实 VFIO
直通的虚拟机。

## 目录结构

| 路径 | 内容 |
|---|---|
| `scripts/ad102_fusemap.py` | 地图本体（纯数据）+ 解码函数 |
| `scripts/gpu_identify.py` | 宿主机和核心验货，不需要 root，不碰硬件 |
| `scripts/ad102_collect.py` | 只读 BAR0 采集 → JSON |
| `scripts/ad102_decode.py` | JSON → 配置报告 + 规格自检 |
| `scripts/ad102_diff.py` | 多卡差分对比 |
| `data/*.json` | 本仓库每一条结论背后的五份原始 dump |
| `data/ad102_fuse_map.json` | 机器可读的地图 |
| `docs/register-map.md` | 偏移表，标了置信度 |
| `docs/findings.zh-CN.md` | 完整分析（中文） |
| `docs/methodology.md` | 如何复现和扩展这张地图 |
| `docs/references.md` | 出处与前人工作 |
| `results/` | 生成的报告（`decode.txt`、`diff.txt`、`summary.md`） |

## 样本

| # | SKU | 板卡厂 | VBIOS | 切掉的 GPC | 切掉的 FBP | 坏块标记 |
|---|---|---|---|---|---|---|
| 1 | RTX 4090 | 华硕 | `95.02.3C.80.13` | GPC 2 | — | 自洽，指向 GPC 2 |
| 2 | RTX 4090 | 微星 | `95.02.3C.C0.5F` | GPC 10 | — | 自洽，指向 GPC 10 |
| 3 | RTX 4070 Ti SUPER | 技嘉 | `95.02.6C.00.32` | GPC 0–5 | FBP 2,3 | 无，**但** FBP3 在晶圆测试被关 |
| 4 | RTX 4070 Ti SUPER | 索泰 | `95.02.6C.00.68` | GPC 0–5 | FBP 4,5 | 无 |
| 5 | RTX 4070 Ti SUPER | 索泰 | `95.02.6C.00.68` | GPC 0–4, 11 | FBP 4,5 | 无 |

五张都是短租的机器（宿主机有真实 PCIe 直通）。完整表格见
[`results/summary.md`](results/summary.md)。

## 待解决的问题 —— 征集样本

补一份 dump 成本很低，而缺口很具体：

1. **`OPT_TPC_GPC7..11_DEFECTIVE` / `_DISABLE_CP` / `_RECONFIG` 的偏移。**
   GA102 的头文件只命名到 GPC 0–6。一张在 GPC 7–11 里有**部分** TPC 被切、并且
   带坏块标记的卡，就能把这几个定下来。
2. **`OPT_TPC_GPC8_DISABLE` 和 `GPC9_DISABLE`。** `0x820780`/`0x820784` 在五张卡
   上都读 0，哪怕 `STATUS_OPT_TPC_GPC8` 明确显示有切割。所以这两组 GPC 的原始
   disable 熔丝在别的地方。这也解释了为什么每张 4070 Ti SUPER 都有一个 TPC 只出现
   在 STATUS 里，在所有能读到的原始数组里都找不到。
3. **`10de:2689` 到底会不会写 `*_DEFECTIVE`？** 三份样本不够。再来第四、第五份，
   最好是别的板卡厂或别的切割图案，就能分开上面的 (a) 和 (b)。
4. **同核心的其他 SKU**：RTX 4090D（`10de:2685`）、RTX 6000 Ada、L40，以及有报道
   提到的 AD102 版 RTX 4080。每一个都是新的屏蔽样本点。
5. **`0x820DBC`、`0x822200`、`0x822880` 这三组没有名字的 12 宽 per-GPC 数组是什么。**

贡献方式：跑 `ad102_collect.py`，确认 `ad102_decode.py` 的自检和你这张卡的官方规格
对得上，然后开 issue 贴 JSON。PDI 是每颗芯片唯一的序列号，不想公开可以删掉，解码
不依赖它。

## 边界

按设计只做只读。见 [SCOPE.md](SCOPE.md)：本项目记录的是如何**读出**一张卡的配置，
不包含、也不接收任何烧写熔丝、故障注入或解锁的流程。熔丝是一次性可编程的；这里的
任何内容都没有主张任何配置可以被改变，这张寄存器地图本身也不构成那种证据。

## 致谢

寄存器的**名字**来自 [`Aubrey3281/90hx-vfi`](https://github.com/Aubrey3281/90hx-vfi)
里公开的一份解码过的 GA102 `dev_fuse.h` 硬件参考头文件
（`artifacts/maps/ga102_fuse_map.json`）。那份地图覆盖的是 Ampere GA102；AD102 的
偏移、12 GPC 的扩展、搬家的那几个寄存器，以及这里的五份样本，都是本仓库自己的工作。
更多前人工作见 [`docs/references.md`](docs/references.md)。

## 许可

代码和文档用 MIT。`data/` 里的 dump 是硬件测量数据，按数据发布。
