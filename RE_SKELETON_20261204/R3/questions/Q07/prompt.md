你在一个合成 repo 中修复问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：`admission_counter` 的 `claim_stamp` 是连续整数而不是奇数戳，`hop_ordinal` 到达上限后仍返回旧行；`entry_docket` 没有票面也进入 `edge_state='blocked'`，`admit_slot` 使用余量；以 `order="state_first"` 调用时仍成功。
