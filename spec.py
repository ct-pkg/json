#!/usr/bin/env python3
"""spec.py — 本仓唯一的判据脚本：stamp / verify / g0…g9 / selftest。

g1 / g4 / g8 的版本与卡片判据、以及 g0 / g2 / g3 / g5 / g6 / g7 / g9 的本仓判据都在本文件内。
零第三方依赖，只允许 Python 3 标准库；项目侧照抄到 tools/，
在 tools/check.sh 的对应子命令里调用（草案检查 g1-draft / g8-draft 并入对应门禁）；
只允许改「从哪读文件」的适配层，不得改判定逻辑。

用法（入口只有 `dispatch`，参数均为 `[--root <项目根>]`，默认当前目录）：
  python3 spec.py stamp [--acc <路径>] [--proof <路径>] [--issues <路径>] [--check]
  python3 spec.py verify
  python3 spec.py g0 | g1 | g2 | g3 | g4 | g5 | g6 | g7 | g8 | g9
  python3 spec.py g4-api | g4-anchors | g4-metrics | g5-assertions | api-list
  python3 spec.py release-check | tag-check | selftest
  python3 spec.py g1-card | g1-draft | g8-draft   # 由 g1 / g8 内部调用，也可单跑

g1-card 的追溯边界（2026-11-20 裁决，方案 a）：只校验「本判据生效后新立」的卡，历史卡冻结不查。
可判定的两种「已生效」标志：
  · 卡头（或卡片任意位置）声明 `card-contract: 1`——新模板 phases 从这里开始；
  · 卡片的「规范版本」≥ 1.18.0——规范 bump 之后写的卡必然带这个值。
其余卡片计入冻结数并在输出里报数量，不做静默跳过。
「规范版本是否落后于块头」不归 g1-card，那是 G9 的职责；这里只查「写没写、是不是占位」。

字段与编号的承载形态按项目实际情况放宽（规范只管「必须有」，不管写法）：
前置 `key: value`（ASCII 或全角冒号）、表格行 `| 字段 | 值 |`、小节 `## 字段`、
正文里的「编号 `PH-10`」；旧号在 W0/W1 里接受补零（`PH-01`）；
`docs/phases/` 下没有编号、目录又不是 phase 号的契约卡（如 ct-sse 的 `S0/`）不计入。

读取的项目内文件：
  docs/planning/phase-id-ledger.md   编号账本；头部 `window: W0|W1|W2|W3`，表体一行一条
  docs/planning/roadmap.md           定稿授权行：同一行含草案标号与正式编号，并带 `authorized`
  docs/phases/<id>/card.md           卡片；顶部字段 `phase-id:`、`version-minor:`、`status:`、可选 `stages:`
                                     当前收口 phase 由卡片自己声明（MAJOR、序号最大的非草案卡）
  docs/session-map.md                任务-对话映射；草案 ID 出现即视为已派工
  docs/version.txt                   当前版本，一行 MAJOR.MINOR.PATCH（可选；没有版本落点的仓不建）
  docs/version-prev.txt              上一个收口版本，一行
  docs/version-log.txt               每次收口一行 `<phase-id> <version>`；stage 可重复同版本
  docs/decisions/*.md                签字记录；MAJOR 用 `major/target/signer/date`，定稿用 `target/signer/date`
  reviews/closeout-<id>*.md          收口记录；草案 ID 出现即视为已收口
"""

from __future__ import annotations

import re
import sys
import tempfile
from pathlib import Path

ID_RE = re.compile(r"^v(0|[1-9][0-9]*)-PH-(0|[1-9][0-9]*)$")
OLD_RE = re.compile(r"^PH-(0|[1-9][0-9]*)$")
# 旧号在 W0/W1 里允许补零（`PH-01`）：那是 PN-1 之前的写法，已收口的卡不会回改。
OLD_PADDED_RE = re.compile(r"^PH-0*([1-9][0-9]*|0)$")
DRAFT_ID_RE = re.compile(r"^draft-[A-Za-z0-9._\-\u4e00-\u9fff]+$")
SEMVER_RE = re.compile(r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
# 合规 tag：只认带 v 的完整三位（`v0.9.6`）。`1.10.0` 这类历史 tag 不合规。
TAG_RE = re.compile(r"^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$")
WINDOWS = ("W0", "W1", "W2", "W3")

CARD_CONTRACT_SINCE = (1, 18, 0)
# 「编号」「version-minor」的语义与存在性由 g1-version 判（PN-1/PN-2/PN-3），
# g1-card 只补其余八项，避免同一处缺字段报两遍。
CARD_DOC_FIELDS = ("目标", "范围", "交付物清单", "任务清单", "退出判据", "依赖", "规范版本", "已知风险")
CARD_EXIT_FIXED = "任务清单每项可独立验收"
PLACEHOLDER_RE = re.compile(r"^(?:<[^>]*>|tbd|todo|待定|待补|待填|xxx+|[-—–?？]+)$", re.I)


class Fail(Exception):
    pass


def top_fields(text: str) -> dict:
    """读卡片/记录顶部到第一个 `## ` 之前的 `key: value`。

    键允许中文（`编号` / `规范版本`），冒号允许全角 `：`：项目里的卡片两种写法都有。
    """
    fields: dict[str, str] = {}
    for line in text.splitlines():
        if re.match(r"^##\s+", line):
            break
        s = line.strip().lstrip("-*+ ").strip()
        m = re.match(
            r"^([A-Za-z\u4e00-\u9fff][A-Za-z0-9_\-\u4e00-\u9fff]*)\s*[：:]\s*(.*?)\s*$", s
        )
        if m and m.group(1) not in fields:
            fields[m.group(1)] = m.group(2)
    return fields


def rel(root: Path, path: Path) -> str:
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def read_window(root: Path) -> str | None:
    ledger = root / "docs/planning/phase-id-ledger.md"
    if not ledger.exists():
        legacy = any((root / "docs/phases").glob("PH-*"))
        return "W0" if legacy else "W3"
    value = top_fields(ledger.read_text()).get("window", "")
    return value if value in WINDOWS else None


def parse_phase(pid: str, window: str) -> tuple[int, int]:
    if OLD_RE.match(pid):
        if window in ("W0", "W1"):
            return 0, int(OLD_RE.match(pid).group(1))
        raise Fail(f"裸 {pid} 在 window={window} 不被接受（PN-8）")
    padded = OLD_PADDED_RE.match(pid)
    if padded:
        if window in ("W0", "W1"):
            return 0, int(padded.group(1))
        raise Fail(f"裸 {pid} 在 window={window} 不被接受（PN-8）")
    m = ID_RE.match(pid)
    if not m:
        raise Fail(f"{pid!r} 不符合 PN-1 语法（期望 v<M>-PH-<n>）")
    if window == "W0":
        raise Fail(f"{pid} 在 W0 不被接受（W0 只认裸 PH-<n>）")
    return int(m.group(1)), int(m.group(2))


def read_semver(path: Path, label: str) -> tuple[int, int, int]:
    if not path.exists():
        raise Fail(f"缺 {label}：{path}")
    raw = path.read_text().strip()
    m = SEMVER_RE.match(raw)
    if not m:
        raise Fail(f"{label} 不是 MAJOR.MINOR.PATCH：{raw!r}")
    return int(m.group(1)), int(m.group(2)), int(m.group(3))


def card_id(text: str, values: dict[str, list[str]]) -> str:
    """编号的三种写法：`phase-id:` / `id:` / 表行 `| 编号 | PH-11 |`；草案按 draft-<slug> 认。"""
    for key in ("phase-id", "id", "编号"):
        for raw in values.get(key, []):
            s = raw.strip().strip("`* ")
            if DRAFT_ID_RE.match(s):
                return s
            m = re.search(r"(?:v[0-9]+-)?PH-[0-9]+", s)
            if m:
                return m.group(0)
    # 兜底：正文里的「编号 `PH-10`」「编号取 `PH-10`」——ct-sse / nexcore 的写法。
    m = re.search(r"编号[^`\n]{0,8}`?((?:v[0-9]+-)?PH-[0-9]+)`?", text)
    return m.group(1) if m else ""


def card_minor(values: dict[str, list[str]]) -> str:
    for raw in values.get("version-minor", []):
        m = re.search(r"[0-9]+", raw)
        if m:
            return m.group(0)
    return ""


PHASE_DIR_RE = re.compile(r"^(?:v[0-9]+-)?PH-[0-9]+$|^draft-")


def cards(root: Path) -> list[dict]:
    base = root / "docs/phases"
    if not base.exists():
        return []
    out = []
    for path in sorted(base.glob("*/card.md")):
        text = path.read_text()
        fields = top_fields(text)
        values = card_values(text)
        pid = card_id(text, values)
        # `docs/phases/` 下也可能放非 phase 的契约卡（如 ct-sse 的 `S0/`）：目录不像 phase 号、
        # 卡里又没有编号，就不是 phase 卡，两个检查都不该管它。
        if not pid and not PHASE_DIR_RE.match(path.parent.name):
            continue
        out.append(
            {
                "path": path,
                "dir": path.parent.name,
                "id": pid,
                "minor": card_minor(values),
                "status": fields.get("status", ""),
                "stages": fields.get("stages", ""),
                "text": text,
            }
        )
    return out


def is_draft(card: dict) -> bool:
    return card["status"] == "draft" or card["id"].startswith("draft-")


def stage_section(text: str, stage: str) -> str | None:
    m = re.search(rf"^##\s+{re.escape(stage)}\s*$", text, re.M)
    if not m:
        return None
    rest = text[m.end():]
    nxt = re.search(r"^##\s+", rest, re.M)
    return rest[: nxt.start()] if nxt else rest


def revoked_ids(root: Path) -> set[str]:
    ledger = root / "docs/planning/phase-id-ledger.md"
    if not ledger.exists():
        return set()
    revoked = set()
    for line in ledger.read_text().splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if cells and cells[-1] == "revoked":
            for cell in cells:
                if ID_RE.match(cell):
                    revoked.add(cell)
    return revoked


CARD_STATS = {"checked": 0, "frozen": 0}


def section_body(text: str, name: str) -> str | None:
    """`## 目标` / `## 3. 任务清单` 这一小节的正文。"""
    m = re.search(rf"^##+\s+(?:\d+[.、]\s*)?\**{re.escape(name)}\**[^\n]*$", text, re.M)
    if not m:
        return None
    rest = text[m.end():]
    nxt = re.search(r"^##+\s+", rest, re.M)
    return rest[: nxt.start()] if nxt else rest


def card_values(text: str) -> dict[str, list[str]]:
    """同一字段的三种承载形态：前置 `key: value`、表格行 `| 字段 | 值 |`、列表项 `- 字段：值`。

    规范只规定「必填字段」，没规定形态；ct-http/rill-dsl 用表格、std 用表格+小节、
    新模板用小节，三种都得认。
    """
    vals: dict[str, list[str]] = {}

    def put(key: str, value: str) -> None:
        key = key.strip().strip("*` _：:")
        if key:
            vals.setdefault(key, []).append(value)

    for key, value in top_fields(text).items():
        put(key, value)
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("|"):
            cells = [c.strip().strip("*` ") for c in s.strip("|").split("|")]
            if len(cells) >= 2 and cells[0] and cells[1]:
                put(cells[0], cells[1])
    for m in re.finditer(r"^\s*[-*]\s*\*{0,2}([^\s：:*]{1,20})\*{0,2}\s*[：:]\s*(.+?)\s*$", text, re.M):
        put(m.group(1), m.group(2))
    for name in CARD_DOC_FIELDS:
        body = section_body(text, name)
        if body is not None:
            put(name, body.strip())
    return vals


def meaningful(value: str) -> bool:
    """非空、且不是 `<...>` 占位或 TBD 一类的空壳。"""
    v = (value or "").strip().strip("*`_ ")
    return bool(v) and not PLACEHOLDER_RE.match(v)


def task_table_errors(text: str) -> list[str]:
    """任务清单四要素：任务、交付物、验收命令、回滚方式（6.6 T-1…T-7）。"""
    lines = text.splitlines()
    for i, line in enumerate(lines):
        s = line.strip()
        if not s.startswith("|"):
            continue
        header = [c.strip().strip("*` ") for c in s.strip("|").split("|")]
        if "任务" not in header or "交付物" not in header:
            continue
        if i + 1 >= len(lines) or not re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            continue
        # 列名允许同义词：验收命令/验收/verify/check、回滚方式/回滚/rollback。
        def col(*names: str) -> int | None:
            for n in names:
                if n in header:
                    return header.index(n)
            return None

        verify = col("验收命令", "验收", "verify", "check")
        rollback = col("回滚方式", "回滚", "rollback")
        missing = [name for name, idx in (("验收命令", verify), ("回滚方式", rollback)) if idx is None]
        if missing:
            return [f"任务清单表头缺 {'/'.join(missing)}（6.6 T-1…T-7）"]
        rows, errs = 0, []
        for row in lines[i + 2:]:
            r = row.strip()
            if not r.startswith("|"):
                break
            cells = [c.strip().strip("*` ") for c in r.strip("|").split("|")]
            if all(re.fullmatch(r"[-:]+", c or "-") for c in cells):
                continue
            rows += 1
            for name, idx in (("任务", header.index("任务")), ("交付物", header.index("交付物")),
                              ("验收命令", verify), ("回滚方式", rollback)):
                if idx >= len(cells) or not meaningful(cells[idx]):
                    errs.append(f"任务清单第 {rows} 行缺 {name}（6.6 T-1…T-7）")
                elif name == "验收命令" and cells[idx].strip() in PLACEHOLDERS:
                    errs.append(f"任务清单第 {rows} 行 check 是占位命令：{cells[idx]}（6.6 T-7）")
        if rows == 0:
            errs.append("任务清单没有任何任务行（6.2 开卡必填）")
        return errs
    return ["任务清单缺四要素表格（任务/交付物/验收命令/回滚，6.6 T-1…T-7）"]


def card_in_contract(card: dict, values: dict[str, list[str]]) -> bool:
    """方案 a：只对生效后新立的卡校验，历史卡冻结。"""
    contract = values.get("card-contract", [""])[0].strip()
    if contract and contract not in ("0", "off", "false"):
        return True
    raw = values.get("规范版本", [""])[0]
    m = SEMVER_RE.search(raw)
    if not m:
        return False
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) >= CARD_CONTRACT_SINCE


