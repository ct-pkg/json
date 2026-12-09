# 提案：`g8-version` 无法表示“收口后 PATCH 修复”的版本状态

> 致：方法论维护方（`ai-engineering`）
> 提出方：项目 A（本提案只落在提出方仓内，未写入目标仓任何文件）
> 依据：`§E.9.10` CF-1…CF-5；受理、编号与排期由目标方决定。

## 1. 现象

项目处于「某 MINOR phase 已收口、之后打了一个 PATCH fix」的状态时，`docs/version.txt`（当前版本）
与 `docs/version-prev.txt`（上次收口版本）只在 PATCH 位不同。按 `spec.py g8` 的真实输出，这种合法状态被判成两次错误：

- 「同 MAJOR 内 MINOR 必须恰好 +1」
- 「phase 收口 PATCH 必须归零」

即 `g8-version` 只建模了「上一次收口 → 这一次收口」的跳变，没有 `§E.6.7` V-2 / V-3 的「PATCH 随 fix +1」分支。
下游要么删掉版本文件（`g8-version` 退化为 skip，等于不检查），要么把版本写成不真实的收口值才能变绿。

## 2. 最小复现

最小夹具（目录结构）：

```text
<fixture>/
├── spec.py
└── docs/
    ├── version.txt          # 0.6.1（收口后一次 fix）
    ├── version-prev.txt     # 0.6.0（上次收口）
    ├── version-log.txt      # PH-6 0.6.0
    └── phases/PH-6/card.md  # 编号 PH-6 / version-minor 6 / status: closed
```

命令与原始输出：

```console
$ FIXTURE=$(mktemp -d)
$ cp spec.py "$FIXTURE"/
$ mkdir -p "$FIXTURE/docs/phases/PH-6"
$ printf '0.6.1\n' > "$FIXTURE/docs/version.txt"
$ printf '0.6.0\n' > "$FIXTURE/docs/version-prev.txt"
$ printf 'PH-6 0.6.0\n' > "$FIXTURE/docs/version-log.txt"
$ # card.md 只含 编号/version-minor/status 三行与两张空表
$ python3 spec.py g8 --root "$FIXTURE"
FAIL g8-version: 同 MAJOR 内 MINOR 必须恰好 +1：0.6.0 -> 0.6.1（V-1、PN-2）
FAIL g8-version: phase 收口 PATCH 必须归零：0.6.1（V-1）
$ echo $?
1
```

同一夹具只改版本文件，三种“真实可能”的取值全部失败：

| `version.txt` | `version-prev.txt` | 结果 |
| --- | --- | --- |
| `0.6.1` | `0.6.0` | 上示两条 FAIL（PATCH 位不同） |
| `0.6.0` | `0.6.0` | `FAIL g8-version: PH-6 版本未变，但版本日志没有第二个 stage 记录（PN-10）` |
| `0.7.0` | `0.6.0` | `FAIL g8-version: 版本 0.7.0 与 phase PH-6 不对应（PN-2）` |

第三行说明：当前卡片仍是已收口的 `PH-6`，`MINOR` 只能等于 6；要写 `0.7.0` 必须先有 `PH-7`。
因此在“PH-6 已收口、PH-7 未开卡、其间打了一个 fix”的窗口里，**没有任何真实值能让 `g8-version` 退出 0**；
能过的只有伪造第二条 stage 记录，或提前把当前卡改成 PH-7。

## 3. 期望行为

同一 MAJOR、同一 MINOR、`PATCH` 增加时（即收口后的 fix）：

- 不应再套用「MINOR 恰好 +1」与「PATCH 归零」两条收口判据；
- 若 `§E.6.7` V-2 / V-3 是现行口径，则应允许该状态通过，并把这次 PATCH 与一条处置为 `fixed` 的缺陷条目对上；
- 若维护方选择另一种口径（例如 `version.txt` 只记录最近一次收口版本、PATCH 另有承载），请在规范里写明，使下游能按同一含义填写文件。

两种口径都属目标方决定，本提案不预设实现方式。

## 4. 影响范围

- 任何「phase 已收口、下一个 phase 未开卡、其间打了 fix」的项目：填写 `docs/version*.txt` 后 `g8` 必定红，且没有合规取值；
- 删掉文件可以逃避红，但 `g8-version` 变 skip，等于版本判据失效；
- 受影响判据：V-1、V-2、V-3、V-5，以及 `g8-version` 的可用性；不涉及 `g4-version` 的发版/收口两时点核对。

## 5. 实测版本

| 项 | 值 |
| --- | --- |
| 规范 | 2.0.0（工程份 sha256 `3cdb32f1b53b73baf612391882311b89c9fbdaef3c739f149d6dd865f32d7d21`；AI 份 `220081c8a48c2e02a971a65e76fb8f8ddd8b0cc6a0e5d8dc2af21509b1b6ed5e`） |
| 判据脚本 | `spec.py`（随 2.0.0 复制件，未改动判定逻辑） |
| 编译器 / 环境 | `ct v1.2.1`；macOS；Python 3 |
| 夹具 | 见 §2，仓库外的临时目录，可整体丢弃 |

## 6. 承诺对应

`§E.6.7` V-2：「PATCH 只记 fix，不记功能；phase 窗口内每次 PATCH +1 都能追到一个被立案的缺陷条目」；
V-3：「PATCH 与 fix 严格一一对应」。两行都把 `g8-version` 写成判据实现方，但当前实现没有 PATCH 分支，
与该承诺不一致。

## 7. 附：边界声明（CF-1 / CF-4 / CF-5）

- 本文件只在提出方仓内；目标仓的 `git diff`、提交路径与 issue 索引没有任何本次写入。
- 是否受理、用什么编号、进哪个阶段、选哪种口径，均由目标方决定；本提案不写“应开 P1”“排进某 phase”。
- 全文用“项目 A”与 `<fixture>` 指代，不引用第三方项目名、绝对路径或 issue 编号。
