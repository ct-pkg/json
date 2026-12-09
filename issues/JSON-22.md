---
id: JSON-22
status: fixed
priority: P0
owner: 上游 ct（`.h.ct` 泛型实例发射顺序）
created: 2026-12-02
last-touched: 2026-12-02
block: 等上游 ct 修「用户 struct 泛型字段进 `.h.ct`」的实例发射顺序；复核日期 2026-12-16
evidence: `ct v1.2.2`；`pub struct Holder { Vec<String> v; } use Drop;` 经 `ct build` → cc 报 `field has incomplete type 'struct Vec_String'`，rc=1；`Vec<Foo4>`、`Map<String,Foo>`、`Map<String,Foo *>` 同样失败；`Vec<int>` / `Map<int,int>` / `Vec<Foo *>` 通过。同文件改单 `.ct` 单元 rc=0。提案见 `docs/proposals/2026-12-02-ct-lang-exported-generic-field-order.md`
---

# JSON-22 用户 struct 作 `Vec`/`Map` 值字段进 `.h.ct` 时，实例结构晚于使用点发射

## 台账字段

| 编号 | JSON-22 |
| 状态 | open |
| 写者角色 | DEV |
| 落点 | `src/json.h.ct`；PH-7 T2 |
| 发现日期 | 2026-12-02 |
| 关联 | PH-7 T2（阻断）；D-007；JSON-20（不同根因） |

## 触发条件

在 `.h.ct` 里声明一个**导出**结构体，字段按值使用一个新实例化的容器，且元素是同一包内的用户 struct：

```ct
// f4.h.ct
pub struct Foo4 { int x; }
pub struct Holder4 { Vec<Foo4> v; } use Drop;
```

```ct
// uf4.ct
import f4;
int main(void)
{
    Holder4 h = {};
    Foo4 f = {};
    f.x = 3;
    h.v.push(f);
    return h.v.len() - 1;
}
```

## 实际行为（`ct v1.2.2`，2026-12-02）

```console
$ ct --version
ct v1.2.2
$ ct build uf4.ct -I . -o uf4
In file included from .ctbuild/f4.c:3:
.ctbuild/f4.h:24:21: error: field has incomplete type 'struct Vec_Foo4'
   24 |     struct Vec_Foo4 v;
      |                     ^
.ctbuild/Vec.h:22:8: note: forward declaration of 'struct Vec_Foo4'
rc=1
```

同一份类型定义放在普通 `.ct` 单元里，`ct build` rc=0、运行 rc=0。也就是说：

- **单 `.ct` 单元**：`Vec<UserStruct>` / `Map<String, UserStruct>` 值字段通过；
- **`.h.ct` 导出**：新实例的 `struct Vec_<Elem>` / `struct MapEntry_<K,V>` 定义被发射在实现 `.c` 的 include 之后，生成头里只剩前向声明，`cc` 报 incomplete type。

## 最小复现（两种变体都失败）

```console
# 变体 1：自递归
$ cat f3.h.ct
pub struct Foo3 { Vec<Foo3> v; } use Drop;
$ ct build uf3.ct -I . -o uf3
.ctbuild/f3.h:20:21: error: field has incomplete type 'struct Vec_Foo3'
rc=1

# 变体 2：Map 指针值也失败
$ cat pnode.h.ct
pub struct PNode { int tag; String s; Vec<PNode *> arr; Map<String, PNode *> obj; } use Drop;
$ ct build upnode.ct -I . -o upnode
.ctbuild/pnode.h:31:31: error: field has incomplete type 'struct Map_String_PNode_p'
rc=1
```

对照（通过）：

- `pub struct Foo2 { Vec<Foo2 *> v; } use Drop;`（只有指针 `Vec`，无 `Map`）→ rc=0；
- `pub struct Holder { Vec<String> v; } use Drop;` → **rc=1**（`Vec_String` 未在 `Vec.h` 完整定义；2026-12-02 复核，旧记录误写为通过）；
- `Map<char *, UserStruct *>` 按 ct 侧能力文档 `j14b` 可过，但本包要求 `String` 键（UTF-8 + 内嵌 NUL），不适用。

