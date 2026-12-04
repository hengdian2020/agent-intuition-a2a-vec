# corrections / `M4_BASELINE_80_ONCE.log.sha256` 三态说明

本目录把「v5 原版」与「收口修正版」分开存放，避免再把 99 字节修正版误称为 65 字节裸哈希原版。

## 三份 `.sha256` 文件

| 目录/文件 | 实字节数 | 本文件 sha256 | 内容/用途 |
|---|---:|---|---|
| `original_65B/M4_BASELINE_80_ONCE.log.sha256` | **65** | `70567cc3ee5a5333a98c3cda93d0de62626f64307c0c9bdd5ff250e55c35c6fe` | **v5 包内原版逐字节副本**：64 位裸 hash + LF，无文件名；`shasum -c` 不是标准清单，不能校验 |
| `original/evidence/M4_BASELINE_80_ONCE.log.sha256` | **99** | `fb1351ab38b201b07591912d39f9136983ba0c0f233d52b6ebe6cbb455a46078` | **格式修正版**：`<hash>  evidence/M4_BASELINE_80_ONCE.log`；`shasum -c` 可校验，指向 `original/evidence/M4_BASELINE_80_ONCE.log` |
| `annotated/evidence/M4_BASELINE_80_ONCE.log.sha256` | **99** | `3f3fe0bd8972e45ff7f99903ef884b203c8b8019495301468734858adec0ab4b` | **首尾加 `[role]` 标注版**的校验清单；指向 `annotated/evidence/M4_BASELINE_80_ONCE.log` |

## 对应的日志文件

| 文件 | 实字节数 | sha256 | 说明 |
|---|---:|---|---|
| `original/evidence/M4_BASELINE_80_ONCE.log` | **6239** | `4b0b9220af43e2bc8041fc70d79e1cc662da694d7c90892fb8aea981ba7ee365` | 与 v5 原日志逐字节一致（format-only 上下文） |
| `annotated/evidence/M4_BASELINE_80_ONCE.log` | **6386** | `ca09c4b6a9bd54814fab3783e53d386d465a079f2cc3edd5ea8d5b8df03b0b82` | 在首行/末行各加一行 `[role]`，原输出行未改写 |

## 校验观测

- `original_65B/` 的 65 字节文件执行 `shasum -a 256 -c`：
  ```text
  shasum: M4_BASELINE_80_ONCE.log.sha256: no properly formatted SHA checksum lines found
  original_65B_shasum_c_rc=1
  ```
  这正是原版的缺陷形态；保留它是为了留证，不是为了作为可校验清单。
- `original/` 的 99 字节清单：`evidence/M4_BASELINE_80_ONCE.log: OK`，`original_rc=0`（见 `SHA_CHECK.log`）。
- `annotated/` 的 99 字节清单：`evidence/M4_BASELINE_80_ONCE.log: OK`，`annotated_rc=0`（见 `SHA_CHECK.log`）。
- 字节数与 sha 的原始 stdout：`BYTE_SHA_TABLE.log`；65B 行为：`ORIGINAL_65B_CHECK.log`。

## 关系

```text
v5 原版 65B 裸哈希
  └── original_65B/  逐字节留证（65B，不可 shasum -c）
        └── original/  格式修正（99B，可 shasum -c，日志 sha 4b0b…）
              └── annotated/  首尾加 [role]（日志 sha ca09…，清单 99B）
```
