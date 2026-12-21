package com.signalbot.app;

import android.app.Notification;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

import java.lang.reflect.Constructor;
import java.lang.reflect.Method;

/**
 * Favori coinleri arka planda izler.
 *
 * Tam analiz motoru arayüzde çalışır; burada yalnızca "bakmaya
 * değer bir hareket var mı" sorusu yanıtlanır. Varsa bildirim
 * gönderilir, kullanıcı uygulamayı açtığında derin analiz orada
 * yapılır.
 */
public final class WatchScanner {

    private static final String CHANNEL_ID = "signalbot-alerts";
    private static final String CHANNEL_NAME = "Sinyal uyarıları";

    private static final String KEY_SNAPSHOT = "snapshot";
    private static final String KEY_LAST_NOTIFY = "notified_at_";

    // Gönderilen bildirimlerin kaydı: uygulama açılınca listeye
    // geçsin diye burada bekler.
    private static final int MAX_LOG = 60;
    private static final long LOG_RETENTION_MS = 24 * 60 * 60 * 1000L;
    private static final String KEY_SNAPSHOT_AT = "snapshot_at";


    private static final double MOVE_THRESHOLD = 3.0;
    private static final long MAX_SNAPSHOT_AGE_MS = 6 * 60 * 60 * 1000L;

    private static final int MAX_NOTIFIED = 200;

    private static final int RESOURCE_ICON = 0x7f010000;

    private WatchScanner() {
    }

    // ----------------------------------------------------------
    // Bildirim kısıtları
    // ----------------------------------------------------------

    /* Arayüzdeki ayar buraya yazılır; uygulama kapalıyken bildiren
       burasıdır. Kısıt burada uygulanmazsa sessiz saatler yalnızca
       uygulama açıkken çalışır, yani hiç işe yaramaz. */
    private static JSONObject notifyRules(SharedPreferences prefs) {
        String raw = prefs.getString(MainActivity.KEY_NOTIFY_RULES, "");

        if (raw == null || raw.isEmpty()) {
            return new JSONObject();
        }

        try {
            return new JSONObject(raw);
        } catch (Exception error) {
            return new JSONObject();
        }
    }

    private static int minuteOfDay() {
        java.util.Calendar now = java.util.Calendar.getInstance();

        return now.get(java.util.Calendar.HOUR_OF_DAY) * 60
            + now.get(java.util.Calendar.MINUTE);
    }

    /** Coin başına en son bildirim anı. */
    private static long lastNotified(
        SharedPreferences prefs,
        String symbol
    ) {
        return prefs.getLong(KEY_LAST_NOTIFY + symbol, 0L);
    }

    private static void markNotified(
        SharedPreferences prefs,
        String symbol,
        long nowMs
    ) {
        prefs.edit().putLong(KEY_LAST_NOTIFY + symbol, nowMs).apply();
    }

    /* Gönderilen her bildirim deftere yazılır.

       Uygulama kapalıyken bildiren burasıdır ve arayüzün uyarı
       listesi bellekte tutulur: telefona düşen bildirim listede
       hiç görünmüyordu. Kullanıcının gördüğü fark buydu —
       bildirim geliyor ama uygulamada izi yok.

       Kayıt SharedPreferences'ta bekler; arayüz açılınca okur ve
       kendi listesine katar. Yaşı dolan düşer, sayı sınırlıdır. */
    private static void logNotification(
        SharedPreferences prefs,
        String type,
        String symbol,
        String asset,
        String title,
        String text,
        long nowMs
    ) {
        JSONArray log;

        try {
            log = new JSONArray(
                prefs.getString(MainActivity.KEY_ALERT_LOG, "[]")
            );
        } catch (Exception error) {
            log = new JSONArray();
        }

        JSONArray fresh = new JSONArray();

        for (int index = 0; index < log.length(); index += 1) {
            JSONObject item = log.optJSONObject(index);

            if (item == null) {
                continue;
            }

            if (nowMs - item.optLong("created_at", 0) < LOG_RETENTION_MS) {
                fresh.put(item);
            }
        }

        try {
            JSONObject item = new JSONObject();

            item.put("id", symbol + ":" + type + ":" + nowMs);
            item.put("type", type);
            item.put("symbol", symbol);
            item.put("base_asset", asset);
            item.put("title", title);
            item.put("message", text);
            item.put("created_at", nowMs);
            item.put("source", "native");

            fresh.put(item);
        } catch (Exception error) {
            return;
        }

        // Sayı sınırı: en yenileri kalır.
        JSONArray kirpik = new JSONArray();
        int start = Math.max(0, fresh.length() - MAX_LOG);

        for (int index = start; index < fresh.length(); index += 1) {
            kirpik.put(fresh.opt(index));
        }

        prefs.edit()
            .putString(MainActivity.KEY_ALERT_LOG, kirpik.toString())
            .apply();
    }

