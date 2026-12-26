#!/system/bin/sh
# Author: 烁云辉霞
MODDIR=${0%/*}
printf '\n小米钱包整合恢复 · 烁云辉霞\n'
printf '当前状态：'
cat "$MODDIR/status.txt" 2>/dev/null || printf '尚未完成首次启动\n'
printf '\n首次使用：LSPosed 启用“小米钱包兼容”，作用域为系统框架、小米账号、智能卡。\n'
printf '系统组件采用分阶段部署，按 README 重启；不要同时启用旧的两个 Hook。\n'
printf 'READY 仅表示部署检查通过，仍需登录、切卡、外部 NFC 和实体闸机验收。\n'
if [ -x "$MODDIR/verify.sh" ]; then
    printf '\n只读验收：\n'
    "$MODDIR/verify.sh"
fi
