import com.reandroid.apk.ApkModule;

import java.io.File;

/** Üretilen APK'nın ikili manifestini geri okuyup doğrular. */
public class Verify {
    public static void main(String[] args) throws Exception {
        ApkModule module = ApkModule.loadApkFile(new File(args[0]));

        System.out.println("paket: " + module.getPackageName());
        System.out.println(
            "sürüm: " + module.getAndroidManifest().getVersionName()
        );
        System.out.println("--- manifest ---");
        System.out.println(module.getAndroidManifest().toString());
    }
}
