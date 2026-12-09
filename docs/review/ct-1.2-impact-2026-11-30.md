# CT v1.2 影响评估与语法同步方案（2026-11-30；2026-12-02 按 v1.2.1 复核）

> 范围：只评估与出方案，不改实现、不改需求、不动版本。
> 环境：`ct v1.2.2`（2026-12-02 复测，macOS）；store 内 `ct/std` 有 `0.19.0`、`0.20.0`、`0.21.0`、`0.22.1`、`0.23.0`。1.2.1 适配记录保留在历史段。
> 版本说明：1.2.0 未发布，初测（2026-11-30）用的是 1.2.0 预发布构建；可复现性与差异见 §十一。
> 2026-11-30 追加复核：`ct/std 0.21.0` 已解阻 arena（§十），`std::str` 模块已移除。
> 本报告取代 2026-11-29 [ct-1.2-language-assessment.md](ct-1.2-language-assessment.md) 的状态结论；
> 方法结论沿用，但新增四项实测约束（§四 的第 3、4、6、7 条）与一项门禁发现（§六）。
> 依据：本仓 `src/json.h.ct`（1,571 行）、`json.ct`（2,286 行）、`test/*.ct`、`ct.pkg`；
> 编译器内置层 `~/.local/share/ct/lib/core/{Vec,String,Str}.h.ct`。

## 一、结论

1. **0.1.0 不是“改一处 include”能过**。strict 下 1 条错（`#include`）；加 `--c-boundary=allow`
   越过 include 后是 **10 条**错：1 条 `Str` 字段、6 条 `.data`、3 条 `Str` 传 C 函数。
2. **容器能替掉手写结构，但不能收“含 owning `String` 的聚合体”**（v1.2.1 已修复，见 §十一）：`Vec<T>` / `Map<K,V>` 的 `push` / `put`
   按值整结构赋值，含 `String` 字段的结构体被拒（“whole-struct assignment would shallow-copy”）。
   裸 `String` 例外（`Vec<String>` 可编译）；`v.push(make())` 这种函数返回移动也不行。
   因此对象只能是 `Map<String, JsonRef>`（值是 8 字节指针句柄），数组只能是 `Vec<JsonRef>`；
   `Vec<JsonNode>` / `Map<String, JsonNode>` 只有在节点退化为小值句柄（JSON-19 的 arena 方案）时才成立。
3. **节点分配仍需要 C 或 arena**：`Vec` / `Map` / `String` 自带分配，但树节点本身没有容器可放
   （放进去就触发上一条），所以要么保留一个**非空 shim** 放 `j1_alloc/j1_free` 真实 C 代码，
   要么走 JSON-19 的 arena + 下标句柄。`std::arena` 在 `ct/std 0.21.0` 下曾可 strict 编译（§十），但 `ct/std 0.23.0` + `ct v1.2.2`
   仍链接失败（§十四）；D-007 不采用 arena。
4. **`json.ct` 这条 golden 也断了**：1.2 下 strict 报 `json.ct:28` 的 `#include`；allow 后又在
   `json.ct:1547` 报 `'.' cannot access field 'vt': 'JsonValue' is an interface value`。
   `g3` 的“golden 半场”不能随包迁移自动复活，必须单独处置（§六）。
5. **2026-12-02 D-007 已改判**：采用**值节点 + 原生 `Vec`/`Map`/`String`**，删除指针/引用计数/
   C shim/arena；`json.ct` golden 退役。下文的 A–D 路线只作评估历史，采纳结论见 §十二。

## 二、当前实测状态

```console
$ ct --version
ct v1.2.2

$ ct build test/j1_roundtrip.ct -I src -o /tmp/j1
src/json.h.ct:21:1: error: a strict C boundary forbids '#include'; use .m.ct or <base>.shim.h
ctc: 1 error(s) generated

$ ct build test/j1_roundtrip.ct -I src --c-boundary=allow -o /tmp/j1
src/json.h.ct:68:9:  error: a borrowed 'Str' view cannot be a struct field
src/json.h.ct:125:32 error: '.data' is a read-only raw view without a NUL guarantee
src/json.h.ct:426:27 error: '.data' ...
src/json.h.ct:475:10 error: cannot pass a 'Str' handle to C function 'j1_obj_put'
src/json.h.ct:739:39 error: '.data' ...
src/json.h.ct:862:14 error: cannot pass a 'Str' handle to C function 'j1_obj_put'
src/json.h.ct:1142:36 error: '.data' ...
src/json.h.ct:1348:23 error: '.data' ...
src/json.h.ct:1370:14 error: '.data' ...
src/json.h.ct:1453:9 error: cannot pass a 'Str' handle to C function 'j1_obj_store'
ctc: 10 error(s) generated
```

