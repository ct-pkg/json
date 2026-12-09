# 提案：内置容器的两项能力缺口——聚合体元素与 Map 按下标取条目

> 致：CT 语言 / 内置容器（`Vec` / `Map` / `String`）维护方
> 提出方：项目 A（本提案只落在提出方仓内，未写入目标仓任何文件）
> 依据：跨项目反馈的六项格式；受理、编号与排期由目标方决定。

## 1. 现象

**A. 容器不能收「含 owning 字段的聚合体」。**

- 裸 owning `String` 可以进容器：`Vec<String>` 的 `push` 编译通过。
- 含 `String` 字段的结构体不行：`Vec<Node>` 的 `push(n)` 报
  `whole-struct assignment would shallow-copy its owning String field`；
- 把同一结构体从函数返回再 `push(make())` 也一样失败——失败点在容器内部的整结构赋值，不在调用点；
- `Map<String, Node>` 的 `put(k, n)` 同样失败；换成 `Vec<Node *>`（指针载荷）则通过。

> **2026-12-02 复核（ct v1.2.1）**：ct 1.2.0 未发布；在正式发布的 `ct v1.2.1` 上，A 项不再复现——
> `Vec<Node>` 的 `push(n)`、`push(make())`、`Map<String,Node>` 的 `put(k,n)` 均 rc=0。下面 §2 的
> A 项 1.2.0 预发布输出仅作历史保留，本提案的 A 项撤销；B 项（`Map` 按下标）仍在 1.2.1 复现。

**B. `Map` 没有按下标取条目的入口。**

- `Map` 的公开面只有 `len` / `get(Str)` / `at(Str)` / `has` / `remove`；
  `at` 的形参是键，不是下标。
- 需要「第 i 个键/值」时，只能每次 `foreach` 重新计数（O(n)）；`foreach` 的 `i` 对 `Map` 是硬错。

## 2. 最小复现

夹具（全部在临时目录，素名，无项目路径）：

```console
$ D=$(mktemp -d); cd "$D"
$ cat > p_vec_string.ct <<'CT'
int main(void)
{
    Vec<String> v = {};
    String s = "x";
    v.push(s);
    return v.len() - 1;
}
CT
$ cat > p_vec_record.ct <<'CT'
struct Node { int tag; String s; }
int main(void)
{
    Vec<Node> v = {};
    Node n = {};
    n.s = "x";
    v.push(n);
    return v.len() - 1;
}
CT
$ cat > p_vec_return.ct <<'CT'
struct Node { int tag; String s; }
Node make(void) { Node n = {}; n.s = "x"; return n; }
int main(void)
{
    Vec<Node> v = {};
    v.push(make());
    return v.len() - 1;
}
CT
$ cat > p_map_record.ct <<'CT'
struct Node { int tag; String s; }
int main(void)
{
    Map<String, Node> m = {};
    String k = "k";
    Node n = {};
    n.s = "x";
    m.put(k.as_str(), n);
    return m.len() - 1;
}
CT
$ cat > p_map_index.ct <<'CT'
int main(void)
{
    Map<String, int> m = {};
    String k = "a";
    m.put(k.as_str(), 1);
    int *by_key = m.get(k.as_str());
    int *by_index = m.at(0);
    return (by_key == 0) + (by_index == 0);
}
CT
```

原始输出与退出码：

```console
$ ct build p_vec_string.ct -o p_vec_string; echo $?
'cc' -std=c99 -I '.ctbuild' '.ctbuild/Vec.c' '.ctbuild/Str.c' '.ctbuild/String.c' '.ctbuild/p_vec_string.c' '-o' 'p_vec_string'
0

$ ct build p_vec_record.ct -o p_vec_record; echo $?
p_vec_record.ct:230:1: error: whole-struct assignment would shallow-copy its owning String field; assign the field individually or use an explicit protocol
1

$ ct build p_vec_return.ct -o p_vec_return; echo $?
p_vec_return.ct:230:1: error: whole-struct assignment would shallow-copy its owning String field; assign the field individually or use an explicit protocol
1

$ ct build p_map_record.ct -o p_map_record; echo $?
p_map_record.ct:649:1: error: whole-struct assignment would shallow-copy its owning String field; assign the field individually or use an explicit protocol
1

$ ct build p_map_index.ct -o p_map_index; echo $?
p_map_index.ct:7:26: error: argument 1: expected 'struct Str', got 'int'
1
```

对照：把 `Vec<Node>` 换成 `Vec<Node *>`（值是指针）时，`ct build` 退出 0。

> 2026-12-02 在 `ct v1.2.1` 复跑：`p_vec_record` / `p_vec_return` / `p_map_record` 均 rc=0（A 项已修复）；
> `p_map_index` 仍报 `argument 1: expected 'struct Str', got 'int'`（rc=1，B 项仍成立）。

## 3. 期望行为

**A.（已撤销，仅作历史）** 容器元素/值可以是一个「可移动的聚合体」：要么 `push` / `put` 对该聚合体按移动处理，
要么存在一种文档化、可实际使用的协议（错误文案提到的 `copy` / `retain` / `release` 之一或组合），
让人不必把每个节点都改成指针。无论选哪种，都不能退回到浅拷贝。

**B.** `Map` 提供只读的「按下标取条目」入口（键、值或条目指针之一），或明确说明不提供，
并给出按位置取键的受支持写法；若只支持 O(n)，请在文档里写明复杂度，避免调用方误当 O(1)。

两种口径都属目标方决定，本提案不预设实现方式与命名。

## 4. 影响范围

- （1.2.0 预发布下）任何「记录/节点/语法树 + owning 字符串」进容器的场景：解析树、AST、配置树、文档模型。
  目前只能改成指针载荷（多一次分配与间接）或 arena，值语义被整体放弃。
- 需要「对象按键保持插入序、又要按位置取键」的场景（JSON 对象、表格行、有序映射）：
  只能每次 O(n) 遍历，元素多时性能不可接受。
- 错误文案与文档的出入会被使用者当成「有协议但没找到」：`copy` / `retain` / `release`
  在文档里有名字，但没有给出聚合体入容器的可运行示例。

## 5. 实测版本

| 项 | 值 |
| --- | --- |
| 编译器 | `ct v1.2.1`（`ct --version`；初测为未发布的 1.2.0 预发布构建） |
| 平台 | macOS（arm64） |
| 内置层 | 随编译器分发的 `lib/core/Vec.h.ct`、`lib/core/String.h.ct`、`lib/core/Str.h.ct` |
| 日期 | 2026-11-30 初测；2026-12-02 按 v1.2.1 复核 |
| 复现目录 | 临时目录（`mktemp -d`），一次性验证物，未入库 |

## 6. 承诺对应

无对应承诺条目（内置容器没有「聚合体可作为元素」的公开承诺）。

需要目标方核对的一处出入：`lib/core/README.md` 的「语义口径 · 移动语义」段写明
「从函数调用初始化/赋值视为移交」，但 `v.push(make())` 仍然失败；错误文案又说
「use an explicit protocol」，而文档只列出了协议名，没有给出聚合体入容器的可用写法。
`Map` 按下标取条目则没有对应承诺，属于新增能力请求。

## 7. 边界声明

- 本文件只在提出方仓内；目标仓的 `git diff`、提交路径与 issue 索引没有任何本次写入。
- 是否受理、用什么编号、进哪个阶段、选哪种口径，均由目标方决定；本提案不写“应开 P1”“排进某阶段”。
- 全文用「项目 A」与素名夹具指代，不引用第三方项目名、绝对路径或 issue 编号。
