# 门禁负例红证

> 目的：证明已实现的每道门禁在坏输入上会变红，而不是只报绿。
> 基线：`59e3803e1e10640812e04a266fe3807a7a01a297`（加入 `tools/check.sh` 与负例脚本的提交）
> 环境：macOS，`ct v0.62.0`，负例在 `/tmp` 的 `git archive` 副本里跑；工作树当前产物不参与。

## 复跑命令

```console
$ bash tools/negatives/run.sh
```

## 原始输出（2026-11-16）

```console
red ok g0 tampered block version       gate g0 rc=1 | FAIL 块头与主规范不一致：/tmp/ctjson-neg.eX2lpv/g0/AGENTS.md
red ok g1 version-minor mismatch       gate g1 rc=1 | FAIL g1: /tmp/ctjson-neg.eX2lpv/g1/docs/phases/PH-1/card.md: version-minor must equal 1 (PH-<n>)
red ok g6 illegal status               gate g6 rc=1 | FAIL g6: /tmp/ctjson-neg.eX2lpv/g6/issues/JSON-99.md: illegal status 'bogus' (5.4)
red ok g7 planted secret               gate g7 rc=1 | FAIL g7: secret scan hit
red ok g8 version move without issue   gate g8 rc=1 | FAIL g8: version move check failed
baseline: 59e3803e1e10640812e04a266fe3807a7a01a297
rc=0
```

## 逐条对照

| 用例 | 注入 | 期望 | 实测 |
| --- | --- | --- | --- |
| g0 | 把生成块头 `version=1.15.0` 改成 `1.14.0` | `sync-agents --check` 红 | rc=1，块头不一致 |
| g1 | 放一张 `PH-1` 卡，`version-minor` 写成 2 | 卡头版本与编号不符即红 | rc=1，提示必须等于 1 |
| g6 | 放 `issues/JSON-99.md`，`status: bogus` | 非法状态词即红 | rc=1，提示 5.4 合法集合 |
| g7 | 写入 `AKIA…` 假密钥 | 密钥扫描命中即红 | rc=1，`secret scan hit` |
| g8 | 克隆后把 `ct.pkg` 版本抬到 `0.1.2` 并提交，正文不引用 issue | 版本移动缺 issue 即红 | rc=1，`version move check failed` |

## 未配负例的门禁

| 门禁 | 原因 |
| --- | --- |
| — | g2 / g4 / g5 的负例已在 PH-2/PH-6 接入时补齐，见上方各节与 `tools/negatives/run.sh` |
| g3 | 用例侧失败由 `test/j1_roundtrip.ct` 的 `not ok` 直接触发；本轮未另做注入用例，待 PH-1 的 T-7 红证补齐 |
| g9 | 与 g0 共用块头校验，g0 已覆盖篡改场景；g9 额外校验主规范 sha，负例随 g0 一并生效 |

## 追加：g8 区分 phase 收口与 fix（2026-11-17，JSON-8）

修复前 g8 只有一条版本规则：`ct.pkg` 一变就要求正文引用 issue，导致合法 phase 收口被判红。

```console
$ # 合法 phase 收口（克隆里 0.1.1→0.2.0、PH-2 卡 closed、tag v0.2.0、正文含 PH-2）
commit f8705f6 moves version without an issue reference (V-3)
FAIL g8: version move check failed
$ echo $?
1
```

修复后：

```console
$ # 合法 phase 收口
ok g8 (baseline ad5f1dc, version moves and phase tags valid)
$ echo $?
0
$ bash tools/negatives/run.sh g8
red ok g8 version move without issue   gate g8 rc=1 | FAIL g8: version move check failed
red ok g8 minor without closed card    gate g8 rc=1 | FAIL g8: version move check failed
baseline: 1f0c86b51fa201d0a2429d4934b5618233509468
$ echo $?
0
```

| 用例 | 注入 | 期望 | 实测 |
| --- | --- | --- | --- |
| g8 合法 phase 收口 | 0.1.1→0.2.0，PH-2 closed，tag v0.2.0，正文 PH-2 | 绿 | rc=0 |
| g8 PATCH 移动缺 issue | 0.1.1→0.1.2，正文不引用 issue | 红（V-3） | rc=1 |
| g8 MINOR 移动缺 closed 卡 | 0.1.1→0.2.0，正文含 PH-2，无卡片 | 红（V-1） | rc=1 |

## 追加：g4 与 surface（PH-6）

```console
$ bash tools/negatives/run.sh g4
red ok g4 oversized document           gate g4 rc=1 | FAIL doc-size: ... has 301 lines (max 300)
baseline: e43eaac430e34b6dcc08f85ba9f2628d6a7f9b15
$ echo $?
0
```

## 追加：g2 与 g4（PH-6 收口前）

