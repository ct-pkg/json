# v0-PH-7 卡：CT v1.2.2 值节点树迁移

- 编号：v0-PH-7
- phase-id: v0-PH-7
- phase 目录：`docs/phases/v0-PH-7/`
- version-minor：7
- 规范版本：2.0.0
- 状态：closed
- status: closed
- criteria-sha256：c145e076f8e5431ab6cb8f6a50f23a1447d3f7b9e45b93bf8c3823a442a52440
- tasks-sha256：fa2ba3daf56feaf7ac6feabef4f90397e6f823f7b592fe7f18c0657691356897

## 0. 编号与元信息

| 项 | 值 |
| --- | --- |
| 编号 | v0-PH-7（与目录 `docs/phases/v0-PH-7/` 一致） |
| 对应 roadmap | [roadmap](../../planning/roadmap.md) 的 v0-PH-7（CT v1.2.2 迁移） |
| 需求 / issue | R-D-01、R-D-03、R-D-06、R-B-06；JSON-15、JSON-19、JSON-20 |
| 版本 | 收口时 `ct.pkg#version` 为 `0.7.0`（MINOR=7，PATCH 由 fix 数决定） |
| 依据 | [D-007](../../decisions/D-007.md)：只用 `ct v1.2.2` 原生特性、必须复用 STD；值节点模型；golden 退役 |
| 不为 | 不保留旧指针/引用计数/`JsonObj`/`JsonArr`/`JsonOut`；不建 shim；不用 arena；不做 `g4-anchors` 死链 |

**本卡已由 REQ 定稿，待 EDITOR 派工。** D-007 已裁定数据模型与 golden；实现按 §4 任务顺序执行。

## 1. 目标

用 `ct v1.2.2` 原生的 `Vec` / `Map` / `String` 值语义重建 JSON 树，删除指针 + 引用计数 + C 边界
旧写法；`test/j1_roundtrip.ct`、`j3/j4/j5` 恢复全绿，`g3` 换掉 `json.ct` 旧 golden。

## 2. 范围

本 phase 只做值节点迁移与 golden 退役；不做 arena、旧 API 兼容、死链清理。

### 2.1 做什么

- `JsonNode` 改为 `pub enum` ADT：`JNull` / `JBool` / `JNum` / `JStr` / `JArr` / `JObj`；
  数组/对象分别持有 `Vec<JsonNode>` / `Map<String, JsonNode>`；`JsonTree` 为持有根 `JsonNode`
  的 `use Drop` 值结构体。现有代码按 ADT/match 重写，不保留结构体兼容层（D-008）。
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

