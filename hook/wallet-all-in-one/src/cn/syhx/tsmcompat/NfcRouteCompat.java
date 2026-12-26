package cn.syhx.tsmcompat;

import android.app.AndroidAppHelper;
import android.app.Application;
import android.provider.Settings;
import de.robv.android.xposed.XC_MethodReplacement;
import de.robv.android.xposed.XposedHelpers;

/** Author: 烁云辉霞. Reads the same route selection used by ColorOS SecureElementSelector. */
final class NfcRouteCompat {
    static void install(ClassLoader loader) {
        XposedHelpers.findAndHookMethod("i7.d", loader, "l", new XC_MethodReplacement() {
            @Override
            protected Object replaceHookedMethod(MethodHookParam call) {
                Application app = AndroidAppHelper.currentApplication();
                if (app == null) return -1;
                String active = Settings.Global.getString(app.getContentResolver(), "nfc_multise_active");
                // MIUI's ESE enum is 1. Other/unavailable routes remain a failed ESE check.
                return "Embedded SE".equals(active) ? 1 : -1;
            }
        });
    }
}
