# CT ↔ JSON 全量缺口登记（ct v1.4.0 复核，2026-12-08）

> 用途：一次性提交 CT 组评估。本文把 **已修项、仍阻塞项、API/性能缺口、历史条目状态、验收命令** 放在同一份里；后续只按本文 ID 回复，不再逐轮追加。
>
> 环境：`ct v1.4.0`（macOS arm64）；`ct/std` store 含 `0.19.0`、`0.20.0`、`0.21.0`、`0.22.1`、`0.23.0`、`0.25.0`。
>
> 范围：JSON 包仓库 `/Users/samxx/trae-ws/ct-json`。探针在 `.ctbuild/p4/`（gitignored）；未改 CT 语言、编译器、JSON `docs/` 或 `src/`。
>
> 结论：**3 个 P0 仍阻塞（G-01/G-02/G-03）；P1 有 5 个 API/正确性缺口；JSON-20/21/22 与 B1 已在 1.4.0 通过，不要再追。**
>
> **2026-12-09 复审**：ct 1.4.2 + std 0.26.0 已关闭 G-01/G-02/G-03/G-11；最新状态与 P-4 收口见 [2026-12-09-p4-closeout-ct-1.4.2.md](2026-12-09-p4-closeout-ct-1.4.2.md)。本表保留 1.4.0 基线，供对照。

## 0. 状态与优先级

| 状态 | 含义 |
| --- | --- |
| **FIXED** | 1.4.0 实测通过，附命令与结果；无需再修 |
| **OPEN** | 1.4.0 仍复现；需要 CT 修或给语言层结论 |
| **JSON-SIDE** | 不是 CT 缺陷，是 JSON 迁移/校验责任 |
| **UNKNOWN** | 本轮未取到真实消费链证据；需要复测后再定 |

| 优先级 | 含义 |
| --- | --- |
| **P0** | 阻断 JSON parse/emit 或造成静默内存错误 |
| **P1** | 影响正确性/API 可用性/大文档性能，需在 PH-7 前定论 |
| **P2** | 记录项；可在实现中规避或在后续版本处理 |

## 1. 总表

| ID | 优先级 | 状态 | 摘要 | 对 JSON 的影响 |
| --- | --- | --- | --- | --- |
| G-01 | P0 | OPEN | `return J.JArr(local_v)` 漏 release 局部容器 | parse 的数组/对象工厂静默泄漏 |
| G-02 | P0 | OPEN | `*p = ...` / `h->v = ...` 不 release 旧 owning 值 | `json_set` 就地写漏旧 payload |
| G-03 | P0 | OPEN | `use Drop` 宿主的**直接 ADT 字段**不级联 | `JsonTree { JsonNode root; }` 漏整棵树 |
| G-10 | P1 | OPEN | ADT 无公开 `.retain()` / `.release()` | 跨文档子树共享只能用隐式 `return *p` |
| G-11 | P1 | OPEN | `Str` 返回调用直接 `.to_string()` 生成非法 C | 工厂/辅助函数链式调用需额外中转变量 |
| G-12 | P1 | OPEN | STD 字符串/数字/UTF-8 接口只接受 NUL 结尾 `char *`；`cstr()` 分配无释放面 | JSON 数字 token、含 `\u0000` 的字符串无法零泄漏处理 |
| G-13 | P1 | OPEN | 无 growable `String` builder；`concat` 每次新分配 | emit 大文档 O(n²) |
| G-14 | P1 | OPEN | `Map.put(local_string.as_str())` 误报告警 | 运行安全，但写法被错误警告 |
| G-15 | P1 | OPEN | `Vec.get` / `Map.get` / `Map.entry` 的借用契约未文档化 | 跨容器生命周期保存会 UAF；需固定 API 契约 |
| G-20 | P2 | OPEN | `Map` 插入/查找 O(K²) | 大对象（K 千级）性能 |
| G-21 | P2 | JSON-SIDE | `parse_real` 接受 `nan`/前导空白；拒绝溢出/尾随 | JSON 侧需补非有限值与 token 边界校验 |
| G-22 | P2 | UNKNOWN | JSON-15（ctc L0 泛型 / `ct get` 消费链） | 需用真实 `ct get` 复测 |
| F-01 | — | FIXED | JSON-22：`.h.ct` 导出泛型字段顺序 | PH-7 T2 解阻 |
| F-02 | — | FIXED | JSON-20：`Map<String,V>` 键位-only 漏发 `String` 单元 | `Map<String,JsonNode>` 可编译 |
| F-03 | — | FIXED | JSON-21：`std::arena` 默认 strict 可构建 | A 方案技术可用（但 D-007 不采用） |
| F-04 | — | FIXED | B1：递归 ADT 布局闭合 | `Vec<J>` / `Map<String,J>` 可作字段/payload |
| F-05 | — | FIXED | `Map.entry(int)` 已存在且 0 泄漏 | `json_obj_key_at` 无需 `foreach` 计数 |
| F-06 | — | FIXED | `Option<ADT>` / `Vec<ADT>` 字段级联 | 除直接 ADT 字段外，包装容器可正常释放 |

