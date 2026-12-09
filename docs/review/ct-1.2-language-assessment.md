# CT v1.2 语言能力评估：本包可采纳的简化点

> 范围：只评估，不改实现、不改需求、不动版本。
> 实测环境：初测为 `ct v1.2.0` 预发布构建（2026-11-29，macOS；当时 store 只有 `ct/std 0.19.0`，`ct get ct/std` 网络失败）；
> 2026-12-02 在正式发布的 `ct v1.2.1` 上复核，差异见 [ct-1.2-impact-2026-11-30.md](ct-1.2-impact-2026-11-30.md) §十一。
> 方法：最小探针 + 本仓构建复跑；原始命令与输出见 §六。未读 `ct-lang` 仓与语言 changelog（9.8 DB-3），
> “1.2 新特性”一律以本机编译行为为准，不引用未核实的发布说明。

## 一、结论

1. **1.2.1 让「JSON = `Vec` / `Map` + 小值节点」第一次在编译期成立**：`Vec<JsonNode>`、`Map<String,JsonNode>`、
   `push` / `at` / `len` / `entry` 可用；`Map` 保插入序、同键原位更新。与
   [`ct-json-0.1.0-js-style-eval.md`](ct-json-0.1.0-js-style-eval.md) §五“缺的是容器语法”的判断一致，
   该缺口现在关上了（但 `Map<String,V>` 有一个上游发射缺陷，见 `JSON-20`）。
2. **0.1.0 代码不是“改一处 include”就能过**。1.2.1 新增三条字符串规则，本包同时命中：
   `Str` 不能做结构体字段、`.data` 不能用、`Str` 不能传给 C 函数；`Map<Str,…>` 也被拒。
   结论唯一：**存储用 owning `String`，瞬时视图用 `Str`，C 边界用 `cstr()`**。
3. **可删的主要是手写容器与手工生命周期**：`JsonObj` / `JsonArr` 的 `len/cap/keys/vals/index`、两个 `impl Drop`、
   键深拷贝与 `j1_obj_reindex`。粗估 150–200 行（`src/json.h.ct` 共 1,571 行，约 10–13%）。
4. **提案（`JSON-19`）四条设计里三条已可验证为真**（`Vec`/`Map` 内建、`Map` 保序、`Str`/`String` 分层）；
   第四条 `std::arena::Arena` 可验证但受限：`std 0.20.0` 已装，默认 `--c-boundary=strict` 下被 std 包自己的
   `Arena.h.ct:27` 的 `#include` 挡住，加 `--c-boundary=allow` 才能编译（见 `JSON-21`）。
5. **上一版“double 文本没有 std 等价物”的判断不成立**：`std::math::Real.to_str` 已给可往返文本，
   `std::str::CharStr.parse_real` 已给严格 `strtod`（尾随垃圾、`1e999` 都返回 `-1`）。
   补齐这一条后，本包可以做到**零 C 调用、零 shim**；不需要为 double 再写 C。

## 二、能力矩阵（v1.2.1 复核）

