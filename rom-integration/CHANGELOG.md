# 小米钱包兼容方案 CHANGELOG

作者：烁云辉霞

更新日期：2026-10-25

当前推荐：恢复模块 / ROM 集成资料 **1.0.5**；合并 Hook APK **1.0.3（versionCode 3）**。两者版本独立，恢复包内含的 Hook 为同一构建件。

目标环境：Redmi Note 12 Turbo / marble，ColorOS 17，Android API 37，仅适用于固定系统摘要匹配的构建。

## 1.0.5 — Magisk 安装与运行时校验修复

- 将生成的 SHA-256 清单固定为 LF 换行，解决 Magisk BusyBox 将 Windows CRLF 行尾当作文件名字符、导致整包校验失败的问题。
- 新增 `INSTALL_SHA256SUMS`：安装时校验全部原文件及运行时清单；`SHA256SUMS`：启动及只读验收时校验保留的脚本、元数据和载荷。
- Magisk 安装后会删除 `README.md`、`customize.sh`，这两项仅参与安装时校验，避免成功安装后每次启动都被误判载荷损坏。APK、库文件和其余脚本的摘要校验保留。
- 包含 1.0.4 的宿主固定摘要修正及 1.0.3 的稳定性优化。合并 Hook APK 沿用 1.0.3，没有再次修改卡片逻辑。
- 新增模拟 Magisk 清理后的运行时校验测试；离线回归合计 **15 项通过**，并在手机实际 Magisk BusyBox 下复核完整清单与模拟清理后的清单。

### 本版本实机状态

- 已在当前手机从四个独立 Magisk 模块、两份独立 Hook 迁移；原组件保留但停用，未清除应用数据或执行移卡/退卡。
- 两次启动后状态为 `READY_VERIFY_CARDS_AND_POWER`。
- 七个已安装 APK 摘要、系统 Hook 就绪摘要、eSE 白名单与路由、四项权限、两个 vendor 服务均通过只读预检。
- 智能卡 UID 保持 **10400**，NFC UID 为 **1027**，智能卡有 SYSTEM / PRIVILEGED / SYSTEM_EXT 标记。
- 原版换卡页可打开并显示交通卡名称，未出现已知 NFC 未开启、日期错误或非法参数提示；机主确认亮屏和熄屏双击均正常。
- 预检中的旧 Hook 安装提示已结合 LSPosed 界面确认停用；本机不支持 `cmd nfc get-state`，另用 `dumpsys nfc` 确认 NFC 为 on。这些 WARN 未冒充自动检查通过。

### 验证边界

- 先前独立方案已实测通过实体闸机；**1.0.5 安装后的现场闸机交易仍待复测**。
- 1.0.5 安装后的外部实体卡 / 另一手机公交卡读取、全新清空数据安装和 ROM 内置方案刷机验收仍待完成。
- 北京一卡通外部读卡曾偶发连接失败后自行恢复，根因未确定，本版本不承诺已修复该问题。
- 未自动提交付款、开卡、移卡、退卡或改写卡片内容。

## 1.0.4 — 固定宿主摘要笔误修正（已被 1.0.5 替代）

- 修正 `oplus-services.jar` 固定 SHA-256 多写一个字符、长度为 65 的笔误。
- 正确的 64 字符摘要为 `8c4cee8a63adaaaf25f656e6732ebb6612d33db48705ed30dc3603df1c9e1ebe`，安装前在手机上重复核对。
- 未放宽宿主校验：仍同时验证 API 37、`services.jar`、`oplus-services.jar`、`SystemUI.apk` 的固定条件。
- 新增“记录中的本机通过、其他构建拒绝”的回归。此版本仍有上述校验清单兼容问题，不再作为安装版本。

## 1.0.3 — 稳定性与只读验收增强（已被 1.0.5 替代）

- eSE 白名单内容和属主/权限已正确时保留原文件；元数据不符时仍修复，修改内容继续采用临时文件替换及 SELinux context 恢复。
- NFC 路由和双击设置首次恢复时备份、按需写入并回读；全部成功后原子保存 `settings-initialized`，后续启动保留用户选择。
- 首次恢复失败可重试，不覆盖原备份，不重复写已符合目标的值；无效完成标记不触发静默覆盖。首次启用新版、没有完成标记时仍会恢复一次默认值。
- `IsolationEntry` 中类路径、设备标识、路由、声明页和系统双击初始化分别处理异常，避免一项失败阻断后续适配器。
- 预检新增实际安装的七个 APK 摘要、TSM/NFC UID 区分、旧模块/旧 Hook 提示和 vendor 服务注册检查。用户调整双击选择给 WARN，核心路由或原件不匹配给 FAIL。
- 补充双向 NFC 验收步骤及筛选、脱敏后的只读诊断工具。

## 1.0.2 — 上一份交付基线

- 整合原版账号、钱包、MINextpay、MiCloud / MIUI System SDK、MiPay vendor 依赖、智能卡宿主组件与合并 Hook。
- 增加只读 `verify.sh` 和 Magisk 操作入口；状态文件改为原子替换。
- 提供 ROM 内置 Hook 集成资料，并保留独立 Magisk 恢复模块。
- 后续真机安装发现的宿主摘要和校验清单问题由 1.0.4 / 1.0.5 修复；旧包仅保留核对，不建议再安装。

## 开发者合入提示

- 从此前 1.0.2 交付升级时，优先更新 `source/tsmcompat/IsolationEntry.java`，并使用当前 `wallet-compat.apk` 或按自有 Hook API 重建；三项作用域仍为 android、com.xiaomi.account、com.miui.tsmclient。
- 保持原版 APK 的字节与签名。shared UID 的兼容发生在固定摘要 APK 的包扫描解析对象上，**不要直接改 APK Manifest**。
- ROM 侧保留用户已有 NFC 路由和双击选择，按 README 中的权限、白名单、原生服务注册和双向验收步骤合入。
- ZIP 中保留 `syhx_wallet_restore-v1.0.5.zip`，作为独立恢复方案；不要用 ROM 集成文件替代它。
- 1.0.5 恢复包 SHA-256：`80e7a98db61ad39900319cf513a84148f7dd494bda63d1b77507fb9432e0a829`。
