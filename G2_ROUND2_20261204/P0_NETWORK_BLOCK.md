# P0 网络阻断自检

## 落地
`harness/sitecustomize.py` 在 Python 启动时替换/拦截：
- `socket.socket.connect` / `connect_ex`
- `socket.socket.sendto` / `sendmsg`（UDP 与无连接发送）
- `socket.getaddrinfo` / `gethostbyname` / `gethostbyname_ex`

保留 loopback / localhost 解析与连接，不阻断本机回环。

## 自检
命令：`python3 harness/network_selftest.py`

结果文件：`evidence/HARNESS/P0_NETWORK_SELFTEST.stdout`

关键输出：
```text
ALL_BLOCKED=True
```

16 个测试组合（无 agent 文件 / 有 agent 文件 × connect / connect_ex / udp_sendto / udp_sendmsg / dns_getaddrinfo / dns_gethostbyname / dns_gethostbyname_ex，另加 localhost_getaddrinfo）：外部通道均为 `blocked=true`、`outcome=RAISED`；localhost 解析为 `UNBLOCKED`。

```text
BLOCKED_CHANNELS_OK=True
LOCALHOST_OK=True
ALL_BLOCKED=True
```

## 边界
- 本机回环可用是刻意保留项，不是漏拦。
- 该阻断是装置层，不进入题面。
