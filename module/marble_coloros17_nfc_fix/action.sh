#!/system/bin/sh
# 管理器与命令行使用同一份只读清单，保留验收退出码。
MODDIR=${0%/*}
[ "$MODDIR" != "$0" ] || MODDIR=.
sh "$MODDIR/verify.sh"
