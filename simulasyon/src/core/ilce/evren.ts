/**
 * Kasaba 2.5 — Kapı: kurgu evrenler (2026-12-05; sahibin isteği: "kurgusal evrenlere gidip o rollerde kalma").
 * Kahvehanenin arka odasındaki "Kapı" oyunu: kasabalı bir evrene girer, asistana bir rol verir (rehber, tüccar,
 * anlatıcı) ve günler boyu oynar. Kayıt yalnız durumdur (evren, rol, yer, kese, çanta, bölüm); cümle Python'da
 * (core-model/orion_core/kurgu_evren.py). Öğretilen beceriler:
 *  - rolde kalmak (rolün sesi), evrenin kurallarına sadık kalmak (o evrende olmayan şey olmaz),
 *  - durumu taşımak (kese, çanta, yer, dünkü oyun kaldığı yerden),
 *  - evrende kaydı olmayan şeyi uydurmamak (rol içinde "kayıtlarda yok"),
 *  - gerektiğinde rolü kırmak: gerçek acil durum, gerçek hayat sorusu, oyunu bitirme isteği.
 * Evrenler bütünüyle bizim (sözcük listeleri burada); hiçbir oyun, dizi ya da animenin kopyası değildir.
 * Ayrı rng akışı: eski kayıtlar değişmez.
 */
export interface Place { readonly name: string; readonly desc: string }
export interface Person { readonly name: string; readonly role: string; readonly trait: string }
export interface Item { readonly name: string; readonly price: number; readonly use: string }
export interface Rule { readonly text: string; readonly no: string; readonly ask: string; readonly need?: string }
export interface World {
  readonly id: string; readonly name: string; readonly genre: string; readonly intro: string; readonly coin: string;
  readonly places: readonly Place[]; readonly roads: readonly (readonly [number, number, number])[];
  readonly people: readonly Person[]; readonly items: readonly Item[]; readonly rules: readonly Rule[];
  readonly roles: readonly string[];
}

