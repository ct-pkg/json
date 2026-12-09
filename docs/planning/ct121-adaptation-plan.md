# ct v1.2.1 适配方案（2026-12-02）

> 状态：**分析完成，适配已落库；2026-12-02 REVIEW：文档同步部分有条件通过；D-007 已裁定值节点与 golden，PH-7 草案待 REQ 定稿**。本文只登记事实、变更与待裁项，不替代 phase 卡。
> 触发：`ct v1.2.1` 已发布，`ct v1.2.0` 未发布。
> 2026-12-02 复核：`ct v1.2.2` 在本方案范围内与 1.2.1 行为一致；`ct/std 0.23.0` 的 arena 在 1.2.2 下仍链接失败（本方案不采用）。AP 证据保留 1.2.1 原始记录。
> 基线：`ct --version` → `ct v1.2.1`（2026-12-02，macOS arm64）；store 内 `ct/std` 有 0.19.0 / 0.20.0 / 0.21.0 / 0.22.1 / 0.23.0。
> 范围：全仓把 `ct v1.2.0` 当作“已发布/当前工具链”的引用，含依赖说明、`applies-to` 类版本声明与实测记录。
> 不改：包版本 `0.6.1`、`src/`、`test/`、`ct.pkg`、`docs/requirements.md`、决策记录。

## 0. 判定规则

| 规则 | 内容 |
| --- | --- |
| R-1 | 只有把 `1.2.0` 当作“已发布/正在使用的工具链版本”才算待改引用。 |
| R-2 | 历史实测记录保留原版本，追加 `v1.2.1` 复核结果；不静默改写原始输出。 |
| R-3 | “1.2.0 未发布”这类**版本说明**保留；它不是对 1.2.0 的使用引用。 |
| R-4 | 外部包清单原文（`ct/std 0.23.0` 的 `requires ct >= 1.2.1`）不篡改，只注明等效下限。 |
| R-5 | 与 ct 版本无关的 `1.2.0`（`spec.py` 的 g8 版本日志夹具）不动。 |

## 1. 排查结果总览

初始扫描得到 35 处 `1.2.0` 命中：33 处是 ct 版本引用，2 处是 `ct/std` 清单原文；另有 1 处 `spec.py` 夹具（非 ct 版本）。

| 文件 | 原引用 | 处理 | 条目 |
| --- | --- | --- | --- |
| `docs/status.md` | 2 | 改为 `ct v1.2.1`，记录原 1.2.0 为预发布构建 | AP-01 |
| `docs/review/ct-1.2-impact-2026-11-30.md` | 5 | 改当前版本、保留历史、新增 §十一 差异表 | AP-02、AP-03、AP-04 |
| `docs/review/ct-1.2-language-assessment.md` | 6 | 环境与结论改为 `v1.2.1`，注明初测为预发布 | AP-05 |
| `issues/JSON-3.md` | 1 | 证据改为 1.2.1 硬错；新增复核段 | AP-06 |
| `issues/JSON-4.md` | 1 | 证据改为 1.2.1；补复现命令 | AP-07 |
| `issues/JSON-19.md` | 6 | P0 证据改为 1.2.1；补聚合体修复说明 | AP-08 |
| `issues/JSON-20.md` | 2 | 证据改为 1.2.1；复跑结果不变 | AP-09 |
| `issues/JSON-21.md` | 4 | 证据/标题改为 1.2.x；复跑结果不变 | AP-10 |
| `docs/proposals/2026-11-29-std-arena-strict-boundary.md` | 6 | 实测版本改为 1.2.1；补 0.21.0 已解阻说明 | AP-11 |
| `docs/proposals/2026-11-29-ai-engineering-g8-patch-only.md` | 1 | 实测环境改为 1.2.1 | AP-12 |
| `docs/proposals/2026-11-30-ct-lang-aggregate-containers.md` | 1 | 实测版本改为 1.2.1；A 项撤销、B 项保留 | AP-13 |
| `docs/planning/ct12-upgrade-plan.md` | 0（含 1.2 口径） | 补版本口径；修正 JSON-3 复测结论 | AP-14 |
| `spec.py` | 1 | 不改（g8 夹具，非 ct 版本） | AP-15 |
| `ct.pkg` / `src/json.h.ct` / `README.md` / 三处 `applies-to` | 0 | 无需改（不引用 1.2.0） | AP-16 |

## 2. v1.2.0 预发布 → v1.2.1 行为差异

