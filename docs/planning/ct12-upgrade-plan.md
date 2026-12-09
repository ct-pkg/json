# ct 1.2 升级工作计划（未开卡）

> 状态：**规范 2.0.0 已落库；计划已落库，phase 未开卡、未派工**。
> 版本口径：ct 1.2.0 未发布，正式发布的是 **v1.2.2**；下文“1.2”均指 `ct v1.2.2`（2026-12-02 复核；1.2.1 适配记录保留）。
> 依据：[AGENTS.md](../../AGENTS.md) 受控小节；细节见 [methodology/engineering.md](../../methodology/engineering.md)（E.6.6 / E.6.7 / E.9.10）与 [methodology/ai-engineering.md](../../methodology/ai-engineering.md)。
> 为什么还不是 phase 卡：本轮只做规范迁移，未获开卡指令；且草案卡（PN-12/PN-14）不能排期、派工。
> 本文件只登记工作、顺序与验收，不替代卡片；开卡由 REQ 在 W2 前按 2.0 规范定稿。

## 一、前置：W1 已完成（2026-11-29）

| 项 | 结果 | 证据 |
| --- | --- | --- |
| 规范 2.0.0 落库 | `methodology/engineering.md` + `methodology/ai-engineering.md` + `spec.py` 已就位 | `python3 spec.py verify` 退出码 0 |
| 受控小节 | `AGENTS.md` 由 `spec.py stamp` 写入 11 项；旧 1.17 生成块与全文副本已移除 | `python3 spec.py g0` / `g9` 退出码 0 |
| 版本落点 | 改为合规 tag `v0.6.1`；`g0` 机械校验通过 | `bash tools/check.sh g0` |
| phase 号段 | 仍为 `PH-<n>`（W0：无 `phase-id-ledger.md`，按 PN-8 解析） | 未建账本，未改名 |

## 二、工作包

每个工作包落地时必须再切成“一个交付物 + 一条验收命令 + 一次提交 + 可单独回滚”的任务（6.6 T-1…T-7）。

### W1 规范基线迁移（REQ 主笔，DEV 提交）

| 子项 | 交付物 | verify | effort | 依赖 |
| --- | --- | --- | --- | --- |
| W1.1 | 引入 2.0.0 三件产物并 stamp 受控小节 | `verify`、`g0`、`g9` 均为 0 | 已完成 |
| W1.2 | （延后）phase 号段迁移：建 `phase-id-ledger.md`，`PH-1…6` → `v0-PH-1…6` | `git tag -l` 前后逐字相同；g1/g4/g8 全绿 | M | 用户指令；W0 下可不做 |
| W1.3a | `spec.py` 移到根、`tools/check.sh` 改调用、受控小节 `spec.py 路径` 同步 | `python3 spec.py g7` 为 0 | 已完成 |
| W1.3b | `issues/*.md` 切 2.0 台账：front-matter（JSON-3/4 补齐）+ `## 台账字段`（编号/状态/写者角色/落点）；状态词表改八词 | `python3 spec.py g6` 与 legacy `g6` 同为 0 | 已完成 |
| W1.3c | `docs/acceptance-map.md` 补 `编号/验收方式/失败判定`；`docs/evidence/red-proofs.md` 补 `命令/期望结果` | `python3 spec.py g2` / `g5` 为 0 | 已完成 |
| W1.3d | 补 `docs/version.txt`、`version-prev.txt`、`version-log.txt` | `python3 spec.py g8` 无 skip | **blocked**：`g8-version` 把 `0.6.0 → 0.6.1`（PATCH-only）当成 MINOR 跳变并报“PATCH 必须归零”；建文件即红，暂保持 skip，等上游修或下一次 MINOR 收口；已提案 `docs/proposals/2026-11-29-ai-engineering-g8-patch-only.md` |
| W1.3e | `g4-anchors` 清 dead link（约 385 条，README/acceptance-map/decisions 优先） | `python3 spec.py g4-anchors` 为 0 | 待做 |
| W1.3f | `AGENTS.md` 补 `构建测试命令`；等 `JSON-15`/`JSON-20` 后 `g3` 才能真绿 | `python3 spec.py g3` 为 0 | blocked |
| W1.3g | legacy g1–g8 全部切 `spec.py`，删旧判定，避免双轨 | `spec.py g0…g9` 全 0；`tools/check.sh all` 与之一致 | 待做 |

