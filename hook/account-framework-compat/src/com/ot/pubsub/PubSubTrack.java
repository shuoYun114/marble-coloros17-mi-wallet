package com.ot.pubsub;

import android.content.Context;
import java.util.Map;

/** Author: 烁云辉霞. Offline no-op telemetry surface for Xiaomi Account startup. */
public final class PubSubTrack {
    private PubSubTrack() {}

    public static PubSubTrack createInstance(Context context, Configuration configuration) {
        return new PubSubTrack();
    }

    public static void setAccessNetworkEnable(Context context, boolean enabled) {}

    public void setCommonProperty(Map properties) {}

    public void track(String category, String event, Map properties) {}
}
