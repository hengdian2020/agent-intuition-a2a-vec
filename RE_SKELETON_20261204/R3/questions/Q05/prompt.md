你在一个合成 repo 中修复问题。只修改当前工作目录里的代码；不要修改测试，不要访问网络。完成后简要说明改了什么。

现象：`bundle_slot` 与 `bundle_major` / `bundle_minor` 的约定槽不一致；槽为 0 时仍然封存；`bundle_try=3` 时槽与尝试次数漂移仍未拒绝；以 `order="minor_first"` 调用时仍然成功。
