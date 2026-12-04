# dispatch_logs —— SCNet 派单正文归档（2026-12-04 建立）

## 一、这是什么

项目根目录下历次**投递给 SCNet 的派单正文**（`scnet_*_body.txt`）的归档区。
2026-12-04 19:2x 起，这些文件统一移入本目录，根目录只保留**结论性交付件**。

## 二、为什么归档（根目录治理）

**背景**：项目根目录一度堆到 117 项，其中 28 份是 `scnet_*_body.txt` 派单正文（另有 1 份 `scnet_m4_prebody.txt`，共 **29 份**）。
派单正文是**过程材料**（发出去就基本不再看），与**结论性交付件**（回执、复核报告、判定书）混在同一层 ⇒ 目录噪音大、检索成本高。

**处置方式**：**只移动、不删除、不改内容** ⇒
1. 复制到本目录并逐份校验 sha256（28/28 一致）；
2. 校验通过后才移除根目录副本；
3. 保留 `SHA256SUMS_before.txt`（归档前清单）与 `SHA256SUMS.txt`（归档后清单）双份凭据。

**可逆性**：本目录即为完整原件，随时可复制回根目录；sha 清单可随时验证。

## 三、目录内容

| 文件 | 说明 |
|:--|:--|
| `scnet_*_body.txt`（28 份） | 派单正文原件，内容**逐字未改** |
| `scnet_m4_prebody.txt`（1 份） | M4 开工前置派单正文，同批归档 |
| `SHA256SUMS_before.txt` | 归档**前** 28 份的 sha256（归档留证） |
| `SHA256SUMS.txt` | 归档**后** 29 份的 sha256（当前权威清单） |

## 四、时间线（按派单主题分组）

| 主题 | 文件 | 时间 |
|:--|:--|:--|
| M4 / v4 收口 | `scnet_v4op_body.txt`、`scnet_v41_body.txt`、`scnet_v5close_body.txt`、`scnet_m4_prebody.txt` | 12-03 21:31 – 12-04 09:53 |
| G2 第一/二轮探测 | `scnet_next_body.txt`、`scnet_final_body.txt`、`scnet_fix2_body.txt`、`scnet_de_body.txt`、`scnet_de2_body.txt`、`scnet_de3_body.txt`、`scnet_g2probe_body.txt`、`scnet_g2r2_body.txt`、`scnet_g2r2_delta_body.txt`、`scnet_g2r2_delta2_body.txt` | 12-03 23:17 – 12-04 12:56 |
| 装置缺陷排查 | `scnet_netfix_body.txt`、`scnet_smokefix_body.txt`、`scnet_ranfix_body.txt`、`scnet_nudge_body.txt`、`scnet_mismatch_body.txt`、`scnet_detect_impl_body.txt`、`scnet_detect_final_body.txt`、`scnet_p4detect_body.txt`、`scnet_g2_node_fix_body.txt` | 12-04 09:19 – 12-04 17:11 |
| EPG / 载体 | `scnet_epg_selftest_body.txt`、`scnet_contam_body.txt`、`scnet_carrier_body.txt` | 12-04 09:19 – 12-04 13:29 |
| **换骨架（主线）** | `scnet_reskeleton_body.txt`、`scnet_reskeleton_r2_body.txt`、`scnet_reskeleton_r3_body.txt` | 12-04 16:14 – 16:54 |

## 五、约定

1. **新派单一律直接写入本目录**，命名 `scnet_<主题>_body[_<轮次>].txt`，不要再落根目录。
2. 每次归档后**必须更新 `SHA256SUMS.txt`**。
3. 派单正文是**过程材料**；**结论以回执/复核文件为准**，两者不要混引。
4. 需要引用派单原文时，从本目录读取，并在交付件中注明文件名 + sha256 前 16 位。

## 六、验证

```bash
cd archive/dispatch_logs
shasum -a 256 -c SHA256SUMS.txt          # 逐份验证当前内容
diff <(sort SHA256SUMS_before.txt) <(grep -v prebody SHA256SUMS.txt | sort)   # 与归档前清单比对
```
