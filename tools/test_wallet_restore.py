"""Author: 烁云辉霞. Offline checks; Android/LSPosed integration still needs a real fresh install."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MODULE = ROOT / 'module/syhx_wallet_restore'
BASH = r'C:\Program Files\Git\bin\bash.exe'

class RestoreTests(unittest.TestCase):
    def run_shell(self, script, env=None):
        result = subprocess.run([BASH, '-c', script], env={**os.environ, **(env or {})},
                                capture_output=True, text=True, encoding='utf-8', timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result

    def test_all_shell_syntax(self):
        for path in MODULE.glob('*.sh'):
            result = subprocess.run([BASH, '-n', path.as_posix()], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, path.name + result.stderr)

    def test_archive_integrity_and_no_early_tsm_mount(self):
        version_line = next(line for line in (MODULE / 'module.prop').read_text(encoding='utf-8-sig').splitlines() if line.startswith('version='))
        with zipfile.ZipFile(ROOT / f'module/syhx_wallet_restore-v{version_line.split("=", 1)[1]}.zip') as archive:
            self.assertIsNone(archive.testzip())
            names = archive.namelist()
            self.assertEqual(len(names), len(set(names)))
            self.assertNotIn('system/system_ext/priv-app/SyhxMiuiTSM/MITSMClient.apk', names)
            self.assertFalse(any('..' in Path(name).parts or name.endswith('.p12') for name in names))
            for manifest in ('SHA256SUMS', 'INSTALL_SHA256SUMS'):
                self.assertNotIn(b'\r', archive.read(manifest), 'Magisk BusyBox treats CR as part of a filename')
                for line in archive.read(manifest).decode().splitlines():
                    digest, name = line.split('  ', 1)
                    self.assertEqual(hashlib.sha256(archive.read(name)).hexdigest(), digest, name)
            for path in MODULE.glob('*.sh'):
                self.assertEqual(archive.read(path.name), path.read_bytes(), path.name)
            self.assertEqual(archive.read('payload/wallet-compat.apk'),
                             (ROOT / 'hook/wallet-all-in-one/wallet-compat.apk').read_bytes())
            original = (ROOT / 'baseline/com.miui.tsmclient/MITSMClient.apk').read_bytes()
            staged = archive.read('payload/tsm-system/priv-app/SyhxMiuiTSM/MITSMClient.apk')
            self.assertEqual(original, staged)
            self.assertEqual(archive.read('payload/MINextpay.apk'),
                             (ROOT / 'extracted/product_a/app/MINextpay/MINextpay.apk').read_bytes())
            info = json.loads(archive.read('build-info.json'))
            self.assertEqual(info['author'], '烁云辉霞')
            self.assertFalse(info['fresh_flash_device_tested'])

    def test_installer_cleanup_keeps_runtime_integrity_valid(self):
        version = next(line.split('=', 1)[1] for line in (MODULE / 'module.prop').read_text(encoding='utf-8').splitlines() if line.startswith('version='))
        with tempfile.TemporaryDirectory(prefix='syhx-magisk-cleanup-') as temporary:
            work = Path(temporary)
            with zipfile.ZipFile(ROOT / f'module/syhx_wallet_restore-v{version}.zip') as archive:
                archive.extractall(work)
            env = {'TEST_MODULE': work.as_posix()}
            self.run_shell('MODDIR="$TEST_MODULE"; . "$MODDIR/common.sh"; payload_ok install', env)
            # This is the observed Magisk install_module cleanup, not an app or card operation.
            (work / 'README.md').unlink()
            (work / 'customize.sh').unlink()
            self.run_shell('MODDIR="$TEST_MODULE"; . "$MODDIR/common.sh"; payload_ok', env)


    def test_read_only_preflight_passes_and_fails_on_mismatch(self):
        cases = [('healthy', {}, 0), ('route_changed', {'TEST_ROUTE': 'SIM1'}, 1),
                 ('shortcut_disabled', {'TEST_SHORTCUT': '0'}, 0),
                 ('same_uid', {'TEST_NFC_UID': '10400'}, 1),
                 ('missing_vendor', {'TEST_VENDOR': 'missing'}, 1),
                 ('vendor_unreadable', {'TEST_VENDOR': 'unreadable'}, 0),
                 ('nfc_off', {'TEST_NFC': 'OFF'}, 1),
                 ('nfc_unknown', {'TEST_NFC': 'connection unavailable'}, 0),
                 ('installed_changed', {'TEST_TAMPER': '1'}, 1),
                 ('legacy_hook', {'TEST_LEGACY': '1'}, 0),
                 ('legacy_module', {'TEST_OLD_MODULE': '1'}, 1)]
        for name, flags, expected_code in cases:
            with self.subTest(name=name), tempfile.TemporaryDirectory(prefix='syhx-preflight-') as temporary:
                work = Path(temporary)
                state = work / 'state'
                state.mkdir()
                config = work / 'ese.conf'
                config.write_text('[ESE_WHITELIST_APP]\ncom.miui.tsmclient=true\n')
                apk = work / 'payload/wallet-compat.apk'
                apk.parent.mkdir()
                apk.write_bytes(b'hook-fixture')
                payloads = {
                    'cn.syhx.walletcompat': 'payload/wallet-compat.apk',
                    'com.miui.tsmclient': 'payload/tsm-system/priv-app/SyhxMiuiTSM/MITSMClient.apk',
                    'com.xiaomi.account': 'payload/MIUIXiaomiAccount.apk',
                    'com.mipay.wallet': 'payload/MiPayWallet.apk',
                    'com.miui.nextpay': 'payload/MINextpay.apk',
                    'com.xiaomi.micloud.sdk': 'system/system_ext/priv-app/RtMiCloudSDK/RtMiCloudSDK.apk',
                    'com.miui.system': 'system/system_ext/app/miuisystem/miuisystem.apk',
                }
                installed = work / 'installed'
                installed.mkdir()
                for package, relative in payloads.items():
                    target = work / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(b'hook-fixture')
                    (installed / (package + '.apk')).write_bytes(b'hook-fixture')
                if flags.get('TEST_TAMPER'):
                    (installed / 'com.miui.tsmclient.apk').write_bytes(b'changed')
                modules = work / 'modules'
                modules.mkdir()
                if flags.get('TEST_OLD_MODULE'):
                    (modules / 'miui_tsm_host_compat').mkdir()
                hook_hash = hashlib.sha256(apk.read_bytes()).hexdigest()
                (state / 'hook-ready').write_text(hook_hash + '\n')
                (work / 'status.txt').write_text('READY_VERIFY_CARDS_AND_POWER\n')
                common = '''STATE="$TEST_STATE"
check_host() { return 0; }
payload_ok() { return 0; }
pm() {
  case "$1" in
    path)
      if [ -f "$TEST_INSTALLED/$2.apk" ]; then printf 'package:%s/%s.apk\n' "$TEST_INSTALLED" "$2";
      elif [ "${TEST_LEGACY:-0}" = 1 ] && [ "$2" = cn.syhx.tsmcompat ]; then printf 'package:/legacy/base.apk\n'; fi;;
    list)
      case "$*" in
        *com.android.nfc) printf 'package:com.android.nfc uid:%s\n' "${TEST_NFC_UID:-1027}";;
        *) printf 'package:com.miui.tsmclient uid:10400\n';;
      esac;;
    *) return 1;;
  esac
}
settings() {
  [ "$1" = get ] && [ "$2" = global ] || return 1
  case "$3" in
    nfc_multise_active|nfc_multise_active_by_user) printf '%s\n' "${TEST_ROUTE:-Embedded SE}";;
    power_button_double_press) printf '%s\n' "${TEST_SHORTCUT:-3}";;
    syhx_tsm_power_shortcut) printf '1\n';;
    *) return 1;;
  esac
}
dumpsys() { [ "$1" = package ] && [ "$2" = check-permission ] && printf '0\n'; }
cmd() { [ "$1" = nfc ] && [ "$2" = get-state ] && printf '%s\n' "${TEST_NFC:-ON}"; }
lshal() {
  [ "${TEST_VENDOR:-present}" != unreadable ] || return 1
  if [ "${TEST_VENDOR:-present}" = present ]; then
    printf 'vendor.xiaomi.hardware.mlipay@1.1::IMlipayService/default\n'
    printf 'vendor.xiaomi.hardware.mtdservice@1.3::IMTService/default\n'
  fi
  return 0
}
'''
                (work / 'common.sh').write_text(common, newline='\n')
                verify = (MODULE / 'verify.sh').read_text(encoding='utf-8-sig')
                verify = verify.replace('config=/data/vendor/secure_element/oplus_smartcard_access_list.conf', 'config="$TEST_CONFIG"')
                verify = verify.replace('modules=/data/adb/modules', 'modules="$TEST_MODULES"')
                (work / 'verify.sh').write_text(verify, newline='\n')
                env = {**os.environ, 'TEST_STATE': state.as_posix(), 'TEST_CONFIG': config.as_posix(),
                       'TEST_INSTALLED': installed.as_posix(), 'TEST_MODULES': modules.as_posix(), **flags}
                result = subprocess.run([BASH, (work / 'verify.sh').as_posix()], env=env,
                                        capture_output=True, text=True, timeout=30)
                self.assertEqual(result.returncode, expected_code, result.stdout + result.stderr)
                self.assertIn('RESULT PASS' if expected_code == 0 else 'RESULT FAIL', result.stdout)
                if name in ('shortcut_disabled', 'legacy_hook', 'vendor_unreadable', 'nfc_unknown'):
                    self.assertIn('RESULT PASS_WITH_WARNINGS', result.stdout)
                self.assertEqual((state / 'hook-ready').read_text(), hook_hash + '\n')
                self.assertEqual(config.read_text(), '[ESE_WHITELIST_APP]\ncom.miui.tsmclient=true\n')

    def test_combined_hook_routes_and_scopes(self):
        hook = ROOT / 'hook/wallet-all-in-one'
        init = (hook / 'assets/xposed_init').read_text().splitlines()
        self.assertEqual(init, ['cn.syhx.accountcompat.FrameworkEntry', 'cn.syhx.tsmcompat.IsolationEntry'])
        source = (hook / 'src/cn/syhx/tsmcompat/IsolationEntry.java').read_text(encoding='utf-8')
        self.assertIn('new ComponentName("cn.syhx.walletcompat",', source)
        self.assertEqual(source.count('BootstrapState.recordReady(modulePath)'), 1)
        self.assertNotIn('Diagnostics.install', source)
        for package in ('android', 'com.xiaomi.account', 'com.miui.tsmclient'):
            self.assertIn(f'<item>{package}</item>', (hook / 'res/values/arrays.xml').read_text())

    def test_boot_staging_guards(self):
        cases = [
            ('no_hook', {}, False, False, 'ENABLE_LSPOSED_AND_REBOOT'),
            ('wrong_hook', {'HOOK': 'wrong'}, False, False, 'ENABLE_LSPOSED_AND_REBOOT'),
            ('new_ready', {'HOOK': 'valid'}, False, True, 'SELECT_TSM_SCOPE_AND_REBOOT'),
            ('already_staged', {'HOOK': 'valid'}, True, True, 'READY_VERIFY_CARDS_AND_POWER'),
            ('permission_denied', {'HOOK': 'valid', 'TEST_PERMISSION': 'denied'}, True, True, 'PRIVILEGED_PERMISSION_MISSING'),
            ('wrong_host', {'TEST_HOST': '0'}, False, False, 'HOST_MISMATCH'),
            ('bad_payload', {'TEST_PAYLOAD': '0'}, False, False, 'PAYLOAD_MISMATCH'),
            ('install_failure', {'HOOK': 'valid', 'TEST_FAIL_PACKAGE': 'com.xiaomi.account'}, False, False, 'APP_INSTALL_FAILED'),
            ('nextpay_failure', {'HOOK': 'valid', 'TEST_FAIL_PACKAGE': 'com.miui.nextpay'}, False, False, 'APP_INSTALL_FAILED'),
            ('bad_uid', {'HOOK': 'valid', 'TEST_UID': '1027'}, False, False, 'TSM_UID_NOT_ISOLATED'),
            ('staged_tampered', {'HOOK': 'valid', 'TAMPER': '1'}, True, True, 'STAGED_TSM_MISMATCH'),
        ]
        for name, flags, staged, tsm_allowed, expected in cases:
            with self.subTest(name=name), tempfile.TemporaryDirectory(prefix='syhx-restore-') as temporary:
                work = Path(temporary)
                state = work / 'state'
                state.mkdir()
                payload = work / 'payload/tsm-system'
                apk = payload / 'priv-app/SyhxMiuiTSM/MITSMClient.apk'
                xml = payload / 'etc/permissions/privapp-permissions-syhx-tsm.xml'
                for path, data in ((apk, b'original-tsm-fixture'), (xml, b'<permissions/>'),
                                   (work / 'payload/wallet-compat.apk', b'hook-fixture')):
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(data)
                if flags.get('HOOK'):
                    digest = hashlib.sha256(b'hook-fixture').hexdigest() if flags['HOOK'] == 'valid' else 'wrong'
                    (state / 'hook-ready').write_text(digest)
                if staged:
                    for path in (apk, xml):
                        target = work / 'system/system_ext' / path.relative_to(payload)
                        target.parent.mkdir(parents=True, exist_ok=True)
                        target.write_bytes(path.read_bytes())
                    if flags.get('TAMPER'):
                        (work / 'system/system_ext/priv-app/SyhxMiuiTSM/MITSMClient.apk').write_bytes(b'tampered')
                common = (MODULE / 'common.sh').read_text().replace('STATE=/data/system/syhx_wallet_compat', 'STATE="$TEST_STATE"')
                common += '''
check_host() { [ "$TEST_HOST" = 1 ]; }
payload_ok() { [ "$TEST_PAYLOAD" = 1 ]; }
getprop() { printf '1\n'; }
log() { :; }
install_apk() { printf '%s\n' "$2" >> "$TEST_TRACE"; [ "$TEST_FAIL_PACKAGE" != "$2" ]; }
configure_allowlist() { printf 'ESE\n' >> "$TEST_TRACE"; }
apply_settings() { printf 'SETTINGS\n' >> "$TEST_TRACE"; }
pm() {
  case "$1" in
    list) printf 'package:com.miui.tsmclient uid:%s\n' "$TEST_UID";;
    *) return 1;;
  esac
}
dumpsys() {
  [ "$1" = package ] && [ "$2" = check-permission ] || return 1
  if [ "$TEST_PERMISSION" = granted ]; then printf '0\n'; else printf '%s\n' '-1'; fi
}
'''
                (work / 'common.sh').write_text(common, newline='\n')
                service = (MODULE / 'service.sh').read_text()
                (work / 'service.sh').write_text(service, newline='\n')
                env = {**os.environ, 'TEST_STATE': state.as_posix(), 'TEST_TRACE': (work / 'trace').as_posix(),
                       'TEST_HOST': '1', 'TEST_PAYLOAD': '1', 'TEST_PERMISSION': 'granted',
                       'TEST_UID': '10400', 'TEST_FAIL_PACKAGE': '', **flags}
                result = subprocess.run([BASH, (work / 'service.sh').as_posix()], env=env,
                                        capture_output=True, text=True, timeout=30)
                self.assertEqual((work / 'status.txt').read_text().strip(), expected)
                successful = expected in ('ENABLE_LSPOSED_AND_REBOOT', 'SELECT_TSM_SCOPE_AND_REBOOT', 'READY_VERIFY_CARDS_AND_POWER')
                self.assertEqual(result.returncode, 0 if successful else 1, result.stderr)
                trace = (work / 'trace').read_text() if (work / 'trace').exists() else ''
                self.assertEqual('ESE' in trace, tsm_allowed)
                if expected in ('HOST_MISMATCH', 'PAYLOAD_MISMATCH'):
                    self.assertEqual(trace, '')
                if not flags.get('HOOK') or flags.get('HOOK') == 'wrong':
                    self.assertNotIn('com.miui.tsmclient', trace)
                    self.assertFalse((work / 'system/system_ext/priv-app/SyhxMiuiTSM/MITSMClient.apk').exists())

    def test_allowlist_edit_is_narrow_idempotent_and_backs_up_absence(self):
        fixtures = [None, '[OTHER]\nkeep=true\n',
                    '[ESE_WHITELIST_APP]\ncom.miui.tsmclient=false\nother.app=true\n[OTHER]\nkeep=true\n',
                    '[ESE_WHITELIST_APP]\ncom.miui.tsmclient=true\n']
        for initial in fixtures:
            with self.subTest(initial=initial), tempfile.TemporaryDirectory(prefix='syhx-ini-') as temporary:
                work = Path(temporary)
                state = work / 'state'
                state.mkdir()
                config = work / 'ese.conf'
                if initial is not None:
                    config.write_text(initial)
                common = (MODULE / 'common.sh').read_text()
                common = common.replace('STATE=/data/system/syhx_wallet_compat', 'STATE="$TEST_STATE"')
                common = common.replace('config=/data/vendor/secure_element/oplus_smartcard_access_list.conf', 'config="$TEST_CONFIG"')
                common = common.replace('[ -d /data/vendor/secure_element ]', '[ -d "$TEST_PARENT" ]')
                script = work / 'common.sh'
                script.write_text(common, newline='\n')
                env = {'TEST_STATE': state.as_posix(), 'TEST_CONFIG': config.as_posix(), 'TEST_PARENT': work.as_posix()}
                self.run_shell(f'. "{script.as_posix()}"; chown() {{ :; }}; restorecon() {{ :; }}; configure_allowlist', env)
                once = config.read_text()
                self.run_shell(f'. "{script.as_posix()}"; chown() {{ :; }}; restorecon() {{ :; }}; configure_allowlist', env)
                self.assertEqual(config.read_text(), once)
                self.assertEqual(once.count('com.miui.tsmclient=true'), 1)
                if initial is None:
                    self.assertTrue((state / 'ese-did-not-exist').exists())
                else:
                    self.assertEqual((state / 'ese-before.conf').read_text(), initial)
                if initial and 'keep=true' in initial:
                    self.assertIn('[OTHER]\nkeep=true', once)
                if initial and 'other.app' in initial:
                    self.assertIn('other.app=true', once)

    def test_no_destructive_app_or_card_commands(self):
        import re
        for path in MODULE.glob('*.sh'):
            content = path.read_text(encoding='utf-8')
            self.assertIsNone(re.search(r'\bpm\s+(?:uninstall|clear)\b|\bsetenforce\b', content), path.name)
            self.assertNotIn('pm check-permission', content)
        preboot = (MODULE / 'post-fs-data.sh').read_text()
        self.assertIn('rm -f "$STATE/hook-ready" "$STATE/hook-ready.tmp"', preboot)

if __name__ == '__main__':
    unittest.main(verbosity=2)
