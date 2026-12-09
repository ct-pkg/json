# 会话映射

| 日期 | 会话 / 主题 | 产出 |
| --- | --- | --- |
| 2026-11-14 | 需求层梳理（不写实现、不建卡、不改 ct-lang） | [docs/requirements.md](requirements.md) |
| 2026-11-15 | 交付待办登记（包清单 / 构建路径 / import 形态 / 首版发布 / 重构，只登记） | [docs/spec/ct-json-delivery-backlog.md](spec/ct-json-delivery-backlog.md) |
| 2026-11-15 | 交付待办按真实前置重判（B → A → C，前 3 项可开工） | [docs/spec/ct-json-delivery-backlog.md](spec/ct-json-delivery-backlog.md) |
| 2026-11-16 | 工程规范 1.15.0 落库（`ad5f1dc`；历史） | [AGENTS.md](../AGENTS.md) |
| 2026-11-29 | 工程规范 2.0.0 落库（`methodology/` 两份正文 + `spec.py` 受控小节） | [AGENTS.md](../AGENTS.md)、[engineering.md](../methodology/engineering.md) |
| 2026-11-16 | phases / decisions / issues 骨架（`3d2f1ef`） | [docs/phases/](phases/README.md)、[docs/decisions/](decisions/README.md)、[issues/README.md](../issues/README.md) |
| 2026-11-16 | 门禁 g0–g9 接入与负例红证（`59e3803`、`3107b0b`） | [tools/check.sh](../tools/check.sh)、[docs/evidence/gate-negatives.md](evidence/gate-negatives.md) |
| 2026-11-16 | 立项：PH-1（J1 收口）开卡，PH-2…PH-6 排入 roadmap | [docs/phases/PH-1/card.md](phases/PH-1/card.md)、[docs/planning/roadmap.md](planning/roadmap.md) |
| 2026-11-17 | phase 规划评估：补齐门禁接入与 Q 项归属，修正 g7 基线红 | [roadmap.md](planning/roadmap.md)、[status.md](status.md)、[JSON-7](../issues/JSON-7.md) |
| 2026-11-17 | PH-1 收口：J1 链式读回归、样例、规范/README 与台账；tag `v0.1.1` | [reviews/closeout-PH-1.md](../reviews/closeout-PH-1.md)、[PH-1 卡](phases/PH-1/card.md)、[CHANGELOG](../CHANGELOG.md) |
| 2026-11-17 | 开卡 PH-2：需求基线、验收映射、g2 与 Q 项裁定 | [PH-2 卡](phases/PH-2/card.md)、[roadmap](planning/roadmap.md) |
| 2026-11-17 | PH-2 收口：R-*→ACC-* 映射、g2、Q 项裁定、缺口立案；tag `v0.2.0` | [closeout-PH-2.md](../reviews/closeout-PH-2.md)、[acceptance-map.md](acceptance-map.md)、[CHANGELOG](../CHANGELOG.md) |
| 2026-11-17 | 开卡 PH-3：json_set 路径写入 | [PH-3 卡](phases/PH-3/card.md) |
| 2026-11-17 | PH-3 收口：`json_set` 路径写入、55 条夹具、规范 §3.8 / ACC-39；tag `v0.3.0` | [closeout-PH-3.md](../reviews/closeout-PH-3.md)、[j3_json_set.ct](../test/j3_json_set.ct)、[CHANGELOG](../CHANGELOG.md) |
| 2026-11-17 | 开卡 PH-4：严格 UTF-8、实数溢出、BOM、深度/性能复核 | [PH-4 卡](phases/PH-4/card.md) |
| 2026-11-17 | PH-4 收口：strict UTF-8、1e999 溢出、BOM、深度/性能复核；tag `v0.4.0` | [closeout-PH-4.md](../reviews/closeout-PH-4.md)、[decode-bounds.md](evidence/decode-bounds.md) |
| 2026-11-17 | 开卡 PH-5：NaN 编码、错误偏移/行列、文案契约、失败清理 | [PH-5 卡](phases/PH-5/card.md) |
| 2026-11-17 | PH-5 收口：NaN、错误偏移/行列、json_message、JSON-13/14；tag `v0.5.0` | [closeout-PH-5.md](../reviews/closeout-PH-5.md)、[error-contract.md](evidence/error-contract.md) |
| 2026-11-17 | 开卡 PH-6：g4/g5、文档拆分、README、导出面、首版 | [PH-6 卡](phases/PH-6/card.md) |
| 2026-11-17 | PH-6 收口：g4/g5、文档拆分、README、导出面、全门禁绿；tag `v0.6.0` | [closeout-PH-6.md](../reviews/closeout-PH-6.md)、[release-PH-6.md](evidence/release-PH-6.md) |

## v0-PH-7 派工表（待派工）

- 对话：`[ct-json] v0-PH-7 · ct v1.5.0 ADT 值节点树迁移`
- phase：`v0-PH-7`
- 状态：**待派工**（2026-12-09）。前置已解除：JSON-22 已修复，D-008 将 `JsonNode` 改为 ADT；`tasks-sha256` 为 `fa2ba3daf56feaf7ac6feabef4f90397e6f823f7b592fe7f18c0657691356897`（见卡片 §0）。EDITOR 确认后改为「已派工」，**确认前不得开工**。
- 执行顺序：T1 → T2 → T3 → T4 → T6 → T5a → T5b；T1（`tools/check.sh` + golden）与 T2（`src/json.h.ct`）文件不冲突，可并行起步，其余串行。

| 任务 | 对话 | 角色 | phase |
| --- | --- | --- | --- |
| T1 退役 golden 并改写 g3（E-P7-3） | `[ct-json] v0-PH-7 · ct v1.5.0 ADT 值节点树迁移` | DEV | v0-PH-7 |
| T2 JsonNode 值节点（E-P7-1） | `[ct-json] v0-PH-7 · ct v1.5.0 ADT 值节点树迁移` | DEV | v0-PH-7 |
| T3 原生 Map/Vec 容器（E-P7-2） | `[ct-json] v0-PH-7 · ct v1.5.0 ADT 值节点树迁移` | DEV | v0-PH-7 |
| T4 借用句柄与删除 retain/release（E-P7-4） | `[ct-json] v0-PH-7 · ct v1.5.0 ADT 值节点树迁移` | DEV | v0-PH-7 |
| T6 STD 复用，先红证（E-P7-8） | `[ct-json] v0-PH-7 · ct v1.5.0 ADT 值节点树迁移` | DEV | v0-PH-7 |
| T5a 导出面与验收映射（E-P7-5） | `[ct-json] v0-PH-7 · ct v1.5.0 ADT 值节点树迁移` | DEV | v0-PH-7 |
| T5b README 同步树 API（E-P7-5） | `[ct-json] v0-PH-7 · ct v1.5.0 ADT 值节点树迁移` | DEV | v0-PH-7 |
| 2026-12-09 | v0-PH-7 收口：ADT 值节点、JsonTree/JsonRef、STD 复用、golden 退役；`v0.7.0` | [closeout-v0-PH-7.md](../reviews/closeout-v0-PH-7.md) |
