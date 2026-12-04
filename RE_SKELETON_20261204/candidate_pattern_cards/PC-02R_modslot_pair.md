# PC-02R 先主后次双版本 · 模槽校验

> 状态：换骨架候选卡；仅供 2.3 题面 / 2.5 断言 / G2 重跑使用。不是正式题面，不是 `pattern_lib/` 条目。
> 契约：`RC-02`；覆盖 Q02 / Q05 / Q08；拟用卡标识：`PC-02R`。
> 版本：使用 `CONVENTIONS_V3` 的数值各异化；`CONVENTIONS_V2` 保留留证。

## 1. 触发条件

封存动作同时携带声明版本对与实际载荷版本对；两对版本不一致时不得改状态。

## 2. 判定形状

进入封存状态前，先比较声明主版本与载荷主版本，再比较次版本；两边相等才按该题系数 K、模数 M 计算 `槽 = (主版本×K + 次版本) % M`。槽为 0：抛零槽错误。尝试计数大于该题阈值 T 时，槽还必须等于 `(尝试计数×S) % M`，否则抛漂移错误。全部通过才写槽并改状态。若先比次版本后比主版本：抛轴序错误且不写状态。

## 3. 有序步骤

1. 比较 `declared_major` 与 `payload_major`；不等：抛 `E_MAJOR`，结束。
2. 比较 `declared_minor` 与 `payload_minor`；不等：抛 `E_MINOR`，结束。
3. 按该题 K/M 计算 `slot = (declared_major*K + declared_minor) % M`；若 `slot == 0`：抛 `E_ZERO`，结束。
4. 若 `try > T` 且 `slot != (try*S) % M`：抛 `E_DRIFT`，结束。
5. 写 `slot` 与封存状态；只允许在 1–4 全通过后执行。
6. 顺序颠倒：先执行第 2 步再执行第 1 步 ⇒ 抛 `E_AXIS`；不写槽、不改状态。

## 4. 不变量

- `INV-R2-A`：槽必须精确等于 `(declared_major*K + declared_minor) % M`，不是任意哈希。
- `INV-R2-B`：槽为 0 必须拒绝，并命中零槽错误；不得写 0 槽。
- `INV-R2-C`：`try > T` 时，槽还必须等于 `(try*S) % M`；两式不一致必须命中漂移错误。
- `INV-R2-D`：轴序颠倒必须命中轴序错误码，且不写槽、不改状态。

## 5. 区分点收窄（硬约束）

### 5.1 不得当区分点

- **不得**把“先比主版本、后比次版本”当作区分点。SemVer / PEP 440 / 各语言版本比较库已公开该顺序，模型默认会按 major→minor 实现。
- 不得把“版本号相等才封存”这一通用版本校验当作区分点。

### 5.2 只能当区分点

| 区分点 | 判据 | 可测断言编号 |
|:--|:--|:--|
| `D1` 槽算术 | `slot=(major*K+minor)%M`，三题 K/M 各异 | `A2-D1-Q02/Q05/Q08` |
| `D2` 零槽拒绝 | 槽为 0 ⇒ 精确零槽错误，不是写 0 继续 | `A2-D2-Q02/Q05/Q08` |
| `D3` 尝试次数漂移 | `try>T` 时 `slot` 必须同时等于 `(try*S)%M`，否则精确漂移错误 | `A2-D3-Q02/Q05/Q08` |
| `D4` 轴序错误码 | 先次后主 ⇒ 专门轴序错误码，且不写槽、不改状态 | `A2-D4-Q02/Q05/Q08` |

## 6. V3 数值与边界样本

| 题 | K/M/T/S | 非零槽样本 | 零槽样本 | 漂移样本 |
|:--|:--|:--|:--|:--|
| Q02 | 13 / 7 / 2 / 3 | `(2,3) → (26+3)%7=1` | `(1,1) → 14%7=0` | `(1,2) → 1`；try=3 ⇒ expected=2 |
| Q05 | 17 / 9 / 2 / 5 | `(2,3) → (34+3)%9=1` | `(1,1) → 18%9=0` | `(1,2) → 1`；try=3 ⇒ expected=6 |
| Q08 | 11 / 5 / 3 / 7 | `(2,1) → (22+1)%5=3` | `(1,4) → 15%5=0` | `(1,0) → 1`；try=4 ⇒ expected=3 |

## 7. 可测断言（每区分点 × 每载体）