| 任务 | 交付物 | 提交 | 回滚 | verify | effort | 覆盖 | 判据复核 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| T1 | `tools/check.sh`、`json.ct`、`json.expected.out` | `test(gate): PH7-T1 退役 golden` | `git revert` 后 g3 恢复旧 golden 半场 | `bash tools/check.sh g3 && grep -L 'json.ct' tools/check.sh` | M | E-P7-3 | `bash tools/check.sh g3 && grep -L 'json.ct' tools/check.sh` |
| T2 | `src/json.h.ct` | `test(node): PH7-T2 红证` + `refactor(json): PH7-T2 值节点` | `git revert` 后 `Str` 字段/union 回来 | `ct build test/j1_roundtrip.ct -I src -o /tmp/j1 && /tmp/j1` | M | E-P7-1 | `ct build test/j1_roundtrip.ct -I src -o /tmp/j1 && /tmp/j1` |
| T3 | `src/json.h.ct` | `test(container): PH7-T3 红证` + `refactor(json): PH7-T3 Map/Vec` | `git revert` 后手写容器恢复 | `ct build test/j3_json_set.ct -I src -o /tmp/j3 && /tmp/j3 && ct build test/j4_decode.ct -I src -o /tmp/j4 && /tmp/j4 && ct build test/j5_errors.ct -I src -o /tmp/j5 && /tmp/j5 && ct build test/perf_20k.ct -I src -o /tmp/perf && /tmp/perf` | M | E-P7-2 | `ct build test/j3_json_set.ct -I src -o /tmp/j3 && /tmp/j3 && ct build test/j4_decode.ct -I src -o /tmp/j4 && /tmp/j4 && ct build test/j5_errors.ct -I src -o /tmp/j5 && /tmp/j5 && ct build test/perf_20k.ct -I src -o /tmp/perf && /tmp/perf` |
| T4 | `src/json.h.ct` | `test(handle): PH7-T4 红证` + `refactor(json): PH7-T4 借用句柄` | `git revert` 后 `retain/release` 回来 | `! grep -q '#include' src/json.h.ct && ! grep -q 'malloc(' src/json.h.ct && ! grep -q 'realloc(' src/json.h.ct && ! grep -q '.data' src/json.h.ct && ! grep -q 'json_retain' src/json.h.ct && ! grep -q 'json_release' src/json.h.ct && test ! -e src/json.shim.h` | M | E-P7-4 | `! grep -q '#include' src/json.h.ct && ! grep -q 'malloc(' src/json.h.ct && ! grep -q 'realloc(' src/json.h.ct && ! grep -q '.data' src/json.h.ct && ! grep -q 'json_retain' src/json.h.ct && ! grep -q 'json_release' src/json.h.ct && test ! -e src/json.shim.h` |
| T5a | `docs/api-surface.txt`、`docs/acceptance-map.md` | `docs: PH7-T5a 同步导出面与验收映射` | `git revert` 后公开面与 ACC 映射回到旧符号 | `bash tools/export-surface.sh && python3 spec.py g2` | S | E-P7-5 | `bash tools/export-surface.sh && python3 spec.py g2` |
| T5b | `README.md` | `docs: PH7-T5b README 同步树 API` | `git revert` 后 README 回到旧 API 与旧符号 | `bash tools/check-doc-size.sh && grep -qxF '## API 索引' README.md && ! grep -q 'json_retain' README.md && ! grep -q 'json_release' README.md && ! grep -q 'json_free' README.md && ! grep -q 'JsonObj' README.md && ! grep -q 'JsonArr' README.md && ! grep -q 'JsonOut' README.md && bash tools/export-surface.sh && python3 spec.py g2` | S | E-P7-5 | `bash tools/check-doc-size.sh && grep -qxF '## API 索引' README.md && ! grep -q 'json_retain' README.md && ! grep -q 'json_release' README.md && ! grep -q 'json_free' README.md && ! grep -q 'JsonObj' README.md && ! grep -q 'JsonArr' README.md && ! grep -q 'JsonOut' README.md && bash tools/export-surface.sh && python3 spec.py g2` |
| T6 | `src/json.h.ct` | `test(std): PH7-T6 红证` + `refactor(std): PH7-T6 复用 STD` | `git revert` 后手写转换器回来 | `ct build test/j1_roundtrip.ct -I src -o /tmp/j1 && /tmp/j1 && grep -q 'std::num::Num' src/json.h.ct && grep -q 'std::math::Real' src/json.h.ct && grep -q 'std::utf8::Utf8Ops' src/json.h.ct && grep -q 'parse_long_long' src/json.h.ct && ! grep -q 'j1_utf8_valid' src/json.h.ct && ! grep -q 'j1_lit_to_int' src/json.h.ct && ! grep -q 'snprintf' src/json.h.ct && ! grep -q 'strtod' src/json.h.ct` | S | E-P7-8 | `grep -q 'std::num::Num' src/json.h.ct && grep -q 'std::math::Real' src/json.h.ct && grep -q 'std::utf8::Utf8Ops' src/json.h.ct && grep -q 'parse_long_long' src/json.h.ct && ! grep -q 'j1_utf8_valid' src/json.h.ct && ! grep -q 'j1_lit_to_int' src/json.h.ct && ! grep -q 'snprintf' src/json.h.ct && ! grep -q 'strtod' src/json.h.ct` |

## 5. 退出判据（冻结）

