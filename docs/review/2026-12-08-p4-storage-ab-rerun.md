# P-4 存储方案 A/B 复跑（ct v1.4.0，2026-12-08）

> 评估对象：JSON 树存储方案 **A（arena + 索引）** 与 **B（递归 ADT + 普通容器）**。
>
> 环境：`ct v1.4.0`（macOS arm64）；store 内 `ct/std` 有 `0.19.0`、`0.20.0`、`0.21.0`、`0.22.1`、`0.23.0`、`0.25.0`。
>
> 方法：在 **JSON 包仓库** `/Users/samxx/trae-ws/ct-json` 内复跑 P-4 探针；只读引用 ct-lang 的 `lib/core` 与 P-4 夹具，未改 CT 语言、编译器、`docs/` 或 `src/`。产物在 gitignore 的 `.ctbuild/p4/`。
>
> 结论：**B1（递归 ADT 布局）通过；B3（retain/release 胶水）主体通过，但整树零泄漏仍有三条未覆盖路径。P-4 判据 2 未通过，暂不进入 parse/emit。**
>
> 全量缺口、历史条目状态与一次性验收命令见 [2026-12-08-ct-json-gap-register.md](2026-12-08-ct-json-gap-register.md)。
>
> **2026-12-09 复审**：ct 1.4.2 + std 0.26.0 下 P-4 判据 2 已转绿（B 整树 0 泄漏），最终结论见 [2026-12-09-p4-closeout-ct-1.4.2.md](2026-12-09-p4-closeout-ct-1.4.2.md)。

## 0. 结论摘要

| # | P-4 判据 | 判定 | 证据 |
| --- | --- | --- | --- |
| 1 | 递归 ADT 生成 C 闭合布局 | **通过** | 递归 `Vec<J>` / `Map<String,J>` 编译、运行、ASan/UBSan 全绿；无 incomplete type |
| 2 | 容器/ADT 级联无泄漏、无双释放 | **不通过（B 整树口径）** | `p_lang27_cascade` 17/17 绿；B 树仍有 3 条路径泄漏，见 §3 |
| 3 | 子树跨文档语义明确 | 契约可写；实现仅部分可用 | ADT 无 `.retain()` 表面方法；`return *p` 可触发 retain，见 §4.1 |
| 4 | `Map` 键深拷贝 / `Str` owner 成本 | 可接受 | 量级沿用 2026-11-24 报告（约 14 ns/键）；本轮未重测 |
| 5 | 产出评估文档 | 满足 | 本文 |

**选择建议**：**仍以 B 为目标方案**（D-007 的值节点模型、原生 `Vec`/`Map`、`Map` 保插入序和 last-wins 都直接匹配 JSON 需求），但必须先由 CT 侧修复 §3 的 R1–R3，并用同一组探针复跑全绿；在那之前不进入 parse/emit。

**若必须在当前工具链零泄漏交付**：只有 A 能过，但需重开 D-007（arena 已被否决），并重做公开面与验收映射。

## 1. 环境与命令

```console
$ ct --version
ct v1.4.0
```

P-4 级联探针（从 ct-lang 只读复制进 JSON 仓库，core 只读软链）：

```console
$ cd /Users/samxx/trae-ws/ct-json
$ TMPDIR=$PWD/.ctbuild/p4/tmp /bin/sh .ctbuild/p4/test/ast/p_lang27_cascade.sh "$(command -v ct)"
```

> macOS 无 LeakSanitizer；泄漏统一用 `leaks --atExit`。该命令需要 task port，沙箱内会报
> `Couldn't get task port`，因此泄漏检查在沙箱外复跑。ASan 统一带 `ASAN_OPTIONS=detect_leaks=0`。

## 2. 判据 1：B1 递归 ADT 布局 —— 通过

探针（跨单元工厂返回 + 嵌套 `Vec`/`Map`）：

```ct
pub enum J {
    JNull(),
    JBool(int b),
    JNum(String lit, int kind, long long i, double d),
    JStr(String s),
    JArr(Vec<J> items),
    JObj(Map<String, J> fields),
}

pub J make_arr(void)
{
    Vec<J> v;
    v.h = 0;
    v.push(J.JStr("a".to_string()));
    v.push(J.JStr("b".to_string()));
    return J.JArr(v);
}

pub J make_obj(Str key)
{
    Map<String, J> m;
    m.h = 0;
    m.put(key, J.JStr("v".to_string()));
    return J.JObj(m);
}
```

