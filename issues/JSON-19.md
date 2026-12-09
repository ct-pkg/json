---
id: JSON-19
status: superseded
priority: P1
owner: 本包（需求 / 数据模型）
created: 2026-11-22
last-touched: 2026-12-02
block: D-007 已裁定值节点模型（原生 `Vec`/`Map`/`String`），arena 路径作废；本条的 arena/JsonNode 方案待 REQ 落 `superseded`（复核日期 2026-12-13）
evidence: 提案原文 `ct-proposal-for-jason-json.md`（2026-11-22 上传）；P0 原始输出见「P0 探针」（ct v1.2.1，2026-12-02 复核）；评估见 `docs/review/ct-1.2-language-assessment.md`
---

# JSON-19 受理「JsonNode + arena 归 ct/json、ct/tree 收窄为协议」的分工变更

## 台账字段

| 编号 | JSON-19 |
| 状态 | open |
| 写者角色 | REQ |
| 落点 | docs/requirements.md |

## 提案要点（来源 2）

> 2026-12-02 D-007：值节点 + 原生容器；arena 不再是必要前提，本条的 arena 部分作废。

1. `JsonNode` 为 16 字节小值 `{ ArenaRef ar; int idx; }`，定义不提及任何容器。
2. arena 存储域归本包；`Arr` / `Obj` 槽位载荷分别是 `Vec<JsonNode>` / `Map<String, JsonNode>` 句柄。
3. `ct/tree` 只提供 trait（`NodeMap` / `NodeVec`），本包写 `src/json/nodemap.m.ct`、`src/json/nodevec.m.ct` 两个映射单元。
4. 用户面 `decode<User>` / `encode<User>`，每 struct 的 `as_User` / `to_User` 由 schema→ct 生成器产出；寄生 `node.as<int>()` / `node.to<int>()` 依赖语言「泛型入口三件套」，未落地前用包内私有 helper（`json__as_int` 等），**不建公开具体面板**。
5. 每数组/对象一次堆分配；释放 = `json_tree_close`（槽位 release + arena `free_all`，O(n) 非递归）。
6. 里程碑 P0…P3；P0 闸门 = `Vec<JsonNode>`（小值元素）与 `Map<String, JsonNode>` 最小实例化编译通过，「不过不开工」。

## 与内容包 ③ 的差异（同一主题的两个版本）

| 项 | 内容包 ③ | 提案（22:43 终裁） |
| --- | --- | --- |
| 存储 / arena | `ct/tree` | `ct/json` |
| 通用容器 | `ct/tree` 提供 `NodeVec` / `NodeMap` | 内置 `Vec` / `Map` + 本包写 trait 实现 |
| `ct/tree` 定位 | 存储 + `kind` + 迭代门面 + `as<T>` | 纯协议包（只 trait，零实现） |
| JSON 侧保留 | `enum JsonNode` + 薄转换 | `JsonNode` 小值 + arena + 解析 + 编码 + trait 实现 |

结论：③ 的「删除 JSON 侧 `NodeVec` / `NodeMap` 容器实现」仍成立；但「存储下沉 `ct/tree`」不成立，改为「存储留在 JSON、协议来自 tree」。

## P0 探针（2026-12-02，ct v1.2.1；提案要求「不过不开工」）

| 探针 | 结果 |
| --- | --- |
| `Vec<JsonNode>` + `push` / `at` / `len` | 通过，运行 rc=0 |
| `Map<String,JsonNode>`（`String` 只做键） | ctc 通过、cc 失败：`field has incomplete type 'struct String'` → `JSON-20` |
| `Map<String,JsonNode>`（同单元再用一次 `String`） | 通过，运行 rc=0 |
| `json.h.ct` 去 `#include` + `json.shim.h` | 越过 strict boundary；下一堵墙是 `Str` 字段 / `.data` / C 边界 |

```console
$ ct --version
ct v1.2.1
$ ct build p_string.ct -o p_string
'cc' -std=c99 -I '.ctbuild' '.ctbuild/Vec.c' '.ctbuild/p_string.c' '-o' 'p_string'
p_string.ct:33:19: error: field has incomplete type 'struct String'
   33 |     struct String key;
.ctbuild/Vec.h:16:8: note: forward declaration of 'struct String'
$ echo $?
1
$ ct build p_map_with_string_use.ct -o p_map_with_string_use && ./p_map_with_string_use; echo $?
0
```

结论：**P0 仍未通过，但性质变了**——1.2.1 已解决 0.88.3 的内置层缺失与泛型声明；现在的闸门是
`JSON-20`（`Map<String,V>` 漏发内建单元）与三条 `Str` / `String` 新规则。按提案「不过不开工」。

> 2026-12-02 补记：1.2.0 未发布，上表按正式发布的 `ct v1.2.1` 复跑。`Vec<JsonNode>` 与绕行后的
> `Map<String,JsonNode>` 结果不变；另测得 1.2.1 已允许含 owning `String` 的聚合体进 `Vec` / `Map`
> （`v.push(n)`、`v.push(make())`、`m.put(k, n)` 均 rc=0），因此 arena 方案的「容器不能收节点」前提
> 不再成立，见 `docs/review/ct-1.2-impact-2026-11-30.md` §十一。

## 现状核对（本仓，2026-11-22）

