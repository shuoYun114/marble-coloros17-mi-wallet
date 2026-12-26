# marble-coloros17-mi-wallet

为 **Redmi Note 12 Turbo (`marble`) 的 ColorOS 17（Android API 37）系统**提供小米钱包及刷卡的完整开源兼容方案，包含系统/账号/智能卡 Hook 源码、Magisk / KernelSU / APatch 模块脚本、ROM 内置集成资料以及 NFC 稳定性修复模块。

> **开源边界声明**：本仓库仅开源兼容方案的**源代码、脚本、权限配置、文档、差异样本与离线测试**，**不包含**任何刷机包、系统镜像、原厂应用 APK、原生库（`.so` / `mlipayd`）、框架 DEX/JAR 或签名私钥。

---

## 方案组成

| 模块 / 目录 | 说明 |
| --- | --- |
| [`hook/wallet-all-in-one/`](hook/wallet-all-in-one/) | **合并版 LSPosed Hook（v1.0.3，推荐）**：统一包含系统扫描隔离、账号框架兼容、TSM 设备标识/路由/隐私声明页与双击电源键换卡适配 |
| [`hook/account-framework-compat/`](hook/account-framework-compat/) | 原独立小米账号框架兼容 Hook 源码与说明 |
| [`hook/tsm-isolated-install/`](hook/tsm-isolated-install/) | 原独立智能卡独立 UID 安装与适配 Hook 源码与说明 |
| [`hook/common/`](hook/common/) | 公共 `HexCompatV2` 适配源码（替代已移除的两个 `HexEncoding` 调用） |
| [`module/syhx_wallet_restore/`](module/syhx_wallet_restore/) | **完整小米钱包整合恢复模块（v1.0.5）**脚本、配置模板与只读验收工具（构建时需自备原厂 APK 与 SDK/vendor 依赖） |
| [`module/marble_coloros17_nfc_fix/`](module/marble_coloros17_nfc_fix/) | **NFC 稳定性修复模块（v1.0.0）**，可直接刷入，修复 SN100 默认路由、NFCEE 异常恢复重启射频、Type B 误激活监听与 eSE 路由防漂移（Release 提供直刷包） |
| [`module/miui_*_compat/`](module/) | 早期拆分的四个独立兼容模块脚本与权限 XML（`micloud_sdk` / `mlipay_vendor` / `system_sdk` / `tsm_host`） |
| [`rom-integration/`](rom-integration/) | ROM 开发者内置集成指南（v1.0.5）、配置模板、特权权限白名单、双向 NFC 验收表与只读采集脚本 |
| [`tools/`](tools/) | 全部构建、打包、框架 Hex 适配、UI/NFC 诊断与离线单元测试脚本 |
| [`baseline/sn100-nfc/`](baseline/sn100-nfc/) | 公开 SN100 NFC 配置样本与 CRC32 校验，用于可复现补丁构建与差异核验 |

---

## 核心技术思路

1. **原版智能卡独立 UID 安装与权限映射**（`IsolationEntry.java`）：仅针对 `com.miui.tsmclient` 且签名与 SHA-256 精确匹配的原版 APK，在 Package Manager 扫描前清除 `android.uid.nfc` 共享 UID 声明，并追加宿主等价的 `com.oplus.permission.ACCESS_ESE` 权限请求，避免破坏原版字节与小米签名；配合 `privapp-permissions-syhx-tsm.xml` 授予必要特权权限。
2. **账号与框架兼容**（`FrameworkEntry.java` + `HexCompatV2.java`）：仅在 `com.xiaomi.account` 进程注入兼容类；`miui.sedc` 缺失时安全报告硬件签名不支持，缺省 MIUI Telephony / Intent 接口回退至原生实现。
3. **智能卡运行时适配**（`NfcRouteCompat.java` / `DeviceIdentityCompat.java` / `ConsentActivity.java`）：根据真实 `nfc_multise_active` 返回 eSE 路由状态；仅在宿主缺少 `getVAID` 且原设备标识为空时走系统权限控制的真实 IMEI 回退（日志不打印标识值）；原生页面承接缺失的隐私声明入口。
4. **双击电源键换卡适配**（`PowerShortcutCompat.java`）：适配 Oplus `PhoneWindowManagerExtImpl` 多击逻辑，保留亮屏与熄屏/锁屏双击打开换卡页，不改变单击/三击/长按行为。
5. **eSE 白名单与 NFC 稳定性加固**（`syhx_wallet_restore` + `marble_coloros17_nfc_fix`）：
   - 在 `/data/vendor/secure_element/oplus_smartcard_access_list.conf` 的 `[ESE_WHITELIST_APP]` 中仅写入 `com.miui.tsmclient=true`（保留其它项并先备份）。
   - 修复 `/vendor/etc/libnfc-mtp-SN100.conf` 中 6 项默认路由（5 项指向 eSE `0x01`，System Code 指向 Host `0x00`），开启 `NXP_RESTART_RF_FOR_NFCEE_RECOVERY=1`，重算 4 字节小端 CRC32（`95ca999f`），安装时显式设置 `vendor_file` / `vendor_configs_file` SELinux 标签。
   - 开机将 `global:listenMask` 设为 `5`（保留 A + F，关闭误开的 Type B 被动监听）；仅当默认支付组件为空且存在 `io.mitsuha.wallet.consent` 时补齐默认支付，并确保 `nfc_multise_active=Embedded SE`、`nfc_multise_active_by_user=1`。

