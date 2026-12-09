# 项目状态与基线

- 纳管基线：`ad5f1dc`（规范 1.15.0，历史）
- 现行规范：**2.0.0**（2026-11-29 落库：`methodology/engineering.md` + `methodology/ai-engineering.md` + `spec.py`；受控小节见 `AGENTS.md`）

| 项 | 值 |
| --- | --- |
| 当前版本 | `0.6.1`（落点见 `AGENTS.md` 的 `版本落点`） |
| 当前 phase | **PH-6 已收口**（2026-11-17，`v0.6.0`）；**v0-PH-7 已定稿，待 EDITOR 派工**（目标 `0.7.0`） |
| 门禁入口 | `bash tools/check.sh <g0…g9|all>` |
| 消费方式 | `ct get`（store + `ct.lock`，无 `vendor/`）；`ct v1.5.0` + `ct/std 0.28.0` 下，旧 `src/json.h.ct` 仍断在 `Str` 字段/`.data`/C 边界（JSON-15），T2 按 D-008 重写为 ADT |

## 门禁现状

| 门禁 | 状态 | 说明 |
| --- | --- | --- |
| g0 | 可运行 | `spec.py g0`（受控小节 11 项、两份正文指纹、版本落点）+ session-map + `ct pkg check` |
| g1 | 可运行 | 需求编号、无待定项、phase 卡十项与冻结摘要（无卡时只报 note） |
| g2 | 可运行 | 验收映射 39 条 R-*、39 个 ACC、34 个公开符号；2.0 列 `编号/验收方式/失败判定`；负例删行/删公开符号即红 |
| g3 | 可运行（当前红） | 缺 `构建测试命令`；代码仍受 JSON-15 阻塞 |
| g4 | 可运行（当前红） | `g4-anchors` 385 条存量死链（D-5）；snippets 受 JSON-15 阻塞 |
| g5 | 可运行 | 22 个任务红证登记、baseline 祖先、门禁负例覆盖；2.0 列 `命令/期望结果` |
| g6 | 可运行 | issue 台账：front-matter `status` + `## 台账字段`（编号/状态/写者角色/落点），2.0 八词 |
| g7 | 可运行（当前红） | ASan 构建受 JSON-15 阻塞；本平台不支持 `detect_leaks` |
| g8 | 可运行（部分 skip） | 基线后的版本移动、phase 冻结、收口 tag；缺 `docs/version.txt`，`g8-version` skip |
| g9 | 可运行 | `spec.py g9`（受控小节指纹 vs `methodology/` 两份正文；节号引用可解析） |

## 任务排期与阻塞（2026-12-02）

| 顺序 | phase | 状态 | 版本 | 范围 |
| --- | --- | --- | --- | --- |
| 1–6 | PH-1…PH-6 | closed | `v0.1.1`…`v0.6.0` | 链式访问、需求基线、写入、解码/编码边界、交付 |
| 7 | v0-PH-7 | **open（待 EDITOR 派工）** | 目标 `0.7.0` | 值节点树迁移；T1 golden → T2 值节点 → T3 容器 → T4 借用句柄 → T6 STD → T5 文档 |

**当前阻塞**

- **v0-PH-7 已定稿**：D-007 已裁定并补 `target: v0-PH-7` / `signer`；REQ 已签发，卡片任务/判据冻结哈希有效。
- **代码本体**：旧 `src/json.h.ct` 在 1.5.0 下仍有 `Str` 字段/`.data`/C 边界错误；JSON-15 由 PH-7 T2 按 D-008 的 ADT 模型重写。
- **JSON-22 已解除**：1.4.1/1.5.0 下导出泛型字段可构建；P-4 b1/b9 复跑 rc=0。T2 不再按 `blocked-by: JSON-22` 停红。
- **D-008 已落**：`JsonNode` 改用 `pub enum` + `match`，`JsonTree` 持根值；D-007 判决 1 被修订，其余不变。
- **上游 JSON-20**：`Map<String,V>` 键位-only 仍 rc=1；PH-7 不依赖键位-only，若出现按 `blocked-by` 停在红证。
- **门禁欠账**：`g3` 缺 `构建测试命令`；`g4` 385 条死链（D-5）；`g8-version` 缺 `docs/version.txt`（W1.3d / g8 提案）。
- **角色**：JSON-3 待 REV（D-1）；JSON-19/21 待 REQ 落 `superseded` / 关闭。

退出 2 的检查不计入「通过」：它们缺前置产物，补上前不得宣称门禁全绿。

> **工具链现状（2026-12-09，`ct v1.5.0` + `ct/std 0.28.0`；1.2.1 / 1.2.2 / std 0.21-0.26 适配记录保留在历史段）**：
> 1.5.0 静态调用统一为 `Type::name`；旧 `src/json.h.ct` 的 `Str` 字段、`.data`、`Str` 传 C 函数仍是旧模型问题，
> 由 PH-7 T2 按 D-008 的 ADT 重写解决。`g3`/`g4`/`g7` 仍红。
> 见 `issues/JSON-15.md`、`issues/JSON-20.md`、`issues/JSON-21.md`。
>
> **规范状态（2026-12-02）**：2.0.0 已落库，`g0`/`g9` 转绿；账本 `window: W1`
> （`docs/planning/phase-id-ledger.md`），新 phase 用 `v0-PH-<n>`；PH-1…6 的号段迁移仍属 W1.2。
