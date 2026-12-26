# 小米钱包系统内置 Hook 集成包

作者：烁云辉霞
版本：1.0.5
目标设备：Redmi Note 12 Turbo / marble / ColorOS 17 / Android API 37

## 交付内容

- `source/`：合并 Hook 的可读 Java 源码，按账号、智能卡、公共辅助类分目录。
- `wallet-compat.apk`：当前合并 LSPosed Hook 的离线构建件，便于核对功能和签名；系统内置 Hook 可直接移植源码逻辑，不要求把 LSPosed APK 当成 Magisk 模块。
- `miui-framework-compat.dex`：对原版 MIUI 框架中两个 HexEncoding 引用作等长类名替换后的 DEX。配套摘要和 API 数量见 `framework-compat.json`。
- `payload/`：原版账号、智能卡、MiPay、MINextpay、MiCloud SDK、MIUI System SDK、MiPay vendor 库/daemon，以及智能卡特权权限 allowlist。
- `syhx_wallet_restore-v1.0.5.zip`：单独保留的 Magisk 恢复模块，含只读设备验收脚本。集成 ROM 不影响它；将来重刷后仍可单独安装恢复。
- `SHA256SUMS.txt`：本集成资料各文件的 SHA-256 校验值。

未包含 `local-build.p12` 私钥。ROM 侧若以 APK 形式预装 Hook，请按开发者自己的发行签名流程重建/签名；不要把源码包里的演示签名当作信任根。

## 最省事的合入方式

如果移植包的系统 Hook 引擎兼容 LSPosed API：把 `wallet-compat.apk` 作为内置 Hook 模块加载，并建立下列作用域：

| 进程/包 | 作用 |
|---|---|
| `android`（system_server） | TSM 安装扫描隔离与 Oplus 双击电源键适配 |
| `com.xiaomi.account` | 提供账号所需 MIUI 框架 API 兼容 |
| `com.miui.tsmclient` | NFC 路由、设备标识缺失兼容及原生声明页接管 |

如果引擎使用自有 API：按 `source/` 的两个入口类移植，保留以下触发条件、原方法调用和失败关闭行为；不要把 Hook 无条件扩大到所有应用或包名。

## Hook 行为与合入位置

### 账号进程 `com.xiaomi.account`

`FrameworkEntry` 只在小米账号进程注入打包的 MIUI 兼容类（当前 LSPosed 构建通过 `addDexPath`）。合入系统时，可改由该账号进程的 classloader 加入兼容 DEX，或由 Hook 引擎注入同一组类。

- 原版 `FidSignerImpl.canSign()` 仅当系统 Binder 中确实没有 `miui.sedc` 时返回“不支持”；不生成、不伪造硬件签名或凭据。
- `MiuiBuild.getMiuiVersionCode()` 仅在宿主解析异常时回传 0。
- 宿主缺 MIUI Telephony 接口时，提供 Android Telephony/Subscription 默认实现适配；设备名回退到系统设置的名称或机型名。
- 只有宿主没有 MIUI Intent flags API 时，给原版 MIUI Intent helper 返回 0，不改标准 Intent flags。
- MIUI Cloud/MIUI Build 类要在账号应用初始化之前可被其 classloader 找到；相关原版 SDK 还需以正确系统路径安装。

### system_server 与包扫描

`IsolationEntry` 仅在 API 37 的 `android` 主进程挂载 Hook。目标方法为：

`InstallPackageHelper.prepareInitialScanRequest(ParsedPackage, int, int, UserHandle, String, InstallSource)`

只对包名 `com.miui.tsmclient` 且 APK SHA-256 等于 `b54d9c4594a9b586fccbda23d88084f59e5f06e61d44946b604087991c8bb7f2` 的原版 APK 生效。若其声明的 shared UID 为 `android.uid.nfc`，在 Package Manager 扫描前将该解析对象改为无 shared UID，使 TSM 获得普通独立应用 UID；仅当它请求 `com.miui.permission.ACCESS_ESE` 而未请求 Oplus 对应权限时，追加 `com.oplus.permission.ACCESS_ESE`。摘要或条件不匹配时保留系统原处理。

把 `payload/privapp-permissions-syhx-tsm.xml` 合并进正确分区的 priv-app allowlist。保留其中明确列出的拒绝权限；仅给 TSM 授予所需权限。系统构建后检查 Package Manager 日志没有 allowlist violation，并确认 TSM UID 不等于 NFC 服务 UID。

### 智能卡进程 `com.miui.tsmclient`

- `NfcRouteCompat` 只读取 ColorOS `Settings.Global.nfc_multise_active`，并在值为 `Embedded SE` 时向原版 MIUI helper 返回其 eSE 枚举值 1；其他值继续返回失败值，不伪称路由可用。
- `DeviceIdentityCompat` 只在宿主缺少 `getVAID(Context)` 且原版 `getDeviceId(Context)` 为空时，调用原有权限控制的 `TelephonyManager.getImei(0)` 回退。日志只记“是否可读”，不记录 IMEI；现有 TSM 随后仍按自身代码处理该值。若 ROM 有受支持的稳定 VAID，可用原生 VAID 替代此兼容路径。
- Consent Hook 只接管缺失的 MIUI 声明 Intent，显示包内同意页并保留原版提供的协议链接；继续前必须由用户点击同意。

### Oplus 电源键与 NFC 配置

`PowerShortcutCompat` 对 Oplus `PhoneWindowManagerExtImpl.oplusPowerPress(long, boolean, int, int)` 和 `PhoneWindowManager` 原生多击路径作适配，仅在真实双击、配置开关启用且 TSM APK 摘要匹配时映射到原版 `DoubleClickActivity`。保留系统唤醒、锁屏和 show-when-locked 行为；不要改写单击、三击、长按逻辑。

