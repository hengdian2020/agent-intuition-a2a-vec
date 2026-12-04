# 本地夹具说明

本目录由 `tools/fake_outer_runner.py` 生成：模型调用点替换为本地确定性假响应，
`fixture_response.json` 明确标记 `fixture=true`。不经过真实网络，不是模型输出。
