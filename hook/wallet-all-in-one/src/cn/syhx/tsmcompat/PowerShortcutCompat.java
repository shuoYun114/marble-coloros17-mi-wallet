package cn.syhx.tsmcompat;

import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.provider.Settings;
import android.os.Handler;
import android.os.PowerManager;
import java.io.File;
import java.lang.reflect.Method;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedBridge;
import de.robv.android.xposed.XposedHelpers;

/** Author: 烁云辉霞. Maps the native power shortcut target; retains native key and lock handling. */
final class PowerShortcutCompat {
    private static final String PACKAGE = "com.miui.tsmclient";
    private static final String ENABLED = "syhx_tsm_power_shortcut";
    private static final ThreadLocal<Boolean> doublePress = new ThreadLocal<>();
    private static String verifiedPath;
    private static long verifiedModified;
    private static long verifiedLength;
    private static boolean verified;

    static void install(ClassLoader loader) {
        try {
            installOplusDispatch(loader);
            Class<?> policyClass = XposedHelpers.findClass("com.android.server.policy.PhoneWindowManager", loader);
            final Class<?> userClass = XposedHelpers.findClass("android.os.UserHandle", null);
            final Method startActivity = policyClass.getDeclaredMethod("startActivityAsUser", Intent.class, userClass);
            startActivity.setAccessible(true);
            XposedHelpers.findAndHookMethod("com.android.server.policy.PhoneWindowManager", loader,
                    "powerPress", long.class, int.class, int.class, new XC_MethodHook() {
                        @Override protected void beforeHookedMethod(MethodHookParam call) {
                            doublePress.set(((Integer) call.args[1]) == 2);
                        }
                        @Override protected void afterHookedMethod(MethodHookParam call) {
                            doublePress.remove();
                        }
                    });
            XposedHelpers.findAndHookMethod("com.android.server.policy.PhoneWindowManager", loader,
                    "launchTargetActivityOnMultiPressPower", new XC_MethodHook() {
                        @Override protected void beforeHookedMethod(MethodHookParam call) {
                            try {
                                if (!Boolean.TRUE.equals(doublePress.get())) return;
                                Context context = (Context) XposedHelpers.getObjectField(call.thisObject, "mContext");
                                if (!enabledAndPinned(context)) return;
                                Object previous = XposedHelpers.getObjectField(call.thisObject, "mPowerDoublePressTargetActivity");
                                call.setObjectExtra("syhx.previousTarget", previous);
                                XposedHelpers.setObjectField(call.thisObject, "mPowerDoublePressTargetActivity",
                                        new ComponentName(PACKAGE, PACKAGE + ".ui.quick.DoubleClickActivity"));
                                call.setObjectExtra("syhx.targetMapped", Boolean.TRUE);
                                // The host KeyguardService ignores dismissKeyguardToLaunch entirely.
                                // Launch the pinned activity through the same native start method;
                                // its original manifest controls visibility above the still-locked keyguard.
                                Object keyguard = XposedHelpers.getObjectField(call.thisObject, "mKeyguardDelegate");
                                if (Boolean.TRUE.equals(XposedHelpers.callMethod(keyguard, "isShowing"))) {
                                    Intent intent = new Intent().setComponent(new ComponentName(PACKAGE,
                                            PACKAGE + ".ui.quick.DoubleClickActivity"))
                                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED);
                                    if (intent.resolveActivity(context.getPackageManager()) != null) {
                                        Object user = XposedHelpers.getStaticObjectField(userClass, "CURRENT_OR_SELF");
                                        // The runtime object is SubPhoneWindowManager; the method is private
                                        // on its parent, so generic inherited-method lookup cannot find it.
                                        startActivity.invoke(call.thisObject, intent, user);
                                        call.setResult(null);
                                        XposedBridge.log("[SYHX-PowerShortcut] Locked activity launch requested");
                                    }
                                }
                            } catch (Throwable failure) {
                                XposedBridge.log("[SYHX-PowerShortcut] Target unavailable: " + failure.getClass().getName());
                            }
                        }

                        @Override protected void afterHookedMethod(MethodHookParam call) {
                            if (Boolean.TRUE.equals(call.getObjectExtra("syhx.targetMapped"))) {
                                XposedHelpers.setObjectField(call.thisObject, "mPowerDoublePressTargetActivity",
                                        call.getObjectExtra("syhx.previousTarget"));
                            }
                        }
                    });
            XposedBridge.log("[SYHX-PowerShortcut] Native target adapter installed; setting controls activation");
        } catch (Throwable failure) {
            XposedBridge.log("[SYHX-PowerShortcut] Adapter unavailable: " + failure.getClass().getName());
        }
    }

    private static boolean enabledAndPinned(Context context) throws Exception {
        if (Settings.Global.getInt(context.getContentResolver(), ENABLED, 0) != 1) return false;
        File source = new File(context.getPackageManager().getApplicationInfo(PACKAGE, 0).sourceDir);
        if (!source.getPath().equals(verifiedPath) || source.lastModified() != verifiedModified
                || source.length() != verifiedLength) {
            verified = PinnedApk.matches(source);
            verifiedPath = source.getPath();
            verifiedModified = source.lastModified();
            verifiedLength = source.length();
        }
        return verified;
    }

    private static void installOplusDispatch(ClassLoader loader) {
        try {
            XposedHelpers.findAndHookMethod("com.android.server.policy.PhoneWindowManagerExtImpl", loader,
                    "oplusPowerPress", long.class, boolean.class, int.class, int.class,
                    new XC_MethodHook() {
                        @Override protected void beforeHookedMethod(MethodHookParam call) {
                            if (((Integer) call.args[2]) != 2) return;
                            try {
                                final Object extension = call.thisObject;
                                if (XposedHelpers.getBooleanField(extension, "mPowerKeyForbidden")) return;
                                final Object base = XposedHelpers.getObjectField(extension, "mBase");
                                final Context context = (Context) XposedHelpers.getObjectField(base, "mContext");
                                if (!enabledAndPinned(context)) return;
                                final Object wrapper = XposedHelpers.callMethod(base, "getWrapper");
                                final Handler handler = (Handler) XposedHelpers.getObjectField(base, "mHandler");
                                final long time = (Long) call.args[0];
                                final boolean beganFromNonInteractive = (Boolean) call.args[1];
                                final int display = (Integer) call.args[3];
                                XposedHelpers.setIntField(extension, "mPowerKeyPressCounter", 2);
                                PowerManager power = context.getSystemService(PowerManager.class);
                                if (power != null && !power.isInteractive()) {
                                    XposedHelpers.callMethod(wrapper, "wakeUpFromPowerKey", time);
                                }
                                handler.post(new Runnable() {
                                    private int attempts;
                                    @Override public void run() {
                                        try {
                                            if (XposedHelpers.getBooleanField(extension, "mPowerKeyForbidden")
                                                    || !enabledAndPinned(context)) return;
                                            Object policy = XposedHelpers.getObjectField(base, "mDefaultDisplayPolicy");
                                            if (!Boolean.TRUE.equals(XposedHelpers.callMethod(policy, "isScreenOnFully"))
                                                    && attempts++ < 8) {
                                                handler.postDelayed(this, 75);
                                                return;
                                            }
                                            XposedHelpers.callMethod(wrapper, "powerPress", time,
                                                    beganFromNonInteractive, 2, display);
                                            XposedBridge.log("[SYHX-PowerShortcut] Native double press dispatched");
                                        } catch (Throwable failure) {
                                            XposedBridge.log("[SYHX-PowerShortcut] Dispatch unavailable: "
                                                    + failure.getClass().getName());
                                        }
                                    }
                                });
                                call.setResult(null);
                            } catch (Throwable failure) {
                                XposedBridge.log("[SYHX-PowerShortcut] Oplus adapter unavailable: "
                                        + failure.getClass().getName());
                            }
                        }
                    });
            XposedBridge.log("[SYHX-PowerShortcut] Oplus count-preserving adapter installed");
        } catch (Throwable unavailableOnHost) {
            XposedBridge.log("[SYHX-PowerShortcut] Oplus hook unavailable: " + unavailableOnHost.getClass().getName());
        }
    }
}
