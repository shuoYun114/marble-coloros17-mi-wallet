#!/system/bin/sh
MODDIR=${0%/*}
[ "$MODDIR" != "$0" ] || MODDIR=.
. "$MODDIR/common.sh"

[ -d "$STATE" ] || exit 0
[ ! -L "$STATE" ] || exit 1

# 开机早期设置服务可能尚未就绪，最多等待 60 秒，超时后仍尝试恢复。
remaining=30
while [ "$remaining" -gt 0 ] && [ "$(getprop sys.boot_completed)" != 1 ]; do
    sleep 2
    remaining=$((remaining - 1))
done

# 仅恢复两项指定设置。若系统暂时不能写入，保留原始备份供重试。
failed=0
for key in listenMask nfc_multise_active_by_user; do
    file="$STATE/setting-$key"
    [ -f "$file" ] || continue
    if IFS= read -r original < "$file" && [ -n "$original" ]; then
        ensure_global "$key" "$original" || failed=1
    else
        failed=1
    fi
done
if [ "$failed" = 1 ]; then
    log -t MarbleColorOS17NfcFix '设置回退失败，已保留原始备份。'
    exit 1
fi
rm -f "$STATE"/setting-listenMask "$STATE"/setting-nfc_multise_active \
    "$STATE"/setting-nfc_multise_active_by_user "$STATE"/setting-*.tmp && rmdir "$STATE"