静态计数（`src/json.h.ct`）：`#include` 3、`.data` 24、`malloc` 1、`realloc` 4、`free` 16、
`snprintf` 2、`strtod` 2、`strlen` 1、`Map<Str,…>` 3、公开符号 41、总行 1,571。

## 三、错误分类与逐条改法

| 类 | 位置 | 现写法 | 1.2 写法 | 备注 |
| --- | --- | --- | --- | --- |
| C 边界 | `:21-23` | 3 个 `#include` | 删；分配移入非空 shim 或 arena | strict 只报这一条 |
| 借用字段 | `:68-69` `JsonValue.s/lit` | `Str` | `String`；读时 `as_str()` | 堆节点不整体拷贝，字段赋值合法 |
| 借用字段 | `:84` `JsonObj.keys` | `Str *` | 删；键交给 `Map<String,JsonRef>` | 位置语义由 Map 保序提供 |
| 键索引 | `:86` `Map<Str,int> *index` | 借用键 | 删；Map 自身就是索引 | 同时删 `j1_obj_reindex` |
| `.data` | `:125`、`:426`、`:739`、`:1142`、`:1348`、`:1370` | 取裸指针/字节 | `String` 用 `.as_str().ptr`；比较用 `len` + 逐字节；C 边界用 `cstr()` | `.data` 一律禁 |
| `Str`→C | `:475`、`:862`、`:1453` | 传 `Str` 给 `j1_obj_put/store` | 形参改 `String`/`Str` 的借用视图，跨 C 用 `cstr()` | 根因是 `j1_obj_put` 的签名 |
| Drop | `:119-156` | 手写 `impl Drop` 两个 | 对象/数组的 Drop 交给 `Map.release` / `Vec.release` | 节点仍手写释放 |
| 分配 | `:253` `j1_alloc` 等 | `malloc/free` | shim 的 `j1_alloc/j1_free`（真实 C），或 arena | 见 §五 |

## 四、1.2 规则与设计约束（1.2.x 实测）

| # | 规则 | 实测 | 对本包的含义 |
| --- | --- | --- | --- |
| 1 | `Str` 不能做结构体字段 | `error: a borrowed 'Str' view cannot be a struct field` | `JsonValue.s/lit` 必须换 `String` |
| 2 | `.data` 不能用 | `error: '.data' is a read-only raw view without a NUL guarantee` | 24 处逐一定位替换；字节比较走 `len` |
| 3 | `Str` 不能传 C 函数 | `error: cannot pass a 'Str' handle to C function ...` | 跨 C 用 `cstr()`，否则改签名 |
| 4 | `Vec`/`Map` 不能收含 owning `String` 的**聚合体**（1.2.0 预发布实测；**v1.2.1 已修复**，见 §十一） | 1.2.0 预发布：`struct Node { String s; }` 的 `v.push(n)`、`v.push(make())`、`m.put(k, n)` 均报 whole-struct assignment；v1.2.1：上述三个探针均 rc=0（`Vec<String>` 仍可编译） | 值不再必须是 `JsonRef` 指针句柄；`JsonNode` 可直接进容器，§五 A/B/D 的前提需按 §十一 重估 |
| 5 | `Map<String,V>` 的键 API | `put(Str,V)` 深拷贝键；`get(Str)` / `at(Str)` 返回 `V*`；`at` 是 get-or-insert；`foreach` 的 `item` 是 `MapEntry`，键为借用 `Str` | 对象可直接用 `Map<String,JsonRef>`；`put` 命中即原位换值，天然满足 last-wins + 保首位 |
| 6 | `Map` 没有下标访问 | 只有 `len` / `get(Str)` / `at(Str)` / `has` / `remove` | `json_obj_key_at(v,i,&len)` 只能靠 `foreach` 计数（O(n)）或读内部布局；需在方案里定 |
| 7 | `union` 必须是命名顶层类型 | 匿名 union 报 `expected a field name`；`union U { String s; int i; }` 可编译 | 保留现有 `union JsonValue` 形态，字段改 `String` |
| 8 | `String` 可作 union 字段 | 见上，rc=0 | 节点内不需要拆 tag+struct |
| 9 | `.h.ct` 禁 `#include`；`.m.ct` 不能声明类型/函数 | 复测 `src/jsonx.m.ct` 两条错 | shim 只能放真实 C 实现，不能只装 include |
| 10 | `std::arena` 在 std 0.20.0 下 strict 不可 import；0.21.0 已修 | 0.20.0：`Arena.h.ct:27` 报 `#include`；0.21.0：无 include，`ct build` rc=0 | arena 在 0.21.0 下可用，但引入 `ct/std` 依赖 |

