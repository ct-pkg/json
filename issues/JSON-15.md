---
id: JSON-15
status: fixed
priority: P0
owner: 上游 ct（ctc/L0）+ 本包登记
created: 2026-11-17
last-touched: 2026-11-22
block: 上游 ctc（L0）不支持泛型声明；等 ct 修或本包做头文件去泛型重构
evidence: v0.63.2；`ct get` 后消费方 `ct build main.ct`（`import json;`）→ `src/json.h.ct:86:8: error: expected a field name`，rc=1
---

# JSON-15 `ct get` 装完后 `ct build` 仍无法 import：ctc L0 拒绝泛型声明

## 台账字段

| 编号 | JSON-15 |
| 状态 | open |
| 写者角色 | REQ |
| 落点 | src/json.h.ct |

## 触发条件

消费方已有 `ct.pkg`，按 store 模型安装并编译一个 `import json;` 的单元。

## 最小复现

```console
$ mkdir /tmp/consumer && cd /tmp/consumer
$ printf 'name = consumer\nversion = 0.1.0\nlicence = MIT\n' > ct.pkg
$ ct get /path/to/ct-json
installed 1 package(s)
$ cat ct.lock
# ct-lock 2
ct/json 0.6.0 dir /path/to/ct-json - src sha256:...
$ cat > main.ct <<'CT'
import json;
int main(void) { return 0; }
CT
$ ct build main.ct -o build
/path/to/store/ct/json/0.6.0/src/json.h.ct:86:8: error: expected a field name
$ echo $?
1
```

GitHub 来源同样复现（`ct get https://github.com/ct-pkg/json@0.6.0` 后 `ct build`）。

## 根因

`src/json.h.ct:86` 的公开结构体字段 `Map<Str, int> *index;`（以及 `Vec` 等泛型声明）
被 ctc（L0）解析为 `expected a field name`。这与 JSON-4 最初记录的上游诊断同源：
`ctc` 不支持带泛型实参的声明；`ct build` 在「包自身工作树内」可用（`-I src` + 包内上下文），
但作为**外部包**被 store 解析时走 ctc，编译失败。

## 期望行为

`ct get` 后消费方 `ct build` 能编译 `import json;`；或 ct 明确报「该包需要 L2 编译器」
并给出可用命令，而不是在包单元内部报字段解析错误。

## 本包绕行

没有不改变公开模型的绕行：

- 仓库内构建（`ct build test/... -I src`）能过，是因为在包自身上下文，不适用于第三方消费方。
- 把 `JsonObj.index` 改成 `void *` 并在实现里转型，可能让公共头避开泛型解析；但需要重构类型与
  所有权，属于新工作项，不在本轮「只改消费方式」范围内。

## 阻塞点

上游 ctc 的泛型声明支持；或本包做「公共头去泛型」重构。二者之前，R-E-01 不能记为已满足。

## 追加：当前工具链连仓库内构建也失败（2026-11-17）

- 实测 `ct --version` = `ct v0.63.2`；`~/.local/bin/ct` 的 mtime 为 2026-11-17 08:04。
- 干净 `git archive v0.4.0` / `v0.5.0` / `HEAD`（3e8fbc0）分别跑
  `ct build test/j1_roundtrip.ct -I src`，全部在 `src/json.h.ct:85/86` 报
  `expected a field name`，rc=1。
- 这些 tag 收口时同一命令是绿的，说明当前二进制/前端行为发生了回归，不是本次
  文档改动或包清单改动引入。
- 影响：`g3`、`g4`（snippets）、`g7`（ASan 构建）与所有消费方 `ct build` 同时红。
- 需要：恢复到用户所说的 `ct v0.62.0`（或能解析泛型声明的 `ct`），或上游修 ctc；
  在此之前不宣称门禁全绿。

## 追加：v0.88.3 复跑（2026-11-22）

`ct v0.88.3` 下同一条命令仍报同一错误，strict C boundary 未放开：

```console
$ ct --version
ct v0.88.3
$ ct build test/j1_roundtrip.ct -I src -o /tmp/probe-json19/j1
src/json.h.ct:21:1: error: a strict C boundary forbids '#include'; use .m.ct or <base>.shim.h
$ echo $?
1
```

另：该版本要求环境提供内置层 `lib/std/Vec.h.ct`（`CT_STD_DIR`），缺失时 `Vec` / `Map` 报
`unresolved generic type`；当时本机 store 只有 `ct/std/0.19.0`，且不含该目录。见 `JSON-19`「P0 探针」。

**包侧正路（2026-11-29）**：不补空 shim，也不把 `#include` 单独搬进 shim。把 `malloc` / `realloc` / `free` /
`strlen` / 键比较换成 `Vec` / `Map` / `String` 与内建方法；整数文本用 `std::num`，double 文本用
`std::math::Real.to_str` 与 `std::str::CharStr.parse_real`。这些覆盖后本包没有 C 调用，**不需要 shim**。
`.m.ct` 不能声明类型或函数，不能当实现容器。依据：`docs/review/ct-1.2-language-assessment.md` §三 #4、§五 #6。

## 追加：v0.65.1 的 strict C boundary（2026-11-18）

当前工具链升级到 `ct v0.65.1` 后，构建错误变成：

```console
$ ct build test/j1_roundtrip.ct -I src
src/json.h.ct:21:1: error: a strict C boundary forbids '#include'; use .m.ct or <base>.shim.h
$ echo $?
1
```

即 `.h.ct` 不能再 `#include`，需要把实现拆到 `.m.ct` 并配 shim；此前的
`expected a field name`（ctc 泛型）被这条新规则取代。干净 v0.4.0/v0.5.0/HEAD
仍全部复现，`g3/g4/g7` 仍红。消费链与仓库自身构建要等该结构改造或上游放宽。

## 处置（0.7.0）

PH-7 T2 按 D-008 把 `JsonNode` 改为 ADT、删除 `#include`/引用计数/C 边界（`919a8b2`）。
`ct v1.5.0` 下 `ct build test/j1_roundtrip.ct -I src` 43 项全绿；tag `v0.7.0` 的
`ct get` + 消费方 `ct build` + `ct verify` 也通。旧 ctc 泛型/严格 C 边界断点不再适用。
