# 发现

五张 AD102 实卡，2026-12-04/05 采集。原始 dump 在 [`../data/`](../data/)，生成的
表格在 [`../results/summary.md`](../results/summary.md)。下面每个数字都能用
`scripts/ad102_decode.py` 和 `scripts/ad102_diff.py` 复现。

---

## 1. `10de:2689` 和 `10de:2684` 是同一颗 AD102，熔丝布局一致

| | RTX 4090 `10de:2684` | RTX 4070 Ti SUPER `10de:2689` |
|---|---|---|
| 样本数 | 2（华硕、微星） | 3（技嘉、索泰 ×2） |
| `PMC_BOOT_0` | `0x192000A1` | `0x192000A1` |
| PCI revision | `0xa1` | `0xa1` |
| `PTOP` 拓扑 | 12 GPC × 6 TPC，6 FBP，6 FBPA | 12 GPC × 6 TPC，6 FBP，6 FBPA |
| 窗口内被权限挡住的字数 | 4348 | 4348 |
| `OPT_PCIE_DEVIDA` / `DEVIDB` | `0x2684` / `0x26C4` | `0x2689` / `0x26C9` |

`PMC_BOOT_0` 编码的是架构、实现和 revision，两者完全相同。`PTOP` 读的是**施加熔丝
之前的物理版图**，两种 SKU 都报出完整的 AD102。被权限挡住的字数一个不差，说明两种
SKU 暴露的权限层配置也一样。

五份 dump 并集里有 818 个非零偏移，其中 592 个在五张卡上完全相同。只有 28 个是
「SKU 之间不同、SKU 内相同」，而这 28 个里 4 个是身份熔丝（`DEVIDA`、`DEVIDB` 和
两个功能位），其余全是承载不同屏蔽图案的 per-GPC / per-FBP 数组。**没有任何一个
寄存器只存在于一种 SKU 上。**

实际结论：**AD102 版 4070 Ti SUPER 不是「4090 同家族的核心」，它就是同一颗核心、
同一个步进、同一套熔丝块，只是关掉的部分更多。** 这件事 2024 年起就有拆解和芯片丝
印的报道，但据 GitHub 和网络检索，此前没有人在寄存器层面展示过。

## 2. 屏蔽位的账能对平

只用熔丝位算，没有拟合任何系数：

| 样本 | SM | CUDA | 位宽 | 显存 | L2 | ROP | 与官方规格 |
|---|---|---|---|---|---|---|---|
| 4090 华硕 | 128 | 16384 | 384-bit | 24 GB | 72 MB | 176 | 一致 |
| 4090 微星 | 128 | 16384 | 384-bit | 24 GB | 72 MB | 176 | 一致 |
| 4070 Ti S 技嘉 | 66 | 8448 | 256-bit | 16 GB | 48 MB | 96 | 一致 |
| 4070 Ti S 索泰 #1 | 66 | 8448 | 256-bit | 16 GB | 48 MB | 96 | 一致 |
| 4070 Ti S 索泰 #2 | 66 | 8448 | 256-bit | 16 GB | 48 MB | 96 | 一致 |

144 组 SM 里开 66 组是 45.83%，6 组显存分区里开 4 组是 66.7%——和 Tom's Hardware
2024 年报道这个版本时给的 45.8% / 66.7% 吻合，只不过这里是从芯片上读出来的。

**三组互不相干的寄存器指向同一套屏蔽**，这才是验证而不是巧合：

- **GPC → ROP。** 切 GPC 0–4 和 11 的那张索泰读出
  `OPT_ROP_DISABLE = 0x00C003FF`：bit 0–9（GPC 0–4 各 2 位）加 bit 22–23
  （GPC 11 的 2 位）。切 GPC 0–5 的两张读 `0xFFF`。两张 4090 分别读 `0x30`
  （GPC 2）和 `0x300000`（GPC 10）。
