# core String 增长与解析（续）

> 接 [2026-12-09-core-string-growth-and-parse.md](2026-12-09-core-string-growth-and-parse.md)。

## 4. 提案 C：`String.cstr()` 的所有权 bug

### 4.1 现象

`lib/core/String.h.ct:153-163`：

```ct
/* The C-boundary exit: an independent NUL-terminated copy; the caller
 * frees it (`free(s.cstr())`). */
pub char *cstr() {
    p = (char *)malloc((size_t)self->len + 1);
    ...
}
```

它返回的是**独立 malloc 拷贝**，不是 `String` 的 header-backed 指针。`String.release()` 只释放 `ptr - sizeof(ct_str_hdr)`，无法释放这个裸指针。

CT 侧没有 `free` 表面；文档要求调用方 `free`，但普通 CT 代码没有这个入口。

实测：80,000 次 `s.cstr()` 产生 **80,000 leaks / 1,920,000 bytes**（gap register G-12 的 A 探针）。

### 4.2 为什么按 bug 处理

- 默认用法（按文档调用 `cstr()`）每次泄漏 `len+1`；
- 循环/解析场景无界增长；
- `String` 的生命周期管理无法覆盖它；
- 这不是“调用方忘了 free”那么简单：CT 语言本身没有 sanctioned 的释放入口。

对 C 代码来说“caller frees”是合理契约；对 CT 用户来说这是泄漏陷阱。建议按 **bug（P2）** 登记。

### 4.3 建议修复

优先：

```ct
impl String {
    /* 借用视图：返回 self->ptr，不分配；生命周期绑定 String；
       内嵌 NUL 会截断，仅用于 C 边界读取。 */
    pub char *as_cstr();
}
```

- `ptr == 0` 时返回 `""`；
- 不分配、不需要 free；
- 文档明确“不得在 String release/append 后继续使用”。

如果需要独立拷贝：

```ct
pub struct CStr { char *ptr; } use Drop
impl String {
    pub CStr to_cstr();
}
```

- `CStr` 在 `Drop` 中 `free`，调用方不需要手动释放；
- 不在 CT 层暴露 `cstr_free(char *)` 这种自由函数。

`cstr()` 本身：

- 保留给 C 边界，但标注 **C-only**：调用方必须是 C，并且必须 `free`；
- 或在下一个大版本废弃，由 `as_cstr()` / `to_cstr()` 取代；
- 不建议通过新增自由函数来补它的释放。

### 4.4 验收

| 用例 | 期望 |
| --- | --- |
| 80,000 次 `s.as_cstr()` | 0 leaks |
| `String` 存活期内读取 `as_cstr()` | 内容正确 |
| `String` release 后不再使用 | 文档约束；测试不覆盖 UAF 之外的误用 |
| `to_cstr()` 后不手动 free | `CStr` Drop 释放，0 leaks |
| 内嵌 NUL | `as_cstr()` 截断，文档说明；需要长度用 `as_str()` |

## 5. 优先级与排期

| 提案 | 优先级 | 理由 | 建议目标 |
| --- | --- | --- | --- |
| A `String` 增长 | P1 | 大文档 emit 的 O(n²) 是实际性能问题 | 1.4.x / 1.5 |
| B `Str.parse_*` | P2 | JSON 已有有界缓冲规避，但每 token 多一次拷贝 | 1.4.x / 1.5 |
| C `cstr` bug | P2 | 默认用法泄漏，影响面广但可绕开 | 1.4.x / 1.5 |

三项都不阻塞 JSON 当前的 parse/emit 动工；A 会影响大文档性能，B/C 是质量项。

## 6. 需要 CT 裁定的点

1. `ct_str_hdr.aux` 作为 `String.cap` 是否接受？还是新增 `cap` 字段？
2. `append` 失败返回 0（内容不变）是否接受？还是沿用 core 的 abort 风格？
3. 是否需要 `with_capacity`，还是只加 `reserve` + `append`？
4. `Str.parse_*` 的前导空白策略：与 `strtoll` 一致（允许），还是严格要求纯 token？
5. `cstr` 修复走 `as_cstr()` 借用即可，还是同时提供 `CStr` owning 类型？
6. `parse_long_long` 是否保留 C 风格名字，还是提供 `parse_int64` 别名？

## 7. 参考与证据

- `docs/review/2026-12-09-p4-closeout-ct-1.4.2.md`：P-4 收口与 B 方案判定。
- `docs/review/2026-12-08-ct-json-gap-register.md`：G-12/G-13 原始条目与 80,000 次 `cstr()` 泄漏证据。
- `lib/core/String.h.ct:45-53`：`ct_str_hdr` / `String` 布局。
- `lib/core/String.h.ct:87-110`：`concat` 每次新分配。
- `lib/core/String.h.ct:153-163`：`cstr()` 的 malloc 契约。
- `lib/core/CharStr.m.ct:55-58`：`parse_long_long` / `parse_real` 当前只在 `CharStr`。
- `lib/core/Str.h.ct:29-32`、`104-140`：`Str` 字段与已有按长度方法。