> W1 只改文档、目录名与账本；不改代码、不改 tag、不改历史提交（PN-5）。

### W2 值节点迁移（DEV；D-007 已裁）

| 子项 | 交付物 | verify | effort | 依赖 |
| --- | --- | --- | --- | --- |
| W2.1 | `JsonNode` 改值结构体：`String s` / `String lit` / `Vec<JsonNode> arr` / `Map<String,JsonNode> obj` / 数值字段，`use Drop`；删除 union 与 `refs` | `ct build test/j1_roundtrip.ct -I src` 不再报 `Str` 字段/`.data` | M | D-007 |
| W2.2 | 删除 `JsonObj` / `JsonArr` 的 `len/cap/keys/vals/index` 与两个 `impl Drop`；对象/数组改用 `Map<String,JsonNode>` / `Vec<JsonNode>` | `j1` / `j3` 全绿；last-wins 与保首位不变 | M | W2.1 |
| W2.3 | `JsonRef` 改借用句柄；树根由 `JsonTree` 拥有；删除 `json_retain` / `json_release` / `json_free`；解码/编码/访问器/`json_set` 全量改写 | `j1` / `j3` / `j4` / `j5` 全绿；无 `retain/release` 符号 | M | W2.2 |
| W2.4 | STD 复用：整数文本 `std::num::Num`；double 文本 `std::math::Real`；整数/浮点解析 `CharStr.parse_long_long` / `parse_real`；UTF-8 校验/编码 `std::utf8::Utf8Ops`；新测试 `std::test::Test` | `1e999` 仍报 RANGE；`0.1+0.2` 往返 equal；无手写 UTF-8/转换器 | S/M | W2.1 |

> 上游阻断：JSON-22（导出 `.h.ct` 的泛型值字段发射顺序）使 W2.1/W2.2 在 `ct v1.2.2` 下不可达；
> 提案见 `docs/proposals/2026-12-02-ct-lang-exported-generic-field-order.md`。等上游修复后开工，不用指针/`char *` 绕行。
> 不建 shim、不用 arena、不用下标池、不用旁路键表。JSON-20 仍 open；若 `Map<String,JsonNode>` 出现
> 键位-only 编译失败，按 `blocked-by: JSON-20` 停在红证，不用“同单元再用一次 String”绕行。
> `json.ct` / `json.expected.out` 退役，不移植；`g3` 改为 j1 + j3/j4/j5 + perf。

### W3 数据模型决策（已完成）

| 子项 | 交付物 | verify | effort | 依赖 |
| --- | --- | --- | --- | --- |
| W3.1 | [D-007](../decisions/D-007.md)：值节点模型、golden 退役、无 shim/arena/workaround | 十字段齐全；`judge` / `date` 非空 | 已完成 | 用户 2026-12-02 |
| W3.2 | 需求改条：`R-D-01` / `R-D-03` / `R-D-06` / `R-B-06`、`docs/spec/ct-json-0.1.0.md` §二、`docs/acceptance-map.md` | `g1`、`g2` 绿 | M | W3.1 |
| W3.3 | 公开面迁移：`JsonRef` 借用句柄；删除 `retain/release/free`、`JsonObj/JsonArr`；41 个符号逐条有去向 | `docs/api-surface.txt` 与 `export-surface` 一致 | S | W3.1 |

### W4 需求批次：解码边界（R-A-10、R-A-11）

| 子项 | 交付物 | verify | effort | 依赖 |
| --- | --- | --- | --- | --- |
| W4.1 | 深度硬上限（超过硬上限按上限生效；10^6 层不崩） | 新增用例 + `g5` 红证 | M | W2 |
| W4.2 | 大容器查找（20k 元素 < 10 ms；不重扫） | 固定基准机计时 + 用例 | M | W2 |

### W5 需求批次：编码边界（R-B-04/05/06/07）

