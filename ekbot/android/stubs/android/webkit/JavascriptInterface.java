package android.webkit;

import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

/**
 * Derleme başlığı (API 15) bu işareti içermiyor.
 *
 * Yalnızca derleme sırasında kullanılır; APK'ya konulmaz, çünkü
 * çalışma anında Android'in kendi tanımı geçerlidir.
 */
@Retention(RetentionPolicy.RUNTIME)
@Target({ElementType.METHOD})
public @interface JavascriptInterface {
}