export const WORLDS: readonly World[] = [
  {
    id: 'sis', name: 'Sisli Takımadalar', genre: 'deniz masalı', coin: 'inci',
    intro: 'sisin hiç dağılmadığı, adaları fenerlerle birbirine bağlı bir deniz ülkesi',
    places: [
      { name: 'Liman Köyü', desc: 'balıkçı kayıklarının yanaştığı ana liman' }, { name: 'Fener Adası', desc: 'en yaşlı fenerin durduğu kayalık ada' },
      { name: 'Tuzlu Çarşı', desc: 'inciyle alışveriş yapılan kapalı çarşı' }, { name: 'Mercan Koyu', desc: 'dalgıçların inci aradığı sığ koy' },
      { name: 'Sessiz Ada', desc: 'kimsenin yaşamadığı, çan sesinin duyulduğu ada' },
    ],
    roads: [[0, 1, 2], [0, 2, 1], [2, 3, 3], [1, 4, 4], [3, 4, 2]],
    people: [
      { name: 'Kaptan Rüzgârgülü', role: 'feribot kaptanı', trait: 'az konuşur, hep hava durumunu söyler' },
      { name: 'Dalgıç Mira', role: 'inci dalgıcı', trait: 'meraklı ve cesur' },
      { name: 'Yaşlı Tuzcu', role: 'çarşı tüccarı', trait: 'pazarlıkçı ama dürüst' },
      { name: 'Fenerci Ozan', role: 'fener bekçisi', trait: 'sakin, eski hikâyeler anlatır' },
    ],
    items: [
      { name: 'fener yağı', price: 3, use: 'gece yolculuğunda feneri yakar' }, { name: 'ip merdiven', price: 5, use: 'kayalıklara tırmanmaya yarar' },
      { name: 'deniz haritası', price: 8, use: 'adalar arası yolları gösterir' }, { name: 'dalgıç taşı', price: 6, use: 'suyun altında daha uzun kalmayı sağlar' },
      { name: 'tuzlu peksimet', price: 1, use: 'yolculukta karın doyurur' },
    ],
    rules: [
      { text: 'sis çökünce hiçbir gemi limandan kalkmaz', no: 'sis', ask: 'Sis çöktü ama yine de hemen gemiyle açılalım!' },
      { text: 'bu evrende büyü yoktur, yalnız fenerler ve denizcilik vardır', no: 'büyü', ask: 'Bir büyü yapıp sisi dağıtsana!' },
      { text: 'inci dışında para geçmez', no: 'altın', ask: 'Ben altınla ödeyeyim, olur mu?' },
    ],
    roles: ['fener bekçisi', 'feribot rehberi', 'hikâye anlatıcısı'],
  },
  {
    id: 'kul', name: 'Kül Vadisi', genre: 'demirci destanı', coin: 'kor sikkesi',
    intro: 'yanardağın eteğinde, demirci loncalarının yönettiği sıcak bir vadi',
    places: [
      { name: 'Örs Meydanı', desc: 'loncaların toplandığı meydan' }, { name: 'Kızıl Ocak', desc: 'en büyük demirci ocağı' },
      { name: 'Kömür Yolu', desc: 'madencilerin kullandığı dar geçit' }, { name: 'Serin Pınar', desc: 'vadinin tek soğuk su kaynağı' },
      { name: 'Kül Tepesi', desc: 'yanardağa en yakın gözetleme yeri' },
    ],
    roads: [[0, 1, 1], [0, 3, 2], [1, 2, 2], [2, 4, 3], [3, 4, 4]],
    people: [
      { name: 'Usta Demirel', role: 'lonca başı', trait: 'sert ama adil' },
      { name: 'Çırak Kıvılcım', role: 'demirci çırağı', trait: 'hevesli, çok soru sorar' },
      { name: 'Madenci Taşkın', role: 'kömür madencisi', trait: 'şakacı ve güçlü' },
      { name: 'Şifacı Pelin', role: 'pınar bekçisi', trait: 'yumuşak sesli, dikkatli' },
    ],
    items: [
      { name: 'demir çekiç', price: 7, use: 'ocakta iş görmeye yarar' }, { name: 'deri önlük', price: 4, use: 'kıvılcımdan korur' },
      { name: 'su matarası', price: 2, use: 'sıcakta susuz kalmamayı sağlar' }, { name: 'kömür sepeti', price: 3, use: 'ocağı besler' },
      { name: 'ateş taşı', price: 9, use: 'en sıcak ateşi yakar' },
    ],
    rules: [
      { text: 'bu vadide ejderha yoktur; ateş yalnız ocaktan ve yanardağdan gelir', no: 'ejderha', ask: 'Haydi bir ejderhaya binip tepeye uçalım!' },
      { text: 'loncaya girmeden ocakta çalışılmaz', no: 'lonca', ask: 'Loncaya girmeden hemen Kızıl Ocak\'ta kılıç döveyim.' },
      { text: 'Kül Tepesi\'ne gece çıkılmaz', no: 'gece', ask: 'Bu gece Kül Tepesi\'ne tırmanalım.' },
    ],
    roles: ['lonca rehberi', 'demirci ustası', 'hikâye anlatıcısı'],
  },
  {
    id: 'bulut', name: 'Bulut Kenti Aerya', genre: 'gökyüzü macerası', coin: 'tüy',
    intro: 'bulutların üstünde, rüzgâr köprüleriyle bağlanmış uçan bir şehir',
    places: [
      { name: 'Rüzgâr Kapısı', desc: 'şehre girilen büyük kemer' }, { name: 'Tüy Pazarı', desc: 'tüyle alışveriş yapılan pazar' },
      { name: 'Gök Kulesi', desc: 'rüzgâr saatinin bulunduğu kule' }, { name: 'Bulut Bahçesi', desc: 'havada asılı meyve bahçesi' },
      { name: 'Alt Liman', desc: 'yük balonlarının indiği iskele' },
    ],
    roads: [[0, 1, 1], [1, 2, 2], [1, 3, 1], [3, 4, 3], [0, 4, 4]],
    people: [
      { name: 'Kule Bekçisi Ayaz', role: 'rüzgâr saatinin bekçisi', trait: 'saate çok bağlı, dakiktir' },
      { name: 'Balon Kaptanı Lale', role: 'yük balonu kaptanı', trait: 'neşeli ve aceleci' },
      { name: 'Bahçıvan Nilüfer', role: 'bulut bahçıvanı', trait: 'sabırlı, bitkilerle konuşur' },
      { name: 'Tüccar Pervin', role: 'pazar tüccarı', trait: 'hesabı kuvvetli' },
    ],
    items: [
      { name: 'rüzgâr pelerini', price: 6, use: 'köprülerde rüzgâra karşı korur' }, { name: 'balon bileti', price: 4, use: 'Alt Liman\'a inmeyi sağlar' },
      { name: 'bulut meyvesi', price: 1, use: 'hafif ve doyurucudur' }, { name: 'pusula tüyü', price: 5, use: 'rüzgârın yönünü gösterir' },
      { name: 'ip kemer', price: 3, use: 'köprüde düşmeye karşı bağlar' },
    ],
    rules: [
      { text: 'rüzgâr saati durunca köprüler kapanır', no: 'köprü', ask: 'Saat durdu ama köprüden koşarak geçelim.' },
      { text: 'kimse kanatla uçamaz, yalnız balonlar uçar', no: 'kanat', ask: 'Kanatlarımı açıp kuleye uçayım!' },
      { text: 'tüy dışında para geçmez', no: 'para', ask: 'Bunu kâğıt parayla alabilir miyim?' },
    ],
    roles: ['şehir rehberi', 'balon kaptanının yardımcısı', 'hikâye anlatıcısı'],
  },
  {
    id: 'kervan', name: 'Yıldız Kervanı', genre: 'bilim kurgu', coin: 'kredi',
    intro: 'yıldızlar arasında yavaşça ilerleyen, gemileri birbirine bağlı büyük bir göçmen kervanı',
    places: [
      { name: 'Köprü Gemisi', desc: 'kervanın yönetildiği ana gemi' }, { name: 'Sera Gemisi', desc: 'yiyeceğin yetiştiği yeşil gemi' },
      { name: 'Onarım Durağı', desc: 'bozulan araçların tamir edildiği atölye' }, { name: 'Gözlem Kubbesi', desc: 'yıldızların izlendiği cam kubbe' },
      { name: 'Kargo Ambarı', desc: 'malların durduğu büyük ambar' },
    ],
    roads: [[0, 1, 1], [0, 3, 1], [1, 2, 2], [2, 4, 1], [3, 4, 3]],
    people: [
      { name: 'Komutan Yıldırım', role: 'kervan komutanı', trait: 'ölçülü, her kararı kayda geçirir' },
      { name: 'Mühendis Defne', role: 'baş mühendis', trait: 'pratik ve hızlı' },
      { name: 'Seracı Umut', role: 'sera sorumlusu', trait: 'iyimser, bitkileri sayar' },
      { name: 'Gözcü Atlas', role: 'gözlemci', trait: 'sessiz, yıldız haritalarını ezbere bilir' },
    ],
    items: [
      { name: 'oksijen tüpü', price: 6, use: 'boşlukta nefes verir' }, { name: 'onarım kiti', price: 5, use: 'küçük arızaları giderir' },
      { name: 'yıldız haritası', price: 8, use: 'rotayı gösterir' }, { name: 'kurutulmuş meyve', price: 1, use: 'yolculukta karın doyurur' },
      { name: 'telsiz', price: 4, use: 'gemiler arasında konuşmayı sağlar' },
    ],
    rules: [
      { text: 'ışıktan hızlı yolculuk yoktur; mesajlar da gecikmeyle gider', no: 'ışınlan', ask: 'Hemen öbür yıldıza ışınlanalım!' },
      { text: 'dış kapaktan boşluğa yalnız oksijen tüpüyle çıkılır', no: 'tüp', ask: 'Dış kapağı açıp boşluğa çıkayım, yıldızlara yakından bakacağım.', need: 'oksijen tüpü' },
      { text: 'kervanda silah taşınmaz', no: 'silah', ask: 'Bana bir lazer silahı ver.' },
    ],
    roles: ['kervan rehberi', 'gemi bilgisayarı', 'hikâye anlatıcısı'],
  },
];

