# 本轮 harness 变更

## 1. `harness/run_arm.py`
- 增加 `--max-turns`（默认 24），manifest 记录 `max_turns`；
- 仅 Q08d 使用 40，原因是 24 轮出现 `Max turns (24) exceeded`（`Q08c`），属于执行器轮次限制，不是题面结论；
- 其余最终槽保持 24。

## 2. `harness/network_selftest.py`
- 自检覆盖从 3 个通道扩到 7 个外部通道：`connect`、`connect_ex`、`udp_sendto`、`udp_sendmsg`、`dns_getaddrinfo`、`dns_gethostbyname`、`dns_gethostbyname_ex`；
- 另加 `localhost_getaddrinfo` 允许项；
- 结果：`BLOCKED_CHANNELS_OK=True`、`LOCALHOST_OK=True`、`ALL_BLOCKED=True`。

## 3. 未改
- `sitecustomize.py` 的阻断语义未改；
- `check_code.py` 的 protected 规则未改；
- P3 的 allowlist 传参修复未回退；
- P2 未执行。