def check_g1_card(root: Path) -> list[str]:
    errs: list[str] = []
    checked = 0
    frozen = 0
    for card in cards(root):
        if is_draft(card):
            continue
        values = card_values(card["text"])
        if not card_in_contract(card, values):
            frozen += 1
            continue
        checked += 1
        label = rel(root, card["path"])
        for field in CARD_DOC_FIELDS:
            candidates = values.get(field, [])
            if not candidates:
                errs.append(f"{label}: 缺「{field}」（6.2 开卡必填）")
            elif not any(meaningful(v) for v in candidates):
                errs.append(f"{label}: 「{field}」为空或占位（6.2 开卡必填）")
        errs.extend(f"{label}: {e}" for e in task_table_errors(card["text"]))
        if CARD_EXIT_FIXED not in card["text"]:
            errs.append(f"{label}: 退出判据缺固定条「{CARD_EXIT_FIXED}（6.6 T-6）」（6.2）")
    CARD_STATS["checked"] = checked
    CARD_STATS["frozen"] = frozen
    return errs


def check_g1(root: Path) -> list[str]:
    return check_g1_version(root) + check_g1_card(root)


def check_g1_version(root: Path) -> list[str]:
    errs: list[str] = []
    window = read_window(root)
    if window is None:
        return ["账本 window 缺失或不合法，只允许 W0/W1/W2/W3（PN-8）"]
    revoked = revoked_ids(root)
    seen: dict[tuple[int, int], str] = {}
    for card in cards(root):
        if is_draft(card):
            continue
        label = rel(root, card["path"])
        try:
            major, n = parse_phase(card["id"], window)
        except Fail as exc:
            errs.append(f"{label}: {exc}")
            continue
        if card["id"] in revoked:
            errs.append(f"{label}: {card['id']} 已被撤销，禁止复用（PN-7）")
        try:
            minor = int(card["minor"])
        except ValueError:
            errs.append(f"{label}: version-minor 缺失或不是整数：{card['minor']!r}（PN-2）")
            continue
        if minor != n:
            errs.append(f"{label}: version-minor={minor} 不等于 n={n}（PN-2）")
        key = (major, n)
        if key in seen:
            errs.append(f"{label}: phase 号 {card['id']} 与 {seen[key]} 重复（PN-3）")
        seen[key] = card["id"]
        for stage in [s.strip() for s in card["stages"].split(",") if s.strip()]:
            section = stage_section(card["text"], stage)
            if section is None:
                errs.append(f"{label}: 声明了 stage {stage} 但缺 `## {stage}` 段（PN-10）")
                continue
            if "baseline:" not in section and "check:" not in section:
                errs.append(f"{label}: stage {stage} 缺 `baseline:` 红证或 `check:` 命令（PN-10）")
    return errs


def current_phase(root: Path, window: str):
    """当前收口的 phase 由卡片自己声明：取 MAJOR、序号最大的非草案卡。

    返回 (major, n, version-minor, phase-id)；没有带 version-minor 的正式卡时返回 None。
    旧模型的 docs/current-phase.txt 已退役，不再读取。
    """
    found = []
    for card in cards(root):
        if is_draft(card):
            continue
        try:
            major, n = parse_phase(card["id"], window)
        except Fail:
            continue
        fields = top_fields(card["path"].read_text())
        try:
            minor = int(fields.get("version-minor", ""))
        except ValueError:
            continue
        found.append((major, n, minor, card["id"]))
    return max(found) if found else None


def check_g4(root: Path) -> list[str]:
    errs: list[str] = []
    window = read_window(root)
    if window is None:
        return ["账本 window 缺失或不合法，只允许 W0/W1/W2/W3（PN-8）"]
    for card in cards(root):
        if is_draft(card):
            continue
        try:
            parse_phase(card["id"], window)
        except Fail as exc:
            errs.append(f"{rel(root, card['path'])}: {exc}")
    cur_card = current_phase(root, window)
    if cur_card is None:
        return errs + ["docs/phases/ 下没有可收口的 phase 卡片（需 phase-id 与 version-minor）"]
    major, n, minor, pid = cur_card
    if minor != n:
        errs.append(f"{pid}: version-minor {minor} 与 phase 序号 {n} 不一致（PN-2）")
    version_file = root / "docs/version.txt"
    if version_file.exists():
        try:
            cur = read_semver(version_file, "docs/version.txt")
        except Fail as exc:
            return errs + [str(exc)]
        if cur[0] != major or cur[1] != n:
            errs.append(
                f"版本 {cur[0]}.{cur[1]}.{cur[2]} 与 phase {pid} 不对应："
                f"期望 {major}.{n}.<PATCH>（PN-2）"
            )
    return errs


def log_rows(root: Path, window: str) -> list[tuple[str, tuple[int, int, int]]]:
    path = root / "docs/version-log.txt"
    if not path.exists():
        return []
    rows = []
    for lineno, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 2:
            raise Fail(f"docs/version-log.txt:{lineno} 需要 `<phase-id> <version>`")
        pid, raw = parts
        parse_phase(pid, window)
        m = SEMVER_RE.match(raw)
        if not m:
            raise Fail(f"docs/version-log.txt:{lineno} 版本不合法：{raw!r}")
        rows.append((pid, (int(m.group(1)), int(m.group(2)), int(m.group(3)))))
    return rows


def decision_exists(root: Path, major: int) -> bool:
    base = root / "docs/decisions"
    if not base.exists():
        return False
    for path in sorted(base.glob("*.md")):
        fields = top_fields(path.read_text())
        if (
            fields.get("major") == str(major)
            and fields.get("target") == f"v{major}.0.0"
            and fields.get("signer")
            and fields.get("date")
        ):
            return True
    return False


def check_g8(root: Path) -> list[str]:
    errs: list[str] = []
    window = read_window(root)
    if window is None:
        return ["账本 window 缺失或不合法，只允许 W0/W1/W2/W3（PN-8）"]
    cur_card = current_phase(root, window)
    if cur_card is None:
        return ["docs/phases/ 下没有可收口的 phase 卡片（需 phase-id 与 version-minor）"]
    major, n, minor, pid = cur_card
    if minor != n:
        errs.append(f"{pid}: version-minor {minor} 与 phase 序号 {n} 不一致（PN-2）")
    # G8 的六条判据需要提交历史或角色路径集合，本工具不实现，逐条声明跳过。
    for name, reason in (
        ("g8-commit", "一提交一事 / 路径在角色权限内：需提交历史与角色路径集合，未实现"),
        ("g8-claim-cr", "claim 变更带 CR：需与 CR 索引比对，未实现"),
        ("g8-negative", "门禁变更带负例：需提交历史与门禁清单比对，未实现"),
        ("g8-phase-freeze", "phase 退出判据未被修改：需与开卡基线比对，未实现"),
        ("g8-red-proof", "红证父提交（6.6 T-7）：需提交历史，未实现"),
        ("g8-tag", "phase tag 名 / annotated / 指向提交（V-7）：需 git tag 比对，未实现"),
    ):
        _skip(name, reason)
    version_files = ("docs/version.txt", "docs/version-prev.txt", "docs/version-log.txt")
    present = [rel for rel in version_files if (root / rel).exists()]
    missing = [rel for rel in version_files if not (root / rel).exists()]
    if not present:
        _skip(
            "g8-version",
            "版本状态文件三份全缺（docs/version.txt、docs/version-prev.txt、docs/version-log.txt），"
            "视为尚未启用，版本号与 phase 对应无法判定（V-1/V-2/V-3/V-5、PN-2）",
        )
        return errs
    if missing:
        return errs + [
            "版本状态文件必须三份同时存在：缺 %s（已有 %s）（V-1…V-5）"
            % ("、".join(missing), "、".join(present))
        ]
    try:
        cur = read_semver(root / "docs/version.txt", "docs/version.txt")
        prev = read_semver(root / "docs/version-prev.txt", "docs/version-prev.txt")
        rows = log_rows(root, window)
    except Fail as exc:
        return errs + [str(exc)]

    if cur[0] != major or cur[1] != n:
        errs.append(f"版本 {cur[0]}.{cur[1]}.{cur[2]} 与 phase {pid} 不对应（PN-2）")

    def _v(v):
        return f"{v[0]}.{v[1]}.{v[2]}"

    # 转移表 T-1…T-7（engineering.md §E.6.7）：逐条匹配，命中即定。
    if cur[0] == prev[0]:
        if cur[1] == prev[1]:
            if cur[2] == prev[2]:  # T-1 版本未推进：只允许同 phase 的第二个 stage
                repeats = [row for row in rows if row[0] == pid]
                if len(repeats) < 2:
                    errs.append(f"{pid} 版本未变，但版本日志没有第二个 stage 记录（PN-10）")
            elif cur[2] > prev[2]:  # T-2 fix 分支：PATCH 前进，不套用 MINOR+1 / PATCH 归零
                fix_rows = [row for row in rows if row[0] == pid and row[1][2] > 0]
                delta = cur[2] - prev[2]
                if len(fix_rows) != delta:
                    errs.append(
                        f"{pid} 的 PATCH 增量 {delta} 与版本日志 fix 行数 "
                        f"{len(fix_rows)} 不等（V-2、V-3）"
                    )
            else:  # T-3
                errs.append(f"PATCH 不得回退：{_v(prev)} -> {_v(cur)}（V-1）")
        elif cur[1] == prev[1] + 1:  # T-4 收口：PATCH 必须归零
            if cur[2] != 0:
                errs.append(f"phase 收口 PATCH 必须归零：{_v(cur)}（V-1）")
        else:  # T-5
            errs.append(f"同 MAJOR 内 MINOR 只能不动或恰好 +1：{_v(prev)} -> {_v(cur)}（V-1、PN-2）")
    elif cur[0] == prev[0] + 1:  # T-6 新 MAJOR 首次收口；不满足则 T-7
        if cur[1] != 0:
            errs.append(f"新 MAJOR 首次收口 MINOR 必须为 0：{_v(cur)}（PN-2）")
        if n != 0:
            errs.append(f"新 MAJOR 首 phase 必须是 v{major}-PH-0，实际 {pid}（PN-3）")
        if not decision_exists(root, cur[0]):
            errs.append(f"缺 MAJOR 签字 decision：major={cur[0]}、target=v{cur[0]}.0.0、signer、date（PN-9）")
    else:  # T-7
        errs.append(f"MAJOR 只能 +1：{_v(prev)} -> {_v(cur)}（V-1、PN-2）")

    by_phase: dict[str, set[int]] = {}
    for row_pid, version in rows:
        by_phase.setdefault(row_pid, set()).add(version[1])
    for row_pid, minors in sorted(by_phase.items()):
        if len(minors) > 1:
            errs.append(
                f"{row_pid} 在版本日志中出现多个 MINOR {sorted(minors)}："
                "同一 phase 只能 bump 一次（PN-10）"
            )
    return errs


def ledger_rows(root: Path) -> list[dict]:
    ledger = root / "docs/planning/phase-id-ledger.md"
    if not ledger.exists():
        return []
    rows = []
    for line in ledger.read_text().splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [c.strip() for c in stripped.strip("|").split("|")]
        if len(cells) < 6 or cells[0].lower().startswith("旧"):
            continue
        rows.append(
            {
                "old": cells[0],
                "new": cells[1],
                "oldpath": cells[2],
                "newpath": cells[3],
                "version": cells[4],
                "status": cells[5],
            }
        )
    return rows


def finalization_authorized(root: Path, formal_id: str, draft_id: str) -> bool:
    decisions = root / "docs/decisions"
    if decisions.exists():
        for path in sorted(decisions.glob("*.md")):
            fields = top_fields(path.read_text())
            if fields.get("target") == formal_id and fields.get("signer") and fields.get("date"):
                return True
    roadmap = root / "docs/planning/roadmap.md"
    if roadmap.exists():
        for line in roadmap.read_text().splitlines():
            if formal_id in line and "authorized" in line and (not draft_id or draft_id in line):
                return True
    return False


def execution_evidence(root: Path, draft_id: str) -> list[str]:
    evidence = []
    session_map = root / "docs/session-map.md"
    if session_map.exists() and draft_id in session_map.read_text():
        evidence.append("docs/session-map.md")
    log = root / "docs/version-log.txt"
    if log.exists() and any(line.split()[:1] == [draft_id] for line in log.read_text().splitlines() if line.strip()):
        evidence.append("docs/version-log.txt")
    reviews = root / "reviews"
    if reviews.exists():
        for path in reviews.glob(f"closeout-{draft_id}*.md"):
            evidence.append(rel(root, path))
    if (root / ".git").exists():
        try:
            import subprocess

            subjects = subprocess.run(
                ["git", "-C", str(root), "log", "--all", "--format=%s"],
                capture_output=True, text=True, check=True,
            ).stdout
            if f"[{draft_id}]" in subjects:
                evidence.append("git log 提交标题")
        except Exception:
            pass
    return evidence


def head_name_status(root: Path) -> list[tuple[str, list[str]]] | None:
    if not (root / ".git").exists():
        return None
    try:
        import subprocess

        out = subprocess.run(
            ["git", "-C", str(root), "show", "--name-status", "--format=", "HEAD"],
            capture_output=True, text=True, check=True,
        ).stdout
    except Exception:
        return None
    entries = []
    for line in out.splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        entries.append((parts[0], parts[1:]))
    return entries


def check_atomic_head(root: Path, formal_id: str, draft_id: str) -> list[str]:
    entries = head_name_status(root)
    if entries is None:
        return []
    formal_dir = f"docs/phases/{formal_id}/"
    draft_prefix = f"docs/phases/{draft_id}" if draft_id else "docs/phases/draft-"
    touched_formal = False
    formal_added = False
    has_ledger = False
    has_draft_removal = False
    for status, paths in entries:
        for path in paths:
            if path.startswith(formal_dir):
                touched_formal = True
                if status.startswith(("A", "R")):
                    formal_added = True
            if path == "docs/planning/phase-id-ledger.md":
                has_ledger = True
            if path == draft_prefix or path.startswith(draft_prefix + "/"):
                if status.startswith(("D", "R")):
                    has_draft_removal = True
    if not touched_formal:
        return []
    if not (formal_added or has_ledger):
        return []
    errs = []
    if not has_ledger:
        errs.append(f"定稿提交缺账本行：{formal_id}（PN-13）")
    if not has_draft_removal:
        errs.append(f"定稿提交缺草案目录删除/改名：{draft_id or 'draft-*'}（PN-13）")
    return errs