    private static boolean allowed(
        SharedPreferences prefs,
        JSONObject rules,
        String type,
        String symbol,
        boolean isFavorite,
        long nowMs
    ) {
        String verdict = NotifyPolicy.decide(
            type,
            rules.optBoolean("quiet_enabled", false),
            rules.optInt("quiet_start", 30),
            rules.optInt("quiet_end", 8 * 60),
            rules.optBoolean("cooldown_enabled", true),
            rules.optInt("cooldown_minutes", 30),
            rules.optBoolean("favorites_only", false),
            minuteOfDay(),
            lastNotified(prefs, symbol),
            nowMs,
            isFavorite
        );

        return NotifyPolicy.ALLOWED.equals(verdict);
    }

    public static void run(Context context) throws Exception {
        SharedPreferences preferences = context.getSharedPreferences(
            MainActivity.PREFS,
            Context.MODE_PRIVATE
        );

        if (!preferences.getBoolean("scan", true)) {
            return;
        }

        // İzlenecek pariteler: favoriler **ve** açık sinyali olan
        // coinler. Eskiden yalnızca favoriler taranıyordu; bir
        // coini analiz edip sinyal üretildiğinde, coin favori
        // değilse hedefine ulaştığında bildirim gelmiyordu.
        java.util.LinkedHashSet<String> symbols =
            new java.util.LinkedHashSet<String>();

        String watchlist = preferences.getString(
            MainActivity.KEY_WATCHLIST,
            ""
        );

        if (watchlist != null) {
            for (String item : watchlist.split(",")) {
                String symbol = item.trim().toUpperCase();

                if (!symbol.isEmpty()) {
                    symbols.add(symbol);
                }
            }
        }

        // İzleme listesi favorilerdir; seviyeler oraya ek olarak
        // gelir. "Yalnızca favoriler" kısıtı bu ayrımı kullanır.
        java.util.HashSet<String> favorites =
            new java.util.HashSet<String>(symbols);

        JSONObject rules = notifyRules(preferences);

        JSONArray levels = readLevels(preferences);

        for (int index = 0; index < levels.length(); index += 1) {
            JSONObject level = levels.optJSONObject(index);

            if (level == null) {
                continue;
            }

            String symbol = level.optString("symbol", "").toUpperCase();

            if (!symbol.isEmpty()) {
                symbols.add(symbol);
            }
        }

        if (symbols.isEmpty()) {
            return;
        }

        JSONArray rows = fetchTickers(
            symbols.toArray(new String[0])
        );

        if (rows == null) {
            return;
        }

        JSONObject previous = readSnapshot(preferences);
        JSONObject current = new JSONObject();

        long previousAt = preferences.getLong(KEY_SNAPSHOT_AT, 0);
        long now = System.currentTimeMillis();

        boolean comparable =
            previousAt > 0 && now - previousAt <= MAX_SNAPSHOT_AGE_MS;

        for (int index = 0; index < rows.length(); index += 1) {
            JSONObject row = rows.getJSONObject(index);

            String symbol = row.optString("symbol", "");
            double price = row.optDouble("lastPrice", 0);
            double change = row.optDouble("priceChangePercent", 0);

            if (symbol.isEmpty() || price <= 0) {
                continue;
            }

            current.put(symbol, price);

            if (!comparable || !previous.has(symbol)) {
                continue;
            }

            double before = previous.optDouble(symbol, 0);

            if (before <= 0) {
                continue;
            }

            double move = ((price - before) / before) * 100;

            if (Math.abs(move) < MOVE_THRESHOLD) {
                continue;
            }

            String asset = symbol.replace("USDT", "");

            String title = move > 0
                ? asset + " hızlı yükseliş"
                : asset + " sert düşüş";

            String text = String.format(
                "Son taramadan bu yana %%%.2f — fiyat %s "
                    + "(24s %%%.2f)",
                move,
                trim(price),
                change
            );

            if (
                !allowed(
                    preferences,
                    rules,
                    move > 0 ? "pump" : "dump",
                    symbol,
                    favorites.contains(symbol),
                    now
                )
            ) {
                continue;
            }

            showNotification(
                context,
                symbol.hashCode(),
                title,
                text
            );

            markNotified(preferences, symbol, now);

            logNotification(
                preferences,
                move > 0 ? "pump" : "dump",
                symbol,
                asset,
                title,
                text,
                now
            );
        }

        checkSignalLevels(
            context,
            preferences,
            current,
            now,
            rules,
            favorites
        );

        preferences
            .edit()
            .putString(KEY_SNAPSHOT, current.toString())
            .putLong(KEY_SNAPSHOT_AT, now)
            .commit();
    }