生成 C 中 `J` 的布局与胶水均存在：

```c
struct J {
    int tag;
    union { /* JNull / JBool / JNum / JStr / JArr / JObj */ } u;
};
struct J ct_J_retain(struct J *);
void    ct_J_release(struct J *);
```

运行结果：

```console
null=0
str=5
arr=2
obj=1
nested=2
num 1.5 2 7 1.5
numkind=2
replaced=new
vec=3
map=2
done
```

ASan/UBSan stderr 为 0 字节。**判据 1 通过，B1 不再是阻塞项。**

## 3. 判据 2：级联与整树释放 —— 容器通过，ADT 三处失败

### 3.1 `p_lang27_cascade`：17/17 通过

```console
ok   shape: Vec<T> field
ok   shape: Map<K,V> field
ok   shape: nested Vec<Vec<int>> field
ok   shape: Map<String, Vec<int>> field
ok   shape: out-of-range get zero value field
ok   shape: 9 host field releases in declaration order + 1 Option payload
ok   negative shape: explicit impl Drop generates no field glue
ok   shape: explicit impl body still releases the field by hand
ok   shape: Option<Vec<int>> instance glue cascades
ok   regression: String / Box field glue unchanged
ok   regression: Vec<String> field joins the cascade
ok   negative: no use Drop -> no glue
ok   negative: instance glue lives in its owner unit
ok   negative: user template glue lives in the import closure
ok   runtime: element counts, zero handles and out-of-range get
ok   sanitizer: ASan / UBSan clean, same trace
ok   leak check: leaks --atExit reports 0 leaked bytes
OK p_lang27/cascade (glue shape, negative shapes, runtime, ASan/UBSan, leak check)
```

退出 0。容器字段级联（含 `Vec<Vec<int>>`、`Map<String, Vec<int>>`）已经满足 LANG-27。

### 3.2 B3 正面路径：已满足

以下路径在本轮实测中正确，ASan/UBSan 干净：

- 局部 owning ADT 在作用域结束自动 `ct_J_release`；
- `match` 绑定统一 retain 副本，臂尾 release；
- ADT 按值传参在入口 `ct_J_retain`、被调方出口 release；
- 整值局部赋值 `r = make("new")` 先 release 旧值，再写入新值；
- `return *p`（非局部 owning return）会触发 `ct_J_retain`。

因此问题不是“B3 没有落地”，而是 **B3 在三个具体写入/返回位置上没有生成 release**。

### 3.3 R1（阻塞）：工厂直接返回局部容器，泄漏该容器

最小复现：

```ct
pub enum J { JNull(), JStr(String s), JArr(Vec<J> items) }

pub J arr_direct(void)
{
    Vec<J> v;
    v.h = 0;
    v.push(J.JStr("a".to_string()));
    return J.JArr(v);
}
```

生成 C：

```c
struct J ct_arr_direct(void) {
    struct Vec_J v = { 0 };
    v.h = 0;
    struct J _ct_argtmp0 = ((struct J){ .tag = 1, .u = { .JStr = { .s = (ct_Str_to_string(&((struct Str){ "a", (int)(sizeof("a") - 1) }))) } } });
    ct_Vec_J_push(&v, _ct_argtmp0);
    ct_J_release(&_ct_argtmp0);
    struct J _ct_retval8 = ((struct J){ .tag = 2, .u = { .JArr = { .items = (ct_Vec_J_retain(&v)) } } });
    return _ct_retval8;      /* v 的局部引用没有 release */
}
```

`ct_Vec_J_retain(&v)` 把 refs 加到 2；返回值持 1，局部 `v` 的 1 从未 release。

实测：

```console
$ leaks --atExit -- ./b9.bin
Process ...: 3 leaks for 176 total leaked bytes.
```

同一函数改用“中转局部”后自动恢复正确：

```ct
pub J arr_staged(void)
{
    Vec<J> v;
    v.h = 0;
    v.push(J.JStr("a".to_string()));
    J r = J.JArr(v);
    return r;
}
```

