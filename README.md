<!-- applies-to: 0.7.0 -->
# ct-json — Ct 的值节点 JSON 树

`ct-json` 是 Ct 的外部包：把一段内存里的 JSON 字节严格解码为可读写的值节点树，再把树编码回 JSON 字节。树由 `JsonTree` 持有，`JsonRef` 是树内的借用句柄；数组/对象分别用内建 `Vec` / `Map`。

- 版本：`0.7.0`（以 `ct.pkg#version` 为准）
- 规范：[docs/spec/ct-json-0.1.0.md](docs/spec/ct-json-0.1.0.md)
- 验收：[docs/acceptance-map.md](docs/acceptance-map.md)
- 变更：[CHANGELOG.md](CHANGELOG.md)

## 定位与边界

做：严格 RFC 8259 词法、值节点树读取、字符串键下标、路径写入、编码、稳定错误码与位置。

不做：流式/SAX、注释与尾逗号、JSON Schema、JSON Pointer/Patch、美化/排序、任意用户类型编码、UTF-8 规范化、BOM 剥离、数组路径下标、C ABI 承诺。

## 安装

`ct get` 把包放进 `~/.ct/pkg/<publisher>/<name>/<version>`，并在消费方根目录写 `ct.lock`（v2）；没有 `vendor/`。

```sh
ct get https://github.com/ct-pkg/json@0.7.0
# 或本地开发：ct get /path/to/ct-json
ct install
```

```ct
import json;
```

要求 `ct >= 1.5.0` 与 `ct/std 0.28.0`（`ct.pkg#requires` / `dep` 与 `//@ct-requires` 一致）。

## 快速开始

```ct
JsonTree t = {};
if (json_decode(text, len, &t) != JSON_OK) return 1;

JsonRef root = json_root(&t);
JsonRef server = root["server"];          // 或 root.get("server")
long long port = 0;
if (json_as_int(server["port"], &port) != JSON_OK) return 2;

JsonRef fresh = {};
JsonTree value = {};
json_decode("7", 1, &value);
if (json_set(root, Str::from_char_str("a.b.c"), json_node(json_root(&value))) != JSON_OK) return 3;

String out = json_encode(root);           // 树由 JsonTree 自动释放
```

完整可运行文件：[examples/](examples/README.md)（读、写、路径写入、错误、JS 风格下标）与 [docs/snippets/](docs/snippets/README.md)。

## API 索引

| 符号 | 作用 |
| --- | --- |
| `JsonTag` / `JsonCode` | 类型与错误码枚举 |
| `JsonNode` / `JsonTree` / `JsonRef` | ADT 值节点、根所有权、借用句柄 |
| `json_decode` / `json_strict_decode` | 宽松 / 严格 UTF-8 解码 |
| `json_encode` | 编码为 `String` |
| `json_root` / `json_node` | 取根句柄 / 句柄值拷贝 |
| `json_set` | 点分对象路径写入；缺失中间对象自动创建 |
| `json_tag` / `json_is_null` | 类型判别 |
| `json_as_bool` / `json_as_int` / `json_as_double` / `json_as_str` | 显式取值 |
| `json_obj_len` / `json_arr_len` / `json_member` / `json_obj_key_at` | 容器读取 |
| `v["k"]` / `v[k] = x` / `v.has(k)` / `v.remove(k)` | 字符串键下标协议 |
| `v[i]` / `v[i] = x` / `v.push(x)` | 数组下标与追加（`get(int)` / `set(int, …)`） |
| `v.set_str` / `v.set_int` / `v.set_double` / `v.set_bool` / `v.set_null` | 写入辅助 |
| `json_last_error` / `json_error_offset` / `json_error_line` / `json_error_column` | 最近一次解码错误与位置 |
| `json_message(code)` | 错误码文案（静态，不释放） |

## 限制

- **深度固定 64 层**；65 层返回 `JSON_ERR_DEPTH`。
- **数字双轨**：解析来的数字保留原文；程序写入分 int64 / double；非有限实数拒绝。
- **错误位置按字节**：`json_error_line/column` 是 1-based，列按字节计。
- **失败不返回部分树**；整棵树随 `JsonTree` 作用域结束释放。
- **每次 decode 必须传入空 `JsonTree`**；非空树返回 `JSON_ERR_TYPE`，避免覆盖旧根造成泄漏。
- **BOM 一律拒绝**；默认不校验 UTF-8，严格入口报 `JSON_ERR_UTF8`。
- **路径写入只支持对象键**：不支持数组段、转义点号；键含 `.` 请用 `set`。
- **没有流式解析、美化、键排序、JSON Pointer/Patch**。

## 版本与兼容

产品版本见 `ct.pkg#version`，按 phase 收口递增 MINOR，按 fix 递增 PATCH；phase 收口打 annotated tag。0.x 期间 API 可能变化，不承诺 C ABI。

## 许可

MIT。见 [LICENSE](LICENSE)。静态链入闭源程序只需保留版权与许可声明。

## License

MIT. See [LICENSE](LICENSE). Linking into a closed-source program only requires
keeping the copyright and permission notice.

## English summary

`ct-json` is a Ct package that decodes in-memory JSON into a value-node tree and encodes it back. Arrays and objects use built-in `Vec` / `Map`; `JsonTree` owns the root and `JsonRef` is a borrowed handle. 64-level depth cap; strict/lenient UTF-8 entries; error codes plus byte offset/line/column; `json_set` path writes. MIT licensed.
