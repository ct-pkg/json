# P-4 存储方案 A/B 复跑（ct v1.4.0，2026-12-08）

> 评估对象：JSON 树存储方案 **A（arena + 索引）** 与 **B（递归 ADT + 普通容器）**。
>
> 环境：`ct v1.4.0`（macOS arm64）；store 内 `ct/std` 有 `0.19.0`、`0.20.0`、`0.21.0`、`0.22.1`、`0.23.0`、`0.25.0`。
>
> 方法：在 **JSON 包仓库** `/Users/samxx/trae-ws/ct-json` 内复跑 P-4 探针；只读引用 ct-lang 的 `lib/core` 与 P-4 夹具，未改 CT 语言、编译器、`docs/` 或 `src/`。产物在 gitignore 的 `.ctbuild/p4/`。
>
> 结论：**B1（递归 ADT 布局）通过；B3（retain/release 胶水）主体通过，但整树零泄漏仍有三条未覆盖路径。P-4 判据 2 未通过，暂不进入 parse/emit。**
>
> 全量缺口、历史条目状态与一次性验收命令见 [2026-12-08-ct-json-gap-register.md](2026-12-08-ct-json-gap-register.md)。
>
> **2026-12-09 复审**：ct 1.4.2 + std 0.26.0 下 P-4 判据 2 已转绿（B 整树 0 泄漏），最终结论见 [2026-12-09-p4-closeout-ct-1.4.2.md](2026-12-09-p4-closeout-ct-1.4.2.md)。

## 0. 结论摘要

| # | P-4 判据 | 判定 | 证据 |
| --- | --- | --- | --- |
| 1 | 递归 ADT 生成 C 闭合布局 | **通过** | 递归 `Vec<J>` / `Map<String,J>` 编译、运行、ASan/UBSan 全绿；无 incomplete type |
| 2 | 容器/ADT 级联无泄漏、无双释放 | **不通过（B 整树口径）** | `p_lang27_cascade` 17/17 绿；B 树仍有 3 条路径泄漏，见 §3 |
| 3 | 子树跨文档语义明确 | 契约可写；实现仅部分可用 | ADT 无 `.retain()` 表面方法；`return *p` 可触发 retain，见 §4.1 |
| 4 | `Map` 键深拷贝 / `Str` owner 成本 | 可接受 | 量级沿用 2026-11-24 报告（约 14 ns/键）；本轮未重测 |
| 5 | 产出评估文档 | 满足 | 本文 |

**选择建议**：**仍以 B 为目标方案**（D-007 的值节点模型、原生 `Vec`/`Map`、`Map` 保插入序和 last-wins 都直接匹配 JSON 需求），但必须先由 CT 侧修复 §3 的 R1–R3，并用同一组探针复跑全绿；在那之前不进入 parse/emit。

**若必须在当前工具链零泄漏交付**：只有 A 能过，但需重开 D-007（arena 已被否决），并重做公开面与验收映射。

## 1. 环境与命令

```console
$ ct --version
ct v1.4.0
```

P-4 级联探针（从 ct-lang 只读复制进 JSON 仓库，core 只读软链）：

```console
$ cd /Users/samxx/trae-ws/ct-json
$ TMPDIR=$PWD/.ctbuild/p4/tmp /bin/sh .ctbuild/p4/test/ast/p_lang27_cascade.sh "$(command -v ct)"
```

> macOS 无 LeakSanitizer；泄漏统一用 `leaks --atExit`。该命令需要 task port，沙箱内会报
> `Couldn't get task port`，因此泄漏检查在沙箱外复跑。ASan 统一带 `ASAN_OPTIONS=detect_leaks=0`。

## 2. 判据 1：B1 递归 ADT 布局 —— 通过

探针（跨单元工厂返回 + 嵌套 `Vec`/`Map`）：

```ct
pub enum J {
    JNull(),
    JBool(int b),
    JNum(String lit, int kind, long long i, double d),
    JStr(String s),
    JArr(Vec<J> items),
    JObj(Map<String, J> fields),
}

pub J make_arr(void)
{
    Vec<J> v;
    v.h = 0;
    v.push(J.JStr("a".to_string()));
    v.push(J.JStr("b".to_string()));
    return J.JArr(v);
}

pub J make_obj(Str key)
{
    Map<String, J> m;
    m.h = 0;
    m.put(key, J.JStr("v".to_string()));
    return J.JObj(m);
}
```

生成 C 中 `J` 的布局与胶水均存在：

```c
struct J {
    int tag;
    union { /* JNull / JBool / JNum / JStr / JArr / JObj */ } u;
};
struct J ct_J_retain(struct J *);
void    ct_J_release(struct J *);
```

运行结果：

```console
null=0
str=5
arr=2
obj=1
nested=2
num 1.5 2 7 1.5
numkind=2
replaced=new
vec=3
map=2
done
```

ASan/UBSan stderr 为 0 字节。**判据 1 通过，B1 不再是阻塞项。**


> 续篇：[02](2026-12-08-p4-storage-ab-rerun-02.md)。
