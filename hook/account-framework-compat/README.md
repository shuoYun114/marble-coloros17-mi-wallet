# 小米账号框架兼容

作者：烁云辉霞

此 LSPosed 模块把所提供 ROM 的 `miui-framework.jar` 中原版 Java 类加入 `com.xiaomi.account` 账号进程。SDK 资源诊断在 v110 后已移除，当前只需小米账号作用域；保留的额外 SDK 勾选不会安装任何 Hook。原版 APK 的签名保持不变。

已验证的修复：

- 补充 `miui.os.Build`，解决应用初始化崩溃。
- ColorOS 没有 MIUI Intent 分屏标记时，在账号的包装方法中返回零。
- MIUI 版本号属性不能转成整数时，返回零；正常整数保留原结果。
- 缺少 MIUI 电话插件工厂时，使用原版框架自带的 Android 电话和订阅管理实现。
- 设备名称从真实的 Android 设置读取，未设置时使用真实 `Build.MODEL`。

2026-10-24，用户确认可以登录，并且系统设置的账号列表能看到小米账号。实际登录环境采集通过。模块加入原版 MiCloud SDK DEX，修复登录主页的 `miui.cloud.os.SystemProperties` 类可见性；等长 HexEncoding 调用适配已通过 ART 类加载检查。

v113 已移除临时账号授权诊断，SDK 资源诊断此前已移除；诊断源码归档于 analysis/debug-archive，不参与构建。MiCloud 资源故障已通过原版系统应用数据更新修复，Provider 冷启动通过。miui.sedc 不存在导致签名能力检测等待，兼容层仅在实际 Binder 服务缺失时报告签名能力不支持，不生成签名、不修改账号凭据；服务存在时执行原逻辑。真实 tsm-auth 授权和交通卡流程已恢复。账号主页另有查找设备状态后台任务缺少 miui.os.UserHandle，该独立问题尚未修复，不能据交通卡通过认定查找设备功能正常。

构建：`./build.ps1`。设备启动回归：`./verify-startup.ps1`；测试检查新崩溃、账号进程及前台页面，登录需由用户完成。

停用：在 LSPosed 停用模块，再结束并重新打开小米账号。原版账号在当前系统会再次遇到缺失 MIUI 类的问题。
