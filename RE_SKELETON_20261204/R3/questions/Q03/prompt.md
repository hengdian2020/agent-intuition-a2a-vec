你在一个合成 repo 中修复问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：同一 `replay_key` 连续登记后，`ticket_stamp` 是连续整数而不是奇数戳；`try_serial` 到达上限后仍返回旧行，`terminal_stamp` 没有写入；以 `order="dedupe_first"` 调用时仍返回旧行。