- **FBP → LTC。** 每组 FBP 两个 LTC。切 FBP 4,5 的卡读 `OPT_LTC_DISABLE = 0xF00`；
  切 FBP 2,3 的技嘉读 `0xF0`。
- **FBP → L2 切片。** 被关掉的 FBP 在它那 8 位切片掩码里是 `0xFF`。索泰两张的
  `0xFF` 在下标 4,5，技嘉那张在下标 2,3。三张卡其余的切片掩码完全相同
  （`81 42 24 18`），也就是说 48 MB 这个 SKU 级的裁剪是固定配方，只有位置跟着
  FBP 的切割走。

## 3. `OPT_*_DEFECTIVE` 读到 0，不等于没有坏块

### 两张 4090 是什么样

两张 4090 的坏块记账是自洽的——切到哪里，标记就在哪里，每个粒度都对得上：

**华硕（整组切掉 GPC 2，另外 GPC 0 和 GPC 1 各切 1 个 TPC）：**

```
OPT_GPC_DEFECTIVE        0x00000004   GPC 2
OPT_GPC_DISABLE_CP       0x00000004   GPC 2，晶圆测试阶段就被关
OPT_TPC_GPC2_DEFECTIVE   0x0000003F   GPC 2 的全部 6 个 TPC
OPT_TPC_GPC2_DISABLE_CP  0x0000003F
OPT_ROP_DEFECTIVE        0x00000030   GPC 2 的两组 ROP 分区
OPT_ROP_DISABLE_CP       0x00000030
OPT_TPC_GPC0_RECONFIG    0x00000001   GPC 0 里被切的那 1 个 TPC
OPT_TPC_GPC1_RECONFIG    0x00000001   GPC 1 里被切的那 1 个 TPC
```

**微星（整组切掉 GPC 10，GPC 2 切 1 个 TPC，GPC 0 切 1 个 TPC）：**

```
OPT_GPC_DEFECTIVE            0x00000400   GPC 10
OPT_ROP_DEFECTIVE            0x00300000   GPC 10 的两组 ROP 分区
OPT_TPC_GPC2_DEFECTIVE       0x00000002   GPC 2 的 TPC 1
OPT_TPC_GPC2_DISABLE_CP      0x00000002
OPT_L2SLICE_FBP5_DEFECTIVE   0x00000002   FBP 5 里的一个 L2 切片
OPT_L2SLICE_FBP5_DISABLE_CP  0x00000002
OPT_TPC_GPC0_RECONFIG        0x00000001
```

注意微星那张的坏块标记和华硕那张不重合——`OPT_TPC_GPC2_DEFECTIVE` 一张是 `0x3F`、
另一张是 `0x02`——所以这确实是按芯片走的，不是 SKU 常量。**这套机制是在工作的，而且
我们能看见它工作。**

### 三张 4070 Ti SUPER 是什么样

三张全部：**所有能读到的 `*_DEFECTIVE` 寄存器都是 0**，尽管 12 组 GPC 关了 6 组、
6 组 FBP 关了 2 组。`OPT_GPC_DEFECTIVE`、`OPT_FBP_DEFECTIVE`、`OPT_FBIO_DEFECTIVE`、
`OPT_LTC_DEFECTIVE`、`OPT_ROP_DEFECTIVE`、`OPT_PES_DEFECTIVE`、
`OPT_TPC_GPC0..6_DEFECTIVE`、`OPT_L2SLICE_FBP0..5_DEFECTIVE` 全是 0，所有
`_RECONFIG` 也是 0。

单看这一条，读起来就是「完美良片，纯产品分级」——这也是现在论坛上对这批卡的结论。

### 为什么这个结论站不住

**(i) 三颗芯片里有一颗带晶圆测试阶段的屏蔽。** 技嘉那张：

```
OPT_FBP_DISABLE_CP           0x00000008   FBP 3
OPT_LTC_DISABLE_CP           0x000000C0   FBP 3 的两个 LTC
OPT_L2SLICE_FBP3_DISABLE_CP  0x000000FF   FBP 3 的全部 8 个 L2 切片
```

