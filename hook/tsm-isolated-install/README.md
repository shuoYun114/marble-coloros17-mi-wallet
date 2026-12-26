# 智能卡独立安装

作者：烁云辉霞

目标是在 ColorOS API 37 上保留原版 TSM APK 的签名，并为它分配普通应用 UID。此方案不让 TSM 加入现有 `android.uid.nfc` 共享 UID。

模块在 `InstallPackageHelper.prepareInitialScanRequest` 前，只对包名 `com.miui.tsmclient`、共享 UID 声明 `android.uid.nfc` 且 APK SHA-256 为 `b54d9c4594a9b586fccbda23d88084f59e5f06e61d44946b604087991c8bb7f2` 的组合清除解析对象的共享 UID 声明。修改发生在内存，不修改 APK。其他安装继续执行系统原策略。

作用域：系统框架 `android`，以及安装后选择的智能卡 `com.miui.tsmclient`。智能卡作用域用于补充原版 ROM 的 MIUI Java 类。系统框架 Hook 需要重启生效。

2026-10-24：原版 APK 已安装，独立 UID 为 10400，NFC 仍为 1027，安装文件摘要与原版一致。应用侧补充原版框架，并为缺失的 MIUI 隐私声明入口提供需用户明确选择的本地页面。

ColorOS 的实际路由设为 `Embedded SE` 后，`dumpsys nfc` 确认默认路由为安全元件。应用侧只按该真实设置映射 MIUI 路由状态。通过 ColorOS 自带的 eSE 白名单配置增加智能卡后，OMAPI 返回 `eSE1`，原版终端 CRS 检查通过；硬件 ARA 保持启用。

账号登录、SDK 资源路径和设备标识兼容已修复。换卡页“NFC未开启”提示实际来自宿主管理通道权限拒绝；配合 miui_tsm_host_compat 将原版 TSM 部署为独立 UID 系统组件后，宿主 Package Manager 已正常授予等价 eSE 权限，原程序能读取两张卡。未改写通道结果或 ARA 内容。

v22 已移除临时授权、日期诊断。ColorOS 缺少 MIUI VAID API 时，仅在原返回值为空的情况下读取系统权限允许的真实 IMEI，保持原程序哈希处理，不记录标识值；“非法参数”消失，原版交通卡列表恢复。

双击映射仅在真实 count=2、设置 syhx_tsm_power_shortcut=1、原版 APK 摘要匹配时生效，结束后恢复原目标；系统原生行为设为 3。宿主将双击计数丢弃为 1，兼容层保留 2 后转交原生 powerPress。宿主 KeyguardService.dismissKeyguardToLaunch 是空操作，v23 对锁屏分支从 PhoneWindowManager 父类精确获取私有 startActivityAsUser，再用于宿主子类对象；保留原版 showWhenLocked 声明和系统锁定状态。2026-10-24 用户实测确认亮屏及熄屏/锁屏双击均已可用。单击、三击和长按分支不映射目标。

用户选择使用已有京津冀卡，两张卡均保留；用户确认两张都能在原版换卡页切换并被外部 NFC 手机识别。实际公交/闸机交易和新付费开卡未测试。

构建：`./build.ps1`。重启后运行 `./verify-install.ps1`，只读验证已安装原版 APK、普通 UID、NFC 的 UID 1027 以及安装文件摘要。仅显式传入 `-InstallOriginal` 时才重新安装原版 APK；不卸载或清除数据。

扫描层只增加原版请求的小米 eSE 权限在宿主的等价请求；权限由系统组件策略授予，不伪造签名。已安装 TSM 的后续启动扫描依赖此 Hook。用户要求保留卡片，不得以卸载 TSM、清除数据、移出或退卡回退；停用前须评估卡片可访问性。