    // ----------------------------------------------------------
    // Sinyal seviyeleri
    // ----------------------------------------------------------

    /**
     * Açık sinyallerin hedefine ya da geçersizleme seviyesine
     * değilip değilmediğine bakar.
     *
     * Ek ağ isteği yapılmaz: taramanın zaten çektiği fiyatlar
     * kullanılır. Karar veren kural iki motordakiyle aynıdır:
     * geçersizleme önce bakılır, süresi dolmuş kayıt sessizdir.
     */
    private static void checkSignalLevels(
        Context context,
        SharedPreferences preferences,
        JSONObject prices,
        long now,
        JSONObject rules,
        java.util.Set<String> favorites
    ) {
        JSONArray levels = readLevels(preferences);

        if (levels.length() == 0) {
            return;
        }

        String notifiedRaw = preferences.getString(
            MainActivity.KEY_NOTIFIED,
            ""
        );
        StringBuilder notified = new StringBuilder(
            notifiedRaw == null ? "" : notifiedRaw
        );

        boolean changed = false;

        for (int index = 0; index < levels.length(); index += 1) {
            JSONObject level = levels.optJSONObject(index);

            if (level == null) {
                continue;
            }

            String id = level.optString("id", "");
            String symbol = level.optString("symbol", "");

            if (id.isEmpty() || symbol.isEmpty()) {
                continue;
            }

            if (isNotified(notified.toString(), id)) {
                continue;
            }

            long deadline = level.optLong("deadline", 0);
            double price = prices.optDouble(symbol, 0);

            double target = level.optDouble("target", 0);
            double invalidation = level.optDouble("invalidation", 0);

            boolean up = "up".equals(level.optString("direction", ""));

            String verdict = SignalLevels.verdict(
                up,
                price,
                target,
                invalidation,
                now,
                deadline
            );

            if (SignalLevels.NONE.equals(verdict)) {
                continue;
            }

            String asset = level.optString("base_asset", "");

            if (asset.isEmpty()) {
                asset = symbol.replace("USDT", "");
            }

            String horizon = level.optString("horizon_title", "");

            String title;
            String text;

            if (SignalLevels.INVALIDATION.equals(verdict)) {
                title = asset + " senaryo bozuldu";
                text = horizon
                    + " sinyalinin geçersizleme seviyesi "
                    + trim(invalidation)
                    + " kırıldı; fiyat "
                    + trim(price)
                    + ".";
            } else {
                title = asset + " hedefe ulaştı";
                text = horizon
                    + " sinyalinin hedefi "
                    + trim(target)
                    + " görüldü; fiyat "
                    + trim(price)
                    + ".";
            }

            /* Geçersizleme bildirimi kısıtları deler.

               Senaryonun bozulduğunu sabaha bırakmak, susmanın
               pahalıya patladığı tek durum. Hedef bildirimi
               bekleyebilir, bu bekleyemez. */
            String kind = SignalLevels.INVALIDATION.equals(verdict)
                ? "invalidation"
                : "target";

            if (
                !allowed(
                    preferences,
                    rules,
                    kind,
                    symbol,
                    favorites.contains(symbol),
                    now
                )
            ) {
                continue;
            }

            showNotification(context, id.hashCode(), title, text);

            markNotified(preferences, symbol, now);

            logNotification(
                preferences,
                kind,
                symbol,
                asset,
                title,
                text,
                now
            );

            if (notified.length() > 0) {
                notified.append("\n");
            }

            notified.append(id);
            changed = true;
        }

        if (changed) {
            preferences
                .edit()
                .putString(
                    MainActivity.KEY_NOTIFIED,
                    trimNotified(notified.toString())
                )
                .commit();
        }
    }