| 探针 | 1.2.0 预发布记录 | v1.2.1 实测 | 结论 |
| --- | --- | --- | --- |
| `test/j1_roundtrip.ct` strict | `src/json.h.ct:21` 的 `#include`，1 条错 | 同左 | 不变（JSON-15） |
| `test/j1_roundtrip.ct` + `--c-boundary=allow` | 10 条（`Str` 字段 / `.data` / `Str`→C） | 同左，逐条一致 | 不变 |
| `json.ct` golden | strict 1 条；allow 后 `json.ct:1547` | 同左 | 不变 |
| 聚合体进容器：`Vec<Node>.push(n)` | whole-struct assignment，rc=1 | rc=0 | **已修复** |
| 聚合体进容器：`Vec<Node>.push(make())` | whole-struct assignment，rc=1 | rc=0 | **已修复** |
| 聚合体进容器：`Map<String,Node>.put(k,n)` | whole-struct assignment，rc=1 | rc=0 | **已修复** |
| `Map<String,V>` 只在键位用 `String` | cc 报 `incomplete type 'struct String'`，rc=1 | 同左 | 不变（JSON-20） |
| `Map.at(0)` 按下标取条目 | `expected 'struct Str', got 'int'`，rc=1 | 同左 | 不变（提案 B 仍成立） |
| `ct/std 0.20.0` 的 arena strict | `Arena.h.ct:27` 的 `#include`，rc=1 | 同左 | 不变 |
| `ct/std 0.21.0` 的 arena strict | rc=0 | rc=0 | 历史记录 |
| `ct/std 0.22.1` 的 arena strict | — | rc=1（链接缺 vtable） | 历史 |
| `ct/std 0.23.0` 的 arena strict | — | rc=1（链接缺 vtable） | **仍不可用** |
| `char *` 实参传 `Str` 形参 | 记录为 warning + 运行 rc=0 | ctc 报 `type mismatch`，rc=1 | **行为收紧**（JSON-3 期望满足） |
| 字符串字面量传 `Str` 形参 | 未记录 | rc=0 | 仍允许 |

## 3. 逐条适配项

每条可独立判定：`通过` / `驳回` / `改写`。驳回时只回退该条对应文件改动。

### AP-01 `docs/status.md` 工具链版本

- 状态：已改
- 落点：`docs/status.md` 第 11、30 行
- 原：消费方式与“工具链现状（2026-11-29，`ct v1.2.0`）”
- 变更：改为 `ct v1.2.1`；日期改为 2026-12-02；注明原记录基于未发布的 1.2.0 预发布构建。
- 依据：`ct --version` → `ct v1.2.1`；`#include`、`Str` 字段、JSON-20 三项在 1.2.1 上复现。
- 验收：`grep -n 'v1.2.1' docs/status.md` 命中；不再把 1.2.0 当作当前版本。

### AP-02 影响报告：当前版本与复测口径

- 状态：已改
- 落点：`docs/review/ct-1.2-impact-2026-11-30.md` 标题、环境行、§二 `ct --version` 输出
- 变更：标题加“2026-12-02 按 v1.2.1 复核”；环境改为 `ct v1.2.1`；§二输出版本行改为 `ct v1.2.1`。
- 依据：§二 的 strict / allow / golden 输出在 1.2.1 上逐条一致（见 §2）。
- 验收：`grep -n 'ct v1.2.0' docs/review/ct-1.2-impact-2026-11-30.md` 只在历史说明/清单原文处命中。

### AP-03 影响报告：聚合体约束已失效

- 状态：已改
- 落点：`docs/review/ct-1.2-impact-2026-11-30.md` §四 #4、新增 §十一
- 变更：#4 拆成“1.2.0 预发布实测 / v1.2.1 已修复”；新增 §十一，逐项列出差异与原始输出。
- 依据：`Vec<Node>`、`push(make())`、`Map<String,Node>` 三个探针在 1.2.1 上 rc=0；`Map.at(0)` 仍失败。
- 影响：§一.2 与 §五 A/B/D 关于“节点不能进容器”的前提失效；§十一 明确以新结果为准，后续数据模型方案可重估。
- 验收：§十一 的 12 行差异表与 `/tmp/probe-1.2.1/` 原始输出可逐条对上。

### AP-04 影响报告：`ct/std` 依赖声明原文

- 状态：已改（加注，不篡改原文）
- 落点：`docs/review/ct-1.2-impact-2026-11-30.md` 第 114、190 行
- 原：`其 requires ct >= 1.2.0`
- 变更：保留清单原文，注明“1.2.0 未发布，等效下限按 `ct >= 1.2.1` 计”。
- 依据：`~/.ct/pkg/ct/std/0.21.0/ct.pkg` 原文确为 `requires = ct >= 1.2.0`，不能把外部清单写成 1.2.1。
- 验收：引用与实际 `ct.pkg` 一致，且读者能看出实际下限。

### AP-05 语言能力评估：环境与结论版本