运行时只需在现有配置 `/data/vendor/secure_element/oplus_smartcard_access_list.conf` 的 `[ESE_WHITELIST_APP]` 小节加入 `com.miui.tsmclient=true`，保存原文件备份、保留其它项，并用系统原有 SELinux context/属主/权限。不要替换整份厂商配置。若集成 ROM 选择设置初始 NFC 路由或双击开关，只在该配置不存在的新用户上设默认值，升级用户数据时保留用户选择。

## 文件落位参考

路径应按移植包的产品分区和既有同类应用布局决定；以下只是与当前已验证模块对应的参考：

- `RtMiCloudSDK.apk` → `system_ext/priv-app/RtMiCloudSDK/`
- `miuisystem.apk` → `system_ext/app/miuisystem/`
- `MIUIXiaomiAccount.apk`、`MiPayWallet.apk`、`MINextpay.apk` → 合入系统对应产品应用分区；保持原签名、包名和 ABI 依赖
- `MITSMClient.apk` → `system_ext/priv-app/SyhxMiuiTSM/`，**保持原版 APK 字节与签名**；由包扫描 Hook 仅对固定摘要 APK 的解析对象清除 `android.uid.nfc`，不要直接修改 APK Manifest
- `privapp-permissions-syhx-tsm.xml` → 和 TSM 所在系统分区匹配的 `etc/permissions/`
- `mlipayd@1.1`、`libmlipay@1.1.so` → vendor 对应目录；同时合并原厂 init/service/VINTF/SELinux 声明（参考设备原 ROM 文件，不要只复制两个二进制而漏注册项）
- `miui-framework-compat.dex` → 由账号进程 Hook classloader 加载；不要直接覆盖整份 `miui-framework.jar`

所有 APK 保持原字节与签名。`payload/` 里 APK 的摘要列于 `SHA256SUMS.txt`。框架 DEX 只替换 `Llibcore/util/HexEncoding;` 为 `Llibcore/util/HexCompatV2;`，应按 `framework-compat.json` 检验源和目标摘要、两个 API 与类结构；不要覆盖系统通用 HexEncoding 类。

## 出包验收

1. 在与目标设备完全相同的 ROM 构建上确认 Hook 方法和参数签名存在；不匹配时禁用相应 Hook 并报明确信息，不能静默改 Hook 到相似方法。
2. 确认账号登录、账号设置页可见账号、TSM 以独立 UID 安装、必要 Oplus eSE 权限授予，Package Manager 无 allowlist/签名错误。
3. 确认 OMAPI 可见 eSE，原版卡列表/详情/换卡页可读，两张卡可切换，外部 NFC 可读；不触碰退卡、移卡、清除数据和余额。
4. 验证亮屏双击与熄屏后双击都能打开换卡页；单击/三击/长按保持原 ROM 行为。
5. 充值页可以到官方支付确认页，但测试不提交付款；官方账号安全验证、卡片延期或任何收费动作由机主亲自操作。
6. 记录完整启动/崩溃日志。实体公交/闸机交易只有在实际设备现场刷卡成功后才标记通过；桌面 Hook、UID、OMAPI 或外部 NFC 检查都不能替代闸机验证。

## 已知限制

目标范围固定为 marble / ColorOS 17 / API 37 和与资料内摘要匹配的系统构建。原版 MIUI 服务、签名、硬件安全环境和 Oplus HAL 的配合依赖该移植包；本集成资料不声称打通 MiTEE。现有独立方案已由用户确认能通过实体闸机；1.0.5 恢复模块已在现有手机完成迁移、两次启动、核心预检和亮屏/熄屏双击验收。新版本现场闸机与外部读卡复测、全新安装和 ROM 内置方案刷机验收仍待完成。

Magisk 恢复包仍单独保留于本目录；不要因 ROM 集成而删除它。


## 本版的变化和验收边界

- 智能卡的类路径、设备标识、路由、声明页和系统双击初始化分别处理异常，一项失败不跳过后续初始化。保留各适配器原有条件与卡片处理逻辑。
- 恢复包仅在首次成功恢复时应用 NFC 路由和双击默认值，之后保留用户选择；失败重试不覆盖原备份，已符合目标的值不重复写入。首次使用此版、未有 settings-initialized 标记时仍应用一次恢复，旧备份不能证明此前恢复完成。
- eSE 配置内容与属主/权限已正确时保留原文件。预检补查实际安装的原版 APK、TSM/NFC 不同 UID、旧模块/Hook 和 vendor 服务；主动关闭双击给 WARN，路由不满足手机公交卡条件给 FAIL。
- SHA256SUMS.txt 覆盖恢复包和源码等交付文件；私钥不在包内。NFC双向验收.md 分开记录手机刷闸机与读取外部卡；diagnostics/ 为可选电脑端只读采集工具。
- 北京一卡通外部读卡曾有连接失败后自行恢复的现象，根因尚未确定。本版恢复模块已完成现有手机迁移和核心验收，但不声称已修复该偶发问题。完整变更与验证范围见 CHANGELOG.md。
- 恢复模块 1.0.4 修正 oplus-services.jar 固定摘要的一字符笔误，保留三个宿主文件的精确校验。Hook APK 版本仍为 1.0.3。
- 恢复模块 1.0.5 将校验清单固定为 LF，并区分安装前全量校验与 Magisk 清理后的运行时校验；Hook APK 沿用 1.0.3。