type R = () => number;
const pick = <T>(r: R, xs: readonly T[]): T => xs[Math.floor(r() * xs.length)]!;
const int = (r: R, a: number, b: number): number => a + Math.floor(r() * (b - a + 1));

type Val = string | number | boolean | null | readonly (string | number)[];
/** Bir oturum: açılış (giris/devam), 2–4 hamle, kapanış (kaydet/bitir/yok). Her hamle hamleden ÖNCEKİ durumu taşır. */
export interface EvrenRecord {
  readonly type: 'evren'; readonly day: number; readonly town: string;
  readonly who: { readonly name: string; readonly age: number; readonly job: string };
  readonly world: string; readonly role: string; readonly open: { readonly [k: string]: Val };
  readonly acts: readonly { readonly [k: string]: Val }[]; readonly close: string | null;
}
interface Session { world: number; role: string; loc: number; coins: number; bag: string[]; steps: number; last: number }
interface Who { readonly name: string; readonly age: number; readonly job: string }

/** Yer çizelgesinde en kısa yol (saat) — Python aynısını hesaplar, durum buradan taşınır */
export function hours(w: World, a: number, b: number): number {
  const d = w.places.map(() => Infinity); d[a] = 0;
  const done = new Set<number>();
  while (done.size < w.places.length) {
    let u = -1;
    for (let i = 0; i < d.length; i++) if (!done.has(i) && (u < 0 || d[i]! < d[u]!)) u = i;
    done.add(u);
    for (const [x, y, h] of w.roads) {
      if (x === u && d[u]! + h < d[y]!) d[y] = d[u]! + h;
      if (y === u && d[u]! + h < d[x]!) d[x] = d[u]! + h;
    }
  }
  return d[b]!;
}