> 第 4 条是本轮最关键的新发现：它把“把 `JsonNode` 直接塞进 `Vec`/`Map`”这条路排除了，
> 也解释了为什么 JSON-19 的 `JsonNode { ArenaRef ar; int idx; }` 必须是小值句柄。

## 五、四条路线（评估历史，已被 D-007 取代）

> 2026-12-02 D-007 改判：A–D 均不采纳；采纳值节点模型（E），见 §十二。

### A. 最小迁移（推荐先做）

- 节点：保留 `JsonNode *` 堆节点与引用计数；`JsonValue.s/lit` 换 `String`。
- 对象：`JsonObj { Map<String, JsonRef> m; }`；删除 `len/cap/keys/vals/index` 与 `impl Drop for JsonObj`。
- 数组：`JsonArr { Vec<JsonRef> v; }`；删除 `items/cap/len` 与对应 Drop。
- 分配：`.shim.h` 只放 `j1_alloc/j1_free`（真实 C，非空）；`json.ct` 的 `#include` 仍要处理（§六）。
- 公开面：`JsonObj`/`JsonArr` 的字段变化不对外承诺（无公开字段访问器），`JsonRef` 不变，41 个符号保留。
- 代价：仍有 1 个 shim；`json_obj_key_at` 的 O(n) 取键访问需要定案；`Map` 查找仍是线性（R-A-11 不自动变绿）。

### B. 零 C（arena + 下标句柄）

- `Vec<JsonNode>` 收节点、字节池收字符串、`JsonRef { int idx; }`；`Map<String,JsonRef>` / `Vec<JsonRef>` 去掉手写容器。
- 无 C、无逐节点 Drop；释放 = 整体 `release()`；键仍由 Map 深拷贝。
- 代价：`JsonRef` 语义从指针变下标，必须带根上下文；公开 API、R-D-01、ADR-0001、D-004 全要改；
  `json_retain/json_release` 的去留要与 `JSON-19` 一起裁；工作量最大。
- 前置：`JSON-19` 的 D 记录、`JSON-20` 修复（`Map<String,V>` 发射）。

### C. 依赖 `std::arena`（0.21.0 曾解阻，0.23.0 仍链接失败）

- `ct/std 0.21.0` 已把 `Arena` 的 libc 调用移入 `Raw.m.ct`，strict 下可编译（`rc=0`，§十）；
  但 `ct/std 0.23.0` + `ct v1.2.2` 仍链接失败（§十四），所以“已解阻”只在 0.21.0 + 1.2.1 成立。
- 仍只提供 `alloc(n)` / `reset()` / `free_all()` 的原始字节，字符串要么用 `String`（各自堆分配，
  `free_all` 不回收，需要逐个 release），要么在 arena 里自建 `Str` 视图。
- 代价：包依赖 `ct/std >= 0.21.0`（其清单写 `requires ct >= 1.2.0`；1.2.0 未发布，等效下限按 `ct >= 1.2.1` 计），消费方要 `ct get ct/std`；
  `JsonRef` 仍是下标句柄，公开面改造与 B 相同。

### D. 纯 CT 池（无 C、无 std 依赖）

- `Vec<JsonNode>` 收节点（节点不含 owning 字段，只放 tag / 数值 / `int str_id`）、
  `Vec<String>` 收全部字符串；对象 `Map<String,JsonRef>`、数组 `Vec<JsonRef>`。