## 根因

生成头 `f4.h` 需要完整布局才能声明字段，但新泛型实例的 C struct 定义被发射在 `f4.c` 中 `#include "f4.h"` 之后；头里只有 `struct Vec_Foo4;` 前向声明。单 `.ct` 单元没有「先 include 头、后发实例」的切分，所以能过。

ct 侧能力文档已把「树类型进 `.h.ct`」列为 `j2` 同根因失败，并给过「元素改指针」的临时绕法；但实测 `Map<String, 指针>` 仍因 `MapEntry` 按值进头而失败，只有 `Map<char *, T *>` 可用。

2026-12-02 复核进一步确认：根因**不限于用户 struct**。`Vec<String>`、`Map<String,int>` 这类未预实例化的组合同样失败；`Vec<int>` / `Map<int,int>` / `Vec<T *>` 通过，是因为它们的完整实例定义已在生成的 `Vec.h` 中。缺陷是「导出头使用新实例，但实例定义在 `.c` 的 include 之后才发射」。详细证据与最小复现见 `docs/proposals/2026-12-02-ct-lang-exported-generic-field-order.md`。

## 对 PH-7 T2 的影响

T2 要求 `src/json.h.ct` 的 `JsonNode` 含 `Vec<JsonNode>` / `Map<String, JsonNode>` 值字段（D-007）。该声明在当前 `ct v1.2.2` 下**无法生成可编译的公开头**：

- `Vec<JsonNode>` / `Map<String, JsonNode>`：incomplete type；
- 改指针 `Vec<JsonNode *>` / `Map<String, JsonNode *>`：`Map` 仍 incomplete；
- 改 `Map<char *, JsonNode *>`：可编译，但丢掉 `Str` 键与内嵌 NUL 语义，违反 D-007 与 j1 的键契约。

因此 T2 的验收 `ct build test/j1_roundtrip.ct -I src -o /tmp/j1 && /tmp/j1` 目前**不可达**。按 PH-7 卡 §7「若 `Map<String,JsonNode>` 编译失败，按 `blocked-by` 停在红证，不用绕行」处理。

## 已排除的绕法

| 绕法 | 结果 |
| --- | --- |
| 把 `JsonNode` 放 `.m.ct` | `a .m.ct unit cannot declare a type` |
| 用不透明 `JsonTree` + `json_tree_open`，把 `JsonNode` 放内部头 | 内部头仍是 `.h.ct`，同样在 include 后发实例，incomplete type |
| `Vec<JsonNode *>` + `new JsonNode {}` | `Vec` 侧可过；`Map<String, JsonNode *>` 仍 incomplete |
| 元素改 `Map<char *, JsonNode *>` | 可编译，但键语义回退到 `char *`，D-007 / j1 不接受 |
| 手写容器或 shim | D-007 明令禁止 |

## 期望行为

以下任一即可解阻：

1. ct 把「在导出头中使用的新泛型实例」的 C struct 定义发到使用点的头（或在使用头之前 include 一个实例头），`Vec<UserStruct>` / `Map<String,UserStruct>` 在 `.h.ct` 中按值可编译；
2. 或明确支持 `Map<String, UserStruct *>` 的导出（`MapEntry` 指针值不进 incomplete 状态），并给出与 `Map<char*, T*>` 等价的键语义；
3. 或给出语言层认可的、不违反 D-007 的树类型表达方式。

## 复核方式

```sh
ct --version    # ct v1.2.2
ct build uf4.ct -I . -o uf4   # 期望 rc=0
./uf4                          # 期望 rc=0
```

修复后回到 PH-7 T2，按卡面 `verify` 重新取红/绿。

## 处置（2026-12-09）

`ct v1.5.0` 下按 D-008 的 `pub enum` ADT + `Vec<JsonNode>` / `Map<String,JsonNode>`
导出可构建（PH-7 T2 `919a8b2`）；j1/j3/j4/j5 全绿。JSON-22 不再阻断。