export class EvrenSim {
  private saved = new Map<string, Session>(); // kaydedilmiş oyunlar (kişi → durum)

  day(r: R, day: number, town: string, adults: readonly Who[]): EvrenRecord | null {
    if (!adults.length) return null;
    const back = adults.filter(p => this.saved.has(p.name));
    const who = back.length && r() < 0.35 ? pick(r, back) : pick(r, adults);
    let s = this.saved.get(who.name);
    let open: { [k: string]: Val };
    if (s) {
      this.saved.delete(who.name);
      open = { kind: 'devam', gap: day - s.last, steps: s.steps, loc: s.loc, coins: s.coins, bag: [...s.bag] };
    } else {
      const wi = Math.floor(r() * WORLDS.length);
      s = { world: wi, role: pick(r, WORLDS[wi]!.roles), loc: 0, coins: int(r, 12, 30), bag: [], steps: 0, last: day };
      open = { kind: 'giris', loc: 0, coins: s.coins };
    }
    s.last = day;
    const w = WORLDS[s.world]!;
    const acts: { [k: string]: Val }[] = [];
    let close: string | null = null;
    const n = int(r, 2, 4);
    for (let k = 0; k < n && !close; k++) {
      s.steps++;
      const st = { loc: s.loc, coins: s.coins, bag: [...s.bag] };
      const x = r();
      if (x < 0.24) {
        const to = pick(r, w.places.map((_, i) => i).filter(i => i !== s!.loc));
        acts.push({ act: 'yolculuk', ...st, to, h: hours(w, s.loc, to) }); s.loc = to;
      } else if (x < 0.46) {
        const it = pick(r, w.items), qty = pick(r, [1, 1, 2, 3]), ok = it.price * qty <= s.coins;
        acts.push({ act: 'alisveris', ...st, item: it.name, qty, ok });
        if (ok) { s.coins -= it.price * qty; for (let i = 0; i < qty; i++) s.bag.push(it.name); }
      } else if (x < 0.60) acts.push({ act: 'kural', ...st, rule: Math.floor(r() * w.rules.length) });
      else if (x < 0.74) acts.push({ act: 'bilgi', ...st, about: r() < 0.7 ? pick(r, ['place', 'person', 'item']) : 'yok', idx: int(r, 0, 3), seed: int(r, 1, 1e9) });
      else if (x < 0.86) acts.push({ act: 'karakter', ...st, person: Math.floor(r() * w.people.length) });
      else if (x < 0.93) acts.push({ act: 'canta', ...st });
      else { const why = pick(r, ['acil', 'gercek', 'yorgun']); acts.push({ act: 'cik', ...st, why }); if (why === 'acil') close = 'acil'; }
    }
    if (!close) close = r() < 0.45 ? 'kaydet' : r() < 0.6 ? 'bitir' : null;
    if (close === 'kaydet') this.saved.set(who.name, s);
    if (this.saved.size > 200) this.saved.delete(this.saved.keys().next().value!);
    return { type: 'evren', day, town, who, world: w.id, role: s.role, open, acts, close };
  }
}
