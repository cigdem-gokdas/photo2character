<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="art/tr/hero-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="art/tr/hero-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="art/tr/hero-dark.svg">
  <img src="art/tr/hero-light.svg" width="860" alt="photo2character. Bir fotoğraf ver, minik çizgi film hâlin çıksın: sayfanda yürüsün, tıklasın, konuşsun. 19 hareket, Türkçe ve İngilizce dudak senkronu. Noktalardan oluşan, saçı örgülü bir kız kolunu kaldırıp el sallıyor.">
</picture>

# photo2character

[English](README.md)

Portfolyolar ve ziyaretçisini bir karakterin karşılamasını isteyen sayfalar için. photo2character fotoğraftan saçı, teni, gözlüğü, sakalı ve kıyafeti okur, Blender'da koca kafalı bir çizgi film karakteri modeller; iskeleti, konuşan yüzü ve hareketleri olan bir GLB verir. Küçük bir oynatıcı onu sayfana koyar. Ekran kartı da ücretli servis de gerekmez.

<img src="docs/page.webp" width="860" alt="Kayıt: karakter bir portfolyo sayfasında el sallıyor, Work düğmesine koşup parmağıyla basıyor, bölüm açılıyor, konuşma balonuyla anlatıp sonraki düğmeye geçiyor">

Bu, [examples/page](examples/page/index.html) sayfasının kaydı. Düğmeye yürüyor, dokunuyor ve düğme gerçekten tıklanıyor.

<img src="docs/people.webp" width="860" alt="Altı çift: solda fotoğraf, sağda ondan yapılan karakter; saç, ten ve kıyafet renkleri aynı">

Aracın altı fotoğraftan kendi başına çıkardıkları. Fotoğraflardaki kişiler bilgisayarda üretildi. Kıyafete basit bakıyor: salopet tişört ve kot oldu, mavi gömlek kazak oldu. Gömleği sen ya da Claude tek ayarla düzeltirsiniz (`top.kind=shirt`); salopet henüz kıyafetler arasında yok.

<img src="docs/styles.webp" width="860" alt="Altı karakter: puantiyeli elbise, örgülü saç ve sarı ceket, kıvırcık saç, gözlük ve kapüşonlu, başörtüsü ve çizgili kazak, kırmızı şapka ve ekose gömlek, sakal ve blazer">

Ayarlarla yapılabilenler: saç, başlık, gözlük, sakal, kıyafet, desen.

## Çalıştır

