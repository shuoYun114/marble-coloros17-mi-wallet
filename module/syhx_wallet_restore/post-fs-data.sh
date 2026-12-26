#!/system/bin/sh
# Author: 烁云辉霞. Runs before system_server so a previous boot cannot authorize deployment.
MODDIR=${0%/*}
. "$MODDIR/common.sh"
mkdir -p "$STATE"
chown 1000:1000 "$STATE"
chmod 0700 "$STATE"
restorecon -R "$STATE"
rm -f "$STATE/hook-ready" "$STATE/hook-ready.tmp"
