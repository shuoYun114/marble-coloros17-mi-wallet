# Author: 烁云辉霞
APK="$MODPATH/system/system_ext/priv-app/SyhxMiuiTSM/MITSMClient.apk"
ACTUAL=$(sha256sum "$APK")
[ "${ACTUAL%% *}" = "b54d9c4594a9b586fccbda23d88084f59e5f06e61d44946b604087991c8bb7f2" ] || abort 'Original TSM digest mismatch'
set_perm "$MODPATH/service.sh" 0 0 0755
