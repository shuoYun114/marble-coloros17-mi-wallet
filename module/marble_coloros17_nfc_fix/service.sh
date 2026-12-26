#!/system/bin/sh
MODDIR=${0%/*}
[ "$MODDIR" != "$0" ] || MODDIR=.
. "$MODDIR/common.sh"

stop_service() {
    set_status "$1"
    exit 1
}

check_host || stop_service HOST_MISMATCH
payload_ok || stop_service PAYLOAD_MISMATCH
remaining=90
while [ "$(getprop sys.boot_completed)" != 1 ]; do
    [ "$remaining" -gt 0 ] || stop_service BOOT_TIMEOUT
    sleep 2
    remaining=$((remaining - 1))
done

umask 077
[ ! -L "$STATE" ] && mkdir -p "$STATE" && chmod 0700 "$STATE" || stop_service STATE_FAILED
restorecon "$STATE" 2>/dev/null || :
for key in listenMask nfc_multise_active nfc_multise_active_by_user; do
    backup_global "$key" || stop_service BACKUP_FAILED
done

# 仅在确认 NFC 开启后调用一次开关。探测失败或超时都留给用户手动切换。
refresh_nfc() {
    read_nfc_snapshot
    [ "$nfc_state" != off ] || return 0
    [ "$nfc_state" = on ] || return 1
    if command -v svc >/dev/null 2>&1 && timeout -s 9 5 svc nfc disable >/dev/null 2>&1; then
        sleep 1
        timeout -s 9 5 svc nfc enable >/dev/null 2>&1
    elif command -v cmd >/dev/null 2>&1 && timeout -s 9 5 cmd nfc set-nfc-enabled false >/dev/null 2>&1; then
        sleep 1
        timeout -s 9 5 cmd nfc set-nfc-enabled true >/dev/null 2>&1
    else
        return 1
    fi
}

protect_route() {
    component=$(read_setting secure "$PAYMENT_KEY") || return 1
    if [ "$component" = __UNSET__ ] && wallet_present; then
        # 查询包管理器期间用户可能已经选择了其他应用，写入前重读。
        component=$(read_setting secure "$PAYMENT_KEY") || return 1
        if [ "$component" = __UNSET__ ]; then
            component="$WALLET/cn.syhx.tsmcompat.EsePaymentService"
            write_setting secure "$PAYMENT_KEY" "$component" || return 1
        fi
    fi
    case "$component" in
        "$WALLET"/*)
            ensure_global nfc_multise_active 'Embedded SE' &&
                ensure_global nfc_multise_active_by_user 1 ;;
        *) route=ROUTE_PRESERVED ;;
    esac
}

mask=$(read_setting global listenMask) || stop_service SETTINGS_FAILED
refresh=UNCHANGED
if [ "$mask" != 5 ]; then
    write_setting global listenMask 5 || stop_service SETTINGS_FAILED
    refresh=MASK_UPDATED
    refresh_nfc || refresh=NEED_TOGGLE_NFC
fi
route=ESE_ACTIVE
protect_route || stop_service "SETTINGS_FAILED $refresh"

mount_state=CONFIG_NOT_MOUNTED
if grep -Fxq 'NXP_RESTART_RF_FOR_NFCEE_RECOVERY=1' "$CONFIG" && grep -Fxq 'DEFAULT_AID_ROUTE=0x01' "$CONFIG"; then
    mount_state=CONFIG_MOUNTED
fi
access=ALLOWLIST_MISSING
allowlist_ok && access=ALLOWLIST_OK
set_status "$mount_state $access $route $refresh"
