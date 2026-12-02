#!/usr/bin/env bash
#
# tools/negatives/run.sh — 门禁负例自测。
#
# 每个用例从 HEAD 导出一份干净副本，注入缺陷后跑指定门禁，要求它变红（退出码 != 0）。
# 基线是导出时的 HEAD；输出用于 docs/evidence/gate-negatives.md。
#
# 用法：bash tools/negatives/run.sh [g0|g1|g6|g7|g8 ...]
#
# License: MIT.

set -u

here="$(cd "$(dirname "$0")" && pwd)"
pkg="$(cd "$here/../.." && pwd)"
base="$(git -C "$pkg" rev-parse HEAD)"
tmp="$(mktemp -d /tmp/ctjson-neg.XXXXXX)"
trap 'rm -rf "$tmp"' EXIT

fail=0

export_tree() {
    d="$1"
    mkdir -p "$d"
    git -C "$pkg" archive "$base" | tar -x -C "$d"
}

expect_red() {
    name="$1"; gate="$2"; dir="$3"
    out="$dir/.gate.out"
    bash "$dir/tools/check.sh" "$gate" >"$out" 2>&1
    rc=$?
    if [ "$rc" -eq 0 ]; then
        printf 'NEGATIVE-FAIL %-28s gate %s stayed green\n' "$name" "$gate"
        fail=1
    elif [ "$rc" -eq 2 ]; then
        # An unimplemented gate also exits non-zero; that is not a red proof.
        printf 'NEGATIVE-FAIL %-28s gate %s skipped (rc=2), not a red\n' "$name" "$gate"
        fail=1
    else
        printf 'red ok %-31s gate %s rc=%s | %s\n' "$name" "$gate" "$rc" \
            "$(grep -m 1 -E '^(FAIL|error|.*error:)' "$out" | cut -c1-120)"
    fi
}

# expect_red_script <name> <command...> — 直接跑一个脚本，要求 rc 非 0 且非 2。
expect_red_script() {
    name="$1"; shift
    out="$tmp/.script.out"
    "$@" >"$out" 2>&1
    rc=$?
    if [ "$rc" -eq 0 ]; then
        printf 'NEGATIVE-FAIL %-28s stayed green\n' "$name"
        fail=1
    elif [ "$rc" -eq 2 ]; then
        printf 'NEGATIVE-FAIL %-28s skipped (rc=2), not a red\n' "$name"
        fail=1
    else
        printf 'red ok %-31s rc=%s | %s\n' "$name" "$rc" \
            "$(grep -m 1 -E '^(FAIL|error|.*error:)' "$out" | cut -c1-120)"
    fi
}

want="${*:-g0 g1 g2 g4 g5 g6 g7 g8 surface}"

case " $want " in
*' surface '*)
    d="$tmp/surface"; export_tree "$d"
    echo "bogus_symbol" >> "$d/docs/api-surface.txt"
    expect_red_script "surface tampered list" bash "$d/tools/export-surface.sh"
    ;;
esac

case " $want " in
*' g0 '*)
    d="$tmp/g0"; export_tree "$d"
    sed -i '' 's/version=1\.15\.0/version=1.14.0/' "$d/AGENTS.md"
    expect_red "g0 tampered block version" g0 "$d"
    ;;
esac

case " $want " in
*' g1 '*)
    d="$tmp/g1"; export_tree "$d"
    mkdir -p "$d/docs/phases/PH-1"
    cat > "$d/docs/phases/PH-1/card.md" <<'CARD'
# PH-1 卡：负例
- 编号：PH-1
- version-minor：2
- 规范版本：1.15.0
- criteria-sha256：0000000000000000000000000000000000000000000000000000000000000000
- tasks-sha256：0000000000000000000000000000000000000000000000000000000000000000

## 0. 编号与元信息
## 1. 目标
## 2. 范围
## 3. 交付物清单
## 4. 任务清单
## 5. 退出判据（冻结）
## 6. 红证方式
## 7. 依赖
## 8. 已知风险
## 9. 收口动作
CARD
    expect_red "g1 version-minor mismatch" g1 "$d"

    # g1 必须覆盖 v0-PH-* 卡：改错版本号应红，而不是因为没扫到而绿。
    d="$tmp/g1-v0"; export_tree "$d"
    sed -i '' 's/^- version-minor：7$/- version-minor：8/' "$d/docs/phases/v0-PH-7/card.md"
    expect_red "g1 v0 card version-minor" g1 "$d"

    # 第 8 列「判据复核」之外再塞一列应红。
    d="$tmp/g1-cols"; export_tree "$d"
    sed -i '' '/^| T5a / s/| S | E-P7-5 |/| S | E-P7-5 | EXTRA |/' "$d/docs/phases/v0-PH-7/card.md"
    expect_red "g1 task row 9 columns" g1 "$d"

    # 行内代码里的 `TBD` 不算待定标记；裸 TBD 仍应红。
    d="$tmp/g1-tbd"; export_tree "$d"
    printf '\nTBD pending marker\n' >> "$d/docs/requirements.md"
    expect_red "g1 bare TBD" g1 "$d"
    ;;