| 核对项 | 实测 | 结论 |
| --- | --- | --- |
| 本仓是否存在 `NodeVec` / `NodeMap` 任务或实现 | `grep -rn "NodeVec\|NodeMap" src docs` 零命中（仅 `JsonNode` / `JsonObj` / `JsonArr`） | 本仓没有可“删除”的条目；原任务清单 1–5 不在本仓 |
| `ct/tree` 是否可用 | `ls ~/.ct/pkg/ct` 只有 `curl` `fsguard` `hashmap` `http` `process` `rill` `rill-dsl` `sqlite` `sse` `std` `token`，无 `tree` | trait 包未落地 |
| 现有数据模型 | `src/json.h.ct:58-93`：`JsonRef` 句柄 + 引用计数 `JsonNode` + `JsonObj`（`Str` 键深拷贝、保插入序、`Map<Str,int> *index`）+ `JsonArr` | 与 16 字节 arena 下标是两套模型 |
| 需求约束 | `docs/requirements.md:139` R-D-01：对象为 `JsonObj`、数组为 `JsonArr`、`JsonNode` + `JsonRef`，且“不得再引入第二套公开模型”；`docs/adr/0001-tree-data-model.md`、`docs/decisions/D-004.md` 同口径 | 直接冲突，需改条而不是改分工描述 |
| 公开 API 面 | `docs/api-surface.txt` 41 个符号，含 `json_retain` / `json_release` / `json_free` / `JsonObj` / `JsonArr` | 提案未写旧 API 的迁移与兼容策略 |
| 泛型入口 | `as<T>` / `to<T>` 本仓无；`issues/JSON-15.md`（`open`）记录消费方构建仍红 | 公开取值 API 不能先于语言侧交付 |
| 规范落库状态 | `docs/status.md:33-35`：本仓 pin 规范 1.15.0，主规范已 1.16.0+，`g0`/`g9` 红；phase 号仍为 `PH-<n>` | 新开 phase 前必须先完成规范落库（L-3） |

## 冲突与缺口

1. **模型替换而非分工调整**：arena + 16 字节下标节点与 R-D-01 / ADR-0001 / D-004 的引用计数 `JsonNode` 不能并存；采纳需先改 R-D-01 及受影响 R-*、0.1.0 规范 §二与 ACC 映射。
2. **旧 API 迁移未定**：`json_retain` / `json_release` / `json_free` / `JsonObj` / `JsonArr` 在提案中无对应物；释放改为 `json_tree_close`。兼容窗口、破坏性版本判定（§6.7 MAJOR 规则）未写。
3. **依赖链未就绪**：`ct/tree` trait 包不在 store；1.2.1 仍无泛型方法 `as<T>`（要走 mapping trait）；`DOC-91` 格式无来源；`Map<String,V>` 有上游发射缺陷（`JSON-20`）；`std::arena` 在默认 strict 边界下不可 import（`JSON-21`；0.21.0 曾 rc=0，0.23.0 仍链接失败；D-007 不采用 arena）。
4. **字符串生命周期未定**：提案未说明 `Str` 负载是借用输入文本还是拷贝；`decode(text)` 与树的生命周期关系需在 `docs/contract.md` 前定。
5. **任务清单来源不在本仓**：内容包要求“删除 / 改写任务 1–5”，但本仓 `roadmap.md`、`ct-json-delivery-backlog.md`、`docs/phases/**` 均无这些任务行；本席位无法代改来源仓的清单。
6. **版本与号段前置**：新 phase 必须用 `v<M>-PH-<n>` 并推进账本；本仓尚在 1.15.0 口径，直接开卡会同时触发 `g0`/`g1`/`g9`。

## 期望行为（下一步，按序）

1. **决策记录**：由技术池 / 裁判席补 `docs/decisions/D-<n>.md`（十字段，含 `judge` / `seats` / `scope` / `spec-claim`），写明所有者 22:43 / 22:50 的裁定、取代 `ADR-0001` 与 `D-004` 的哪几条，以及旧 API 的迁移与版本策略。
2. **P0 复跑**：等 `JSON-20` 修复后，用「不靠绕行」的 `Map<String,JsonNode>` 探针复跑；输出转绿才进 P1。
3. **需求改条**：按 §6.7 V-6 立一次需求变更（R-D-01 及受影响 R-*、`docs/spec/ct-json-0.1.0.md` §二、`docs/acceptance-map.md`）。
4. **排期**：用 `draft-<slug>` 草案卡排 P1…P3；定稿前不得排期、派工、开工（PN-14）。
5. 在上述完成前：不改 `requirements.md`、不改 `src/json.h.ct`、不开 phase、不 bump 版本。

## 关联

- `docs/requirements.md` R-D-01（`:139`）、§5 冲突表
- `docs/spec/ct-json-0.1.0.md` §二（`:44-93`）
- `docs/adr/0001-tree-data-model.md`、`docs/decisions/D-004.md`
- `issues/JSON-15.md`（`.h.ct` 的 strict C boundary，`open`）、`issues/JSON-20.md`（`Map<String,V>` 漏发内建单元，`open`）、`issues/JSON-21.md`（`ct/std` 的 arena 边界，`open`）
- `docs/review/ct-1.2-language-assessment.md`（1.2.x 能力评估）
- `docs/spec/ct-json-delivery-backlog.md` 第 5 项（可变 DOM 与边界重构，`deferred`）
- `docs/status.md`（规范 pin 1.15.0，`g0`/`g9` 红）

## 处置（superseded）

D-007 已裁定值节点模型（原生 `Vec`/`Map`/`String`），JSON-19 的 arena/JsonNode 分工方案作废；
本条目由 D-007 取代，不再作为待办。
