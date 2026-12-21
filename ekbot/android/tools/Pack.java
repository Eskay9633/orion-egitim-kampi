import com.reandroid.apk.ApkModule;
import com.reandroid.apk.ApkModuleXmlEncoder;
import com.reandroid.archive.FileInputSource;

import java.io.File;

/**
 * Kaynak dizinini APK'ya çevirir (aapt2 gerekmez).
 *
 *   <kaynak>/AndroidManifest.xml   düz XML
 *   <kaynak>/resources/package_1/  kaynaklar
 *   <kaynak>/*.dex                 derlenmiş kod
 *   <kaynak>/assets/               uygulama içi dosyalar
 */
public class Pack {

    public static void main(String[] args) throws Exception {
        File source = new File(args[0]);
        File output = new File(args[1]);

        ApkModuleXmlEncoder encoder = new ApkModuleXmlEncoder();
        encoder.scanDirectory(source);

        ApkModule module = encoder.getApkModule();

        File[] files = source.listFiles();

        if (files != null) {
            for (File file : files) {
                if (file.isFile() && file.getName().endsWith(".dex")) {
                    module.add(
                        new FileInputSource(file, file.getName())
                    );
                }
            }
        }

        File assets = new File(source, "assets");
        int assetCount = addAssets(module, assets, assets);

        module.writeApk(output);

        System.out.println(
            "APK: " + output.getAbsolutePath()
                + " (" + assetCount + " gömülü dosya)"
        );
    }

    private static int addAssets(
        ApkModule module,
        File root,
        File current
    ) {
        if (current == null || !current.exists()) {
            return 0;
        }

        File[] children = current.listFiles();

        if (children == null) {
            return 0;
        }

        int count = 0;

        for (File child : children) {
            if (child.isDirectory()) {
                count += addAssets(module, root, child);
                continue;
            }

            String relative = root
                .toURI()
                .relativize(child.toURI())
                .getPath();

            module.add(
                new FileInputSource(child, "assets/" + relative)
            );

            count += 1;
        }

        return count;
    }
}