    /** Arayüzün aynaladığı açık sinyal seviyeleri. */
    private static JSONArray readLevels(SharedPreferences preferences) {
        try {
            String raw = preferences.getString(
                MainActivity.KEY_LEVELS,
                "[]"
            );

            return new JSONArray(raw == null ? "[]" : raw);
        } catch (Exception error) {
            return new JSONArray();
        }
    }

    private static boolean isNotified(String notified, String id) {
        if (notified.isEmpty()) {
            return false;
        }

        for (String line : notified.split("\n")) {
            if (line.equals(id)) {
                return true;
            }
        }

        return false;
    }

    /** Liste sınırsız büyümesin: yalnızca son kayıtlar tutulur. */
    private static String trimNotified(String notified) {
        String[] lines = notified.split("\n");

        if (lines.length <= MAX_NOTIFIED) {
            return notified;
        }

        StringBuilder kept = new StringBuilder();

        for (int index = lines.length - MAX_NOTIFIED;
             index < lines.length;
             index += 1) {

            if (kept.length() > 0) {
                kept.append("\n");
            }

            kept.append(lines[index]);
        }

        return kept.toString();
    }

    // ----------------------------------------------------------

    private static JSONArray fetchTickers(String[] symbols)
        throws Exception {

        StringBuilder list = new StringBuilder("[");

        for (int index = 0; index < symbols.length; index += 1) {
            String symbol = symbols[index].trim().toUpperCase();

            if (symbol.isEmpty()) {
                continue;
            }

            if (list.length() > 1) {
                list.append(",");
            }

            list.append("\"").append(symbol).append("\"");
        }

        list.append("]");

        if (list.length() <= 2) {
            return null;
        }

        String url = "https://api.binance.com/api/v3/ticker/24hr?symbols="
            + java.net.URLEncoder.encode(list.toString(), "UTF-8");

        Relay.Payload payload = Relay.fetch(url);

        if (payload.status != 200) {
            return null;
        }

        String body = new String(payload.body, "UTF-8").trim();

        if (!body.startsWith("[")) {
            return null;
        }

        return new JSONArray(body);
    }

    private static JSONObject readSnapshot(SharedPreferences preferences) {
        try {
            String raw = preferences.getString(KEY_SNAPSHOT, "{}");
            return new JSONObject(raw == null ? "{}" : raw);
        } catch (Exception error) {
            return new JSONObject();
        }
    }