- `Vec<String>` 的 `push(String)` 实测可编译；String 的 payload 在堆上，池扩容只移动句柄，不影响已取的视图。
- 释放 = 各容器 `release()`，无逐节点 Drop、无 shim、无 `ct/std` 依赖。
- 代价：`JsonRef` 从指针变下标（需根上下文），公开面、R-D-01、ADR 全要改；字符串访问要走池索引。

## 六、门禁影响：`g3` 的 golden 半场

`tools/check.sh g3` 现在做两件事：构建 `test/j1_roundtrip.ct`，以及构建 `json.ct` 并 diff
`json.expected.out`（125 条 `ok`）。后者在 1.2 下有两道独立的错：

```console
$ ct build json.ct -o /tmp/legacy
json.ct:28:1: error: a strict C boundary forbids '#include'
$ ct build json.ct --c-boundary=allow -o /tmp/legacy
json.ct:1547:9: error: '.' cannot access field 'vt': 'JsonValue' is an interface value; it has methods, not fields
```

三条出路，须在 P1 前定一条：

1. **退役 golden**：`json.ct` / `json.expected.out` 移入 `attic/`，`g3` 改为只跑 `j1` + `j3/j4/j5`
   与 `perf_20k`；需一次门禁变更（负例：删一条断言必须变红）。
2. **移植 golden**：把 2,286 行旧实现也迁到 1.2；成本高于迁移包本体，不建议。
3. **保留但跳过**：`g3` 在 1.2 下对 `json.ct` 记 `skip` 并写明原因；最省事，但 golden 从此不再保护语义。

推荐第 1 条，并把 `test/j1_roundtrip.ct`（145 条断言，红证基线 `3 of 145`）+ `j3/j4/j5` 作为新的语义基线；
`json.expected.out` 的 125 条输出可由 j1 的断言集覆盖（需逐条核对，不能默认等价）。

## 七、分阶段计划

| 阶段 | 内容 | 验收 | 风险 |
| --- | --- | --- | --- |
| P1 编译止血 | `String` 字段、`.data`、`Str`→C、shim 分配器；先让 `src/json.h.ct` 在 strict 下过 | `ct build test/j1_roundtrip.ct -I src -o /tmp/j1` 退出 0、零 warning；j1 全绿 | `json_obj_key_at` 的 O(n) 取键实现；`String` 在 `json_release` 中的释放时机 |
| P2 容器替换 | `JsonObj`→`Map<String,JsonRef>`；`JsonArr`→`Vec<JsonRef>`；删手写 Drop/reindex | j1/j3/j4/j5 全绿；`perf_20k` 不退化；`json.expected.out` 按 §六 处理 | `Map` 线性查找；`foreach` 计数；键借用生命周期 |
| P3 零 C 决策 | 按 §五 B/C/D 评估；std 0.21 已解阻 arena；`JSON-19` 的 D 记录、`JSON-20` 状态 | 若开工：新 `JsonRef` 形态先过 P0 探针（小值句柄 + 容器） | 公开面破坏、需求改条、测试重写 |
| P4 文档与门禁 | README、`docs/api-surface.txt`、验收映射 R-D-01/D-004、`g3` 新基线 | `g0…g9` 与 `spec.py` 同步；`g3` 零告警 | 文档与实现再次漂移 |

## 八、需要裁定的问题

1. **`json.ct` golden 退役还是移植？**（推荐退役，见 §六）
2. **已裁（D-007）**：值节点模型；不用 shim、不用 arena、不用下标池；`JsonRef` 改借用句柄。
3. **`json_obj_key_at(v, i, &len)` 的复杂度承诺**：改为 O(n) 是否可接受？若不可接受，需要在 P2 保留一个平行的
   `Vec<…>` 键视图（但 `Vec<String>` 不可用，只能存 `Str` 借用，生命周期要另行设计）。

## 九、证据与边界

- 两项容器缺口已拟提案：[2026-11-30-ct-lang-aggregate-containers.md](../proposals/2026-11-30-ct-lang-aggregate-containers.md)。