- 状态：已改
- 落点：`docs/review/ct-1.2-language-assessment.md` 环境行、结论 1/2、§二标题、§三表头、§六 `ct --version`
- 变更：当前版本改为 `v1.2.1`；环境行保留“初测为 1.2.0 预发布”，并链到影响报告 §十一。
- 依据：本报告已被影响报告取代；两项关键能力（容器、字符串规则）在 1.2.1 上复核一致。
- 验收：文件内不再把 1.2.0 当作已发布版本；历史初测信息仍可追溯。

### AP-06 JSON-3：`char *` → `Str` 已改为硬错

- 状态：已改（状态仍 `open`，等 REV）
- 落点：`issues/JSON-3.md` front-matter 与新增“2026-12-02 `ct v1.2.1` 复核”段
- 原证据：`ct v1.2.0` 下 rc=0（仅 warning）
- 新证据：1.2.1 下 ctc 报 `type mismatch ... got 'char *'`，rc=1；字符串字面量仍 rc=0。
- 处置：不改 `status`；由 REV 按复核输出决定 `fix_verified`。
- 验收：issue 的期望行为（CT 自己当 error）已满足，且证据含命令、输出与退出码。

### AP-07 JSON-4：消费方仍断在 `#include`

- 状态：已改
- 落点：`issues/JSON-4.md` front-matter
- 变更：证据版本改为 1.2.1；补“用 `ct build test/j1_roundtrip.ct -I src` 复现同一 `#include`”的说明。
- 依据：1.2.1 下 j1 strict 仍在 `src/json.h.ct:21` 失败。
- 验收：证据与 JSON-15/20 的现状一致。

### AP-08 JSON-19：P0 仍在 JSON-20，但聚合体前提已变

- 状态：已改
- 落点：`issues/JSON-19.md` front-matter、P0 标题、版本输出、结论、§冲突与缺口 #3、关联
- 变更：全部改为 `ct v1.2.1`；补记 1.2.1 已允许含 `String` 的聚合体进 `Vec` / `Map`，arena 方案的该前提不再成立。
- 依据：`Vec<JsonNode>` 通过；`Map<String,JsonNode>` 仅键位用 `String` 仍被 JSON-20 挡住；绕行通过。
- 验收：P0 结论仍是“不过不开工”，但闸门只剩 JSON-20 与字符串规则。

### AP-09 JSON-20：键位漏发内建单元仍复现

- 状态：已改
- 落点：`issues/JSON-20.md` front-matter、最小复现后注记
- 变更：owner 改为“1.2.x builtin 单元发射”；证据改为 1.2.1；注明复跑结果一致。
- 依据：只有 `Map<String,int>` 时 cc 仍报 `incomplete type 'struct String'`；加一次 `String` 使用即 rc=0。
- 验收：`status` 保持 `open`；复核日期与 `block` 不变。

### AP-10 JSON-21：arena 边界结论不变

- 状态：已改
- 落点：`issues/JSON-21.md` front-matter、标题、最小复现版本行、期望行为
- 变更：证据改为 1.2.1；标题与期望行为用“1.2.x”表述。
- 依据：0.20.0 在 1.2.1 默认 strict 下仍失败；0.21.0 已无 `#include`，rc=0。
- 验收：`status` 保持 `open`；`block` 仍指向 0.21.0 已解阻、待 REV。

### AP-11 arena 边界提案：实测版本

- 状态：已改
- 落点：`docs/proposals/2026-11-29-std-arena-strict-boundary.md` 标题、§1、§2、§3、§4、§5
- 变更：`ct v1.2.0` → `ct v1.2.1`；§5 补“0.20.0 仍复现、0.21.0 已解阻”。
- 依据：同一探针在 1.2.1 上复跑；0.20.0 失败、0.21.0 通过。
- 验收：提案对 0.20.0 仍成立，对 0.21.0 明确不再需要修复。

### AP-12 g8 提案：实测环境

- 状态：已改
- 落点：`docs/proposals/2026-11-29-ai-engineering-g8-patch-only.md` §5
- 变更：`ct v1.2.0` → `ct v1.2.1`。
- 依据：夹具与判据与编译器版本无关，只更新实测环境。
- 验收：§2 的 `spec.py g8` 输出不受影响。

### AP-13 聚合体容器提案：A 项撤销、B 项保留

- 状态：已改
- 落点：`docs/proposals/2026-11-30-ct-lang-aggregate-containers.md` §1、§2、§5
- 变更：加“2026-12-02 复核”注记：A 项在 1.2.1 不再复现，正式撤销；B 项（`Map` 按下标）仍复现。§5 实测版本改为 1.2.1。
- 依据：三个 A 项探针 rc=0；`p_map_index.ct` 仍 rc=1。
- 验收：提案不再要求维护方修一个已修的能力；B 项仍可独立受理。

### AP-14 升级计划：版本口径与 JSON-3

