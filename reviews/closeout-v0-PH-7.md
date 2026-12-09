# v0-PH-7 收口报告

- phase：v0-PH-7（CT v1.5.0 值节点树迁移）
- 日期：2026-12-09
- 版本：`0.7.0`（MINOR=7，PATCH=0）
- tag：`v0.7.0`（annotated，指向最终收口提交；此前提前打的同名 tag 已撤销后重打）
- 卡片：[docs/phases/v0-PH-7/card.md](../docs/phases/v0-PH-7/card.md)

## 1. 退出判据

| 判据 | 结果 | 证据 |
| --- | --- | --- |
| E-P7-1 j1 strict 构建/运行 | 通过（43 checks, 0 failures） | §2.1 |
| E-P7-2 j3/j4/j5/perf | 通过（14/13/17 项；perf rc=0） | §2.1 |
| E-P7-3 g3 绿且不构建 `json.ct` | 通过 | §2.2 |
| E-P7-4 无旧特性/C 边界 | 通过 | §2.2 |
| E-P7-5 导出面与文档一致 | 通过（38 符号；g2 绿） | §2.2 |
| E-P7-6 规范门禁 g0/g9 | 通过 | §2.2 |
| E-P7-7 任务逐项 | T1/T2/T5a/T5b 独立提交；T3/T4/T6 与 T2 合并 | §3 |
| E-P7-8 STD 复用 | 通过 | §2.2 |

## 2. 原始输出

### 2.1 测试

```console
$ ct build test/j1_roundtrip.ct -I src -o /tmp/j1 && /tmp/j1
43 checks, 0 failures
all checks passed

$ ct build test/j3_json_set.ct -I src -o /tmp/j3 && /tmp/j3
14 checks, 0 failures
all checks passed

$ ct build test/j4_decode.ct -I src -o /tmp/j4 && /tmp/j4
13 checks, 0 failures
all checks passed

$ ct build test/j5_errors.ct -I src -o /tmp/j5 && /tmp/j5
17 checks, 0 failures
all checks passed

$ ct build test/perf_20k.ct -I src -o /tmp/perf && /tmp/perf
（rc=0）
```

### 2.2 门禁

```console
$ bash tools/check.sh g3
ok g3 (j1_roundtrip, j3/j4/j5/perf_20k, zero warnings)

$ ! grep -q '#include' src/json.h.ct && ! grep -q 'malloc(' src/json.h.ct \
  && ! grep -q 'realloc(' src/json.h.ct && ! grep -q '.data' src/json.h.ct \
  && ! grep -q 'json_retain' src/json.h.ct && ! grep -q 'json_release' src/json.h.ct \
  && test ! -e src/json.shim.h
rc=0

$ bash tools/export-surface.sh
ok export-surface (38 symbols; requires "ct >= 1.5.0")
$ bash tools/check.sh g2
ok g2 (39 R rows, 39 ACC ids, 33 public symbols)

$ python3 spec.py g0 && python3 spec.py g9
ok   g0: 采纳层产物齐全
ok   g9: 规范锚定 ...
```

## 3. 任务与提交

| 任务 | 提交 | 说明 |
| --- | --- | --- |
| T1 | `6fb4faf` | golden 退役，g3 换基线 |
| T2 红证 | `2a3a95b` | 新测试先行；旧 src 构建失败 |
| T2/T3/T4/T6 | `919a8b2` | ADT 值节点、Vec/Map、借用句柄、STD 复用同一重构 |
| T3 红证 | - | `no-test:`：容器替换行为不变，旧/新实现同一行为测试均通过，无真红 |
| T4 红证 | `2a3a95b` | 旧 src 命中 `#include`，E-P7-4 rc=1；新 src rc=0 |
| T6 红证 | - | `no-test:`：旧手写转换器在 v1.5.0 strict C boundary 下无法构建；四组边界由 j1/j4 覆盖 |
| T5a | `59872bd` | 导出面 38 符号 + 验收映射 |
| T5b | `160be6a` | README/snippets 同步 |

> 偏差：T3/T4/T6 与 T2 共用同一 ADT 重构，无法拆成可独立编译的中间态。T4 已在旧 src 上取得
> 判据红证；T3（行为不变的容器替换）与 T6（旧转换器在当前工具链无法构建）按卡 §6 登记
> `no-test:` 并写明原因。最终验收由 E-P7-1/2/4/8 覆盖。

## 4. 版本四项

| 项 | 值 |
| --- | --- |
| 落点互比 | `0.7.0`（ct.pkg / README / spec / snippets applies-to） |
| MINOR 与 phase | `7` ↔ `v0-PH-7` |
| PATCH 与 fix 数 | `0`（本 phase 无 fix） |
| CHANGELOG 与 tag | `0.7.0` ↔ `v0.7.0` |

## 5. 未覆盖

- 本平台 `detect_leaks` 不可用；`leaks --atExit` 抽查：单次 decode/encode/json_set 为 0 leak；
  同一 `JsonTree` 被反复 decode 覆盖时仍有 Map 头泄漏（编译器未在覆盖时 drop 旧根），已立 JSON-23，
  作为 post-phase 单独修复，不冒充本 phase 已解决。
- 未做跨平台/CI/fuzz。
