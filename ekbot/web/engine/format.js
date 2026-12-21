/* Sayı biçimlendirme — Python ile aynı sonucu verir.

   Python'un "%.2f" biçimi yarıyı çift sayıya yuvarlar
   (70,5 -> 70), JavaScript'in toFixed'i sıfırdan uzağa
   (70,5 -> 71). Metinler iki motorda birebir aynı olmalı;
   bu yüzden Python davranışı burada taklit edilir. */

(function (root) {
    "use strict";

    function fixed(value, digits) {
        digits = digits || 0;

        if (!isFinite(value)) return String(value);

        const factor = Math.pow(10, digits);
        const scaled = value * factor;
        const floor = Math.floor(scaled);
        const diff = scaled - floor;

        let rounded;

        if (Math.abs(diff - 0.5) < 1e-9) {
            rounded = floor % 2 === 0 ? floor : floor + 1;
        } else {
            rounded = Math.round(scaled);
        }

        return (rounded / factor).toFixed(digits);
    }

    /** Python'un round(x, n) karşılığı: yarı çifte gider. */
    function roundTo(value, digits) {
        if (!isFinite(value)) return value;

        return Number(fixed(value, digits || 0));
    }

    /* Uyarı metnindeki fiyat: altı anlamlı basamak.

       Bu, Python'daki `:.6g` biçiminin karşılığıdır. Metinler
       `fixed(value)` ile yazılıyordu ve `fixed`in varsayılan
       basamak sayısı sıfırdır: 0,0243 "0", 1,03 "1" oluyordu.
       Yani bildirim "hedefi 0 görüldü" diyordu. Kuruşluk coinler
       ile üç haneli coinler aynı metni paylaştığı için sabit
       basamak sayısı işe yaramaz; anlamlı basamak gerekir. */
    function signalPrice(value) {
        if (!isFinite(value)) return String(value);

        if (value === 0) return "0";

        const digits = Math.max(
            0,
            6 - Math.floor(Math.log10(Math.abs(value))) - 1
        );

        // Anlamlı basamak: sondaki gereksiz sıfırlar atılır.
        let text = Math.abs(value) >= 1e21
            ? String(value)
            : value.toFixed(Math.min(20, digits));

        if (text.indexOf(".") !== -1) {
            text = text.replace(/0+$/, "").replace(/\.$/, "");
        }

        return text;
    }

    root.SBFormat = {
        fixed: fixed,
        roundTo: roundTo,
        signalPrice: signalPrice,
    };
})(typeof globalThis !== "undefined" ? globalThis : this);
