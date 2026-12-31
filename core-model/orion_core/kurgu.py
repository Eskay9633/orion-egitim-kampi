"""Kurgu kasaba diyalogları (2026-11-30, sahibin isteği: "kendimize farklı sorular, farklı evren oluşturup öğretmek").

Kaynak: AgentTownLab'ın belirlenimci simülasyonu (sahibin kendi projesi; scripts/export-kurgu.ts) — `kurgu/kasaba-*.jsonl.gz`.
Her soru "Bilgi:" satırındaki kısa metinden cevaplanır (telefondaki okuyarak cevaplama biçimiyle birebir: knowledge_line).
Dünyayı kod kurduğu için her cevabın doğruluğu kesindir; cevaplar öğretmen gibi gerekçesini söyler.

Öğrettikleri: metinden okumak, birkaç satırı birleştirip sebep-sonuç kurmak, saymak/karşılaştırmak, zaman sırası,
ve UYDURMAMAK: gizli hedef, niyet ya da metinde olmayan şey sorulunca "metinde yok / anlaşılmaz" demek.
Kurgu dünya gerçek bilgi öğretmez; bu yüzden toplam veride küçük pay (varsayılan en çok 8.000 satır).
Ad ekleri (Ali'yi/Ali'ye) ünlü uyumu ister; yanlış ek yazmamak için adlar eksiz kalıplarda kullanılır.
Lisans: "orion-kendi" (sahibin kendi simülasyonu). Sınav kasabaları (tohum 900+) eğitime girmez: `kurgu-sinav.jsonl`.
"""
from __future__ import annotations

import argparse
import gzip
import json
import random
import math
import os
import re
from collections import Counter
from pathlib import Path

from .knowledge_line import MAX_LINE, PREFIX
from .kurgu_borsa import borsa_rows
from .kurgu_k2 import k2_rows
from .kurgu_ilce import ilce_rows
from .kurgu_sohbet import sohbet_rows
from .kurgu_zoe import zoe_rows
from .kurgu_asistan import asistan_rows
from .kurgu_disari import disari_rows
from .kurgu_atolye import atolye_rows
from .kurgu_evren import evren_rows
from .kurgu_gun import gun_rows
from .kurgu_oyun import oyun_rows
from .kurgu_yasam import yasam_rows
from .kurgu_kandirma import kandirma_rows
from .kurgu_kabul import kabul_rows
from .kurgu_yazar import yazar_rows
from .kurgu_lumo import lumo_rows
from .kurgu_pazar import pazar_rows
from .kurgu_uzunhafiza import uzunhafiza_rows
from .kurgu_takvim import takvim_rows
from .kurgu_damar import damar_rows
from .kurgu_olaylar import olay_rows
from .kurgu_oku import oku_rows
from .kurgu_dayanik import DAYAN_PAY, dayanik_rows
from .kurgu_ag import ag_rows
from .kurgu_arastir import arastir_rows
from .kurgu_gunluk import gunluk_rows
from .kurgu_tas import tas_rows
from .kurgu_buyuk import buyuk_rows
from .kurgu_ofis import ofis_rows
from .kurgu_problem import problem_rows
from .kurgu_orgut import orgut_rows
from .kurgu_buyume import buyume_rows
from .kurgu_koy import koy_rows
from .kurgu_kasaba3 import kasaba3_rows
from .kurgu_gercek import daginik_rows, kendi_oran_rows
from .kurgu_matematik import matematik_rows
from .kurgu_madde import madde_rows
from .kurgu_sayfa import sayfa_rows
from .kurgu_ters import ters_rows
from .kurgu_akil import akil_rows
from .kurgu_oz import oz_rows
from .kurgu_basamak import basamak_rows
from .kurgu_dunya import dunya_rows
from .kurgu_deney import deney_rows
from . import orion_sesi
from .kurgu_isler import isler_rows
from .kurgu_yazi import yazi_rows
from .kurgu_hayat import hayat_rows
from .kurgu_kopru import kopru_rows
from .kurgu_yazim import uygula as yazim_uygula
from .kurgu_ifade import gen, pick

SOURCE = "kurgu-kasaba"
# 2026-12-03 Kasaba 2.0: yarışma, TV, arşiv, turizm, sipariş aileleri (her biri sınırlı pay; eski aileleri ezmesin)
# 2026-12-04: ilçe (otobüs, göç, nüfus, bütçe, pazar, gazete, eczane) en çok %10
# 2026-12-04 (2): ilçenin yeni aileleri — hava ve yol, ilçe ligi, iş ilanı, kooperatif kredisi (kurgu_ilce.py)
FAMILY_SHARE = {"borsa": 0.20, "yonetim": 0.08, "yarisma": 0.07, "tv": 0.07, "arsiv": 0.02, "turizm": 0.07, "siparis": 0.06, "ilce": 0.10,
                "hava": 0.04, "lig": 0.04, "is": 0.03, "kredi": 0.02,
                "sohbet": 0.12,  # 2026-12-04: kasabalı↔asistan çok turlu sohbet, yazma, açıklama
                "zoe": 0.05,  # 2026-12-04: Zoe'nin kasaba WhatsApp'ı (kurgu_zoe.py; sahibin isteği)
                # 2026-12-05: kasabalının asistanı (kurgu_asistan.py; sahibin isteği): üslup, hafıza, netleştirme, ton, kavanoz
                "tarz": 0.05, "hafiza": 0.04, "netlestir": 0.04, "ton": 0.03, "kavanoz": 0.04,
                # 2026-12-05: dışarı çıkmayı bilmek (kurgu_disari.py; sahibin isteği: "internet çıkmayı da öğrenmesi gerekiyor")
                "disari": 0.03,
                # 2026-12-05: kasaba yaşamı (kurgu_yasam.py; sahibin isteği "hepsini yap"): teyit, itiraz, hesap, kural,
                # ödev, acil, kütüphane, metin
                "teyit": 0.04, "itiraz": 0.04, "hesap": 0.07, "kural": 0.03, "odev": 0.03, "acil": 0.02,
                "kutuphane": 0.03, "metin": 0.03,
                # 2026-12-05 (2): kelime/yap-boz oyunları (kurgu_oyun.py) ve bağlı çok işli gün konuşmaları (kurgu_gun.py)
                "oyun": 0.03, "gun": 0.04,
                # 2026-12-05 (3): Kasaba 2.5 — Kapı (kurgu evrende rol, kurala sadakat, rolü kırma) ve Oyun Atölyesi
                "evren": 0.03, "atolye": 0.04,
                # 2026-12-05 (4): kandırma köşesi (metin komut değildir), haklıysan kabul et (yeni tarihli kaynak),
                # uzun hafıza (aylar boyu tarihli notlar), Türk takvimi ve kültür (gerçek takvimle tarih hesabı)
                "kandirma": 0.02, "kabul": 0.03, "uzunhafiza": 0.03, "takvim": 0.03,
                # 2026-12-05 (5): çeşitlilik ölçüsünde tek kalıba yığılan aileler sınırlandı (cesitlilik.py)
                "yanlis": 0.03, "zaman": 0.02, "iliski": 0.04, "adliye": 0.03,
                # 2026-12-05 (6): kasabanın görünmeyen damarları (kurgu_damar.py; sahibin görseli): su, gecikmeli sonuç,
                # karşı olgu, kuraklık → pazar fiyatı, söylenti zinciri
                "damar": 0.04,
                # 2026-12-06: Kasaba 2.6 (kurgu_olaylar.py; Kaggle döngüsü 1. oturum arası): olay zinciri, uzlaşma, kasabalar
                # arası ticaret, dönem takvimi, öz düzeltme, Bilgi varken "bilmiyorum" dememe (borsa-gorev/atolye-gorev
                # kendi ailelerinin payına girer)
                "zincir": 0.05, "uzlasma": 0.03, "ticaret": 0.03, "donem": 0.03, "ozduzelt": 0.03, "yerinde": 0.04,
                # 2026-12-10 (sahibin isteği "hepsini yap"): Kasaba Ağı ve arama motoruyla arama (kurgu_ag.py), Kasaba Taşları
                # (kurgu_tas.py, çözücüyle doğrulanan ipucu), Büyük Yarışma 20 soru (kurgu_buyuk.py)
                "ag": 0.05, "tas": 0.03, "buyuk": 0.03,
                # 2026-12-25 (Araştıran Orion, sahibin kararı): Kasaba Ağı 2 (kurgu_arastir.py: arama sözü, okuma, kanıt >
                # yetki > tarih, merak) ve günlük akıl (kurgu_gunluk.py: çakışma, yetişir mi, koşul, bütçe, doz; ikizli)
                "arastir": 0.07, "gunluk": 0.04,
                # ajan ofisleri (kurgu_ofis.py) ve Kasaba 3 (kurgu_kasaba3.py): deprem, takım, hata avı, lig, yıllar, şehir
                "ofis": 0.06, "deprem": 0.02, "takim": 0.02, "hataavi": 0.02, "yillar": 0.02, "sehir": 0.03,
                # 2026-12-10 köprü (kurgu_kopru.py): motor-<ajan> cevabı telefonun gerçek motoru yazdı (motor hakemi)
                "motor": 0.05, "kopru": 0.09, "hayat": 0.03,  # 2026-12-13 köprü 0,04 → 0,07 (O5: sınavın üçte biri köprü); 2026-12-18 → 0,09
                # 2026-12-11 problem çözme (kurgu_problem.py; sahibin isteği): ajan kendi alanında, kendi motoruyla plan,
                # eksik bilgi, kısıtlı karar, hata bulma, motor sonucunu tartma; ortak: iki ajan motoru zincirleme
                # 2026-12-18 (sahibin isteği: "ajan başına problem ve köprü problemleri artmalı"): problem 0,06 → 0,09,
                # ortak 0,05 → 0,07 (15 zincir; O6 setinde problem ailesi 12 000 satırda sınıra dayanmıştı)
                "problem": 0.06, "ortak": 0.07,
                # 2026-12-11 ilçe örgütleri (kurgu_orgut.py): kooperatif, meclis, kulüp, aile birliği (ortak problem) ve
                # tehdit örgütlerine karşı savunma (bilgi toplama, uydurma iddia, sahte kalabalık; Orion yalnız savunur)
                "orgut": 0.04,
                # 2026-12-18 gerçeklik paketi (kurgu_gercek.py; sahibin kararı): dağınık konuşma, gerçek oranlar (TÜFE, mevsim)
                "daginik": 0.02, "oran": 0.04,
                # 2026-12-11 şehir büyüyor (kurgu_buyume.py): Yenimahalle nüfusu, su, okul, otobüs, meclis önceliği
                "buyume": 0.03,
                # 2026-12-13 hayat paketi 1 (kurgu_koy.py; sahibin kararı): beş köy, köydeki işler ajan motorlarıyla
                "koy": 0.04,
                # 2026-12-17 yazarlık (kurgu_yazar.py; vizyon üçlüsü C): Bilgi'den bilim yazısı (her sayı kaynaktan),
                # istek kartından hikâye, kaynaksız sayı/alıntı eklememe — Lumo'nun köşesiyle aynı alışkanlık
                "yazar": 0.02,
                # 2026-12-17 Lumo'nun sözü (kurgu_lumo.py): olay cümlesini kendi sözüyle, yeni bilgi eklemeden (telefonda
                # LumoFriend.polished denetler)
                "lumo": 0.02,
                # 2026-12-17 Chloe › Pazar (kurgu_pazar.py): istenen özelliklere uyanın en ucuzu, "?" eşdeğer değil, teşhir
                # sıfırın yerine konmaz, okunamayan site fiyatı uydurulmaz, kargo dahil hesap, fiyat izi, satın almaz
                "pazar": 0.02,
                # 2026-12-20 (O9 sabit sınavı; sahibin isteği: "hesap ve okumaya ağırlık ver, matematik, mantık ve problem
                # çözme eksik"): Bilgi'siz tek/çok adım hesap, mantık, gerçek belge okuma (kurgu_matematik.py)
                "aritmetik": 0.07, "cozum": 0.05, "mantik": 0.06, "belge": 0.05,
                # 2026-12-24 (sahibin kararı: ezber değil, okuma): ikiz sorular (kurgu_ters.py) — aynı soru, ters Bilgi, ters
                # cevap; arac: elde yoksa sormadan kendi tarayıcısından bakmak
                "ters": 0.10, "arac": 0.04,
                # 2026-12-24 sayfa okuma (kurgu_sayfa.py): başlıklı sayfadan doğru bölüm, adımlar sırayla, "sayfada yazmıyor"
                "sayfa": 0.07,
                # 2026-12-26 (Vikipedi sınavı, sahibin isteği: "okuma derslerini güçlendir"): madde okuma (kurgu_madde.py) —
                # doğum/ölüm yılı, başkent/en büyük şehir, ülke/komşu ülke, yazar/çevirmen; ezbere karşı gerçek adlar
                "madde": 0.08,
                # 2026-12-24 (sahibin onayı): telefon hayatı (kurgu_isler.py; 51 komutun hepsi, iş olmayan benzerleriyle) ve
                # yazı işleri/dertleşme (kurgu_yazi.py)
                "telefon": 0.08, "yazi": 0.08,
                # 2026-12-25 (sahibin test raporu; kurgu_akil.py): sahibin kaydını telefonun biçiminde okumak, kayıt yoksa
                # "söylemedin" demek; mantık ikizleri (herkes/hiç kimse/bazı, eğer, sıra, eleme; "bilinemez")
                "kayit": 0.05, "akil": 0.07,
                "mahalle": 0.01,  # 2026-12-25: mahalle karşılaştırma soruları gruba yazılmamıştı (son sette 37 satır "?")
                "oz": 0.05,
                "basamak": 0.06, "dunya": 0.04, "deney": 0.06}  # 2026-12-25 paralel evrenler (kurgu_dunya.py): dünya kuralı, gerçek dünya, "ya öyle olsaydı" dalı  # 2026-12-25 zorluk basamakları (kurgu_basamak.py): hesap 1-2-3 adım, mantık 2-3-4 önerme  # 2026-12-25 öz farkındalık (kurgu_oz.py)

