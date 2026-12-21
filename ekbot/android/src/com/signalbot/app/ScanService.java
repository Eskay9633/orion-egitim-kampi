package com.signalbot.app;

import android.app.Notification;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.os.Build;
import android.os.IBinder;
import android.os.PowerManager;

import java.lang.reflect.Constructor;
import java.lang.reflect.Method;

/**
 * "Uygulama kapalıyken de çalışsın" kipi.
 *
 * Alarm yolu (ScanScheduler) uygulama kapalıyken de çalışır ama
 * sistemin insafına kalmıştır: Doze'da yaklaşık dokuz dakikadan
 * sık uyandırılmaz ve üretici katmanları bunu daha da seyreltir.
 * Sürekli bir izleme isteniyorsa süreç ayakta kalmalıdır.
 *
 * Android'de bir sürecin kullanıcı arayüzü kapalıyken ayakta
 * kalmasının tek yolu ön plan servisidir; bunun karşılığı da
 * kalıcı bir bildirimdir. Bildirim gizlenemez — sistemin
 * kullanıcıya "bu uygulama arkada çalışıyor" demesinin yoludur.
 * Bu yüzden kip varsayılan olarak kapalıdır; kullanıcı açar.
 *
 * Sınır dürüstçe söylenmeli: kullanıcı uygulamayı ayarlardan
 * "zorla durdur" derse ya da üretici katmanı süreci öldürürse
 * hiçbir yöntem çalışmaya devam edemez.
 */
public class ScanService extends Service {

    public static final String PREF_KEY = "service";

    private static final String CHANNEL_ID = "signalbot-watch";
    private static final String CHANNEL_NAME = "Sürekli izleme";

    private static final int NOTIFICATION_ID = 991_001;
    private static final int RESOURCE_ICON = 0x7f010000;

    // Ön plan servisi alarma göre daha sık tarayabilir; yine de
    // pil için makul bir taban tutulur.
    private static final long INTERVAL_MS = 2 * 60 * 1000L;

    private volatile boolean running;
    private Thread worker;
    private PowerManager.WakeLock lock;

    public static boolean wanted(Context context) {
        return context
            .getSharedPreferences(
                MainActivity.PREFS,
                Context.MODE_PRIVATE
            )
            .getBoolean(PREF_KEY, false);
    }

    public static void apply(Context context) {
        Intent intent = new Intent(context, ScanService.class);

        if (wanted(context) && ScanScheduler.enabled(context)) {
            try {
                // startForegroundService derleme başlığında yok;
                // yansıma ile çağrılıyor.
                if (Build.VERSION.SDK_INT >= 26) {
                    Method start = Context.class.getMethod(
                        "startForegroundService",
                        Intent.class
                    );

                    start.invoke(context, intent);
                } else {
                    context.startService(intent);
                }
            } catch (Throwable error) {
                // Arka plandan başlatma engellenebilir; alarm
                // yolu yedek olarak zaten kurulu.
            }

            return;
        }

        try {
            context.stopService(intent);
        } catch (Throwable error) {
            // Servis zaten kapalı olabilir.
        }
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        startForeground(NOTIFICATION_ID, buildNotification());

        if (!running) {
            running = true;
            acquireLock();
            startWorker();
        }

        // START_STICKY: süreç bellek baskısıyla düşerse sistem
        // servisi yeniden kurar.
        return Service.START_STICKY;
    }

    @Override
    public void onDestroy() {
        running = false;

        if (worker != null) {
            worker.interrupt();
            worker = null;
        }

        if (lock != null && lock.isHeld()) {
            lock.release();
        }

        lock = null;

        super.onDestroy();
    }

    private void acquireLock() {
        PowerManager power = (PowerManager)
            getSystemService(Context.POWER_SERVICE);

        if (power == null) {
            return;
        }

        lock = power.newWakeLock(
            PowerManager.PARTIAL_WAKE_LOCK,
            "signalbot:izleme"
        );

        // Kilit süresizdir ama yalnızca servis yaşadığı sürece;
        // onDestroy bırakır. Ekran açılmaz, yalnızca işlemci
        // uyumaz — ağ isteği yarıda kalmaz.
        lock.acquire();
    }

    private void startWorker() {
        worker = new Thread(new Runnable() {
            @Override
            public void run() {
                while (running) {
                    try {
                        WatchScanner.run(ScanService.this);
                    } catch (Throwable error) {
                        // Tek bir hata döngüyü durdurmamalı.
                    }

                    try {
                        Thread.sleep(INTERVAL_MS);
                    } catch (InterruptedException stop) {
                        return;
                    }
                }
            }
        });

        worker.setPriority(Thread.MIN_PRIORITY);
        worker.start();
    }

    private Notification buildNotification() {
        NotificationManager manager = (NotificationManager)
            getSystemService(Context.NOTIFICATION_SERVICE);

        ensureChannel(manager);

        Intent open = new Intent(this, MainActivity.class);
        open.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK);

        PendingIntent pending = PendingIntent.getActivity(
            this,
            0,
            open,
            PendingIntent.FLAG_UPDATE_CURRENT | 0x04000000
        );

        Notification.Builder builder = new Notification.Builder(this);

        builder.setContentTitle("EK BOT izliyor");
        builder.setContentText(
            "Uygulama kapalıyken de hedefler ve ani hareketler "
                + "izleniyor."
        );
        builder.setSmallIcon(RESOURCE_ICON);
        builder.setOngoing(true);
        builder.setContentIntent(pending);

        // Kalıcı bildirim mümkün olduğunca sessiz dursun.
        callIfPresent(builder, "setChannelId", CHANNEL_ID);

        try {
            Method priority = Notification.Builder.class.getMethod(
                "setPriority",
                int.class
            );

            priority.invoke(builder, -2);
        } catch (Exception error) {
            // Eski sürümlerde yoksa önemsiz.
        }

        try {
            Method build = Notification.Builder.class.getMethod("build");

            return (Notification) build.invoke(builder);
        } catch (Exception error) {
            return builder.getNotification();
        }
    }

    private void ensureChannel(NotificationManager manager) {
        if (manager == null || Build.VERSION.SDK_INT < 26) {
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

            // Önem 1 = düşük: ses ve titreşim yok, kalıcı
            // bildirim rahatsız etmesin.
            Object channel = constructor.newInstance(
                CHANNEL_ID,
                CHANNEL_NAME,
                1
            );

            Method setDescription = channelClass.getMethod(
                "setDescription",
                String.class
            );

            setDescription.invoke(
                channel,
                "Uygulama kapalıyken izlemeyi ayakta tutar."
            );

            Method create = NotificationManager.class.getMethod(
                "createNotificationChannel",
                channelClass
            );

            create.invoke(manager, channel);
        } catch (Exception error) {
            // Kanal kurulamazsa servis yine de başlar.
        }
    }

    private void callIfPresent(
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
