package com.ot.pubsub;

/** Author: 烁云辉霞. Minimal offline compatibility object for Xiaomi Account. */
public final class Configuration {
    private Configuration() {}

    public static final class Builder {
        public Builder() {}
        public Builder setAppId(String value) { return this; }
        public Builder setChannel(String value) { return this; }
        public Builder setInternational(boolean value) { return this; }
        public Builder setPrivateKeyId(String value) { return this; }
        public Builder setProjectId(String value) { return this; }
        public Configuration build() { return new Configuration(); }
    }
}