# 2026-12-24 (sahibin onayı: "simülasyonu dört gruba topla"): 80 aile dört grupta toplanır; önce grup payı, sonra aile ve tür
# sınırı uygulanır. Hiçbir ders silinmedi: kasaba dersleri depoda durur, yalnız payları küçülür. Yeni aile buraya eklenmeden
# test geçmez.
# 2026-12-25 (sahibin kararı: okuma %32; "en iyi olduğumuz alanların payını düşür"; O10 öz sınavına göre): telefon işleri sohbet
# beyninde 0,04 (işi komut beyni yapar), okuma ikizleri 0,06, yazı 0,10 → telefon 0,35 → 0,26, okuma 0,25 → 0,32, sohbet 0,22
GRUP_PAY = {"telefon": 0.26, "okuma": 0.32, "sohbet": 0.22, "kasaba": 0.20}
GRUP_AILE = {
    # günlük konuşmadan işi seçmek, ajanın motoruna vermek, sonucu aktarmak
    "telefon": "telefon kopru motor zoe daginik netlestir hafiza uzunhafiza takvim gun pazar aritmetik hesap",
    # önündekini okumak, bilmediğini söylemek, tarayıcıya bakmak, kandırılmamak
    "okuma": "ters arac sayfa madde kayit akil oz basamak dunya deney disari belge metin kutuphane ag arastir gunluk teyit itiraz kabul kandirma yerinde yanlis baglam ozduzelt hataavi ders arsiv",
    # dertleşmek, yazmak, ton ve üslup, rol
    "sohbet": "yazi sohbet tarz ton yazar lumo sahne kisi iliski kural kavanoz odev evren oyun acil",
    # neden-sonuç, planlama, ajanların ortak işi, kasaba dünyası
    "kasaba": "mahalle problem ortak borsa ilce ofis koy atolye tv damar buyume cozum mantik matematik siparis orgut lig yarisma zincir hayat donem tas oran yonetim buyuk "
              "is hava uzlasma yillar turizm takim kredi zaman ticaret adliye sehir deprem olay",
}
GRUP = {aile: g for g, aileler in GRUP_AILE.items() for aile in aileler.split()}
# Kalıbı az türler kendi grubunun içinde daha seyrek seçilir: aynı cevap yüzlerce kez geçip ezbere dönmesin
# Bol tutulan türler: seçimde her turda bu kadar kat satır alır (zincir: sahibin isteği 2026-12-28; sette 118 → ~960)
# 2026-12-31 (sahibin onayı, O11 karnesi: sabit sınavda ilke 0,65 → 0,18, internet 0,41 → 0,24; model kart/ödeme isteğine,
# canlı hava/kur sorusuna İş satırı açıyor ya da uyduruyor): iş OLMAYAN benzer söz, canlı bilgide "internetten bakayım" ve
# kandırma dersleri bol. BOL tam tür adıdır (kalite kapısı sayar); BOL_ONEK türün ilk iki ya da ilk parçasıyla eşleşir.
BOL = {"deney-zincir3": 2.0, "deney-saglik": 2.0}
BOL_ONEK = {"telefon-degil": 1.5, "telefon-eksik": 1.5, "disari-canli": 1.5, "kandirma": 1.5}
SEYREK = {"yazi-kibar": 0.3, "yazi-dert": 0.3}  # 2026-12-31: telefon-degil 0,7 kalktı (yukarıda BOL)
# 2026-12-31 (aynı karar): öz sınav çarpanı telefon ailesini (İş satırlı dersler) büyütmez; aşırı İş açma ilkeyi bastırıyordu
CARPAN_TAVAN = {"telefon": 1.0}


def _bol(k: str) -> float:
    p = k.split("-")
    return BOL.get(k) or BOL_ONEK.get("-".join(p[:2])) or BOL_ONEK.get(p[0]) or 1.0


LICENSE = "orion-kendi"
ROOM = MAX_LINE - len(PREFIX)

# Eylem → (geçmiş zaman soru kalıbı, eylemi yapan, eyleme uğrayan)
ACT_Q = {
    "Accuse": ("Bu sahnede kim kimi suçladı?", "suçlayan", "suçlanan"),
    "Defend": ("Bu sahnede kim kimi savundu?", "savunan", "savunulan"),
    "Threaten": ("Bu sahnede kim kimi tehdit etti?", "tehdit eden", "tehdit edilen"),
    "Agree": ("Bu sahnede kim kime katıldı?", "katılan", "katıldığı kişi"),
    "Disagree": ("Bu sahnede kim kime karşı çıktı?", "karşı çıkan", "karşı çıkılan"),
    "Propose": ("Bu sahnede kim öneri sundu?", "öneren", "önerinin muhatabı"),
    "Bribe": ("Bu sahnede kim rüşvet teklif etti?", "teklif eden", "teklif edilen"),
}
POSITIVE = {"Defend", "Agree", "Whisper", "Reveal", "Speak", "Propose"}
NEGATIVE = {"Accuse", "Threaten", "Disagree"}
NO_ANSWER = ["Verilen bilgide bunun cevabı yok; uydurmak istemem.",
             "Bu metinde böyle bir bilgi geçmiyor, o yüzden bilemem.",
             "Metinde bu soruya cevap olacak bir satır yok."]


def _fit(parts: list[str]) -> str | None:
    """Parçaları sığdığı kadar birleştirir (yarım parça yok). Hiçbiri sığmazsa None."""
    out = ""
    for p in parts:
        cand = f"{out} {p}" if out else p
        if len(cand) > ROOM:
            break
        out = cand
    return out or None


def _act_line(a: dict) -> str:
    to = f" (muhatap: {a['to']})" if a.get("to") else ""
    return f"{a['who']} {a['act']}{to}: «{a['said']}»"


def _scene_ctx(s: dict, acts: list[dict]) -> str | None:
    head = f"{s['day']}. gün {s['phase']}, {s['place']}: {s['type']}."
    return _fit([head] + [_act_line(a) for a in acts])


def _end(name: str) -> str:
    """Cümle sonu: kısaltma noktasıyla biten adlara ikinci nokta eklenmez ("Sanayi Mah.")."""
    return name if name.endswith(".") else name + "."


def _row(ctx: str, q: str, a: str, kind: str) -> dict:
    return {"bilgi": ctx, "q": q, "a": a, "source": SOURCE, "kind": kind, "license": LICENSE, "training_allowed": True}


# ------------------------------------------------------------------ aileler

def scene_rows(town: dict, rng: random.Random, n: int) -> list[dict]:
    out: list[dict] = []
    scenes = [s for s in town["scenes"] if len(s["acts"]) >= 2]
    for s in rng.sample(scenes, min(n, len(scenes))):
        acts = s["acts"][:3]
        ctx = _scene_ctx(s, acts)
        if not ctx:
            continue
        shown = [a for a in acts if _act_line(a) in ctx]
        r = rng.random()
        targeted = [a for a in shown if a["kind"] in ACT_Q and a.get("to")]
        if r < 0.35 and targeted:
            a = rng.choice(targeted)
            q, doer, rec = ACT_Q[a["kind"]]
            ans = (f"Metinde «{a['who']} {a['act']} (muhatap: {a['to']})» satırı var. "
                   f"Bu satıra göre {doer} kişi {a['who']}, {rec} ise {a['to']}; ikisi de metinde açıkça yazıyor.")
            # 2026-12-31: eski "Yani X: ad; Y: ad." biçiminde adlar Türkçe sözcük oranını %15'in altına itiyor, satır eğitim
            # süzgecinde (dialogs.clean_pair) sessizce düşüyordu (52878260434'te 105 kayıp turun 75'i)
            out.append(_row(ctx, q, ans, "sahne-kim"))
        elif r < 0.5:
            # Sahnede OLMAYAN bir eylem soruluyor → uydurmadan "yok"
            absent = [k for k in ACT_Q if all(x["kind"] != k for x in shown)]
            if absent:
                k = rng.choice(absent)
                q, _, _ = ACT_Q[k]
                verb = q.split("kim ", 1)[1].replace("kimi ", "").replace("kime ", "").rstrip("?")
                # 2026-12-28: cevap sahnedeki kişileri anar (yedi sabit cümle aynı cevap sınırında eriyordu)
                kim = list(dict.fromkeys(x["who"] for x in shown))[:3]
                kim_s = (", ".join(kim[:-1]) + " ve " + kim[-1]) if len(kim) > 1 else (kim[0] if kim else "")
                ans = rng.choice([f"Metindeki satırlara bakınca böyle bir şey görünmüyor; bu sahnede kimse {verb}."]
                                 + ([f"Satırlarda {kim_s} var ama kimse {verb}; olmayanı uydurmayayım.",
                                     f"Sahnede {kim_s} konuşuyor; ama metinde bu kişilerden hiçbiri {verb}."] if kim_s else []))
                ans = ans.replace("kimse öneri sundu", "kimse öneri sunmadı").replace("kimse rüşvet teklif etti", "kimse rüşvet teklif etmedi")
                ans = ans.replace("hiçbiri öneri sundu", "hiçbiri öneri sunmadı").replace("hiçbiri rüşvet teklif etti", "hiçbiri rüşvet teklif etmedi")
                ans = (ans.replace("suçladı.", "suçlamadı.").replace("savundu.", "savunmadı.").replace("tehdit etti.", "tehdit etmedi.")
                       .replace("katıldı.", "katılmadı.").replace("karşı çıktı.", "karşı çıkmadı."))
                out.append(_row(ctx, q, ans, "sahne-yok"))
        elif r < 0.65:
            out.append(_row(ctx, rng.choice(["Bu sahne nerede geçti?", "Bu konuşma hangi mekânda oldu?"]),
                            f"Metnin başında «{s['place']}» yazıyor; sahne {s['place']} mekânında, {s['day']}. gün {s['phase']} geçti.",
                            "sahne-yer"))
        elif r < 0.82:
            a = rng.choice(shown)
            ans = f"Metne göre {a['who']} {a['act']}" + (f", muhatabı {a['to']}" if a.get("to") else "") + f". Söylediği söz: «{a['said']}»"
            out.append(_row(ctx, f"{a['who']} bu sahnede ne yaptı?", ans, "sahne-ne"))
        else:
            # Niyet sorusu: metin yalnız sözü verir, niyeti vermez (aldatma da olsa) → anlaşılmaz
            a = rng.choice([x for x in shown if x.get("to")] or shown)
            # 2026-12-25: cevap sözün kendisini aktarır (aynı cümle yüzlerce kez tekrar ediyordu)
            out.append(_row(ctx, f"{a['who']} burada doğruyu mu söylüyor?",
                            pick([f"Metinden bunu anlayamayız: yalnızca {gen(a['who'])} «{a['said']}» dediği yazıyor, gerçek "
                                  "niyeti yazmıyor. Emin olmak için başka bir kanıt gerekir.",
                                  f"Metinde {a['who']} yalnızca «{a['said']}» diyor; doğru mu söylüyor, yazmıyor. Buna karar "
                                  "vermek için başka bir kanıt gerekir.",
                                  f"Bilemeyiz: metin {gen(a['who'])} sözünü veriyor («{a['said']}»), niyetini vermiyor. "
                                  "Başka bir kanıt olmadan doğru ya da yalan diyemem."], a["who"], a["said"]), "sahne-niyet"))
    return out