    /* Uyarı metnindeki fiyat: altı anlamlı basamak.

       Motorlarla aynı biçim (signals/journal.py signal_price,
       web/engine/format.js signalPrice). Sabit basamak sayısı
       kuruşluk coin ile üç haneli coine birden yetmiyordu:
       0,0000112 "0,000011" olup son anlamlı basamağı yitiriyor,
       62893,4 gereksiz ondalık taşıyordu.

       Nokta ayracı zorunlu: cihazın yerel ayarı virgül kullanırsa
       aynı metin iki telefonda farklı görünürdü. */
    static String trim(double value) {
        if (Double.isNaN(value) || Double.isInfinite(value)) {
            return String.valueOf(value);
        }

        if (value == 0) {
            return "0";
        }

        int digits = Math.max(
            0,
            6 - (int) Math.floor(Math.log10(Math.abs(value))) - 1
        );

        String text = String.format(
            java.util.Locale.US,
            "%." + Math.min(20, digits) + "f",
            value
        );

        if (text.indexOf('.') != -1) {
            text = text.replaceAll("0+$", "").replaceAll("\\.$", "");
        }

        return text;
    }

    // ----------------------------------------------------------
    // Bildirim
    // ----------------------------------------------------------

    static void showNotification(
        Context context,
        int id,
        String title,
        String text
    ) {
        NotificationManager manager = (NotificationManager)
            context.getSystemService(Context.NOTIFICATION_SERVICE);

        if (manager == null) {
            return;
        }

        ensureChannel(manager);

        Intent open = new Intent(context, MainActivity.class);
        open.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK);

        PendingIntent pending = PendingIntent.getActivity(
            context,
            id,
            open,
            PendingIntent.FLAG_UPDATE_CURRENT | 0x04000000
        );

        Notification.Builder builder = new Notification.Builder(context);

        builder.setContentTitle(title);
        builder.setContentText(text);
        builder.setSmallIcon(RESOURCE_ICON);
        builder.setAutoCancel(true);
        builder.setContentIntent(pending);

        // Android 8 ve sonrasında bildirim bir kanala bağlı olmalı.
        // Sabitler eski derleme başlığında olmadığı için yansıma
        // ile çağrılıyor.
        callIfPresent(builder, "setChannelId", CHANNEL_ID);

        Notification notification;

        try {
            Method build = Notification.Builder.class.getMethod("build");
            notification = (Notification) build.invoke(builder);
        } catch (Exception error) {
            notification = builder.getNotification();
        }

        manager.notify(id, notification);
    }

    private static void ensureChannel(NotificationManager manager) {
        if (Build.VERSION.SDK_INT < 26) {
            return;
        }

        try {
            Class<?> channelClass =
                Class.forName("android.app.NotificationChannel");

            Constructor<?> constructor = channelClass.getConstructor(
                String.class,
                CharSequence.class,
                int.class
            );

            Object channel = constructor.newInstance(
                CHANNEL_ID,
                CHANNEL_NAME,
                3
            );

            Method setDescription = channelClass.getMethod(
                "setDescription",
                String.class
            );

            setDescription.invoke(
                channel,
                "İzlenen coinlerdeki hızlı hareketler ve "
                    + "sinyal hedefleri"
            );

            Method create = NotificationManager.class.getMethod(
                "createNotificationChannel",
                channelClass
            );

            create.invoke(manager, channel);
        } catch (Exception error) {
            // Kanal kurulamazsa bildirim yine de denenir.
        }
    }

    private static void callIfPresent(
        Object target,
        String method,
        String argument
    ) {
        try {
            Method found = target.getClass().getMethod(
                method,
                String.class
            );

            found.invoke(target, argument);
        } catch (Exception error) {
            // Eski sürümlerde bu yöntem yok; sorun değil.
        }
    }
}