```c
    struct J r = ((struct J){ .tag = 2, .u = { .JArr = { .items = (ct_Vec_J_retain(&v)) } } });
    struct J _ct_retval10 = r;
    if (v.h != 0) (void)ct_Vec_J_release(&v);
    return _ct_retval10;
```

```console
# arr_staged 单独运行
Process ...: 0 leaks for 0 total leaked bytes.
```

**影响**：JSON parse 的每个数组/对象工厂都会命中；不改写法就静默泄漏，改了写法就是逐处手工 workaround。`JObj` 已在完整 JSON 形探针中复现，整组探针合计 **35 leaks / 3392 bytes**。

### 3.4 R2（阻塞）：`*p = ...` / `h->v = ...` 不释放旧 owning 值

最小复现：

```ct
pub enum J { JNull(), JStr(String s) }

pub void set_pointer(J *p, Str s)
{
    *p = J.JStr(s.to_string());
}

pub struct Holder { pub J v; } use Drop;

pub void set_field(Holder *h, Str s)
{
    h->v = J.JStr(s.to_string());
}
```

生成 C 均没有旧值 release：

```c
void ct_set_pointer(struct J *p, struct Str s) {
    (*p) = ((struct J){ .tag = 1, .u = { .JStr = { .s = (ct_Str_to_string(&s)) } } });
}

void ct_set_field(struct Holder *h, struct Str s) {
    { h->v = ((struct J){ .tag = 1, .u = { .JStr = { .s = (ct_Str_to_string(&s)) } } }); }
}
```

实测：

```console
$ ./prog_replace.bin
replaced=3
leaks: 1 leak for 32 total leaked bytes     # 旧 String

$ ./prog_field.bin
field done
leaks: 1 leak for 32 total leaked bytes     # 旧 String
```

作为对照，**整值局部赋值是正确的**：

```c
{ struct J _ct_sold11 = r; r = ct_make(((struct Str){ "new", ... })); ct_J_release(&_ct_sold11); }
```

```console
$ ./prog_assign.bin
replaced=3
leaks: 0 leaks for 0 total leaked bytes
```

**影响**：JSON 的就地写 API（`json_set` / 节点替换）若实现为 `*slot = new` 或 `node->field = new`，每次覆写都漏旧 payload；而 ADT 表面没有 `.release()` 可手动补（见 §4.1）。

### 3.5 R3（阻塞）：`use Drop` 宿主中的 ADT 字段不级联

最小复现：

```ct
#include <stdlib.h>

pub enum J { JNull(), JStr(String s) }
pub struct Tree { pub J root; } use Drop;

pub J make(Str s) { return J.JStr(s.to_string()); }

int main(void)
{
    own Tree *t = malloc(sizeof(struct Tree));
    t->root = make("held");
    delete t;
    return 0;
}
```

生成 C：

```c
void ct_Tree_Drop_drop(void *self) {
    struct Tree *_self = self;
    (void)_self;                 /* 空体，root 没有 release */
}
```

实测：

```console
$ leaks --atExit -- ./b7
Process ...: 1 leak for 32 total leaked bytes.
```

**影响**：`JsonTree { JsonNode root; } use Drop` 这类根包装不会释放树。若 B 的根保持为局部 `JsonNode` 值，可绕开；若用 `use Drop` 包装，则必漏。

## 4. 其他实测发现

### 4.1 ADT 没有 `.retain()` / `.release()` 表面方法

```console
$ ct build -I lib prog.ct -o b6
prog.ct:6:1: error: no method 'retain' for type 'struct J'
```

生成头里存在 `ct_J_retain` / `ct_J_release`，但 CT 源码无法直接调用。跨文档共享目前只能用包装函数触发 return-retain：

```ct
pub J share(J *p) { return *p; }   /* 生成 ct_J_retain(&tmp) */
```

该探针本身 0 泄漏（唯一的 1 个 16 字节泄漏来自探针调用 `cstr()`，见 §4.4）。

### 4.2 `Map<String,V>` 用局部 `String` 键仍告警

```ct
String k = "k".to_string();
b->m.put(k.as_str(), n);
```

```console
lib/x.h.ct:14:14: warning: storing a non-immortal 'Str' view; the owner must outlive the container
```

rc=0，不阻塞；改用 `Str` 参数或 `Str` 切片后无告警。

### 4.3 `Str` 返回调用后直接 `.to_string()` 生成非法 C

