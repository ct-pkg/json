# 提案：core `String` 增长、`Str` 数字解析与 `cstr` 所有权

> 致：`ct` core 维护方
> 提出方：JSON 包（`ct-json`）
> 依据：`ct v1.5.0` + `ct/std 0.28.0` 下 P-4 已通过，B 方案（递归 ADT + `Vec`/`Map`）已选定；本提案只登记剩余的三项基础 API 缺口。
> 状态：待 CT 评审。本文未改动 `ct-lang` 任何文件；受理、编号与排期由 CT 决定。
> 结论：三项均为 **additive**；不新增 `StringBuilder` 类型，不改语言语法/公开 ABI，不改 `parse_real` 的通用语义。
> 语法前提：本文按 `ct v1.5.0` 书写，静态方法调用用 `Type::name(...)`；实例方法仍用 `.name(...)`。v1.4.2 及更早请把 `Type::name` 读作 `Type.name`。

## 1. 背景

JSON 包在 `ct v1.4.2` 下已完成 P-4 存储判定，并在 `ct v1.5.0` 下复跑 b1/b9：

- 递归 ADT 布局、工厂返回、`Vec`/`Map` 嵌套构造、`*p`/字段覆写、`use Drop` 直接 ADT 字段均 0 泄漏；
- `p_lang27_cascade` 17/17，ASan/UBSan 干净；
- 选择 B，不进入 A（arena）；
- v1.5.0 只改静态调用语法与 Arena 内部，ADT/Drop/`Vec`/`Map` 所有权未变；b1/b9 在 1.5.0 下重新构建并运行 rc=0。

剩余两项与字符串基础能力有关：

| 编号 | 问题 | 当前 JSON 规避方式 | 影响 |
| --- | --- | --- | --- |
| G-13 | `String` 只能 `concat`，无原地增长 | 流式 `File.write` + 文档大小上限 | 大文档 `json_dump -> String` 会 O(n²) |
| G-12 | 数字解析只挂在 `CharStr`（`char *`） | 有界 `char` 缓冲拷贝 token | 每 token 多一次拷贝，超长 token 要设上限 |
| G-12b | `String.cstr()` 返回 `malloc` 指针，无 CT 级释放入口 | 不使用 `cstr()` | 默认用法每次调用泄漏 `len+1` |

本提案只处理这三项，不包含：

- 不新增 `StringBuilder` 类型；
- 不把 JSON 文法（`nan`/`inf`/前导空白）塞进 core；
- 不改 `String` 公开布局，不动 `U16String`。

## 2. 提案 A：`String` 的原位增长

### 2.1 现状

`String` 是 owning 句柄：

```ct
pub struct ct_str_hdr { int refs; int aux; }
pub struct String { char *ptr; int len; } use Drop
```

见 `lib/core/String.h.ct:45-53`。

`concat` 每次都 `malloc` 新块并复制两边，见 `lib/core/String.h.ct:87-110`。`String` 没有 `reserve` / `append`，`ptr`/`len` 私有，JSON 无法原地拼装输出。

### 2.2 API

全部为 `String` 的**实例方法**，不是自由函数，也不是新类型：

```ct
impl String {
    pub static String with_capacity(int cap);
    pub int reserve(int cap);
    pub int append(Str s);
    pub int append_byte(int b);
}
```

### 2.3 语义

- `with_capacity(cap)`：返回空内容、容量 ≥ `cap` 的 String；`cap <= 0` 等价空串。
- `reserve(cap)`：保证容量 ≥ `cap`，**不改 `len`、不改内容、不缩容**；返回 1/0。
- `append(s)`：把 `s` 的字节追加到末尾，容量不够自动扩；返回 1/0。
- `append_byte(b)`：追加一个字节（0..255），用于 `{`、`}`、`,`、`"` 等语法字符；返回 1/0。
- 失败（OOM / 长度溢出）：返回 0，String 内容保持不变。
- `refs > 1` 时必须 **COW**：`String b = a; a.append("x")` 后 `b` 不变。
- `refs = -1`（字面量/空串）时：分配新 buffer，再追加。
- `s.append(s.as_str())` 必须正确：源区间落在自己 buffer 内时，先记 offset，或在释放旧 buffer 前复制；重叠用 `memmove`。
- 最大长度受 `int` 限制；检查 `len + add + 1` 溢出和 `INT_MAX - 1`（保留 NUL）。

### 2.4 容量与内部设计

`ct_str_hdr.aux` 目前在 core 内**只写 0、没有读点**（`String.h.ct:78/103/363/402/473`，`utf16/U16String.h.ct:54`）。建议把它作为 `String` 的 `cap`：

- 旧分配 `aux = 0` 视为 `cap = len`，不需要批量改所有分配点；
- `with_capacity` / 扩容时写入真实 `cap`；
- `U16String` 继续写 0，不读 `aux`，不受影响。

如果 CT 认为复用 `aux` 语义不够清晰，也可以新增 `int cap` 字段，但会改 `ct_str_hdr` 布局并影响 `U16String`，不推荐在本轮做。

`ensure` 的概念逻辑：

