---
id: JSON-21
status: superseded
priority: P2
owner: 上游 ct/std 0.20.0（包边界）
created: 2026-11-29
last-touched: 2026-12-02
block: D-007 不采用 arena；0.23.0 在 1.2.2 下仍链接失败；待 REQ 决定是否关闭（复核日期 2026-12-16）
evidence: `ct v1.2.2`（2026-12-02 复核：0.23.0 仍链接失败，缺 `__std_arena_Arena_std_arena_ArenaOps_vtable`）；0.20.0：`std/arena/Arena.h.ct:27` 默认 strict 报 `a strict C boundary forbids '#include'`，rc=1；2026-12-02 复核 `ct/std 0.21.0`：无 `#include`，`ct build arena21.ct -I <std 0.21.0>` rc=0（见「最小复现」）
---

# JSON-21 `ct/std 0.20.0` 的 `Arena.h.ct` 在 1.2.x 默认 C 边界下不可 import

## 台账字段

| 编号 | JSON-21 |
| 状态 | open |
| 写者角色 | REQ |
| 落点 | docs/planning/ct12-upgrade-plan.md |

## 触发条件

消费方已 `ct get ct/std`（store 为 `~/.ct/pkg/ct/std/0.20.0`），按 std README 的写法：

```ct
import std::arena::Arena;

int main(void) {
    Arena a = {};
    return 0;
}
```

## 最小复现

```console
$ ct --version
ct v1.2.1
$ ct build p_arena.ct -I ~/.ct/pkg/ct/std/0.20.0 -o p_arena
.../std/0.20.0/std/arena/Arena.h.ct:27:1: error: a strict C boundary forbids '#include'; use .m.ct or <base>.shim.h
$ echo $?
1
```

加 `--c-boundary=allow` 后通过：

```console
$ ct build p_arena.ct -I ~/.ct/pkg/ct/std/0.20.0 --c-boundary=allow -o p_arena
'cc' -std=c99 -I '.ctbuild' '.ctbuild/p_arena.c' '.ctbuild/Arena.c' '-o' 'p_arena'
$ ./p_arena; echo $?
0
```

同批探针里 `import std::str::CharStr` 在默认 strict 下可编译；只有 `Arena.h.ct` 命中。

## 期望行为

`ct/std` 的 `Arena` 在 1.2.x 默认边界下可直接 import。实现方式二选一：

1. 把 `Arena.h.ct` 的 `#include` 移到 `Arena.shim.h`（编译器自动包含，std 内 `CharStr.shim.h` 已是这个形态）；
2. 或把实现拆到 `Arena.m.ct`，`.h.ct` 只留类型与 trait。

## 本包处置

- 不在本包加 `--c-boundary=allow` 作为长期契约：消费方默认不带该 flag，包不能假设它存在。
- `JSON-19` 的 arena 方案在 P1 前视为 blocked-by 本条目；`docs/review/ct-1.2-language-assessment.md` §二 #11 记录实测。

## 关联

- `issues/JSON-19.md`（arena 存储方案）
- `docs/review/ct-1.2-language-assessment.md` §二 #11、§五 #2、§六
- `issues/JSON-15.md`（本包 `.h.ct` 的同类问题，已在包内用 shim 解决）

## 处置（superseded）

D-007 明确不采用 `std::arena`；`ct/std` 的 arena 边界不再影响本包。由 D-007 取代。
