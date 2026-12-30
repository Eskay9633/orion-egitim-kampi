import assert from 'node:assert/strict';
import { emaQuestion } from '../src/core/engines/borsa/borsa-engine.js';
for (const [p, fast, mid, slow, label, fragment] of [
  [130.64,132.28,135.07,142.48,'DÜŞÜŞ GÜÇLÜ','Fiyat < EMA20 < EMA50 < EMA200'],
  [142.48,135.07,132.28,130.64,'YÜKSELİŞ GÜÇLÜ','Fiyat > EMA20 > EMA50 > EMA200'],
  [10,11,12,12,'DÜŞÜŞ ORTA','sırayı tamamlamıyor'],
  [12,11,10,12,'YÜKSELİŞ ORTA','sırayı tamamlamıyor'],
  [10,10,11,12,'YATAY KARIŞIK','yatay/karışık'],
] as const) {
  const result = emaQuestion('KLE/USDT',p,fast,mid,slow);
  assert.equal(result.answer,label);
  assert.ok(result.explain.includes(fragment));
  assert.ok(!result.wrong.includes(result.answer));
  console.log(label,'PASS');
}
