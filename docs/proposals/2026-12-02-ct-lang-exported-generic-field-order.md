# 提案：导出 `.h.ct` 的泛型值字段在生成头中缺完整实例定义

> 致：CT 语言 / 代码生成维护方
> 提出方：项目 A（本提案只落在提出方仓内，未写入目标仓任何文件）
> 依据：跨项目反馈六项格式；受理、编号与排期由目标方决定。

## 1. 现象

在导出 `.h.ct` 的结构体里，按值使用一个**未被预实例化**的泛型实例时，生成头只写前向声明：

```c
struct Vec_String;          /* x.h:18，仅前向 */
struct Holder {
    struct Vec_String v;    /* x.h:20，按值字段需要完整布局 */
};
```

完整定义却被发到同一单元的 `.c`，且在 `#include "x.h"` 之后：

```c
/* x.c */
#include "x.h"
...
struct Vec_String {         /* x.c:20 */
    struct ct_buf *h;
};
```

于是任何包含 `x.h` 的消费方都在 cc 阶段报：

```text
error: field has incomplete type 'struct Vec_String'
note: forward declaration of 'struct Vec_String'
```

同一类型放在普通 `.ct` 单元里可以编译、运行；问题只在**导出头 + 新泛型实例按值字段**的组合。

## 2. 最小复现

### 2.1 最简单：`Vec<String>`（不涉及用户 struct）

```console
$ D=$(mktemp -d); cd "$D"
$ cat > x.h.ct <<'CT'
pub struct Holder { Vec<String> v; } use Drop;
CT
$ cat > u.ct <<'CT'
import x;
int main(void) { Holder h = {}; return h.v.len(); }
CT
$ ct build u.ct -I . -o u; echo $?
```

原始输出：

```text
'cc' -std=c99 -I '.ctbuild' '.ctbuild/Vec.c' '.ctbuild/u.c' '.ctbuild/x.c' '-o' 'u'
In file included from .ctbuild/u.c:3:
.ctbuild/x.h:20:23: error: field has incomplete type 'struct Vec_String'
   20 |     struct Vec_String v;
      |                       ^
.ctbuild/Vec.h:21:8: note: forward declaration of 'struct Vec_String'
1
```

### 2.2 用户 struct 变体

```ct
// x.h.ct
pub struct Foo { int x; }
pub struct Holder { Vec<Foo> v; } use Drop;
```

报 `field has incomplete type 'struct Vec_Foo'`，结构同 2.1。

`Map` 同样：

```ct
pub struct HolderMap { Map<String, Foo> m; } use Drop;   // -> struct Map_String_Foo 不完整
pub struct HolderPtr { Map<String, Foo *> m; } use Drop; // -> struct Map_String_Foo_p 不完整
```

### 2.3 对照（通过）

| 形态 | 结果 | 原因 |
| --- | --- | --- |
| `Vec<int>` 字段 | rc=0 | `Vec_int` 完整定义在生成的 `Vec.h` 中 |
| `Map<int,int>` 字段 | rc=0 | `Map_int_int` 完整定义在 `Vec.h` 中 |
| `Vec<Foo *>` 字段 | rc=0 | `Vec_Foo_p` 完整定义在 `Vec.h` 中 |
| `Map<char *, Foo *>` 字段 | rc=0 | 该键/值组合已在 `Vec.h` 中预实例化 |
| 同一 `Holder` 放普通 `.ct` 单元 | rc=0 | 没有「先 include 导出头、后发实例」的切分 |

所以触发条件不是“用户 struct”本身，而是：**这个泛型实例没有被预生成到共享 `Vec.h`，它的完整定义只出现在单元 `.c` 的使用点之后**。

## 3. 期望行为

以下任一即可解阻：

1. **实例定义先于使用**：把导出结构体字段所需的泛型实例完整定义（`Vec_<T>`、`Map_<K,V>`、`MapEntry_<K,V>`）
   发到使用它的生成头之前——可直接写进 `x.h`，或生成 `Vec_<T>.h` 并由 `x.h` 在声明字段前 include；
2. **实例头与共享头分离**：`Vec.h` 只保留真正共享的预实例化；新实例生成独立头，导出头按依赖顺序 include；
3. 若短期不打算支持，至少在 CT 编译期给出明确诊断（指出“该形态在导出头中不可用”），
   而不是生成一个到 cc 才失败的 C 头。

支持范围应包括：`Vec<UserStruct>`、`Vec<String>`、`Map<String,UserStruct>`、
`Map<String,UserStruct *>`，且保留现有 retain/release glue 语义。

## 4. 影响范围

- 任何“导出结构体 + 泛型容器字段”的数据模型：解析树、AST、配置树、文档模型。
- 本项目因此不能把 `JsonNode` 的 `Vec<JsonNode>` / `Map<String,JsonNode>` 放进导出 `.h.ct`；
  只能退回指针或 `char *` 键，直接破坏值节点与 UTF-8/NUL 键语义。
- 现有绕法都有代价：`Vec<T *>` 可过但 `Map<String,T *>` 仍失败；`Map<char *,T *>` 可过但键语义回退；
  手写容器或 shim 被项目约束禁止。
- 预实例化的 primitive / 指针组合不受影响，因此问题容易被“`Vec<int>` 能过”掩盖。

## 5. 实测版本

| 项 | 值 |
| --- | --- |
| 编译器 | `ct v1.2.2`（`ct --version`） |
| 平台 | macOS（arm64） |
| 标准库 | `ct/std 0.23.0`（本问题在生成层，不依赖 std） |
| 日期 | 2026-12-02 |
| 复现目录 | `mktemp -d` 临时目录，一次性验证物，未入库 |

## 6. 承诺对应

无对应承诺条目（未找到“导出 `.h.ct` 的泛型值字段必须可用”的公开承诺）。

需要目标方核对的一处不一致：生成的 `x.h` 已经把 `Vec_String` 当作完整类型用于字段声明，
但同一次生成又在 `x.c` 里才给出定义；这不是“不支持”，而是生成顺序自相矛盾。

## 7. 边界声明

- 本文件只在提出方仓内；目标仓的 `git diff`、提交路径与 issue 索引没有任何本次写入。
- 是否受理、用什么编号、进哪个阶段，均由目标方决定；本提案不预设。
- 全文用“项目 A”与素名夹具指代，不引用第三方项目名、绝对路径或 issue 编号。
