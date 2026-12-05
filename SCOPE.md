# Scope and limits / 项目边界

## In scope

Reading, decoding and documenting the configuration NVIDIA's AD102 die reports
about itself through the `NV_FUSE` shadow registers in BAR0: which GPCs, TPCs,
FBPs, LTCs, L2 slices and ROP partitions are enabled, which carry defect or
chip-probe markers, and which PCI identity the die claims.

Everything in this repository is a read. `ad102_collect.py` opens `resource0`
with `O_RDONLY | O_SYNC` and maps it `PROT_READ`, so the kernel would fault a
write rather than let it reach the device. `gpu_identify.py` reads sysfs text
files only. `ad102_fusemap.py`, `ad102_decode.py` and `ad102_diff.py` never
touch hardware at all.

## Out of scope

This project does not contain, and will not accept contributions containing:

- fuse programming, burning, or override sequences;
- voltage fault injection, glitching, or any other procedure for defeating a
  write-protection or privilege-level check;
- VBIOS modification, signature bypass, or driver patching;
- board-level hardware modification (memory replacement, PCB transplants).

Issues or pull requests in those directions will be closed. The register map is
published so that owners and buyers can see what a card actually is, not as a
step toward changing it.

## What the map does *not* imply

Fuses are one-time programmable. The fact that a register exists at a known
offset and reads back a value says nothing about whether that value can be
changed, and this repository makes no such claim. A card's enabled
configuration is what it is.

In particular, **a zero in `OPT_GPC_DEFECTIVE` or any other `*_DEFECTIVE`
register is not a certificate that the die is defect-free** — see
[`docs/findings.md`](docs/findings.md), finding 3. Do not pay a premium for a
card on the strength of a zero there.

## Legal and warranty

Mapping BAR0 requires root. Doing so on hardware you do not own or are not
authorised to inspect may breach a provider's terms of service; check before
you run it on a rental. Reading registers does not modify the device, but any
low-level access may be outside the terms of a manufacturer warranty.

## 中文摘要

本仓库只做**只读**：把 AD102 通过 BAR0 里 `NV_FUSE` 影子寄存器自报的配置读出来、
解码、记录下来。采集脚本以 `O_RDONLY` 打开、以 `PROT_READ` 映射，内核层面就写不
进去。

**不做也不接受**：烧写/覆写熔丝、电压故障注入或任何绕过写保护与权限检查的方法、
改 VBIOS 或绕签名、改板级硬件（换显存、移植 PCB）。相关 issue 和 PR 会直接关闭。

熔丝是一次性可编程的。知道一个寄存器在哪、读出什么值，不代表那个值能被改变，本仓库
也没有做这种主张。尤其是：**`OPT_GPC_DEFECTIVE` 或任何 `*_DEFECTIVE` 读到 0，不是
「这颗芯片没坏块」的证明**，详见 [`docs/findings.zh-CN.md`](docs/findings.zh-CN.md)
第 3 条。不要因为那里是 0 就为一张卡多付钱。

映射 BAR0 需要 root。在不属于你、或你没有被授权检查的硬件上这么做，可能违反服务商
的条款；在租来的机器上跑之前先确认。读寄存器不会改动设备，但任何底层访问都可能超出
厂商保修条款。