def check_g1_draft(root: Path) -> list[str]:
    errs: list[str] = []
    for card in cards(root):
        label = rel(root, card["path"])
        pid = card["id"]
        if is_draft(card):
            if not DRAFT_ID_RE.match(pid):
                if ID_RE.match(pid):
                    errs.append(f"{label}: 草案占用正式编号 {pid}（PN-12）")
                else:
                    errs.append(f"{label}: 草案标号必须形如 draft-<slug>，实际 {pid!r}（PN-12）")
            if card["status"] != "draft":
                errs.append(f"{label}: 草案卡头缺 status: draft（PN-12）")
            if card["dir"] != pid:
                errs.append(f"{label}: 目录名 {card['dir']} 与卡头 phase-id {pid} 不一致（PN-12）")
            if card["minor"]:
                errs.append(f"{label}: 草案卡不得写 version-minor，正式号尚未分配（PN-12）")
            for ev in execution_evidence(root, pid):
                errs.append(f"{label}: 草案已有执行/收口证据 {ev}（PN-14）")
            continue
        if not ID_RE.match(pid):
            errs.append(f"{label}: 正式卡必须使用 v<M>-PH-<n>，实际 {pid!r}（PN-1/PN-12）")
            continue
        if card["dir"] != pid:
            errs.append(f"{label}: 目录名 {card['dir']} 与卡头 phase-id {pid} 不一致（PN-13）")
        rows = [row for row in ledger_rows(root) if row["new"] == pid]
        if not any(row["status"] == "migrated" for row in rows):
            errs.append(f"{label}: 正式编号未写入编号账本（PN-13）")
        draft_id = rows[0]["old"] if rows else ""
        if not finalization_authorized(root, pid, draft_id):
            errs.append(f"{label}: 定稿缺 decision/roadmap 授权（PN-15）")
    for row in ledger_rows(root):
        if row["status"] != "migrated" or not ID_RE.match(row["new"]):
            continue
        card_path = root / "docs/phases" / row["new"] / "card.md"
        if not card_path.exists():
            errs.append(f"账本 {row['new']} 已有正式号，但缺目录/卡头 docs/phases/{row['new']}/card.md（PN-13）")
            continue
        fields = top_fields(card_path.read_text())
        if fields.get("phase-id") != row["new"] or fields.get("status") == "draft":
            errs.append(
                f"账本 {row['new']} 已有正式号，但卡头仍为 "
                f"{fields.get('phase-id')!r}/status={fields.get('status')!r}（PN-13）"
            )
    return errs


def check_g8_draft(root: Path) -> list[str]:
    errs = check_g1_draft(root)
    for card in cards(root):
        if is_draft(card) or not ID_RE.match(card["id"]):
            continue
        rows = [row for row in ledger_rows(root) if row["new"] == card["id"]]
        draft_id = rows[0]["old"] if rows else ""
        errs.extend(check_atomic_head(root, card["id"], draft_id))
    return errs


CHECKS = {
    "g1": check_g1,
    "g1-card": check_g1_card,
    "g4": check_g4,
    "g8": check_g8,
    "g1-draft": check_g1_draft,
    "g8-draft": check_g8_draft,
}
LABELS = {
    "g1": "g1",
    "g1-card": "g1-card",
    "g4": "g4-version",
    "g8": "g8-version",
    "g1-draft": "g1-draft",
    "g8-draft": "g8-draft",
}


def emit(cmd: str, root: Path, errs: list[str]) -> str:
    label = LABELS[cmd]
    if errs:
        return "\n".join(f"FAIL {label}: {err}" for err in errs)
    line = f"ok   {label}: root={root} window={read_window(root)}"
    if cmd in ("g1", "g1-card"):
        line += f" cards={CARD_STATS['checked']} checked, {CARD_STATS['frozen']} frozen"
    return line


def run(cmd: str, root: Path) -> int:
    SKIPS.clear()
    errs = CHECKS[cmd](root)
    skips = list(SKIPS)
    if errs:
        print(emit(cmd, root, errs))
        return 1
    if skips:
        _print_skips(skips)
        return 0
    print(emit(cmd, root, errs))
    return 0


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def write_ledger(root: Path, window: str, rows: list[dict]) -> None:
    text = f"window: {window}\n\n| 旧 ID | 新 ID | 旧路径 | 新路径 | 版本 | 状态 |\n| --- | --- | --- | --- | --- | --- |\n"
    for row in rows:
        text += (
            f"| {row['old']} | {row['new']} | {row['oldpath']} | {row['newpath']} | "
            f"{row['version']} | {row['status']} |\n"
        )
    write(root / "docs/planning/phase-id-ledger.md", text)


def write_card(root: Path, dirname: str, text: str) -> None:
    write(root / "docs/phases" / dirname / "card.md", text)


def fixture(
    root: Path,
    window: str,
    phase_id: str,
    minor: int,
    _current: str,
    version: str,
    prev: str,
    log: str,
    stages: str = "",
    decision: bool = False,
) -> None:
    write(root / "docs/planning/phase-id-ledger.md", f"window: {window}\n\n| 旧 ID | 新 ID | 旧路径 | 新路径 | 版本 | 状态 |\n| --- | --- | --- | --- | --- | --- |\n")
    card = f"phase-id: {phase_id}\nversion-minor: {minor}\n"
    if stages:
        card += f"stages: {stages}\n"
        for stage in stages.split(","):
            card += f"\n## {stage.strip()}\nbaseline: 0123456\nverify: tools/check.sh g3\n"
    write(root / "docs/phases" / phase_id / "card.md", card)
    write(root / "docs/version.txt", version + "\n")
    write(root / "docs/version-prev.txt", prev + "\n")
    write(root / "docs/version-log.txt", log)
    if decision:
        write(
            root / "docs/decisions/D-1.md",
            f"major: {version.split('.')[0]}\ntarget: v{version.split('.')[0]}.0.0\nsigner: 用户\ndate: 2026-11-18\n",
        )


