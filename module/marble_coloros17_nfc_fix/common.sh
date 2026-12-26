#!/system/bin/sh
# 真机直接使用系统路径。离线测试把所有绝对数据路径映射进临时目录。
STATE="${TEST_ROOT:-}/data/system/marble_coloros17_nfc_fix"
CONFIG="${TEST_ROOT:-}/vendor/etc/libnfc-mtp-SN100.conf"
ALLOWLIST="${TEST_ROOT:-}/data/vendor/secure_element/oplus_smartcard_access_list.conf"
WALLET=io.mitsuha.wallet.consent
PAYMENT_KEY=nfc_payment_default_component

check_host() {
    [ "$(getprop ro.product.device)" = marble ] ||
        [ "$(getprop ro.product.vendor.device)" = marble ] || return 1
    [ "$(getprop ro.build.version.sdk)" = 37 ] && [ -f "$CONFIG" ]
}

payload_ok() {
    manifest=SHA256SUMS
    [ "${1:-}" != install ] || manifest=INSTALL_SHA256SUMS
    (cd "$MODDIR" && sha256sum -c "$manifest" >/dev/null 2>&1)
}

set_status() {
    log -t MarbleColorOS17NfcFix "$1" 2>/dev/null || :
    printf '%s\n' "$1" > "$MODDIR/status.txt.tmp" &&
        mv -f "$MODDIR/status.txt.tmp" "$MODDIR/status.txt"
}

# 读取同一份快照。状态缺失、歧义或服务超时均不能视为已开启。
read_nfc_snapshot() {
    snapshot=$(timeout -s 9 8 dumpsys nfc 2>/dev/null) || snapshot=
    nfc_state=$(printf '%s\n' "$snapshot" | sed -n 's/^[[:space:]]*mState=\([^,[:space:]]*\).*/\1/p')
}

allowlist_ok() {
    grep -Eq '^[[:space:]]*com\.miui\.tsmclient[[:space:]]*=[[:space:]]*true[[:space:]]*$' "$ALLOWLIST" 2>/dev/null
}

wallet_present() {
    [ -d "${TEST_ROOT:-}/system_ext/app/SyhxWalletConsent" ] ||
        pm path "$WALLET" 2>/dev/null | grep -q '^package:/'
}

# 失败和未设置必须分开，避免把读取失败当作用户没有选择支付组件。
read_setting() {
    raw=$(settings get "$1" "$2" 2>/dev/null) || return 1
    case "$raw" in
        *'
'*|Error:*|Exception*|SecurityException*|__UNSET__) return 1 ;;
        null|'') raw=__UNSET__ ;;
    esac
    printf '%s\n' "$raw"
}

backup_global() {
    backup="$STATE/setting-$1"
    if [ -f "$backup" ]; then
        [ -s "$backup" ]
        return $?
    fi
    value=$(read_setting global "$1") || return 1
    printf '%s\n' "$value" > "$backup.tmp" && mv -f "$backup.tmp" "$backup"
}

# 写入后回读，防止命令退出成功却未真正改变设置。
write_setting() {
    if [ "$3" = __UNSET__ ]; then
        settings delete "$1" "$2" >/dev/null 2>&1 || return 1
    else
        settings put "$1" "$2" "$3" >/dev/null 2>&1 || return 1
    fi
    actual=$(read_setting "$1" "$2") && [ "$actual" = "$3" ]
}

ensure_global() {
    current=$(read_setting global "$1") || return 1
    [ "$current" = "$2" ] || write_setting global "$1" "$2"
}