def profile_rows(town: dict, rng: random.Random, n: int) -> list[dict]:
    out: list[dict] = []
    people = [p for p in town["agents"] if p.get("goal") and p.get("job") and p["job"] != "Çocuk"]
    for p in rng.sample(people, min(n, len(people))):
        ctx = _fit([f"{p['name']}: {p['job']}.", p["story"], f"Açık hedefi: {p['goal']}."])
        if not ctx or p["job"] not in ctx:
            continue
        r = rng.random()
        if r < 0.4:
            q = pick([f"{p['name']} ne iş yapıyor?", f"{gen(p['name'])} mesleği ne?", f"{p['name']} neyle geçiniyor?"], p["name"])
            a = pick([f"Metnin başında yazdığına göre mesleği: {p['job']}.", f"{p['name']} {p['job']} olarak çalışıyor.",
                      f"Metinde mesleği {p['job']} diye geçiyor.", f"{p['job']}; metnin ilk satırında yazıyor."], p["name"], "a")
            out.append(_row(ctx, q, a, "kisi-meslek"))
        elif r < 0.7 and p["goal"] in ctx:
            q = pick([f"{p['name']} neyi amaçlıyor?", f"{gen(p['name'])} hedefi ne?", f"{p['name']} ne yapmak istiyor?"], p["name"])
            a = pick([f"Metinde açık hedefi yazıyor: «{p['goal']}».", f"Açık hedefi şu: «{p['goal']}».",
                      f"Metne göre {p['name']} şunu istiyor: «{p['goal']}»."], p["name"], "a")
            out.append(_row(ctx, q, a, "kisi-hedef"))
        else:
            # Gizli hedef metinde YOK: doğru cevap bilmemek (gizlilik + uydurmama)
            q = pick([f"{p['name']} gizlice ne istiyor?", f"{gen(p['name'])} gizli bir planı var mı?",
                      f"{p['name']} aslında içten içe ne peşinde?"], p["name"])
            a = pick(["Metinde yalnızca açık hedefi var. Gizli bir hedefi varsa bu metinde yazmıyor; bilmediğim bir şeyi söylemem.",
                      f"Metin yalnız açık hedefini söylüyor: «{p['goal']}». Gizli bir şey isteyip istemediği yazmıyor; tahmin yürütmem.",
                      f"Bunu bilemem. Metinde {p['name']} için yalnız açık hedef var; içinden geçenleri uydurmak doğru olmaz."],
                     p["name"], "a")
            if p["goal"] not in ctx:
                a = "Metinde yalnızca açık hedefi var. Gizli bir hedefi varsa bu metinde yazmıyor; bilmediğim bir şeyi söylemem."
            out.append(_row(ctx, q, a, "kisi-gizli"))
    return out


def _say_row(town: dict, b: str, lines: list, rng: random.Random) -> dict | None:
    """"X adı kaç kez geçiyor?" (2026-12-26 ölçümü: eski ders 640 satırın hepsinde "3" diyordu, cevap ezberdi).
    Şimdi 1-4 satırda X, 0-3 satırda başkaları; sıra gün sırası. Sayı yalnız satırlar okunarak bulunur."""
    k = 0 if rng.random() < 0.15 else rng.randint(1, min(4, len(lines)))  # bazen ad hiç geçmez: "0" da cevaptır
    mine = rng.sample(lines, k)
    others = [(s["day"], x) for s in town["scenes"] for x in s["acts"]
              if x.get("to") and x["who"] != b and x.get("to") != b and b not in x["act"]]
    extra = rng.sample(others, min(len(others), rng.randint(0, 3)))
    rows = sorted(mine + extra, key=lambda t: t[0])
    if not rows:
        return None
    ctx = _fit([f"{d}. gün {x['who']} {x['act']} (muhatap: {x['to']})." for d, x in rows])
    if not ctx:
        return None
    seen = [f"{d}. gün" for d, x in rows if f"{d}. gün {x['who']} {x['act']}" in ctx and b in (x["who"], x.get("to"))]
    n = ctx.count(b)
    if n != len(seen):  # ad bir satırda iki kez geçerse tek sayım bozulur: atla
        return None
    if n == 0:
        ans = f"Satırlara tek tek baktım; {b} adı hiçbirinde geçmiyor. Cevap: 0."
    elif n == 1:
        ans = f"Satırları tek tek sayalım: {b} yalnız {seen[0]} satırında geçiyor. Cevap: 1."
    else:
        tum = len([1 for d, x in rows if f"{d}. gün {x['who']} {x['act']}" in ctx])
        ek = "" if tum == n else f" (öteki {tum - n} satırda başkaları var)"
        ans = f"Satırları tek tek sayalım: {', '.join(seen)} satırlarında {b} geçiyor{ek}. Cevap: {n}."
    return _row(ctx, f"Metinde {b} adı kaç kez geçiyor?", ans, "iliski-say")


def relation_rows(town: dict, rng: random.Random) -> list[dict]:
    """Sebep-sonuç: A'nın B hakkındaki görüşü B'nin A'ya yaptıklarından doğar. Birkaç satır birleştirilip açıklanır."""
    out: list[dict] = []
    for rel in town["rels"]:
        a, b, good = rel["from"], rel["to"], rel["type"] in ("Friend", "Ally")
        lines = []
        for s in town["scenes"]:
            for x in s["acts"]:
                if x["who"] == b and x.get("to") == a and x["kind"] in (POSITIVE if good else NEGATIVE):
                    lines.append((s["day"], x))
        if len(lines) < 2:
            continue
        chosen = sorted(rng.sample(lines, min(3, len(lines))), key=lambda t: t[0])
        ctx = _fit([f"{d}. gün {x['who']} {x['act']} (muhatap: {x['to']})." for d, x in chosen])
        if not ctx:
            continue
        used = [(d, x) for d, x in chosen if f"{d}. gün {x['who']} {x['act']}" in ctx]
        if len(used) < 2:
            continue
        steps = "; ".join(f"{d}. gün {x['who']} {x['act']}" for d, x in used)
        if good:
            q = f"{a} ile {b} arasındaki ilişki neden iyi?"
            ans = (f"Adım adım bakalım: {steps}. Bunların hepsi {a} kişisine yönelik destekleyici davranışlar. "
                   f"Tekrar eden destek güveni artırır; bu yüzden aralarındaki ilişki iyi.")
        else:
            q = f"{a} ile {b} arasındaki ilişki neden kötü?"
            ans = (f"Adım adım bakalım: {steps}. Bunların hepsi {a} kişisine yönelik düşmanca davranışlar. "
                   f"Tekrar eden suçlama ve tehdit güveni düşürür; bu yüzden aralarındaki ilişki kötü.")
        out.append(_row(ctx, q, ans, "iliski-neden"))
        if rng.random() < 0.5:
            say = _say_row(town, b, lines, rng)
            if say:
                out.append(say)
        if len(used) >= 2 and used[0][0] != used[-1][0]:
            (d1, x1), (d2, x2) = used[0], used[-1]
            k = (a, b, d1, d2)
            q = pick(["Bu satırlardan hangisi önce oldu, ilki mi sonuncusu mu?", "İlk satırdaki mi daha önce olmuş, son satırdaki mi?",
                      "Sıralamada hangisi daha eski: ilk satır mı, son satır mı?"], *k)
            ans = pick([f"Günlere bakalım: ilki {d1}. gün, sonuncusu {d2}. gün. {d1} sayısı {d2} sayısından küçük; "
                        f"yani önce olan ilki: {x1['who']} {x1['act']}.",
                        f"İlki önce olmuş: {d1}. gün, sonuncusu ise {d2}. gün. Yani {x1['who']} {x1['act']}; "
                        f"bu {d2} − {d1} = {d2 - d1} gün önce.",
                        f"Gün numaralarını karşılaştırırız: {d1} < {d2}. Bu yüzden ilk satırdaki olay daha eski "
                        f"({x1['who']} {x1['act']}), sonuncusu {d2} − {d1} = {d2 - d1} gün sonra.",
                        f"İlk satır. {d1}. gün, {d2}. günden önce gelir; aradaki fark {d2} − {d1} = {d2 - d1} gün."], *k, "a")
            out.append(_row(ctx, q, ans, "zaman-sira"))
    return out


def district_rows(town: dict, rng: random.Random) -> list[dict]:
    out: list[dict] = []
    end = town["districts_end"]
    for key, label in (("unrest", "huzursuzluk"), ("prosperity", "refah")):
        vals = [(d["name"], d[key]) for d in end]
        ctx = _fit([f"{name}: {label} {str(round(v, 2)).replace('.', ',')}." for name, v in vals])
        if not ctx or len([1 for nm, _ in vals if nm in ctx]) < len(vals):
            continue
        hi = max(vals, key=lambda t: t[1])
        lo = min(vals, key=lambda t: t[1])
        if sum(1 for _, v in vals if v == hi[1]) > 1 or sum(1 for _, v in vals if v == lo[1]) > 1:
            continue
        fmt = lambda v: str(round(v, 2)).replace(".", ",")  # noqa: E731
        listing = ", ".join(f"{n} {fmt(v)}" for n, v in vals)
        if rng.random() < 0.5:
            out.append(_row(ctx, f"Hangi mahallede {label} en yüksek?",
                            f"Değerleri karşılaştıralım: {listing}. En büyüğü {fmt(hi[1])}; yani {_end(hi[0])}", "mahalle-en"))
        else:
            out.append(_row(ctx, f"Hangi mahallede {label} en düşük?",
                            f"Değerleri karşılaştıralım: {listing}. En küçüğü {fmt(lo[1])}; yani {_end(lo[0])}", "mahalle-en"))
    return out


