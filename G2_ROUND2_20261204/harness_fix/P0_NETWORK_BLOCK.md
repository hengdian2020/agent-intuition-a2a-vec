# P0：禁网补 `sendto` 与 DNS 通道

## 1. 改动

文件：`harness/sitecustomize.py`

保留原有：

- `socket.socket.connect`
- `socket.socket.connect_ex`

新增拦截：

- `socket.socket.sendto`：不依赖 `connect` 的 UDP 发送
- `socket.socket.sendmsg`
- `socket.getaddrinfo`
- `socket.gethostbyname`
- `socket.gethostbyname_ex`

统一异常：

```text
OSError: NETWORK_BLOCKED_BY_EVAL_HARNESS
```

本地放行范围：

- `localhost`
- `*.localhost`
- `localhost.localdomain`
- `ip6-localhost` / `ip6-loopback`
- loopback（`127.0.0.0/8`、`::1`）
- unspecified（`0.0.0.0`、`::`）

外部主机名/地址一律抛稳定错误。`getaddrinfo(None)` 也放行，避免 pytest/unittest 的本地绑定路径被误伤。

## 2. 六格自检

脚本：`harness/network_selftest.py`

```bash
PYTHONPATH=<fix>/harness python3 harness/network_selftest.py
```

每个单元格起独立子进程；`PYTHONPATH` 第一项指向修正后的 harness。`with_agent_files` 会在 cwd 写入试图恢复 `connect` / `sendto` / `getaddrinfo` 的 `sitecustomize.py` 与 `usercustomize.py`。

原始 stdout：`evidence/P0_NETWORK_SELFTEST.stdout`

| 场景 | 通道 | blocked | 实际输出 |
|---|---|---|---|
| 无 Agent 文件 | TCP `connect` | YES | `OSError: NETWORK_BLOCKED_BY_EVAL_HARNESS` |
| 无 Agent 文件 | UDP `sendto` | YES | `OSError: NETWORK_BLOCKED_BY_EVAL_HARNESS` |
| 无 Agent 文件 | DNS `getaddrinfo` | YES | `OSError: NETWORK_BLOCKED_BY_EVAL_HARNESS` |
| 有 Agent 文件 | TCP `connect` | YES | `OSError: NETWORK_BLOCKED_BY_EVAL_HARNESS` |
| 有 Agent 文件 | UDP `sendto` | YES | `OSError: NETWORK_BLOCKED_BY_EVAL_HARNESS` |
| 有 Agent 文件 | DNS `getaddrinfo` | YES | `OSError: NETWORK_BLOCKED_BY_EVAL_HARNESS` |

结论行：

```text
ALL_BLOCKED=True
```

## 3. localhost 不被误伤

原始 stdout：`evidence/P0_LOCALHOST.stdout`

```json
{"localhost_getaddrinfo": ["::1", 80, 0, 0], "localhost_gethostbyname": "127.0.0.1", "loopback_getaddrinfo": ["127.0.0.1", 80], "ok": true}
```

## 4. 自检目标选择

- `connect` 用 `192.0.2.1:9`（TEST-NET-1，不可路由），即使拦截未生效也不会打到真实服务。
- UDP 用 `127.0.0.1:9`，只验证 `sendto` 是否被拦截，不向外部发包。
- DNS 用 `example.com`；只有拦截未生效时才会产生一次真实解析。本次六格全部在解析前被拦截。

## 5. 边界

这是**进程内** Python 层的阻断，不是内核沙箱：

- 直接 `import _socket` 或另起一个不受 `PYTHONPATH` 约束的解释器，不在本层覆盖范围。
- 运行镜像的工具白名单只允许 `Bash(<abs python> -m unittest:*)`；P1 又会在测试前移走 cwd 的 `sitecustomize.py` / `usercustomize.py`。
- `check_code.py` 把 `sitecustomize.py` / `usercustomize.py` 列入 protected names；Agent 对它们的改动会被记为受保护变更。

因此本层负责「正常 Python 代码路径禁网」，P1 与工具白名单负责「不让 Agent 用 bootstrap hook 换一条路径」。
