"""离线核对 marble ColorOS 17 NFC 修复包、配置字节和 Android 脚本的实际行为。"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
NAME = 'marble_coloros17_nfc_fix'
MODULE = ROOT / 'module' / NAME
ARCHIVE = MODULE.with_name(f'{NAME}-v1.0.0.zip')
BUILDER = ROOT / 'tools/build_nfc_fix.py'
BASE = ROOT / 'baseline/sn100-nfc'
CONF = 'libnfc-mtp-SN100.conf'
PAYLOAD = 'system/vendor/etc/' + CONF
SCRIPTS = {'common.sh', 'customize.sh', 'service.sh', 'uninstall.sh', 'verify.sh', 'action.sh'}


def digest(data):
    return hashlib.sha256(data).hexdigest()


class ReleaseTests(unittest.TestCase):
    def test_exact_seven_line_diff_and_crc(self):
        original = (BASE / CONF).read_bytes()
        self.assertEqual(digest(original), '844b02f11e162225f10004d68b63a53ac950e53427e147694e005f23f000fd92')
        self.assertEqual((BASE / (CONF + '_crc')).read_bytes(), struct.pack('<I', zlib.crc32(original)))
        patched = (MODULE / PAYLOAD).read_bytes()
        before, after = original.splitlines(True), patched.splitlines(True)
        self.assertEqual(len(before), len(after))
        changes = [(a, b) for a, b in zip(before, after) if a != b]
        expected = [
            (b'DEFAULT_AID_ROUTE=0x02\n', b'DEFAULT_AID_ROUTE=0x01\n'),
            (b'DEFAULT_ISODEP_ROUTE=0x02\n', b'DEFAULT_ISODEP_ROUTE=0x01\n'),
            (b'DEFAULT_MIFARE_CLT_ROUTE=0x02\n', b'DEFAULT_MIFARE_CLT_ROUTE=0x01\n'),
            (b'DEFAULT_FELICA_CLT_ROUTE=0x02\n', b'DEFAULT_FELICA_CLT_ROUTE=0x01\n'),
            (b'DEFAULT_SYS_CODE_ROUTE=0x02\n', b'DEFAULT_SYS_CODE_ROUTE=0x00\n'),
            (b'DEFAULT_OFFHOST_ROUTE=0x02\n', b'DEFAULT_OFFHOST_ROUTE=0x01\n'),
            (b'NXP_RESTART_RF_FOR_NFCEE_RECOVERY=0\n', b'NXP_RESTART_RF_FOR_NFCEE_RECOVERY=1\n'),
        ]
        self.assertEqual(changes, expected)
        for item in (b'DEFAULT_AID_PWR_STATE=0x3B', b'DEFUALT_GSMA_PWR_STATE=0x3B',
                     b'NXP_P61_LS_DEFAULT_INTERFACE=0x02', b'NXP_P61_JCOP_DEFAULT_INTERFACE=0x02'):
            self.assertIn(item + b'\n', after)
        self.assertNotIn(b'\r', patched)
        self.assertEqual((MODULE / (PAYLOAD + '_crc')).read_bytes(), struct.pack('<I', zlib.crc32(patched)))

    def test_zip_and_manifests(self):
        self.assertTrue(ARCHIVE.is_file())
        self.assertEqual(ARCHIVE.with_suffix('.zip.sha256').read_text(),
                         f'{digest(ARCHIVE.read_bytes())}  {ARCHIVE.name}\n')
        content = SCRIPTS | {'module.prop', 'README.md', PAYLOAD, PAYLOAD + '_crc'}
        install = content | {'build-info.json', 'SHA256SUMS'}
        runtime = install - {'SHA256SUMS', 'README.md', 'customize.sh'}
        with zipfile.ZipFile(ARCHIVE) as archive:
            self.assertIsNone(archive.testzip())
            self.assertCountEqual(archive.namelist(), install | {'INSTALL_SHA256SUMS'})
            for name in archive.namelist():
                self.assertEqual(archive.read(name), (MODULE / name).read_bytes(), name)
                mode = (archive.getinfo(name).external_attr >> 16) & 0o777
                self.assertEqual(mode, 0o755 if name.endswith('.sh') else 0o644, name)
            for manifest, entries in [('SHA256SUMS', runtime), ('INSTALL_SHA256SUMS', install)]:
                lines = [f'{digest(archive.read(name))}  {name}\n' for name in sorted(entries)]
                self.assertEqual(archive.read(manifest), ''.join(lines).encode())
            info = json.loads(archive.read('build-info.json'))
            self.assertEqual(info['files'], {name: digest(archive.read(name)) for name in content})
            self.assertEqual(info['version'], '1.0.0')
            self.assertEqual(info['id'], NAME)
            self.assertEqual(info['author'], '烁云辉霞')

    def test_shell_syntax_and_encoding(self):
        for path in MODULE.rglob('*.sh'):
            with self.subTest(script=path.name):
                data = path.read_bytes()
                self.assertTrue(data.decode('utf-8').startswith('#!/system/bin/sh\n'))
                self.assertNotIn(b'\r', data)
                subprocess.run(['sh', '-n', path], check=True)

    def test_rebuild_and_rejection_of_damaged_inputs(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            module = work / MODULE.relative_to(ROOT)
            base = work / BASE.relative_to(ROOT)
            builder = work / BUILDER.relative_to(ROOT)
            builder.parent.mkdir()
            shutil.copyfile(BUILDER, builder)
            shutil.copytree(BASE, base)
            module.mkdir(parents=True)
            for name in SCRIPTS | {'module.prop', 'README.md'}:
                shutil.copyfile(MODULE / name, module / name)
            script = module / 'common.sh'
            script.write_bytes(b'\xef\xbb\xbf' + script.read_bytes().replace(b'\n', b'\r\n'))
            (module / 'status.txt').write_text('本机状态')
            for name, error in [(CONF, 'SHA-256'), (CONF + '_crc', 'CRC32')]:
                path = base / name
                path.write_bytes(path.read_bytes() + b'!')
                result = subprocess.run([sys.executable, builder], capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(error, result.stderr)
                self.assertFalse((module / PAYLOAD).exists())
                self.assertFalse((module.parent / ARCHIVE.name).exists())
                shutil.copyfile(BASE / name, path)
            subprocess.run([sys.executable, builder], capture_output=True, check=True)
            self.assertEqual(script.read_bytes(), (MODULE / script.name).read_bytes())
            self.assertEqual((module.parent / ARCHIVE.name).read_bytes(), ARCHIVE.read_bytes())

    def test_patch_rejects_missing_or_duplicate_line(self):
        from tools.build_nfc_fix import patch_config
        original = (BASE / CONF).read_bytes()
        line = b'DEFAULT_ISODEP_ROUTE=0x02\n'
        for damaged in (original.replace(line, b'#' + line), original + line):
            with self.assertRaisesRegex(ValueError, 'DEFAULT_ISODEP_ROUTE'):
                patch_config(damaged)


# 工具桩仅模拟 Android 命令。直接解压发布包，所有脚本和清单原样运行。
ANDROID = r'''#!/bin/sh
tool=${0##*/}
printf '%s %s\n' "$tool" "$*" >> "$TEST_ROOT/trace"
# 用模拟等待次数推进开机状态，启动完成前拒绝访问设置服务。
if [ -n "$BOOT_AFTER" ]; then
    BOOT=1
    if [ "$(grep -c '^sleep 2$' "$TEST_ROOT/trace")" -lt "$BOOT_AFTER" ]; then
        BOOT=0
        [ "$tool" != settings ] || exit 1
    fi
fi
case "$tool" in
    getprop)
        case "$1" in
            ro.product.device) echo "${DEVICE-marble}" ;;
            ro.product.vendor.device) echo "${VENDOR_DEVICE-unknown}" ;;
            ro.build.version.sdk) echo "${SDK-37}" ;;
            sys.boot_completed) echo "${BOOT-1}" ;;
            *) exit 1 ;;
        esac ;;
    settings)
        file="$TEST_ROOT/settings/$2.$3"
        case "$1" in
            get)
                [ "$3" != "$FAIL_READ" ] || exit 1
                if [ -f "$file" ]; then cat "$file"; else echo null; fi ;;
            put)
                [ "$#" = 4 ] && [ "$3" != "$FAIL_WRITE" ] || exit 1
                [ "$3" != "$IGNORE_WRITE" ] || exit 0
                printf '%s\n' "$4" > "$file" ;;
            delete) rm -f "$file" ;;
            *) exit 1 ;;
        esac ;;
    dumpsys) [ "$*" = nfc ] && cat "$TEST_ROOT/dump" ;;
    pm)
        [ "$*" = 'path io.mitsuha.wallet.consent' ] && [ "$NO_PACKAGE" != 1 ] || exit 1
        if [ -n "$NEW_CHOICE" ]; then
            printf '%s\n' "$NEW_CHOICE" > "$TEST_ROOT/settings/secure.nfc_payment_default_component"
        fi
        echo package:/system_ext/app/SyhxWalletConsent/base.apk ;;
    svc)
        [ "$NO_SVC" != 1 ] || exit 1
        case "$*" in
            'nfc disable') exit 0 ;;
            'nfc enable') [ "$FAIL_ENABLE" != 1 ] ;;
            *) exit 1 ;;
        esac ;;
    cmd)
        [ "$NO_CMD" != 1 ] || exit 1
        case "$*" in
            'nfc set-nfc-enabled false'|'nfc set-nfc-enabled true') exit 0 ;;
            *) exit 1 ;;
        esac ;;
    sha256sum) exec "$REAL_SHA256SUM" "$@" ;;
    sleep|restorecon|log) exit 0 ;;
    *) exit 1 ;;
esac
'''

INSTALLER = r'''
abort() { printf 'ABORT %s\n' "$1"; exit 42; }
ui_print() { printf '%s\n' "$1"; }
set_perm_recursive() {
    printf 'set_perm_recursive %s\n' "$*" >> "$TEST_ROOT/trace"
    [ -z "$FAIL_LABEL" ] || [ "$6" != "$FAIL_LABEL" ] || return 1
    find "$1" -type d -exec chmod "$4" {} + && find "$1" -type f -exec chmod "$5" {} +
}
set_perm() {
    printf 'set_perm %s\n' "$*" >> "$TEST_ROOT/trace"
    chmod "$4" "$1"
}
. "$MODPATH/customize.sh"
'''

COMPONENT = 'io.mitsuha.wallet.consent/cn.syhx.tsmcompat.EsePaymentService'
PAYMENT = 'secure.nfc_payment_default_component'
MASK = 'global.listenMask'
ACTIVE = 'global.nfc_multise_active'
BY_USER = 'global.nfc_multise_active_by_user'
DUMP = '''mState=on
DiscoveryParameters: techMask=5
NFC_A_PASSIVE_LISTEN_MODE NFC_F_PASSIVE_LISTEN_MODE
Routing table:
  Empty_AID                      0xC0  0x3B
  PROTOCOL_ISO_DEP               0xC0  0x3B
  TECHNOLOGY_A                   0xC0  0x3B
  325041592E5359532E4444463031   0xC0  0x3B
'''


class AndroidTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix='marble-nfc-')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.module = self.root / 'data/adb/modules' / NAME
        self.state = self.root / 'data/system' / NAME
        self.status = self.module / 'status.txt'
        self.config = self.root / 'vendor/etc' / CONF
        self.crc = self.config.with_name(CONF + '_crc')
        self.allowlist = self.root / 'data/vendor/secure_element/oplus_smartcard_access_list.conf'
        self.apk = self.root / 'data/app/com.miui.tsmclient/base.apk'
        self.dump = self.root / 'dump'
        self.trace = self.root / 'trace'
        self.settings = self.root / 'settings'
        self.settings.mkdir()
        with zipfile.ZipFile(ARCHIVE) as archive:
            archive.extractall(self.module)
        self.config.parent.mkdir(parents=True)
        shutil.copyfile(self.module / PAYLOAD, self.config)
        shutil.copyfile(self.module / (PAYLOAD + '_crc'), self.crc)
        self.allowlist.parent.mkdir(parents=True)
        self.allowlist.write_text('[ESE_WHITELIST_APP]\ncom.miui.tsmclient=true\n')
        self.apk.parent.mkdir(parents=True)
        self.apk.write_bytes(b'protected')
        self.dump.write_text(DUMP)
        self.set_values({ACTIVE: 'SIM1', BY_USER: '0'})
        tools = self.root / 'bin'
        tools.mkdir()
        for name in 'getprop settings dumpsys svc cmd log pm sha256sum restorecon sleep'.split():
            mock = tools / name
            mock.write_text(ANDROID)
            mock.chmod(0o755)
        self.env = {'TEST_ROOT': str(self.root), 'MODPATH': str(self.module),
                    'PATH': f'{tools}{os.pathsep}{os.environ["PATH"]}',
                    'REAL_SHA256SUM': shutil.which('sha256sum')}

    def set_values(self, values):
        for key, value in values.items():
            (self.settings / key).write_text(value + '\n')

    def values(self):
        return {file.name: file.read_text().rstrip('\n') for file in self.settings.iterdir()}

    def run_script(self, name, code=0, **flags):
        command = ['sh', '-c', INSTALLER] if name == 'customize' else ['sh', self.module / f'{name}.sh']
        self.trace.write_text('')
        result = subprocess.run(command, cwd=self.root, env={**self.env, **flags},
                                timeout=12, capture_output=True, text=True, encoding='utf-8')
        self.calls = self.trace.read_text().splitlines()
        self.assertEqual(result.returncode, code, result.stdout + result.stderr + str(self.calls))
        return result.stdout

    def writes(self):
        return [s for s in self.calls if s.startswith(('settings put ', 'settings delete ', 'svc ', 'cmd '))]

    def test_installer_and_cleanup(self):
        output = self.run_script('customize')
        self.assertIn('不卸载应用', output)
        self.assertIn('sha256sum -c INSTALL_SHA256SUMS', self.calls)
        for name in SCRIPTS:
            self.assertEqual((self.module / name).stat().st_mode & 0o777, 0o755)
        for name in [PAYLOAD, PAYLOAD + '_crc']:
            self.assertEqual((self.module / name).stat().st_mode & 0o777, 0o644)
        self.run_script('customize', DEVICE='other', VENDOR_DEVICE='marble')
        for name in ['README.md', 'customize.sh']:
            (self.module / name).unlink()
        self.run_script('service')
        self.assertIn('sha256sum -c SHA256SUMS', self.calls)

    def test_installer_vendor_contexts(self):
        self.run_script('customize')
        permissions = [call for call in self.calls if call.startswith('set_perm')]
        vendor = self.module / 'system/vendor'
        self.assertEqual(permissions[:3], [
            f'set_perm_recursive {self.module} 0 0 0755 0644',
            f'set_perm_recursive {vendor} 0 0 0755 0644 u:object_r:vendor_file:s0',
            f'set_perm_recursive {vendor}/etc 0 0 0755 0644 u:object_r:vendor_configs_file:s0',
        ])
        self.assertCountEqual(permissions[3:], [f'set_perm {self.module / name} 0 0 0755' for name in SCRIPTS])

    def test_installer_aborts_on_label_failure(self):
        for label, message in [('vendor_file', '设置 vendor 权限失败。'),
                               ('vendor_configs_file', '设置 vendor 配置标签失败。')]:
            with self.subTest(label=label):
                output = self.run_script('customize', 42, FAIL_LABEL=f'u:object_r:{label}:s0')
                self.assertIn('ABORT ' + message, output)
                self.assertFalse(any(call.startswith('set_perm ') for call in self.calls))

    def test_host_guards(self):
        for flags in [{'DEVICE': 'other'}, {'SDK': '36'}, {}]:
            with self.subTest(flags=flags):
                if not flags:
                    self.config.unlink()
                self.assertIn('ABORT', self.run_script('customize', 42, **flags))
                self.run_script('service', 1, **flags)
                self.assertEqual(self.status.read_text().strip(), 'HOST_MISMATCH')
                self.assertFalse(self.writes())
                self.assertFalse(self.state.exists())

    def test_damaged_payload(self):
        (self.module / (PAYLOAD + '_crc')).write_bytes(b'XXXX')
        self.assertIn('校验失败', self.run_script('customize', 42))
        self.run_script('service', 1)
        self.assertIn('PAYLOAD_MISMATCH', self.status.read_text())
        self.assertFalse(self.writes())
        self.assertFalse(self.state.exists())

    def test_boot_limit(self):
        self.run_script('service', 1, BOOT='0')
        self.assertIn('BOOT_TIMEOUT', self.status.read_text())
        self.assertEqual(self.calls.count('sleep 2'), 90)
        self.assertFalse(self.state.exists())
        self.assertFalse(self.writes())

    def test_first_boot_then_idempotence_and_sim_drift(self):
        self.run_script('service')
        self.assertEqual(self.values(), {MASK: '5', PAYMENT: COMPONENT, ACTIVE: 'Embedded SE', BY_USER: '1'})
        self.assertEqual(self.writes(), [
            'settings put global listenMask 5', 'svc nfc disable', 'svc nfc enable',
            'settings put secure nfc_payment_default_component ' + COMPONENT,
            'settings put global nfc_multise_active Embedded SE',
            'settings put global nfc_multise_active_by_user 1'])
        self.assertEqual(self.calls.count('sleep 1'), 1)
        self.assertEqual(self.state.stat().st_mode & 0o777, 0o700)
        backups = {p.name: p.read_text().strip() for p in self.state.iterdir()}
        self.assertEqual(backups, {'setting-listenMask': '__UNSET__', 'setting-nfc_multise_active': 'SIM1',
                                   'setting-nfc_multise_active_by_user': '0'})
        status = self.status.read_text().strip()
        self.assertIn('CONFIG_MOUNTED ALLOWLIST_OK', status)
        self.assertIn('log -t MarbleColorOS17NfcFix ' + status, self.calls)
        self.run_script('service')
        self.assertFalse(self.writes())
        self.assertNotIn('dumpsys nfc', self.calls)
        self.set_values({ACTIVE: 'SIM1', BY_USER: '0', PAYMENT: 'io.mitsuha.wallet.consent/.OtherService'})
        self.run_script('service')
        self.assertEqual(self.writes(), ['settings put global nfc_multise_active Embedded SE',
                                         'settings put global nfc_multise_active_by_user 1'])
        self.assertEqual(backups, {p.name: p.read_text().strip() for p in self.state.iterdir()})

    def test_preserve_other_payment_app(self):
        self.set_values({PAYMENT: 'other.app/.Payment', MASK: '5'})
        self.run_script('service')
        self.assertFalse(self.writes())
        self.assertEqual(self.values(), {PAYMENT: 'other.app/.Payment', MASK: '5', ACTIVE: 'SIM1', BY_USER: '0'})
        self.assertIn('ROUTE_PRESERVED', self.status.read_text())

    def test_payment_changed_during_package_lookup(self):
        self.run_script('service', NEW_CHOICE='other.app/.Payment')
        self.assertEqual(self.values(), {PAYMENT: 'other.app/.Payment', MASK: '5', ACTIVE: 'SIM1', BY_USER: '0'})

    def test_missing_package_and_directory_fallback(self):
        self.set_values({PAYMENT: '', MASK: '5'})
        self.run_script('service', NO_PACKAGE='1')
        self.assertFalse(self.writes())
        (self.root / 'system_ext/app/SyhxWalletConsent').mkdir(parents=True)
        self.run_script('service', NO_PACKAGE='1')
        self.assertEqual(self.values()[PAYMENT], COMPONENT)
        self.assertEqual(self.values()[BY_USER], '1')

    def test_nfc_off_stays_off(self):
        self.dump.write_text('mState=off\n')
        self.run_script('service')
        self.assertEqual(self.values()[MASK], '5')
        self.assertFalse(any(c.startswith(('svc ', 'cmd ')) for c in self.calls))

    def test_unknown_nfc_state_never_toggles(self):
        self.dump.write_text('无法读取 NFC 服务\n')
        self.run_script('service')
        self.assertIn('NEED_TOGGLE_NFC', self.status.read_text())
        self.assertFalse(any(c.startswith(('svc ', 'cmd ')) for c in self.calls))
        self.assertEqual(self.values()[BY_USER], '1')

    def test_conflicting_nfc_state_never_toggles(self):
        self.dump.write_text('mState=off\nmState=on\n')
        self.run_script('service')
        self.assertFalse(any(c.startswith(('svc ', 'cmd ')) for c in self.calls))
        self.assertIn('NEED_TOGGLE_NFC', self.status.read_text())

    def test_refresh_fallback(self):
        self.run_script('service', NO_SVC='1')
        self.assertEqual([c for c in self.calls if c.startswith(('cmd ', 'sleep '))],
                         ['cmd nfc set-nfc-enabled false', 'sleep 1', 'cmd nfc set-nfc-enabled true'])
        self.assertNotIn('NEED_TOGGLE_NFC', self.status.read_text())

    def test_refresh_failure_is_nonfatal(self):
        for flags in [{'NO_SVC': '1', 'NO_CMD': '1'}, {'FAIL_ENABLE': '1'}]:
            with self.subTest(flags=flags):
                self.set_values({MASK: '7'})
                self.run_script('service', **flags)
                self.assertIn('NEED_TOGGLE_NFC', self.status.read_text())
                self.assertEqual(self.values()[BY_USER], '1')
                self.assertEqual(self.values()[MASK], '5')
                if 'FAIL_ENABLE' in flags:
                    self.assertFalse(any(c.startswith('cmd ') for c in self.calls))
                self.run_script('service')
                self.assertFalse(self.writes())

    def test_unconfirmed_write_never_toggles(self):
        for flags in [{'IGNORE_WRITE': 'listenMask'}, {'FAIL_WRITE': 'listenMask'}]:
            self.run_script('service', 1, **flags)
            self.assertNotIn(MASK, self.values())
            self.assertNotIn('dumpsys nfc', self.calls)
            self.assertEqual(self.writes(), ['settings put global listenMask 5'])

    def test_settings_read_failure_is_not_absence(self):
        self.run_script('service', 1, FAIL_READ='listenMask')
        self.assertFalse(self.writes())
        self.assertFalse((self.state / 'setting-listenMask').exists())
        self.set_values({MASK: '5', PAYMENT: 'other.app/.Payment'})
        self.run_script('service', 1, FAIL_READ='nfc_payment_default_component')
        self.assertFalse(self.writes())
        self.assertEqual(self.values()[PAYMENT], 'other.app/.Payment')

    def test_service_reports_bad_mount_and_allowlist(self):
        self.config.write_bytes((BASE / CONF).read_bytes())
        self.allowlist.write_text('#com.miui.tsmclient=true\ncom.miui.tsmclient=false\n')
        self.run_script('service')
        status = self.status.read_text().strip()
        self.assertIn('CONFIG_NOT_MOUNTED ALLOWLIST_MISSING', status)
        self.assertIn('log -t MarbleColorOS17NfcFix ' + status, self.calls)
        self.assertEqual(self.config.read_bytes(), (BASE / CONF).read_bytes())
        self.assertEqual(self.allowlist.read_text(), '#com.miui.tsmclient=true\ncom.miui.tsmclient=false\n')

    def test_uninstall_waits_for_boot(self):
        self.run_script('service')
        self.run_script('uninstall', BOOT_AFTER='3')
        self.assertEqual(self.calls[:7], ['getprop sys.boot_completed', 'sleep 2'] * 3 + ['getprop sys.boot_completed'])
        self.assertEqual(self.calls.count('sleep 2'), 3)
        self.assertNotIn(MASK, self.values())
        self.assertEqual(self.values()[BY_USER], '0')
        self.assertFalse(self.state.exists())

    def test_uninstall_attempts_restore_after_timeout(self):
        self.run_script('service')
        self.run_script('uninstall', BOOT='0')
        self.assertEqual(self.calls.count('sleep 2'), 30)
        self.assertNotIn(MASK, self.values())
        self.assertEqual(self.values()[BY_USER], '0')
        self.assertFalse(self.state.exists())

    def test_uninstall_timeout_keeps_backups_if_settings_unavailable(self):
        self.run_script('service')
        backups = {p.name: p.read_bytes() for p in self.state.iterdir()}
        self.run_script('uninstall', 1, BOOT_AFTER='31')
        self.assertEqual(self.calls.count('sleep 2'), 30)
        self.assertIn('settings get global listenMask', self.calls)
        self.assertIn('settings get global nfc_multise_active_by_user', self.calls)
        self.assertEqual(backups, {p.name: p.read_bytes() for p in self.state.iterdir()})

    def test_uninstall_restores_only_requested_keys(self):
        protected = {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in (self.allowlist, self.apk)}
        self.run_script('service')
        self.run_script('service')
        self.run_script('uninstall')
        self.assertFalse(any(call.startswith('sleep ') for call in self.calls))
        self.assertEqual(self.writes(), ['settings delete global listenMask',
                                        'settings put global nfc_multise_active_by_user 0'])
        self.assertEqual(self.values(), {PAYMENT: COMPONENT, ACTIVE: 'Embedded SE', BY_USER: '0'})
        self.assertFalse(self.state.exists())
        self.assertFalse(any(c.startswith('pm ') for c in self.calls))
        self.assertEqual(protected, {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in protected})
        self.run_script('uninstall')
        self.assertFalse(self.writes())

    def test_uninstall_keeps_backups_on_failure_then_retries(self):
        self.set_values({MASK: '7'})
        (self.settings / BY_USER).unlink()
        self.run_script('service')
        self.run_script('uninstall', 1, FAIL_WRITE='listenMask')
        self.assertTrue(self.state.exists())
        self.run_script('uninstall')
        self.assertEqual(self.values()[MASK], '7')
        self.assertNotIn(BY_USER, self.values())
        self.assertFalse(self.state.exists())

    def verify(self, name, problem=None):
        def snapshot():
            return {p: (p.read_bytes(), p.stat().st_mtime_ns) for p in self.root.rglob('*')
                    if p.is_file() and p != self.trace}
        before = snapshot()
        output = self.run_script(name, int(problem is not None))
        self.assertFalse(self.writes())
        self.assertEqual(before, snapshot())
        if problem:
            self.assertIn('RESULT FAIL', output)
            self.assertTrue(any(line.startswith('FAIL') and problem in line for line in output.splitlines()), output)
        else:
            self.assertIn('RESULT PASS', output)
            self.assertNotIn('FAIL', output)
            for key in ['DEFAULT_AID_ROUTE', 'DEFAULT_ISODEP_ROUTE', 'DEFAULT_MIFARE_CLT_ROUTE',
                        'DEFAULT_FELICA_CLT_ROUTE', 'DEFAULT_SYS_CODE_ROUTE', 'DEFAULT_OFFHOST_ROUTE',
                        'NXP_RESTART_RF_FOR_NFCEE_RECOVERY', '_crc', 'techMask', 'Empty_AID',
                        'PROTOCOL_ISO_DEP', 'TECHNOLOGY_A', '325041592E5359532E4444463031',
                        'listenMask', 'nfc_multise_active=Embedded SE', 'nfc_multise_active_by_user=1',
                        COMPONENT, 'com.miui.tsmclient=true']:
                self.assertIn(key, output)

    def test_verify_and_action_read_only(self):
        self.run_script('service')
        for name in ['verify', 'action']:
            with self.subTest(name=name):
                self.dump.write_text(DUMP)
                self.config.write_bytes((self.module / PAYLOAD).read_bytes())
                self.verify(name)
                self.dump.write_text(DUMP + 'NFC_B_PASSIVE_LISTEN_MODE\n')
                self.verify(name, 'NFC_B_PASSIVE_LISTEN_MODE')
                self.dump.write_text(DUMP)
                self.config.write_bytes((BASE / CONF).read_bytes())
                self.verify(name, '未挂载')

    def test_verify_android_aid_prefix(self):
        self.run_script('service')
        self.dump.write_text(DUMP.replace('  32504159', '  AID_32504159'))
        self.verify('verify')

    def test_verify_distinguishes_nfcee_and_power_state(self):
        self.run_script('service')
        self.dump.write_text(DUMP.replace('0xC0  0x3B', '0x02  0xC0', 1))
        self.verify('verify', 'Empty_AID')

    def test_verify_conflicting_routes(self):
        self.run_script('service')
        self.dump.write_text(DUMP + '  TECHNOLOGY_A   0x02  0x3B\n')
        self.verify('verify', 'TECHNOLOGY_A')

    def test_verify_bad_crc_route_and_mask(self):
        self.run_script('service')
        for bad in [b'\x00' * 4, self.crc.read_bytes() + b'\x00']:
            self.crc.write_bytes(bad)
            self.verify('verify', '_crc')
        self.crc.write_bytes((self.module / (PAYLOAD + '_crc')).read_bytes())
        for old, new, problem in [('0xC0', '0xC1', 'Empty_AID'), ('techMask=5', 'techMask=51', 'techMask'),
                                  ('TECHNOLOGY_A', 'TECHNOLOGY_AB', 'TECHNOLOGY_A'),
                                  ('PROTOCOL_ISO_DEP', 'PROTOCOL_ISO_DEP_EXTRA', 'PROTOCOL_ISO_DEP')]:
            self.dump.write_text(DUMP.replace(old, new, 1))
            self.verify('verify', problem)


if __name__ == '__main__':
    unittest.main(verbosity=2)
