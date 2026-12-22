/* Haber başlıklarını Türkçeleştirir.

   İki katman üretir:

   1. **Etiket** — başlıkta geçen coin, olay türü ve tonun
      Türkçe özeti ("SOL · stake · olumsuz"). Kalıp eşleşmesine
      dayanır, bu yüzden yanılma payı düşüktür.

   2. **Çeviri** — başlığın Türkçesi. Önce bilinen başlık
      kalıpları denenir (devrik cümle doğru kurulsun diye),
      sonra ifade ve sözcük sözlüğü uygulanır.

   Çeviri sözlük tabanlıdır: her başlıkta kusursuz olmaz.
   Bu yüzden orijinal başlık hiç atılmaz, arayüzde dokununca
   görünür. Anlamı taşıyan asıl bilgi etikettir.

   Sözlük `lexicon.js` içindedir ve `news/translate.py` aynı
   dosyayı okur; iki motor aynı sonucu verir. */

(function (root) {
    "use strict";

    function lexicon() {
        return root.SBLexicon;
    }

    /** Düzenli ifadelerde geçerli olacak biçimde kaçış. */
    function escapeRegExp(value) {
        return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    }

    /**
     * Sözcük sınırı — Türkçe harfleri tanır.
     *
     * JavaScript'in `\b` sınırı yalnızca ASCII harfleri sayar:
     * "ağ" sözcüğünde "a" ile "ğ" arasında sınır varmış gibi
     * davranır ve "a" tek başına eşleşir. Python tarafı Unicode
     * çalıştığı için iki motor ayrışır. Sınır bu yüzden açıkça
     * yazılır.
     */
    function wordPattern(key, flags) {
        return new RegExp(
            "(?<![\\p{L}\\p{N}_])" +
                escapeRegExp(key) +
                "(?![\\p{L}\\p{N}_])",
            (flags || "") + "u"
        );
    }

    /**
     * Başlıkta geçen coinler.
     *
     * Hem tam ad ("solana") hem sembol ("SOL") aranır; sembol
     * yalnızca büyük harfle ve kelime sınırında kabul edilir ki
     * sıradan bir kelime coin sanılmasın.
     */
    function detectAssets(title) {
        const found = [];
        const lower = title.toLowerCase();

        Object.keys(lexicon().assets).forEach((name) => {
            const symbol = lexicon().assets[name];

            if (found.indexOf(symbol) !== -1) return;

            if (wordPattern(name, "i").test(lower)) {
                found.push(symbol);
            }
        });

        return found;
    }

    /** Başlıktaki olay türleri. */
    function detectEvents(title) {
        const lower = " " + title.toLowerCase() + " ";
        const found = [];

        lexicon().events.forEach((event) => {
            const hit = event.any.some(
                (needle) => lower.indexOf(needle.toLowerCase()) !== -1
            );

            if (hit) found.push(event);
        });

        return found;
    }

    /**
     * Etiket: coin + olay + ton.
     *
     * Ton olayların ağırlığından çıkar; hiçbir olay tanınmazsa
     * ton belirsizdir ve etiket yalnızca coini taşır.
     */
    function label(title, baseTone) {
        const assets = detectAssets(title);
        const events = detectEvents(title);

        // Haber akışının kendi ton okuması varsa başlangıç
        // noktası odur; olaylar onu güçlendirir ya da çevirir.
        let tone = baseTone || "neutral";

        const positive = events.filter(
            (event) => event.tone === "positive"
        ).length;

        const danger = events.filter(
            (event) => event.tone === "danger"
        ).length;

        if (danger > positive) tone = "danger";
        else if (positive > danger) tone = "positive";
        else if (danger > 0) tone = "danger";

        const parts = assets.slice(0, 3).concat(
            events.slice(0, 3).map((event) => event.tag)
        );

        return {
            assets: assets,
            events: events.map((event) => event.tag),
            tone: tone,
            text: parts.join(" · "),
        };
    }

    // ----------------------------------------------------------
    // Çeviri
    // ----------------------------------------------------------

    /** Sözlükteki ifadeleri uzundan kısaya doğru uygular. */
    function applyTable(text, table) {
        const keys = Object.keys(table).sort(
            (a, b) => b.length - a.length
        );

        let output = text;

        keys.forEach((key) => {
            const target = table[key];

            const pattern = wordPattern(key, "gi");

            // Hedef metin işlev olarak verilir: içinde "$&"
            // gibi bir dizi geçse bile özel anlam kazanmaz.
            output = output.replace(pattern, () => target);
        });

        return output;
    }

    /**
     * Sözlük geçişi.
     *
     * Sıra önemlidir: önce çok kelimeli ifadeler (parçalanmasın),
     * sonra terimler, en son İngilizce artikel ve edatlar. Sona
     * bırakılmalarının nedeni "a treasury firm" gibi ifadelerin
     * önce bütün olarak yakalanabilmesi.
     */
    function gloss(text) {
        let output = applyTable(text, lexicon().phrases);

        output = applyTable(output, lexicon().words);
        output = applyTable(output, lexicon().function_words);

        return tidy(output);
    }

    /**
     * Sayı ve para birimini Türkçe yazıma çevirir.
     *
     * İngilizcede "99.4%" ve "$140", Türkçede "%99,4" ve
     * "140 dolar" olur. Ondalık ayırıcı virgüldür.
     */
    /**
     * İngilizce sayı yazımını Türkçeye çevirir: binlik ayırıcı
     * nokta, ondalık virgül ("45,000" -> "45.000", "1.2" -> "1,2").
     */
    function trNumber(value) {
        return value
            .replace(/,/g, "\u0000")
            .replace(/\./g, ",")
            .replace(/\u0000/g, ".");
    }

    function localizeNumbers(text) {
        return text
            .replace(/\$\s?([\d.,]*\d)\s?(billion|milyar|bn|b)(?![\p{L}\p{N}_])/giu, (w, n) => trNumber(n) + " milyar dolar")
            .replace(/\$\s?([\d.,]*\d)\s?(million|milyon|mn|m)(?![\p{L}\p{N}_])/giu, (w, n) => trNumber(n) + " milyon dolar")
            .replace(/\$\s?([\d.,]*\d)\s?(thousand|k)(?![\p{L}\p{N}_])/giu, (w, n) => trNumber(n) + " bin dolar")
            .replace(/\$\s?([\d.,]*\d)/g, (w, n) => trNumber(n) + " dolar")
            .replace(/(\d[\d.,]*)\s?%/g, "%$1")
            .replace(/%(\d+)\.(\d)/g, "%$1,$2");
    }

    function tidy(text) {
        // İngilizce iyelik eki atılır: "Bitcoin's quantum dilemma"
        // -> "Bitcoin kuantum ikilemi" (Türkçe tamlama gibi okunur;
        // ünlü uyumu bilinmeyen özel adlara ek uydurulmaz).
        return localizeNumbers(text.replace(/(\p{L})['’]s(?![\p{L}\p{N}_])/gu, "$1"))
            .replace(/\s+/g, " ")
            .replace(/\s+([,.;:!?])/g, "$1")
            .trim();
    }

    /**
     * Türkçe baş harf.
     *
     * "i" harfinin büyüğü "İ"dir; yerel ayara bırakılırsa iki
     * motor farklı sonuç verebilir, bu yüzden açıkça yazılır.
     */
    function capitalize(text) {
        if (!text) return text;

        const first = text.charAt(0);

        const upper = first === "i" ? "İ" : first.toUpperCase();

        return upper + text.slice(1);
    }

    /**
     * Başlığı Türkçeye çevirir.
     *
     * Önce bilinen başlık kalıpları denenir: İngilizce
     * "X plans to Y" yapısı Türkçede "X, Y planlıyor" olur ve
     * sözcük sözlüğü bunu tek başına kuramaz. Kalıp tutmazsa
     * doğrudan sözlük geçişi uygulanır.
     */
    /**
     * Fiilin Türkçe çekimi ("{2:fut}" -> "satacak"). Tabloda yoksa
     * sözlük geçişi uygulanır.
     */
    function verbForm(value, form) {
        const forms = (lexicon().verbs || {})[value.trim().toLowerCase()];

        return forms && forms[form] ? forms[form] : gloss(value);
    }

    /**
     * Bir cümleyi kalıplarla kurar. Kalıpta "{n}" grubu sözlükten
     * geçirir; "<n>" grubu bir yan cümle sayar ve kalıpları onda
     * da dener ("X after Y" -> "Y sonrası X", Y'nin içindeki
     * fiil de sona gider). Derinlik sınırlıdır.
     */
    function clause(text, depth) {
        const patterns = lexicon().patterns;

        if (depth < 3) {
            for (let index = 0; index < patterns.length; index += 1) {
                const rule = patterns[index];
                const found = text.match(new RegExp(rule.match, "i"));

                if (!found) continue;

                const built = rule.build.replace(
                    /\{(\d)(?::(\w+))?\}|<(\d)>/g,
                    (whole, glossGroup, form, clauseGroup) => {
                        if (glossGroup === undefined) {
                            return clause((found[Number(clauseGroup)] || "").trim(), depth + 1);
                        }
                        const value = found[Number(glossGroup)] || "";
                        return form ? verbForm(value, form) : gloss(value);
                    }
                );

                return tidy(built);
            }
        }

        return gloss(text);
    }

    function translate(title) {
        const source = tidy(String(title || ""));

        if (!source) return "";

        return capitalize(clause(source, 0));
    }

    /** Bir haber öğesini Türkçeleştirir; orijinali korur. */
    function localize(item) {
        if (!item || !item.title) return item;

        const tag = label(item.title, item.tone);

        return Object.assign({}, item, {
            title_tr: translate(item.title),
            title_original: item.title,
            label: tag.text,
            label_tone: tag.tone,
            assets: tag.assets,
            events: tag.events,
        });
    }

    root.SBTranslate = {
        detectAssets: detectAssets,
        label: label,
        gloss: gloss,
        translate: translate,
        localize: localize,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
