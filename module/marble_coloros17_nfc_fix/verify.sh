#!/system/bin/sh
MODDIR=${0%/*}
[ "$MODDIR" != "$0" ] || MODDIR=.
. "$MODDIR/common.sh"

failed=0
pass() { printf 'PASS  %s\n' "$1"; }
fail() { printf 'FAIL  %s\n' "$1"; failed=1; }

printf 'marble ColorOS 17 小米钱包及刷卡 NFC 只读验收\n'
if check_host; then pass '设备与 SDK 匹配'; else fail '设备、SDK 或 SN100 文件不符'; fi
if payload_ok; then pass '模块载荷完整'; else fail '模块载荷校验失败'; fi
expected="$MODDIR/system/vendor/etc/libnfc-mtp-SN100.conf"
if cmp -s "$CONFIG" "$expected"; then
    pass '已挂载修复版 SN100 配置'
else
    fail '修复版 SN100 配置未挂载或内容不符'
fi
for pair in DEFAULT_AID_ROUTE=0x01 DEFAULT_ISODEP_ROUTE=0x01 DEFAULT_MIFARE_CLT_ROUTE=0x01 \
    DEFAULT_FELICA_CLT_ROUTE=0x01 DEFAULT_SYS_CODE_ROUTE=0x00 DEFAULT_OFFHOST_ROUTE=0x01 \
    NXP_RESTART_RF_FOR_NFCEE_RECOVERY=1; do
    if grep -Fxq "$pair" "$CONFIG" 2>/dev/null; then pass "$pair"; else fail "未找到 $pair"; fi
done
# 对照构建时生成并纳入摘要的字节，避免依赖设备另装 CRC32 工具。
if [ -r "${CONFIG}_crc" ] && [ "$(wc -c < "${CONFIG}_crc")" -eq 4 ] && cmp -s "${CONFIG}_crc" "${expected}_crc"; then
    pass '配置 _crc 为匹配修复版的 4 字节小端 CRC32'
else
    fail '配置 _crc 缺失、长度错误或 CRC32 内容不符'
fi

for pair in 'listenMask=5' 'nfc_multise_active=Embedded SE' 'nfc_multise_active_by_user=1'; do
    key=${pair%%=*}
    value=$(read_setting global "$key") || value=读取失败
    if [ "$value" = "${pair#*=}" ]; then pass "$pair"; else fail "$key=$value，应为 ${pair#*=}"; fi
done
component=$(read_setting secure "$PAYMENT_KEY") || component=读取失败
case "$component" in
    "$WALLET"/*) pass "默认支付组件 $component" ;;
    *) fail "默认支付组件 $component，未指向内置钱包" ;;
esac
if allowlist_ok; then pass 'eSE 白名单包含 com.miui.tsmclient=true'; else fail 'eSE 白名单未确认智能卡权限'; fi

read_nfc_snapshot
if [ "$nfc_state" = on ]; then
    pass 'NFC 已开启'
else
    fail 'NFC 未开启或无法读取 mState'
fi
if printf '%s\n' "$snapshot" | grep -Eq '(^|[^[:alnum:]_])techMask[[:space:]]*=[[:space:]]*(0x0*)?5([^[:alnum:]_]|$)'; then
    pass '监听 techMask=5'
else
    fail '未确认监听 techMask=5'
fi
if [ -z "$snapshot" ]; then
    fail '无法核验 Type B 监听'
elif printf '%s\n' "$snapshot" | grep -Fq NFC_B_PASSIVE_LISTEN_MODE; then
    fail '仍包含 NFC_B_PASSIVE_LISTEN_MODE'
else
    pass '未发现 Type B 被动监听'
fi

# Android 的表头依次是条目、NFCEE_ID、电源状态等。只检查目标列，冲突条目也报错。
for key in Empty_AID PROTOCOL_ISO_DEP TECHNOLOGY_A 325041592E5359532E4444463031; do
    if printf '%s\n' "$snapshot" | awk -v key="$key" '
        {
            row = toupper($0)
            sub(/^[[:space:]]+/, "", row)
            sub(/^AID_/, "", row)
            if (row !~ ("^" toupper(key) "([[:space:]:=|]|->)")) next
            sub(/^[[:alnum:]_]+[[:space:]:=|>-]+/, "", row)
            sub(/^(NFCEE_ID|ROUTE)[[:space:]:=]+/, "", row)
            found = 1
            if (row !~ /^0XC0([[:space:],|]|$)/) wrong = 1
        }
        END { exit !(found && !wrong) }
    '; then
        pass "硬件路由 $key 指向 0xC0"
    else
        fail "硬件路由 $key 未确认指向 0xC0"
    fi
done
if [ "$failed" = 0 ]; then
    printf 'RESULT PASS\n'
else
    printf 'RESULT FAIL\n'
    exit 1
fi
