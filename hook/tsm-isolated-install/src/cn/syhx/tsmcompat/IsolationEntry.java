package cn.syhx.tsmcompat;

import android.os.Build;
import android.app.AndroidAppHelper;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import java.io.File;
import de.robv.android.xposed.IXposedHookLoadPackage;
import de.robv.android.xposed.IXposedHookZygoteInit;
import de.robv.android.xposed.XC_MethodHook;
import de.robv.android.xposed.XposedBridge;
import de.robv.android.xposed.XposedHelpers;
import de.robv.android.xposed.callbacks.XC_LoadPackage;

/** Author: 烁云辉霞. Keeps the original TSM APK in its own application UID. */
public final class IsolationEntry implements IXposedHookLoadPackage, IXposedHookZygoteInit {
    private static final String PACKAGE = "com.miui.tsmclient";
    private static String modulePath;

    @Override
    public void initZygote(StartupParam param) {
        modulePath = param.modulePath;
    }

    @Override
    public void handleLoadPackage(XC_LoadPackage.LoadPackageParam param) {
        if (PACKAGE.equals(param.packageName)) {
            try {
                if (modulePath != null) XposedHelpers.callMethod(param.classLoader, "addDexPath", modulePath);
            } catch (Throwable failure) {
                XposedBridge.log("[SYHX-TsmIsolation] Classpath adapter unavailable: " + failure.getClass().getName());
            }
            try {
                DeviceIdentityCompat.install(param.classLoader);
            } catch (Throwable failure) {
                XposedBridge.log("[SYHX-TsmIsolation] Identity adapter unavailable: " + failure.getClass().getName());
            }
            try {
                NfcRouteCompat.install(param.classLoader);
            } catch (Throwable failure) {
                XposedBridge.log("[SYHX-TsmIsolation] Route adapter unavailable: " + failure.getClass().getName());
            }
            try {
                XposedHelpers.findAndHookMethod("com.miui.tsmclient.util.p3", param.classLoader,
                        "b", Intent.class, int.class, new XC_MethodHook() {
                            @Override
                            protected void beforeHookedMethod(MethodHookParam call) {
                                Intent intent = (Intent) call.args[0];
                                if (intent == null) return;
                                String action = intent.getAction();
                                if (!"miui.intent.action.CTA_DECLARE".equals(action)
                                        && !"miui.intent.action.SYSTEM_PERMISSION_DECLARE_NEW".equals(action)) return;
                                Context context = AndroidAppHelper.currentApplication();
                                if (context != null && intent.resolveActivity(context.getPackageManager()) == null) {
                                    intent.setPackage(null);
                                    intent.setComponent(new ComponentName("cn.syhx.tsmcompat",
                                            "cn.syhx.tsmcompat.ConsentActivity"));
                                }
                            }
                        });
            } catch (Throwable failure) {
                XposedBridge.log("[SYHX-TsmIsolation] Consent adapter unavailable: " + failure.getClass().getName());
            }
            return;
        }
        if (!"android".equals(param.packageName) || !"android".equals(param.processName)
                || Build.VERSION.SDK_INT != 37) return;
        try {
            PowerShortcutCompat.install(param.classLoader);
        } catch (Throwable failure) {
            XposedBridge.log("[SYHX-TsmIsolation] Power adapter unavailable: " + failure.getClass().getName());
        }
        try {
            XposedHelpers.findAndHookMethod("com.android.server.pm.InstallPackageHelper", param.classLoader,
                    "prepareInitialScanRequest",
                    "com.android.internal.pm.parsing.pkg.ParsedPackage", int.class, int.class,
                    "android.os.UserHandle", String.class, "com.android.server.pm.InstallSource",
                    new XC_MethodHook() {
                        @Override
                        protected void beforeHookedMethod(MethodHookParam call) {
                            Object parsed = call.args[0];
                            try {
                                if (!PACKAGE.equals(XposedHelpers.callMethod(parsed, "getPackageName"))) return;
                                Object sharedUid = XposedHelpers.callMethod(parsed, "getSharedUserId");
                                if (sharedUid != null && !"android.uid.nfc".equals(sharedUid)) return;
                                String path = (String) XposedHelpers.callMethod(parsed, "getBaseApkPath");
                                if (!PinnedApk.matches(new File(path))) {
                                    XposedBridge.log("[SYHX-TsmIsolation] APK digest differs; normal package policy retained");
                                    return;
                                }
                                XposedHelpers.callMethod(parsed, "setSharedUserId",
                                        new Class<?>[] {String.class}, new Object[] {null});
                                java.util.Set<?> requested = (java.util.Set<?>) XposedHelpers.callMethod(parsed, "getRequestedPermissions");
                                if (requested.contains("com.miui.permission.ACCESS_ESE")
                                        && !requested.contains("com.oplus.permission.ACCESS_ESE")) {
                                    Object permission = XposedHelpers.newInstance(XposedHelpers.findClass(
                                            "com.android.internal.pm.pkg.component.ParsedUsesPermissionImpl", param.classLoader),
                                            "com.oplus.permission.ACCESS_ESE", 0, 0,
                                            java.util.Collections.emptySet(), java.util.Collections.emptySet());
                                    XposedHelpers.callMethod(parsed, "addUsesPermission", permission);
                                }
                                XposedBridge.log("[SYHX-TsmIsolation] Pinned original TSM will use a separate application UID");
                            } catch (Throwable failure) {
                                XposedBridge.log("[SYHX-TsmIsolation] Isolation unavailable: " + failure.getClass().getName());
                            }
                        }
                    });
            XposedBridge.log("[SYHX-TsmIsolation] API 37 package scan hook installed");
        } catch (Throwable failure) {
            XposedBridge.log("[SYHX-TsmIsolation] Hook unavailable: " + failure.getClass().getName());
        }
    }

}
