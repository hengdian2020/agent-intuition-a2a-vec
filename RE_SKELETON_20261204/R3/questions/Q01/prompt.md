你在一个合成 repo 中修复问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：同一 `retry_key` 第二次登记后，`stamp_value` 变成连续整数而不是仓库约定的奇数戳；`attempt_ordinal` 到达上限后仍返回旧行，`last_stamp` 没有写入；以 `order="dedupe_first"` 调用时仍返回旧行。
