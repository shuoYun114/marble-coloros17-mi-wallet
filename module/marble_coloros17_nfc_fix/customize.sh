#!/system/bin/sh
MODDIR=$MODPATH
. "$MODDIR/common.sh"
check_host || abort '需要 marble、SDK 37 和原机 SN100 配置，停止安装。'
payload_ok install || abort '安装文件校验失败，请重新核对安装包。'
set_perm_recursive "$MODDIR" 0 0 0755 0644 || abort '设置配置文件权限失败。'
set_perm_recursive "$MODDIR/system/vendor" 0 0 0755 0644 u:object_r:vendor_file:s0 || abort '设置 vendor 权限失败。'
set_perm_recursive "$MODDIR/system/vendor/etc" 0 0 0755 0644 u:object_r:vendor_configs_file:s0 || abort '设置 vendor 配置标签失败。'
for script in "$MODDIR"/*.sh; do
    set_perm "$script" 0 0 0755 || abort '设置脚本权限失败。'
done
ui_print '已安装 marble ColorOS 17 小米钱包及刷卡 NFC 修复。重启并解锁后可点「执行」只读验收。'
ui_print '只调整 NFC 配置与相关设置，不卸载应用、不清除数据、不退卡、不移卡。'
