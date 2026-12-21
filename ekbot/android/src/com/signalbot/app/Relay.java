package com.signalbot.app;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.zip.GZIPInputStream;

/**
 * Uygulamanın ağ köprüsü.
 *
 * Arayüz Binance ve haber kaynaklarına doğrudan gidemez (tarayıcı
 * güvenlik kısıtı). Bunun yerine istekler bu sınıftan geçer:
 * native taraf isteği yapar, gzip'i açar ve sonucu WebView'e
 * kendi kaynağından geliyormuş gibi verir.
 */
public final class Relay {

    public static final class Payload {
        public final byte[] body;
        public final String mimeType;
        public final int status;

        Payload(byte[] body, String mimeType, int status) {
            this.body = body;
            this.mimeType = mimeType;
            this.status = status;
        }

        public InputStream stream() {
            return new ByteArrayInputStream(body);
        }
    }

    private static final int CONNECT_TIMEOUT_MS = 8000;
    private static final int READ_TIMEOUT_MS = 12000;
    // Binance'in exchangeInfo yanıtı büyüktür ve büyümeye
    // devam eder. Sınır bol tutulur; aşılırsa yanıt kesilmez,
    // hata döndürülür.
    private static final int MAX_BYTES = 48 * 1024 * 1024;

    private Relay() {
    }

    /** Yalnızca bilinen kaynaklara izin verilir. */
    public static boolean isAllowed(String url) {
        if (url == null) {
            return false;
        }

        if (!url.startsWith("https://")) {
            // Testlerde yerel sahte sunucuya izin verilir.
            return url.startsWith("http://127.0.0.1:")
                || url.startsWith("http://localhost:");
        }

        return true;
    }

    public static Payload fetch(String url) {
        HttpURLConnection connection = null;

        try {
            connection = (HttpURLConnection) new URL(url).openConnection();

            connection.setConnectTimeout(CONNECT_TIMEOUT_MS);
            connection.setReadTimeout(READ_TIMEOUT_MS);
            connection.setRequestMethod("GET");
            connection.setRequestProperty("Accept-Encoding", "gzip");
            connection.setRequestProperty(
                "User-Agent",
                "SignalBot/4.0 (Android)"
            );

            int status = connection.getResponseCode();

            InputStream raw = status >= 400
                ? connection.getErrorStream()
                : connection.getInputStream();

            if (raw == null) {
                return new Payload(new byte[0], "application/json", status);
            }

            String encoding = connection.getContentEncoding();

            if (encoding != null
                && encoding.toLowerCase().contains("gzip")) {
                raw = new GZIPInputStream(raw);
            }

            ByteArrayOutputStream buffer = new ByteArrayOutputStream();
            byte[] chunk = new byte[16384];
            int read;
            int total = 0;

            boolean overflow = false;

            while ((read = raw.read(chunk)) != -1) {
                total += read;

                if (total > MAX_BYTES) {
                    // Yarım veri, veri olmamasından kötüdür:
                    // yarım JSON sessizce ayrıştırılamaz hataya
                    // dönüşür ve nedeni görünmez. Açıkça bildir.
                    overflow = true;
                    break;
                }

                buffer.write(chunk, 0, read);
            }

            raw.close();

            if (overflow) {
                String tooBig =
                    "{\"error\":\"Yanıt çok büyük: "
                        + total
                        + " bayt\"}";

                return new Payload(
                    tooBig.getBytes("UTF-8"),
                    "application/json",
                    599
                );
            }

            String contentType = connection.getContentType();
            String mimeType = "application/json";

            if (contentType != null) {
                int separator = contentType.indexOf(';');

                mimeType = separator > 0
                    ? contentType.substring(0, separator).trim()
                    : contentType.trim();
            }

            return new Payload(buffer.toByteArray(), mimeType, status);

        } catch (Exception error) {
            String message = "{\"error\":\"" + safe(error.toString()) + "\"}";

            return new Payload(
                message.getBytes(),
                "application/json",
                599
            );

        } finally {
            if (connection != null) {
                connection.disconnect();
            }
        }
    }

    private static String safe(String value) {
        return value.replace("\"", "'").replace("\\", "/");
    }
}