| # | 能力 | 实测结果 | 对本包 |
| --- | --- | --- | --- |
| 1 | `Vec<T>` 内建泛型 | 通过；`push` / `at` / `len` 可用，运行 rc=0 | 可替代 `JsonArr` 的手写数组 |
| 2 | `Map<K,V>` 内建泛型，键须 owning | `Map<Str,…>` → `Map key type 'Str' is a borrowed view; use 'String' (owning)` | 现有 `Map<Str,int>` 必须换 `Map<String,…>` |
| 3 | `Map` 顺序语义 | 生成 C 为 `MapEntry` 数组，`put` 未命中追加、命中原位替换 | 正好等于 JSON 对象“首次位置 + 同键 last-wins” |
| 4 | `Map<String,V>` 单独作键类型 | **cc 阶段失败**：`struct String` 只有前置声明（`JSON-20`）；同单元再用一次 `String` 即通过 | 提案核心形态可用，但需绕行，且属上游缺陷 |
| 5 | `String` owning | 可做结构体字段；`as_str()` 取借用视图；`len` / `cstr` / `str_dup_len` 可用 | 替代 `JsonValue.s/lit`、`JsonObj.keys` |
| 6 | `Str` borrowed | 做字段 → `a borrowed 'Str' view cannot be a struct field …`；`.data` → `read-only raw view without a NUL guarantee`；传 C 函数 → `use cstr() at the C boundary` | 现有 3 类写法全部要改（§三） |
| 7 | `impl` 方法 / `map trait` 寄生方法 | 本仓已在用 `impl JsonRef`；std 用 `map trait CStrOps for type char *`；错误文案提示 `as` 可由 inherent 方法或 mapping trait 提供 | `node.as_str()` / `at(i)` 可做成方法面，不必再加 `json_*` 前缀函数 |
| 8 | 泛型函数 / 泛型方法 | `ident<int>(1)` 通过；`pub T as<T>()` 在 `.ct` 报“pub method needs a pub struct in a .h.ct unit”，`p.as<int>()` 报无转换、需映射 trait | `as<T>` 应走映射 trait，不要写成泛型方法 |
| 9 | `.h.ct` 的 C 边界 | `.h.ct` 禁 `#include`；`.m.ct` **不能声明类型或函数**（实测），只能放 `map trait` 映射；空 shim 与“只装 include 的 shim”都不可接受 | 正路是引用 std 封装；shim 必须含 std 无等价物的实际 C 代码（当前只有 double 两个函数） |
| 10 | `use Drop` / `defer` / `own` | 本仓已用 `use Drop`；`defer` / `own` 见 std 文档 | 释放路径可继续简化 |
| 11 | `std::arena::Arena`（std 0.20.0） | `import` 需显式 `-I <std 包根>`；默认 strict 下 `Arena.h.ct:27` 报 `#include` 被禁；加 `--c-boundary=allow` 可编译并运行 | 方案可行，但消费方默认不带 flag，依赖 std 包修边界（`JSON-21`） |
| 12 | 工具链开关 | `--check-level=warn`、`--emit-model`、`--emit-map`、`--diagnostics=json`、`--c-boundary=strict\|allow` | 可接入 `g3`（零告警）与调试；`allow` 是临时绕行，不进包契约 |
| 13 | std 0.20.0 的字符串模块 | `std::str` 的入口是 `CharStr`（0.19 的 `String` 已不在）；`import std::str::CharStr` 编译通过 | 文档与示例按 `CharStr` 写，不要沿用旧名 |
| 14 | `std::math::Real` / `CharStr::parse_real` | `double.to_str` 输出可往返文本（`0.1+0.2` → `0.30000000000000004`，`1/3` → `0.33333333333333331` 读回相等）；`parse_real` 严格：`"1.0x"` 与 `"1e999"` 都返回 `-1`；`DBL_MAX` 文本长 23 字符。依据：std README §4.3 宿主索引（`double → Real`，含 `to_str`）、§6 配方 | double 文本不需要自写 C，也不需要 shim；32 字节缓冲足够 |

## 三、对本包的简化（按收益排序）