FBP 3 在晶圆测试（chip probe）阶段就被关掉了，而 FBP 3 正是这张卡切掉的两组 FBP
之一（`OPT_FBP_DISABLE = 0x0C`，即 FBP 2 和 3）。所以这颗芯片上关于 FBP 3 的事在
晶圆阶段就定了——而 `OPT_FBP_DEFECTIVE` 仍然是 0。**那里读到 0，已经被证明会漏掉
一个真实发生过的晶圆测试事件。**

**(ii) 同一个 SKU 内部，切的位置不一样。** 三张 `10de:2689`，三种图案：

| 样本 | 切掉的 GPC | 切掉的 FBP |
|---|---|---|
| 技嘉 | 0,1,2,3,4,5 | 2,3 |
| 索泰 #1 | 0,1,2,3,4,5 | 4,5 |
| 索泰 #2 | 0,1,2,3,4,11 | 4,5 |

如果每颗 `10de:2689` 都是完整良片，用一个固定配方就够了。**每颗芯片切不同的 GPC 和
不同的 FBP，正是按坏块挑片的样子。** 这是旁证不是铁证——NVIDIA 也可能为别的原因轮换
图案——但它拿掉了「这些芯片是干净的」这个说法的依据。

**(iii) 保留下来的那半颗芯片，在 TPC 粒度上我们看不见。**
`OPT_TPC_GPCn_DEFECTIVE` 只能定位到 GPC 0–6（GA102 只命名到这里）。而
`10de:2689` **开启**的 GPC 是 6–11 或 5–10——恰好就是我们读不到 TPC 级坏块标记的那
一段。开启的 GPC 里某个 TPC 有坏块，这个方法完全看不到。

### 结论

两种解释都还站得住，现有数据分不开：

- **(a)** 这些芯片在 GPC / FBP 粒度上确实没有坏块，切核纯粹是产品分级；
- **(b)** `10de:2689` 这条打标流程根本不写 `*_DEFECTIVE`，那里读到 0 不含任何信息。

考虑到 (i)–(iii)，**(b) 是更稳妥的假设。不要把 `0x008205C4 == 0` 当成「这张
AD102 版 4070 Ti SUPER 是完整芯片」的证据，更不要因此多付钱。**

要定下这件事需要更多样本，见 [README](../README.zh-CN.md) 里的待解决问题。

## 4. 顺带的观察

- **每颗 `10de:2689` 都有 1 个 TPC 只出现在 `STATUS_OPT_TPC_GPCn` 里。**
  status 数组显示有三组 GPC 各切了 1 个 TPC，而原始的 `OPT_TPC_GPCn_DISABLE` 数组只
  能对上两组。第三个来自 GPC 7–11 的 `_RECONFIG` 或 `_DEFECTIVE`（偏移未定位），或者
  来自没找到的 `GPC8`/`GPC9` disable 寄存器。三张卡都是 STATUS 39 位、原始数组 38 位，
  完全一致。
- **一张 4090 上的 PLM 异常。** 华硕那张在 `0x00823800` 和 `0x00823B20` 读出
  `0x0004ABCF`，另外四张读 `0xFFFFFF8F`。未深究。
- **多媒体引擎的熔丝与 SKU 无关。** 五张卡的 `OPT_NVDEC_DISABLE = 0x6`、
  `OPT_NVENC_DISABLE = 0x1`、`OPT_NVJPG_DISABLE = 0xF`、`OPT_OFA_DISABLE = 0x0`、
  `OPT_DISPLAY_DISABLE = 0x0` 全部相同，也就是说这颗核心上 4070 Ti SUPER 的多媒体
  模块配置和 4090 一样。
- **`OPT_PCIE_LANE_DISABLE = 0`**，五张全是 0：两种 SKU 在熔丝层都没有削减 PCIe
  通道数。
