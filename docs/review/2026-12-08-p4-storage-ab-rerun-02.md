# P4 存储 A/B 复跑（续 1：判据 2）

> 接 [2026-12-08-p4-storage-ab-rerun.md](2026-12-08-p4-storage-ab-rerun.md)。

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