| 序 | 改动 | 现状位置 | 1.2.1 写法 | 收益 |
| --- | --- | --- | --- | --- |
| 1 | 存储字符串改 owning | `src/json.h.ct:64-72`（`JsonValue.s/lit` 是 `Str`）、`:85`（`keys` 是 `Str *`） | `String` 字段；读时 `as_str()`；写 C 边界时 `cstr()` | 编译必需；删键深拷贝与手工 `free` |
| 2 | 容器换内建 | `:81-93`（`JsonObj` / `JsonArr`）、`:398-500`（grow/put/push/reindex）、`:119-155`（两个 Drop） | `struct JsonObj { Map<String,JsonNode> m; }` 等，或直接以 `Map` / `Vec` 为节点载荷 | 粗估删 150–200 行 |
| 3 | 对象索引交给 Map | `:86` `Map<Str,int> *index`、`:370` `Map<Str,int> z = {}` | 删 `index` 与 `j1_obj_reindex` | 一套键结构，不再双份维护 |
| 4 | 去 C 库依赖（不建空 shim、不搬 include） | `:21-23` 三个 `#include`、`:255` `malloc`、`:401` `realloc`、`:1069` `strlen`、`:1128` `snprintf`、`:1298` `strtod` | 分配 → `Vec` / `Map` / `String`；长度与键比较 → 内建方法与 `Map` 本身；整数文本 → `std::num`；double 文本 → `std::math::Real.to_str` + `std::str::CharStr.parse_real` | 解 `JSON-15`；全包零 C 调用，**不需要 shim** |
| 5 | 方法面替代前缀函数 | `:97-213` 的 `json_*` 族、`:1424` 已有一个 `impl JsonRef` | 在 `impl JsonRef` 增 `as_str()` / `as_int()` / `at(i)`；跨类型用 mapping trait | 调用点更短，公开面不必继续膨胀 |
| 6 | arena（可选，延后） | `:253` `j1_alloc`、逐节点 `malloc/free`、`refs` 计数 | `std::arena::Arena` + `json_tree_close`（`JSON-19` 提案） | 分配/释放从 O(n) 次降到 1 次；需 std 包先过 strict 边界（`JSON-21`） |

> **约束（用户 2026-11-29）**：shim 文件一定不能为空，里面必须是有实际代码的 C 实现；不能因为 C 边界严格，
> 就把 `#include` 单独做成一个 shim。空 shim 的根因是没引用 std 封装。
> 按上表替换后本包没有 C 调用，**连非空 shim 也不需要**；`.m.ct` 放不了实现，别把“拆 shim”当解法。

**不建议现在做的**：把 `json_retain` / `json_release` 立刻删掉。它们是公开符号（`docs/api-surface.txt` 41 个），
删改要与 `JSON-19` 的 D 记录、R-D-01 改条一起做，否则 `g2` 验收映射先红。

## 四、建议顺序与验收

| 步 | 内容 | 验收命令 | 预期 |
| --- | --- | --- | --- |
| P0 | 已完成：`Vec<JsonNode>` / `Map<String,JsonNode>` / `String` 字段 / std 映射 / `.m.ct` 限制探针 | 见 §六 | 全部有原始输出 |
| P1 | 去 C 依赖：`Vec` / `Map` / `String` + `std::num`，只留 double helper | `ct build test/j1_roundtrip.ct -I src -o /tmp/j1` | 越过 `#include` 与 `Str` 字段两条错误 |
| P2 | `JsonObj` / `JsonArr` 换 `Map<String,JsonNode>` / `Vec<JsonNode>` | `bash tools/check.sh g3` + golden diff | 输出不变、零告警 |
| P3 | 方法面 + arena（等 std `0.20.0` 与 `JSON-20`） | 按 `JSON-19` 提案的 P1–P3 闸门 | 未过闸不开工 |

## 五、阻塞与风险

1. **`JSON-20`（上游，P1）**：`Map<String,V>` 当 `String` 只出现在键位置时漏发 `String.c` / `Str.c`；绕行是“同单元再用一次 `String`”，脆弱，不能写进公开头。
2. **std 0.20.0 的 arena 与 1.2 默认边界冲突**：`std/arena/Arena.h.ct:27` 含 `#include`，默认 `--c-boundary=strict` 拒绝；`--c-boundary=allow` 才过（`JSON-21`）。消费方默认不会带这个 flag，所以 arena 目前只在“本包自己控制构建参数”时可用。
   另更正：上一版写“std 0.20.0 不可得”是**本会话沙箱无外网**所致，用户环境 `ct get std` / `ct get ct/std` 正常；`std 0.20.0` 已在 store。