## 2. P0 阻塞

### G-01 `return <ADT>{ .field = local_container }` 漏 release 局部容器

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
    struct J _ct_argtmp0 = ...;
    ct_Vec_J_push(&v, _ct_argtmp0);
    ct_J_release(&_ct_argtmp0);
    struct J _ct_retval8 = ((struct J){ .tag = 2, .u = { .JArr = { .items = (ct_Vec_J_retain(&v)) } } });
    return _ct_retval8;      /* v 的局部引用没有 release */
}
```

实测：

```console
$ leaks --atExit -- ./b9.bin
Process ...: 3 leaks for 176 total leaked bytes.
```

完整 JSON 形探针（多个工厂 + `Map` 键 + `*p` 替换）合计 **35 leaks / 3392 bytes**。

对照：改成先落局部再返回，**0 leaks**：

```ct
J r = J.JArr(v);
return r;
```

```c
struct J r = ...;
struct J _ct_retval10 = r;
if (v.h != 0) (void)ct_Vec_J_release(&v);
return _ct_retval10;
```

期望：二选一——视为 move（不 retain）或视为 copy（retain 后 release 局部）。验收：`arr_direct` 单跑 `leaks` 为 0，`p_lang27_cascade` 仍 17/17。

### G-02 `*p = ...` / `obj->field = ...` 不释放旧 owning 值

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

生成 C 均无旧值 release：

```c
void ct_set_pointer(struct J *p, struct Str s) {
    (*p) = ((struct J){ .tag = 1, .u = { .JStr = { .s = (ct_Str_to_string(&s)) } } });
}
void ct_set_field(struct Holder *h, struct Str s) {
    { h->v = ((struct J){ .tag = 1, .u = { .JStr = { .s = (ct_Str_to_string(&s)) } } }); }
}
```

实测各 **1 leak / 32 bytes**。对照：整值局部赋值 `r = make("new")` 正确，**0 leaks**：

```c
{ struct J _ct_sold11 = r; r = ct_make(...); ct_J_release(&_ct_sold11); }
```

期望：与整值局部赋值一致——先 retain 右值，保留旧值，写入，再 release 旧值。验收：`set_pointer`、`set_field` 单跑 `leaks` 均为 0。

### G-03 `use Drop` 宿主的直接 ADT 字段不级联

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

实测：**1 leak / 32 bytes**。

**范围收窄**：不是所有 ADT 字段都坏。以下已实测 0 泄漏：

- `struct H { Vec<J> v; } use Drop;` → `ct_Vec_J_release(&_self->v)`，容器元素递归释放；
- `struct Holder { Option<J> opt; } use Drop;` → `ct_Option_J_Drop_drop(&_self->opt)`。

只有**直接按值**的 `J root;` 字段漏。期望：生成 `ct_J_release(&_self->root)`（带零值守卫）。验收：`delete t` 后 `leaks` 为 0。

## 3. P1 重要缺口

### G-10 ADT 没有公开的 `.retain()` / `.release()`

```console
prog.ct:6:1: error: no method 'retain' for type 'struct J'
```

生成头存在 `ct_J_retain` / `ct_J_release`，但 CT 源码不可调用。跨文档共享目前只能靠：

```ct
pub J share(J *p) { return *p; }   /* 非局部 owning return 会生成 ct_J_retain */
```

实测该包装 0 泄漏。期望：明确 ADT retain 的公开入口，或把 `return *p` 的隐式 retain 写成正式契约；否则 `json_share` 只能依赖隐式规则。

### G-11 `Str` 返回调用直接 `.to_string()` 生成非法 C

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

期望：为返回 `Str` 的调用结果生成临时对象后再取地址。

### G-12 STD 的字符串/数字/UTF-8 接口只接受 NUL 结尾 `char *`

现状：

- `CharStr.parse_long_long(char *, long long *)`、`parse_real(char *, double *)` 只接受 `char *`；
- `Utf8Ops.decode` / `count_codepoints` / `encode` 的宿主是 `char *`，没有长度参数；
- `Str` 是 `{const char *ptr; int len;}`，可以含内嵌 `\0`；
- 桥接只能 `Str.to_string().cstr()`，而 `cstr()` 内部 `malloc(len+1)`，CT 表面没有释放入口（只有 `String.release`，但 `cstr()` 返回的是无 header 的裸指针）。

实测后果：

- A 探针最初用 `s.cstr()` 取字节，80000 次调用产生 **80000 leaks / 1,920,000 bytes**；改用 `s.byte_at(j)` 后 0 泄漏。
- JSON 数字 token 要从 `Str` 切片解析；含 `\u0000` 的字符串要按长度校验 UTF-8。当前两者都要经过 `cstr()`，即“每 token 一次泄漏”或退回 C 边界。

期望（任一）：

1. 增加按长度的入口：`parse_long_long(Str, long long *)`、`parse_real(Str, double *)`、`Utf8Ops.decode(Str, int off, int *)`、`count_codepoints(Str)`；
2. 或提供 `cstr_free` / 借用式 NUL 视图，明确 `cstr()` 的所有权；
3. 或把 `Str` 直接作为 `CharStr` / `Utf8Ops` 的宿主之一。

验收：用含内嵌 `\0`、尾随字节、非 ASCII 的 `Str` 切片完成解析/校验，`leaks` 为 0，且不引入 C 边界。

### G-13 没有 growable `String` builder

- `String` 只有 `concat(Str)`，每次返回**新分配**的 String；
- `String` 的 `ptr`/`len` 不是 `pub`，无法原地写；
- `Vec<char>` 没有到 `String` / `char *` 的批量转换入口。

影响：JSON emit 若按片段 `out = out.concat(piece)`，复杂度 O(n²)；若自建 `Vec<char>` 再转换，又缺转换 API。期望：提供 `StringBuilder`（`append(Str)` / `append_byte` / `take()`）或 `String` 的 `reserve` + `append`。验收：1 MB 文档 emit 时间随长度近线性，无每片段分配。

### G-14 `Map.put(local_string.as_str())` 误报告警

```ct
String k = "k".to_string();
b->m.put(k.as_str(), n);
```

```console
warning: storing a non-immortal 'Str' view; the owner must outlive the container
```

实测：`k` 离开作用域后，用 `"k"` 再查仍命中，ASan/UBSan 干净、0 泄漏。`Map<String,V>::put` 已深拷贝键（`String.h.ct` 的 `impl<V> Map<String,V>` 块）。期望：当键类型是 `String` 且 `put` 深拷贝时，取消该误报；或明确告警只针对 `Map<Str,V>`。

### G-15 借用视图契约

- `Vec.get` / `Map.get` 返回浅拷贝/借用；
- `Map.entry(i)` 返回 `MapEntry{key,value}` 浅拷贝；
- 实测 `Vec.get` 后在容器 `release` 前被编译器拒绝：
  ```console
  error: a borrowed view is invalidated by a later mutation of its container; copy it with retain() first
  ```
- 但跨函数保存、`MapEntry.value` 跨 `Map.release` 的路径没有覆盖。

期望：在语言文档固定“`get`/`entry` 结果是借用视图，不得越过容器生命周期；需要持有请显式 retain/copy”，并给出正/负例。

## 4. P2 记录

### G-20 `Map` 插入/查找 O(K²)

`Map<String,V>` 是插入序数组 + 线性扫描；K=4 时无感，K 千级时每对象约 0.5 ms 量级。A 若同样使用 `Map` 也承担；若 A 用 arena 键数组则可避开。不构成 A/B 的否决项，但 JSON 大对象需要知道上界。

### G-21 `parse_real` 不是 JSON 文法

```console
ll 12x: r=-1 v=0
ll space12: r=0 v=12
real 1.5x: r=-1 v=0.000
real nan: r=0 v=nan
real 1e999: r=-1 v=0.000000
```

结论：尾随垃圾/溢出会拒绝；`nan` 与前导空白会接受。JSON 侧必须：token 化后只传纯数字切片；解析后检查 `is_nan` / `is_infinite`。这是 **JSON-SIDE**，不是 CT 缺陷。

### G-22 JSON-15（ctc L0 / `ct get` 消费链）

历史记录是 `ct v0.63.2` 下 `ct get` 后 `ct build` 走 ctc L0，泛型声明报 `expected a field name`。本轮 L2 `ct build -I` 对泛型/导出 ADT 均通过，但**没有复测真实 `ct get` 安装链**。需要 CT 用当前 1.4.0 跑一次：

```console
$ ct get <json-pkg>          # 安装到 store
$ cd <consumer> && ct build main.ct -o build
```

若仍走 L0，请明确“该包需要 L2”或修 L0；若已走 L2，请回复关闭。

## 5. 已在 1.4.0 修复/通过（不要再追）

| 条目 | 复跑命令 | 结果 |
| --- | --- | --- |
| **JSON-22** `.h.ct` 导出泛型字段顺序 | `ct build -I . uf4.ct`（`Vec<Foo4>`） | **rc=0** |
| 同上 `Vec<String>` | `ct build -I . uhs.ct` | **rc=0** |
| 同上 `Map<String,int>` 字段 | `ct build -I . uhm.ct` | **rc=0** |
| 同上 `Map<String,PNode *>` | `ct build -I . upnode.ct` | **rc=0** |
| **JSON-20** `Map<String,V>` 键位-only | `ct build p.ct`（仅 `Map<String,int>` + `"k".as_str()`） | **rc=0**，运行 0 |
| **JSON-21** `std::arena` | `ct build -I std/0.25.0 prog.ct`（默认 strict） | **rc=0**，0 泄漏 |
| **B1** 递归 ADT 布局 | b1 探针 | 编译/运行/ASan/UBSan 全绿 |
| **F-05** `Map.entry(int)` | `MapEntry<String,J> e = m.entry(0)` | key=1/value=1，0 泄漏 |
| **F-06** `Option<ADT>` / `Vec<ADT>` 级联 | opt / vecj 探针 | 均 0 泄漏 |

结论：这六项不需要 CT 再投入；如果 CT 的待办里还挂着 JSON-20/21/22，请按本表关闭或改为“已修，待包侧复跑”。

## 6. JSON 侧迁移债（不是 CT 缺陷）

- 旧 `src/json.h.ct` 仍有 `#include`、`.data`、旧 `Str` 字段写法；这是 PH-7/D-007 的迁移工作，不是 CT 回归。
- JSON-15 的“消费链”需在迁移后用真实 `ct get` 复测（G-22）。
- `json_obj_key_at` 原先用 `foreach` 计数，是为绕开 `Map` 无下标；1.4.0 已有 `entry(int)`，迁移时应直接改用，不再保留绕行。