| 子项 | 交付物 | verify | effort | 依赖 |
| --- | --- | --- | --- | --- |
| W5.1 | NUL 往返（`string_len` / `key_len`） | `"a\u0000b"` 往返逐字节相等 | M | W2 |
| W5.2 | 输出截断可判定（新码 `JSON_EMIT_TRUNCATED`） | cap 不足返回 -1；负例必红 | M | W2 |
| W5.3 | 原生容器编码（`Map` / `Vec` 树直接 encode） | 与手写追写器输出逐字节相同 | M | W2.3 |
| W5.4 | “能出就能读”自证（decode→encode→decode） | 全 A 组正例二次相等 | S | W5.1–W5.3 |

### W6 需求批次：模型与写入（R-D-02/08/09）

| 子项 | 交付物 | verify | effort | 依赖 |
| --- | --- | --- | --- | --- |
| W6.1 | 异构值判别契约（tag 覆盖 6 类） | 用例 + 文档 | S | W3.2 |
| W6.2 | 重复键：last-wins + 保留首次位置 | 用例（含 `Map` 原位替换） | S | W2.3 |
| W6.3 | 路径写入 `json_set(root, path, value)` | 用例：缺中间自动建、空段报 RANGE | M | W6.1 |

### W7 交付与文档（R-E-01/02/04/05/06 + A3/A4）

| 子项 | 交付物 | verify | effort | 依赖 |
| --- | --- | --- | --- | --- |
| W7.1 | `ct get` 后 `import json;` 可编译（R-E-01） | 消费方 `ct build` rc=0 | M | W2、JSON-15 |
| W7.2 | 公开面冻结与比对（R-E-02） | `docs/api-surface.txt` 与导出逐符号相等 | S | W2.3、W3.3 |
| W7.3 | 文档时效：`docs/status.md`、`docs/planning/roadmap.md`、README 的版本/消费方式；`CT_CORE_DIR` 替换 `CT_STD_DIR` | `g4` 绿（构建可用后） | S | W2 |
| W7.4 | 测试自证收口（R-E-05）与 README 一致性（R-E-06） | `g5` + 逐条对照表 | M | W4–W6 |

### W8 复测与证据（与各包并行）

- `JSON-3`：`ct v1.2.1` 下 `char *` → `Str` 形参已在 ctc 阶段报 `type mismatch`（rc=1），期望行为满足，交 REV 复核后关闭。
- `JSON-5` / `JSON-6` / `JSON-16`：在 1.2.1 上逐条复测，改状态或补新证据。
- golden 退役，不再复跑 `json.ct`；以 j1 + j3/j4/j5 + perf 为新基线；20k 性能；ASan/LSan；fuzz 缺口登记。
- `JSON-19` 的 arena 路径由 D-007 作废（值节点不需要 arena）；`JSON-21` 不再影响本包。

## 三、批次顺序（无日期，只有先后）

| 批次 | 包含 | 出口 |
| --- | --- | --- |
| 0 | W1.1 | 1.17 落库提交 |
| 1 | W1.2 | `g0` / `g9` 绿，账本建成 |
| 2 | W3.1 → W3.2 → W3.3 | D 记录 + 需求改条 |
| 3 | W2.1 → W2.2 | `ct build` 越过字符串规则 |
| 4 | W2.3 → W2.4 | `g3` 绿 + golden 不变 |
| 5 | W4 / W6 | R-A-10/11、R-D-02/08/09 验收 |
| 6 | W5 | R-B-04…07 验收 |
| 7 | W7 | 可 import + 文档/测试收口 |
| 8 | W8 | 复测证据齐 |

## 四、交给 DEV 的开工前检查

1. 先看 `docs/status.md` 与 `bash tools/check.sh g0`，确认 W1 已收口；W1 未完成不得开卡、不得派工。
2. 每个工作包按 §6.6 T-7 先红后绿；纯文档/纯配置项在任务行写 `no-test:` 并由评审签字。
3. 语言侧依赖只登记 `blocked-by:` 与 issue，不在本包绕过：`JSON-15`、`JSON-20`、`JSON-21`、`JSON-16`、`JSON-5`、`JSON-6`。
4. 若规范 2.0.0 的落库方式与 1.17 不同，以来源仓 `AGENTS.md` 的 `spec.py` 命令为准，不自行改判定逻辑。