```ct
pub Str val_of(int j) { ... }

m.put(key_of(j), J.JStr(val_of(j).to_string()));
```

```console
error: cannot take the address of an rvalue of type 'struct Str'
```

生成 `ct_Str_to_string(&ct_val_of(j))`。必须先落局部：

```ct
Str v = val_of(j);
m.put(key_of(j), J.JStr(v.to_string()));
```

这是独立于 P-4 的 codegen 缺陷，建议一并修。

### 4.4 `Str.cstr()` 会分配，调用方负责释放

```c
char *cstr() {
    p = (char *)malloc((size_t)self->len + 1);
    ...
}
```

在 80000 次调用中产生 80000 个 32 字节泄漏。不是编译器 bug，但 JSON 内部取 C 字符串时必须成对释放，或改用 `byte_at` / `print_to` 等不分配入口。

## 5. A 基线（arena + 索引）

### 5.1 构建与运行

`std::arena` 在 `ct v1.4.0` + `ct/std 0.25.0` 下**默认 strict 边界即可构建**，JSON-21 的最小复现不再出现。

同形树：10000 个对象 × 4 字段，键 7 字节、值 13 字节；节点、字符串字节、子索引数组、对象条目全部由 `Arena` 持有，`free_all` 一次性释放。

```console
$ CT_CORE_DIR=<ct-lang>/lib/core ct build -I ~/.ct/pkg/ct/std/0.25.0 prog.ct -o a1
$ /usr/bin/time -l ./a1
bounds=ok
sum=800000 seen=40000 nodes=50001 text=800000
done
        0.24 real
             5128192  maximum resident set size

$ leaks --atExit -- ./a1
Process ...: 0 leaks for 0 total leaked bytes.
```

ASan/UBSan 同样干净。

### 5.2 失败模式

- 越界 index：显式返回 NULL（`bounds=ok`）；
- `free_all` 后访问：ASan `heap-use-after-free`，rc=134：

```console
==ERROR: AddressSanitizer: heap-use-after-free ...
    #1 ... in ct_std_arena_Arena_std_arena_ArenaOps_free_all
SUMMARY: AddressSanitizer: heap-use-after-free
```

## 6. A/B 对比（同规模树）

| 项 | A（arena + 索引） | B（递归 ADT + Vec/Map） |
| --- | --- | --- |
| 峰值 RSS | **5,128,192 B（5.13 MB）** | **5,963,776 B（5.96 MB，+16.3%）** |
| 运行时间 | 0.24 s | 0.26 s |
| `leaks` | 0 | 0（前提：按 §3.3/§3.4 的写法规避） |
| ASan/UBSan | 干净 | 干净 |
| 分配形态 | 4 个大 arena 块 | 每对象约 10+ 次小分配（Vec/Map 句柄、缓冲、键/值 String） |
| 释放 | 一次 `free_all` | 逐节点 refcount；编译器自动插 release |
| 失败模式 | 越界 → NULL；free 后访问 → UAF | 漏 release → 静默泄漏；借用逃逸 → 编译拒绝 |
| 跨文档子树 | 禁止（index 失效） | 可 `return *p` retain 后共享；无 `.retain()` 方法 |

**内存/性能不构成选 A 的理由**：B 的 +16% RSS、+8% 时间在可接受量级。真正的差异在所有权语义与 API。

## 7. 对 JSON API / 释放语义的影响

### 7.1 若继续 B（推荐方向）

1. **构造函数**：R1 修复前，所有返回数组/对象的工厂必须“先中转局部再返回”；不能让局部容器直接出现在 `return J.JArr(v)` 里。
2. **就地写 API**：R2 修复前，`json_set` 不能实现为 `*slot = new` / `node->field = new`；可选：
   - 等 CT 补“字段/指针赋值先 release 旧值”；
   - 或改成整值替换 API（返回新 `JsonNode`，调用方重新绑定变量）。
3. **根包装**：R3 修复前，不要用 `use Drop` 包 ADT 字段；根保持为局部 `JsonNode`，或显式释放。
4. **跨文档**：用 `pub JsonNode json_share(JsonNode *p) { return *p; }`；借用副本不得越过容器生命周期。
5. **键**：`Map<String,JsonNode>` 深拷贝键、保插入序、last-wins，符合需求；插入/查找 O(K²)。
6. **API 形态**：值节点 + 内置容器 + `match` 解构，最贴近 D-007 与 R-D-01/R-D-03；这是 B 相对 A 的核心优势。