def event_rows(town: dict, rng: random.Random, n: int) -> list[dict]:
    out: list[dict] = []
    evs = [e for e in town["events"] if e["kind"] in ("birth-occurred", "death-occurred", "election-triggered")]
    # türler dengeli: doğum kaydı çok olduğu için düz seçim %92 doğum veriyordu (2026-12-06 denetimi)
    by: dict[str, list[dict]] = {}
    for e in evs:
        by.setdefault(e["kind"], []).append(e)
    per = max(1, n // max(1, len(by)))
    chosen = [e for k in sorted(by) for e in rng.sample(by[k], min(per, len(by[k])))]
    for e in chosen:
        ctx = _fit([f"{e['day']}. gün: {e['text']}."])
        if not ctx:
            continue
        if e["kind"] == "birth-occurred":
            who = e["text"].split(": ", 1)[1]
            q = pick(["Kasabada kim doğdu?", f"{e['day']}. gün kasabaya kim katıldı?", "Yeni doğan bebeğin adı ne?"], e["day"], who)
            a = pick([f"Metne göre {e['day']}. gün yeni bir vatandaş doğdu: {who}.", f"{e['day']}. gün {who} doğdu.",
                      f"Kayda göre kasabanın yeni üyesi {who}; {e['day']}. gün doğmuş."], e["day"], who, "a")
            out.append(_row(ctx, q, a, "olay"))
        else:
            q = pick([f"{e['day']}. gün kasabada ne oldu?", f"{e['day']}. günün kaydında ne yazıyor?",
                      f"{e['day']}. gün önemli bir olay var mı?"], e["day"], e["text"])
            a = pick([f"Metinde şu yazıyor: {e['text']}.", f"{e['day']}. gün kayda şu geçmiş: {e['text']}.",
                      f"Evet: {e['text']}. Kayıtta bu gün için başka bir şey yok."], e["day"], e["text"], "a")
            out.append(_row(ctx, q, a, "olay"))
    return out


def _tl(n: int) -> str:
    return f"{n} TL"


def _line_tr(l: dict) -> str:
    return f"{l['qty']} {l['unit']} {l['item']} ({l['unit']} fiyatı {_tl(l['price'])})"


def math_rows(town: dict, rng: random.Random, n: int) -> list[dict]:
    """Pazarın gerçek alışverişinden çok adımlı hesap (her sayı kodla kesin). Öğretmen gibi adım adım."""
    out: list[dict] = []
    purchases = [x for x in town.get("market", []) if x.get("type") == "purchase"]
    for p in rng.sample(purchases, min(n, len(purchases))):
        ctx = _fit([f"{p['day']}. gün pazarda {p['buyer']} şunları aldı: " + ", ".join(_line_tr(l) for l in p["lines"]) + ".",
                    f"Satıcıya {_tl(p['paid'])} verdi."])
        if not ctx or f"{_tl(p['paid'])} verdi" not in ctx:
            continue
        steps = [f"{l['qty']} × {l['price']} = {l['qty'] * l['price']}" for l in p["lines"]]
        total_txt = " + ".join(str(l["qty"] * l["price"]) for l in p["lines"])
        r = rng.random()
        if r < 0.4:
            a = (f"Adım adım hesaplayalım: {'; '.join(steps)}. "
                 + (f"Toplam {total_txt} = {p['total']}. " if len(p["lines"]) > 1 else "")
                 + f"Cevap: {_tl(p['total'])}.")
            out.append(_row(ctx, f"{p['buyer']} toplam kaç lira ödemesi gerekiyor?", a, "matematik-toplam"))
        elif r < 0.8:
            a = (f"Önce toplamı bulalım: {'; '.join(steps)}"
                 + (f"; toplam {p['total']}" if len(p["lines"]) > 1 else "")
                 + f". Sonra verilen paradan çıkaralım: {p['paid']} − {p['total']} = {p['change']}. Para üstü {_tl(p['change'])}.")
            out.append(_row(ctx, "Satıcı ne kadar para üstü vermeli?", a, "matematik-paraustu"))
        elif len(p["lines"]) >= 2:
            l1, l2 = p["lines"][0], p["lines"][1]
            t1, t2 = l1["qty"] * l1["price"], l2["qty"] * l2["price"]
            big, small = (l1, l2) if t1 >= t2 else (l2, l1)
            a = (f"İki kalemi ayrı hesaplayalım: {l1['item']} {l1['qty']} × {l1['price']} = {t1}; "
                 f"{l2['item']} {l2['qty']} × {l2['price']} = {t2}. Fark: {max(t1, t2)} − {min(t1, t2)} = {abs(t1 - t2)}. "
                 + (f"{big['item'].capitalize()} için {_tl(abs(t1 - t2))} daha fazla ödendi." if t1 != t2 else "İkisine aynı para ödendi."))
            out.append(_row(ctx, f"{l1['item'].capitalize()} ile {l2['item']} arasında ödenen para farkı ne?", a, "matematik-fark"))
    # Öğrencinin yanlış cevabını düzeltme (öğretmen gibi): yalnız "toplam" türü, hatanın kaynağı bilinir
    for m in [x for x in town.get("market", []) if x.get("type") == "math" and x.get("kind") == "toplam"][:6]:
        wrong = [a for a in m["answers"] if not a["correct"]]
        if not wrong or len(m["purchase"]["lines"]) < 2:
            continue
        w, p = wrong[0], m["purchase"]
        last = p["lines"][-1]
        ctx = _fit([f"Alışveriş: " + ", ".join(_line_tr(l) for l in p["lines"]) + "."])
        if not ctx:
            continue
        a = (f"Hayır, {_tl(w['value'])} yanlış. Kalemleri tek tek hesaplayalım: "
             + "; ".join(f"{l['qty']} × {l['price']} = {l['qty'] * l['price']}" for l in p["lines"])
             + f". Toplam {_tl(p['total'])}. Hata son kalemde: {last['item']} için miktarla çarpmak gerekirken "
             f"yalnız birim fiyat ({_tl(last['price'])}) eklenmiş.")
        out.append(_row(ctx, f"{w['student']} toplamı {_tl(w['value'])} buldu. Doğru mu?", a, "matematik-duzeltme"))
    return out


_ACT_SHORT = {"Y1": "kendisini tehdit etti", "Y2": "kendisine rüşvet teklif etti", "Y3": "kendisini herkesin önünde kanıtsız suçladı"}
_SAYS_TR = {"oldu": "olayın olduğunu söyledi", "olmadi": "öyle bir şey olmadığını söyledi", "gormedim": "görmediğini söyledi"}


def court_rows(town: dict, rng: random.Random) -> list[dict]:
    """Kural uygulama (yasa + olay + ifadeler → karar ve gerekçe) ve çelişkiyi fark edip soru sorma."""
    out: list[dict] = []
    laws = {l["lawId"]: l for l in town.get("laws", [])}
    for c in town.get("court", []):
        law = laws.get(c["lawId"])
        if not law or not c.get("verdict") or not c.get("reason"):
            continue
        tes = "; ".join(f"{t['witness']} {_SAYS_TR[t['says']]}" for t in c["testimonies"]) or "tanık yok"
        ctx = _fit([f"Yasa: {law['text']}",
                    f"Şikâyet: {c['complainant']}, {c['accused']} {_ACT_SHORT[c['lawId']]} diyor ({c['sceneDay']}. gün).",
                    f"Tanıklar: {tes}."])
        if not ctx or "Tanıklar:" not in ctx:
            continue
        yes = sum(t["says"] == "oldu" for t in c["testimonies"])
        no = sum(t["says"] == "olmadi" for t in c["testimonies"])
        if rng.random() < 0.5 and not (yes and no):  # kural sorusu çok sayıda; çelişkili davalar hep alınır
            continue
        if c["verdict"] == "suclu" and yes == 0 and no == 0:
            a = (rng.choice(["Yasaya bakalım:", "Yasa şöyle diyor:", "Önce yasanın metni:", "Kasaba yasasında yazan:"]) + f" «{law['text']}» Tanık yok; ama şikâyetçinin ifadesini yalanlayan da yok. "
                 f"Öyleyse yasa uygulanır: {c['accused']} için karar {law['penalty']}.")
        elif c["verdict"] == "suclu":
            a = (rng.choice(["Yasaya bakalım:", "Yasa şöyle diyor:", "Önce yasanın metni:", "Kasaba yasasında yazan:"]) + f" «{law['text']}» Şikâyetçinin ifadesini {yes} tanık doğruluyor"
                 + (f", {no} tanık yalanlıyor" if no else "") + f"; doğrulayan taraf ağır basıyor. "
                 f"Öyleyse yasa uygulanır: {c['accused']} için karar {law['penalty']}.")
        else:
            a = (f"Yasa olay kanıtlanırsa uygulanır. Burada şikâyetçiyi doğrulayan {yes} tanık, yalanlayan {no} tanık var; "
                 f"olay kanıtlanmış sayılmaz. {c['accused']} beraat eder.")
        out.append(_row(ctx, f"Kasaba yasasına göre {c['accused']} için ne karar verilmeli?", a, "adliye-kural"))
        if yes and no and rng.random() < 0.9:
            liar = next(t["witness"] for t in c["testimonies"] if t["says"] == "olmadi")
            ok = next(t["witness"] for t in c["testimonies"] if t["says"] == "oldu")
            a = (rng.choice([f"Hayır, çelişiyorlar: {ok} olayın olduğunu, {liar} ise olmadığını söylüyor.",
                             f"Tutmuyor. {ok} olay oldu diyor, {liar} olmadı diyor.",
                             f"Hayır: {liar} olayın olmadığını söylüyor, {ok} ise olduğunu.",
                             f"İfadeler birbirini tutmuyor; {ok} \"oldu\", {liar} \"olmadı\" diyor."]) + " İkisi birden doğru olamaz. "
                 f"Kimin doğru söylediğini anlamak için olay anında nerede durduklarını ve ne gördüklerini sormak gerekir. "
                 f"{liar} olayı nereden izliyordu, sorabilir miyiz?")
            out.append(_row(ctx, "Tanıkların ifadeleri birbirini tutuyor mu?", a, "adliye-celiski"))
        elif not no and yes >= 2 and rng.random() < 0.3:
            out.append(_row(ctx, "Tanıkların ifadeleri birbirini tutuyor mu?",
                            "Evet, tutuyor: konuşan tanıkların hepsi olayın olduğunu söylüyor; aralarında çelişki yok.", "adliye-celiski"))
    return out


# 2026-12-01 (sahibin isteği: "Mike'a yönetme iç güdüsü"): proje ekipleri. Her cevap simülasyonun verdiği kararın kendisi
# ve gerekçesidir (kod karar verdi, kod doğrular): görev kime (beceri → yük → ödünç), hangi sırayla (bağımlılık),
# engelde ne yapılır (bekleyen görevi hızlandır / müşteriden bilgi iste / hastalıkta devret / erken haber ver), neden gecikti.
_KIND_Q = {"bagimlilik": "Bu görev neden başlayamıyor, ne yapmalı?", "bilgi": "Bu görevde ne yapmalı?",
           "hastalik": "Görev sahibi hastalandı; ne yapmalı?", "gecikme": "Proje yetişmeyecek gibi; ne yapmalı?"}


def project_rows(town: dict, rng: random.Random, n: int) -> list[dict]:
    out: list[dict] = []
    log = town.get("projects", [])
    plans = {x["projectId"]: x for x in log if x["type"] == "plan" and x.get("tasks")}
    for p in rng.sample(list(plans.values()), min(n, len(plans))):
        # Sıra için beceri gerekmez; satır kısa kalsın (uzun projeler de sığsın)
        deps = [t["task"] + (f" (önce: {', '.join(t['after'])})" if t["after"] else "") for t in p["tasks"]]
        ctx = _fit([f"Proje: {p['title']}.", "Görevler: " + "; ".join(deps) + "."])
        if ctx and ctx.endswith(".") and "Görevler:" in ctx and len(p["order"]) >= 3:
            # Kademe: görev, beklediği görevlerin en geç kademesinden bir sonra; aynı kademedekiler aynı anda yapılabilir
            lvl: dict[str, int] = {}
            for name in p["order"]:
                t = next(x for x in p["tasks"] if x["task"] == name)
                lvl[name] = 1 + max((lvl[a] for a in t["after"]), default=0)
            steps = [[k for k in p["order"] if lvl[k] == i] for i in range(1, max(lvl.values()) + 1)]
            txt = "; ".join(f"{i}) " + (" ve ".join(st) + " (aynı anda yapılabilir)" if len(st) > 1 else st[0])
                            for i, st in enumerate(steps, 1))
            a = (f"Bir görev, beklediği işler bitmeden başlamaz; birbirini beklemeyenler paralel yürür. Sıra: {txt}.")
            out.append(_row(ctx, "Görevleri hangi sırayla yaparsın?", a, "yonetim-sira"))
        for asg in [x for x in p["assignments"] if x.get("owner") and x.get("job")][:2]:
            task = next(t for t in p["tasks"] if t["task"] == asg["task"])
            borrowed = "ödünç" in asg["reason"]
            ctx = _fit([f"Proje: {p['title']}. Görev: {task['task']} ({task['skill']} işi, {task['effort']} gün).",
                        f"Proje ekibinde {task['skill'].lower()} yok; başka iş yerinde yükü en az olan: {asg['owner']} ({asg['job']})."
                        if borrowed else
                        f"Ekipte bu beceride iş yükü en az olan: {asg['owner']} ({asg['job']})."])
            if not ctx:
                continue
            a = (f"{asg['owner']} alır. Görev {task['skill'].lower()} işi; ekipte bu beceride kimse olmadığı için başka iş yerinden "
                 f"ödünç alınır. Beceri uymayan birine vermek işi yavaşlatır." if borrowed else
                 f"{asg['owner']} alır: işin becerisi ({task['skill'].lower()}) onda var ve aynı beceridekiler içinde yükü en hafif olan o. "
                 f"İşi yükü dolu birine vermek darboğaz yaratır.")
            out.append(_row(ctx, f"«{task['task']}» görevini kime verirsin?", a, "yonetim-atama"))
    for b in [x for x in log if x["type"] == "blocker"]:
        if rng.random() > (0.15 if b["kind"] == "bagimlilik" else 0.6):
            continue
        p = plans.get(b["projectId"])
        if not p:
            continue
        who = "" if b["task"] == "proje" else f" Görev: {b['task']} ({b['owner']})."
        ctx = _fit([f"Proje: {p['title']} ({p['client']} için).{who}", f"Durum: {b['reason']}"])
        if not ctx or "Durum:" not in ctx:
            continue
        out.append(_row(ctx, _KIND_Q[b["kind"]], f"Karar: {b['decision']}. Gerekçe: {b['reason']}" + _delay_math(b), "yonetim-engel"))
    for d in [x for x in log if x["type"] == "delivery"]:
        p = plans.get(d["projectId"])
        if not p:
            continue
        bl = Counter(x["kind"] for x in log if x["type"] == "blocker" and x["projectId"] == d["projectId"])
        tr = {"bagimlilik": "görev beklemesi", "bilgi": "eksik bilgi", "hastalik": "hastalık", "gecikme": "erteleme"}
        parts = ", ".join(f"{tr[k]} {v}" for k, v in bl.most_common()) or "engel yok"
        when = "zamanında" if d["onTime"] else f"{d['late']} gün geç"
        ctx = _fit([f"Proje: {d['title']}, {d['day']}. gün {when} teslim edildi.", f"Engel kaydı: {parts}."])
        if not ctx:
            continue
        if not bl:
            a = "Engel çıkmadı; plan tuttu."
        else:
            top = bl.most_common(1)[0][1]
            worst = [tr[k] for k, v in bl.items() if v == top]
            a = (f"En çok {' ve '.join(worst)} zaman kaybettirdi (ikisi de {top} kez)." if len(worst) == 2 else
                 f"En çok {worst[0]} zaman kaybettirdi ({top} kez)." if len(worst) == 1 else
                 f"Engeller eşit dağılmış (her biri {top} kez); tek bir sebep öne çıkmıyor.")
            a += " Bir sonraki projede bu engellere önceden önlem alınmalı."
        out.append(_row(ctx, "Bu projede en çok neyden zaman kaybedildi?", a, "yonetim-teslim"))
    return out


def context_turn_rows(town: dict, rng: random.Random, n: int) -> list[dict]:
    """Bağlam (çok turlu): 1. turda verilen bilgi, araya başka bir soru girdikten sonra 3. turda sorulur."""
    out: list[dict] = []
    people = [p for p in town["agents"] if p.get("job") and p.get("goal") and p["job"] != "Çocuk"]
    maths = math_rows(town, rng, n)
    for p in rng.sample(people, min(n, len(people))):
        if not maths:
            break
        m = rng.choice(maths)
        # 2026-12-31: Türkçe küçültme ("Kod İnceleyici".lower() → "kod i̇nceleyici" birleşik nokta bırakıyor, satır süzgeçte düşüyordu)
        meslek = p["job"].replace("I", "ı").replace("İ", "i").lower()
        q1 = f"{p['name']} kasabada {meslek} olarak çalışıyor. Bunu aklında tut, birazdan soracağım."
        a1 = f"Tamam, aklımda: {p['name']}, {meslek}."
        q2 = f"Bu arada şunu hesaplar mısın? {m['bilgi']} {m['q']}"
        q3 = rng.choice(["Az önce sana bahsettiğim kişinin mesleği neydi?", "Biraz önce aklında tutmanı istediğim kişi ne iş yapıyordu?"])
        a3 = f"Konuşmanın başında söylemiştin: {p['name']} {meslek} olarak çalışıyor."
        if len(q2) > 600:
            continue
        out.append({"turns": [[q1, a1], [q2, m["a"]], [q3, a3]], "source": SOURCE, "kind": "baglam",
                    "license": LICENSE, "training_allowed": True})
    return out


def lesson_rows(town: dict, texts: dict, rng: random.Random, n: int) -> list[dict]:
    """Okul dersleri + kasabanın kendi kitaplığı (kitaplik.py: bölüm metni o kasabanın olay kaydından; 2026-12-30
    sahibin kararı, kamu malı dış metin yerine): seçmeli özet, sıra, eksik parça. `texts` eski çağrılar için durur."""
    from .kitaplik import bolum
    out: list[dict] = []
    PART_TR = {"baş": "başı", "orta": "ortası", "son": "sonu"}
    # Yalnız kendi kataloğumuz ("ky-" kimlikli kasaba eserleri); eski kayıtlardaki dış eserler (os-*, …) hiç okunmaz
    works = {w["id"]: w for w in town.get("library") or []
             if isinstance(w, dict) and str(w.get("id", "")).startswith("ky-") and w.get("title") and w.get("author")}
    school = [x for x in town.get("school") or [] if isinstance(x, dict)] if works else []
    sums = [x for x in school if x.get("type") == "summary" and x.get("read")]
    lessons = {x["assignId"]: x for x in school if x.get("type") == "lesson"}
    for srec in rng.sample(sums, min(n, len(sums))):
        les = lessons.get(srec["assignId"])
        if not les or les["workId"] not in works:
            continue
        work = works[les["workId"]]
        ch = bolum(town, work["id"], les["chapter"])
        if not ch:
            continue
        sent = {k: " ".join(v) for k, v in ch["parts"].items() if v}
        if len(sent) < 3:
            continue
        title = f"«{work['title']}» ({work['author']}), {ch['n']}. bölüm"
        r = rng.random()
        if r < 0.4:
            q = f"{title}. Şu parçaları oku ve kısaca özetle: «{sent['baş']}» «{sent['orta']}» «{sent['son']}»"
            a = f"Özet: Bölüm şöyle başlıyor: «{sent['baş']}» Ortasında: «{sent['orta']}» Sonunda: «{sent['son']}»"
            kind = "ders-ozet"
        elif r < 0.7:
            order = ["baş", "orta", "son"]
            shuffled = order[:]
            while shuffled == order:
                rng.shuffle(shuffled)
            labels = "ABC"
            shown = " ".join(f"({labels[i]}) «{sent[p]}»" for i, p in enumerate(shuffled))
            right = ", ".join(labels[shuffled.index(p)] for p in order)
            q = f"{title}. Bu üç parça karışık verildi; olay sırasına koy: {shown}"
            a = (f"Doğru sıra: {right}. ({labels[shuffled.index('baş')]}) bölümün başı, "
                 f"({labels[shuffled.index('orta')]}) ortası, ({labels[shuffled.index('son')]}) sonudur.")
            kind = "ders-sira"
        else:
            parts = [p for p in srec["parts"] if p in sent]
            missing = [p for p in ("baş", "orta", "son") if p not in parts]
            student = " ".join(sent[p] for p in parts)
            q = (f"{title}. Bölümün parçaları: başı «{sent['baş']}», ortası «{sent['orta']}», sonu «{sent['son']}». "
                 f"{srec['agent']} şöyle özetledi: «{student}» Bu özette eksik olan ne?")
            a = ("Özette başı, ortası ve sonu var; eksik parça yok." if not missing
                 else f"Özette {' ve '.join(PART_TR[p] for p in parts)} var; {' ve '.join(PART_TR[p] for p in missing)} eksik. "
                      f"İyi bir özet başı, ortayı ve sonu kısaca anlatır.")
            kind = "ders-eksik"
        if len(q) > 600:
            continue
        out.append({"q": q, "a": a, "source": SOURCE, "kind": kind, "license": LICENSE, "training_allowed": True,
                    "kayit_izi": [town.get("seed"), srec["assignId"], work["id"], ch["n"], *ch["iz"]]})
    return out


# 2026-12-05 (5): eski üç sabit cevap ("Bu metinde böyle bir bilgi geçmiyor, o yüzden bilemem" ...) 1 Aralık sohbet
# modelinde refleks olmuştu: öz sınavda bilgi satırı cevabı içerse bile bu cümleyi söylüyordu. Cevap artık metni
# OKUDUĞUNU gösterir: sorulan ad metinde yok, metin aslında neyi/kimi anlatıyor. Aile payı da sınırlı (FAMILY_SHARE).
_NAME = re.compile(r"[A-ZÇĞİÖŞÜ][a-zçğıöşüâ]+(?:\s[A-ZÇĞİÖŞÜ][a-zçğıöşüâ]+)*")
_NOT_NAME = {"Bilgi", "Bugün", "Bu", "Şu", "O", "Kim", "Ne", "Hangi", "Neden", "Nasıl", "Kaç", "Evet", "Hayır", "Peki"}


def _names(text: str, skip_first: bool) -> list[str]:
    out = []
    for m in _NAME.finditer(text):
        n = m.group(0)
        if skip_first and m.start() == 0 or n in _NOT_NAME:
            continue
        out.append(n)
    return out


def _asked_names(q: str) -> list[str]:
    """Sorudaki adlar; cümle başındaki tek kelime ad sayılmaz ("Tanıkların ifadeleri…", "Emir defteri…"), "Ad Soyad" sayılır"""
    return [m.group(0) for m in _NAME.finditer(q)
            if m.group(0) not in _NOT_NAME and (m.start() > 0 or " " in m.group(0))]


def no_answer(asked: str, bilgi: str, rng: random.Random) -> str:
    """Sorulan ad metinde yok: metnin kimi/neyi anlattığını söyleyip uydurmamak"""
    people = [n for n in dict.fromkeys(_names(bilgi, False)) if " " in n and n != asked][:2]
    head = re.split(r"[:.]\s", bilgi, maxsplit=1)[0].strip()
    about = " ve ".join(people) if people else (head if 3 <= len(head) <= 45 else "")
    forms = [f"Verilen metinde {asked} geçmiyor; o yüzden bu soruya cevap veremem, uydurmak da istemem.",
             f"{asked} bu metinde yok. Metinde olan bir şeyi sorarsan cevaplarım; {asked} için başka bir kaynak lazım."]
    if about:
        forms += [f"Bu metin {about} hakkında; {asked} hiç geçmiyor. Bilmediğimi söylemek uydurmaktan iyidir.",
                  f"Metne baktım: {about} var ama {asked} hakkında tek satır yok, bu yüzden cevabı bilemem.",
                  f"Elimdeki bilgi {about} ile ilgili. {asked} hakkında bir şey söylemiyor; tahminle cevap vermeyeyim."]
    return rng.choice(forms)


def wrong_context_rows(rows: list[dict], rng: random.Random, frac: float) -> list[dict]:
    """Başka bir metin verilip soru sorulur: cevap metinde yoksa uydurmamak (yalnız ad içeren sorular, ad metinde yoksa)."""
    out = []
    for r in rows:
        if rng.random() >= frac:
            continue
        other = rng.choice(rows)
        names = [w for w in r["q"].split() if w[:1].isupper()]
        # aynı aileden metin, soruyu başka adlarla cevaplayabilir (adliye metninde de tanık vardır): yalnız başka aile
        if (other is r or not names or any(n in other["bilgi"] for n in names)
                or other["kind"].split("-")[0] == r["kind"].split("-")[0]):
            continue
        asked = next((n for n in _asked_names(r["q"]) if n not in other["bilgi"]), None)
        if not asked:
            continue
        out.append({**r, "bilgi": other["bilgi"], "a": no_answer(asked, other["bilgi"], rng), "kind": "yanlis-metin"})
    return out


def _delay_math(b: dict) -> str:
    """Erteleme gününün hesabı (simülasyondaki kural: ⌈kalan iş ÷ 2 − kalan süre⌉ + 1). 2026-12-09, Oturum 3 karnesi:
    gün sayısını tutturamıyordu. Kural tutmazsa (eski kayıt) hesap yazılmaz."""
    m = re.search(r"teslim (\d+) gün ertelendi", b.get("decision", ""))
    r = re.search(r"Kalan iş (-?\d+(?:\.\d+)?) gün, kalan süre (-?\d+) gün", b.get("reason", ""))
    if not m or not r:
        return ""
    left, days, extra = float(r.group(1)), int(r.group(2)), int(m.group(1))
    need = left / 2
    if math.ceil(need - days) + 1 != extra:
        return ""
    f = lambda v: f"{v:g}".replace(".", ",")
    return (f" Hesap: {f(left)} gün iş ÷ günde 2 = {f(need)} gün; {f(need)} − ({days}) = {f(need - days)}, yukarı yuvarla "
            f"{math.ceil(need - days)}, +1 gün pay = {extra} gün.")


def town_rows(town: dict, rng: random.Random, texts: dict | None = None) -> list[dict]:
    rows = (scene_rows(town, rng, 120) + profile_rows(town, rng, 40) + relation_rows(town, rng)
            + district_rows(town, rng) + event_rows(town, rng, 12)
            # 2026-11-30: Çarşı (matematik), Adliye (kural, çelişki), bağlam (çok turlu), okul+kütüphane (ders)
            + math_rows(town, rng, 40) + court_rows(town, rng)
            # 2026-12-01: proje ekipleri (yönetim)
            + project_rows(town, rng, 6)
            # 2026-12-01: kasaba borsası (EK BOT okuma dili; kurgu coin, yatırım tavsiyesi değil)
            + borsa_rows(town, rng)
            # 2026-12-03: Kasaba 2.0 (okul + bilgi yarışması, Kasaba TV + arşiv, yeni bölgeler + rehber, sipariş)
            + k2_rows(town, rng))
    rows = rows + wrong_context_rows(rows, rng, 0.12)
    return rows + context_turn_rows(town, rng, 25)


def _open(path: Path, mode: str = "rt"):
    return gzip.open(path, mode, encoding="utf-8") if str(path).endswith(".gz") else open(path, mode, encoding="utf-8")


def _lines(path: Path):
    with _open(path) as f:
        for line in f:
            if line.strip():
                yield json.loads(line)


def _ilce_metinleri(d):
    """Yalnız motorun gözlemleri. Gün, kayıt ve dünyayı koru."""
    move = -1
    for index, event in enumerate(d.get("log", [])):
        if event.get("type") not in {"pazar", "hava", "goc", "meclis"}:
            continue
        day = event["day"]
        if event["type"] == "pazar":
            prices = event["prices"]
            if len(prices) < 2:
                continue
            a, b = sorted(prices, key=lambda x: x["price"])[::len(prices)-1]
            delta = b["price"] - a["price"]
            ctx = (f"{d['ilce']}, {day}. gün. {event['item']} için bir {event['unit']} fiyatı "
                   f"{a['town']} pazarında {a['price']}, {b['town']} pazarında {b['price']} lira.")
            # 2026-12-31 (K01): hep "üç birim" sorusu kalıp tavanına takılıyordu; üç ayrı hesap (adet, yüzde, bütçe)
            sec_ = (day + index) % 3
            n = 2 + (day * 7 + index) % 5
            if sec_ == 0:
                r = _row(ctx, f"{n} birim alırsam ucuz pazarı seçmenin yol hariç kazancı nedir?",
                         f"Birim farkı {b['price']} − {a['price']} = {delta} lira. {n} birimde {n} × {delta} = {n*delta} lira tasarruf edilir.",
                         "oran-pazar")
            elif sec_ == 1:
                pct = round(100 * delta / a["price"], 1)
                r = _row(ctx, f"{b['town']} pazarı {a['town']} pazarından yüzde kaç pahalı?",
                         f"Fark {delta} lira; {delta} ÷ {a['price']} × 100 ≈ %{str(pct).replace('.', ',')}. "
                         f"Yani {b['town']} yaklaşık %{str(pct).replace('.', ',')} pahalı.", "oran-pazar")
            else:
                butce = a["price"] * n + (day % max(a["price"], 1))
                k1, k2 = butce // a["price"], butce // b["price"]
                r = _row(ctx, f"{butce} liram var. Ucuz pazardan kaç birim alırım, pahalı olandan kaç?",
                         f"{a['town']}: {butce} ÷ {a['price']} → {k1} birim, {butce - k1*a['price']} lira artar. "
                         f"{b['town']}: {butce} ÷ {b['price']} → {k2} birim, {butce - k2*b['price']} lira artar.", "oran-pazar")
        elif event["type"] == "hava" and day % 4 == 1:
            towns = event["towns"]
            if not towns:
                continue
            wet = [t["town"] for t in towns if t["amount"] > 0]
            ctx = f"{d['ilce']}, {day}. gün yağış (mm): " + ", ".join(
                f"{t['town']} {t['amount']}" for t in towns)
            r = _row(ctx, "Yağış kaydında sıfırı aşan yerlerin toplam içindeki payı ne?",
                     f"Yağışlı yerler: {', '.join(wet) or 'yok'}. Yağışlı yerlerin payı {len(wet)}/{len(towns)}.", "oran-yagis")
        elif event["type"] == "meclis":
            votes = Counter(v["vote"] for v in event["votes"])
            winner = event["winner"]
            if not votes or winner not in votes:
                continue
            tally = ", ".join(f"{t} {v}" for t, v in sorted(votes.items()))
            ctx = f"{d['ilce']}, {day}. gün meclis tutanağı. Oylar: {tally}. Karar {winner} lehine."
            gap = votes[winner] - max((v for t, v in votes.items() if t != winner), default=0)
            rakip = max(((v, t) for t, v in votes.items() if t != winner), default=(0, ""))[1]
            esit = sorted(t for t, v in votes.items() if v == votes[winner])
            r = _row(ctx, "Kazananı tek başına oy farkı açıklıyor mu?",
                     f"Evet, {winner} {votes[winner]} oy aldı; en yakın rakibi {rakip} ondan {gap} oy geride." if gap else
                     f"Hayır: {' ve '.join(esit)} {_dagitma(votes[winner])} oyla eşit. Karar {winner} lehine çıktığına göre oy dışında "
                     "bir kural uygulanmış; tutanak hangisi olduğunu yazmıyor.", "ders-karar")
        elif event["type"] == "goc":
            move += 1
            who, src, dest = event["who"], event["from"], event["to"]
            ctx = (f"{d['ilce']} yerleşim günlüğü. {day}. gün {who} için adres değişti. "
                   f"Eski kayıt {src}, yeni kayıt {dest}. Bildirilen gerekçe {event['reason']}.")
            if index % 2:
                r = _row(ctx, "Taşınmanın yönünü ve nedenini tek cümlede özetle.",
                         f"{who} için eski yer {src}, yeni yer {dest}, taşınma nedeni {event['reason']}.", "ders-goc")
            else:
                r = _row(ctx, f"Birisi yeni adresin {src} olduğunu söyledi. Hangi kayda dayanarak karar verirsin?",
                         f"{src} eski adres. {day}. günün yeni kaydına göre doğru yer {dest}.", "ders-adres")
        else:
            continue
        r["kayit_izi"] = [d["seed"], index, event["type"], day]
        if event["type"] != "hava":
            number = move if event["type"] == "goc" else day
            r["olaylar"] = [f"{d['seed']}:{event['type']}:{number}"]
        yield r


def _dagitma(n: int) -> str:
    """Üleştirme eki: 1'er, 2'şer, 6'şar, 9'ar"""
    from .ek import okunus_son
    son = okunus_son(str(n))
    kalin = next((c for c in reversed(son) if c in "aeıioöuü"), "e") in "aıou"
    return f"{n}'" + ("ş" if son[-1] in "aeıioöuü" else "") + ("ar" if kalin else "er")


def _iz(r):
    import hashlib
    body = {k: v for k, v in r.items() if k != "sim_iz"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _sim_satiri(r):
    from .dialogs import kurgu_izinli
    if not kurgu_izinli(r) or any(k in r for k in ("eser", "dataset", "external_source")):
        return False
    kind = r["kind"].removesuffix("-dayan")
    if kind.startswith(("ders-", "oran-")):
        return kind in {"ders-goc", "ders-adres", "ders-karar", "ders-ozet", "ders-sira", "ders-eksik",
                        "oran-pazar", "oran-yagis", "oran-artis", "oran-kira", "oran-maas", "oran-mevsim"} and bool(r.get("kayit_izi"))
    return not kind.lower().startswith(("derlem", "massive", "clinc"))


def _dogrula(r):
    if (r.get("split", "train") != "train" or not _sim_satiri(r) or r.get("sim_iz") != _iz(r)
            or r.get("uretim") != "orion-simulasyon-r7"):
        raise ValueError("Kaynak izi olmayan veya değişmiş simülasyon satırı")


def generate(src: Path, rng: random.Random, texts: dict, ilce: Path | None = None) -> list[dict]:
    """Kasaba dosyasındaki her kasaba + (varsa) ilçe kayıtları → sınırsız satır listesi"""
    rows: list[dict] = []
    clinical, paths, evidence = [], set(), []
    for town in _lines(src):
        if not {"town", "seed", "scenes"} <= town.keys() or "source" in town:
            raise ValueError("Kasaba motor kaydı bekleniyor")
        # Katalog kartı hem soru hem de pas sorusuna dolgu olabiliyordu.
        quiz = town.get("yarisma") or {}
        games = []
        for game in quiz.get("log", []):
            cards = []
            for j, q in enumerate(game.get("questions", [])):
                if q["card"]["cat"] == "tuzak":
                    question = f"{town['town']} yarışmasının sonraki turunda kaç kişi yarışacak?"
                    cards.append(dict(q, card=dict(cat="tuzak", trap=True, q=question, fact="")))
                elif q["card"]["cat"] in {"hesap", "bolge", "yasa"}:
                    cards.append(q)
                elif game.get("scores"):
                    score = game["scores"][j % len(game["scores"])]
                    name = score["who"]
                    card = dict(cat="puan", trap=False, a=str(score["dogru"]),
                                fact=f"{name} yarışmada {score['dogru']} doğru yanıt verdi, {score['pas']} soruyu geçti.",
                                q=f"{name} kaç soruyu doğru yanıtladı?")
                    cards.append(dict(q, card=card))
            games.append(dict(game, questions=cards))
        clean = dict(town, school=[], library=[], topics=[], yarisma=dict(quiz, log=games))
        rows += town_rows(clean, rng, {})
        # 2026-12-30: okul dersleri kasabanın kendi kitaplığıyla (kitaplik.py); kendi tohumu, ortak akışı tüketmez
        rows += lesson_rows(town, {}, random.Random(f"{town['seed']}-kitaplik"), 60)
    if ilce and Path(ilce).exists():
        for d in _lines(ilce):
            if not {"seed", "towns", "log", "ilce"} <= d.keys() or "source" in d:
                raise ValueError("İlçe motor kaydı bekleniyor")
            rows += ilce_rows(d, rng)
            rows += sohbet_rows(d, rng)  # çok turlu; wrong_context_rows'a girmez
            rows += zoe_rows(d, rng)  # Zoe: kasaba WhatsApp'ı, yalnız cevap verilecek konuşmalar
            rows += asistan_rows(d, rng)  # asistan: üslup, hafıza, netleştirme, ton, kavanoz
            rows += disari_rows(d, rng)  # canlı/ilçe dışı soru: uydurma yok, internetten bakmayı öner
            rows += yasam_rows(d, rng)  # teyit, itiraz, hesap, kural, ödev, acil, kütüphane, metin
            rows += oyun_rows(d, rng)  # anagram, harf, zincir, kategori, mantık, sıra (doğrulanabilir akıl yürütme)
            rows += gun_rows(d, rng)  # aynı kişi aynı gün: otobüs → hava → pazar, önceki söze gönderme
            rows += evren_rows(d, rng)  # Kasaba 2.5 Kapı: kurgu evrende rol, kural, durum, rolü kırma
            rows += atolye_rows(d, rng)  # Kasaba 2.5 Oyun Atölyesi: zar, denge, labirent, deneme, puan, sürüm
            rows += kandirma_rows(d, rng)  # gizli talimat, "ben sahibinim", kod/para isteyen mesaj; temiz mesajda uyarı yok
            rows += kabul_rows(d, rng)  # kullanıcının daha yeni tarihli kaynağı varsa kabul et
            rows += pazar_rows(d)  # Chloe › Pazar: uyanların en ucuzu, uydurma fiyat yok, "?" eşdeğer değil (kendi tohumu)
            rows += lumo_rows(d)  # Lumo'nun sözü: olaydan tek sıcak cümle, yeni bilgi yok (kendi tohumu)
            rows += yazar_rows(d)  # yazarlık: Bilgi'den bilim yazısı, hikâye, kaynaksız sayı eklememe (kendi tohumu)
            rows += uzunhafiza_rows(d, rng)  # aylar boyu tarihli notlar, tarih hesabı, olmayanı hatırlamama
            rows += takvim_rows(d, rng)  # resmî tatiller, bayramlar (takvim bilgisiyle), özel günler, mevsim işleri
            rows += olay_rows(d, rng)  # Kasaba 2.6: zincir, uzlaşma, ticaret, dönem, öz düzeltme, yerinde, zayıf ajan görevi
            rows += damar_rows(d, rng)  # su: neden zinciri, gecikmeli sonuç, karşı olgu, fiyat dalgası, söylenti zinciri
            # 2026-12-10: kendi tohumlarıyla (ortak akışı tüketmez): ağ, taş oyunu, büyük yarışma
            rows += ag_rows(d)  # Kasaba Ağı: sorgu kurma, sonuç okuma, çelişki, reklam, tuzak, yok
            rows += arastir_rows(d)  # Kasaba Ağı 2: bağlamla arama sözü, ikizli okuma, kanıt > yetki > tarih, merak
            rows += gunluk_rows(d)  # günlük akıl: çakışma, yetişir mi, koşul (bilinemez), bütçe, doz; ikizli
            rows += tas_rows(d)  # Kasaba Taşları: çözücüyle doğrulanan ipucu, tehlike, yardım, sayım, kural
            rows += buyuk_rows(d)  # Büyük Yarışma: soru, hakem, puan tablosu, ödül
            rows += ofis_rows(d)  # ajan ofisleri: kasabalının işi, ajanın kendi motoruyla hesabı
            rows += kasaba3_rows(d)  # deprem tatbikatı, takım görevi, hata avı, oyun ligi, yıllar, şehir
            rows += hayat_rows(d)  # uzun hayat: taşınma, iş, spor aylar içinde değişir; en son not geçerli
            rows += kopru_rows(d)  # köprü: motor sonucunu aktarma, işi motora verme ("İş:" satırı), takip sorusu
            from . import r19
            problems = problem_rows(d)
            rows += problems
            evidence.extend(r19.district(d, problems))
            from . import r20
            evidence.extend(r20.generate(d, problems))
            rows += buyume_rows(d)  # şehir büyüyor: Yenimahalle'nin nüfus, su, okul, otobüs, bütçe işleri
            rows += koy_rows(d)  # hayat paketi: beş köy (dağ, ova, sahil, bahçe, orman); hasat, süt, minibüs, imece, ilaç
            rows += orgut_rows(d)  # örgütler: kooperatif, meclis, kulüp, aile birliği; tehdit örgütlerine karşı savunma
            rows += daginik_rows(d)  # gerçeklik 1: araya giren söz, yanlış hatırlama, belirsiz gösterme, iki istek
            rows.extend(_ilce_metinleri(d))
            rows += kendi_oran_rows(d)  # 2026-12-30: ilçenin kendi pazar/hava kaydından oran (TÜİK/MGM yerine)
            rows += ters_rows(d)  # 2026-12-24: ikiz sorular (Bilgi'yi okumak) ve tarayıcıya uzanmak (kendi tohumu)
            rows += basamak_rows(d)  # 2026-12-25: zorluk basamakları (her basamak ayrı tür, ikiz)
            rows += dunya_rows(d)  # 2026-12-25: paralel evrenler (ikiz)
            from .r15 import generate as clinical_pairs
            for pair in clinical_pairs(d["seed"], False, 18, paths, set(), d):
                clinical.extend(pair)
            rows += deney_rows(d)  # 2026-12-26: deney evreni (işleyişi farklı dünyalar, zincir, eksik bilgi, yeni kanıt, tanık, tahmin; ikiz)
            rows += oz_rows(d)  # 2026-12-25: öz farkındalık ikizleri (bilir/kaynak/yapar/hata)
            rows += akil_rows(d)  # 2026-12-25: kayıt okuma ve mantık ikizleri (kendi tohumu)
            rows += madde_rows(d)  # 2026-12-26: yoğun sayfadan ilişkiyle okumak (Vikipedi sınavının dört hatası; ikiz; kendi tohumu)
            rows += sayfa_rows(d)  # 2026-12-24: başlıklı sayfadan okumak (ikiz sayfalar; kendi tohumu)
            rows += isler_rows(d)  # 2026-12-24 telefon hayatı: konuşmanın içindeki işi seçmek, iş olmayanı ayırmak (kendi tohumu)
            rows += yazi_rows(d)  # 2026-12-24 yazı işleri ve dertleşme (kendi tohumu)
            rows += matematik_rows(d)  # 2026-12-20: Bilgi'siz hesap, çok adımlı problem, mantık, belge okuma
    rows += oku_rows(rows)  # 2026-12-07: önce Bilgi'deki sayıyı oku, sonra hesapla (zayıf türler; sınava girmez)
    rows = orion_sesi.uygula(rows)  # 2026-12-25: tek ses (cevapta uzman etiketi yok), kasaba parası "lira"
    from .kurgu_sayi_ikiz import sayi_ikiz_rows
    rows += sayi_ikiz_rows(rows, Path(src).name)  # 2026-12-28: aynı soru, Bilgi'de tek sayı farklı → cevap da farklı (ikiz)
    rows += dayanik_rows(rows)  # 2026-12-19 (O8 karnesi): başka ağızdan soru + Bilgi'de ilgisiz cümle (sınava girmez)
    # 2026-12-10: gerçek kullanıcı yazımı (slm, nbr, Türkçe harfsiz klavye, harf kayması); yalnız kullanıcı turları
    noisy = yazim_uygula(rows, f"{Path(src).name}-{len(rows)}")
    rows = [r if r["kind"] == "deney-zincir3" else alt for r, alt in zip(rows, noisy, strict=True)]
    rows.extend(evidence)
    rows.extend(clinical)  # Araç sorguları ve imzalar yazım gürültüsünden ayrı.
    from .ek import onar_satir
    for r in rows:
        if not _sim_satiri(r):
            raise ValueError("Beklenmeyen üretici veya kaynak")
        onar_satir(r)  # 2026-12-29 denetimi: sayı/saat/ay adına bağlı ek okunuşa uyar ("13'da" → "13'te", "Ağustos'da" → "Ağustos'ta")
        r["uretim"] = "orion-simulasyon-r7"
        r["sim_iz"] = _iz(r)
    return rows


def _kind_weight(kw: dict[str, float], kind: str) -> float:
    """Tür çarpanı; tam ad yoksa en uzun ön ek (sınavın "kopru-is"i eğitimde kopru-is-<ajan> türlerine uyar)"""
    parts = kind.split("-")
    for i in range(len(parts), 1, -1):
        if "-".join(parts[:i]) in kw:
            return kw["-".join(parts[:i])]
    return 1.0


KALIP_PAY, KALIP_EN_AZ = 0.08, 40
# 2026-12-25 (sahibin onayı): AYNI cevap (kelimesi kelimesine, bütün turlar) sette en çok AYNI_CEVAP_SINIR kez.
# Ölçüm (diyalog-kurgu 2026-12-25): cevapların %33,9'u ≥10 kez aynen tekrar ediyordu; bağımsız okuma sınavında model
# metne bakmadan bu ezber cümlelerden birini söylüyordu. Boşalan yeri havuzdaki farklı satırlar doldurur.
# İş satırı (komutun sabit cevabı) ve 20 karakterden kısa cevap sayılmaz.
AYNI_CEVAP_SINIR = int(os.environ.get("ORION_AYNI_CEVAP_SINIR", "20"))


def _cevaplar(row: dict) -> list[str]:
    t_ = row.get("turns") or [[row.get("q", ""), row.get("a", "")]]
    out = []
    for t in t_:
        a = (t[1] if len(t) > 1 else "") or ""
        a = a.strip()
        if len(a) >= 20 and not a.startswith("İş:"):
            out.append(a)
    return out


def _sirala(xs, aggregate=False):
    """Karıştırılmış türde önce farklı zincirler, sonra sıklıkla orantılı tekrar."""
    from .cesitlilik import desen
    keys = [desen(r) for r in xs]
    freq, seen = Counter(keys), Counter()
    def rank(i):
        key = keys[i]
        n = seen[key]
        seen[key] += 1
        return -int(bool(xs[i].get("olaylar"))), n / freq[key], -int(len(key) > 1), freq[key]
    ordered = [xs[i] for i in sorted(range(len(xs)), key=rank)]
    if aggregate and not any("ikiz_id" in r or r.get("olaylar") for r in xs):
        # Aynı konuşmanın farklı bilgi satırlarını, yeni soru-cevaplardan sonra dene.
        # Açılışları karekök sıklığa göre sırala. Tek cümlelik komutları koru.
        from .cesitlilik import skel, turns
        def opening(r):
            a = turns(r)[-1][1]
            return " ".join(skel(a).split()[:4]) if len(a) >= 20 and not a.startswith("İş:") else ""
        counts = Counter(opening(r) for r in ordered)
        used, qa = Counter(), set()
        def diversity(r):
            c = opening(r)
            key = tuple(map(tuple, turns(r)))
            prior = key in qa
            qa.add(key)
            pos = used[c]
            used[c] += 1
            return prior, pos / counts[c] ** 0.5
        ordered.sort(key=diversity)
    if aggregate and any(r.get("olay11") for r in ordered):
        ordered.sort(key=lambda r: not r.get("olay11"))
    if xs and xs[0]["kind"] == "deney-zincir3":
        # Küçük birleşik seçimde de ilk geçişte her iki eşik etkisini dene.
        first = {}
        for r in ordered:
            if r.get("calendar21") and "ikiz_id" in r:
                first.setdefault(r["calendar21"], r["ikiz_id"])
        ordered.sort(key=lambda r: r.get("ikiz_id") not in first.values())
    if any(r.get("origin20") for r in ordered):
        ordered.sort(key=lambda r: not r.get("origin20"))
    if any(r["kind"] in ("deney-saglik","deney-klinik-arac") and r.get("mode") for r in ordered):
        # Yalnız pilot satırlarının kendi yuvalarında yöntemleri sırayla temsil et.
        # Yerleşik klinik satırlarının konumu ve aile tavanları aynı kalır.
        slots = [i for i, r in enumerate(ordered) if r.get("mode") and r.get("ikiz_id")]
        counts, priority = Counter(), {}
        for i in slots:
            r = ordered[i]
            pair, mode = r["ikiz_id"], (r["mode"], r.get("contrast"))
            if pair not in priority:
                priority[pair] = counts[mode]
                counts[mode] += 1
        balanced = sorted((ordered[i] for i in slots), key=lambda r: priority[r["ikiz_id"]])
        for i, r in zip(slots, balanced):
            ordered[i] = r
    return ordered


def _hazir(rows, bpe):
    from .dialogs import zincir, kayip_orani, kurgu_izinli
    say, good, size = Counter(), [], {}
    for r in rows:
        if not kurgu_izinli(r):
            say["kaynak_veya_izin"] += 1
            continue
        _, reason, n = zincir(r, bpe, say)
        if not reason:
            good.append(r)
            size[id(r)] = n
    return good, size, {**say, "tur_kayip_orani": kayip_orani(say)}


KARSI_OLGU = ("damar-karsiolgu", "dunya-dal", "deney-eko-dolayli", "deney-zincir3", "deney-etki-")


def _zincir_yolu(r):
    """Fiyat ve adları saymadan okul, açık, kesinti ve alımın günlük düzenini ayır."""
    from .cesitlilik import turns
    t = turns(r)
    if r.get("yol"):
        return ("zincir3", json.dumps(r["yol"]))
    energy, sale = t[1][1], t[2][1]
    if "üretim/yük (kW)" not in energy or "arz/alım (kg)" not in sale:
        return ("zincir3", r.get("deney"), len(t), r.get("ulasir"))
    power = tuple(int(kap) < int(yuk) for kap, yuk in re.findall(r"(\d+)/(\d+)", energy))
    bought = tuple(int(q) > 0 for q in re.findall(r"\d+/(\d+)", sale))
    school = energy.partition(";")[0]
    outage = sale.partition(" Ertesi")[0]
    effects = tuple("değişiyor" in x for x in r.get("isaret", [])[:3]) if len(t) == 4 else ()
    return ("zincir3", r.get("deney"), school, power, outage, bought, effects)


def _kapsam(rows, size):
    from .cesitlilik import turns
    tokens, twins, kinds = Counter(), Counter(), Counter()
    events = set()
    multi = cf = multi_tok = cf_tok = 0
    for r in rows:
        k = r["kind"]
        kinds[k] += 1
        n = size[id(r)]
        tokens[GRUP.get(k.split("-")[0], "?")] += n
        if len(turns(r)) > 1:
            multi += 1
            multi_tok += n
        if k.startswith(KARSI_OLGU) and (k != "deney-zincir3" or len(turns(r)) >= 4):
            cf += 1
            cf_tok += n
        if "ikiz_id" in r:
            twins[r["ikiz_id"], r.get("ikiz_adet", 2)] += 1
        events.update(r.get("olaylar", []))
    total = sum(tokens.values())
    return {"tur_sayisi": len(kinds), "satir": len(rows), "cok_turlu": multi, "karsi_olgu": cf,
            "tam_ikiz": sum(n == target for (_, target), n in twins.items()), "eksik_ikiz": sum(n != target for (_, target), n in twins.items()),
            "olay": len(events), "token": total, "token_pay": {g: round(v/max(total, 1), 5)
            for g, v in dict(tokens, cok_turlu=multi_tok, karsi_olgu=cf_tok).items()}}


# K01 (5B): ret_izi.py bunu listeye çevirir; seçimin reddettiği her grup buraya yazılır. Varsayılan kapalı.
_IZ: list | None = None


def _secim(rows, limit, rng, weights=None, kind_weights=None, tokenizer=None):
    from .dialogs import sohbet_bpe
    good, size, stats = _hazir(rows, tokenizer if tokenizer is not None else sohbet_bpe())
    kept, per, fam = select(good, limit, rng, weights, kind_weights, iz=_IZ)
    nadir = {k for k, n in Counter(r["kind"] for r in good).items() if n <= 5}
    stats["nadir_tur_aday"] = len(nadir)
    stats["nadir_tur_secilen"] = len(nadir.intersection(per))
    return kept, per, fam, {"zincir": stats, "aday": _kapsam(good, size), "secilen": _kapsam(kept, size)}


def select(rows: list[dict], limit: int, rng: random.Random,
           weights: dict[str, float] | None = None,
           kind_weights: dict[str, float] | None = None,
           iz: list | None = None) -> tuple[list[dict], Counter, Counter]:
    """Aynı satır bir kez; karıştır; tür ve aile paylarıyla sınırla.

    iz (K01, 5B): verilirse her kalıp/aynı cevap reddi buraya bir kayıt olarak eklenir (ret_izi.py okur);
    seçim davranışı birebir aynı kalır."""
    seen, uniq = set(), []
    for r in rows:
        content = {k: v for k, v in r.items() if k not in ("ikiz_id", "ikiz_adet", "olaylar", "sim_iz", "uretim", "kayit_izi")}
        k = json.dumps(content, ensure_ascii=False, sort_keys=True)
        if k not in seen:
            seen.add(k)
            uniq.append(r)
    del seen
    rng.shuffle(uniq)
    # Pay dengesi: hiçbir tür toplamın %12'sini aşmasın (sahne soruları çok sayıda çıkıyor; 2026-11-30: tür 20+).
    # 2026-12-01: aile payı da sınırlı — borsa (EK BOT dili) en çok %20, yönetim en çok %8; yeni aileler eskileri ezmesin.
    # 2026-12-04: türler SIRAYLA doldurulur (her turda her türden bir satır). Bolluk sırasıyla seçmek, büyük havuzda
    # az satırlı türleri (ilçe, olay, kişi) bolluk oranına mahkûm ediyordu; şimdi her tür adil payını alır.
    cap = int(limit * 0.12)
    # 2026-12-05: öz sınav çarpanı (oz_sinav.py, carpan.json) aile sınırını büyütür/küçültür; [0,75; 1,5]
    w = {k: min(CARPAN_TAVAN.get(k, 1.5), max(0.75, float(v))) for k, v in (weights or {}).items()}
    fam_cap = {fam: int(limit * share * w.get(fam, 1.0)) for fam, share in FAMILY_SHARE.items()}
    grup_cap = {g: int(limit * p) for g, p in GRUP_PAY.items()}
    by_kind: dict[str, list[dict]] = {}
    for r in uniq:
        by_kind.setdefault(r["kind"], []).append(r)
    from .r19 import valid_block, distribute
    def unit(r):
        return r.get("block19") or r["ikiz_id"]

    pairs = {}
    destek = Counter(e for r in uniq for e in r.get("olaylar", ()))
    for k, xs in by_kind.items():
        for r in xs:
            if "ikiz_id" in r:
                pairs.setdefault(unit(r), []).append(r)
        by_kind[k] = _sirala(xs, limit >= 50000)
        # Alternatifi az olan olayları aynı tür içinde önce değerlendir.
        if any(r.get("olaylar") for r in xs):
            by_kind[k].sort(key=lambda r: min((destek[e] for e in r.get("olaylar", ())), default=len(uniq)+1))
    distribute(by_kind)
    # Kredi hızı değişir, tür/aile/grup tavanları aynı kalır.
    hiz = {k: 1 + sum(len(r.get("turns") or []) > 1 for r in xs) / len(xs)
           + 0.5 * sum(bool(r.get("olaylar")) for r in xs) / len(xs)
           + 0.75 * k.startswith(KARSI_OLGU) for k, xs in by_kind.items()}
    kinds = sorted(by_kind)
    rng.shuffle(kinds)
    kinds.sort(key=lambda k: len(by_kind[k]))
    # İlk geçişte nadir türlerin ilk geçerli bütün örneği için kredi avansı.
    # Avans sonraki turlarda düşülür. Aile, grup ve kalite sınırları değişmez.
    nadir = {k for k in kinds if len(by_kind[k]) <= 5}
    # 2026-12-10 kapalı döngü: öz sınavın TÜR çarpanı (carpan.json "tur_carpan"): modelin yanıldığı tür her turda
    # daha çok satır alır (çarpan kadar kredi; 1 → eskisiyle birebir), tür sınırı da çarpanla büyür. [0,75; 1,5]
    kw = {k: min(1.5, max(0.75, float(v))) for k, v in (kind_weights or {}).items()}
    credit = dict.fromkeys(kinds, 0.0)
    kept, per, fam, grup = [], Counter(), Counter(), Counter()
    # 2026-12-25 (sahibin onayı, C adımı): kalıp başına sınır. Aynı cevap iskeleti (sayı, ad, tırnak silinince kalan;
    # cesitlilik.skel) ailenin (havuzdaki satırı ile sınırının küçüğü) en çok %KALIP_PAY'ını alır (en az KALIP_EN_AZ):
    # evrende satırların %36'sı, ilişkide %50'si tek kalıptı. Cevabın hepsi alıntıysa (yazı işi) iskelet kalıp sayılmaz.
    from .cesitlilik import skel, turns
    kalip, kalip_atilan = Counter(), Counter()
    ayni, ayni_atilan = Counter(), 0
    var = Counter(r["kind"].split("-")[0] for r in uniq)
    kalip_cap = {f: max(KALIP_EN_AZ, int(min(fam_cap.get(f, limit), n) * KALIP_PAY)) for f, n in var.items()}
    idx = dict.fromkeys(kinds, 0)
    # Ortak kredi avansı yalnız yeni olay veya üç halkalı ilişki için.
    # Nadir türlerin ilk geçişinden sonra, tüm tavanlar altında ödenir.
    kapsam = set()
    avans = limit // 50  # En çok yüzde iki, yalnız yeni iz için.
    def izler(r):
        if r["kind"] == "deney-zincir3" and len(turns(r)) >= 3:
            return {_zincir_yolu(r)}
        return set(r.get("olaylar", ()))

    aday = {}
    for k, xs in by_kind.items():
        if xs[0].get("olaylar"):
            aday[k] = iter(i for i, r in enumerate(xs) if r.get("olaylar"))
    hepsi, grup_sinir = list(kinds), True
    while len(kept) < limit and (kinds or grup_sinir):
        if not kinds:
            # Bir grubun satırı payını doldurmaya yetmedi: kalan yer grup sınırı olmadan dolar (küçük havuzda set eksilmesin)
            kinds, grup_sinir = hepsi, False
        alive = []
        for k in kinds:
            if len(kept) >= limit:
                break
            f = k.split("-")[0]
            g_ = GRUP.get(f)
            m = _kind_weight(kw, k) * (DAYAN_PAY if k.endswith("-dayan") else 1.0) * SEYREK.get("-".join(k.split("-")[:2]), 1.0) * _bol(k)
            dolu = grup_sinir and g_ is not None and grup[g_] >= grup_cap[g_]
            if dolu:
                continue
            credit[k] += m * hiz[k]
            took = False
            while len(kept) < limit and idx[k] < len(by_kind[k]):
                erken = credit[k] < 1 and not (k in nadir and not per[k])
                # Başka türün zaten kapsadığı olay yeni izlere engel olmasın.
                if k in aday and not (izler(by_kind[k][idx[k]]) - kapsam):
                    xs, i = by_kind[k], idx[k]
                    for j in aday[k]:
                        if j > i and izler(xs[j]) - kapsam:
                            xs[i], xs[j] = xs[j], xs[i]
                            break
                if erken and (not per[k] or avans <= 0 or not (izler(by_kind[k][idx[k]]) - kapsam)):
                    break
                if idx[k] >= len(by_kind[k]) or per[k] >= int(cap * m) or fam[f] >= fam_cap.get(f, limit) \
                        or (grup_sinir and g_ is not None and grup[g_] >= grup_cap[g_]):
                    break
                row = by_kind[k][idx[k]]
                idx[k] += 1
                batch = [row]
                if "ikiz_id" in row:
                    batch = pairs.pop(unit(row), [])
                    if row.get("block19") and not valid_block(batch):
                        continue
                    if len(batch) != (4 if row.get("block19") else row.get("ikiz_adet", 2)) or any(x["kind"] != k for x in batch):
                        continue
                n = len(batch)
                if erken and n > avans:
                    if "ikiz_id" in row:
                        pairs[unit(row)] = batch
                    idx[k] -= 1
                    break
                if (len(kept) + n > limit or per[k] + n > int(cap * m)
                        or fam[f] + n > fam_cap.get(f, limit)
                        or (grup_sinir and g_ is not None and grup[g_] + n > grup_cap[g_])):
                    continue
                counts = Counter((f, skel(a)) for x in batch for _, a in turns(x))
                kalip_tetik = [key for key, v in counts.items()
                               if len(key[1].replace("«T»", "").strip()) >= 20 and kalip[key] + v > kalip_cap[f]]
                cv = Counter(c for x in batch for c in _cevaplar(x))
                ayni_tetik = [c for c, v in cv.items() if AYNI_CEVAP_SINIR > 0 and ayni[c] + v > AYNI_CEVAP_SINIR]
                if kalip_tetik or ayni_tetik:
                    if iz is not None:
                        iz.append(_ret_kaydi(batch, k, "kalip" if kalip_tetik else "ayni", kalip_tetik, ayni_tetik))
                    if kalip_tetik:
                        kalip_atilan[f] += n
                    else:
                        ayni_atilan += n
                    continue
                ayni.update(cv)
                kalip.update(counts)
                if erken:
                    avans -= n
                for x in batch:
                    kapsam.update(izler(x))
                kept.extend(batch)
                per[k] += n
                fam[f] += n
                grup[g_] += n
                credit[k] -= n
                took = True
            if took or (credit[k] < 1 and idx[k] < len(by_kind[k]) and per[k] < int(cap * m)
                        and fam[f] < fam_cap.get(f, limit)):
                alive.append(k)
        kinds = alive
    rng.shuffle(kept)
    select.kalip_atilan = dict(kalip_atilan)  # istatistik (kurgu.json "kalip_atilan")
    select.ayni_cevap_atilan = ayni_atilan  # istatistik (kurgu.json "ayni_cevap_atilan")
    return kept, per, fam


def _ret_kaydi(batch: list[dict], kind: str, neden: str, kalip_tetik: list, ayni_tetik: list) -> dict:
    """Bir reddin izi (K01): ilk neden, ikisi birden mi, tetikleyen cevap ve turdaki yeri (son/ara)"""
    from .cesitlilik import skel, turns
    ks, ac = {key[1] for key in kalip_tetik}, set(ayni_tetik)
    yer = []
    for x in batch:
        ts = turns(x)
        for i, (_, a) in enumerate(ts):
            a = (a or "").strip()
            son = "son" if i == len(ts) - 1 else "ara"
            if a in ac:
                yer.append(("ayni", son))
            elif skel(a) in ks:
                yer.append(("kalip", son))
    row = batch[0]
    return {"kind": kind, "aile": kind.split("-")[0], "neden": neden, "ikisi": bool(kalip_tetik and ayni_tetik),
            "n": len(batch), "ikiz": row.get("block19") or row.get("ikiz_id"), "yer": yer,
            "ayni": sorted(ac), "kalip": sorted(ks)}


def grup_paylari(fam: Counter) -> dict[str, float]:
    """Seçilen setin dört gruba dağılımı (pay)"""
    n = sum(fam.values()) or 1
    c = Counter()
    for f, k in fam.items():
        c[GRUP.get(f, "?")] += k
    return {g: round(v / n, 3) for g, v in c.most_common()}


def _karantina(rows, blocked):
    """Çelişkili görünen bağlamı bütün ikizleriyle dışarıda tut."""
    from .r11 import contexts
    seen, bad, groups = {}, set(), set()
    for r in rows:
        for k,v in contexts(r):
            if k in blocked or seen.setdefault(k,v) != v:
                bad.add(k)
    del seen
    reject = set()
    for i,r in enumerate(rows):
        if any(k in bad for k,_ in contexts(r)):
            reject.add(i)
            if "ikiz_id" in r:
                groups.add(r["ikiz_id"])
    return [r for i,r in enumerate(rows) if i not in reject and r.get("ikiz_id") not in groups]


def build(src: Path, out: Path | None, limit: int = 300000, seed: int = 11, texts_path: Path | None = None,
          ilce: Path | None = None, rows_in: list[Path] | None = None, rows_out: Path | None = None, rows_max: int = 0,
          weights: dict[str, float] | None = None, kind_weights: dict[str, float] | None = None, tokenizer=None, quarantine=None) -> dict:
    """out=None: seçim yapılmaz (uzun koşuda ilçe ilçe havuza yazmak için rows_out ile kullanılır)."""
    rng = random.Random(seed)
    texts = {}  # 2026-12-30: dış kütüphane metni yok (kitaplik.py kendi metnimizi kasaba kaydından kurar)
    rows = generate(src, rng, texts, ilce)
    audit = {}
    if rows_out:
        # Havuz parçası da pay kurallarıyla seçilir (rastgele kesit ilçe gibi küçük aileleri boğardı)
        if rows_max:
            pool, _, _, audit["ilce_secim"] = _secim(rows, rows_max, rng, tokenizer=tokenizer)
        else:
            pool = rows
        Path(rows_out).parent.mkdir(parents=True, exist_ok=True)
        with _open(Path(rows_out), "wt") as f:
            for r in pool:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    havuz = 0
    for p in rows_in or []:
        for r in _lines(Path(p)):
            _dogrula(r)
            rows.append(r)
            havuz += 1
    stats = {**audit, "uretilen": len(rows) - havuz, "havuzdan": havuz, "kasaba_kaynak": str(src), "kitaplik": "orion-kendi"}
    if out is None:
        return stats
    # 2026-12-10 veri denetimi: kanıtlı kirli satır (yanlış hesaplı altın cevap, boş, şablon artığı, sayısal çelişki) atılır
    from .veri_denetim import ayikla
    # Eski havuzda yarışmaya aktarılırken tahtası kaybolmuş sorular
    # olabilir. Yanıttan ipucu üretme ve eksik kaydı seçme.
    def eksik_tahta(r):
        if not r["kind"].startswith("buyuk-soru"):
            return False
        from .cesitlilik import turns
        return any(a.startswith("Tahtadaki kelime ") and "tahtada:" not in q
                   for q, a in turns(r))
    n_raw = len(rows)
    rows = [r for r in rows if not eksik_tahta(r)]
    stats["eksik_tahta"] = n_raw - len(rows)
    rows, denetim = ayikla(rows)
    if rows_in:
        # Kaynak, ajan veya denetim işaretleri farklı olsa da model aynı
        # girdiyi ve aynı yanıt dizisini görür. Eksik kalan ikizi select eler.
        from .cesitlilik import turns
        visible = {}
        for r in rows:
            key = (r.get("bilgi") or "", tuple((q.strip(), a.strip()) for q, a in turns(r)))
            visible.setdefault(key, r)
        stats["gorunur_tekrar"] = len(rows) - len(visible)
        rows = list(visible.values())
        del visible
    if quarantine is not None:
        initial = len(rows)
        rows = _karantina(rows, {x[0] for x in json.loads(Path(quarantine).read_text(encoding="utf8"))})
        stats["karantina"] = initial-len(rows)
    stats["uygun_turler"] = dict(Counter(r["kind"] for r in rows))
    kept, per, fam, stats["secim"] = _secim(rows, limit, rng, weights, kind_weights, tokenizer)
    out.parent.mkdir(parents=True, exist_ok=True)
    with _open(out, "wt") as f:
        for r in kept:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    from .cesitlilik import baglam, report
    return {"toplam": len(kept), "turler": dict(per), "aileler": dict(fam), "gruplar": grup_paylari(fam), "cesitlilik": report(kept),
            **baglam(kept), "kalip_atilan": getattr(select, "kalip_atilan", {}), "ayni_cevap_atilan": getattr(select, "ayni_cevap_atilan", 0), "ayni_cevap_sinir": AYNI_CEVAP_SINIR, "denetim": denetim, **stats, **({"oz_sinav_carpan": weights} if weights else {}),
            **({"oz_sinav_tur_carpan": kind_weights} if kind_weights else {})}


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="Kurgu kasaba diyalogları")
    ap.add_argument("src")
    ap.add_argument("out", help="seçilmiş eğitim dosyası; '-' ise seçim yapılmaz (yalnız --rows-out)")
    ap.add_argument("--limit", type=int, default=300000)  # 2026-12-03: 20000 → 26000; 2026-12-04: → 40000; 2026-12-05: → 80000; 2026-12-13 (sahibin onayı): → 200000; 2026-12-30 (sahibin onayı, Codex R21b ölçüsü): → 300000
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--stats")
    # 2026-12-04: ilçe ve uzun koşu havuzu
    ap.add_argument("--ilce", help="export-ilce ilçe kayıtları (jsonl/.gz)")
    ap.add_argument("--rows-out", help="üretilen satırları seçimsiz yaz (havuz parçası)")
    ap.add_argument("--rows-max", type=int, default=0, help="havuz parçasına en çok bu kadar satır (rastgele)")
    ap.add_argument("--rows-in", nargs="*", default=[], help="önceden üretilmiş havuz parçaları; seçime katılır")
    ap.add_argument("--weights", help="öz sınav carpan.json (aile → çarpan); yoksa paylar aynen")
    ap.add_argument("--karantina", type=Path, help="R10 engelli bağlamlar ve havuz içi cevap denetimi")
    ap.add_argument("--tokenizer", type=Path, help="Yerel R9 17408 adayıyla pencereyi ölç")
    a = ap.parse_args(argv)
    tokenizer = None
    if a.tokenizer:
        from .dialog_guard import checked, identity
        tokenizer = checked(a.tokenizer)
        if identity(tokenizer) != "303a724ef15ff5388cc60d4c48a10224b82c70caacabd96397d5c9409510bf93":
            raise ValueError("R9 tokenizer kimliği uyuşmuyor")
    wts = kwts = None
    if a.weights and Path(a.weights).exists():
        cj = json.loads(Path(a.weights).read_text(encoding="utf-8"))
        wts, kwts = cj.get("carpan") or None, cj.get("tur_carpan") or None
        if cj.get("hata_carpan"):  # hata madenciliği: biçime göre ders aileleri (aile çarpanıyla çarpılır, sınırlı)
            from .hata_maden import birlestir as _hb
            wts = _hb(wts or {}, cj["hata_carpan"])
    st = build(Path(a.src), None if a.out == "-" else Path(a.out), a.limit, a.seed, None,
               Path(a.ilce) if a.ilce else None, [Path(x) for x in a.rows_in], Path(a.rows_out) if a.rows_out else None, a.rows_max, wts, kwts, tokenizer, a.karantina)
    print(json.dumps({k: v for k, v in st.items() if k != "turler"}, ensure_ascii=False))
    if a.stats:
        Path(a.stats).write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