```console
$ bash tools/negatives/run.sh g2
red ok g2 missing requirement row      gate g2 rc=1 | FAIL g2: acceptance map has 37 R rows, requirements have 38 (one ACC per R-* required)
red ok g2 public symbol unmapped       gate g2 rc=1 | FAIL g2: public symbol json_decode has no ACC mapping in docs/acceptance-map.md
$ echo $?
0
```

## 追加：g5 与 surface（PH-6）

```console
$ bash tools/negatives/run.sh g5
red ok g5 missing task row             gate g5 rc=1 | FAIL g5: missing red proof for PH3-T1
red ok g5 baseline not a commit        gate g5 rc=1 | FAIL g5: PH4-T1: baseline deadbee is not a commit
$ bash tools/negatives/run.sh surface
red ok surface tampered list           rc=1 | FAIL export-surface: public surface drifted; update docs/api-surface.txt
$ echo $?
0
```

## 追加：g1 覆盖 v0-PH 卡、第 8 列与 T<m> 子号（v0-PH-7 定稿前）

```console
$ bash tools/negatives/run.sh g1 g5
red ok g1 version-minor mismatch       gate g1 rc=1 | FAIL g1: .../docs/phases/PH-1/card.md: version-minor must equal 1 (PH-<n>)
red ok g1 v0 card version-minor        gate g1 rc=1 | FAIL g1: .../docs/phases/v0-PH-7/card.md: version-minor must equal 7 (PH-<n>)
red ok g1 task row 9 columns           gate g1 rc=1 | FAIL g1: .../docs/phases/v0-PH-7/card.md: task table invalid
red ok g5 missing task row             gate g5 rc=1 | FAIL g5: missing red proof for PH3-T1
red ok g5 baseline not a commit        gate g5 rc=1 | FAIL g5: PH4-T1: baseline deadbee is not a commit
red ok g5 sub-id baseline not a commit gate g5 rc=1 | FAIL g5: PH7-T5a: baseline deadbee is not a commit
baseline: 7310e4baae0b8c362fff992ad79fb98fa38a140a
$ echo $?
0
```

| 用例 | 注入 | 期望 | 实测 |
| --- | --- | --- | --- |
| g1 v0 卡版本号 | `v0-PH-7` 的 `version-minor` 由 7 改 8 | 红（证明 g1 已扫到 v0 卡） | rc=1，提示必须等于 7 |
| g1 第 9 列 | `T5a` 行在「判据复核」后再加一列 | 红（第 8 列是上限） | rc=1，`task table invalid` |
| g5 子任务号 | 追加 `PH7-T5a` 行，baseline=`deadbee` | 红（证明子号被解析） | rc=1，`PH7-T5a: baseline deadbee is not a commit` |
| g1 旧卡版本号 | `PH-1` 的 `version-minor` 由 1 改 2 | 红 | rc=1，提示必须等于 1 |
| g5 缺红证 / 坏 baseline | 删 `PH3-T1` 行 / 改 `PH4-T1` baseline | 红 | rc=1 |

## 更正（2026-12-02，恢复 `docs/spec/ai-coding-workflow.md`）

`7310e4b` 的删除已回退（`e2379de`）。负例基线不再依赖删除仓库文档：`g1` 的 `TBD` 扫描改为先剥掉行内代码与围栏代码块再匹配，恢复文档里的 `` `TBD` `` 引用不算待定标记，裸 `TBD` 仍红。

```console
$ bash tools/negatives/run.sh g1 g5
red ok g1 version-minor mismatch       gate g1 rc=1 | FAIL g1: .../docs/phases/PH-1/card.md: version-minor must equal 1 (PH-<n>)
red ok g1 v0 card version-minor        gate g1 rc=1 | FAIL g1: .../docs/phases/v0-PH-7/card.md: version-minor must equal 7 (PH-<n>)
red ok g1 task row 9 columns           gate g1 rc=1 | FAIL g1: .../docs/phases/v0-PH-7/card.md: task table invalid
red ok g1 bare TBD                     gate g1 rc=1 | FAIL g1: found TBD outside the generated block
red ok g5 missing task row             gate g5 rc=1 | FAIL g5: missing red proof for PH3-T1
red ok g5 baseline not a commit        gate g5 rc=1 | FAIL g5: PH4-T1: baseline deadbee is not a commit
red ok g5 sub-id baseline not a commit gate g5 rc=1 | FAIL g5: PH7-T5a: baseline deadbee is not a commit
baseline: 56b9ec095fd792c5ba064c69d0a0ef9cbd3fec99
$ echo $?
0
```

| 用例 | 注入 | 期望 | 实测 |
| --- | --- | --- | --- |
| g1 裸 `TBD` | `docs/requirements.md` 追加 `TBD pending marker` | 红 | rc=1，`found TBD` |
| g1 行内代码 `TBD` | 恢复的 `ai-coding-workflow.md` 中仅有 `` `TBD` `` | 不红 | `bash tools/check.sh g1` 绿 |