### 7.2 若回退 A

1. 释放语义变成文档级 `free_all`，没有逐节点 retain/release；子树不可跨文档存活。
2. 访问 API 返回 index/NULL；越界是定义行为，free 后访问是 UAF。
3. 写操作天然可就地覆盖，无旧值释放问题；但需重开 D-007 并重做公开面。

## 8. 给 CT 组的修复请求与验收

### R1：`return <ADT>{ .field = local_container }` 漏 release 局部容器

- **最小复现**：§3.3 `arr_direct`。
- **现状**：生成 `ct_Vec_J_retain(&v)`，无对应 `ct_Vec_J_release(&v)`；`leaks` 3/176B。
- **期望**：二选一
  1. 视为 move：不 retain，返回值直接接管；
  2. 视为 copy：retain 后，在 return 前 release 局部（与 `arr_staged` 一致）。
- **验收**：`arr_direct` 单跑 `leaks --atExit` 为 0；`p_lang27_cascade` 仍 17/17。

### R2：`*p = ...` / `obj->field = ...` 不释放旧 owning 值

- **最小复现**：§3.4 `set_pointer` / `set_field`。
- **现状**：生成代码只有赋值，无 `release(old)`；各 1 leak/32B。
- **期望**：与整值局部赋值一致——先 retain 右值，保留旧值，写入，再 release 旧值。
- **验收**：`set_pointer`、`set_field` 单跑 `leaks` 均为 0；`r = make("new")` 的现有 0 泄漏不回退。

### R3：`use Drop` 宿主的 ADT 字段不级联

- **最小复现**：§3.5 `Tree`。
- **现状**：`ct_Tree_Drop_drop` 为空体；1 leak/32B。
- **期望**：与 `Vec`/`Map`/`String`/`Box`/`Option` 字段一致，生成 `ct_J_release(&_self->root)`（带零值守卫）。
- **验收**：`delete t` 后 `leaks` 为 0；`p_lang27_cascade` 的字段形状断言仍全绿。

### R4（补充）：ADT retain/release 表面入口

- 现状：`ct_J_retain` / `ct_J_release` 只在生成 C 中，CT 源码不可调用。
- 期望：明确 ADT 的公开 retain 语义；至少让 `return *p` 的隐式 retain 成为文档化契约，供包内实现 `json_share`。

### R5（补充）：`Str` 返回调用直接 `.to_string()` 的 codegen

- 现状：生成 `&ct_val_of(j)`，C 编译报 `cannot take the address of an rvalue`。
- 期望：为返回 `Str` 的调用结果生成临时对象后再取地址。

### R6（记录）：`Map<String,V>.put(local_string.as_str())` 告警

- 现状：rc=0，但告警；`Str` 参数/切片不告警。
- 期望：若键会深拷贝，明确告警是否可消除；否则在 API 文档固定“用 `Str` 参数”写法。

## 9. 产物与边界

- 探针与日志：`/Users/samxx/trae-ws/ct-json/.ctbuild/p4/`（gitignored）。
  - `lang27-cascade.log`：17/17 全量输出；
  - `b1/`：完整 JSON 形 ADT 树（35 leaks / 3392 B）；
  - `b9/`：R1 直接返回 vs 中转局部（3/176B vs 0）；
  - `b3/`：借用编译诊断、整值赋值 0 泄漏、`*p` 覆写 1/32B；
  - `b5/`：字段/指针覆写各 1/32B；
  - `b7/`：`use Drop` 宿主空 Drop，1/32B；
  - `a1/`、`a2/`：A 基线 0 泄漏与 free 后 UAF。
- 未覆盖：
  1. 跨文档 retain 的生命周期压力测试（只验证了 `return *p` 形状）；
  2. 双释放 / refcount 下溢（ADT 无表面 release，无法从 CT 源码构造）；
  3. `Map` 规模 K>4 的时间/内存曲线（本轮只取一个规模点）；
  4. macOS `leaks` 的保守栈扫描会漏报仍被栈引用的新值（b5 的“新值”未计入泄漏数）；
  5. 本报告不改变 D-007 的决策文本；只更新“B 是否已具备实施条件”的证据。
