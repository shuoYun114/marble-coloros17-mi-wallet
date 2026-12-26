#!/system/bin/sh
# Author: 烁云辉霞
MODDIR=${0%/*}
. "$MODDIR/common.sh"
check_host || { set_status 'HOST_MISMATCH'; exit 1; }
payload_ok || { set_status 'PAYLOAD_MISMATCH'; exit 1; }
while [ "$(getprop sys.boot_completed)" != 1 ]; do sleep 2; done

# Package Manager handles original signatures and ordinary data updates.
for entry in 'payload/wallet-compat.apk:cn.syhx.walletcompat' \
    'system/system_ext/app/miuisystem/miuisystem.apk:com.miui.system' \
    'system/system_ext/priv-app/RtMiCloudSDK/RtMiCloudSDK.apk:com.xiaomi.micloud.sdk' \
    'payload/MIUIXiaomiAccount.apk:com.xiaomi.account' 'payload/MiPayWallet.apk:com.mipay.wallet' \
    'payload/MINextpay.apk:com.miui.nextpay'; do
    install_apk "$MODDIR/${entry%:*}" "${entry##*:}" || { set_status 'APP_INSTALL_FAILED'; exit 1; }
done

expected=$(sha256sum "$MODDIR/payload/wallet-compat.apk" | cut -d ' ' -f 1)
ready=$(cat "$STATE/hook-ready" 2>/dev/null)
[ "$ready" = "$expected" ] || { set_status 'ENABLE_LSPOSED_AND_REBOOT'; exit 0; }

install_apk "$MODDIR/payload/tsm-system/priv-app/SyhxMiuiTSM/MITSMClient.apk" com.miui.tsmclient || {
    set_status 'TSM_INSTALL_FAILED'; exit 1;
}
uid=$(pm list packages -U com.miui.tsmclient | sed -n 's/^package:com\.miui\.tsmclient uid://p')
case "$uid" in ''|*[!0-9]*) set_status 'TSM_UID_INVALID'; exit 1;; esac
[ "$uid" -ge 10000 ] || { set_status 'TSM_UID_NOT_ISOLATED'; exit 1; }
configure_allowlist || { set_status 'ESE_CONFIG_FAILED'; exit 1; }
apply_settings || { set_status 'SETTINGS_FAILED'; exit 1; }

target="$MODDIR/system/system_ext/priv-app/SyhxMiuiTSM/MITSMClient.apk"
if [ ! -e "$target" ]; then
    mkdir -p "$MODDIR/system/system_ext/priv-app/SyhxMiuiTSM" "$MODDIR/system/system_ext/etc/permissions"
    cp "$MODDIR/payload/tsm-system/etc/permissions/privapp-permissions-syhx-tsm.xml" \
        "$MODDIR/system/system_ext/etc/permissions/privapp-permissions-syhx-tsm.xml" || exit 1
    cp "$MODDIR/payload/tsm-system/priv-app/SyhxMiuiTSM/MITSMClient.apk" "$target" || exit 1
    chmod 0644 "$target" "$MODDIR/system/system_ext/etc/permissions/privapp-permissions-syhx-tsm.xml"
    set_status 'SELECT_TSM_SCOPE_AND_REBOOT'
    exit 0
fi
cmp -s "$target" "$MODDIR/payload/tsm-system/priv-app/SyhxMiuiTSM/MITSMClient.apk" || {
    set_status 'STAGED_TSM_MISMATCH'; exit 1;
}
for permission in com.oplus.permission.ACCESS_ESE android.permission.READ_PRIVILEGED_PHONE_STATE \
    android.permission.WRITE_SECURE_SETTINGS android.permission.NFC_TRANSACTION_EVENT; do
    dumpsys package check-permission "$permission" com.miui.tsmclient 0 | grep -qx 0 || {
        set_status 'PRIVILEGED_PERMISSION_MISSING'; exit 1;
    }
done
set_status 'READY_VERIFY_CARDS_AND_POWER'
