# marble-coloros17-nfc-fix

为 **Redmi Note 12 Turbo (`marble`) 的 ColorOS 17 系统**提供小米钱包及刷卡所需的 NFC 稳定性修复模块，支持 **Magisk / KernelSU / APatch**。

## 问题背景

在 `marble` 的 ColorOS 17 系统中使用小米钱包及公交/地铁刷卡时，可能出现“首刷成功、后续多次刷卡闸机与手机均无响应”。排查后定位到以下配置问题：

1. `/vendor/etc/libnfc-mtp-SN100.conf` 中 6 项默认路由指向了 `0x02`（UICC/SIM1），且 `NXP_RESTART_RF_FOR_NFCEE_RECOVERY` 为 `0`（NFCEE 异常恢复后不重启射频发现）。
2. ColorOS 框架读取 `global:listenMask`（默认 `7` = A\|B\|F），忽略了 `marble` 的 `ro.vendor.nfc.listen_mode.disable_tech_b=1`，导致开启了 `NFC_B_PASSIVE_LISTEN_MODE`，在读卡器轮询时容易被按 Type B (`0x81`) 误激活。
3. 默认初始化中 `nfc_multise_active_by_user` 为 `0` 且缺少默认支付组件兜底，存在路由漂移风险。

## 修复内容

- **Systemless 覆盖 `/vendor/etc/libnfc-mtp-SN100.conf` 并同步重算 `_crc`**：保留原有注释、换行与专有项，精确修改 7 行：

  | 配置项 | 原值 | 修复值 | 说明 |
  | --- | --- | --- | --- |
  | `DEFAULT_AID_ROUTE` | `0x02` | `0x01` | 默认 AID 路由指向 eSE |
  | `DEFAULT_ISODEP_ROUTE` | `0x02` | `0x01` | ISO-DEP 协议路由指向 eSE |
  | `DEFAULT_MIFARE_CLT_ROUTE` | `0x02` | `0x01` | MIFARE 路由指向 eSE |
  | `DEFAULT_FELICA_CLT_ROUTE` | `0x02` | `0x01` | FeliCa 路由指向 eSE |
  | `DEFAULT_SYS_CODE_ROUTE` | `0x02` | `0x00` | System Code 路由指向 Host |
  | `DEFAULT_OFFHOST_ROUTE` | `0x02` | `0x01` | 默认 Off-Host 路由指向 eSE |
  | `NXP_RESTART_RF_FOR_NFCEE_RECOVERY` | `0` | `1` | NFCEE 异常恢复后重启射频发现 |

  同步生成匹配的 4 字节小端 IEEE CRC32 文件 `libnfc-mtp-SN100.conf_crc`（`95ca999f`），并在安装时显式设置 SELinux 标签：`u:object_r:vendor_file:s0` 与 `u:object_r:vendor_configs_file:s0`。

- **关闭误开的 Type B 被动监听**：开机后首次备份 `global:listenMask` 并设为 `5`（保留 A + F，关闭 B）；仅在首次修改且确认 NFC 已开启时温和刷新一次 NFC 栈。
- **eSE 路由防漂移加固**：默认支付组件为空且存在 `io.mitsuha.wallet.consent` 时自动补齐（不覆盖用户已选的其他支付应用）；仅当默认支付为内置钱包时确保 `nfc_multise_active=Embedded SE` 且 `nfc_multise_active_by_user=1`。
- **只读验收与安全回退**：内置 `verify.sh` / `action.sh` 支持管理器一键只读验收；卸载重启时自动恢复首次备份的 `listenMask` 与 `nfc_multise_active_by_user`，不卸载应用、不清除数据、不退卡、不移卡、不修改 eSE 白名单。

## 安装与验收

1. 前往 [Releases](https://github.com/shuoYun114/marble-coloros17-nfc-fix/releases) 下载 `marble_coloros17_nfc_fix-v1.0.0.zip` 与 `.sha256` 并核对摘要。
2. 在 Magisk / KernelSU / APatch 管理器中刷入模块并重启手机。
   - **平时使用无需每次重启手动点「执行」**，开机后会自动生效。
3. 如需确认修复状态，可在管理器点击该模块的「执行」，或在 Root 终端运行：

   ```sh
   sh /data/adb/modules/marble_coloros17_nfc_fix/verify.sh
   ```

   输出 `RESULT PASS` 表示配置挂载、CRC32、`techMask=5`、无 Type B 被动监听、硬件路由与 eSE 白名单均符合预期。

更详细的模块说明、状态码和回退方法见 [module/marble_coloros17_nfc_fix/README.md](module/marble_coloros17_nfc_fix/README.md)。

## 验证状态

- 离线构建与单元测试：`python3 -m unittest tools/test_nfc_fix.py -v`（33 项全部通过）。
- 真机只读验收：已在 `marble` 的 ColorOS 17 设备完成安装并重启验收，23 项检查全部 `PASS`（`RESULT PASS`）。
- 闸机长期稳定性：仍待更多地铁/公交场景持续验证。

## 本地复现构建

```sh
python3 tools/build_nfc_fix.py
python3 -m unittest tools/test_nfc_fix.py -v
(cd module && sha256sum -c marble_coloros17_nfc_fix-v1.0.0.zip.sha256)
```

## 目录结构

```text
baseline/sn100-nfc/                SN100 原始配置样本与校验文件（用于可复现构建与差异核验）
module/marble_coloros17_nfc_fix/   模块源码、生成的修复配置与校验清单
tools/build_nfc_fix.py             可复现打包脚本
tools/test_nfc_fix.py              离线单元测试套件（含模拟 Android 环境）
```

## 许可与声明

- 本仓库脚本、测试与文档采用 [MIT License](LICENSE)。
- `baseline/sn100-nfc/` 中的 `libnfc-mtp-SN100.conf` 仅包含公开的 NXP NFC 配置项样本，用于可复现补丁构建与差异核验，不包含任何系统镜像、应用 APK、私钥或个人设备数据。
- **作者**：烁云辉霞（shuoYun114）