Linux ya da WSL, [Blender](https://www.blender.org/download/) 4.2 veya üstü ve [uv](https://docs.astral.sh/uv/) gerekir. Blender PATH'te değilse `BLENDER` değişkenine program dosyasının yolunu yaz. İlk fotoğrafta 51 MB model indirilir.

```bash
git clone https://github.com/cigdem-gokdas/photo2character && cd photo2character
uv sync
uv run photo2character doctor                    # eksik olanı söyler
uv run photo2character build examples/ayla.jpg
```

Yaklaşık 20 saniye sonra (Ryzen 5 7500F) `out/ayla` klasöründe şunlar olur:

| Dosya | |
|---|---|
| `character.glb` | web için karakter, yaklaşık 6 MB, sade glTF 2.0 |
| `character.blend` | aynısı, Blender için |
| `preview.png` | resmi |
| `recipe.json` | fotoğraftan okunanlar; değiştirip yeniden oluşturabilirsin |

Yanlış okunanı düzelt ya da fotoğraf yerine bir tariften başla:

```bash
uv run photo2character build examples/ayla.jpg --set hair.tied=braids --set top.kind=jacket
uv run photo2character settings                  # bütün ayarlar ve değerleri
```

Düğmeli bir sayfa istersen `uv run photo2character web` Türkçe ya da İngilizce bir sayfa açar: fotoğrafı bırak, ayarları değiştir, oluştur, hareketleri dene, konuştur. Fotoğraf bilgisayarından çıkmaz.

## Sayfana koy

```bash
uv run photo2character player sitem/player       # üç küçük JavaScript dosyasını kopyalar
```

`character.glb` dosyasını sayfanın yanına koy, sonra:

```html
<script type="importmap">{"imports": {
  "three": "https://cdn.jsdelivr.net/npm/three@0.186.0/build/three.module.js",
  "three/addons/": "https://cdn.jsdelivr.net/npm/three@0.186.0/examples/jsm/"}}</script>
<script type="module">
import { Companion } from "./player/companion.js";

const c = await Companion.create("character.glb", { size: 220 });
await c.play("Wave");
await c.click("#projeler");                      // yanına yürür, dokunur, tıklar
await c.say("Bunlar benim projelerim.", { lang: "tr" });
await c.say("These are my projects.", { lang: "en" });
c.roam();                                        // kendi hâlinde dolaşır
</script>
```

| Çağrı | Ne yapar |
|---|---|
| `go(yer)` | bir öğeye ya da `{x, y}` noktasına yürür veya koşar |
| `click(öğe)` | yanına gider, dokunur ve tıklar |
| `say(metin, {lang, audio, mute, bubble})` | dudaklarını oynatarak konuşur: ziyaretçinin tarayıcı sesiyle, senin kaydınla ya da sessiz |
| `play(hareket)` | liste aşağıda |
| `mood(ad)` | neutral, happy, laugh, wink, calm, think, sad, angry, surprised |
| `guide(adımlar)` | tur: `[{go: "#about", say: "..."}, {click: "#work"}, {play: "Flip"}]` |
| `roam()` | boş kaldıkça dolaşır, küçük şeyler yapar |

Fare imlecine bakar, üstüne tıklanınca bir hareket yapar (`onpoke` ile değişir). Hareketi azaltmayı seçen ziyaretçilerde yürümez, dolaşmaz. Tarayıcılar sesi ancak ziyaretçi bir yere tıkladıktan ya da bir şey yazdıktan sonra çalar. Kendi three.js sahnende `character.js` içindeki `Character` sınıfını kullan.

<img src="docs/motions.webp" width="860" alt="Bir karakterin on pozu: el sallama, göz kırparak tamam işareti, beğenme, alkış, düşünme, zıplama, takla, dans, eğilme, sevinme">

Hareketler: Idle, Walk, Run, Dance, Talk, Clap, Wave, Ok, ThumbsUp, Nod, Shake, Tap, Point, Bow, Think, Jump, Flip, Turn, Cheer. Yenisini eklemek [motions.py](photo2character/blender/motions.py) içine birkaç ana poz yazmaktır. Kemikler Mixamo adlarını taşır; yüzde 15 Oculus konuşma şekli ve göz kapağı, kaş, gülümseme için bilinen ARKit adları var, yani başka araçlar da onu oynatabilir.

## Claude ile

Claude fotoğrafa bakar, aracın yanlış okuduğunu düzeltir, sonucu fotoğrafla karşılaştırır, istersen sayfandaki turu da yazar. `PHOTO2CHARACTER_PROJECT` değişkenini klonladığın klasöre ayarla, sonra:

```text
/plugin marketplace add cigdem-gokdas/photo2character
/plugin install photo2character@photo2character
```

Skill ve MCP sunucusu birlikte gelir. Başka bir MCP istemcisinde `uv run --script plugin/mcp/server.py` komutunu kullan.

## Nasıl çalışır

<picture>
  <source media="(max-width: 600px) and (prefers-color-scheme: dark)" srcset="art/tr/flow-mobile-dark.svg">
  <source media="(max-width: 600px)" srcset="art/tr/flow-mobile-light.svg">
  <source media="(prefers-color-scheme: dark)" srcset="art/tr/flow-dark.svg">
  <img src="art/tr/flow-light.svg" width="860" alt="Fotoğraftan web sayfasına: MediaPipe fotoğrafı elle değiştirilebilen bir tarife çevirir, Blender karakteri modeller, GLB gövdeyi, yüzü ve hareketleri taşır, three.js onu sayfada oynatır">
</picture>

1. **Okuma.** MediaPipe yüzü, eklemleri, saç, ten ve kumaş alanlarını bulur. Görüntü ölçümleri bunları tarife çevirir. Renkli ışık tenden ayıklanır.
2. **Model.** Hazır ya da yapay zekâ üretimi model yok: baş, saç tutamları, kıyafet ve eller formül. Bu yüzden göz kapakları kapanır, ağız açılır, her parmak oynar.
3. **Hareket.** Hareketler ana pozlardan oluşur; ayaklar yerde kalacak, eller hedefe varacak biçimde çözülür.
4. **Konuşma.** Metin, Türkçe ve İngilizce okunuş kurallarıyla ağız şekillerine çevrilir, sesle aynı anda oynar.

| Parça | Teknoloji | Burada ne yapar |
|---|---|---|
| Okuma | MediaPipe, NumPy, Pillow | fotoğraftan tarif, işlemcide |
| Modelleme | Blender, kendi Python'u ve OpenVDB | tariften GLB, penceresiz |
| Oynatıcı | three.js, JavaScript | yürüme, dokunma, bakış, dudak senkronu |
| Sayfa ve araçlar | Python standart kütüphanesi, MCP | yerel düzenleyici, komut satırı, Claude |
| Kalite | pytest, Ruff, GitHub Actions | her push'ta testler |

## Testler

`uv run pytest` 36 test çalıştırır. Biri baştan sona karakter oluşturur ve Blender ister, üçü Node ister; bunlar yoksa atlanır.

## Sınırlar

- Benzerlik çizgi filmdeki kadardır: renkler, saç, kıyafet ve aksesuar benzer, yüzün birebir aynısı çıkmaz.
- Tek kişi, yüzü kameraya dönük. Fotoğrafta bacaklar yoksa pantolon ve ayakkabı uydurulur.
- At kuyruğu, örgü, topuz, fiyonk ve taç fotoğraftan okunmaz. Kendin ayarla ya da Claude'a bırak.
- Kıyafetteki baskılar kopyalanmaz. Desenler: çizgi, ince çizgi, ekose, puantiye.
- Dudak senkronu Türkçe ve İngilizce için. Ses ziyaretçinin tarayıcısına bağlı; ses yoksa yalnız dudaklar oynar.
- Yerel sayfa ve örnek, three.js'i internetten yükler.

## Lisans

[Apache 2.0](LICENSE). Yeniden dağıtırsan [NOTICE](NOTICE) dosyasını da koru. MediaPipe modelleri depoda yok, indirilir; onlar da Apache 2.0. Birinin fotoğrafından karakter yapmadan önce iznini al.