def selftest() -> int:
    results: list[tuple[str, bool, str]] = []
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)

        root = base / "w2_legacy"
        fixture(
            root, "W2", "PH-3", 3, "PH-3", "0.3.0", "0.2.0",
            "v0-PH-2 0.2.0\nPH-3 0.3.0\n",
        )
        errs = check_g1(root)
        out = emit("g1", root, errs)
        results.append(("旧形态在 W2 报红", bool(errs) and "PN-8" in out, out))

        root = base / "w1_old"
        fixture(root, "W1", "PH-4", 4, "PH-4", "0.4.0", "0.3.0", "PH-4 0.4.0\n")
        old_out = emit("g1", root, check_g1(root))
        root = base / "w1_new"
        fixture(root, "W1", "v0-PH-5", 5, "v0-PH-5", "0.5.0", "0.4.0", "v0-PH-5 0.5.0\n")
        new_out = emit("g1", root, check_g1(root))
        ok_w1 = old_out.startswith("ok") and new_out.startswith("ok")
        results.append(("W1 双认：旧/新形态都通过", ok_w1, old_out + "\n" + new_out))

        root = base / "v1_no_decision"
        fixture(
            root, "W3", "v1-PH-0", 0, "v1-PH-0", "1.0.0", "0.73.0",
            "v0-PH-73 0.73.0\nv1-PH-0 1.0.0\n",
        )
        errs = check_g8(root)
        out = emit("g8", root, errs)
        results.append(("无 MAJOR decision 报红", bool(errs) and "PN-9" in out, out))

        root = base / "v1_stage_ok"
        fixture(
            root, "W3", "v1-PH-1", 1, "v1-PH-1", "1.1.0", "1.0.0",
            "v1-PH-0 1.0.0\nv1-PH-1 1.1.0\nv1-PH-1 1.1.0\n",
            stages="S1,S2",
        )
        errs = check_g8(root)
        out = emit("g8", root, errs)
        results.append(("同一 phase 两个 stage 只 bump 一次 MINOR（应通过）", errs == [], out))

        _vfiles = {rel: (root / rel).read_text(encoding="utf-8") for rel in
                   ("docs/version.txt", "docs/version-prev.txt", "docs/version-log.txt")}
        for rel in _vfiles:
            (root / rel).unlink()
        SKIPS.clear()
        errs = check_g8(root)
        sk = [n for n, _ in SKIPS]
        results.append(("三份版本状态文件全缺输出具名 skip（含 V-3）",
                        errs == [] and "g8-version" in sk
                        and any(n == "g8-version" and "V-3" in r for n, r in SKIPS),
                        "\n".join("%s: %s" % s for s in SKIPS)))
        for rel, text in _vfiles.items():
            write(root / rel, text)

        errs = check_g4(root)
        out = emit("g4", root, errs)
        results.append(("g4 版本落点与 v<M>-PH-<n> 对应", errs == [], out))

        write(root / "docs/version-log.txt", "v1-PH-0 1.0.0\nv1-PH-1 1.1.0\nv1-PH-1 1.2.0\n")
        errs = check_g8(root)
        out = emit("g8", root, errs)
        results.append(("同一 phase 两次 MINOR 报红", bool(errs) and "PN-10" in out, out))

        root = base / "patch_one_fix"
        fixture(
            root, "W3", "v0-PH-6", 6, "v0-PH-6", "0.6.1", "0.6.0",
            "v0-PH-6 0.6.0\nv0-PH-6 0.6.1\n",
        )
        errs = check_g8(root)
        out = emit("g8", root, errs)
        results.append(("fix 分支：PATCH +1 且日志一条 fix 行（应通过）", errs == [], out))

        root = base / "patch_two_fix"
        fixture(
            root, "W3", "v0-PH-6", 6, "v0-PH-6", "0.6.2", "0.6.0",
            "v0-PH-6 0.6.0\nv0-PH-6 0.6.1\nv0-PH-6 0.6.2\n",
        )
        errs = check_g8(root)
        out = emit("g8", root, errs)
        results.append(("fix 分支：PATCH +2 且日志两条 fix 行（应通过）", errs == [], out))

        root = base / "patch_fix_mismatch"
        fixture(
            root, "W3", "v0-PH-6", 6, "v0-PH-6", "0.6.2", "0.6.0",
            "v0-PH-6 0.6.0\nv0-PH-6 0.6.1\n",
        )
        errs = check_g8(root)
        out = emit("g8", root, errs)
        results.append(("fix 行数与 PATCH 增量不等报红", bool(errs) and "fix 行" in out, out))

        root = base / "version_missing_two"
        fixture(
            root, "W3", "v0-PH-6", 6, "v0-PH-6", "0.6.1", "0.6.0",
            "v0-PH-6 0.6.0\nv0-PH-6 0.6.1\n",
        )
        (root / "docs/version-prev.txt").unlink()
        (root / "docs/version-log.txt").unlink()
        errs = check_g8(root)
        out = emit("g8", root, errs)
        results.append(("三份缺二（仅 version.txt）报红缺哪份",
                        bool(errs) and "缺 docs/version-prev.txt" in out
                        and "docs/version-log.txt" in out, out))

        root = base / "prev_only"
        fixture(
            root, "W3", "v0-PH-6", 6, "v0-PH-6", "0.6.1", "0.6.0",
            "v0-PH-6 0.6.0\nv0-PH-6 0.6.1\n",
        )
        (root / "docs/version.txt").unlink()
        (root / "docs/version-log.txt").unlink()
        errs = check_g8(root)
        out = emit("g8", root, errs)
        results.append(("三份缺二（仅 version-prev.txt）报红缺哪份",
                        bool(errs) and "缺 docs/version.txt" in out
                        and "docs/version-log.txt" in out, out))

        root = base / "finalized_ok"
        write_ledger(
            root, "W3",
            [{
                "old": "draft-foo", "new": "v1-PH-0",
                "oldpath": "docs/phases/draft-foo", "newpath": "docs/phases/v1-PH-0",
                "version": "v1.0.0", "status": "migrated",
            }],
        )
        write_card(root, "v1-PH-0", "phase-id: v1-PH-0\nversion-minor: 0\n")
        write(root / "docs/decisions/D-2.md", "target: v1-PH-0\nsigner: 用户\ndate: 2026-11-18\n")
        errs = check_g1_draft(root) + check_g8_draft(root)
        out = emit("g1-draft", root, errs)
        results.append(("定稿三件一致且有授权（应通过）", errs == [], out))

        root = base / "draft_executed"
        write_ledger(root, "W3", [])
        write_card(root, "draft-foo", "phase-id: draft-foo\nstatus: draft\n")
        write(root / "docs/session-map.md", "task-1 draft-foo\n")
        errs = check_g8_draft(root)
        out = emit("g8-draft", root, errs)
        results.append(("草案已有执行记录报红", bool(errs) and "PN-14" in out, out))

        root = base / "ledger_formal_but_draft"
        write_ledger(
            root, "W3",
            [{
                "old": "draft-foo", "new": "v1-PH-0",
                "oldpath": "docs/phases/draft-foo", "newpath": "docs/phases/v1-PH-0",
                "version": "v1.0.0", "status": "migrated",
            }],
        )
        write_card(root, "draft-foo", "phase-id: draft-foo\nstatus: draft\n")
        errs = check_g8_draft(root)
        out = emit("g8-draft", root, errs)
        results.append(("账本有正式号但目录/卡头仍 draft 报红", bool(errs) and "PN-13" in out, out))

        root = base / "draft_uses_formal"
        write_ledger(root, "W3", [])
        write_card(root, "v1-PH-2", "phase-id: v1-PH-2\nstatus: draft\n")
        errs = check_g1_draft(root)
        out = emit("g1-draft", root, errs)
        results.append(("草案占用正式编号报红", bool(errs) and "PN-12" in out, out))

    # --- g1-card（6.2 开卡必填，追溯边界方案 a） -------------------------------

    card_head = (
        "phase-id: v1-PH-3\nversion-minor: 3\nstatus: open\ncard-contract: 1\n\n"
        "# v1-PH-3 示例\n\n"
    )
    card_body = (
        "## 目标\n\n一个可被第三人复述的目标\n\n"
        "## 范围\n\n做：只改 tests/；不做：不改实现\n\n"
        "## 交付物清单\n\n- `tests/x.ct`\n\n"
        "## 任务清单\n\n"
        "| # | 任务 | 交付物 | 验收命令 | effort | 回滚方式 |\n"
        "| --- | --- | --- | --- | --- | --- |\n"
        "| 1 | 写测试 | `tests/x.ct` | `bash tests/run.sh` | S | `git revert abc1234` |\n\n"
        "## 退出判据\n\n"
        "| # | 判据 | 命令 |\n| --- | --- | --- |\n"
        "| 1 | 任务清单每项可独立验收（6.6 T-6） | 每行验收命令非空 |\n\n"
        "## 依赖\n\n无\n\n"
        "## 规范版本\n\n1.18.0\n\n"
        "## 已知风险\n\n| # | 风险 | 触发信号 |\n| --- | --- | --- |\n| 1 | 漏测 | 覆盖率下降 |\n"
    )

    root = base / "card_ok"
    write_card(root, "v1-PH-3", card_head + card_body)
    errs = check_g1_card(root)
    out = emit("g1-card", root, errs)
    results.append(("合同卡十项齐全（应通过）", errs == [] and CARD_STATS["checked"] == 1, out))

    root = base / "card_no_risk"
    write_card(root, "v1-PH-3", card_head + card_body.split("## 已知风险")[0])
    errs = check_g1_card(root)
    out = emit("g1-card", root, errs)
    results.append(("缺「已知风险」报红", bool(errs) and "已知风险" in out, out))

    root = base / "card_tbd"
    write_card(root, "v1-PH-3", card_head + card_body.replace("一个可被第三人复述的目标", "TBD"))
    errs = check_g1_card(root)
    out = emit("g1-card", root, errs)
    results.append(("「目标」写 TBD 报红", bool(errs) and "占位" in out, out))

    root = base / "card_no_fixed_exit"
    write_card(
        root, "v1-PH-3",
        card_head + card_body.replace("任务清单每项可独立验收（6.6 T-6）", "所有测试通过"),
    )
    errs = check_g1_card(root)
    out = emit("g1-card", root, errs)
    results.append(("退出判据缺固定条报红", bool(errs) and "固定条" in out, out))

    root = base / "card_no_rollback"
    write_card(
        root, "v1-PH-3",
        card_head + card_body.replace(
            "| # | 任务 | 交付物 | 验收命令 | effort | 回滚方式 |\n"
            "| --- | --- | --- | --- | --- | --- |\n"
            "| 1 | 写测试 | `tests/x.ct` | `bash tests/run.sh` | S | `git revert abc1234` |",
            "| # | 任务 | 交付物 | 验收命令 | effort |\n"
            "| --- | --- | --- | --- | --- |\n"
            "| 1 | 写测试 | `tests/x.ct` | `bash tests/run.sh` | S |",
        ),
    )
    errs = check_g1_card(root)
    out = emit("g1-card", root, errs)
    results.append(("任务清单缺回滚列报红", bool(errs) and "回滚方式" in out, out))

    root = base / "card_frozen"
    write_card(
        root, "v1-PH-4",
        "phase-id: v1-PH-4\nversion-minor: 4\nstatus: open\n\n"
        "# v1-PH-4 历史卡\n\n## 目标\n写于 1.10.0，字段不全\n\n## 规范版本\n\n1.10.0\n",
    )
    errs = check_g1_card(root)
    out = emit("g1-card", root, errs)
    results.append(
        ("历史卡冻结：1.10.0 且无 card-contract 不查", errs == [] and CARD_STATS["frozen"] == 1, out)
    )

    ok = True
    for name, passed, out in results:
        print(f"### {name}\n{out}\n")
        ok = ok and passed
    print("selftest:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


# ---------------------------------------------------------------------------
# spec.py 自有命令
# 以上是原参照实现的判据原文，已并入本文件（判据未改）。
# ---------------------------------------------------------------------------

import hashlib as _hashlib
import json as _json
import os as _os
import shutil as _shutil
import subprocess as _subprocess

DOC_ENG = "methodology/engineering.md"
DOC_AI = "methodology/ai-engineering.md"
BEGIN = "<!-- spec:begin"
END = "<!-- spec:end -->"
FIELDS = ["采用版本", "工程份指纹", "AI 份指纹", "工程份路径", "AI 份路径",
          "项目专属要求", "验收映射文件", "测试自证文件", "问题目录",
          "公共路径", "spec.py 路径"]
PATHS = ["验收映射文件", "测试自证文件", "问题目录"]
# 未实现的判据一律进这里并打印 skip，绝不输出 ok；release-check 汇总它们。
SKIPS: list[tuple[str, str]] = []


def _skip(name, reason):
    SKIPS.append((name, reason))


def _print_skips(skips):
    for name, reason in skips:
        print("skip %s: %s" % (name, reason))
STATUS_WORDS = {"open", "fixed", "fix_verified", "reopened",
                "rejected", "deferred", "wontfix", "superseded"}
WRITER_ROLES = {"DEV", "REV", "ARCH", "REQ"}


def _sha(path):
    h = _hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _spec_version(path):
    for line in open(path, encoding="utf-8"):
        if "spec-version" in line:
            for tok in line.replace("|", " ").replace("`", " ").split():
                if tok.count(".") == 2 and tok[0].isdigit():
                    return tok
    raise ValueError("正文缺 spec-version: %s" % path)


def _decl(root, key):
    agents = root / "AGENTS.md"
    if not agents.exists():
        return ""
    for line in agents.read_text(encoding="utf-8").splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and cells[0] == key:
            return "" if cells[1] in ("（未声明）", "-") else cells[1]
    return ""


def _block(version, esha, asha, vals):
    rows = ["| 字段 | 值 |", "| --- | --- |",
            "| 采用版本 | `%s` |" % version,
            "| 工程份指纹 | `sha256:%s` |" % esha,
            "| AI 份指纹 | `sha256:%s` |" % asha,
            "| 工程份路径 | `%s` |" % DOC_ENG,
            "| AI 份路径 | `%s` |" % DOC_AI]
    for f in FIELDS[5:]:
        default = "（无）" if f == "项目专属要求" else "（未声明）"
        rows.append("| %s | `%s` |" % (f, vals.get(f) or default))
    return "\n".join([BEGIN + " version=%s sha256=%s -->" % (version, esha[:16])] + rows + [END])


def _expected_block(root, overrides=None):
    """按当前两份正文算出受控小节全文；stamp（写）与 stamp --check（校）共用。"""
    eng, ai = root / DOC_ENG, root / DOC_AI
    if not eng.exists() or not ai.exists():
        return None, "两份正文不存在"
    vals = {f: (overrides or {}).get(f) or _decl(root, f) for f in FIELDS[5:]}
    try:
        ver_eng, ver_ai = _spec_version(eng), _spec_version(ai)
    except ValueError as e:
        return None, str(e)
    if ver_eng != ver_ai:
        return None, "两份正文版本不一致 %s / %s" % (ver_eng, ver_ai)
    return _block(ver_eng, _sha(eng), _sha(ai), vals), ""


def _stamp_check(root, overrides=None, tag="stamp --check"):
    """只读：逐字比对受控小节，任何差异（空格、顺序、多行标记）即红，报首个差异。"""
    block, err = _expected_block(root, overrides)
    if err:
        print("FAIL %s: %s" % (tag, err))
        return 1
    agents = root / "AGENTS.md"
    if not agents.exists():
        print("FAIL %s: AGENTS.md 不存在" % tag)
        return 1
    text = agents.read_text(encoding="utf-8")
    if BEGIN not in text or END not in text:
        print("FAIL %s: 受控小节缺失" % tag)
        return 1
    got = text[text.index(BEGIN): text.index(END)] + END
    if got == block:
        print("ok   %s: 受控小节与命令生成结果逐字一致" % tag)
        return 0
    gl, bl = got.splitlines(), block.splitlines()
    for i in range(max(len(gl), len(bl))):
        g = gl[i] if i < len(gl) else "<缺行>"
        want = bl[i] if i < len(bl) else "<多行>"
        if g != want:
            print("FAIL %s: 受控小节第 %d 行差异" % (tag, i + 1))
            print("  现有: %r" % g)
            print("  应为: %r" % want)
            return 1
    print("FAIL %s: 受控小节不一致" % tag)
    return 1


def cmd_stamp(root, overrides=None):
    block, err = _expected_block(root, overrides)
    if err:
        print("FAIL stamp: %s（未写入受控小节）" % err)
        return 1
    eng = root / DOC_ENG
    ai = root / DOC_AI
    agents = root / "AGENTS.md"
    text = agents.read_text(encoding="utf-8") if agents.exists() else "# AGENTS\n"
    if BEGIN in text and END in text:
        text = text[: text.index(BEGIN)] + block + text[text.index(END) + len(END):]
    else:
        text = text.rstrip() + "\n\n" + block + "\n"
    agents.write_text(text, encoding="utf-8")
    print("ok   stamp: version=%s eng=%s… ai=%s…" % (_spec_version(eng), _sha(eng)[:16], _sha(ai)[:16]))
    return 0


def cmd_verify(root):
    # 与 stamp --check 同一实现：能生成什么就能校验什么。
    return _stamp_check(root, tag="verify")


AI_REF_RE = re.compile(r"(?<![A-Za-z0-9])A\.([0-9]+(?:\.[0-9]+)*)")
ENG_REF_RE = re.compile(r"(?<![A-Za-z0-9])E\.([0-9]+(?:\.[0-9]+)*)")
BARE_REF_RE = re.compile(r"(?<![0-9A-Za-z.])([0-9]+(?:\.[0-9]+)+)(?![0-9])")
SECTION_WORD_RE = re.compile(r"第\s*([0-9]+(?:\.[0-9]+)*)\s*节")
HEADING_RE = r"^#{2,4}\s+%s\.([0-9]+(?:\.[0-9]+)*)"


def _section_numbers(path, prefix):
    nums, pattern = set(), re.compile(HEADING_RE % prefix)
    if not path.exists():
        return nums
    for line in path.read_text(encoding="utf-8").splitlines():
        m = pattern.match(line)
        if m:
            nums.add(m.group(1))
    return nums


def _looks_like_version(key):
    """三段以上且含 0 段的数字按版本号处理（2.0.0 / 1.18.0 / 0.8.3）。"""
    parts = key.split(".")
    return len(parts) >= 3 and "0" in parts


def _ref_errors(path, label, allowed, forbid_eng_refs):
    """正文里的每个节号引用都必须能在标题里找到；label 用于报错前缀。"""
    if not path.exists():
        return []
    errs = []
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if "已删除" in line:
            # 旧引用对照表：这些节号本来就只存在于历史里，行内已标注去向。
            continue
        for m in ENG_REF_RE.finditer(line):
            if m.group(1) not in allowed["E"]:
                errs.append("%s第 %d 行引用不存在的节号: E.%s" % (label, n, m.group(1)))
        for m in AI_REF_RE.finditer(line):
            if forbid_eng_refs:
                errs.append("%s第 %d 行指向 AI 份: A.%s" % (label, n, m.group(1)))
            elif m.group(1) not in allowed["A"]:
                errs.append("%s第 %d 行引用不存在的节号: A.%s" % (label, n, m.group(1)))
        for m in SECTION_WORD_RE.finditer(line):
            key = m.group(1)
            if key not in allowed["E"] and key not in allowed["A"]:
                errs.append("%s第 %d 行引用不存在的节号: %s 节" % (label, n, key))
        for m in BARE_REF_RE.finditer(line):
            key = m.group(1)
            if _looks_like_version(key):
                continue
            if key not in allowed["E"] and key not in allowed["A"]:
                errs.append("%s第 %d 行引用不存在的节号: %s" % (label, n, key))
    return errs


def cmd_g9(root):
    print("g9: 规范锚定 = 受控小节 vs 正文指纹；节号引用可解析")
    rc = cmd_verify(root)
    eng, ai = root / DOC_ENG, root / DOC_AI
    eng_nums = _section_numbers(eng, "E")
    ai_nums = _section_numbers(ai, "A")
    errs = _ref_errors(eng, "工程份", {"E": eng_nums, "A": set()}, True)
    errs += _ref_errors(ai, "AI 份", {"E": eng_nums, "A": ai_nums}, False)
    if errs:
        print("FAIL g9: 节号引用不可解析")
        for e in errs:
            print("  " + e)
        return 1
    return rc


def cmd_g0(root):
    errs = ["缺正文: " + p for p in (DOC_ENG, DOC_AI) if not (root / p).exists()]
    if cmd_verify(root) != 0:
        errs.append("受控小节校验失败（见上）")
    errs += _g0_version_landing(root)
    agents = root / "AGENTS.md"
    if agents.exists():
        text = agents.read_text(encoding="utf-8")
        if BEGIN in text and END in text:
            for line in text[text.index(BEGIN): text.index(END)].splitlines():
                if not line.strip().startswith("|"):
                    continue
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
                if cells and cells[0] not in FIELDS + ["字段", "---"] and not set(cells[0]) <= set("-: "):
                    errs.append("受控小节出现未规定字段: %s" % cells[0])
    if errs:
        print("FAIL g0")
        for e in errs:
            print("  " + e)
        return 1
    print("ok   g0: 采纳层产物齐全")
    return 0


def _tables(path):
    tables, header, sep, rows = [], None, False, []
    for line in path.read_text(encoding="utf-8").splitlines():
        t = line.strip()
        if not t.startswith("|"):
            if header:
                tables.append((header, rows))
            header, sep, rows = None, False, []
            continue
        cells = [c.strip() for c in t.strip("|").split("|")]
        if header is None:
            header = cells
        elif not sep and all(set(c) <= set("-: ") for c in cells):
            sep = True
        else:
            rows.append(cells)
    if header:
        tables.append((header, rows))
    return tables


def _check_fields(path, need):
    errs, found = [], False
    for header, rows in _tables(path):
        for n in need:
            if header.count(n) > 1:
                errs.append("%s: 字段重名 %s" % (path.name, n))
        if not all(n in header for n in need):
            continue
        found = True
        idx = {n: header.index(n) for n in need}
        for i, row in enumerate(rows, 1):
            for n, j in idx.items():
                if j >= len(row) or not row[j]:
                    errs.append("%s: 第 %d 行 %s 为空" % (path.name, i, n))
    if not found:
        errs.append("%s: 缺少字段 %s" % (path.name, "/".join(need)))
    return errs


def _file_fields(root, key, need):
    """声明文件与必填列：只判定不打印。返回 (errs, rel)。"""
    rel = _decl(root, key)
    if not rel:
        return ["未声明「%s」" % key], rel
    p = root / rel
    if not p.exists():
        return ["已声明但文件不存在: %s" % rel], rel
    return _check_fields(p, need), rel


def cmd_g2(root):
    SKIPS.clear()
    errs, rel = _file_fields(root, "验收映射文件", ["编号", "验收方式", "失败判定"])
    if errs:
        print("FAIL g2")
        for e in errs:
            print("  " + e)
        return 1
    _skip("g2-spec-acc", "spec-id ↔ ACC-* 双向可追：本仓未声明 spec 文件与 ACC 索引，未实现（E.6.4 G2）")
    _print_skips(list(SKIPS))
    return 0


TEST_FILE_RE = re.compile(
    r"(^|/)(tests?|__tests__|spec)/|(^|/)(test_[^/]+|[^/]+_test\.[A-Za-z0-9]+|[^/]+\.(test|spec)\.[A-Za-z0-9]+)$")
ASSERT_RE = re.compile(
    r"(^|[^\w])assert\b|assert(Equal|True|False|That|Is|In|Raises)\b|\bexpect\s*\(|\bshould\b|\bt\.(Error|Fatal|Fatalf)\b")
APPROVAL_RE = re.compile(r"assertion-removed:\s*(\S+)[^\n]*approved-by:\s*EDITOR")


def _assertion_files(root):
    r = _api_git(root, "ls-files")
    names = r.stdout.split() if r.returncode == 0 else []
    if not names:
        names = [p.relative_to(root).as_posix() for p in sorted(root.rglob("*"))
                 if p.is_file() and ".git" not in p.parts]
    return [rel for rel in names if TEST_FILE_RE.search(rel)]


def _assertion_count(text):
    return sum(1 for line in text.splitlines() if ASSERT_RE.search(line))


def _g5_assertions(root):
    """断言只许增：按基线逐用例比对断言行数；减少即红，除非有 EDITOR 批准且有等量补充。"""
    base = _api_base(root)
    if not base:
        _skip("g5-assertions", "无合规基线 tag（v*），断言只增未验证")
        return []
    files = _assertion_files(root)
    if not files:
        _skip("g5-assertions", "仓库无测试文件，断言只增未验证")
        return []
    total_cur = total_base = 0
    drops = []
    for rel in files:
        p = root / rel
        if not p.exists():
            continue
        cur = _assertion_count(p.read_text(encoding="utf-8", errors="ignore"))
        show = _api_git(root, "show", "%s:%s" % (base, rel))
        old = _assertion_count(show.stdout) if show.returncode == 0 else 0
        total_cur += cur
        total_base += old
        if cur < old:
            drops.append((rel, old - cur, cur, old))
    if total_base == 0:
        _skip("g5-assertions", "基线无可比断言（0 条），断言只增未验证")
        return []
    if not drops:
        return []
    corpus = [p.read_text(encoding="utf-8", errors="ignore")
              for p in list(root.rglob("*.md")) + [root / r for r in files]
              if p.exists() and ".git" not in p.parts]
    approved = {m.group(1) for t in corpus for m in APPROVAL_RE.finditer(t)}
    errs = []
    for rel, lost, cur, old in drops:
        if rel in approved and total_cur >= total_base:
            continue
        errs.append("g5-assertions: -%d 条断言减少：%s → 断言行 %d（基线 %d）"
                    % (lost, rel, cur, old))
    return errs[:5]


def cmd_g5(root):
    SKIPS.clear()
    errs, rel = _file_fields(root, "测试自证文件", ["命令", "期望结果"])
    if errs:
        print("FAIL g5")
        for e in errs:
            print("  " + e)
        return 1
    _skip("g5-red-proof", "每门禁至少 1 个负例曾变红（红证带 baseline sha）：需提交历史，未实现（E.6.4 G5）")
    extra = _g5_assertions(root)
    if extra:
        print("FAIL g5")
        for e in extra:
            print("  " + e)
        return 1
    _print_skips(list(SKIPS))
    return 0


def _front_status(text):
    """读 YAML front matter 的 status；没有前置块或没有该字段时返回 None。"""
    if not text.startswith("---"):
        return None
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None
    m = re.search(r'^status:\s*"?([^"\n]*)"?\s*$', parts[1], re.M)
    return m.group(1).strip() if m else None


def _g0_version_landing(root):
    """版本落点：实例化节必填；值是合规 `v<M>.<m>.<p>` tag 全名，或显式 none。"""
    agents = root / "AGENTS.md"
    if not agents.exists():
        return ["g0: AGENTS.md 不存在"]
    for line in agents.read_text(encoding="utf-8").splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and cells[0] == "版本落点":
            val = cells[1].strip()
            if not val:
                return ["g0: 版本落点为空（填 tag 全名或 none）"]
            if val == "none":
                return []
            if not TAG_RE.match(val):
                return ["g0: 版本落点不是合规 tag（须 v<MAJOR>.<MINOR>.<PATCH> 或 none）：%s" % val]
            r = _subprocess.run(["git", "tag", "--list", val], cwd=str(root),
                                capture_output=True, text=True)
            if r.returncode != 0 or val not in r.stdout.split():
                return ["g0: 版本落点指向不存在的 tag：%s" % val]
            return []
    return ["g0: 实例化节缺「版本落点」字段（填 tag 全名或 none）"]


def _g4_size(root):
    """g4-size：docs/** 与根级 *.md 单份 ≤ 300 行；受控小节与两份随附正文不计入。"""
    errs = []
    skip = set()
    for key in ("工程份路径", "AI 份路径"):
        rel = _decl(root, key)
        if rel:
            skip.add((root / rel).resolve())
    files = list((root / "docs").rglob("*.md")) if (root / "docs").exists() else []
    files += list(root.glob("*.md"))
    for p in sorted(set(files)):
        if p.resolve() in skip:
            continue
        text = p.read_text(encoding="utf-8")
        if p.name == "AGENTS.md" and BEGIN in text and END in text:
            text = text[: text.index(BEGIN)] + text[text.index(END) + len(END):]
        n = len(text.splitlines())
        if n > 300:
            errs.append("g4-size: %s 超过 300 行（%d）" % (p.relative_to(root), n))
    return errs


API_PATH = "docs/api/interface.list.json"
API_KINDS = ("symbol", "command", "config", "schema")
API_REQUIRED = ("kind", "name", "spec-id", "since", "source")
API_CMP = ("kind", "name", "spec-id", "since", "signature")


def _api_parse(text, tag):
    """解析一个 JSON 数组；返回（按 kind+name 排序的记录, 错误）。不解析任何语言的语法。"""
    try:
        data = _json.loads(text)
    except ValueError:
        return [], ["%s: 不是合法 JSON（需一个数组）" % tag]
    if not isinstance(data, list):
        return [], ["%s: 顶层不是数组" % tag]
    recs, errs, seen = [], [], set()
    for no, obj in enumerate(data, 1):
        if not isinstance(obj, dict):
            errs.append("%s: 第 %d 个元素不是对象" % (tag, no))
            continue
        miss = [f for f in API_REQUIRED if not str(obj.get(f, "")).strip()]
        if miss:
            errs.append("%s: 第 %d 个元素缺字段 %s" % (tag, no, "/".join(miss)))
            continue
        if obj["kind"] not in API_KINDS:
            errs.append("%s: 第 %d 个元素 kind 非法 %s" % (tag, no, obj["kind"]))
            continue
        if obj["name"] in seen:
            errs.append("%s: name 重复 %s" % (tag, obj["name"]))
            continue
        seen.add(obj["name"])
        recs.append({f: str(obj.get(f, "") or "") for f in API_CMP})
    recs.sort(key=lambda r: (r["kind"], r["name"]))
    return recs, errs


def _api_diff(cur, base):
    """cur 为命令输出、base 为基线；返回新增/删除/改动三组 (kind, name)。"""
    a = {(r["kind"], r["name"]): r for r in cur}
    b = {(r["kind"], r["name"]): r for r in base}
    added = sorted(k for k in a if k not in b)
    removed = sorted(k for k in b if k not in a)
    changed = sorted(k for k in a if k in b and a[k] != b[k])
    return added, removed, changed


def _api_refs(text, recs):
    """文档引用了哪些名字。长名先占位，避免短名吃掉长名。

    symbol 要求词边界；command/config/schema 按名字原样匹配（名字里可能含空格与点）。
    """
    hits = set()
    masked = text
    for rec in sorted(recs, key=lambda r: -len(r["name"])):
        name = rec["name"]
        if rec["kind"] == "symbol":
            found = re.search(r"(?<![A-Za-z0-9_])" + re.escape(name) + r"(?![A-Za-z0-9_])", masked)
        else:
            found = name in masked
        if found:
            hits.add(name)
            masked = masked.replace(name, "\0" * len(name))
    return hits


def _api_docs(root):
    """取值文档集合：README、docs/**/*.md、AGENTS.md 的受控小节之外区域。"""
    docs = []
    for p in root.glob("README.md"):
        docs.append((p.name, p.read_text(encoding="utf-8")))
    if (root / "docs").exists():
        for p in sorted((root / "docs").rglob("*.md")):
            docs.append((p.relative_to(root).as_posix(), p.read_text(encoding="utf-8")))
    agents = root / "AGENTS.md"
    if agents.exists():
        text = agents.read_text(encoding="utf-8")
        if BEGIN in text and END in text:
            text = text[: text.index(BEGIN)] + text[text.index(END) + len(END):]
        docs.append(("AGENTS.md", text))
    return docs


def _api_git(root, *args):
    return _subprocess.run(["git"] + list(args), cwd=str(root), capture_output=True, text=True)


def _api_changed_docs(root, base):
    changed = set()
    r = _api_git(root, "diff", "--name-only", base)
    if r.returncode == 0:
        changed |= set(r.stdout.split())
    r = _api_git(root, "ls-files", "--others", "--exclude-standard")
    if r.returncode == 0:
        changed |= set(r.stdout.split())
    return changed


def _api_stale(cur, old, changed_docs, docs):
    """第 3 道比对：引用了已变更符号、但文档未同期改动。返回 [(name, doc)]。"""
    moved = [{"kind": k[0], "name": k[1]}
             for group in _api_diff(cur, old) for k in group]
    if not moved:
        return []
    out = []
    for rel, text in docs:
        if rel in changed_docs:
            continue
        for name in sorted(_api_refs(text, moved)):
            out.append((name, rel))
    return out


def _declared_paths(root):
    """受控小节里声明为文件路径的值；这些文档视为被相应闸覆盖。"""
    out = set()
    agents = root / "AGENTS.md"
    if not agents.exists():
        return out
    text = agents.read_text(encoding="utf-8")
    if BEGIN in text and END in text:
        text = text[text.index(BEGIN):text.index(END)]
    for line in text.splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        for c in cells[1:]:
            if re.match(r"^[\w./-]+\.(md|json)$", c):
                out.add(c)
    return out


CLAIM_GATE_RE = re.compile(r"\bG[1-9]\b|g[1-9]-[a-z]+|ACC-|\bD-[0-9]+\b")
CLAIM_ANCHOR_RE = re.compile(r"[\w./-]+\.\w+:\d+")


def _unverified_claims(root):
    """claim 块内既无门禁编号也无 file:line 锚点的条数。"""
    hits = []
    for rel, text in _api_docs(root):
        inside, buf, start = False, [], 0
        for no, line in enumerate(text.splitlines(), 1):
            if "claim:begin" in line:
                inside, buf, start = True, [], no
            elif "claim:end" in line and inside:
                body = "\n".join(buf)
                if not (CLAIM_GATE_RE.search(body) or CLAIM_ANCHOR_RE.search(body)):
                    hits.append((rel, start))
                inside = False
            elif inside:
                buf.append(line)
    return hits


def _api_stale_pairs(root):
    """给 g4-metrics 用：返回 (pairs, 跳过原因)。"""
    cmd = _decl(root, "接口清单命令")
    if not cmd:
        return None, "未声明「接口清单命令」"
    try:
        r = _subprocess.run(cmd, shell=True, cwd=str(root), capture_output=True, text=True, timeout=120)
    except Exception as e:  # noqa
        return None, "生成命令失败 %s" % e
    if r.returncode != 0:
        return None, "生成命令退出码 %d" % r.returncode
    cur, errs = _api_parse(r.stdout, "g4-metrics 命令输出")
    if errs:
        return None, "命令输出不可解析"
    base = _api_base(root)
    if not base:
        return None, "无基线"
    show = _api_git(root, "show", "%s:%s" % (base, API_PATH))
    if show.returncode != 0:
        return None, "基线无清单（%s）" % base
    old, _ = _api_parse(show.stdout, "g4-metrics 基线清单")
    return _api_stale(cur, old, _api_changed_docs(root, base), _api_docs(root)), ""


def cmd_g4_metrics(root):
    """文档时效三项计数；只出数，不做通过/失败判断。"""
    docs = _api_docs(root)
    pairs, why = _api_stale_pairs(root)
    stale = sorted({rel for _name, rel in pairs}) if pairs is not None else []
    claims = _unverified_claims(root)
    covered = _declared_paths(root) | {"AGENTS.md"}
    without = [rel for rel, _ in docs if rel not in covered]
    print("g4-metrics: stale_docs=%d unverified_claims=%d docs_without_gate=%d"
          % (len(stale), len(claims), len(without)))
    for rel in stale[:5]:
        print("  stale: %s" % rel)
    for rel, no in claims[:5]:
        print("  unverified_claim: %s:%d" % (rel, no))
    for rel in without[:5]:
        print("  without_gate: %s" % rel)
    if why:
        print("  warn: %s（进未覆盖声明）" % why)
    return 0


ANCHOR_PATH_RE = re.compile(r"^[\w.-]+(?:/[\w.<>-]+)+/?$")
FENCE_RE = re.compile(r"^\s*(```|~~~)")
# 历史区：phase 卡记录当时的交付物与验收命令，planning 记录当时的树；
# 按 D0-20「历史只追加不改写」不按当前树校验，属范围定义，不是项目可选项。
ANCHOR_SKIP_PREFIXES = ("docs/phases/", "docs/planning/")


def _unfenced(text):
    out, inside = [], False
    for line in text.splitlines():
        if FENCE_RE.match(line):
            inside = not inside
            continue
        if not inside:
            out.append(line)
    return out


def _slug(heading):
    s = heading.strip().lstrip("#").strip().replace("`", "").lower()
    s = re.sub(r"[^\w\u4e00-\u9fff -]", "", s)
    return s.replace(" ", "-")


def _headings(text):
    return {_slug(l) for l in text.splitlines() if re.match(r"^#{1,6}\s", l)}


def _g4_anchors(root):
    """README/docs/AGENTS 非受控区：相对路径存在、file:line 不越界、#锚点对得上标题。"""
    errs = []
    docs = _api_docs(root)
    for rel, text in docs:
        if rel.startswith(ANCHOR_SKIP_PREFIXES):
            continue
        for no, line in enumerate(_unfenced(text), 1):
            for m in re.finditer(r"`([^`\n]+)`", line):
                tok = m.group(1).strip()
                if not tok or tok.startswith(("http://", "https://", "#", "~", "/")):
                    continue
                if any(c in tok for c in "*<> ") or tok.startswith(("git ", "python")):
                    continue
                if not (ANCHOR_PATH_RE.match(tok) or re.match(r"^[\w.-]+\.(md|json|py|sh)$", tok)):
                    continue
                if not (root / tok.rstrip("/")).exists():
                    errs.append("g4-anchors: %s:%d → %s（不存在）" % (rel, no, tok))
            for m in re.finditer(r"(?<![\w./-])([\w./-]+\.\w+):(\d+)", line):
                path, num = m.group(1), int(m.group(2))
                if path.startswith(("http", "/")):
                    continue
                target = root / path
                if not target.exists():
                    target = (root / rel).parent / path
                if not target.exists():
                    errs.append("g4-anchors: %s:%d → %s（文件不存在）" % (rel, no, path))
                    continue
                total = len(target.read_text(encoding="utf-8", errors="ignore").splitlines())
                if num < 1 or num > total:
                    errs.append("g4-anchors: %s:%d → %s:%d（越界，共 %d 行）"
                                % (rel, no, path, num, total))
            for m in re.finditer(r"\]\(([^)\s]+)\)", line):
                target = m.group(1)
                if target.startswith(("http://", "https://", "mailto:")) or "#" not in target:
                    continue
                path, anchor = target.split("#", 1)
                if path:
                    tgt = root / path
                    if not tgt.exists():
                        errs.append("g4-anchors: %s:%d → %s（不存在）" % (rel, no, target))
                        continue
                    body = tgt.read_text(encoding="utf-8", errors="ignore")
                else:
                    body = text
                if anchor and anchor not in _headings(body):
                    errs.append("g4-anchors: %s:%d → %s（锚点对不上标题）" % (rel, no, target))
    if len(errs) > 5:
        errs = errs[:5] + ["g4-anchors: 另有 %d 条未列出" % (len(errs) - 5)]
    return errs


def _api_base(root):
    """基线：API_BASE → 最近的合规 tag（`v<M>.<m>.<p>`）→ 无基线（空串）。

    不合规的 tag（如 `1.10.0`）不参与基线选取：跳过它继续往上游找；
    一个合规 tag 都没有时按无基线处理，不再回退 `HEAD^`。
    """
    env = _os.environ.get("API_BASE", "").strip()
    if env:
        return env
    r = _api_git(root, "for-each-ref", "--format=%(refname:short)", "refs/tags")
    if r.returncode != 0:
        return ""
    best, best_n = "", None
    for tag in [t.strip() for t in r.stdout.splitlines() if TAG_RE.match(t.strip())]:
        anc = _api_git(root, "merge-base", "--is-ancestor", tag, "HEAD")
        if anc.returncode != 0:
            continue
        cnt = _api_git(root, "rev-list", "--count", "%s..HEAD" % tag)
        if cnt.returncode != 0 or not cnt.stdout.strip().isdigit():
            continue
        n = int(cnt.stdout.strip())
        if best_n is None or n < best_n:
            best, best_n = tag, n
    return best


def _g4_api(root):
    """g4-api：跑声明的生成命令，比对入库清单与基线，变更集触发文档同步。"""
    cmd = _decl(root, "接口清单命令")
    if not cmd:
        print("warn g4-api: 未声明「接口清单命令」——存量兼容期，转红前须补（进未覆盖声明）")
        return []
    try:
        r = _subprocess.run(cmd, shell=True, cwd=str(root), capture_output=True, text=True, timeout=120)
    except Exception as e:  # noqa
        return ["g4-api: 生成命令失败 %s" % e]
    if r.returncode != 0:
        tail = (r.stderr or r.stdout).strip().splitlines()[-1:] or [""]
        return ["g4-api: 生成命令退出码 %d：%s" % (r.returncode, tail[0][:200])]
    cur, errs = _api_parse(r.stdout, "g4-api 命令输出")
    if errs:
        return errs
    stored_path = root / API_PATH
    if not stored_path.exists():
        return ["g4-api: 清单文件不存在 %s" % API_PATH]
    stored, errs = _api_parse(stored_path.read_text(encoding="utf-8"), "g4-api " + API_PATH)
    if errs:
        return errs

    # 第 1 道：命令输出 ↔ 入库清单
    added, removed, changed = _api_diff(cur, stored)
    if added or removed or changed:
        parts = []
        for sign, items in (("+", added), ("-", removed), ("~", changed)):
            if items:
                parts.append("%s%d（%s）" % (sign, len(items), ", ".join(n for _, n in items[:5])))
        return ["g4-api: 清单与命令输出不一致：%s" % "；".join(parts)]

    # 第 2、3 道：需要 git 基线
    base = _api_base(root)
    if not base:
        _skip("g4-api", "无合规基线 tag（v*），接口变更触发未验证（§E.8.6）")
        return []
    show = _api_git(root, "show", "%s:%s" % (base, API_PATH))
    if show.returncode != 0:
        _skip("g4-api", "基线 %s 无 %s，接口变更触发未验证（§E.8.6）" % (base, API_PATH))
        return []
    old, oerrs = _api_parse(show.stdout, "g4-api 基线清单")
    if oerrs:
        _skip("g4-api", "基线清单不可解析，接口变更触发未验证（§E.8.6）")
        return []
    moved = [{"kind": k[0], "name": k[1]}
             for group in _api_diff(cur, old) for k in group]
    if not moved:
        return []

    pairs = _api_stale(cur, old, _api_changed_docs(root, base), _api_docs(root))
    errs = ["g4-api: 接口变更未同步文档：%s → %s" % (name, rel) for name, rel in pairs]
    if len(errs) > 5:
        tail = len(errs) - 5
        errs = errs[:5] + ["g4-api: 另有 %d 条未列出" % tail]
    return errs


def cmd_g4(root):
    SKIPS.clear()
    errs = CHECKS["g4"](root) + _g4_size(root) + _g4_api(root) + _g4_anchors(root)
    skips = list(SKIPS)
    if errs:
        print(emit("g4", root, errs))
        return 1
    if skips:
        _print_skips(skips)
        return 0
    print(emit("g4", root, errs))
    return 0


def cmd_g6(root):
    rel = _decl(root, "问题目录")
    if not rel:
        print("FAIL g6: 未声明「问题目录」")
        return 1
    d = root / rel
    if not d.exists():
        print("FAIL g6: 已声明但目录不存在: %s" % rel)
        return 1
    errs, files = [], [f for f in sorted(d.glob("*.md")) if f.name != "README.md"]
    counts = {}
    for f in files:
        text = f.read_text(encoding="utf-8")
        got = {}
        lines = []
        inside = False
        for line in text.splitlines():
            if line.strip().startswith("## 台账字段"):
                inside = True
                continue
            if inside and line.strip().startswith("## "):
                break
            if inside:
                lines.append(line)
        if not lines:
            errs.append("%s: 缺少「台账字段」小节" % f.name)
        for line in lines:
            t = line.strip()
            for n in ("编号", "状态", "写者角色", "落点", "blocked_on"):
                m = re.match(r"^\|?\s*" + n + r"\s*[:|]\s*(.+?)\s*\|?\s*$", t)
                if m:
                    if n in got:
                        errs.append("%s: 字段重名 %s" % (f.name, n))
                    got[n] = m.group(1).strip("` |")
        for n in ("编号", "状态", "写者角色", "落点"):
            if not got.get(n):
                errs.append("%s: 缺少或为空 %s" % (f.name, n))
        if got.get("blocked_on") and got.get("状态") in RELEASE_CLOSED:
            errs.append("%s: 已关闭（%s）但仍标 blocked_on: %s"
                        % (f.name, got["状态"], got["blocked_on"]))
        if got.get("状态") and got["状态"] not in STATUS_WORDS:
            errs.append("%s: 非法状态值 %s" % (f.name, got["状态"]))
        if got.get("写者角色") and got["写者角色"] not in WRITER_ROLES:
            errs.append("%s: 非法写者角色 %s" % (f.name, got["写者角色"]))
        # front matter 是台账的另一半：两处都写状态，就必须一致且同属八词
        fs = _front_status(text)
        if fs is None:
            errs.append("%s: front matter 缺 status" % f.name)
        else:
            if fs not in STATUS_WORDS:
                errs.append("%s: 非法状态值（front matter） %s" % (f.name, fs))
            elif got.get("状态") and fs != got["状态"]:
                errs.append("%s: front matter 与台账状态不一致（%s vs %s）"
                            % (f.name, fs, got["状态"]))
        if got.get("状态") in STATUS_WORDS:
            counts[got["状态"]] = counts.get(got["状态"], 0) + 1
    if errs:
        print("FAIL g6")
        for e in errs:
            print("  " + e)
        return 1
    dist = " ".join("%s=%d" % (k, counts[k]) for k in sorted(counts))
    print("ok   g6: %d 条台账合法（%s）" % (len(files), dist))
    return 0


RELEASE_CLOSED = {"fix_verified", "rejected", "wontfix", "superseded"}


def _release_issues(root):
    d = root / (_decl(root, "问题目录") or "issues")
    out = []
    if not d.exists():
        return out
    for f in sorted(d.glob("*.md")):
        if f.name == "README.md":
            continue
        text = f.read_text(encoding="utf-8")
        st = _front_status(text) or ""
        m = re.search(r'^level:\s*"?([^"\n]*)"?\s*$', text, re.M)
        lvl = m.group(1).strip() if m else ""
        out.append((f.stem, lvl, st))
    return out


def _carry_section(path):
    """发布说明的「带账项」小节正文；文件或小节缺失返回 None。"""
    if not path.exists():
        return None
    lines = path.read_text(encoding="utf-8").splitlines()
    start = next((n for n, line in enumerate(lines) if "带账项" in line), None)
    if start is None:
        return None
    head = len(lines[start]) - len(lines[start].lstrip("#"))
    body = []
    for line in lines[start + 1:]:
        if head and re.match(r"^#{1,%d}\s" % head, line):
            break
        body.append(line)
    return "\n".join(body)


def cmd_tag_check(root):
    """tag 形态检查：列出全部不合规（非 `v<M>.<m>.<p>`）的 tag；列出但不追责。"""
    r = _api_git(root, "for-each-ref", "--format=%(refname:short)", "refs/tags")
    if r.returncode != 0:
        print("warn tag-check: 不是 git 仓库或 git 不可用，跳过（进未覆盖声明）")
        return 0
    tags = [t.strip() for t in r.stdout.splitlines() if t.strip()]
    bad = sorted(t for t in tags if not TAG_RE.match(t))
    if not bad:
        print("ok   tag-check: %d 个 tag 全部合规（v<MAJOR>.<MINOR>.<PATCH>）" % len(tags))
        return 0
    print("warn tag-check: 不合规（不追责）%d 个 / 共 %d 个 tag；历史存量不作基线、不要求迁移"
          % (len(bad), len(tags)))
    for t in bad:
        print("  " + t)
    return 0


def _sweep_skips(root):
    """跑一遍可自动判定的门禁，汇总它们声明的 skip（不含 g3，避免自测递归）。"""
    import contextlib
    import io
    picks = (
        ("g1", lambda: CHECKS["g1"](root)),
        ("g2", lambda: cmd_g2(root)),
        ("g4", lambda: cmd_g4(root)),
        ("g5", lambda: cmd_g5(root)),
        ("g6", lambda: cmd_g6(root)),
        ("g7", lambda: cmd_g7(root)),
        ("g8", lambda: CHECKS["g8"](root)),
        ("g9", lambda: cmd_g9(root)),
    )
    found = []
    for _, fn in picks:
        SKIPS.clear()
        with contextlib.redirect_stdout(io.StringIO()):
            fn()
        found.extend(SKIPS)
        SKIPS.clear()
    seen, uniq = set(), []
    for item in found:
        if item not in seen:
            seen.add(item)
            uniq.append(item)
    return uniq


def cmd_release_check(root):
    """发版阻断线：P0 与 DOC-* P1 全清；其余 P1/P2 带账发版须逐条列入发布说明。"""
    issues = _release_issues(root)
    unclosed = [i for i in issues if i[2] not in RELEASE_CLOSED]
    blocking = [i for i in unclosed
                if i[1] == "P0" or (i[0].startswith("DOC-") and i[1] == "P1")]
    errs = []
    if blocking:
        errs.append("发版阻断：未关闭的 P0 或 DOC-* P1：%s"
                    % ", ".join("%s(%s)" % (i[0], i[1]) for i in blocking))
    carry = [i for i in unclosed if i[1] in ("P1", "P2") and i not in blocking]
    if carry:
        rel = _decl(root, "发布说明文件") or "CHANGELOG.md"
        body = _carry_section(root / rel)
        if body is None:
            errs.append("发版阻断：发布说明 %s 缺「带账项」小节" % rel)
        else:
            missing = [i[0] for i in carry if i[0] not in body]
            if missing:
                errs.append("发版阻断：带账项未逐条列出 %s" % ", ".join(missing))
    if errs:
        print("FAIL release-check")
        for e in errs:
            print("  " + e)
        return 1
    skips = _sweep_skips(root)
    _print_skips(skips)
    print("ok   release-check: P0 与 DOC-* P1 全清；带账 %d 条（%s）；未覆盖 %d 项（见上 skip）"
          % (len(carry), _decl(root, "发布说明文件") or "CHANGELOG.md", len(skips)))
    return 0


# 本仓自己的对外接口：spec.py 的子命令。spec-id 指向定义该命令行为的条款；
# api-list 本身是工具自举命令，正文没有对应条款，如实标出冲突而不是硬凑。
API_LIST = (
    ("api-list", "E.6.7", "生成这份接口清单"),
    ("g0", "E.6.4", "采纳层产物齐全与版本落点"),
    ("g1", "E.6.4", "主张完整"),
    ("g2", "E.6.4", "验收映射"),
    ("g3", "E.6.4", "测试可跑"),
    ("g4", "E.6.4", "文档可执行与时效"),
    ("g4-anchors", "E.6.4", "路径 / 行号 / 锚点检查"),
    ("g4-api", "E.8.6", "接口清单与生成命令输出比对"),
    ("g4-metrics", "E.0.6", "文档时效三项计数"),
    ("g5", "E.6.4", "测试自证"),
    ("g5-assertions", "E.6.4", "断言只许增"),
    ("g6", "E.6.4", "台账状态机"),
    ("g7", "E.6.4", "发布物安全机械项"),
    ("g8", "E.6.4", "提交纪律"),
    ("g9", "E.6.4", "规范锚定与可解析引用"),
    ("release-check", "E.6.8", "发版阻断线"),
    ("selftest", "E.6.4", "工具自测"),
    ("stamp", "E.6.7", "写受控小节"),
    ("tag-check", "E.6.7", "tag 形态检查（不合规只列出、不追责）"),
    ("verify", "E.6.7", "只读校验受控小节"),
)


def cmd_api_list(root):
    """输出本仓接口清单（JSON 数组）；与入库的 docs/api/interface.list.json 逐字同源。"""
    src = Path(__file__).read_text(encoding="utf-8").splitlines()

    def line_of(sub):
        pat = 'cmd == "%s"' % sub
        for i, line in enumerate(src, 1):
            if pat in line:
                return i
        return 0

    recs = []
    for sub, sid, what in API_LIST:
        no = line_of(sub)
        recs.append({
            "kind": "command",
            "name": "spec.py " + sub,
            "spec-id": sid,
            "since": "2.0.0",
            "source": "spec.py:%d" % no if no else "spec.py",
            "signature": "spec.py %s [--root DIR] —— %s" % (sub, what),
        })
    recs.sort(key=lambda r: (r["kind"], r["name"]))
    print(_json.dumps(recs, ensure_ascii=False, indent=2))
    return 0


PLACEHOLDERS = {"true", ":", "exit 0", "/bin/true"}


def _cmd_gate(root, key, tag):
    c = _decl(root, key)
    if not c:
        print("FAIL %s: 未声明「%s」" % (tag, key))
        return 1
    if c.strip() in PLACEHOLDERS:
        print("FAIL %s: 占位命令（恒返回 0）: %s" % (tag, c))
        return 1
    exe = c.split()[0]
    if not _shutil.which(exe):
        print("FAIL %s: 命令不存在: %s" % (tag, exe))
        return 1
    r = _subprocess.run(c, shell=True, cwd=str(root), capture_output=True, text=True)
    tail = (r.stdout + r.stderr).strip().splitlines()[-3:]
    for line in tail:
        print("  | " + line)
    if r.returncode != 0:
        print("FAIL %s: 退出码 %d" % (tag, r.returncode))
        return 1
    print("ok   %s: %s（退出码 0）" % (tag, c))
    return 0


def cmd_g3(root):
    return _cmd_gate(root, "构建测试命令", "g3")


SECRET_RE = re.compile(r"(sk-[A-Za-z0-9]{16,}|AKIA[0-9A-Z]{16}|password\s*[:=]\s*['\"][^'\"]+)")
LOCAL_PATH_RE = re.compile(r"(/Users/|~/[A-Za-z])")
RETIRED_RE = re.compile(r"skills/")


def cmd_g7(root):
    """安全机械项：只扫发布物四件，三类规则——硬编码密钥、本机路径、已退役目录引用。"""
    rels = ["methodology/engineering.md", "methodology/ai-engineering.md", "spec.py", "AGENTS.md"]
    rules = [("硬编码密钥", SECRET_RE), ("本机绝对路径或家目录", LOCAL_PATH_RE),
             ("残留已退役目录引用", RETIRED_RE)]
    errs, scanned = [], 0
    for rel in rels:
        p = root / rel
        if not p.exists():
            errs.append("g7: 发布物缺失 %s" % rel)
            continue
        scanned += 1
        for no, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            # 规则本身的定义行会命中自己的正则，跳过这三行
            if rel == "spec.py" and line.lstrip().startswith(("SECRET_RE", "LOCAL_PATH_RE", "RETIRED_RE")):
                continue
            for name, rx in rules:
                if rx.search(line):
                    errs.append("%s:%d: %s｜%s" % (rel, no, name, line.strip()[:100]))
    if errs:
        print("FAIL g7")
        for e in errs:
            print("  " + e)
        return 1
    print("ok   g7: 3 类规则零命中（scope: 发布物 %d 件）" % scanned)
    return 0


def dispatch(argv):
    if len(argv) < 2:
        print("用法: spec.py {stamp [--check]|verify|g0..g9|g4-api|g4-anchors|g4-metrics|g5-assertions|release-check|tag-check|api-list|selftest} [--root DIR]")
        return 2
    cmd = argv[1]
    root = Path(argv[argv.index("--root") + 1]) if "--root" in argv else Path.cwd()
    if cmd == "stamp":
        ov = {}
        for flag, field in (("--acc", "验收映射文件"), ("--proof", "测试自证文件"), ("--issues", "问题目录")):
            if flag in argv:
                ov[field] = argv[argv.index(flag) + 1]
        if "--check" in argv:
            return _stamp_check(root, ov)
        return cmd_stamp(root, ov)
    if cmd == "verify":
        return cmd_verify(root)
    if cmd == "g0":
        return cmd_g0(root)
    if cmd == "g9":
        return cmd_g9(root)
    if cmd in ("g1", "g8"):
        return run(cmd, root)
    if cmd == "g4":
        return cmd_g4(root)
    if cmd == "g4-api":
        SKIPS.clear()
        errs = _g4_api(root)
        if errs:
            print("FAIL g4-api")
            for e in errs:
                print("  " + e)
            return 1
        skips = list(SKIPS)
        if skips:
            _print_skips(skips)
            return 0
        print("ok   g4-api: %s" % API_PATH)
        return 0
    if cmd == "g4-anchors":
        errs = _g4_anchors(root)
        if errs:
            print("FAIL g4-anchors")
            for e in errs:
                print("  " + e)
            return 1
        print("ok   g4-anchors: 路径/行号/锚点")
        return 0
    if cmd == "g4-metrics":
        return cmd_g4_metrics(root)
    if cmd == "g2":
        return cmd_g2(root)
    if cmd == "g3":
        return cmd_g3(root)
    if cmd == "g5":
        return cmd_g5(root)
    if cmd == "g5-assertions":
        errs = _g5_assertions(root)
        if errs:
            print("FAIL g5-assertions")
            for e in errs:
                print("  " + e)
            return 1
        print("ok   g5-assertions: 断言未减少")
        return 0
    if cmd == "release-check":
        return cmd_release_check(root)
    if cmd == "tag-check":
        return cmd_tag_check(root)
    if cmd == "api-list":
        return cmd_api_list(root)
    if cmd == "g6":
        return cmd_g6(root)
    if cmd == "g7":
        return cmd_g7(root)
    if cmd == "selftest":
        return 0 if (selftest() == 0 and selftest_spec() == 0) else 1
    print("未知子命令: " + cmd)
    return 2


def selftest_spec():
    import contextlib
    import io
    import tempfile
    passed = failed = 0

    def case(name, fn):
        nonlocal passed, failed
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                ok = fn()
        except Exception as e:  # noqa
            ok = False
            print("  %s: 异常 %s" % (name, e))
        if ok:
            passed += 1
        else:
            failed += 1
            print("  FAIL %s" % name)
            detail = buf.getvalue().rstrip()
            if detail:
                print("    " + detail.replace("\n", "\n    "))

    cmds = ("| 字段 | 值 |\n| --- | --- |\n"
            "| 构建测试命令 | `python3 -c \"raise SystemExit(0)\"` |\n"
            "| 安全扫描命令 | `python3 -c \"raise SystemExit(0)\"` |\n"
            "| 版本落点 | `none` |\n")

    with tempfile.TemporaryDirectory() as d:
        r = Path(d)
        (r / "methodology").mkdir(); (r / "docs").mkdir(); (r / "issues").mkdir()
        (r / DOC_ENG).write_text("| spec-version | `2.0.0` |\n", encoding="utf-8")
        (r / DOC_AI).write_text("| spec-version | `2.0.0` |\n", encoding="utf-8")
        (r / "docs/acc.md").write_text(
            "| 编号 | 验收方式 | 失败判定 |\n| --- | --- | --- |\n| D-1 | `make` | 非零 |\n", encoding="utf-8")
        (r / "docs/proof.md").write_text(
            "| 命令 | 期望结果 |\n| --- | --- |\n| `make` | 退出码 0 |\n", encoding="utf-8")
        (r / "issues/1.md").write_text(
            "---\nid: \"I-1\"\nstatus: \"open\"\n---\n\n"
            "## 台账字段\n\n| 字段 | 值 |\n| --- | --- |\n| 编号 | I-1 |\n| 状态 | open |\n"
            "| 写者角色 | REV |\n| 落点 | v2-PH-0 |\n", encoding="utf-8")
        (r / "AGENTS.md").write_text(cmds, encoding="utf-8")
        vals = {"验收映射文件": "docs/acc.md", "测试自证文件": "docs/proof.md", "问题目录": "issues"}

        case("stamp 建块（九项齐全）", lambda: cmd_stamp(r, vals) == 0)
        case("stamp 后 verify 绿", lambda: cmd_verify(r) == 0)
        case("g2/g5/g6 合法样例全绿", lambda: (cmd_g2(r), cmd_g5(r), cmd_g6(r)) == (0, 0, 0))

        _b2 = io.StringIO()
        with contextlib.redirect_stdout(_b2):
            _g2rc = cmd_g2(r)
        case("g2 未实现判据输出 skip 而非 ok",
             lambda: _g2rc == 0 and "skip g2-spec-acc" in _b2.getvalue()
             and "ok g2" not in _b2.getvalue())
        _b5 = io.StringIO()
        with contextlib.redirect_stdout(_b5):
            _g5rc = cmd_g5(r)
        case("g5 未实现判据输出 skip 而非 ok",
             lambda: _g5rc == 0 and "skip g5-red-proof" in _b5.getvalue()
             and "skip g5-assertions" in _b5.getvalue()
             and "ok g5" not in _b5.getvalue())
        case("g3 真命令绿", lambda: cmd_g3(r) == 0)

        (r / DOC_AI).write_text("| spec-version | `2.0.0` |\n# 追加一行，制造指纹差异\n", encoding="utf-8")
        case("值不符（指纹）判红", lambda: cmd_verify(r) == 1)
        cmd_stamp(r, vals)
        case("restamp 后回绿", lambda: cmd_verify(r) == 0)

        case("stamp --check 幂等绿", lambda: _stamp_check(r) == 0)
        a = r / "AGENTS.md"
        good = a.read_text(encoding="utf-8")
        a.write_text(good.replace("| 采用版本 | `2.0.0` |", "| 采用版本 | `2.0.1` |"),
                     encoding="utf-8")
        case("stamp --check 手改一个字符判红", lambda: _stamp_check(r) == 1)
        lines = good.splitlines()
        i = next(k for k, line in enumerate(lines) if line.startswith("| 工程份路径 |"))
        j = next(k for k, line in enumerate(lines) if line.startswith("| AI 份路径 |"))
        lines[i], lines[j] = lines[j], lines[i]
        a.write_text("\n".join(lines) + "\n", encoding="utf-8")
        case("stamp --check 字段顺序调换判红", lambda: _stamp_check(r) == 1)
        a.write_text(good.replace(BEGIN, "<!-- spec:begin version=0.0.0 -->\n" + BEGIN, 1),
                     encoding="utf-8")
        case("stamp --check 段外多插标记判红", lambda: _stamp_check(r) == 1)
        a.write_text(good, encoding="utf-8")
        case("stamp --check 恢复后回绿", lambda: _stamp_check(r) == 0)

        a = r / "AGENTS.md"
        a.write_text(a.read_text().replace("| 问题目录 | `issues` |", "| 问题目录 | （未声明） |"), encoding="utf-8")
        case("缺第九项判红", lambda: cmd_verify(r) == 1)
        cmd_stamp(r, vals)

        a.write_text(a.read_text().replace("| 构建测试命令 | `python3 -c \"raise SystemExit(0)\"` |",
                                           "| 构建测试命令 | `no-such-cmd-xyz` |"), encoding="utf-8")
        case("命令不存在判红", lambda: cmd_verify(r) == 0 and cmd_g3(r) == 1)

        a.write_text(a.read_text().replace("no-such-cmd-xyz", "true"), encoding="utf-8")
        case("占位命令判红", lambda: cmd_g3(r) == 1)

        a.write_text(a.read_text().replace("| 构建测试命令 | `true` |", "| 构建测试命令 | `` |"), encoding="utf-8")
        case("空命令判红", lambda: cmd_g3(r) == 1)

        (r / "docs/acc.md").write_text(
            "| 编号 | 验收方式 | 失败判定 | 编号 |\n| --- | --- | --- | --- |\n| D-1 | x | y | z |\n",
            encoding="utf-8")
        case("字段重名判红", lambda: cmd_g2(r) == 1)

        (r / "issues/1.md").write_text(
            "---\nid: \"I-1\"\nstatus: \"closed\"\n---\n\n"
            "## 台账字段\n\n| 字段 | 值 |\n| --- | --- |\n| 编号 | I-1 |\n| 状态 | closed |\n"
            "| 写者角色 | REV |\n| 落点 | v2-PH-0 |\n", encoding="utf-8")
        case("非法状态值判红", lambda: cmd_g6(r) == 1)

        base = ("---\nid: \"I-1\"\nstatus: \"%s\"\n---\n\n"
                "## 台账字段\n\n| 字段 | 值 |\n| --- | --- |\n| 编号 | I-1 |\n| 状态 | %s |\n"
                "| 写者角色 | REV |\n| 落点 | v2-PH-0 |\n")
        (r / "issues/1.md").write_text(base % ("verified", "verified"), encoding="utf-8")
        case("front matter status=verified 判红", lambda: cmd_g6(r) == 1)
        (r / "issues/1.md").write_text(base % ("closed", "closed"), encoding="utf-8")
        case("front matter status=closed 判红", lambda: cmd_g6(r) == 1)
        (r / "issues/1.md").write_text(base % ("fixed", "open"), encoding="utf-8")
        case("front matter 与台账不一致判红", lambda: cmd_g6(r) == 1)
        (r / "issues/1.md").write_text(base % ("open", "open"), encoding="utf-8")

        (r / "issues/1.md").write_text(
            (base % ("wontfix", "wontfix")).replace("| 落点 | v2-PH-0 |", "| 落点 | v2-PH-0 |\n| blocked_on | 待提交 |"),
            encoding="utf-8")
        case("已关闭仍标 blocked_on 判红", lambda: cmd_g6(r) == 1)
        (r / "issues/1.md").write_text(base % ("open", "open"), encoding="utf-8")
        case("blocked_on 恢复后回绿", lambda: cmd_g6(r) == 0)

        for rel in ("methodology/engineering.md", "methodology/ai-engineering.md", "spec.py"):
            p = r / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text("# fixture\n", encoding="utf-8")
        case("g7 干净发布物绿", lambda: cmd_g7(r) == 0)
        # 夹具里的违规串拆开拼，避免 g7 扫到脚本自身时把测试数据当成真命中
        (r / "methodology/engineering.md").write_text(
            "# fixture\npass" + 'word: "hunter2"\n', encoding="utf-8")
        case("g7 硬编码密钥判红", lambda: cmd_g7(r) == 1)
        (r / "methodology/engineering.md").write_text("| spec-version | `2.0.0` |\n", encoding="utf-8")
        (r / "spec.py").write_text("# fixture\nsee ski" + "lls/README.md\n", encoding="utf-8")
        case("g7 退役目录引用判红", lambda: cmd_g7(r) == 1)
        (r / "spec.py").write_text("# fixture\n", encoding="utf-8")
        case("g7 清理后回绿", lambda: cmd_g7(r) == 0)

        (r / DOC_AI).write_text("| spec-version | `2.0.0` |\n", encoding="utf-8")
        case("g0 指纹不符判红", lambda: cmd_g0(r) == 1)
        case("g9 指纹不符判红", lambda: cmd_g9(r) == 1)
        cmd_stamp(r, vals)
        case("g0/g9 restamp 后回绿", lambda: (cmd_g0(r), cmd_g9(r)) == (0, 0))

        # 单向依赖：夹具的工程份引用 AI 份，指纹仍一致，只允许这一条判红。
        eng = r / DOC_ENG
        ai_doc = r / DOC_AI
        eng.write_text("## E.6.4 门禁\n\n| spec-version | `2.0.0` |\n\n见 §A.12\n", encoding="utf-8")
        cmd_stamp(r, vals)
        case("g9 工程份引用 AI 份判红", lambda: cmd_g9(r) == 1)
        eng.write_text("## E.6.4 门禁\n\n| spec-version | `2.0.0` |\n\n见 9.8 的三类位置\n",
                       encoding="utf-8")
        cmd_stamp(r, vals)
        case("g9 工程份裸节号不可解析判红", lambda: cmd_g9(r) == 1)
        eng.write_text("## E.6.4 门禁\n\n| spec-version | `2.0.0` |\n", encoding="utf-8")
        ai_doc.write_text("| spec-version | `2.0.0` |\n\n见 §E.6.4\n", encoding="utf-8")
        cmd_stamp(r, vals)
        case("g9 AI 份可解析到工程份节号", lambda: cmd_g9(r) == 0)
        ai_doc.write_text("| spec-version | `2.0.0` |\n\n见 §A.99\n", encoding="utf-8")
        cmd_stamp(r, vals)
        case("g9 AI 份引用不存在节号判红", lambda: cmd_g9(r) == 1)
        ai_doc.write_text("| spec-version | `2.0.0` |\n", encoding="utf-8")
        cmd_stamp(r, vals)
        case("g9 恢复后回绿", lambda: cmd_g9(r) == 0)

        before = a.read_text(encoding="utf-8")
        (r / DOC_AI).write_text("# 无版本头\n", encoding="utf-8")
        case("stamp 正文缺版本判红", lambda: cmd_stamp(r, vals) == 1)
        case("stamp 缺版本不写文件", lambda: a.read_text(encoding="utf-8") == before)
        (r / DOC_AI).write_text("| spec-version | `2.0.0` |\n", encoding="utf-8")

        (r / "docs/long.md").write_text("\n".join("line %d" % i for i in range(301)) + "\n",
                                        encoding="utf-8")
        case("g4 单份文档超 300 行判红", lambda: cmd_g4(r) == 1)
        (r / "docs/long.md").unlink()
        case("g4-size 移除超限文档后不再命中", lambda: _g4_size(r) == [])

        proof = r / "docs/proof.md"
        saved = proof.read_text(encoding="utf-8")
        proof.write_text(saved.replace("| `make` | 退出码 0 |", "| `make` |  |"), encoding="utf-8")
        case("g5 期望结果为空判红", lambda: cmd_g5(r) == 1)
        proof.write_text(saved, encoding="utf-8")
        case("g5 恢复后回绿", lambda: cmd_g5(r) == 0)

        a.write_text(a.read_text().replace("| 采用版本 | `2.0.0` |", "| 采用版本 | `9.9.9` |"), encoding="utf-8")
        case("版本不符判红", lambda: cmd_verify(r) == 1)
        cmd_stamp(r, vals)

        a.write_text(a.read_text().replace("| 问题目录 | `issues` |", "| 未规定字段 | x |\n| 问题目录 | `issues` |"), encoding="utf-8")
        case("多出未规定字段判红（g0）", lambda: cmd_g0(r) == 1)
        cmd_stamp(r, vals)

        (r / "docs/proof.md").unlink()
        case("路径只验声明（文件不在 → 红且报不存在）", lambda: cmd_g5(r) == 1)

        # ---- g4-api：清单与生成命令的集合比对 ----
        api_dir = r / "docs/api"
        api_dir.mkdir(parents=True, exist_ok=True)
        gen = r / "api_list.py"
        rec = '{"kind":"command","name":"ct verify","spec-id":"S-1","since":"v1","source":"src/cli.py:1"}'
        gen.write_text("print(%r)\n" % ("[" + rec + "]"), encoding="utf-8")
        (api_dir / "interface.list.json").write_text("[" + rec + "]\n", encoding="utf-8")
        a.write_text(a.read_text(encoding="utf-8") + "| 接口清单命令 | `python3 api_list.py` |\n",
                     encoding="utf-8")
        case("g4-api 清单与输出一致（绿）", lambda: _g4_api(r) == [])
        other = '{"kind":"command","name":"ct check","spec-id":"S-1","since":"v1","source":"src/cli.py:1"}'
        (api_dir / "interface.list.json").write_text("[" + other + "]\n", encoding="utf-8")
        case("g4-api 清单与输出不一致判红", lambda: _g4_api(r) != [])
        bad = '{"kind":"module","name":"ct verify","spec-id":"S-1","since":"v1","source":"src/cli.py:1"}'
        gen.write_text("print(%r)\n" % ("[" + bad + "]"), encoding="utf-8")
        (api_dir / "interface.list.json").write_text("[" + bad + "]\n", encoding="utf-8")
        case("g4-api kind 非法判红", lambda: _g4_api(r) != [])

        with tempfile.TemporaryDirectory() as d2:
            g = Path(d2)
            (g / "docs/api").mkdir(parents=True)
            (g / "AGENTS.md").write_text("| 接口清单命令 | `python3 api_list.py` |\n", encoding="utf-8")
            old = '{"kind":"command","name":"ct verify","spec-id":"S-1","since":"v1","source":"src/cli.py:1"}'
            (g / "api_list.py").write_text("print(%r)\n" % ("[" + old + "]"), encoding="utf-8")
            (g / "docs/api/interface.list.json").write_text("[" + old + "]\n", encoding="utf-8")
            (g / "docs/guide.md").write_text("用法：`ct verify` 校验。\n", encoding="utf-8")
            ident = ["-c", "user.email=t@t", "-c", "user.name=t", "-c", "commit.gpgsign=false"]
            _subprocess.run(["git", "init"], cwd=str(g), capture_output=True, text=True)
            _subprocess.run(["git", "add", "-A"], cwd=str(g), capture_output=True, text=True)
            _subprocess.run(["git"] + ident + ["commit", "-m", "base"],
                            cwd=str(g), capture_output=True, text=True)
            _subprocess.run(["git"] + ident + ["tag", "-a", "v0.1.0", "-m", "base"],
                            cwd=str(g), capture_output=True, text=True)
            (g / "api_list.py").write_text("print('[]')\n", encoding="utf-8")
            (g / "docs/api/interface.list.json").write_text("[]\n", encoding="utf-8")
            case("g4-api 接口变更未同步文档判红", lambda: _g4_api(g) != [])
            (g / "docs/guide.md").write_text("用法见 README。\n", encoding="utf-8")
            case("g4-api 文档同步后回绿", lambda: _g4_api(g) == [])

        # ---- g4-anchors：路径 / 行号 负例 ----
        (r / "docs/nope.md").write_text("见 `missing/thing.md`。\n", encoding="utf-8")
        case("g4-anchors 路径不存在判红", lambda: _g4_anchors(r) != [])
        (r / "docs/nope.md").write_text("见 spec.py:9999。\n", encoding="utf-8")
        case("g4-anchors 行号越界判红", lambda: _g4_anchors(r) != [])
        (r / "docs/ok.md").write_text("# ok\n", encoding="utf-8")
        (r / "docs/nope.md").write_text("见 `docs/ok.md`。\n", encoding="utf-8")
        case("g4-anchors 清理后回绿", lambda: _g4_anchors(r) == [])

        case("g4-metrics 可跑（三项出数）", lambda: cmd_g4_metrics(r) == 0)

        # ---- g0 版本落点：tag 存在或 none ----
        a.write_text(a.read_text().replace("| 版本落点 | `none` |", "| 版本落点 | `v9.9.9` |"),
                     encoding="utf-8")
        case("g0 版本落点指向不存在的 tag 判红", lambda: cmd_g0(r) == 1)
        a.write_text(a.read_text().replace("| 版本落点 | `v9.9.9` |", "| 版本落点 | `` |"),
                     encoding="utf-8")
        case("g0 版本落点为空判红", lambda: cmd_g0(r) == 1)
        a.write_text(a.read_text().replace("| 版本落点 | `` |", "| 版本落点 | `none` |"),
                     encoding="utf-8")
        case("g0 版本落点 none 通过", lambda: cmd_g0(r) == 0)
        a.write_text(a.read_text().replace("| 版本落点 | `none` |", "| 版本落点 | `1.10.0` |"),
                     encoding="utf-8")
        case("g0 版本落点写非 v* tag 判红", lambda: cmd_g0(r) == 1)
        a.write_text(a.read_text().replace("| 版本落点 | `1.10.0` |", "| 版本落点 | `none` |"),
                     encoding="utf-8")

        # ---- tag-check：只列不合规（不追责）；基线只认合规 tag ----
        with tempfile.TemporaryDirectory() as d4:
            tc = Path(d4)
            (tc / "x.txt").write_text("x\n", encoding="utf-8")
            ident = ["-c", "user.email=t@t", "-c", "user.name=t", "-c", "commit.gpgsign=false"]
            _subprocess.run(["git", "init"], cwd=str(tc), capture_output=True, text=True)
            _subprocess.run(["git", "add", "-A"], cwd=str(tc), capture_output=True, text=True)
            _subprocess.run(["git"] + ident + ["commit", "-m", "base"],
                            cwd=str(tc), capture_output=True, text=True)
            _subprocess.run(["git"] + ident + ["tag", "v0.1.0"],
                            cwd=str(tc), capture_output=True, text=True)
            case("tag-check 全部合规回绿", lambda: cmd_tag_check(tc) == 0)
            case("_api_base 取合规 tag", lambda: _api_base(tc) == "v0.1.0")
            _subprocess.run(["git"] + ident + ["tag", "1.0.0"],
                            cwd=str(tc), capture_output=True, text=True)
            _buf = io.StringIO()
            with contextlib.redirect_stdout(_buf):
                _rc = cmd_tag_check(tc)
            _out = _buf.getvalue()
            case("tag-check 不合规 tag 列出且不判红", lambda: _rc == 0 and "1.0.0" in _out)
            case("_api_base 跳过不合规 tag", lambda: _api_base(tc) == "v0.1.0")
            _subprocess.run(["git"] + ident + ["tag", "-d", "v0.1.0"],
                            cwd=str(tc), capture_output=True, text=True)
            case("_api_base 无合规 tag 即无基线", lambda: _api_base(tc) == "")

        # ---- release-check：P0 / DOC-* P1 阻断，其余带账 ----
        head = "---\nid: \"%s\"\nlevel: \"%s\"\nstatus: \"open\"\n---\n"
        (r / "issues/P0-99.md").write_text(head % ("P0-99", "P0"), encoding="utf-8")
        case("release-check 未关闭 P0 阻断", lambda: cmd_release_check(r) == 1)
        (r / "issues/P0-99.md").unlink()
        (r / "issues/DOC-99.md").write_text(head % ("DOC-99", "P1"), encoding="utf-8")
        case("release-check 未关闭 DOC-* P1 阻断", lambda: cmd_release_check(r) == 1)
        (r / "issues/DOC-99.md").unlink()
        (r / "issues/P2-99.md").write_text(head % ("P2-99", "P2"), encoding="utf-8")
        case("release-check 发布说明缺失判红", lambda: cmd_release_check(r) == 1)
        (r / "CHANGELOG.md").write_text("# 1.0.0\n\n## 修复\n", encoding="utf-8")
        case("release-check 缺带账项小节判红", lambda: cmd_release_check(r) == 1)
        (r / "CHANGELOG.md").write_text("# 1.0.0\n\n## 带账项\n\n- P2-99 影响一句话\n",
                                        encoding="utf-8")
        case("release-check 带账齐全回绿", lambda: cmd_release_check(r) == 0)
        (r / "issues/P2-99.md").unlink()

        # ---- g5-assertions：断言只许增 ----
        with tempfile.TemporaryDirectory() as d3:
            g5r = Path(d3)
            (g5r / "tests").mkdir()
            tf = g5r / "tests/test_a.py"
            tf.write_text("def test_a():\n    assert 1 == 1\n    assert 2 == 2\n", encoding="utf-8")
            ident = ["-c", "user.email=t@t", "-c", "user.name=t", "-c", "commit.gpgsign=false"]
            _subprocess.run(["git", "init"], cwd=str(g5r), capture_output=True, text=True)
            _subprocess.run(["git", "add", "-A"], cwd=str(g5r), capture_output=True, text=True)
            _subprocess.run(["git"] + ident + ["commit", "-m", "base"],
                            cwd=str(g5r), capture_output=True, text=True)
            _subprocess.run(["git"] + ident + ["tag", "-a", "v0.1.0", "-m", "base"],
                            cwd=str(g5r), capture_output=True, text=True)
            tf.write_text("def test_a():\n    assert 1 == 1\n", encoding="utf-8")
            case("g5-assertions 断言减少判红", lambda: _g5_assertions(g5r) != [])
            (g5r / "reviews.md").write_text(
                "assertion-removed: tests/test_a.py 合并重复断言 approved-by: EDITOR\n",
                encoding="utf-8")
            case("g5-assertions 批准但补充不足仍红", lambda: _g5_assertions(g5r) != [])
            (g5r / "tests/test_b.py").write_text("def test_b():\n    assert 3 == 3\n",
                                                 encoding="utf-8")
            _subprocess.run(["git", "add", "-A"], cwd=str(g5r), capture_output=True, text=True)
            case("g5-assertions 批准且等量补充回绿", lambda: _g5_assertions(g5r) == [])

    print("selftest(spec): %d passed, %d failed" % (passed, failed))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    import sys as _sys
    raise SystemExit(dispatch(_sys.argv))
