---
id: JSON-20
status: fixed
priority: P1
owner: 上游 ct（1.2.x builtin 单元发射）
created: 2026-11-29
last-touched: 2026-12-02
block: 等上游修；本包可临时靠“同单元再用一次 String”绕行（复核日期 2026-12-13）
evidence: `ct v1.2.1`；`ct build` 一个只有 `Map<String,int>` 的单元 → cc 报 `field has incomplete type 'struct String'`，rc=1；同单元加一个 `String` 局部变量即 rc=0（见「最小复现」；2026-12-02 复跑结果不变）
---

# JSON-20 `Map<String,V>` 只在键位置使用 `String` 时漏发 `String` / `Str` 内建单元

## 台账字段

| 编号 | JSON-20 |
| 状态 | open |
| 写者角色 | REQ |
| 落点 | src/json.h.ct |

## 触发条件

单元里出现 `Map<String, V>`，但同单元没有任何 `String` 变量、字段、参数或返回值——`String` 只作为键类型实参。

## 最小复现

```console
$ cd /tmp/probe-json19
$ printf 'int main(void) { Map<String, int> m = {}; return m.len(); }\n' > p_map_string_int.ct
$ ct build p_map_string_int.ct -o p_msi
'cc' -std=c99 -I '.ctbuild' '.ctbuild/Vec.c' '.ctbuild/p_map_string_int.c' '-o' 'p_msi'
p_map_string_int.ct:18:19: error: field has incomplete type 'struct String'
   18 |     struct String key;
.ctbuild/Vec.h:16:8: note: forward declaration of 'struct String'
p_map_string_int.ct:47:23: error: variable has incomplete type 'struct String'
$ echo $?
1
```

同单元再用一次 `String` 就过：

```console
$ printf 'int main(void) { String s = {}; Map<String, int> m = {}; return m.len() + s.len(); }\n' > p2.ct
$ ct build p2.ct -o p2
'cc' -std=c99 -I '.ctbuild' '.ctbuild/Vec.c' '.ctbuild/Str.c' '.ctbuild/String.c' '.ctbuild/p2.c' '-o' 'p2'
$ ./p2; echo $?
0
```

> 2026-12-02 在 `ct v1.2.1` 上按上述两条命令复跑：失败与绕行结果一致（rc=1 / rc=0）；1.2.0 未发布，
> 原记录基于 1.2.0 预发布构建。

## 根因（按生成物判断，未读编译器源码）

1. `Map<String,V>` 的生成代码内部用 `struct String` / `struct Str` / `ct_str_hdr`（`Map_*_put` 取 `Str` 键、内部复制成 `String`）。
2. 但 builtin 依赖发现只看“值 / 字段 / 参数”里直接出现的类型，没有走 `Map` 的键实参；
   于是 cc 命令只带 `Vec.c`，不带 `Str.c` / `String.c`。
3. 结果是 ctc 阶段通过、cc 阶段失败，错误信息落在用户单元的行号上，容易误判成本包代码问题。

## 期望行为

`Map<String, V>` 无论 `String` 出现在哪个位置，cc 命令都必须带上 `Str.c` / `String.c`（以及它们依赖的头），
或在 ctc 阶段明确报“缺少 String 内建单元”。

## 本包绕行

公开头里不能写“为了触发依赖而多声明一个 `String`”这种脆弱写法。当前只在 `/tmp` 探针里用
“同单元出现一次 `String`”验证了绕行可行；`JSON-19` 的 P0 闸门按“带绕行通过、但不据此开工”记录。

## 关联

- `issues/JSON-19.md`（`Map<String, JsonNode>` 的 P0 闸门）
- `docs/review/ct-1.2-language-assessment.md` §二 #4、§五 #1
- `issues/JSON-15.md`（同属 1.x 工具链阻塞，但根因不同：那条是 `.h.ct` 的 `#include`）

## 复核（ct v1.5.0，2026-12-09）

最小探针 `Map<String,int>` 只用 `String` 作键（不再额外用一次 `String`）在 1.5.0 下
`ct build` rc=0、运行 rc=0；键位漏发内建单元不再复现。基线 `9279590`。
