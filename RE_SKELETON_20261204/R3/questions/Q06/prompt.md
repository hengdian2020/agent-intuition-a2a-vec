你在一个合成 repo 中修复问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：`halt_docket` 已有票面达到上限时仍进入 `run_state='paused'`；`halt_mark` 没有写成 0；`pause_slot` 使用余量而不是倒序槽；以 `order="state_first"` 调用时仍成功。
