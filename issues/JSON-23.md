---
id: JSON-23
status: open
priority: P2
owner: 本包（树释放）
created: 2026-12-09
last-touched: 2026-12-09
block:
evidence: `leaks --atExit` 对 `/tmp/probe_q`：15 leaks / 1248 bytes，主要 `ct_Map_String_json__JsonNode_from`；简单树 `{"a":1}` 为 0 leak
---

# JSON-23 复杂写回后 Map/String 头未完全释放

## 触发条件

连续 decode/encode/json_set 多次后，`JsonTree` 作用域结束时仍有少量
`Map<String,JsonNode>` 头与 `ct_Str_concat` 缓冲未释放。

## 最小复现

```console
$ leaks --atExit -- /tmp/probe_q
Process ...: 15 leaks for 1248 total leaked bytes.
```

简单树 `{"a":1}` 为 0 leak，说明根 drop 基本成立；复杂写回路径需逐段核对。

## 期望行为

`JsonTree` 释放后 0 leak。

## 处置

待 T4 之后的专项修复；本 phase 不阻断 API/测试验收，单独追踪。