## 7. 一次性验收清单

CT 修完后，请用同一组命令复跑；全部满足才算关闭：

```console
# 1) 容器级联基线
$ cd /Users/samxx/trae-ws/ct-json
$ TMPDIR=$PWD/.ctbuild/p4/tmp /bin/sh .ctbuild/p4/test/ast/p_lang27_cascade.sh "$(command -v ct)"
# 期望：17 ok + OK，退出 0

# 2) G-01：直接返回局部容器
$ cd .ctbuild/p4/b9 && ct build -I lib prog.ct -o b9 && leaks --atExit -- ./b9
# 期望：0 leaks

# 3) G-02：指针/字段覆写
$ cd ../b5 && ct build -I lib prog.ct -o b5 && leaks --atExit -- ./b5
# 期望：0 leaks

# 4) G-03：use Drop 直接 ADT 字段
$ cd ../b7 && ct build -I lib prog.ct -o b7 && leaks --atExit -- ./b7
# 期望：0 leaks

# 5) JSON-20/22 回归
$ cd ../regress/j20 && ct build -I . p.ct -o p && ./p; echo $?
$ cd ../j22a && ct build -I . uf4.ct -o uf4 && ./uf4; echo $?
$ cd ../j22b && ct build -I . uhs.ct -o uhs && ./uhs; echo $?
$ cd ../j22c && ct build -I . uhm.ct -o uhm && ./uhm; echo $?
$ cd ../j22d && ct build -I . upnode.ct -o upnode && ./upnode; echo $?
# 期望：全部 rc=0

# 6) ASan/UBSan（所有正例）
$ cc -std=c99 -fsanitize=address,undefined -fno-omit-frame-pointer -g ...
# 期望：stderr 0 字节，退出 0
```

完整日志与源码在 `/Users/samxx/trae-ws/ct-json/.ctbuild/p4/`；P-4 的 A/B 细节见 [2026-12-08-p4-storage-ab-rerun.md](2026-12-08-p4-storage-ab-rerun.md)。

## 8. 边界与未覆盖

1. 跨文档 retain 只验证了 `return *p` 形状，没有做生命周期压力测试。
2. 双释放 / refcount 下溢无法从 CT 源码构造（ADT 无公开 release）。
3. `Map` 只测了 K=4；K 千级的曲线未测。
4. macOS `leaks` 用保守栈扫描，仍被栈引用的新值可能不计入 leak 数；本轮结论以“不可达旧值”与 ASan 为准。
5. 本清单不改变 D-007 的决策文本；只回答“1.4.0 还差什么才能做 B”。
