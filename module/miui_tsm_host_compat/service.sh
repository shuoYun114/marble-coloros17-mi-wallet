#!/system/bin/sh
# Author: 烁云辉霞
MODDIR=${0%/*}
[ "$(getprop ro.build.version.sdk)" = "37" ] || exit 0
while [ "$(getprop sys.boot_completed)" != "1" ]; do sleep 2; done
APK="$MODDIR/system/system_ext/priv-app/SyhxMiuiTSM/MITSMClient.apk"
EXPECTED=b54d9c4594a9b586fccbda23d88084f59e5f06e61d44946b604087991c8bb7f2
ACTUAL=$(sha256sum "$APK")
[ "${ACTUAL%% *}" = "$EXPECTED" ] || exit 1
# Data updates remain visible to non-root apps under Zygisk Next mount isolation.
case "$(pm path com.miui.tsmclient)" in
    package:/system_ext/priv-app/SyhxMiuiTSM/*)
        if pm install --user 0 -r "$APK"; then
            log -t SyhxTsmHost 'Original TSM data update installed'
        else
            log -t SyhxTsmHost 'Original TSM data update failed'
        fi
        ;;
esac