3. **需求需改条**：`R-D-01`（`docs/requirements.md:139`）、`ADR-0001`、`D-004` 仍写 `JsonObj` / `JsonArr` + 引用计数；本评估不构成改条，按 `JSON-19` 走 `D-<n>`。
4. **公开面破坏**：`JsonValue` 字段类型、`JsonObj` / `JsonArr` 结构、`json_member` / `json_set` 的 `Str` 键参数。0.1.0 未发布，按生成块 §6.5 不因签名变更升 MAJOR，但仍需在 D 记录写迁移与弃用窗口。
5. **`Map` 仍是线性查找**：`put` / `get` 逐个 `memcmp`。`R-A-11`（20k 元素查找）不会因换容器自动变绿。
6. **double 文本的“缺口”已排除**：上一版只查了 `std::num`（只映射 `int` / `long` / `long long` / `char`），漏了 `std::math`。实测 `double.to_str`（`Real`）输出可往返文本，`CharStr::parse_real` 严格（尾随垃圾与溢出都返回 `-1`）。因此不需要提案、不需要 shim；只剩一个使用注意：`to_str` 缓冲不足会静默截断并失去往返保证，编码器固定用 32 字节缓冲即可（double 最长 24 字符）。

## 六、证据（原始输出）

```console
$ ct --version
ct v1.2.1

$ ct build p_vec_push.ct -o p_vp && ./p_vp; echo $?
'cc' -std=c99 -I '.ctbuild' '.ctbuild/Vec.c' '.ctbuild/p_vec_push.c' '-o' 'p_vp'
0

$ ct build p_map_str.ct -o p_ms
p_map_str.ct:7:24: error: Map key type 'Str' is a borrowed view; use 'String' (owning)
$ echo $?
1

$ ct build p_map_string_int.ct -o p_msi
p_map_string_int.ct:18:19: error: field has incomplete type 'struct String'
   18 |     struct String key;
.ctbuild/Vec.h:16:8: note: forward declaration of 'struct String'
$ echo $?
1

$ ct build p_map_with_string_use.ct -o p_mwu && ./p_mwu; echo $?
'cc' -std=c99 -I '.ctbuild' '.ctbuild/Vec.c' '.ctbuild/Str.c' '.ctbuild/String.c' ...
0

$ ct build test/j1_roundtrip.ct -I src --c-boundary=allow -o /tmp/j1
src/json.h.ct:68:9: error: a borrowed 'Str' view cannot be a struct field; store an owning 'String' and call as_str() at the use site
src/json.h.ct:125:32: error: '.data' is a read-only raw view without a NUL guarantee; index it byte by byte or use cstr() at the C boundary
src/json.h.ct:475:10: error: cannot pass a 'Str' handle to C function 'j1_obj_put': use cstr() at the C boundary
$ echo $?
1
```

> 这里用 `--c-boundary=allow` 只为越过 include 规则看下一堵墙，**没有建 shim，也不把 include 搬进 shim**。
> 空 shim / 只装 include 的 shim 都是反模式：shim 必须含 std 没有等价物的实际 C 代码。

```console
$ ct build p_double_tostr.ct -o p_dt     # 未 import std::math::Real
p_double_tostr.ct:1:1: error: no method 'to_str' for type 'double'
$ echo $?
1

$ ct build p_num.h.ct -I ~/.ct/pkg/ct/std/0.20.0 -o p_num && ./p_num; echo $?
'cc' -std=c99 -I '<std>/std/num' -I '.ctbuild' '.ctbuild/p_num.c' '-o' 'p_num'
0

$ ct build main.ct -I src -o main     # src/jsonx.m.ct 内写 pub struct + pub 函数
src/jsonx.m.ct:5:5: error: a .m.ct unit cannot declare a type
src/jsonx.m.ct:9:5: error: a .m.ct unit cannot define a function
$ echo $?
1
```