| 编号 | 判据 | 核对方式 |
| --- | --- | --- |
| E-P7-1 | j1 在 strict 下构建、零 warning、全部断言通过 | `ct build test/j1_roundtrip.ct -I src -o /tmp/j1 && /tmp/j1`，期望 rc=0 且输出 `all checks passed` |
| E-P7-2 | j3 / j4 / j5 / perf_20k 构建并运行通过 | 四条 `ct build ... && /tmp/...`，期望均 rc=0 |
| E-P7-3 | `g3` 在新基线下绿，且不再构建 `json.ct` | `bash tools/check.sh g3` rc=0；`grep -L 'json.ct' tools/check.sh` 命中 |
| E-P7-4 | 源码不再含旧特性或 C 边界 | `! grep -q '#include' src/json.h.ct && ! grep -q 'malloc(' src/json.h.ct && ! grep -q 'realloc(' src/json.h.ct && ! grep -q '.data' src/json.h.ct && ! grep -q 'json_retain' src/json.h.ct && ! grep -q 'json_release' src/json.h.ct && test ! -e src/json.shim.h`，期望 rc=0 |
| E-P7-5 | 公开面与文档一致 | `bash tools/export-surface.sh` rc=0；`python3 spec.py g2` rc=0 |
| E-P7-6 | 规范门禁保持绿 | `python3 spec.py g0 && python3 spec.py g9`，期望均 rc=0 |
| E-P7-7 | 任务清单每项可独立验收（6.6 T-6） | 逐项贴 T1–T4、T5a、T5b、T6 的 `verify` 原始输出 |
| E-P7-8 | STD 已有能力全部复用，无自造转换器 | `grep -q 'std::num::Num' src/json.h.ct && grep -q 'std::math::Real' src/json.h.ct && grep -q 'std::utf8::Utf8Ops' src/json.h.ct && grep -q 'parse_long_long' src/json.h.ct && ! grep -q 'j1_utf8_valid' src/json.h.ct && ! grep -q 'j1_lit_to_int' src/json.h.ct && ! grep -q 'snprintf' src/json.h.ct && ! grep -q 'strtod' src/json.h.ct`，期望 rc=0 |

## 6. 红证方式

- 基线：`baseline: <定稿时的 HEAD sha>`；`git merge-base --is-ancestor <baseline> HEAD` 必须为真。
- 复跑：`git archive <baseline> | tar -x -C /tmp/ph7-<task>`，按 §4「判据复核」列执行，保留原始输出。
- §4「判据复核」列是 E-P7-x 的原始命令；`verify` 仅作开发自测，收口按「判据复核」逐条跑并贴原始输出。
- 执行顺序：T1 → T2 → T3 → T4 → T6 → T5a → T5b；T6 在 T4 后，T5a/T5b 在 T6 后。表格按 ID 排列，不表示执行顺序。
- T2/T3/T4 先提交同 task-id 的 `test(...) 红`，再提交实现；T1/T5a/T5b 为文档/配置，写 `no-test:` 与理由。
- T6 先提交 `test(std): PH7-T6 红证`：在 `test/j1_roundtrip.ct` 补四组边界用例——int64 极值（`LLONG_MIN`/`LLONG_MAX`）、double 最短往返、`\uXXXX` 代理对、内嵌 NUL——在旧手写转换器上取真红；`refactor(std)` 后转绿。若旧实现实测无法构造任一真红，T6 改登记 `no-test:` 并逐组写明“为什么不红”，不得用“已切 STD”代替红证。
- T5 拆为 T5a（`docs/api-surface.txt` + `docs/acceptance-map.md`，验 `export-surface.sh` 与 `spec.py g2`）与 T5b（`README.md`），两笔各自独立验收；纯文档，均按 `no-test:` 登记。
- 签字：VERIFY 记录执行者与会话名；REV 独立复核后写 `fix_verified`。

## 7. 依赖

