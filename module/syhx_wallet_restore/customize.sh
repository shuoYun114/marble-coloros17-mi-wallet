#!/system/bin/sh
# Author: 烁云辉霞
MODDIR=$MODPATH
. "$MODPATH/common.sh"
check_host || abort '系统文件与已验证的 ColorOS 17/API 37 不匹配，停止安装。'
payload_ok install || abort '整合包文件校验失败，停止安装。'
for old in miui_micloud_sdk_compat miui_system_sdk_compat miui_mlipay_vendor_compat miui_tsm_host_compat; do
    if [ -d "/data/adb/modules/$old" ] && [ ! -e "/data/adb/modules/$old/disable" ]; then
        abort '旧的独立模块仍启用。请按说明停用旧模块后安装；不要卸载智能卡或删除卡片。'
    fi
done
mkdir -p "$STATE" || abort '无法创建引导状态目录。'
chown 1000:1000 "$STATE"
chmod 0700 "$STATE"
restorecon -R "$STATE"
set_perm_recursive "$MODPATH" 0 0 0755 0644
for script in customize.sh common.sh post-fs-data.sh service.sh action.sh verify.sh uninstall.sh; do
    set_perm "$MODPATH/$script" 0 0 0755
done
set_perm "$MODPATH/system/vendor/bin/mlipayd@1.1" 0 0 0755
ui_print '作者：烁云辉霞'
ui_print '重启后自动安装内置应用及只读验收脚本。首次需在 LSPosed 启用“小米钱包兼容”。'
ui_print '先勾选系统框架与小米账号并重启；智能卡安装后补勾智能卡，再重启。'
ui_print '此模块不备份公交卡，不清除数据、不移出、不退卡。'
