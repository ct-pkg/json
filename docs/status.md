# 项目状态与基线

- 纳管基线：`ad5f1dc`（规范 1.15.0，历史）
- 现行规范：**2.0.0**（2026-11-29 落库：`methodology/engineering.md` + `methodology/ai-engineering.md` + `spec.py`；受控小节见 `AGENTS.md`）

| 项 | 值 |
| --- | --- |
| 当前版本 | `0.7.0`（落点见 `AGENTS.md` 的 `版本落点`） |
| 当前 phase | **v0-PH-7 已收口**（2026-12-09，`v0.7.0`）；PH-6 已收口（`v0.6.0`） |
| 门禁入口 | `bash tools/check.sh <g0…g9|all>` |
| 消费方式 | `ct get`（store + `ct.lock`，无 `vendor/`）；`ct v1.5.0` + `ct/std 0.28.0`；`src/json.h.ct` 已是 ADT 值节点（D-008） |

## 门禁现状

| 门禁 | 状态 | 说明 |
| --- | --- | --- |
| g0 | 可运行 | `spec.py g0`（受控小节 11 项、两份正文指纹、版本落点）+ session-map + `ct pkg check` |
| g1 | 可运行 | 需求编号、无待定项、phase 卡十项与冻结摘要（无卡时只报 note） |
| g2 | 可运行 | 39 条 R-*、39 个 ACC、38 个导出面符号（33 个函数/方法） |
| g3 | 可运行 | j1/j3/j4/j5/perf_20k 全绿 |
| g4 | 可运行 | 6 snippets + 2 fail 样本；doc-size/anchor/version 绿 |
| g5 | 可运行 | 29 个任务（含 v0-PH-7）、11 条红证、baseline 祖先、门禁负例 |
| g6 | 可运行 | issue 台账：front-matter `status` + `## 台账字段`（编号/状态/写者角色/落点），2.0 八词 |
| g7 | 可运行 | 密钥扫描/清单一致；本平台不支持 `detect_leaks` |
| g8 | 可运行 | 版本移动、phase 冻结、收口 tag（v0-PH-7 已适配） |
| g9 | 可运行 | `spec.py g9`（受控小节指纹 vs `methodology/` 两份正文；节号引用可解析） |

## 任务排期与阻塞（2026-12-02）

| 顺序 | phase | 状态 | 版本 | 范围 |
| --- | --- | --- | --- | --- |
| 1–6 | PH-1…PH-6 | closed | `v0.1.1`…`v0.6.0` | 链式访问、需求基线、写入、解码/编码边界、交付 |
| 7 | v0-PH-7 | closed（`v0.7.0`） | `0.7.0` | 值节点树迁移；T1→T2→T3→T4→T6→T5a→T5b 已完成 |

**当前阻塞（2026-12-09 复核）**

- **v0-PH-7 已收口**：v0.7.0 tag 指向 `9279590`；E-P7-1…E-P7-8 全绿。
- **JSON-4/15/22/23 已 fixed**：消费链 `ct get` + `ct build` + `ct verify` 全通；JSON-23 由“非空树拒绝”修复。
- **JSON-16 open**：`ct get` 默认不带 `@<version>` 的版本选择尚未在 1.5.0 上复测成功（GitHub clone 超时），不当作已证实的 CT 缺陷。
- **JSON-5/6 open**：语言层依赖（链式结果作实参/条件、三级写链），不阻塞本包。
- **JSON-19/21 superseded**：D-007 不采用 arena。
- **上游 JSON-20**：v1.5.0 复核已修复（`Map<String,int>` 键位-only rc=0），条目置 fixed。
- **门禁欠账**：`g3` 缺 `构建测试命令`；`g4` 385 条死链（D-5）；`g8-version` 缺 `docs/version.txt`（W1.3d / g8 提案）。
- **角色**：JSON-3 已在 v1.5.0 复核对齐；JSON-19/21 已按 D-007 置 `superseded`。

退出 2 的检查不计入「通过」：它们缺前置产物，补上前不得宣称门禁全绿。

> **工具链现状（2026-12-09，`ct v1.5.0` + `ct/std 0.28.0`；1.2.1 / 1.2.2 / std 0.21-0.26 适配记录保留在历史段）**：
> 1.5.0 静态调用统一为 `Type::name`；旧 `src/json.h.ct` 的 `Str` 字段、`.data`、`Str` 传 C 函数仍是旧模型问题，
> 由 PH-7 T2 按 D-008 的 ADT 重写解决。`g3`/`g4`/`g7` 仍红。
> 见 `issues/JSON-15.md`、`issues/JSON-20.md`、`issues/JSON-21.md`。
>
> **规范状态（2026-12-02）**：2.0.0 已落库，`g0`/`g9` 转绿；账本 `window: W1`
> （`docs/planning/phase-id-ledger.md`），新 phase 用 `v0-PH-<n>`；PH-1…6 的号段迁移仍属 W1.2。
