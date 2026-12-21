import com.android.apksig.ApkSigner;
import com.android.apksig.ApkVerifier;

import java.io.File;
import java.io.FileInputStream;
import java.security.KeyStore;
import java.security.PrivateKey;
import java.security.cert.X509Certificate;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

/** APK'yı v1 + v2 şemalarıyla imzalar ve doğrular. */
public class Sign {

    public static void main(String[] args) throws Exception {
        File input = new File(args[0]);
        File output = new File(args[1]);
        File keystoreFile = new File(args[2]);

        char[] password = args[3].toCharArray();
        String alias = args[4];
        int minSdk = Integer.parseInt(args[5]);

        // v1 (jar) imzası eski JDK iç API'lerine dayanıyor ve
        // güncel JDK ile çalışmıyor. Android 7 ve üzeri için
        // v2 şeması yeterli olduğundan minSdk 24 seçildi.
        boolean useV1 = minSdk < 24;

        KeyStore keyStore = KeyStore.getInstance("PKCS12");

        try (FileInputStream stream = new FileInputStream(keystoreFile)) {
            keyStore.load(stream, password);
        }

        PrivateKey privateKey =
            (PrivateKey) keyStore.getKey(alias, password);

        java.security.cert.Certificate[] chain =
            keyStore.getCertificateChain(alias);

        List<X509Certificate> certificates = new ArrayList<>();

        for (java.security.cert.Certificate certificate : chain) {
            certificates.add((X509Certificate) certificate);
        }

        ApkSigner.SignerConfig config =
            new ApkSigner.SignerConfig.Builder(
                "signalbot",
                privateKey,
                certificates
            ).build();

        ApkSigner signer = new ApkSigner.Builder(
            Collections.singletonList(config)
        )
            .setInputApk(input)
            .setOutputApk(output)
            .setMinSdkVersion(minSdk)
            .setV1SigningEnabled(useV1)
            .setV2SigningEnabled(true)
            .setCreatedBy("SignalBot")
            .build();

        signer.sign();

        ApkVerifier.Result result =
            new ApkVerifier.Builder(output)
                .setMinCheckedPlatformVersion(minSdk)
                .build()
                .verify();

        System.out.println("v1 imza: " + result.isVerifiedUsingV1Scheme());
        System.out.println("v2 imza: " + result.isVerifiedUsingV2Scheme());
        System.out.println("doğrulandı: " + result.isVerified());

        for (ApkVerifier.IssueWithParams issue : result.getErrors()) {
            System.out.println("HATA: " + issue);
        }

        for (ApkVerifier.IssueWithParams issue : result.getWarnings()) {
            System.out.println("uyarı: " + issue);
        }

        if (!result.isVerified()) {
            System.exit(2);
        }
    }
}
