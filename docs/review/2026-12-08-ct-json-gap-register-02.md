# ct-json Gap Register（续：P2 与验收）

> 接 [2026-12-08-ct-json-gap-register.md](2026-12-08-ct-json-gap-register.md)。

## 4. P2 记录

### G-20 `Map` 插入/查找 O(K²)

`Map<String,V>` 是插入序数组 + 线性扫描；K=4 时无感，K 千级时每对象约 0.5 ms 量级。A 若同样使用 `Map` 也承担；若 A 用 arena 键数组则可避开。不构成 A/B 的否决项，但 JSON 大对象需要知道上界。

### G-21 `parse_real` 不是 JSON 文法

```console
ll 12x: r=-1 v=0
ll space12: r=0 v=12
real 1.5x: r=-1 v=0.000
real nan: r=0 v=nan
real 1e999: r=-1 v=0.000000
```

结论：尾随垃圾/溢出会拒绝；`nan` 与前导空白会接受。JSON 侧必须：token 化后只传纯数字切片；解析后检查 `is_nan` / `is_infinite`。这是 **JSON-SIDE**，不是 CT 缺陷。

### G-22 JSON-15（ctc L0 / `ct get` 消费链）

历史记录是 `ct v0.63.2` 下 `ct get` 后 `ct build` 走 ctc L0，泛型声明报 `expected a field name`。本轮 L2 `ct build -I` 对泛型/导出 ADT 均通过，但**没有复测真实 `ct get` 安装链**。需要 CT 用当前 1.4.0 跑一次：

```console
$ ct get <json-pkg>          # 安装到 store
$ cd <consumer> && ct build main.ct -o build
```

若仍走 L0，请明确“该包需要 L2”或修 L0；若已走 L2，请回复关闭。

## 5. 已在 1.4.0 修复/通过（不要再追）

| 条目 | 复跑命令 | 结果 |
| --- | --- | --- |
| **JSON-22** `.h.ct` 导出泛型字段顺序 | `ct build -I . uf4.ct`（`Vec<Foo4>`） | **rc=0** |
| 同上 `Vec<String>` | `ct build -I . uhs.ct` | **rc=0** |
| 同上 `Map<String,int>` 字段 | `ct build -I . uhm.ct` | **rc=0** |
| 同上 `Map<String,PNode *>` | `ct build -I . upnode.ct` | **rc=0** |
| **JSON-20** `Map<String,V>` 键位-only | `ct build p.ct`（仅 `Map<String,int>` + `"k".as_str()`） | **rc=0**，运行 0 |
| **JSON-21** `std::arena` | `ct build -I std/0.25.0 prog.ct`（默认 strict） | **rc=0**，0 泄漏 |
| **B1** 递归 ADT 布局 | b1 探针 | 编译/运行/ASan/UBSan 全绿 |
| **F-05** `Map.entry(int)` | `MapEntry<String,J> e = m.entry(0)` | key=1/value=1，0 泄漏 |
| **F-06** `Option<ADT>` / `Vec<ADT>` 级联 | opt / vecj 探针 | 均 0 泄漏 |

结论：这六项不需要 CT 再投入；如果 CT 的待办里还挂着 JSON-20/21/22，请按本表关闭或改为“已修，待包侧复跑”。

## 6. JSON 侧迁移债（不是 CT 缺陷）

- 旧 `src/json.h.ct` 仍有 `#include`、`.data`、旧 `Str` 字段写法；这是 PH-7/D-007 的迁移工作，不是 CT 回归。
- JSON-15 的“消费链”需在迁移后用真实 `ct get` 复测（G-22）。
- `json_obj_key_at` 原先用 `foreach` 计数，是为绕开 `Map` 无下标；1.4.0 已有 `entry(int)`，迁移时应直接改用，不再保留绕行。

## 7. 一次性验收清单

CT 修完后，请用同一组命令复跑；全部满足才算关闭：

```console
# 1) 容器级联基线
$ cd /Users/samxx/trae-ws/ct-json
$ TMPDIR=$PWD/.ctbuild/p4/tmp /bin/sh .ctbuild/p4/test/ast/p_lang27_cascade.sh "$(command -v ct)"
# 期望：17 ok + OK，退出 0

# 2) G-01：直接返回局部容器
$ cd .ctbuild/p4/b9 && ct build -I lib prog.ct -o b9 && leaks --atExit -- ./b9
# 期望：0 leaks

# 3) G-02：指针/字段覆写
$ cd ../b5 && ct build -I lib prog.ct -o b5 && leaks --atExit -- ./b5
# 期望：0 leaks

# 4) G-03：use Drop 直接 ADT 字段
$ cd ../b7 && ct build -I lib prog.ct -o b7 && leaks --atExit -- ./b7
# 期望：0 leaks

# 5) JSON-20/22 回归
$ cd ../regress/j20 && ct build -I . p.ct -o p && ./p; echo $?
$ cd ../j22a && ct build -I . uf4.ct -o uf4 && ./uf4; echo $?
$ cd ../j22b && ct build -I . uhs.ct -o uhs && ./uhs; echo $?
$ cd ../j22c && ct build -I . uhm.ct -o uhm && ./uhm; echo $?
$ cd ../j22d && ct build -I . upnode.ct -o upnode && ./upnode; echo $?
# 期望：全部 rc=0

# 6) ASan/UBSan（所有正例）
$ cc -std=c99 -fsanitize=address,undefined -fno-omit-frame-pointer -g ...
# 期望：stderr 0 字节，退出 0
```

完整日志与源码在 `/Users/samxx/trae-ws/ct-json/.ctbuild/p4/`；P-4 的 A/B 细节见 [2026-12-08-p4-storage-ab-rerun.md](2026-12-08-p4-storage-ab-rerun.md)。

## 8. 边界与未覆盖

1. 跨文档 retain 只验证了 `return *p` 形状，没有做生命周期压力测试。
2. 双释放 / refcount 下溢无法从 CT 源码构造（ADT 无公开 release）。
3. `Map` 只测了 K=4；K 千级的曲线未测。
4. macOS `leaks` 用保守栈扫描，仍被栈引用的新值可能不计入 leak 数；本轮结论以“不可达旧值”与 ASan 为准。
5. 本清单不改变 D-007 的决策文本；只回答“1.4.0 还差什么才能做 B”。
