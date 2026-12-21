package com.signalbot.app;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ActivityInfo;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.io.ByteArrayInputStream;
import java.lang.reflect.Method;
import java.io.InputStream;
import java.net.URLDecoder;

/**
 * Signal Bot — bağımsız uygulama.
 *
 * Sunucu yoktur. Arayüz ve analiz motoru APK'nın içindedir;
 * uygulama Binance'e doğrudan bağlanır. WebView'in yaptığı her
 * istek burada karşılanır:
 *
 *   https://signalbot.local/...        -> APK içindeki dosyalar
 *   https://signalbot.local/__relay... -> Binance / haber kaynağı
 */
public class MainActivity extends Activity {

    public static final String PREFS = "signalbot";
    public static final String KEY_NOTIFY_RULES = "notify_rules";
    public static final String KEY_WATCHLIST = "watchlist";
    public static final String KEY_LEVELS = "signal_levels";
    public static final String KEY_NOTIFIED = "notified_levels";
    public static final String KEY_ALERT_LOG = "alert_log";

    private static final String HOST = "signalbot.local";
    private static final String ORIGIN = "https://" + HOST;
    private static final String RELAY_PREFIX = "/__relay";

    private WebView webView;

    /* Arayüzün kapatacak bir şeyi var mı (açık coin, sekme).

       Köprü sınıfı statik olduğu için alan da statiktir; tek
       etkinlik var, paylaşmakta sakınca yok. */
    private static volatile boolean canGoBack;
    private LinearLayout splash;
    private TextView splashText;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        getWindow().addFlags(
            WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON
        );

        setContentView(buildLayout());

        webView.loadUrl(ORIGIN + "/index.html");

        // Alarm zinciri tek seferlik alarmlarla ilerler; uygulama
        // her açıldığında yeniden kurulur ki zincir bir yerde
        // koptuysa burada tazelensin.
        if (ScanScheduler.enabled(this)) {
            ScanScheduler.schedule(this);
        }

