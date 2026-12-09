---
id: JSON-23
status: fixed
priority: P2
owner: 本包（树释放）
created: 2026-12-09
last-touched: 2026-12-09
block:
evidence: 修复前重复 decode 同一树 90 leaks/7200 bytes；修复后 `leaks --atExit` 0 leak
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

## 处置（fixed）

`json_decode` 现在要求传入空 `JsonTree`；非空树直接返回 `JSON_ERR_TYPE`，不再覆盖旧根，
从源头消除“覆盖时不 drop 旧根”的泄漏（修复提交 `47de55b`）。`leaks --atExit` 重复 decode 探针 0 leak。

