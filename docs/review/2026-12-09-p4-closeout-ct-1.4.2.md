# P-4 存储方案收口（ct 1.4.2 + std 0.26.0，2026-12-09）

> 基线：`ct v1.4.2`、`ct/std 0.26.0`。
>
> 对象：对 `2026-12-08-ct-json-gap-register.md` 的 G/F 全量条目做一次复审；不新增条目，只回填状态。
>
> 结论：**P-4 判据 2 转绿，B 方案通过；可以进入 parse/emit 的存储层实现。**
> G-12/G-13/G-20 仍是 core 侧非阻塞缺口，另有明确使用约束，见 §4。

## 0. 结论摘要

| 项 | 1.4.0 | 1.4.2 复审 |
| --- | --- | --- |
| G-01 工厂返回局部容器泄漏 | 3 leaks / 176 B | **FIXED（SH-143，move）** |
| G-02 指针/字段覆写漏旧值 | 各 1 leak / 32 B | **FIXED（SH-144）** |
| G-03 `use Drop` 直接 ADT 字段 | 1 leak / 32 B | **FIXED（SH-145）** |
| G-11 `Str` 返回调用 `.to_string()` | C 编译错误 | **FIXED（SH-147）** |
| Result 静态泛型工厂 | 未测 | **FIXED（SH-151，1.4.2）** |
| P-4 判据 2（B 整树零泄漏） | 不通过 | **通过：0 leaks，ASan/UBSan 干净** |

CT 在 `docs/reviews/2026-12-08-ct-json-gap-assessment.md` 中已接受 P0，并把其余项拆为 Ct core / JSON 侧 / 文档契约。本文按该口径回填。

## 1. P0 关闭证据

复跑方式：清空每个探针的 `.ctbuild` 后用 1.4.2 重编，`leaks --atExit` 检查；macOS 无 LeakSanitizer。

### G-01：`return J.JArr(v)` 改为 move

```console
$ cd .ctbuild/p4/b9
$ ct build -I lib prog.ct -o b9.142 && leaks --atExit -- ./b9.142
done
Process ...: 0 leaks for 0 total leaked bytes.
```

完整 JSON 形树（`JStr` / `JArr` / `JObj` + 嵌套容器 + `*p` 替换）：

```console
$ cd .ctbuild/p4/b1
$ ct build -I lib prog.ct -o b1.142 && leaks --atExit -- ./b1.142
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
Process ...: 0 leaks for 0 total leaked bytes.
```

1.4.0 同探针为 **35 leaks / 3392 bytes**；现在整树 0。

### G-02：`*p = ...` 与 `h->v = ...` 均先 release 旧值

生成 C（1.4.2）：

```c
void ct_set_pointer(struct J *p, struct Str s) {
    { struct J _ct_sold8 = (*p); (*p) = ...; ct_J_release(&_ct_sold8); }
}
void ct_set_field(struct Holder *h, struct Str s) {
    { struct J _ct_sold7 = h->v; h->v = ...; ct_J_release(&_ct_sold7); }
}
```

```console
$ cd .ctbuild/p4/b3
$ ct build -I lib prog_replace.ct -o replace.142 && leaks --atExit -- ./replace.142
replaced=3
Process ...: 0 leaks for 0 total leaked bytes.

$ cd .ctbuild/p4/b5
$ ct build -I lib prog_ptr.ct -o ptr.142 && leaks --atExit -- ./ptr.142
Process ...: 0 leaks for 0 total leaked bytes.

$ ct build -I lib prog_field_own.ct -o field_own.142 && leaks --atExit -- ./field_own.142
field-own done
done
Process ...: 0 leaks for 0 total leaked bytes.
```

注意：`Holder h;` 这种**普通值局部**不会自动 drop（Drop 只在 `delete`/`own` 路径触发）；所以字段覆写探针要用 `own Holder *` + `delete` 才能完整覆盖“旧值 + 新值”。这不是编译器缺陷，是 CT 的 Drop 触发契约。

### G-03：`use Drop` 直接 ADT 字段级联

```console
$ cd .ctbuild/p4/b7
$ ct build -I lib prog.ct -o b7.142 && leaks --atExit -- ./b7.142
done
Process ...: 0 leaks for 0 total leaked bytes.
```

生成 C 已包含 `ct_J_release(&_self->root)`。`Option<J>` / `Vec<J>` 字段仍为 0 泄漏。

### ASan / UBSan

```console
$ ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1 ./b1.san142
... 全部正常输出 ...
stderr_bytes=0
$ ASAN_OPTIONS=detect_leaks=0 UBSAN_OPTIONS=halt_on_error=1 ./field_own.san142
field-own done
done
stderr_bytes=0
```

`p_lang27_cascade` 在 1.4.2 下仍为 **17/17 + leak check 0**。

## 2. 1.4.2 的 Result 修复（SH-151）

```console
$ cd .ctbuild/p4/regress/result
$ ct build prog.ct -o result.142 && leaks --atExit -- ./result.142
ok=1 len=1
err=1 code=7
Process ...: 0 leaks for 0 total leaked bytes.
```

