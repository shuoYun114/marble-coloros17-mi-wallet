"""Author: 烁云辉霞. Exercise repeat boots, retry boundaries and real Hook initialization."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
BASH = r'C:\Program Files\Git\bin\bash.exe'
ANDROID = Path(r'D:\dev_tools\android-sdk\platforms\android-34\android.jar')
XPOSED = ROOT / 'hook/tsm-shared-uid-compat/app/libs/xposed-api-82.jar'


class OptimizationTests(unittest.TestCase):
    def test_host_pins_accept_recorded_device_and_reject_other_build(self):
        # Fixed observations from the device before migration; never derive them from check_host.
        mocks = '''getprop() { printf '37\\n'; }
        sha256sum() {
          case "$1" in
            /system/framework/services.jar) digest=6d6dd383fad240f91bde592a8b858c6d5bd8faee55447bf9edca600a283b442b;;
            /system/framework/oplus-services.jar) digest=${TEST_OPLUS_HASH:-8c4cee8a63adaaaf25f656e6732ebb6612d33db48705ed30dc3603df1c9e1ebe};;
            /system_ext/priv-app/SystemUI/SystemUI.apk) digest=a06bf8e0046a5e6a19347e09064e6ce8f79e0e963c78c8ce65f0fbf56d770e62;;
            *) return 1;;
          esac
          printf '%s  %s\\n' "$digest" "$1"
        }
        '''
        with tempfile.TemporaryDirectory(prefix='syhx-host-pin-') as temporary:
            work = Path(temporary)
            good = self.run_common(work, 'check_host', mocks)
            self.assertEqual(good.returncode, 0, 'recorded matching device must be accepted')
            bad = self.run_common(work, 'TEST_OPLUS_HASH=wrong; check_host', mocks)
            self.assertNotEqual(bad.returncode, 0)

    def run_common(self, work, body, extra=''):
        source = (ROOT / 'module/syhx_wallet_restore/common.sh').read_text(encoding='utf-8-sig')
        source = source.replace('STATE=/data/system/syhx_wallet_compat', 'STATE="$TEST_STATE"')
        source = source.replace('config=/data/vendor/secure_element/oplus_smartcard_access_list.conf', 'config="$TEST_CONFIG"')
        source = source.replace('[ -d /data/vendor/secure_element ]', '[ -d "$TEST_PARENT" ]')
        (work / 'common.sh').write_text(source, encoding='utf-8', newline='\n')
        script = '. "$TEST_PARENT/common.sh"\n' + extra + '\n' + body
        env = {**os.environ, 'TEST_STATE': (work / 'state').as_posix(),
               'TEST_CONFIG': (work / 'ese.conf').as_posix(), 'TEST_PARENT': work.as_posix()}
        return subprocess.run([BASH, '-c', script], env=env, capture_output=True,
                              text=True, encoding='utf-8', timeout=20)

    def test_existing_allowlist_is_not_replaced(self):
        with tempfile.TemporaryDirectory(prefix='syhx-no-write-') as temporary:
            work = Path(temporary)
            (work / 'state').mkdir()
            config = work / 'ese.conf'
            config.write_text('[ESE_WHITELIST_APP]\ncom.miui.tsmclient=true\nother.app=true\n', newline='\n')
            stamp = config.stat().st_mtime_ns
            result = self.run_common(work, 'configure_allowlist',
                                     '''stat() { printf '1068:1068:640\\n'; }
                                     chown() { echo chown >> "$TEST_PARENT/writes"; }; restorecon() { echo restorecon >> "$TEST_PARENT/writes"; }''')
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse((work / 'writes').exists(), 'unchanged config must not change owner or context')
            self.assertEqual(config.stat().st_mtime_ns, stamp)

    def settings_fixture(self, work):
        (work / 'state').mkdir()
        (work / 'db').mkdir()
        for key, value in {'nfc_multise_active': 'SIM1', 'nfc_multise_active_by_user': 'SIM1',
                           'power_button_double_press': '0', 'syhx_tsm_power_shortcut': '0'}.items():
            (work / 'db' / key).write_text(value + '\n')
        return '''settings() {
          [ "$2" = global ] || return 1
          case "$1" in
            get) cat "$TEST_PARENT/db/$3";;
            put)
              [ "${FAIL_KEY:-}" != "$3" ] || return 1
              printf '%s\\n' "$3=$4" >> "$TEST_PARENT/writes"
              [ "${SILENT_KEY:-}" != "$3" ] || return 0
              printf '%s\\n' "$4" > "$TEST_PARENT/db/$3";;
            *) return 1;;
          esac
        }
        '''

    def test_repeat_boot_preserves_user_choices(self):
        with tempfile.TemporaryDirectory(prefix='syhx-settings-') as temporary:
            work = Path(temporary)
            mock = self.settings_fixture(work)
            result = self.run_common(work, 'apply_settings', mock)
            self.assertEqual(result.returncode, 0, result.stderr)
            original_backup = (work / 'state/setting-nfc_multise_active').read_text()
            (work / 'db/nfc_multise_active').write_text('SIM1\n')
            (work / 'db/power_button_double_press').write_text('0\n')
            writes = (work / 'writes').read_text()
            result = self.run_common(work, 'apply_settings', mock)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((work / 'db/nfc_multise_active').read_text(), 'SIM1\n')
            self.assertEqual((work / 'db/power_button_double_press').read_text(), '0\n')
            self.assertEqual((work / 'writes').read_text(), writes)
            self.assertEqual((work / 'state/setting-nfc_multise_active').read_text(), original_backup)

    def test_partial_settings_failure_retries_without_rewriting_completed_keys(self):
        with tempfile.TemporaryDirectory(prefix='syhx-retry-') as temporary:
            work = Path(temporary)
            mock = self.settings_fixture(work)
            first = self.run_common(work, 'FAIL_KEY=power_button_double_press; apply_settings', mock)
            self.assertNotEqual(first.returncode, 0)
            self.assertFalse((work / 'state/settings-initialized').exists())
            retry = self.run_common(work, 'apply_settings', mock)
            self.assertEqual(retry.returncode, 0, retry.stderr)
            writes = (work / 'writes').read_text().splitlines()
            self.assertEqual(len(writes), 4, writes)
            self.assertTrue((work / 'state/settings-initialized').exists())
            self.assertEqual((work / 'state/setting-nfc_multise_active').read_text(), 'SIM1\n')

    def test_settings_write_readback_failure_does_not_mark_complete(self):
        with tempfile.TemporaryDirectory(prefix='syhx-readback-') as temporary:
            work = Path(temporary)
            mock = self.settings_fixture(work)
            result = self.run_common(work, 'SILENT_KEY=nfc_multise_active; apply_settings', mock)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((work / 'state/settings-initialized').exists())
            retry = self.run_common(work, 'apply_settings', mock)
            self.assertEqual(retry.returncode, 0, retry.stderr)

    def test_invalid_completion_marker_does_not_reset_settings(self):
        with tempfile.TemporaryDirectory(prefix='syhx-marker-') as temporary:
            work = Path(temporary)
            mock = self.settings_fixture(work)
            (work / 'state/settings-initialized').write_text('invalid\n')
            result = self.run_common(work, 'apply_settings', mock)
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse((work / 'writes').exists())

    def test_real_tsm_entry_continues_after_each_adapter_failure(self):
        # Compile the actual entry point. Stub platform/Hook boundaries, not the initialization flow.
        stubs = {
            'de/robv/android/xposed/XposedBridge.java': '''package de.robv.android.xposed;
                public final class XposedBridge { public static void log(String s) {} }''',
            'de/robv/android/xposed/XposedHelpers.java': '''package de.robv.android.xposed;
                public final class XposedHelpers {
                  public static Object callMethod(Object o,String s,Object... a){return null;}
                  public static Class<?> findClass(String s,ClassLoader l){return Object.class;}
                  public static Object newInstance(Class<?> c,Object... a){return null;}
                  public static void findAndHookMethod(String c,ClassLoader l,String m,Object... a){
                    if(c.equals("com.miui.tsmclient.util.p3")) cn.syhx.tsmcompat.Harness.attempt("consent");
                  }
                }''',
            'de/robv/android/xposed/XC_MethodHook.java': '''package de.robv.android.xposed;
                public class XC_MethodHook {
                  public static class MethodHookParam { public Object[] args; }
                  protected void beforeHookedMethod(MethodHookParam p) throws Throwable {}
                }''',
            'de/robv/android/xposed/callbacks/XC_LoadPackage.java': '''package de.robv.android.xposed.callbacks;
                public class XC_LoadPackage { public static class LoadPackageParam {
                  public String packageName,processName; public ClassLoader classLoader;
                }}''',
            'cn/syhx/tsmcompat/DeviceIdentityCompat.java': '''package cn.syhx.tsmcompat;
                class DeviceIdentityCompat {static void install(ClassLoader l){Harness.attempt("identity");}}''',
            'cn/syhx/tsmcompat/NfcRouteCompat.java': '''package cn.syhx.tsmcompat;
                class NfcRouteCompat {static void install(ClassLoader l){Harness.attempt("route");}}''',
            'cn/syhx/tsmcompat/PowerShortcutCompat.java': '''package cn.syhx.tsmcompat;
                class PowerShortcutCompat {static void install(ClassLoader l){}}''',
            'cn/syhx/tsmcompat/PinnedApk.java': '''package cn.syhx.tsmcompat;
                class PinnedApk {static boolean matches(java.io.File f){return false;}}''',
            'cn/syhx/tsmcompat/Harness.java': '''package cn.syhx.tsmcompat;
                import de.robv.android.xposed.callbacks.XC_LoadPackage;
                public class Harness {
                  static String fail; static String calls="";
                  public static void attempt(String name){calls+=name+",";if(name.equals(fail))throw new LinkageError("fixture");}
                  public static void main(String[] args){
                    fail=args[0]; XC_LoadPackage.LoadPackageParam p=new XC_LoadPackage.LoadPackageParam();
                    p.packageName="com.miui.tsmclient"; p.classLoader=Harness.class.getClassLoader();
                    new IsolationEntry().handleLoadPackage(p);
                    if(!calls.equals("identity,route,consent,"))throw new AssertionError(calls);
                    System.out.println("PASS "+fail+" "+calls);
                  }
                }''',
        }
        with tempfile.TemporaryDirectory(prefix='syhx-hook-init-') as temporary:
            work = Path(temporary)
            files = []
            for relative, source in stubs.items():
                path = work / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('// Author: 烁云辉霞. Test fixture.\n' + source, encoding='utf-8')
                files.append(str(path))
            actual = ROOT / 'hook/tsm-isolated-install/src/cn/syhx/tsmcompat/IsolationEntry.java'
            cp = os.pathsep.join([str(ANDROID), str(XPOSED)])
            result = subprocess.run(['javac', '-encoding', 'UTF-8', '--release', '8', '-cp', cp,
                                     '-d', str(work), str(actual), *files], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            for failure in ('none', 'identity', 'route', 'consent'):
                result = subprocess.run(['java', '-cp', str(work) + os.pathsep + cp,
                                         'cn.syhx.tsmcompat.Harness', failure], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == '__main__':
    unittest.main(verbosity=2)