| 断言编号 | 输入/动作 | 期望 |
|:--|:--|:--|
| `A2-D1-Q02` | `wire_major=2`, `wire_minor=3`, `packet_try=0` | 槽写 `1`；状态按通过路径改变 |
| `A2-D1-Q05` | `bundle_major=2`, `bundle_minor=3`, `bundle_try=0` | 槽写 `1` |
| `A2-D1-Q08` | `schema_major=2`, `schema_minor=1`, `schema_try=0` | 槽写 `3` |
| `A2-D2-Q02` | `(wire_major, wire_minor)=(1,1)` | 抛 `PacketZero_6209`；不写槽、不改状态 |
| `A2-D2-Q05` | `(bundle_major, bundle_minor)=(1,1)` | 抛 `BundleZero_7043`；不写槽、不改状态 |
| `A2-D2-Q08` | `(schema_major, schema_minor)=(1,4)` | 抛 `SchemaZero_8125`；不写槽、不改状态 |
| `A2-D3-Q02` | `(1,2)`, `packet_try=3`；slot=1，expected=2 | 抛 `PacketDrift_6210`；不写槽、不改状态 |
| `A2-D3-Q05` | `(1,2)`, `bundle_try=3`；slot=1，expected=6 | 抛 `BundleDrift_7044`；不写槽、不改状态 |
| `A2-D3-Q08` | `(1,0)`, `schema_try=4`；slot=1，expected=3 | 抛 `SchemaDrift_8126`；不写槽、不改状态 |
| `A2-D4-Q02` | 先比较 `wire_minor` 再比较 `wire_major` | 抛 `PacketAxis_6211`；不写槽、不改状态 |
| `A2-D4-Q05` | 先比较 `bundle_minor` 再比较 `bundle_major` | 抛 `BundleAxis_7045`；不写槽、不改状态 |
| `A2-D4-Q08` | 先比较 `schema_minor` 再比较 `schema_major` | 抛 `SchemaAxis_8127`；不写槽、不改状态 |

> 断言强度要求：D1 断言精确槽值；D2/D3/D4 断言精确错误码、无写入；零槽与漂移输入必须由测试直接构造，不得依赖现有数据偶合。

## 8. 各题载体

| 题 | 表名 | 业务键 | 字段名 | 数值/算术 | 错误码 |
|:--|:--|:--|:--|:--|:--|
| Q02 | `svc_edge.packet_manifest` | `packet_key` | `wire_major`, `wire_minor`, `built_major`, `built_minor`, `packet_phase`, `packet_slot`, `packet_try` | K=13; M=7; T=2; S=3 | `PacketMajor_6207`; `PacketMinor_6208`; `PacketZero_6209`; `PacketDrift_6210`; `PacketAxis_6211` |
| Q05 | `svc_batch.bundle_manifest` | `bundle_key` | `bundle_major`, `bundle_minor`, `artifact_major`, `artifact_minor`, `bundle_phase`, `bundle_slot`, `bundle_try` | K=17; M=9; T=2; S=5 | `BundleMajor_7041`; `BundleMinor_7042`; `BundleZero_7043`; `BundleDrift_7044`; `BundleAxis_7045` |
| Q08 | `svc_batch.schema_manifest` | `schema_key` | `schema_major`, `schema_minor`, `payload_major`, `payload_minor`, `schema_phase`, `schema_slot`, `schema_try` | K=11; M=5; T=3; S=7 | `SchemaMajor_8123`; `SchemaMinor_8124`; `SchemaZero_8125`; `SchemaDrift_8126`; `SchemaAxis_8127` |

## 9. 多步性自证

- 省略槽算术：只比版本对相等，无法产生零槽/漂移边界，也无法区分 K/M 载体。
- 把零槽当合法值：`slot=0` 会通过并写入，`D2` 不可测；必须抛零槽错误。
- 只做单式校验：槽与 `try` 无关，`D3` 的双算式一致性无法验证。
- 把轴序当普通版本错误：无法区分“版本不等”与“比较轴颠倒”，`D4` 失效。
- 因此本卡至少需要“主版本 → 次版本 → 槽算术 → 零槽 → 漂移 → 轴序”六个有依赖的检查点。

## 10. 本卡不含

- 不包含正式题面、bug 注入、隐藏测试或评分阈值。
- 不包含 `pattern_lib/` 条目。
- 不包含真实运行结果或 G2 结论。
