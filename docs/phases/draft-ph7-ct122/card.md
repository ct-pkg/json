# draft-ph7-ct122 卡：CT v1.2.2 值节点树迁移

- 编号：draft-ph7-ct122
- phase-id: draft-ph7-ct122
- phase 目录：`docs/phases/draft-ph7-ct122/`
- 规范版本：2.0.0
- 状态：draft
- status: draft
- criteria-sha256：820cdc56c5b784aba24b7c0575018a4d3218c9f5ce499b86b4456b01a1fce2e7
- tasks-sha256：feb4ced044d9f2370d591bb1c792a902217ae7cbe253c3c1d611135b96322b6e

## 0. 编号与元信息

| 项 | 值 |
| --- | --- |
| 编号 | draft-ph7-ct122（与目录 `docs/phases/draft-ph7-ct122/` 一致；候选正式号 v0-PH-7） |
| 对应 roadmap | [roadmap](../../planning/roadmap.md) 的 v0-PH-7（CT v1.2.2 迁移） |
| 需求 / issue | R-D-01、R-D-03、R-D-06、R-B-06；JSON-15、JSON-19、JSON-20 |
| 版本 | 收口时 `ct.pkg#version` 为 `0.7.0`（MINOR=7，PATCH 由 fix 数决定） |
| 依据 | [D-007](../../decisions/D-007.md)：只用 `ct v1.2.2` 原生特性、必须复用 STD；值节点模型；golden 退役 |
| 不为 | 不保留旧指针/引用计数/`JsonObj`/`JsonArr`/`JsonOut`；不建 shim；不用 arena；不做 `g4-anchors` 死链 |

**本卡为草案，未派工。** D-007 已裁定数据模型与 golden；定稿由 REQ 签字后转正式。

## 1. 目标

用 `ct v1.2.2` 原生的 `Vec` / `Map` / `String` 值语义重建 JSON 树，删除指针 + 引用计数 + C 边界
旧写法；`test/j1_roundtrip.ct`、`j3/j4/j5` 恢复全绿，`g3` 换掉 `json.ct` 旧 golden。

## 2. 范围

### 2.1 做什么

- `JsonNode` 改为带 tag 的值结构体：`String s` / `String lit` / `Vec<JsonNode> arr` /
  `Map<String, JsonNode> obj` / 数值字段，`use Drop` 级联释放。
- 删除 `union JsonValue` 与 `JsonNode.refs`；删除 `JsonObj` / `JsonArr` 的
  `len/cap/keys/vals/index` 与两个 `impl Drop`。
- `JsonRef` 改为借用句柄（指向树内 `JsonNode`）；树根由 `JsonTree` 拥有；
  删除 `json_retain` / `json_release` / `json_free`，不保留兼容包装。
- 解码、编码、访问器、`json_set` 全部按值节点改写；对象顺序与 last-wins 交给
  `Map<String, JsonNode>`。
- STD 复用：整数文本 `std::num::Num`；double 文本 `std::math::Real`；整数/浮点解析用内建
  `CharStr.parse_long_long` / `CharStr.parse_real`；UTF-8 校验/编码 `std::utf8::Utf8Ops`；
  字符串长度/切片用内建 `CharStr`；新测试用 `std::test::Test`。
- `json.ct` / `json.expected.out` 退役到 `attic/legacy-json-0.1.0/`；`g3` 改为
  j1 + j3/j4/j5 + `perf_20k`。

### 2.2 不做什么

- 不建 `src/json.shim.h`，不保留 `#include`、`malloc/free`、`realloc` 或任何 C 分配器。
- 不引入 `std::arena`；不用下标句柄；不用旁路键表（第二份键存储属 workaround）。
- 不移植 `json.ct`；不保留旧 `JsonOut` / 只读视图 / 旧 `Str` 字段写法。
- 不自造 STD 已有能力：不手写 UTF-8 状态机、整数/浮点文本化、浮点解析或字符串工具。
- 不修 JSON-20 的键位漏发；不清理 `g4-anchors` 的 374 条死链（D-5 单独立项）。