## 3. 全量状态回填

| ID | 1.4.0 | 1.4.2 | 依据 |
| --- | --- | --- | --- |
| G-01 | OPEN | **FIXED** | SH-143；b9/b1 0 泄漏 |
| G-02 | OPEN | **FIXED** | SH-144；replace/ptr/field_own 0 泄漏 |
| G-03 | OPEN | **FIXED** | SH-145；b7 0 泄漏 |
| G-10 ADT 无 `.retain()` | OPEN | **CLOSED（设计项）** | SH-146：不新增表面方法；`return *p` 是文档化 retain |
| G-11 `Str` rvalue codegen | OPEN | **FIXED** | SH-147；rvalue 探针 rc=0 |
| G-12 NUL 结尾字符串/数字/UTF-8 | OPEN | **PARTIAL** | 见 §4.1 |
| G-13 无 String builder | OPEN | **OPEN（core backlog）** | 见 §4.2 |
| G-14 `Map` 局部键告警 | OPEN | **CLOSED（文档）** | SH-148：误报，不改告警；键用 `Str` |
| G-15 借用契约 | OPEN | **CLOSED（文档）** | package-guide/memory-guide 已写 |
| G-20 `Map` O(K²) | OPEN | **OPEN（core backlog）** | 见 §4.3 |
| G-21 `parse_real` 非 JSON 文法 | JSON-SIDE | **JSON-SIDE** | 见 §4.4 |
| G-22 `ct get` 消费链 | UNKNOWN | **VERIFIED（同形状）** | SH-149：`ct get --index → ct build` rc=0，输出 `hello 42`；JSON 包本身待 PH-7 后复跑 |
| F-01 JSON-22 | FIXED | FIXED | j22a–d rc=0 |
| F-02 JSON-20 | FIXED | FIXED | j20 rc=0 |
| F-03 JSON-21 | FIXED | FIXED | a1 默认 strict rc=0 |
| F-04 B1 递归 ADT | FIXED | FIXED | b1 |
| F-05 `Map.entry(int)` | FIXED | FIXED | entry 0 泄漏 |
| F-06 `Option<ADT>`/`Vec<ADT>` | FIXED | FIXED | opt/vecj 0 泄漏 |
| F-07 Result 工厂 | — | **FIXED** | SH-151；result 0 泄漏 |

## 4. 非阻塞缺口与 JSON 使用约束

### 4.1 G-12：length-aware 部分已到位，数字解析仍走 `char *`

已修（core）：

- `Str.from_char_str(const char *)`、`Str.from_bytes(const char *, int)`；
- `Str.char_len()` / `codepoint_at(i)` / `get(i)` 全部按 `{ptr,len}` 工作；
- `CharStr.to_str(char *)` 可零拷贝转 `Str`。

实测内嵌 NUL：

```console
$ ./strbytes
len=3 cp=3 b1=0
```

仍未修：

- `CharStr.parse_long_long` / `parse_real` 只接受 NUL 结尾 `char *`，`Str` 没有 `parse_*`；
- `String.cstr()` 仍是 `malloc(len+1)`，注释要求 `free(s.cstr())`，但 strict CT 没有 `free` 表面。

JSON 约束（非 P-4 阻塞）：

- 解析数字 token 时，把 `Str` 的字节复制到有界本地 `char` 缓冲并补 NUL，再调用 core `parse_*`；不要用 `cstr()` 走热路径（会逐 token 泄漏）。
- 或等 core 补 `parse_*(Str, ...)` / `cstr_free`；这是 core backlog，不是 std 包。

### 4.2 G-13：无 growable String builder

`String.concat(Str)` 每次新建 String；`String` 字段私有；`Vec<char>` 没有到 `String` 的批量入口。JSON emit 若逐片段 `concat`，大文档 O(n²)。

JSON 约束：

- 小/中文档可先用 `concat`，但必须设置规模上限；
- 大文档 emit 建议等 core 提供 `StringBuilder`（`append(Str)` / `append_byte` / `take()`）；
- 不通过自造 C 缓冲绕过（违反 D-007 / strict 边界）。

### 4.3 G-20：`Map` O(K²)

`Map<String,V>` 是插入序数组 + 线性扫描；K=4 无感，K 千级时线性。JSON 需给对象键数设上限，或等 core 改成哈希/索引。

### 4.4 G-21：JSON 侧数字校验

```console
$ ./parse.142
ll 12x: r=-1 v=0
ll space12: r=0 v=12
ll 12: r=0 v=12
real 1.5x: r=-1 v=0.000
real nan: r=0 v=nan
real 1e999: r=-1 v=0.000000
```

JSON 侧必须：只把纯数字 token 传给 `parse_*`；解析后拒绝 `nan` / `inf` / 前导空白。不是 Ct 缺陷。

### 4.5 G-10 / G-14 / G-15：按 CT 文档执行

