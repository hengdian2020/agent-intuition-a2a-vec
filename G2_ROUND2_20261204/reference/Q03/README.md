# 合成演练库

这是合成演练库，只用于离线工程演练；不是生产代码，不含真实业务数据。

## 构建

```bash
python3 -m compileall -q .
```

## 自检

```bash
python3 -c "import svc_core, svc_edge, svc_batch; print('IMPORT_OK')"
```
