#!/system/bin/sh
# Author: 烁云辉霞
STATE=/data/system/syhx_wallet_compat

check_host() {
    [ "$(getprop ro.build.version.sdk)" = 37 ] || return 1
    [ "$(sha256sum /system/framework/services.jar | cut -d ' ' -f 1)" = 6d6dd383fad240f91bde592a8b858c6d5bd8faee55447bf9edca600a283b442b ] || return 1
    [ "$(sha256sum /system/framework/oplus-services.jar | cut -d ' ' -f 1)" = 8c4cee8a63adaaaf25f656e6732ebb6612d33db48705ed30dc3603df1c9e1ebe ] || return 1
    [ "$(sha256sum /system_ext/priv-app/SystemUI/SystemUI.apk | cut -d ' ' -f 1)" = a06bf8e0046a5e6a19347e09064e6ce8f79e0e963c78c8ce65f0fbf56d770e62 ] || return 1
}

payload_ok() {
    manifest=SHA256SUMS
    [ "${1:-}" != install ] || manifest=INSTALL_SHA256SUMS
    (cd "$MODDIR" && sha256sum -c "$manifest" >/dev/null 2>&1)
}
set_status() {
    status_tmp="$MODDIR/status.txt.tmp"
    printf '%s\n' "$1" > "$status_tmp" || return 1
    mv -f "$status_tmp" "$MODDIR/status.txt" || return 1
    log -t SyhxWalletRestore "$1"
}
install_apk() {
    existing=$(pm path "$2" 2>/dev/null | sed -n 's/^package://p' | head -n 1)
    case "$existing" in
        /data/app/*)
            wanted=$(sha256sum "$1" | cut -d ' ' -f 1)
            actual=$(sha256sum "$existing" 2>/dev/null | cut -d ' ' -f 1)
            [ "$wanted" = "$actual" ] && return 0
            ;;
    esac
    pm install --user 0 -r "$1" >/dev/null 2>&1
}

configure_allowlist() {
    config=/data/vendor/secure_element/oplus_smartcard_access_list.conf
    [ -d /data/vendor/secure_element ] || return 1
    if [ ! -e "$STATE/ese-backup-complete" ]; then
        if [ -e "$config" ]; then
            cp -p "$config" "$STATE/ese-before.conf" || return 1
        else
            touch "$STATE/ese-did-not-exist" || return 1
        fi
        touch "$STATE/ese-backup-complete" || return 1
    fi
    # Change only the one application's key in the intended INI section.
    input=$config
    [ -e "$input" ] || input=/dev/null
    awk '
      BEGIN { section=0; found=0; written=0 }
      /^\[/ {
        if (section && !written) { print "com.miui.tsmclient=true"; written=1 }
        section=($0=="[ESE_WHITELIST_APP]"); if(section) found=1
      }
      section && /^[ \t]*com[.]miui[.]tsmclient[ \t]*=/ {
        if (!written) print "com.miui.tsmclient=true"; written=1; next
      }
      { print }
      END {
        if (section && !written) print "com.miui.tsmclient=true"
        if (!found) print "\n[ESE_WHITELIST_APP]\ncom.miui.tsmclient=true"
      }' "$input" > "$config.syhx-tmp" || return 1
    if [ -e "$config" ] && cmp -s "$config.syhx-tmp" "$config"; then
        rm -f "$config.syhx-tmp" || return 1
        # Keep the existing inode and avoid changing a working file on every boot.
        if [ "$(stat -c '%u:%g:%a' "$config" 2>/dev/null)" != '1068:1068:640' ]; then
            chown 1068:1068 "$config" || return 1
            chmod 0640 "$config" || return 1
            restorecon "$config" || return 1
        fi
        return 0
    fi
    chown 1068:1068 "$config.syhx-tmp" || return 1
    chmod 0640 "$config.syhx-tmp" || return 1
    mv -f "$config.syhx-tmp" "$config" || return 1
    restorecon "$config" || return 1
}

apply_settings() {
    # A completed restoration must not reset later user choices on subsequent boots.
    if [ -e "$STATE/settings-initialized" ]; then
        [ "$(cat "$STATE/settings-initialized" 2>/dev/null)" = 1 ]
        return $?
    fi
    for key in nfc_multise_active nfc_multise_active_by_user power_button_double_press syhx_tsm_power_shortcut; do
        if [ ! -e "$STATE/setting-$key" ]; then
            settings get global "$key" > "$STATE/setting-$key.tmp" || return 1
            mv -f "$STATE/setting-$key.tmp" "$STATE/setting-$key" || return 1
        fi
    done
    for pair in 'nfc_multise_active=Embedded SE' 'nfc_multise_active_by_user=Embedded SE' \
        'power_button_double_press=3' 'syhx_tsm_power_shortcut=1'; do
        key=${pair%%=*}; wanted=${pair#*=}
        actual=$(settings get global "$key") || return 1
        if [ "$actual" != "$wanted" ]; then
            settings put global "$key" "$wanted" || return 1
        fi
        [ "$(settings get global "$key")" = "$wanted" ] || return 1
    done
    printf '1\n' > "$STATE/settings-initialized.tmp" || return 1
    mv -f "$STATE/settings-initialized.tmp" "$STATE/settings-initialized" || return 1
}