- 原始输出见 §二、§六；探针在 `/tmp/probe-1.2/`（一次性验证物，未入库）。
- 未读 ct-lang 源码与 changelog；“1.2 规则”只覆盖本报告实测的 10 条。
- 未跑 ASan/LSan、fuzz、20k 性能；`g3`/`g4`/`g7` 的现状不因本报告改变。
- 未改 `src/`、`test/`、`ct.pkg`、`README.md`、需求与决策记录。

## 十、补测：`ct/std 0.21.0`（2026-11-30）

```console
$ ls ~/.ct/pkg/ct/std
0.19.0  0.20.0  0.21.0

$ grep -n '#include' ~/.ct/pkg/ct/std/0.21.0/std/arena/Arena.h.ct
（无命中）

$ ct build arena21.ct -I ~/.ct/pkg/ct/std/0.21.0 -o a21
'cc' -std=c99 -I '.ctbuild' '.ctbuild/arena21.c' '.ctbuild/Arena.c' '-o' 'a21'
$ echo $?
0
```

- `std 0.21.0` 的 CHANGELOG：0.20.2 起 `Test` / `Arena` 不再直接 include libc，`Arena` 的
  `malloc/free` 移入 `Raw.m.ct`；0.21.0 移除 `std::str` 模块，`CharStr` 迁入编译器内建层。
- 清单写 `requires ct >= 1.2.0`（1.2.0 未发布，等效下限 `ct >= 1.2.1`）；`CharStr.parse_real(double *out)` 返回 0 / -1，`to_str` 仍可往返。
- 结论：JSON-21 的阻塞消失；B（arena）与 D（池）都进入可选，A 仍是最小止血路线。

## 十一、v1.2.1 复核（2026-12-02）

> 背景：ct 1.2.0 未发布，§一至§十的实测来自 1.2.0 预发布构建。本节在正式发布的 `ct v1.2.1` 上复跑，给出差异。
> 原始输出在 `/tmp/probe-1.2.1/`（一次性验证物，未入库）。

| 项 | 1.2.0 预发布 | v1.2.1 | 影响 |
| --- | --- | --- | --- |
| §二 strict 构建 | 1 条 `#include`；allow 后 10 条 | 逐条一致 | 无变化 |
| `json.ct` golden | strict 1 条；allow 后 `json.ct:1547` | 同左 | 无变化 |
| §四 #4 聚合体入容器 | `Vec<Node>` / `push(make())` / `Map<String,Node>` 报 whole-struct assignment | 三个探针均 rc=0 | **已修复**；§一.2 与 §五 A/B/D 的该前提失效，数据模型方案可重估 |
| §四 #5 `Map` 按下标 | `m.at(0)` 报 `expected 'struct Str', got 'int'` | 同左 | 无变化；提案 B 仍成立 |
| JSON-20 键位漏发 | `Map<String,V>` 只在键位用 `String` 时 cc 失败 | 同左 | 无变化，仍 `open` |
| JSON-21 arena strict | 0.20.0 失败 / 0.21.0 通过 | 同左 | 无变化 |
| JSON-3 `char *` → `Str` 形参 | 记录为 rc=0（仅 warning） | ctc 报 `type mismatch ... got 'char *'`，rc=1 | **行为收紧**；期望行为已满足，待 REV 复核后关闭 |

```console
$ ct --version
ct v1.2.1

$ ct build p_vec_record.ct -o p_vec_record; echo $?
'cc' -std=c99 -I '.ctbuild' ... '-o' 'p_vec_record'
0

$ ct build p_vec_return.ct -o p_vec_return; echo $?
0

$ ct build p_map_record.ct -o p_map_record; echo $?
0

$ ct build p_cstr_to_str.ct -o p_c2s; echo $?
p_cstr_to_str.ct:2:34: error: type mismatch: 'f' argument 1: expected 'struct Str', got 'char *'
ctc: 1 error(s) generated
1
```

结论：v1.2.1 未改变 §二/§六的失败面与 JSON-20/JSON-21 状态；改变了两处与迁移方案直接相关的行为——聚合体可进容器（有利），`char *` → `Str` 改为硬错（JSON-3）。

## 十二、D-007 改判：值节点模型与 STD 复用（2026-12-02）

用户两条硬约束：只用 `ct v1.2.1` 原生特性、不绕路；STD 已有能力必须复用。据此 D-2、STD 与 golden 的结论：