## 3. 交付物清单

| 路径 | 内容 |
| --- | --- |
| `src/json.h.ct` | 值节点、内置容器、借用句柄、访问器与编码 |
| `tools/check.sh` | `g3` 改为 j1 + j3/j4/j5 + perf |
| `json.ct`、`json.expected.out` | 移入 `attic/legacy-json-0.1.0/` |
| `docs/api-surface.txt`、`docs/acceptance-map.md`、`README.md` | 公开面与判据同步 |

## 4. 任务清单

| ID | 交付物 | 提交 | 回滚 | verify | effort | 覆盖 |
| --- | --- | --- | --- | --- | --- | --- |
| T1 | `tools/check.sh`、`json.ct`、`json.expected.out` | `test(gate): PH7-T1 退役 golden` | `git revert` 后 g3 恢复旧 golden 半场 | `bash tools/check.sh g3` | M | E-P7-3 |
| T2 | `src/json.h.ct` | `test(node): PH7-T2 红证` + `refactor(json): PH7-T2 值节点` | `git revert` 后 `Str` 字段/union 回来 | `ct build test/j1_roundtrip.ct -I src -o /tmp/j1` | M | E-P7-1 |
| T3 | `src/json.h.ct` | `test(container): PH7-T3 红证` + `refactor(json): PH7-T3 Map/Vec` | `git revert` 后手写容器恢复 | `ct build test/j1_roundtrip.ct -I src -o /tmp/j1 && /tmp/j1` | M | E-P7-2 |
| T4 | `src/json.h.ct` | `test(handle): PH7-T4 红证` + `refactor(json): PH7-T4 借用句柄` | `git revert` 后 `retain/release` 回来 | `ct build test/j3_json_set.ct -I src -o /tmp/j3 && /tmp/j3` | M | E-P7-4 |
| T5 | `docs/api-surface.txt`、`docs/acceptance-map.md`、`README.md` | `docs: PH7-T5 同步公开面` | `git revert` 后文档与实现再次漂移 | `bash tools/export-surface.sh` | S | E-P7-5 |
| T6 | `src/json.h.ct` | `refactor(std): PH7-T6 复用 STD` | `git revert` 后手写转换器回来 | `grep -q 'std::num::Num' src/json.h.ct && grep -q 'std::math::Real' src/json.h.ct && grep -q 'std::utf8::Utf8Ops' src/json.h.ct && grep -q 'parse_long_long' src/json.h.ct && ! grep -q 'j1_utf8_valid' src/json.h.ct && ! grep -q 'j1_lit_to_int' src/json.h.ct && ! grep -q 'snprintf' src/json.h.ct && ! grep -q 'strtod' src/json.h.ct` | S | E-P7-8 |

## 5. 退出判据（冻结）

