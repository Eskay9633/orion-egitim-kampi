/**
 * Kütüphane kataloğu (P23, 2026-11-30; 2026-12-30 sahibin kararı: "yalnız kendi kaynaklarımız").
 *
 * Kasabanın kütüphanesindeki eserler KASABANIN KENDİ YAZARLARININDIR; dış eser, dış yazar, dış metin yoktur.
 * Simülasyon metin tutmaz: yalnızca kimlik, ad, yazar, tür, bölüm sayısı ve düzey. Bölümlerin metnini veri
 * üretimi (Python, `orion_core/kitaplik.py`) o kasabanın kendi olay kayıtlarından kurar; lisans "orion-kendi".
 * 2026-12-30'a kadar burada kamu malı sayılan gerçek eserler vardı (Vikikaynak); kaldırıldı.
 */

export type WorkKind = 'öykü' | 'roman' | 'şiir' | 'makale' | 'masal';

export interface LibraryWork {
  readonly workId: string;
  readonly title: string;
  /** Kasabanın kurgu yazarı (gerçek kişi değil) */
  readonly author: string;
  readonly kind: WorkKind;
  /** Simülasyondaki bölüm sayısı (kısa öykülerde 1–3 parça) */
  readonly chapters: number;
  /** 1 kolay … 3 zor: öğretmen düzeye göre seçer */
  readonly level: 1 | 2 | 3;
}

const w = (
  workId: string, title: string, author: string, kind: WorkKind, chapters: number, level: 1 | 2 | 3,
): LibraryWork => Object.freeze({ workId, title, author, kind, chapters, level });

export const LIBRARY_CATALOG: readonly LibraryWork[] = Object.freeze([
  w('ky-carsi-sozu', 'Çarşıdaki Söz', 'Saniye Dereli', 'öykü', 3, 1),
  w('ky-meclis-gecesi', 'Meclis Gecesi', 'Saniye Dereli', 'öykü', 3, 2),
  w('ky-depo-kapisi', 'Depo Kapısı', 'Saniye Dereli', 'öykü', 2, 1),
  w('ky-fisilti', 'Fısıltı Sokağı', 'Nazmi Ilgaz', 'öykü', 3, 2),
  w('ky-iki-komsu', 'İki Komşu', 'Nazmi Ilgaz', 'öykü', 2, 1),
  w('ky-pazar-yeri', 'Pazar Yeri', 'Nazmi Ilgaz', 'öykü', 3, 1),
  w('ky-sahit', 'Şahit', 'Nazmi Ilgaz', 'öykü', 2, 2),
  w('ky-liman-defteri', 'Liman Defteri', 'Hülya Çamlıbel', 'roman', 3, 3),
  w('ky-sabah-toplanti', 'Sabah Toplantısı', 'Hülya Çamlıbel', 'öykü', 2, 1),
  w('ky-ozur', 'Geç Gelen Özür', 'Hülya Çamlıbel', 'öykü', 3, 2),
  w('ky-mahalle-gunlugu', 'Mahalle Günlüğü', 'Kâmil Ardıç', 'makale', 2, 2),
  w('ky-kasaba-hali', 'Kasabanın Hâli', 'Kâmil Ardıç', 'makale', 3, 3),
  w('ky-ucuncu-gun', 'Üçüncü Gün', 'Kâmil Ardıç', 'roman', 3, 3),
  w('ky-kuyu-masali', 'Kuyu Masalı', 'Feride Taşkın', 'masal', 2, 1),
  w('ky-sozun-bedeli', 'Sözün Bedeli', 'Feride Taşkın', 'masal', 3, 2),
  w('ky-son-oy', 'Son Oy', 'Feride Taşkın', 'öykü', 3, 3),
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