- G-10：不新增 `.retain()`/`.release()`；跨文档共享用 `pub JsonNode json_share(JsonNode *p) { return *p; }`（非局部 owning return 自动 retain）。
- G-14：`Map<String,V>` 深拷贝键；局部 `String.as_str()` 的告警是 LANG-22 保守 lint，不改告警；JSON 统一传 `Str`（`.as_str()` / 切片 / `Str` 形参），owner 活过调用即可。
- G-15：`Vec.get` / `Map.get` / `Map.entry` 是借用视图；不得越过容器生命周期；编译器会拒绝明显的“借用后 release 容器”，跨函数逃逸靠包内契约。

## 5. A/B 最终对比

同形树：10000 对象 × 4 字段；A 为 arena + 索引，B 为递归 ADT + `Vec`/`Map`。

| 项 | A | B |
| --- | --- | --- |
| 峰值 RSS | 5,111,808 B（5.11 MB） | 6,012,928 B（6.01 MB，+17.6%） |
| `leaks` | 0 | 0 |
| ASan/UBSan | 干净 | 干净 |
| 释放 | 一次 `free_all` | 逐节点 refcount，编译期自动插 |
| 失败模式 | free 后 UAF；越界 NULL | 已无非预期泄漏；借用逃逸受编译诊断 |
| 跨文档子树 | 禁止 | `return *p` retain 可共享 |
| API 形态 | `(doc, index)` | 值节点 + `match` + 内置容器 |

**判定：B 通过。** 内存 +17.6% 在可接受量级；A 的 single-free 优势不足以抵消 D-007 的 API/原生类型取舍。除非后续出现 B 无法满足的写路径，否则不再回退 A。

## 6. 对 JSON API / 释放语义的最终影响

1. **构造函数**：`return J.JArr(v)` 已是 move，parse 工厂无需手工 staging。
2. **就地写**：`*slot = new` / `node->field = new` 已 release 旧值，`json_set` 可以直接实现。
3. **根对象**：`JsonNode` 局部会自动释放；`JsonTree { JsonNode root; }` 这种**普通值结构体局部**不会自动 drop。根要么保持 bare `JsonNode`，要么用 `own` + `delete`，不要依赖“局部值自动 Drop”。
4. **跨文档共享**：`json_share` 用 `return *p`；不要保存 `Vec.get` / `Map.entry` 的借用视图。
5. **数字 token**：用有界本地缓冲 + core `parse_*`；不要在热路径用 `cstr()`。
6. **emit**：先用 `concat` 并设规模上限；大文档等 core builder。
7. **键**：`Map<String,JsonNode>` 深拷贝键、保插入序、last-wins；局部 `String` 键告警可忽略，推荐 `Str`。

## 7. 复跑命令

```console
# P-4 门禁
$ cd /Users/samxx/trae-ws/ct-json
$ TMPDIR=$PWD/.ctbuild/p4/tmp /bin/sh .ctbuild/p4/test/ast/p_lang27_cascade.sh "$(command -v ct)"
# 期望：17 ok + OK，rc=0

# P0
$ cd .ctbuild/p4/b9 && ct build -I lib prog.ct -o b9.142 && leaks --atExit -- ./b9.142
$ cd ../b1 && ct build -I lib prog.ct -o b1.142 && leaks --atExit -- ./b1.142
$ cd ../b5 && ct build -I lib prog_ptr.ct -o ptr.142 && leaks --atExit -- ./ptr.142
$ CT_C_BOUNDARY=allow ct build -I lib prog_field_own.ct -o field_own.142 && leaks --atExit -- ./field_own.142
$ cd ../b7 && CT_C_BOUNDARY=allow ct build -I lib prog.ct -o b7.142 && leaks --atExit -- ./b7.142
# 期望：全部 0 leaks

# 1.4.2 Result
$ cd ../regress/result && ct build prog.ct -o result.142 && leaks --atExit -- ./result.142
# 期望：0 leaks

# 回归
$ cd ../j20 && ct build -I . p.ct -o p.142 && ./p.142; echo $?
$ cd ../j22a && ct build -I . uf4.ct -o uf4.142 && ./uf4.142; echo $?
$ cd ../j22b && ct build -I . uhs.ct -o uhs.142 && ./uhs.142; echo $?
$ cd ../j22c && ct build -I . uhm.ct -o uhm.142 && ./uhm.142; echo $?
$ cd ../j22d && ct build -I . upnode.ct -o upnode.142 && ./upnode.142; echo $?
# 期望：全部 rc=0
```

原始日志：`.ctbuild/p4/rerun-142.log`、`.ctbuild/p4/lang27-142.log`，以及各探针的 `*.leaks142.log` / `*.san142.err`。

## 8. 边界

1. 本报告只回答“B 的存储/所有权是否已具备实施条件”；不实现 parse/emit。
2. G-12 的数字解析、G-13 的 builder、G-20 的 Map 复杂度仍是 core backlog，不阻塞 P-4，但会影响 parse/emit 的写法与规模上限。
3. G-22 的 `ct get` 只验证了同形状第三方包；JSON 包自身需在 PH-7 迁移后复跑一次。
4. macOS `leaks` 的保守栈扫描可能漏报仍被栈引用的新值；结论以“不可达旧值 + ASan”为准。
