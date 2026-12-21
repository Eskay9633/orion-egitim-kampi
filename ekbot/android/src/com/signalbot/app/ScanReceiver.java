package com.signalbot.app;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.os.PowerManager;

/**
 * Uygulama kapalıyken piyasayı tarar.
 *
 * İki şeye dikkat edilir:
 *
 * 1. Alarm cihazı uyandırır ama sistemin verdiği uyanıklık
 *    yalnızca `onReceive` dönene kadar sürer. Tarama ağa
 *    çıktığı için iş bitmeden telefon yeniden uyuyabilir ve
 *    istek yarıda kalır; bu yüzden kendi uyanıklık kilidimiz
 *    alınır ve iş bitince bırakılır.
 * 2. Alarm tek seferliktir. Bir sonraki tarama, bu tarama hata
 *    verse bile kurulur — yoksa tek bir ağ hatası zinciri
 *    büsbütün koparır ve uygulama açılana kadar hiç tarama
 *    yapılmaz.
 */
public class ScanReceiver extends BroadcastReceiver {

    private static final String WAKE_TAG = "signalbot:tarama";

    // Tarama birkaç saniye sürer; kilit hiçbir koşulda
    // telefonu bundan uzun süre uyanık tutmamalı.
    private static final long WAKE_LIMIT_MS = 60_000L;

    @Override
    public void onReceive(final Context context, Intent intent) {
        final PendingResult result = goAsync();

        PowerManager power = (PowerManager)
            context.getSystemService(Context.POWER_SERVICE);

        final PowerManager.WakeLock lock = power == null
            ? null
            : power.newWakeLock(
                PowerManager.PARTIAL_WAKE_LOCK,
                WAKE_TAG
            );

        if (lock != null) {
            lock.acquire(WAKE_LIMIT_MS);
        }

        new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    WatchScanner.run(context);
                } catch (Throwable error) {
                    // Arka plan taraması hiçbir koşulda uygulamayı
                    // düşürmemeli.
                } finally {
                    try {
                        if (ScanScheduler.enabled(context)) {
                            ScanScheduler.schedule(context);
                        }
                    } catch (Throwable error) {
                        // Zinciri kurmak da başarısız olabilir;
                        // uygulama açılınca yeniden kurulur.
                    }

                    if (lock != null && lock.isHeld()) {
                        lock.release();
                    }

                    result.finish();
                }
            }
        }).start();
    }
}
