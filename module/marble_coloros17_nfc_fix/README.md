# marble ColorOS 17 小米钱包及刷卡 NFC 修复 1.0.0

为 **Redmi Note 12 Turbo（`marble`）的 ColorOS 17 系统**提供小米钱包及刷卡所需的 NFC 稳定性修复。作者为烁云辉霞。安装时检查设备代号、SDK 37 和 `/vendor/etc/libnfc-mtp-SN100.conf`。后续小版本仍需自行确认 NFC 配置兼容性，升级系统前请停用并重新核对。

## 安装和使用

1. 核对 `marble_coloros17_nfc_fix-v1.0.0.zip` 与同目录的 `.zip.sha256`。在 Magisk、KernelSU 或 APatch 管理器内从本地安装 ZIP 并重启。挂载需要管理器支持并启用模块的系统文件挂载功能。检查其他模块是否同时覆盖同名配置。
2. 解锁后等待开机完成。首次修正监听掩码时，已开启的 NFC 可能短暂关闭再开启，请避开刷卡过程。若 NFC 原先关闭，模块会保持关闭。
3. 手动开启 NFC 后，在模块管理器点「执行」查看清单，也可以用 Root 终端运行下面的脚本。

```sh
sh /data/adb/modules/marble_coloros17_nfc_fix/verify.sh
```

脚本只读。`RESULT PASS` 表示当次配置与可见的运行状态符合预期。`RESULT FAIL` 时按对应行检查挂载、CRC、监听模式、硬件路由、默认支付组件及 eSE 白名单。无法读取的项目也会报失败。请在真机上继续验证选卡、亮屏和熄屏刷卡以及实际闸机表现。离线测试无法确认射频和交易结果。

## 修改范围

- 以 `marble` ColorOS 17 原始 SN100 文件为基础，保留注释、电源状态和 P61 接口。将 `DEFAULT_AID_ROUTE`、`DEFAULT_ISODEP_ROUTE`、`DEFAULT_MIFARE_CLT_ROUTE`、`DEFAULT_FELICA_CLT_ROUTE`、`DEFAULT_OFFHOST_ROUTE` 设为 `0x01`，将 `DEFAULT_SYS_CODE_ROUTE` 设为 `0x00`，将 `NXP_RESTART_RF_FOR_NFCEE_RECOVERY` 设为 `1`。重新生成 4 字节小端 IEEE CRC32。仅通过模块覆盖这两个 vendor 文件。
- 开机完成后将全局 `listenMask` 设为 `5`，保留 A 和 F 监听，关闭 B 监听。仅在本次修改成功且 `dumpsys nfc` 确认 NFC 已开启时尝试刷新一次。
- 默认支付组件为空且检测到 `io.mitsuha.wallet.consent` 时，补齐 `io.mitsuha.wallet.consent/cn.syhx.tsmcompat.EsePaymentService`。只有该包为默认支付组件时才设置 `nfc_multise_active=Embedded SE` 和 `nfc_multise_active_by_user=1`，降低插入 NFC-SIM 后被抢切的风险。保留用户选择的其他支付应用，此时小米钱包的验收项目可能失败。
- 白名单仅检查 `com.miui.tsmclient=true`。模块不安装或卸载应用，不清除数据、不退卡、不移卡，不修改 eSE 白名单或卡片内容。

## 状态和回退

用 Root 权限查看 `/data/adb/modules/marble_coloros17_nfc_fix/status.txt` 或 `logcat -s MarbleColorOS17NfcFix`。`CONFIG_NOT_MOUNTED` 时检查挂载功能及冲突，`ALLOWLIST_MISSING` 时核对原有钱包环境。`ROUTE_PRESERVED` 表示保留当前路由。遇到 `NEED_TOGGLE_NFC` 请手动关闭再打开 NFC 后重新验收。开机等待上限为 180 秒。`HOST_MISMATCH`、`PAYLOAD_MISMATCH`、`BOOT_TIMEOUT` 或备份失败时不会开始写入设置。

停用模块并重启可撤下文件覆盖。要回退设置，请用管理器卸载并重启。首次备份存放在 `/data/system/marble_coloros17_nfc_fix`，权限为 `0700`。卸载恢复 `listenMask` 与 `nfc_multise_active_by_user`，原先未设置的键会删除，成功后清理备份目录。若设置服务不可用，保留备份以便恢复，`__UNSET__` 表示原来未设置。`nfc_multise_active` 仅作备份，卸载时保留当前活动安全元件和默认支付组件。如需更改请在系统 NFC 设置中手动选择。

## 离线复现

在仓库根目录用 Python 3 和系统自带的 Shell 工具执行下列命令。

```sh
python3 tools/build_nfc_fix.py
python3 -m unittest tools/test_nfc_fix.py -v
(cd module && sha256sum -c marble_coloros17_nfc_fix-v1.0.0.zip.sha256)
```

构建脚本核对 `baseline/sn100-nfc/` 的两个样本和原始 CRC32，然后生成修复文件、构建信息及校验清单。安装时核验完整清单，运行时允许管理器清理 `README.md` 和 `customize.sh`。发布 ZIP 与摘要写到 `module/`，不含运行状态。测试仅使用临时目录中的模拟 Android 环境。