---

## Release 下载与使用

前往 [Releases](https://github.com/shuoYun114/marble-coloros17-mi-wallet/releases) 获取全部安装包及同名 `.sha256` 校验文件：

- `syhx_wallet_restore-v1.0.5.zip`：完整小米钱包整合恢复模块（内置合并 LSPosed 模块、原版应用与依赖、双击电源键兼容与只读验收脚本）。
- `wallet-compat.apk`：独立合并版 LSPosed 模块（「小米钱包兼容 · 烁云辉霞」），作用域为系统框架（`android`）、小米账号（`com.xiaomi.account`）、智能卡（`com.miui.tsmclient`）。
- `marble_coloros17_nfc_fix-v1.0.0.zip`：`NFC` 稳定性修复模块，适用于已内置小米钱包及刷卡环境的 `marble` ColorOS 17 系统：
  1. 在 Magisk / KernelSU / APatch 刷入后重启，平时无需每次手动点「执行」。
  2. 需要核验时点击模块的「执行」或运行：

     ```sh
     sh /data/adb/modules/marble_coloros17_nfc_fix/verify.sh
     ```

     输出 `RESULT PASS` 即为全部通过。

---

## 本地构建与测试

### 1. NFC 稳定性修复模块（零外部依赖，开箱可复现）

```sh
python3 tools/build_nfc_fix.py
python3 -m unittest tools/test_nfc_fix.py -v
(cd module && sha256sum -c marble_coloros17_nfc_fix-v1.0.0.zip.sha256)
```

### 2. 完整钱包恢复模块 / 合并 Hook（需自备本地输入）

构建 `syhx_wallet_restore` 与 `wallet-compat.apk` 前，请先从自有设备/合法来源准备以下文件并自行配置签名证书（仓库**不**分发这些文件）：

- 原版 APK / SDK：`com.miui.tsmclient`、`com.xiaomi.account`、`com.mipay.wallet`、`com.miui.nextpay`、`RtMiCloudSDK`、`miuisystem`
- 原版 vendor 依赖：`mlipayd@1.1`、`libmlipay@1.1.so`
- 参考 [`tools/build_wallet_restore.py`](tools/build_wallet_restore.py) 与 [`rom-integration/README_ROM集成.md`](rom-integration/README_ROM集成.md) 放置路径与校验摘要

离线回归测试脚本位于 [`tools/test_wallet_restore.py`](tools/test_wallet_restore.py) 与 [`tools/test_wallet_optimizations.py`](tools/test_wallet_optimizations.py)。

---

## 验证状态

- `marble_coloros17_nfc_fix` v1.0.0：33 项离线单元测试全部通过；已在 `marble` ColorOS 17 真机完成 23 项只读验收（`RESULT PASS`）；地铁/公交长期稳定性待持续验证。
- `syhx_wallet_restore` v1.0.5 / 合并 Hook v1.0.3：离线构建与回归测试已通过，历史文档记录了迁移、双卡切换、亮屏/熄屏双击及实体闸机验证边界，详见 [`rom-integration/CHANGELOG.md`](rom-integration/CHANGELOG.md) 与 [`rom-integration/NFC双向验收.md`](rom-integration/NFC双向验收.md)。

---

## 安全与回退提示

- **绝对不要**将卸载智能卡、清除钱包/智能卡数据、移出卡片或退卡当作排查或回退手段，以免损毁公交卡。
- 涉及开卡、延期、充值与协议确认等操作须由机主本人完成。

## 许可

- 本仓库原创源代码、脚本、配置模板与文档采用 [MIT License](LICENSE)。
- `baseline/sn100-nfc/` 中的 `libnfc-mtp-SN100.conf` 仅包含公开的 NXP NFC 参数样本，用于可复现补丁构建与差异核验。
- **作者**：烁云辉霞（shuoYun114）