esac

case " $want " in
*' g2 '*)
    d="$tmp/g2"; export_tree "$d"
    sed -i '' '/^| R-A-10 /d' "$d/docs/acceptance-map.md"
    expect_red "g2 missing requirement row" g2 "$d"

    d="$tmp/g2-sym"; export_tree "$d"
    sed -i '' '/^| `json_decode` |/d' "$d/docs/acceptance-map.md"
    expect_red "g2 public symbol unmapped" g2 "$d"
    ;;
esac

case " $want " in
*' g4 '*)
    d="$tmp/g4"; export_tree "$d"
    awk 'BEGIN { for (i = 0; i < 301; i++) print "x" }' > "$d/docs/too-long.md"
    expect_red "g4 oversized document" g4 "$d"
    ;;
esac

case " $want " in
*' g5 '*)
    # g5 walks commit ancestry, so these copies need real .git history.
    d="$tmp/g5"; git clone -q "$pkg" "$d"
    sed -i '' '/^| PH3-T1 /d' "$d/docs/evidence/red-proofs.md"
    expect_red "g5 missing task row" g5 "$d"

    d="$tmp/g5-base"; git clone -q "$pkg" "$d"
    sed -i '' 's/^| PH4-T1 | e67adc5 |/| PH4-T1 | deadbee |/' "$d/docs/evidence/red-proofs.md"
    expect_red "g5 baseline not a commit" g5 "$d"

    # 子任务号（T5a/T5b）必须被红证解析器识别；坏 baseline 应红。
    d="$tmp/g5-subid"; git clone -q "$pkg" "$d"
    printf '| PH7-T5a | deadbee | `bash tools/check.sh g3` | n/a | verify-ph7 | n/a |\n' \
        >> "$d/docs/evidence/red-proofs.md"
    expect_red "g5 sub-id baseline not a commit" g5 "$d"
    ;;
esac

case " $want " in
*' g6 '*)
    d="$tmp/g6"; export_tree "$d"
    cat > "$d/issues/JSON-99.md" <<'ISSUE'
---
id: JSON-99
status: bogus
evidence: test
---

# JSON-99 negative
ISSUE
    expect_red "g6 illegal status" g6 "$d"
    ;;
esac

case " $want " in
*' g7 '*)
    d="$tmp/g7"; export_tree "$d"
    # The credential is assembled at run time: spelling it out here would make
    # g7's own repository scan hit this fixture (the gate scans tools/ too).
    printf 'token AKIA%s\n' 'ABCDEFGHIJKLMNOP' > "$d/leak.txt"
    expect_red "g7 planted secret" g7 "$d"
    ;;
esac

case " $want " in
*' g8 '*)
    d="$tmp/g8"
    git clone -q "$pkg" "$d"
    cur="$(sed -n 's/^version *= *//p' "$d/ct.pkg" | head -n 1)"
    rest="${cur#*.}"; major="${cur%%.*}"; minor="${rest%%.*}"; patch="${rest#*.}"
    patch_next="$major.$minor.$((patch + 1))"
    minor_next="$major.$((minor + 1)).0"
    sed -i '' "s/^version = $cur$/version = $patch_next/" "$d/ct.pkg"
    git -C "$d" -c user.name=neg -c user.email=neg@example.invalid \
        commit -qam 'chore: bump version without issue'
    expect_red "g8 version move without issue" g8 "$d"

    # A MINOR move is a phase closeout, not a fix: without the closed card it
    # must still fail even when the body names the phase.
    d="$tmp/g8-minor"
    git clone -q "$pkg" "$d"
    sed -i '' "s/^version = $cur$/version = $minor_next/" "$d/ct.pkg"
    git -C "$d" -c user.name=neg -c user.email=neg@example.invalid \
        commit -qam 'chore(release): PH-2 收口（v0.2.0）'
    expect_red "g8 minor without closed card" g8 "$d"

    # A semantic manifest change (not just comments) still needs a version move.
    d="$tmp/g8-sem"
    git clone -q "$pkg" "$d"
    sed -i '' 's/^requires = ct >= 0.62.0$/requires = ct >= 0.61.0/' "$d/ct.pkg"
    git -C "$d" -c user.name=neg -c user.email=neg@example.invalid \
        commit -qam 'chore: change requires without a version move'
    expect_red "g8 manifest change without version" g8 "$d"
    ;;
esac

printf 'baseline: %s\n' "$base"
exit "$fail"