```text
need = len + add + 1
if need <= 0 or need > INT_MAX: return 0
cap = (h && h->aux >= len) ? h->aux : len
if cap >= need: return 1
newcap = cap ? cap : 32
while newcap < need: newcap = min(newcap * 2, INT_MAX - 1)
if refs > 1: 分配新 header + newcap + 1，复制 len 字节和 NUL，refs=1，aux=newcap，释放旧 header
else if refs == 1: realloc(header, sizeof(hdr) + newcap + 1)，更新 ptr，aux=newcap
else: 分配新 header + newcap + 1，复制 len 字节和 NUL，refs=1，aux=newcap
return 1
```

要点：

- COW 时先分配成功再释放旧 header；失败时旧内容不变。
- `realloc` 失败时旧指针仍有效；返回 0。
- `ct_str_live` 只在新分配/释放时增减；`realloc` 不改变 live 计数。
- `append` 的源 `Str` 可能指向 `self->ptr`：`refs == 1` 时 `realloc` 可能移动，需按 offset 修正；COW 时先复制旧内容，再在旧 buffer 仍存活时复制源。
- `append_byte` 复用同一 `ensure`，写字节后补 NUL。

### 2.5 兼容性

- 纯 additive：现有 `concat`、`slice`、`copy`、`release` 不变；
- 不改 `String` 公开字段/布局；
- 不新增 `StringBuilder` 类型；
- 不影响 `Str` 的只读视图语义。

### 2.6 测试与验收

| 用例 | 期望 |
| --- | --- |
| `String s = String::with_capacity(16); s.append("abc"); s.append_byte('d')` | `s.len()=4`，内容 `abcd` |
| `String a = ...; String b = a; a.append("x")` | `b` 不变（COW） |
| `s.append(s.as_str())` | 内容翻倍，无 UAF/泄漏 |
| `reserve(1024)` 后连续 append | 不再触发扩容 |
| 1 MB JSON emit | 时间随长度近线性，不是 O(n²) |
| 提前 `return` / `release` | 0 leaks |
| `INT_MAX` / OOM | 返回 0，不崩溃，内容不变 |

ASan/UBSan 干净；`leaks --atExit` 为 0。

## 3. 提案 B：`Str` 的数字解析实例方法

### 3.1 现状

`CharStr` 是 `char *` 的寄生方法（`map trait`），已有：

```ct
int parse_long(long *out);
int parse_long_long(long long *out);
int parse_unsigned_long(unsigned long *out);
int parse_real(double *out);
```

见 `lib/core/CharStr.m.ct:55-58`。

`Str` 是 `{const char *ptr; int len;}`（`lib/core/Str.h.ct:29-32`），已经有 `from_bytes` / `char_len` / `codepoint_at` 等按长度的实例方法，但没有数字解析。JSON 只能把 token 复制到 `char buf[N]`，再交给 `CharStr`。

### 3.2 API

```ct
impl Str {
    pub int parse_long_long(long long *out);
    pub int parse_real(double *out);
}

impl String {
    pub int parse_long_long(long long *out);
    pub int parse_real(double *out);
}
```

说明：

- `long long` 是一个完整的 C 类型名，表示 **64 位有符号整数**，不是一个函数里有两个 `long` 参数；`parse_long_long(long long *out)` 只有一个 `out` 参数。
- 不用 `long`：`long` 在 Windows 是 32 位、在 macOS/Linux 通常是 64 位；JSON 整数需要跨平台 64 位，所以用 `long long`。
- `String` 的同名方法只做委托：`self->as_str().parse_*`，不重复实现。
- `char *` 继续用 `CharStr` 的 `map trait` 寄生方法；**不新增自由函数**。

### 3.3 语义

- 返回 1 成功、0 失败；
- 消费整个 token：尾随非数字字符返回 0；
- 前导空白：与现有 `CharStr` 的 `strtoll`/`strtod` 语义保持一致（允许）；JSON tokenizer 保证传入的是纯 token，不依赖这一点；
- 内嵌 `\0`：返回 0（不是合法数字 token）；
- 溢出/下溢：返回 0（与现有 `parse_real("1e999")` 返回 -1 的行为一致）；
- `nan` / `inf`：保持 C 语义，可成功；**JSON 侧统一拒绝非有限值**，不改 core 的通用解析；
- 不做 `cstr()` 拷贝、不产生临时堆分配（可用有界栈缓冲，超长返回 0）。

### 3.4 实现

在 `Str.shim.h` / `Str.h.ct` 增加按长度的 C helper：

```c
int ct_str_parse_long_long(const char *p, int len, long long *out);
int ct_str_parse_real(const char *p, int len, double *out);
```

实现建议：

- 先检查 `len >= 0`、`out != 0`、`memchr(p, 0, len) == NULL`；
- 使用有界临时缓冲（例如 512 字节）复制 token 并补 NUL；`len >= cap` 返回 0；
- `strtoll` / `strtod`，检查 `errno != ERANGE`，并要求 `endptr == tmp + len`；
- `Str.parse_*` 直接调用 helper；`String.parse_*` 委托 `as_str()`。

### 3.5 测试与验收

| 输入 | 期望 |
| --- | --- |
| `"123"` / `"-1"` / `"9223372036854775807"` | 成功 |
| `"12x"` / `""` / `"1 2"` | 失败 |
| `"1e3"` | `parse_real` 成功 |
| `"1e999"` | 失败（溢出） |
| 含内嵌 `\0` 的 `Str` | 失败 |
| 超长 token（≥ 512） | 失败，不分配大临时块 |
| `leaks --atExit` | 0 |


> 续篇：[02](2026-12-09-core-string-growth-and-parse-02.md)。
