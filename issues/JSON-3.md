---
id: JSON-3
status: fixed
priority: P3
owner: 语言层（上游 ct 诊断分级）
created: 2026-11-15
last-touched: 2026-12-02
block:
evidence: `ct v1.2.1` 下 `char *` 实参传 `Str` 形参已在 ctc 阶段报 `type mismatch`，rc=1（2026-12-02 复测）；待 REV 复核后关闭。原 2026-11-29 记录基于未发布的 1.2.0 预发布构建。
---

# JSON-3 `char *` 传给 `Str` 形参只报 warning，由 C 层兜底

## 台账字段

| 编号 | JSON-3 |
| 状态 | open |
| 写者角色 | REQ |
| 落点 | src/json.h.ct |

## 触发条件

把 `char *` 实参传给形参类型为 `Str` 的函数。

## 最小复现

```sh
CT_STD_DIR=/Users/samxx/trae-ws/ct-lang/lib/std \
  ct build docs/snippets/fail/char_key.ct -I src -o /tmp/f_char_key
```

## 实际行为（修复前，早期工具链）

CT 先报一条 **warning** 并继续生成 C，随后 cc 报 error：

```console
docs/snippets/fail/char_key.ct:18:17: warning: type mismatch: 'json_member' argument 2: expected 'struct Str', got 'char *'
'cc' -std=c99 -I '.ctbuild' ... -o '/tmp/f_char_key'
docs/snippets/fail/char_key.ct:23:41: error: passing 'char[2]' to parameter of incompatible type 'struct Str'
   23 |     struct JsonRef m = json_member(doc, "k");
      |                                         ^~~
1 error generated.
$ echo $?
1
```

## 期望行为

CT 自己把类型不匹配当 error 终止，不依赖 C 编译器兜底。

## 2026-12-02 `ct v1.2.1` 复核

正式发布的 1.2.1 已把该不匹配改成 ctc 阶段的硬错，期望行为满足：

```console
$ ct --version
ct v1.2.1
$ printf 'void f(Str s) { }\nint main(void) { char *p = "hi"; f(p); return 0; }\n' > p_cstr_to_str.ct
$ ct build p_cstr_to_str.ct -o p_c2s
p_cstr_to_str.ct:2:34: error: type mismatch: 'f' argument 1: expected 'struct Str', got 'char *'
ctc: 1 error(s) generated
$ echo $?
1
```

字符串字面量直接传 `Str` 仍可编译（`f("hi")` rc=0），因此收紧只针对 `char *` 值。
状态保持 `open`，等 REV 按上列输出复核后置 `fix_verified`。

## 本包绕法

无，也不应绕：键只收 `Str` 是裁定结果；这条只影响诊断体验，不影响最终构建结果。

## 复核（ct v1.5.0，2026-12-09）

`ct build` 探针：`char *` 传给 `Str` 形参在 ctc 阶段报
`type mismatch: expected 'struct Str', got 'char *'`，rc=1——期望行为已满足。
证据提交/基线：`9279590`。