        ScanService.apply(this);
    }

    // ----------------------------------------------------------
    // Arayüz
    // ----------------------------------------------------------

    private int dp(int value) {
        return (int) TypedValue.applyDimension(
            TypedValue.COMPLEX_UNIT_DIP,
            value,
            getResources().getDisplayMetrics()
        );
    }

    private View buildLayout() {
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.parseColor("#ffffff"));

        webView = new WebView(this);
        webView.setBackgroundColor(Color.parseColor("#ffffff"));

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setSupportZoom(false);
        settings.setBuiltInZoomControls(false);
        settings.setAllowFileAccess(false);
        settings.setCacheMode(WebSettings.LOAD_DEFAULT);

        webView.addJavascriptInterface(
            new Bridge(this),
            "SignalBotNative"
        );

        webView.setWebViewClient(new WebViewClient() {
            @Override
            public WebResourceResponse shouldInterceptRequest(
                WebView view,
                String url
            ) {
                return handleRequest(url);
            }

            @Override
            public boolean shouldOverrideUrlLoading(
                WebView view,
                String url
            ) {
                if (url != null && url.startsWith(ORIGIN)) {
                    return false;
                }

                openExternally(url);
                return true;
            }

            @Override
            public void onPageFinished(WebView view, String url) {
                hideSplash();
            }
        });

        root.addView(
            webView,
            new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
        );

        root.addView(buildSplash());

        return root;
    }

    private View buildSplash() {
        splash = new LinearLayout(this);
        splash.setOrientation(LinearLayout.VERTICAL);
        splash.setGravity(Gravity.CENTER);
        splash.setBackgroundColor(Color.parseColor("#ffffff"));

        TextView brand = new TextView(this);
        brand.setText("SIGNAL BOT");
        brand.setTextColor(Color.parseColor("#1e2329"));
        brand.setTextSize(TypedValue.COMPLEX_UNIT_SP, 24);
        brand.setGravity(Gravity.CENTER);

        splashText = new TextView(this);
        splashText.setText("Piyasa taranıyor…");
        splashText.setTextColor(Color.parseColor("#707a8a"));
        splashText.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        splashText.setGravity(Gravity.CENTER);
        splashText.setPadding(0, dp(12), 0, 0);

        splash.addView(brand);
        splash.addView(splashText);

        return splash;
    }

    private void hideSplash() {
        if (splash != null) {
            splash.setVisibility(View.GONE);
        }
    }

    private void openExternally(String url) {
        try {
            startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
        } catch (Exception error) {
            // Uygun uygulama yoksa sessizce geç.
        }
    }

    // ----------------------------------------------------------
    // İstek karşılama
    // ----------------------------------------------------------

    private WebResourceResponse handleRequest(String url) {
        if (url == null || !url.startsWith(ORIGIN)) {
            return null;
        }

        String path = url.substring(ORIGIN.length());

        if (path.startsWith(RELAY_PREFIX)) {
            return relayResponse(path);
        }

        return assetResponse(path);
    }

    private WebResourceResponse relayResponse(String path) {
        int marker = path.indexOf("url=");

        if (marker < 0) {
            return errorResponse("adres yok");
        }

        String target;

        try {
            target = URLDecoder.decode(
                path.substring(marker + 4),
                "UTF-8"
            );
        } catch (Exception error) {
            return errorResponse("adres çözülemedi");
        }

        if (!Relay.isAllowed(target)) {
            return errorResponse("izin verilmeyen adres");
        }

        Relay.Payload payload = Relay.fetch(target);

        return new WebResourceResponse(
            payload.mimeType,
            "utf-8",
            payload.stream()
        );
    }

    private WebResourceResponse assetResponse(String path) {
        String clean = path.split("\\?")[0];

        if (clean.equals("/") || clean.isEmpty()) {
            clean = "/index.html";
        }

        // Arayüz dosyaları /static/ altından ister.
        if (clean.startsWith("/static/")) {
            clean = clean.substring("/static".length());
        }

        String assetPath = "web" + clean;

        try {
            InputStream stream = getAssets().open(assetPath);

            return new WebResourceResponse(
                mimeTypeOf(clean),
                "utf-8",
                stream
            );
        } catch (Exception error) {
            return errorResponse("dosya yok: " + clean);
        }
    }

    private WebResourceResponse errorResponse(String message) {
        String body = "{\"error\":\"" + message + "\"}";

        return new WebResourceResponse(
            "application/json",
            "utf-8",
            new ByteArrayInputStream(body.getBytes())
        );
    }

    private String mimeTypeOf(String path) {
        if (path.endsWith(".html")) return "text/html";
        if (path.endsWith(".js")) return "application/javascript";
        if (path.endsWith(".css")) return "text/css";
        if (path.endsWith(".png")) return "image/png";
        if (path.endsWith(".svg")) return "image/svg+xml";
        if (path.endsWith(".webmanifest")) return "application/manifest+json";
        if (path.endsWith(".json")) return "application/json";

        return "text/plain";
    }

    // ----------------------------------------------------------
    // JavaScript köprüsü
    // ----------------------------------------------------------

    // WebView köprüyü yansıma ile çağırır; sınıf herkese açık
    // olmalı, yoksa yöntemler çalıştırılamaz.
    public static final class Bridge {

        private final Activity activity;

        Bridge(Activity activity) {
            this.activity = activity;
        }

        /** Arayüz favori listesini değiştirdiğinde çağrılır. */
        @JavascriptInterface
        public void setWatchlist(String csv) {
            activity.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_WATCHLIST, csv == null ? "" : csv)
                .commit();
        }

        @JavascriptInterface
        public String getWatchlist() {
            return activity
                .getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .getString(KEY_WATCHLIST, "");
        }

        /**
         * İzlenecek sinyal seviyelerini saklar.
         *
         * Defter arayüzün deposunda tutulur; arka plan taraması
         * oraya bakamadığı için açık sinyallerin hedef ve
         * geçersizleme seviyeleri buraya yazılır.
         */
        @JavascriptInterface
        public void setSignalLevels(String json) {
            activity.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_LEVELS, json == null ? "[]" : json)
                .commit();
        }

        /**
         * Arayüzden gelen bildirimi telefonda gösterir.
         *
         * WebView'de tarayıcının Notification API'si yoktur;
         * uygulama içinde bildirim bu köprüden geçer.
         */
        @JavascriptInterface
        public void notify(String title, String text) {
            if (title == null || title.isEmpty()) {
                return;
            }

            WatchScanner.showNotification(
                activity,
                title.hashCode(),
                title,
                text == null ? "" : text
            );
        }

        /** Bildirim izni verildi mi? */
        @JavascriptInterface
        public boolean hasNotificationPermission() {
            return notificationsAllowed(activity);
        }

        /**
         * Android 13 ve sonrasında bildirim izni kullanıcıdan
         * istenir. Öncesinde izin kurulumla birlikte verilmiştir.
         */
        @JavascriptInterface
        public void requestNotificationPermission() {
            askForNotifications(activity);
        }

        /**
         * Arka planda haber verilmiş sinyallerin kimlikleri.
         *
         * Uygulama kapalıyken bildirim gönderilmiş olabilir;
         * arayüz açıldığında aynı uyarıyı ikinci kez üretmesin
         * diye o liste deftere işlenir.
         */
        @JavascriptInterface
        public String getNotifiedLevels() {
            return activity
                .getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .getString(KEY_NOTIFIED, "");
        }

        /** Arka plan taramasını açar ya da kapatır. */
        @JavascriptInterface
        public void setBackgroundScan(boolean enabled) {
            SharedPreferences preferences = activity
                .getSharedPreferences(PREFS, Context.MODE_PRIVATE);

            preferences.edit().putBoolean("scan", enabled).commit();

            if (enabled) {
                ScanScheduler.schedule(activity);
            } else {
                ScanScheduler.cancel(activity);
            }

            ScanService.apply(activity);
        }

        @JavascriptInterface
        public boolean isBackgroundScanEnabled() {
            return activity
                .getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .getBoolean("scan", true);
        }

        /* Sürekli izleme kipi.

           Alarm yolu uygulama kapalıyken de çalışır ama sistemin
           insafına kalmıştır: Doze'da dokuz dakikadan sık
           uyandırılmaz. Sürekli izleme için sürecin ayakta
           kalması gerekir; Android'de bunun tek yolu ön plan
           servisidir ve karşılığı kalıcı bir bildirimdir. Bu
           yüzden varsayılan kapalıdır, kullanıcı açar. */
        @JavascriptInterface
        public void setForegroundWatch(boolean enabled) {
            activity
                .getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .edit()
                .putBoolean(ScanService.PREF_KEY, enabled)
                .commit();

            ScanService.apply(activity);
        }

        @JavascriptInterface
        public boolean isForegroundWatchEnabled() {
            return ScanService.wanted(activity);
        }

        /* Pil eniyilemesi listesi.

           Üretici katmanları (özellikle MIUI) uygulamayı pil için
           öldürür; alarm da servis de bundan etkilenir. Ayarı
           uygulama adına açmak mümkün değil, yalnızca sistemin
           kendi ekranı açılabilir — kararı kullanıcı verir. */
        @JavascriptInterface
        public boolean isBatteryUnrestricted() {
            if (Build.VERSION.SDK_INT < 23) {
                return true;
            }

            try {
                Object power = activity.getSystemService(
                    Context.POWER_SERVICE
                );

                java.lang.reflect.Method check =
                    power.getClass().getMethod(
                        "isIgnoringBatteryOptimizations",
                        String.class
                    );

                Object result = check.invoke(
                    power,
                    activity.getPackageName()
                );

                return Boolean.TRUE.equals(result);
            } catch (Throwable error) {
                // Ölçemiyorsak kullanıcıyı boşuna uyarmayalım.
                return true;
            }
        }

        @JavascriptInterface
        public void openBatterySettings() {
            try {
                Intent intent = new Intent(
                    "android.settings"
                        + ".IGNORE_BATTERY_OPTIMIZATION_SETTINGS"
                );

                intent.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                activity.startActivity(intent);
            } catch (Throwable error) {
                openAppSettings();
            }
        }

        @JavascriptInterface
        public void openAppSettings() {
            try {
                Intent intent = new Intent(
                    "android.settings.APPLICATION_DETAILS_SETTINGS"
                );

                intent.setData(
                    android.net.Uri.parse(
                        "package:" + activity.getPackageName()
                    )
                );

                intent.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
                activity.startActivity(intent);
            } catch (Throwable error) {
                // Ekran açılamazsa yapacak bir şey yok.
            }
        }

        /* Tam ekran grafik yatay açılır.

           Uygulama dikey kilitli (liste ve kartlar dikey için
           tasarlandı) ama mum grafiği yataya doğru okunur: aynı
           ekranda daha çok mum, daha geniş gövde. Kilit yalnızca
           tam ekran süresince kaldırılır, kapanınca geri gelir.

           Etkinliğin configChanges'i orientation içerdiği için
           ekran çevrildiğinde etkinlik yeniden kurulmaz; WebView
           ve içindeki durum olduğu gibi kalır. */
        @JavascriptInterface
        public void setLandscape(final boolean on) {
            activity.runOnUiThread(new Runnable() {
                @Override
                public void run() {
                    try {
                        activity.setRequestedOrientation(
                            on
                                ? ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE
                                : ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
                        );
                    } catch (Throwable error) {
                        // Çevirmek mümkün değilse grafik dikey
                        // açılır; bu bir hata değil.
                    }
                }
            });
        }

        /* Bildirim kısıtları native tarafa da yazılır.

           Uygulama kapalıyken bildiren WatchScanner; arayüzdeki
           ayar oraya ulaşmazsa sessiz saatler yalnızca uygulama
           açıkken çalışır — yani hiç işe yaramaz. */
        @JavascriptInterface
        public void setNotifyRules(String json) {
            activity
                .getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_NOTIFY_RULES, json == null ? "" : json)
                .commit();
        }

        @JavascriptInterface
        public String getNotifyRules() {
            return activity
                .getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .getString(KEY_NOTIFY_RULES, "");
        }

        /* Uygulama kapalıyken gönderilen bildirimlerin kaydı.

           Arayüzün uyarı listesi bellekte tutuluyor; telefona
           düşen bildirim listede hiç görünmüyordu. Arka plan
           taraması artık gönderdiklerini yazıyor, arayüz açılınca
           buradan okuyup kendi listesine katıyor. */
        @JavascriptInterface
        public String getNativeAlerts() {
            return activity
                .getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .getString(KEY_ALERT_LOG, "[]");
        }

        @JavascriptInterface
        public void clearNativeAlerts() {
            activity
                .getSharedPreferences(PREFS, Context.MODE_PRIVATE)
                .edit()
                .putString(KEY_ALERT_LOG, "[]")
                .commit();
        }

        /* Geri tuşu uygulamanın içinde gezinmeli.

           `webView.canGoBack()` tek sayfalık arayüzde her zaman
           false: gezinme geçmişi hiç oluşmuyor, bu yüzden geri
           tuşu doğrudan uygulamadan çıkıyordu. Arayüz artık
           "geri gidilecek bir yer var mı" bilgisini buraya
           yazıyor. */
        @JavascriptInterface
        public void setCanGoBack(boolean value) {
            canGoBack = value;
        }

        @JavascriptInterface
        public String platform() {
            return "android";
        }
    }

    // ----------------------------------------------------------
    // Bildirim izni
    // ----------------------------------------------------------

    private static final int NOTIFICATION_REQUEST = 4101;

    /**
     * Bildirim gösterilebilir mi?
     *
     * Android 13 (API 33) öncesinde izin kurulumla birlikte
     * verilir; sorgulanacak bir şey yoktur. Sonrasında çalışma
     * anında istenir. Sabitler eski derleme başlığında olmadığı
     * için yansıma ile çağrılır.
     */
    static boolean notificationsAllowed(Activity activity) {
        if (Build.VERSION.SDK_INT < 33) {
            return true;
        }

        try {
            Method check = Context.class.getMethod(
                "checkSelfPermission",
                String.class
            );

            Object result = check.invoke(
                activity,
                "android.permission.POST_NOTIFICATIONS"
            );

            return ((Integer) result) == 0;
        } catch (Exception error) {
            // Sorgulanamıyorsa denemeye engel olunmaz.
            return true;
        }
    }

    /** Bildirim iznini kullanıcıdan ister. */
    static void askForNotifications(Activity activity) {
        if (notificationsAllowed(activity)) {
            return;
        }

        try {
            Method request = Activity.class.getMethod(
                "requestPermissions",
                String[].class,
                int.class
            );

            request.invoke(
                activity,
                new String[] {
                    "android.permission.POST_NOTIFICATIONS",
                },
                NOTIFICATION_REQUEST
            );
        } catch (Exception error) {
            // İstenemedi; bildirim yine de denenir.
        }
    }

    // ----------------------------------------------------------
    // Yaşam döngüsü
    // ----------------------------------------------------------

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (keyCode != KeyEvent.KEYCODE_BACK) {
            return super.onKeyDown(keyCode, event);
        }

        /* Önce arayüze sor.

           Tek sayfalık arayüzde `canGoBack()` her zaman false
           olduğu için geri tuşu doğrudan uygulamadan çıkıyordu:
           açık bir coin ekranı ya da Haber sekmesi varken bile.
           Arayüz nerede olduğunu biliyor; kapatacak bir şeyi
           varsa onu kapatır. */
        if (canGoBack) {
            // evaluateJavascript derleme başlığında yok; yansıma
            // ile çağrılıyor. Bulunamazsa eski yola düşülür.
            try {
                Method run = WebView.class.getMethod(
                    "evaluateJavascript",
                    String.class,
                    Class.forName("android.webkit.ValueCallback")
                );

                run.invoke(
                    webView,
                    "window.SBGoBack && window.SBGoBack()",
                    null
                );

                return true;
            } catch (Throwable error) {
                webView.loadUrl(
                    "javascript:window.SBGoBack && window.SBGoBack()"
                );

                return true;
            }
        }

        if (webView.canGoBack()) {
            webView.goBack();
            return true;
        }

        return super.onKeyDown(keyCode, event);
    }

    @Override
    protected void onDestroy() {
        if (webView != null) {
            webView.destroy();
        }

        super.onDestroy();
    }
}