```console
$ ct build p_impl.m.ct -o /tmp/x
ctc: a .m.ct unit produces no output; import it from a .ct unit
$ ct build p_shim.h.ct -o /tmp/y && /tmp/y; echo $?
'cc' -std=c99 -I '.ctbuild' '.ctbuild/p_shim.c' '-o' '/tmp/y'
0

$ ct build p_generic_fn.ct -o p_gf && ./p_gf; echo $?
0

$ ct build p_generic_method.ct -o p_gm
p_generic_method.ct:14:14: error: no conversion from 'struct P' to 'int'; add an inherent 'as' method on 'struct P', import a mapping trait that declares 'as', or import a mapping unit with a 'map binding' for this pair
$ echo $?
1

$ ct build p_arena.ct -I ~/.ct/pkg/ct/std/0.20.0 -o p_arena
.../std/arena/Arena.h.ct:27:1: error: a strict C boundary forbids '#include'; use .m.ct or <base>.shim.h
$ echo $?
1
$ ct build p_arena.ct -I ~/.ct/pkg/ct/std/0.20.0 --c-boundary=allow -o p_arena
'cc' -std=c99 -I '.ctbuild' '.ctbuild/p_arena.c' '.ctbuild/Arena.c' '-o' 'p_arena'
$ echo $?
0

$ ct build p_import_string.ct -I ~/.ct/pkg/ct/std/0.20.0 -o p_import_string
'cc' -std=c99 -I '<std>/std/str' -I '.ctbuild' ... '-o' 'p_import_string'
$ echo $?
0

$ ct build p_math.ct -I ~/.ct/pkg/ct/std/0.20.0 -o p_math && ./p_math; echo $?
'cc' -std=c99 -I '<std>/std/math' -I '<std>/std/str' -I '<std>/std/num' -I '<std>/std/io' ...
fmt=0.30000000000000004
parse_rc=0
equal=1
trail_rc=-1
range_rc=-1
0

$ ct build p_math2.ct -I ~/.ct/pkg/ct/std/0.20.0 -o p_math2 && ./p_math2; echo $?
third=0.33333333333333331
third_rc=0
third_eq=1
max_len=23
0
```

> `ct get ct/std` 在本会话沙箱内因无外网失败（`network/proxy unreachable`）；该失败不代表包不可得，
> 用户环境已装好 `ct/std 0.20.0`（digest `sha256:60d2e7dd…`）。
> `p_math` 里补上 `import std::math::Real;` 后，`double.to_str` 可用且可往返；`parse_real` 对尾随垃圾与溢出都返回 `-1`。

## 七、未覆盖声明

- 未读 `ct-lang` 仓、未读语言 changelog；“1.2 新特性”只覆盖本报告用到的 14 项。
- 未跑 20k 性能、ASan/LSan、fuzz；`g3` / `g4` / `g7` 仍受 `JSON-15` 影响，本报告不宣称门禁状态变化。
- 探针目录为 `/tmp/probe-json19`，属一次性验证物（9.8 DB-4），未入库。

## 八、方法复盘：为什么会漏掉 `std::math`

**主因是我查错了地方，不是文档缺失。** std README §4.3 的宿主索引已写明 `double → Real`，
并列出“另有 `to_str`（共 39 个）”；§6 配方也有一行“可往返浮点文本 → `std::math`”。这两处我都读过，
但没有把“double 文本”与 `math` 模块对上，默认把它归到 `std::num`。

次级原因是探针设计错：`p_double_tostr.ct` 没有 `import std::math::Real;`，
拿到的 `no method 'to_str' for type 'double'` 只说明“未引入声明模块”，
不能当作“不存在”的证据。负向探针必须先引入声明该方法的模块，否则结论无效。

文档侧仍有三处可改进（次要，不改变上面的主因判断）：

1. `std/num/README.md` 的标题与 §1 只列 `int` / `long` / `long long` / `char`，没有一句
   “`double` / `float` 的文本化见 `std::math`”，按“数字 → 文本”检索的读者会停在 `num`。
2. 编译错误 `no method 'to_str' for type 'double'` 不提示“是否忘了 `import std::math::Real;`”，
   与 `p.as<int>()` 那条会提示 mapping trait 的错误相比，可发现性偏低。
3. `num` 与 `math` 的模块页之间没有交叉链接；顶层配方有，模块页没有。

若要减少同类误判，值得做的是第 1、3 条（文档交叉链接）与第 2 条（错误文案补 import 提示），
而不是重写模块文档。