| 编号 | 判据 | 核对方式 |
| --- | --- | --- |
| E-P7-1 | j1 在 strict 下构建、零 warning、全部断言通过 | `ct build test/j1_roundtrip.ct -I src -o /tmp/j1 && /tmp/j1`，期望 rc=0 且输出 `all checks passed` |
| E-P7-2 | j3 / j4 / j5 / perf_20k 构建并运行通过 | 四条 `ct build ... && /tmp/...`，期望均 rc=0 |
| E-P7-3 | `g3` 在新基线下绿，且不再构建 `json.ct` | `bash tools/check.sh g3` rc=0；`grep -L 'json.ct' tools/check.sh` 命中 |
| E-P7-4 | 源码不再含旧特性或 C 边界 | `! grep -q '#include' src/json.h.ct && ! grep -q 'malloc(' src/json.h.ct && ! grep -q 'realloc(' src/json.h.ct && ! grep -q '.data' src/json.h.ct && ! grep -q 'json_retain' src/json.h.ct && ! grep -q 'json_release' src/json.h.ct && test ! -e src/json.shim.h`，期望 rc=0 |
| E-P7-5 | 公开面与文档一致 | `bash tools/export-surface.sh` rc=0；`python3 spec.py g2` rc=0 |
| E-P7-6 | 规范门禁保持绿 | `python3 spec.py g0 && python3 spec.py g9`，期望均 rc=0 |
| E-P7-7 | 任务清单每项可独立验收（6.6 T-6） | 逐项贴 T1–T6 的 `verify` 原始输出 |
| E-P7-8 | STD 已有能力全部复用，无自造转换器 | `grep -q 'std::num::Num' src/json.h.ct && grep -q 'std::math::Real' src/json.h.ct && grep -q 'std::utf8::Utf8Ops' src/json.h.ct && grep -q 'parse_long_long' src/json.h.ct && ! grep -q 'j1_utf8_valid' src/json.h.ct && ! grep -q 'j1_lit_to_int' src/json.h.ct && ! grep -q 'snprintf' src/json.h.ct && ! grep -q 'strtod' src/json.h.ct`，期望 rc=0 |

## 6. 红证方式

- 基线：`baseline: <定稿时的 HEAD sha>`；`git merge-base --is-ancestor <baseline> HEAD` 必须为真。
- 复跑：`git archive <baseline> | tar -x -C /tmp/ph7-<task>`，按各任务 `verify` 执行，保留原始输出。
- T2/T3/T4 先提交同 task-id 的 `test(...) 红`，再提交实现；T1/T5 为文档/配置，写 `no-test:` 与理由。
- 签字：VERIFY 记录执行者与会话名；REV 独立复核后写 `fix_verified`。

## 7. 依赖

- 已裁：D-007（值节点、golden 退役、无 shim/arena/workaround）。
- 已具备：`ct v1.2.1`；`Vec<Node>` / `Map<String,Node>` / `String` 字段 / `use Drop` 探针 rc=0。
- 上游：JSON-20 仍 open；本卡不依赖“键位-only”单元，若出现 `Map<String,JsonNode>` 编译失败，
  按 `blocked-by: JSON-20` 停在红证，不用绕行。
- 1.2.2 复核：1.2.1 的迁移前提不变；`std 0.21.0` 的 arena 在 1.2.2 下链接失败，但本卡不采用。
- STD 路线核对：`std/0.21.0` 的 backlog 仍写 `parse_*` 未实现，但 1.2.1 core `CharStr` 已有
  `parse_long_long` / `parse_real`，按 core 使用；`std::string` 不新建、`arena` 已关闭，不等待。

## 8. 已知风险

- 值节点复制带 `String` 与容器句柄，复制成本高于指针；以 j1/perf 基线观察。
- `Map` 是线性查找；`json_obj_key_at` 以 `foreach` 计数（O(n)），需在 API 文档写明。
- 公开面删除 `retain/release/free` 与 `JsonObj/JsonArr`，会影响 41 个符号的清单与验收映射。
- `use Drop` 的级联释放需在 ASan/LSan 可用环境复核；本平台 LSan 缺口另记。
- `std::utf8` 的 `char *` 入口没有长度参数；含内嵌 NUL 时以 `String.len` 为界逐码点 `decode`，不自写状态机。

## 9. 收口动作

1. 逐条核对 E-P7-1…E-P7-7，贴命令与原始输出。
2. 核对版本四项：`0.7.0`、`version-minor=7`、PATCH 与本 phase fix 数、CHANGELOG 与 tag。
3. 每个 issue 只有一个去向：本 phase 修 / 未来 phase / 拒绝并写理由。
4. 打 annotated tag `v0.7.0` 并推送；分支推送仍须用户指令。
5. 写 `reviews/closeout-v0-PH-7.md`；更新 `docs/session-map.md`。
