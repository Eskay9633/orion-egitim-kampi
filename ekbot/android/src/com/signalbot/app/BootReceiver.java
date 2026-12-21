package com.signalbot.app;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** Telefon yeniden başladığında taramayı tekrar kurar. */
public class BootReceiver extends BroadcastReceiver {

    @Override
    public void onReceive(Context context, Intent intent) {
        boolean enabled = context
            .getSharedPreferences(
                MainActivity.PREFS,
                Context.MODE_PRIVATE
            )
            .getBoolean("scan", true);

        if (!enabled) {
            return;
        }

        ScanScheduler.schedule(context);

        // Sürekli izleme açıksa servis de yeniden kurulur:
        // yeniden başlatma bir ayarı sessizce kapatmamalı.
        // BOOT_COMPLETED, arka plandan servis başlatma yasağının
        // dışındadır.
        ScanService.apply(context);
    }
}
