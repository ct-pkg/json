# 样例

在仓库根目录构建运行（`-I src`）：

```sh
ct build examples/read.ct -I src -o /tmp/ex_read && /tmp/ex_read
ct build examples/write.ct -I src -o /tmp/ex_write && /tmp/ex_write
ct build examples/path_set.ct -I src -o /tmp/ex_path && /tmp/ex_path
ct build examples/errors.ct -I src -o /tmp/ex_err && /tmp/ex_err
```

- `read.ct`：解码对象/数组并读取字符串。
- `write.ct`：构造对象并编码。
- `path_set.ct`：`json_set` 创建嵌套成员。
- `errors.ct`：打印错误文案与行号。
