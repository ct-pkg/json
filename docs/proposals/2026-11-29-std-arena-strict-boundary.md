# 提案：`ct/std` 的 `arena` 在 ct 1.2.x 默认 C 边界下不可用（0.20.0 include；0.21.0 曾 rc=0；0.23.0 在 1.2.2 链接失败）

> 致：`ct/std` 维护方
> 提出方：项目 A（某 JSON 序列化包，本提案只在本仓登记，未改动目标仓任何文件）
> 依据：生成块 §9.10 CF-1…CF-5；受理、编号与排期由被提案方决定，本提案不预设。
> **2026-12-02 复核**：`ct/std 0.21.0` 已无 `#include`，1.2.1 下 rc=0；`ct/std 0.23.0` + `ct v1.2.2` 仍链接失败（缺 vtable 符号）。本提案对 0.20.0 仍成立；0.21.0/0.22.1/0.23.0 都需适配，不能视为已解决。

## 1. 现象

`ct v1.2.1` 默认 `--c-boundary=strict` 下，按 `ct/std` **0.20.0** 的文档写法 `import std::arena::Arena;`
无法编译。错误落在包内 `std/arena/Arena.h.ct:27` 的 `#include <stdlib.h>`，而不是消费方代码。

同包的 `std::str::CharStr`（`.m.ct` + `CharStr.shim.h` 形态）在同一工具链、同一默认边界下可以编译；
只有 `arena` 这一个 `.h.ct` 自有类型命中。

## 2. 最小复现

```console
$ ct --version
ct v1.2.1

$ ct get ct/std@0.20.0
$ # store 根记为 <std-store>

$ cat > arena_probe.ct <<'CT'
import std::arena::Arena;

int main(void) {
    Arena a = {};
    return 0;
}
CT

$ ct build arena_probe.ct -I <std-store> -o arena_probe
<std-store>/std/arena/Arena.h.ct:27:1: error: a strict C boundary forbids '#include'; use .m.ct or <base>.shim.h
$ echo $?
1
```

加 `--c-boundary=allow` 后可编译并运行，说明代码本身可用，问题只在默认边界：

```console
$ ct build arena_probe.ct -I <std-store> --c-boundary=allow -o arena_probe
'cc' -std=c99 -I '.ctbuild' '.ctbuild/arena_probe.c' '.ctbuild/Arena.c' '-o' 'arena_probe'
$ ./arena_probe; echo $?
0
```

对照：同版本、同命令形态下的字符串模块在默认边界下通过：

```console
$ cat > str_probe.ct <<'CT'
import std::str::CharStr;

int main(void) {
    char *s = "abc";
    return s.length() == 3 ? 0 : 1;
}
CT
$ ct build str_probe.ct -I <std-store> -o str_probe
'cc' -std=c99 -I '<std-store>/std/str' -I '.ctbuild' ... '-o' 'str_probe'
$ ./str_probe; echo $?
0
```

## 3. 期望行为

在 `ct v1.2.1` 默认 `--c-boundary=strict` 下，`import std::arena::Arena;` 能直接编译并运行，
不需要消费方额外传 `--c-boundary=allow`。

`arena` 是包文档声明的 `.h.ct` 自有类型（README §1），它与 `CharStr` 等 `.m.ct + .shim.h`
模块应在同一默认边界下都可用。具体改法由贵方决定；只提示一条本仓已踩过的约束：
shim 文件必须是真实 C 实现，不应把 `#include` 单独抽成一个空壳文件。

## 4. 影响范围

- 任何在 `ct v1.2.1`（默认 strict）下 `import std::arena::Arena;` 的消费方，全部编译失败。
- 依赖 arena 做批量分配的包（含项目 A 的树存储方案）无法在不改构建参数的前提下使用该模块。
- 消费方无法自行修复：改的是包内 `.h.ct`，且第三方构建通常不传 `--c-boundary=allow`。
- 不受影响：`str` / `io` / `num` / `math` 等 `.m.ct + .shim.h` 模块；只用内置 `Vec` / `Map` 的代码。

## 5. 实测版本

| 项 | 值 |
| --- | --- |
| 编译器 | `ct v1.2.1`（2026-12-02 复核；初测为未发布的 1.2.0 预发布构建） |
| 被提案包 | `ct/std 0.20.0`（tag `v0.20.0`，commit `9949543b0260de6d19223473186b7b873cd90571`，digest `sha256:60d2e7dd…`） |
| 获取方式 | `ct get ct/std@0.20.0`（正常安装，非离线拷贝） |
| 环境 | macOS；`cc` 为系统默认 C 编译器；无额外 `--cflags` |
| 边界参数 | 默认（未传 `--c-boundary`）；对照实验只额外加 `--c-boundary=allow` |

> 2026-12-02 补充：在 `ct v1.2.1` 上复跑，`ct/std 0.20.0` 仍复现本提案；`ct/std 0.21.0` 已把
> `Arena` 的 libc 调用移入 `Raw.m.ct`，默认 strict 下可直接编译（rc=0）。本提案对 0.20.0 成立；
> 0.21.0 只移除了 include，0.22.1 / 0.23.0 在 1.2.2 下仍链接失败，因此“strict 可 import”不等于“可用”。

## 6. 承诺对应

无对应承诺条目

> 背景（不构成承诺）：包 README §1 声明 `arena` 属于“CT 自有类型（`.h.ct`）”，§9 声明
> “编译器下限 0.67.0：本包只承诺在 0.67.0 上验证”。两处都没有对 1.x 默认 C 边界的兼容性作出承诺，
> 因此按 CF-3 记为“无对应承诺条目”，只作为现象定位的上下文。

## 7. 附：本提案的边界声明（CF-1 / CF-4 / CF-5）

- 本文件只存在于提出方仓内；未在目标仓创建 issue、未占用编号、未改任何索引或状态。
- 是否受理、用什么编号、排进哪个阶段、是否接受“改 shim / 拆 `.m.ct` / 其他方案”，均归被提案方。
- 文中用 `<std-store>` 代替本机绝对路径，用“项目 A”指代提出方，未引用第三方项目名与 issue 编号。
