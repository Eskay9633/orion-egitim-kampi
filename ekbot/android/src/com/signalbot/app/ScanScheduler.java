package com.signalbot.app;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.os.Build;
import android.os.SystemClock;

import java.lang.reflect.Method;

/**
 * Uygulama kapalıyken taramayı tetikler.
 *
 * Buradaki asıl mesele "arka plan" değil **uyku**. Telefonun
 * ekranı kapalıyken sistem Doze'a girer ve sıradan alarmları
 * belirsiz süre erteler; cihazı uyandırmayan bir alarm ise hiç
 * çalışmaz. Bu yüzden:
 *
 * - Alarm cihazı uyandırır (ELAPSED_REALTIME_WAKEUP).
 * - Doze'da da çalışması için setAndAllowWhileIdle kullanılır.
 *   Bu yöntem tam saatli değildir (sistem yaklaşık dokuz
 *   dakikadan sık çalıştırmaz) ama izin istemez ve uykuda
 *   gerçekten çalışır. Tam saatli alarm Android 12'den sonra
 *   ayrı bir izin ister; bildirim için bu hassasiyet gerekmiyor.
 * - setAndAllowWhileIdle tek seferliktir: her tarama sonunda
 *   bir sonraki alarm yeniden kurulur. Zincir kopmasın diye
 *   kurma işi taramanın en sonunda, hata olsa bile yapılır.
 */
public final class ScanScheduler {

    public static final long INTERVAL_MS = 15 * 60 * 1000L;

    // FLAG_IMMUTABLE, Android 12+ için zorunlu; sabit eski
    // derleme başlığında bulunmadığı için değeri doğrudan yazıldı.
    private static final int FLAG_IMMUTABLE = 0x04000000;

    private ScanScheduler() {
    }

    private static PendingIntent intent(Context context) {
        Intent broadcast = new Intent(context, ScanReceiver.class);
        broadcast.setAction("com.signalbot.app.SCAN");

        return PendingIntent.getBroadcast(
            context,
            0,
            broadcast,
            PendingIntent.FLAG_UPDATE_CURRENT | FLAG_IMMUTABLE
        );
    }

    public static void schedule(Context context) {
        schedule(context, INTERVAL_MS);
    }

    public static void schedule(Context context, long delayMs) {
        AlarmManager manager = (AlarmManager)
            context.getSystemService(Context.ALARM_SERVICE);

        if (manager == null) {
            return;
        }

        long at = SystemClock.elapsedRealtime() + Math.max(
            60_000L,
            delayMs
        );

        // setAndAllowWhileIdle derleme başlığında yok; yansıma
        // ile çağrılıyor. Bulunamazsa sıradan alarma düşülür.
        if (Build.VERSION.SDK_INT >= 23) {
            try {
                Method method = AlarmManager.class.getMethod(
                    "setAndAllowWhileIdle",
                    int.class,
                    long.class,
                    PendingIntent.class
                );

                method.invoke(
                    manager,
                    AlarmManager.ELAPSED_REALTIME_WAKEUP,
                    at,
                    intent(context)
                );

                return;
            } catch (Exception error) {
                // Aşağıdaki yedek yol kullanılır.
            }
        }

        manager.setInexactRepeating(
            AlarmManager.ELAPSED_REALTIME_WAKEUP,
            at,
            INTERVAL_MS,
            intent(context)
        );
    }

    public static void cancel(Context context) {
        AlarmManager manager = (AlarmManager)
            context.getSystemService(Context.ALARM_SERVICE);

        if (manager != null) {
            manager.cancel(intent(context));
        }
    }

    /** Kullanıcı taramayı açık bıraktı mı? */
    public static boolean enabled(Context context) {
        return context
            .getSharedPreferences(
                MainActivity.PREFS,
                Context.MODE_PRIVATE
            )
            .getBoolean("scan", true);
    }
}
