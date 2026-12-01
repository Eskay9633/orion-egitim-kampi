/**
 * Kütüphane kataloğu (P23, 2026-11-30).
 *
 * Kasabanın kütüphanesindeki eserler. Simülasyon metni TUTMAZ: yalnızca kimlik, yazar, tür, bölüm sayısı ve düzey.
 * Metinler Orion'un açık eğitim deposunda, lisansı tek tek denetlenerek indirilir (Vikikaynak); veri üretiminde
 * buradaki kimlikle birleşir. Bir eserin metni indirilemez ya da kamu malı olduğu doğrulanamazsa o eserin dersleri
 * eğitim verisine girmez (simülasyonda yine okunur — kasaba kurgudur).
 *
 * Kamu malı ölçütü (Türkiye, FSEK): yazarın ölümünden itibaren 70 yıl. Aşağıdaki yazarların ölüm yılları bilgi
 * amaçlıdır; her eserin durumu "dogrulanmadi" olarak başlar, açık depodaki indirme işi kaynağın lisans
 * işaretini okuyarak "dogrulandi" yapar.
 */

export type WorkKind = 'öykü' | 'roman' | 'şiir' | 'makale' | 'masal';
export type LicenseStatus = 'dogrulanmadi' | 'dogrulandi' | 'uygun-degil';

export interface LibraryWork {
  readonly workId: string;
  readonly title: string;
  readonly author: string;
  readonly authorDied: number;
  readonly kind: WorkKind;
  /** Simülasyondaki bölüm sayısı (kısa öykülerde 1–3 parça) */
  readonly chapters: number;
  /** 1 kolay … 3 zor: öğretmen düzeye göre seçer */
  readonly level: 1 | 2 | 3;
  readonly license: LicenseStatus;
  /** Vikikaynak sayfa adı (indirme işi için; doğrulanmadı) */
  readonly sourcePage: string;
}

const w = (
  workId: string, title: string, author: string, authorDied: number, kind: WorkKind,
  chapters: number, level: 1 | 2 | 3, sourcePage: string,
): LibraryWork => Object.freeze({ workId, title, author, authorDied, kind, chapters, level, license: 'dogrulanmadi', sourcePage });

export const LIBRARY_CATALOG: readonly LibraryWork[] = Object.freeze([
  // Ömer Seyfettin (öl. 1920) — kısa öyküler, okul düzeyi
  w('os-kasagi', 'Kaşağı', 'Ömer Seyfettin', 1920, 'öykü', 3, 1, 'Kaşağı'),
  w('os-diyet', 'Diyet', 'Ömer Seyfettin', 1920, 'öykü', 3, 2, 'Diyet'),
  w('os-pembe-incili-kaftan', 'Pembe İncili Kaftan', 'Ömer Seyfettin', 1920, 'öykü', 3, 1, 'Pembe İncili Kaftan'),
  w('os-forsa', 'Forsa', 'Ömer Seyfettin', 1920, 'öykü', 3, 2, 'Forsa'),
  w('os-falaka', 'Falaka', 'Ömer Seyfettin', 1920, 'öykü', 3, 1, 'Falaka'),
  w('os-bomba', 'Bomba', 'Ömer Seyfettin', 1920, 'öykü', 3, 2, 'Bomba'),
  w('os-yalniz-efe', 'Yalnız Efe', 'Ömer Seyfettin', 1920, 'öykü', 3, 2, 'Yalnız Efe'),
  w('os-kesik-biyik', 'Kesik Bıyık', 'Ömer Seyfettin', 1920, 'öykü', 3, 1, 'Kesik Bıyık'),
  w('os-topuz', 'Topuz', 'Ömer Seyfettin', 1920, 'öykü', 3, 2, 'Topuz'),
  w('os-ant', 'Ant', 'Ömer Seyfettin', 1920, 'öykü', 3, 1, 'Ant'),
  // Sabahattin Ali (öl. 1948): 2019'dan beri kamu malı olmalı — doğrulanmadı
  w('sa-ses', 'Ses', 'Sabahattin Ali', 1948, 'öykü', 3, 2, 'Ses (Sabahattin Ali)'),
  w('sa-kagni', 'Kağnı', 'Sabahattin Ali', 1948, 'öykü', 3, 2, 'Kağnı'),
  // Halit Ziya Uşaklıgil (öl. 1945), Mehmet Rauf (öl. 1931), Namık Kemal (öl. 1888): roman, ileri düzey
  w('hz-mai-ve-siyah', 'Mai ve Siyah', 'Halit Ziya Uşaklıgil', 1945, 'roman', 8, 3, 'Mai ve Siyah'),
  w('mr-eylul', 'Eylül', 'Mehmet Rauf', 1931, 'roman', 8, 3, 'Eylül (roman)'),
  w('nk-intibah', 'İntibah', 'Namık Kemal', 1888, 'roman', 6, 3, 'İntibah'),
  // Ziya Gökalp (öl. 1924): masallar
  w('zg-kizil-destan', 'Kızıl Destan', 'Ziya Gökalp', 1924, 'masal', 2, 1, 'Kızıl Destan'),
]);

/** Ders konuları: öğretmen anlatır, sonra okuma ödevi verir */
export const LESSON_TOPICS: readonly { readonly id: string; readonly title: string; readonly point: string }[] = Object.freeze([
  { id: 'olay', title: 'olay örgüsü', point: 'Bir hikâyede olaylar bir sırayla gelişir: başta durum tanıtılır, ortada sorun büyür, sonda çözülür.' },
  { id: 'ana-fikir', title: 'ana fikir', point: 'Ana fikir, yazarın okura asıl söylemek istediği düşüncedir; tek cümleyle söylenebilmelidir.' },
  { id: 'karakter', title: 'karakter', point: 'Karakteri yaptıklarından ve söylediklerinden tanırız; yazarın onu nasıl anlattığına bakarız.' },
  { id: 'yer-zaman', title: 'yer ve zaman', point: 'Olayın nerede ve ne zaman geçtiği, okurun olayı doğru anlaması için ipucu verir.' },
  { id: 'ozet', title: 'özet yazma', point: 'İyi bir özet başı, ortayı ve sonu kısaca anlatır; kendi yorumumuzu katmayız.' },
  { id: 'bakis', title: 'anlatıcı', point: 'Hikâyeyi kimin anlattığı önemlidir: "ben" diyen anlatıcı yalnızca kendi gördüğünü bilir.' },
]);

export const SUMMARY_PARTS = ['baş', 'orta', 'son'] as const;
export type SummaryPart = typeof SUMMARY_PARTS[number];
