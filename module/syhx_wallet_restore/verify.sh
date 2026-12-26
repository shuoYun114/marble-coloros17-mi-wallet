#!/system/bin/sh
# Author: 烁云辉霞. Read-only preflight for the verified wallet installation.
MODDIR=${0%/*}
. "$MODDIR/common.sh"

failed=0
warned=0
pass() { printf 'PASS  %s\n' "$1"; }
fail() { printf 'FAIL  %s\n' "$1"; failed=1; }
warn() { printf 'WARN  %s\n' "$1"; warned=1; }

verify_installed_apk() {
    package=$1; payload=$2
    installed=$(pm path "$package" 2>/dev/null | sed -n 's/^package://p' | head -n 1)
    if [ -z "$installed" ]; then fail "应用未安装 $package"; return; fi
    expected_apk=$(sha256sum "$MODDIR/$payload" 2>/dev/null | cut -d ' ' -f 1)
    installed_apk=$(sha256sum "$installed" 2>/dev/null | cut -d ' ' -f 1)
    if [ -n "$expected_apk" ] && [ "$installed_apk" = "$expected_apk" ]; then
        pass "已安装原件摘要匹配 $package"
    else
        fail "已安装文件摘要不匹配或不可读 $package"
    fi
}

if check_host; then pass '系统版本与固定摘要匹配'; else fail '系统版本或固定摘要不匹配'; fi
if payload_ok; then pass '模块文件摘要完整'; else fail '模块文件摘要校验失败'; fi

status=$(cat "$MODDIR/status.txt" 2>/dev/null)
if [ "$status" = 'READY_VERIFY_CARDS_AND_POWER' ]; then
    pass '分阶段部署状态为 READY'
else
    fail "部署状态为 ${status:-UNKNOWN}"
fi

expected=$(sha256sum "$MODDIR/payload/wallet-compat.apk" 2>/dev/null | cut -d ' ' -f 1)
ready=$(sed -n '1p' "$STATE/hook-ready" 2>/dev/null)
if [ -n "$expected" ] && [ "$ready" = "$expected" ]; then
    pass '系统框架 Hook 摘要匹配'
else
    fail '系统框架 Hook 未就绪或摘要不匹配'
fi

for entry in 'cn.syhx.walletcompat:payload/wallet-compat.apk' \
    'com.miui.tsmclient:payload/tsm-system/priv-app/SyhxMiuiTSM/MITSMClient.apk' \
    'com.xiaomi.account:payload/MIUIXiaomiAccount.apk' 'com.mipay.wallet:payload/MiPayWallet.apk' \
    'com.miui.nextpay:payload/MINextpay.apk' \
    'com.xiaomi.micloud.sdk:system/system_ext/priv-app/RtMiCloudSDK/RtMiCloudSDK.apk' \
    'com.miui.system:system/system_ext/app/miuisystem/miuisystem.apk'; do
    verify_installed_apk "${entry%%:*}" "${entry#*:}"
done
uid=$(pm list packages -U com.miui.tsmclient 2>/dev/null | sed -n 's/^package:com\.miui\.tsmclient uid://p')
case "$uid" in
    ''|*[!0-9]*) fail '智能卡 UID 无法读取';;
    *) [ "$uid" -ge 10000 ] && pass "智能卡 UID=$uid（独立 UID）" || fail "智能卡 UID=$uid（不是独立 UID）";;
esac
nfc_uid=$(pm list packages -U com.android.nfc 2>/dev/null | sed -n 's/^package:com\.android\.nfc uid://p')
case "$nfc_uid" in
    ''|*[!0-9]*) fail 'NFC 服务 UID 无法读取';;
    *) if [ "$uid" != "$nfc_uid" ]; then pass '智能卡与 NFC 服务 UID 不同'; else fail '智能卡与 NFC 服务 UID 相同'; fi;;
esac

modules=/data/adb/modules
for old in miui_micloud_sdk_compat miui_system_sdk_compat miui_mlipay_vendor_compat miui_tsm_host_compat; do
    if [ -d "$modules/$old" ] && [ ! -e "$modules/$old/disable" ] && [ ! -e "$modules/$old/remove" ]; then
        fail "旧独立模块仍启用 $old"
    fi
done
for old in cn.syhx.accountcompat cn.syhx.tsmcompat; do
    if [ -n "$(pm path "$old" 2>/dev/null)" ]; then
        warn "旧 Hook 应用仍安装 $old；请在 LSPosed 确认其已停用，安装状态不能证明启用状态"
    fi
done

if vendor_services=$(lshal 2>/dev/null); then
    for interface in 'vendor.xiaomi.hardware.mlipay@1.1::' 'vendor.xiaomi.hardware.mtdservice@1.3::'; do
        if printf '%s\n' "$vendor_services" | grep -Fq "$interface"; then
            pass "vendor 服务已注册 $interface"
        else
            fail "vendor 服务未发现 $interface"
        fi
    done
else
    warn '无法枚举 vendor 服务；此项未验证'
fi

config=/data/vendor/secure_element/oplus_smartcard_access_list.conf
if [ -r "$config" ] && awk '
    BEGIN { section=0; found=0 }
    /^\[/ { section=($0=="[ESE_WHITELIST_APP]") }
    section && /^[ \t]*com[.]miui[.]tsmclient[ \t]*=[ \t]*true[ \t]*$/ { found=1 }
    END { exit(found ? 0 : 1) }
' "$config"; then
    pass 'eSE 白名单包含智能卡应用'
else
    fail 'eSE 白名单未确认智能卡应用'
fi

for pair in 'nfc_multise_active=Embedded SE' 'nfc_multise_active_by_user=Embedded SE'; do
    key=${pair%%=*}; wanted=${pair#*=}; actual=$(settings get global "$key" 2>/dev/null)
    if [ "$actual" = "$wanted" ]; then pass "设置 $key=$actual"; else fail "设置 $key=${actual:-UNKNOWN}（需要 $wanted）"; fi
done
for pair in 'power_button_double_press=3' 'syhx_tsm_power_shortcut=1'; do
    key=${pair%%=*}; wanted=${pair#*=}; actual=$(settings get global "$key" 2>/dev/null)
    if [ "$actual" = "$wanted" ]; then pass "双击设置 $key=$actual"; else warn "双击入口未启用或已被用户调整 $key=${actual:-UNKNOWN}；保留当前选择"; fi
done

for permission in com.oplus.permission.ACCESS_ESE android.permission.READ_PRIVILEGED_PHONE_STATE \
    android.permission.WRITE_SECURE_SETTINGS android.permission.NFC_TRANSACTION_EVENT; do
    result=$(dumpsys package check-permission "$permission" com.miui.tsmclient 0 2>/dev/null)
    if [ "$result" = 0 ]; then pass "权限已授予 $permission"; else fail "权限未确认 $permission"; fi
done

nfc_state=$(cmd nfc get-state 2>/dev/null)
case "$nfc_state" in
    ON|on|enabled|Enabled|'Nfc is enabled'|'NFC is enabled') pass 'NFC 服务报告为开启';;
    OFF|off|disabled|Disabled|'Nfc is disabled'|'NFC is disabled') fail 'NFC 服务报告为关闭';;
    '') warn '无法读取 NFC 服务状态（不影响其余只读检查）';;
    *) warn "NFC 服务状态：$nfc_state";;
esac

if [ "$failed" -eq 0 ]; then
    if [ "$warned" -eq 0 ]; then printf 'RESULT PASS\n'; else printf 'RESULT PASS_WITH_WARNINGS\n'; fi
    exit 0
fi
printf 'RESULT FAIL\n'
exit 1
