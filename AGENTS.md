## 0. 方法论（跨项目，必须遵守）

- 规范：`methodology/engineering.md`（工程份）+ `methodology/ai-engineering.md`（AI 份），随附 `spec.py` 为唯一判据脚本。
- 加载顺序：本节 > 工程份 > AI 份 > 本项目其余章节；冲突取更严者。
- 本项目只能加严；放宽必须写 `deviation:` 并由用户签字（日期 + 理由）。
- 受控小节由 `python3 spec.py stamp --root .` 写入，不得手改小节内任何字符；一致性用 `verify` 校验。

<!-- spec:begin version=2.0.0 sha256=e7fd96c8f2aaf0c0 -->
| 字段 | 值 |
| --- | --- |
| 采用版本 | `2.0.0` |
| 工程份指纹 | `sha256:e7fd96c8f2aaf0c0f8bb278f472bc3268625136fe29ba7f213e4b079f14ef666` |
| AI 份指纹 | `sha256:76e5ed80a848908c05166a09c6dddadb380550622ab8e018fc6fd48fbee2b15b` |
| 工程份路径 | `methodology/engineering.md` |
| AI 份路径 | `methodology/ai-engineering.md` |
| 项目专属要求 | `只用 ct v1.2.2 原生特性；STD 已有能力必须复用（num/math/utf8/CharStr），不自造；禁止旧写法、兼容层与 workaround` |
| 验收映射文件 | `docs/acceptance-map.md` |
| 测试自证文件 | `docs/evidence/red-proofs.md` |
| 问题目录 | `issues` |
| 公共路径 | `（无）` |
| spec.py 路径 | `spec.py` |
<!-- spec:end -->

### 0.1 本项目实例化

| 项 | 值 |
| --- | --- |
| 对话清单 | 需求池 / 技术池 / 评审三类常驻对话；phase 对话按 A.9.3 命名：`[ct-json] J<n> · <目标一句话>` |
| 任务-对话映射 | [docs/session-map.md](docs/session-map.md) |
| 门禁入口 | `bash tools/check.sh <g0…g9\|all>`（g0–g9 全部可运行；`all` 另含 `surface`，见 [docs/status.md](docs/status.md)） |
| 文档 snippet | [docs/snippets/](docs/snippets/README.md)（首个可运行示例已收口） |
| Issue 台账 | [issues/](issues/)（前缀 `JSON-<n>`，当前 22 条） |
| 决策记录 | [docs/decisions/](docs/decisions/README.md)（规范 `D-<n>`，唯一新增入口）；历史：[DECISIONS.md](DECISIONS.md)、[docs/adr/](docs/adr/) 只读；需求层裁定见 [docs/requirements.md](docs/requirements.md) |
| 版本落点 | `v0.6.1` |
| 版本声明位置 | `ct.pkg#version`；`README.md` 的「版本」行；`README.md`、`docs/spec/ct-json-0.1.0.md`、`docs/snippets/README.md` 的 `applies-to` |
| 偏离项 | 无（见 0.3） |

### 0.2 话术路由

| 触发话术（用户或角色说） | 动作 | 产物 |
| --- | --- | --- |
| "开个新 phase" / "开始 PH-<n>"（历史别名 `J<n>`） | 先出卡再开工：`card-contract: 1`、退出判据、任务清单、`version-minor` 写进卡片 | `docs/phases/PH-<n>/card.md`、`docs/planning/roadmap.md`、`docs/session-map.md` |
| "现在你是 <角色>" / 切换角色 | 先落 handoff，再按新角色落笔 | `handoff/<id>.md` |
| "打 tag" / "发版" / "建远端" | phase tag 随收口自动创建并推送（E.6.7 V-7）；分支推送与对外发布只出提案，等用户显式指令 | tag / 远端提案、发布清单 |
| "放宽一下" / "跳过门禁" | 拒绝；改走 `deviation:` 或先改主规范（S7） | `deviation:` 条目 + 用户签字 |
| "先这样" / "算历史遗留" | 不接；按 E.6.7 V-6 立案 | `issues/<id>.md` |
| "修一下 <X>" | 先复现、先红后绿；一处缺陷一次 fix，PATCH +1 | 红证提交 + 修复提交 |
| "许可改一下" / "换协议" | 只列选项与影响，不改 `ct.pkg` / `LICENSE`；等用户裁定 | 需求文档 Q 项更新 |

### 0.3 偏离项

无。

有偏离时逐条按下列字段写，字段缺一不算登记：

    deviation: <id>
      日期: <YYYY-MM-DD>
      条款: <主规范 §x.y / 门禁 Gx>
      现状: <现在是什么>
      理由: <为什么放宽>
      收敛: <什么时候、怎么回到标准>
      签字: <用户>