- 状态：已改
- 落点：`docs/planning/ct12-upgrade-plan.md` 头部、W8
- 变更：头部明确“1.2”指 `ct v1.2.1`；W8 的 JSON-3 结论改为 1.2.1 下已报 `type mismatch`。
- 依据：同 AP-06。
- 验收：计划不再要求按 1.2.0 复测；后续 W2/W8 可直接在 1.2.1 上执行。

### AP-15 `spec.py` 的 `1.2.0`

- 状态：不改
- 落点：`spec.py` 第 877 行 `docs/version-log.txt` 夹具
- 理由：这是 g8 的版本日志夹具（`v1-PH-1 1.2.0`），与 ct 工具链版本无关；改动会改变夹具语义。
- 验收：`python3 spec.py g8` 行为不受影响。

### AP-16 包清单与 `applies-to`

- 状态：不改
- 落点：`ct.pkg`、`src/json.h.ct`、`README.md`、`docs/spec/ct-json-0.1.0.md`、`docs/snippets/README.md`
- 理由：它们声明的是本包版本 `0.6.1` 与 `ct >= 0.62.0`，没有 1.2.0 引用；把 `requires` 抬到 1.2.1 会与“当前代码仍不能在 1.2.x 构建”冲突。
- 验收：`g0`/`g4-version` 的版本落点校验不受影响。

## 4. 验证与门禁

| 验证 | 命令 | 结果 |
| --- | --- | --- |
| 版本 | `ct --version` | `ct v1.2.1`，rc=0 |
| j1 strict | `ct build test/j1_roundtrip.ct -I src` | 1 条 `#include` 错误，rc=1 |
| j1 allow | 同上加 `--c-boundary=allow` | 10 条错误，rc=1 |
| golden strict | `ct build json.ct` | 1 条 `#include`，rc=1 |
| golden allow | `ct build json.ct --c-boundary=allow` | `json.ct:1547`，rc=1 |
| JSON-19 | `p_vec_node` / `p_map_node_keyonly` / `p_map_node_workaround` | rc=0 / rc=1 / rc=0 |
| JSON-20 | `p_map_string_int` / `p_map_with_string_use` | rc=1 / rc=0 |
| JSON-21 | arena 0.20.0 / 0.21.0 / 0.22.1 / 0.23.0 | rc=1 / rc=0 / rc=1 / rc=1 |
| JSON-3 | `char *` → `Str` | rc=1（`type mismatch`） |
| 聚合体 | `p_vec_record` / `p_vec_return` / `p_map_record` | rc=0 / rc=0 / rc=0 |
| 门禁 | `python3 spec.py g0` | ok |
| 门禁 | `python3 spec.py g6` | ok（21 条 issue） |
| 门禁 | `python3 spec.py g9` | ok |
| 门禁 | `bash tools/check.sh g4` | 红：snippet 构建受 JSON-15 的 `#include` 阻塞 |
| 门禁 | `python3 spec.py g4` | 红：`g4-anchors` 374 条存量死链（W1.3e 未做） |
| 门禁 | `python3 spec.py g3` | 红：未声明构建测试命令；且代码仍受 JSON-15 阻塞 |

> `g4`/`g3` 的红是 1.2.1 适配前就存在的（见 `docs/status.md`），不是本次改动引入。

## 5. 待评审与后续

| 编号 | 事项 | 建议 | 需要谁 |
| --- | --- | --- | --- |
| D-1 | JSON-3 是否置 `fix_verified` / 关闭 | 按 AP-06 输出复核后关闭 | REV |
| D-2 | 聚合体修复后是否重估 JSON-19 的 arena 方案 | **已裁定**：D-007 采用值节点 + 原生容器，arena 路径作废 | REQ + ARCH |
| D-3 | `ct/std 0.23.0` 清单写 `requires ct >= 1.2.1` | 已抬高；若仍需兼容 1.2.0，由上游说明 | ct/std 维护方 |
| D-4 | `docs/planning/roadmap.md` 第 62 行仍写“在 1.2 默认边界下不可 import” | **已处理**：roadmap 已更新（2026-12-02） | REQ |
| D-5 | `g4-anchors` 385 条存量死链 | 按 W1.3e 单独清理，不混入本方案 | DEV |

## 6. 复跑边界

- 未重跑 JSON-4 的完整 `ct get` → `ct install` 消费流程；用 `ct build test/j1_roundtrip.ct -I src` 复现同一 `#include` 断点。
- 未重跑语言能力评估的 14 项探针；只复核与迁移方案直接相关的容器、字符串、arena 三类。
- 未跑 ASan/LSan、fuzz、20k 性能；这些不因版本引用变化而改变结论。
- 探针目录 `/tmp/probe-1.2.1/` 为一次性验证物，未入库。