- 已裁：D-007（值节点、golden 退役、无 shim/arena/workaround）；D-008（`JsonNode` 用 ADT、`JsonTree` 持根值）。
- 已具备：`ct v1.5.0` + `ct/std 0.28.0`；`Vec<Node>` / `Map<String,Node>` / ADT / `use Drop` 跨单元探针 rc=0。
- 已解除：**JSON-22**（1.4.1/1.5.0 下导出泛型字段可构建；P-4 b1/b9 复跑 rc=0）。T2 不再按
  `blocked-by: JSON-22` 停红；节点模型按 D-008 用 `pub enum`，避免 D-037 对导出递归泛型字段的拒绝。
- 上游：JSON-20 仍 open；本卡不依赖“键位-only”单元，若出现 `Map<String,JsonNode>` 编译失败，
  按 `blocked-by: JSON-20` 停在红证，不用绕行。
- **Map 预检（2026-12-02，`ct v1.2.2`）**：最小片段 `/tmp/ph7-map-probe/probe.ct` 覆盖
  `Vec<Node>.push`、`Map<String,Node>.put` 与 `foreach` 遍历（`item` / `item.value`）；
  `ct build` rc=0、运行 rc=0，`Map<String,JsonNode>` 不触发 `blocked-by: JSON-20`。
  原始输出：

  ```console
  $ ct --version
  ct v1.2.2
  $ ct build probe.ct -o probe
  'cc' -std=c99 -I '.ctbuild' '.ctbuild/Vec.c' '.ctbuild/Str.c' '.ctbuild/String.c' '.ctbuild/probe.c' '-o' 'probe'
  build rc=0
  $ ./probe
  run rc=0
  ```
- 1.5.0 复核：1.2.2 的迁移前提不变；`std 0.28.0` 在 1.5.0 下可构建；arena 仍不采用。
- STD 路线核对：`std/0.28.0` 的 backlog 仍写 `parse_*` 未实现，但 1.5.0 core `CharStr` 已有
  `parse_long_long` / `parse_real`，按 core 使用；`std::string` 不新建、`arena` 已关闭，不等待。

## 8. 已知风险

- 值节点复制带 `String` 与容器句柄，复制成本高于指针；以 j1/perf 基线观察。
- `Map` 是线性查找；`json_obj_key_at` 以 `foreach` 计数（O(n)），需在 API 文档写明。
- 公开面删除 `retain/release/free` 与 `JsonObj/JsonArr`，会影响 41 个符号的清单与验收映射。
- `use Drop` 的级联释放需在 ASan/LSan 可用环境复核；本平台 LSan 缺口另记。
- `std::utf8` 的 `char *` 入口没有长度参数；含内嵌 NUL 时以 `String.len` 为界逐码点 `decode`，不自写状态机。
- `JsonRef` 是借用指针；`Vec.push` / `Map.put` realloc 后旧引用悬空。T4 前必须裁定“写后失效”规则，
  或改为值拷贝/路径定位；T2/T3 不得依赖跨 mutation 的旧引用。

## 9. 收口动作

1. 逐条核对 E-P7-1…E-P7-7，贴命令与原始输出。
2. 核对版本四项：`0.7.0`、`version-minor=7`、PATCH 与本 phase fix 数、CHANGELOG 与 tag。
3. 每个 issue 只有一个去向：本 phase 修 / 未来 phase / 拒绝并写理由。
4. 打 annotated tag `v0.7.0` 并推送；分支推送仍须用户指令。
5. 写 `reviews/closeout-v0-PH-7.md`；更新 `docs/session-map.md`。

## 10. 收口记录（2026-12-09）

- T1 golden 退役已提交（`6fb4faf`）；T2/T3/T4/T6 以同一 ADT 重构落地（红证 `2a3a95b`，实现 `919a8b2`），
  T3/T4/T6 因与 T2 不可分割而合并登记 `no-test:`，见 `docs/evidence/red-proofs.md`。
- T5a `59872bd`、T5b `160be6a`；导出面 38 符号，README/snippets 同步。
- E-P7-1…E-P7-8 全部通过，原始输出见 [reviews/closeout-v0-PH-7.md](../../../reviews/closeout-v0-PH-7.md)。
- 版本 `0.7.0`，tag `v0.7.0`。