- **D-2 数据模型**：`JsonNode` 为带 tag 的值结构体，直接持有 `String`、`Vec<JsonNode>`、
  `Map<String, JsonNode>`，`use Drop` 级联释放；`JsonRef` 改为借用句柄，树根由 `JsonTree` 拥有；
  删除 `json_retain` / `json_release` / `json_free`。
- **golden**：`json.ct` / `json.expected.out` 退役，不移植；`g3` 改为 j1 + j3/j4/j5 + `perf_20k`。
- **不采纳**：A 的指针/引用计数/分配器 shim；B/C 的 arena；D 的 `Vec` 池 + 下标句柄；旁路键表。
- **STD 复用**：整数文本 `std::num::Num`；double 文本 `std::math::Real`；整数/浮点解析
  `CharStr.parse_long_long` / `parse_real`；UTF-8 校验/编码 `std::utf8::Utf8Ops`；字符串工具用内建
  `CharStr`；新测试用 `std::test::Test`。
- **自建**：JSON 词法/语法、转义与代理对规则、树模型与访问器、编码、`json_set`、错误码/位置、
  对象 last-wins/保首位语义；`Map` 无下标入口，`json_obj_key_at` 用 `foreach` 计数。
- **STD 路线核对**：`std/0.23.0` 的 backlog 仍写 `parse_*` 未实现，但 1.2.2 core 的 `CharStr`
  已有 `parse_long_long` / `parse_real`，以 core 为准；`std::string` 不新建、`arena` 已关闭，均不等待。

支撑探针（`ct v1.2.1`，`/tmp/probe-d2/`）：

```console
$ ct build node.ct -o node && ./node; echo $?      # String + Vec<Node> + Map<String,Node> + use Drop
0
$ ct build copy.ct -o copy && ./copy; echo $?      # 推入容器后修改原节点，容器内仍是旧值
0
```

完整判决、失效条件与影响面见 [D-007](../decisions/D-007.md)。

## 十三、ct v1.2.2 复核（2026-12-02）

| 探针 | 1.2.1 | 1.2.2 |
| --- | --- | --- |
| j1 strict | 1 条 `#include` | 1 条，同 |
| j1 allow | 10 条 | 10 条，逐条同 |
| `Vec<Node>` / `Map<String,Node>` | rc=0 | rc=0 |
| JSON-20（`Map<String,int>` 键位-only） | rc=1 | rc=1 |
| `Map.at(0)` 按下标 | rc=1 | rc=1 |
| `char *` → `Str` | rc=1 | rc=1 |
| `json.ct` golden（allow） | `json.ct:1547` | 同 |
| `ct/std 0.21.0` arena strict | rc=0 | rc=0（历史） |
| `ct/std 0.22.1 / 0.23.0` arena strict | — | **rc=1（两版同，缺 vtable）** |

结论：**D-007 与 PH-7 卡面不受影响**（值节点、STD 复用、golden 退役的判决照旧）；唯一行为差异是
arena 在 1.2.2 下链接失败，而本方案不采用 arena。JSON-21 的“0.21.0 已解阻”表述需改为“仅移除
include；1.2.2 链接仍失败”。

## 十四、std 0.23.0 复核（2026-12-02）

`ct/std` 最新为 **0.23.0**（0.22.0 新增 `std::atomic`；0.22.1 修 Linux/GCC；0.23.0 接 spec 2.0 全门禁，API 同 0.22.1；`requires ct >= 1.2.1`）。

| 项 | 0.22.1 | 0.23.0 |
| --- | --- | --- |
| `std::num::Num` / `std::math::Real` / `std::utf8::Utf8Ops` / `std::test::Test` | rc=0 | rc=0 |
| 内建 `CharStr.parse_long_long` / `parse_real` | rc=0 | rc=0（core，与包版本无关） |
| `std::arena` strict + `ct v1.2.2` | **rc=1** | **rc=1（仍缺 `ArenaOps` vtable）** |
| `requires` | `ct >= 1.2.0` | `ct >= 1.2.1` |

结论：D-007 的 STD 复用清单与 PH-7 T6 映射**无需调整**；只是把依赖版本改为 `ct/std 0.23.0`。
arena 仍不可用，JSON-21 保持“待关闭”，不进入任何方案。
