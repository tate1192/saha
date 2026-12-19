# Field Operation Pest IPM

> Haşere kontrol servisleri için entegre zararlı yönetimi (IPM) izleme katmanı.
> Softteknik Bilişim · Odoo 19 · AGPL-3 · sürüm `19.0.1.7.0`

## 1. Genel Bakış

`field_operation_pest` modülünün servis odaklı pest kayıtlarının yanında,
saha izleme verisini tutar:

- **IPM Sites** (`field.operation.pest.site`): müşteri tesisi, adres,
  kroki/kat planı görseli ve istasyon sayısı. Müşteri + tesis adı yalnız aktif
  kayıtlar arasında tekildir; arşivlenen tesisin adı yeniden kullanılabilir.
  İstasyonu veya CAPA aksiyonu olan tesis silinemez (arşivlenir); CAPA kayıtları
  denetim kanıtı olduğu için tesisle birlikte silinmez.
- **Monitoring Stations** (`field.operation.pest.station`): tuzak/istasyon
  kaydı; tip (yem, yapışkan, ışık, feromon, diğer), konum, kroki üzerindeki
  yüzde koordinatı, varsayılan eşik modu/değeri, zararlı türü bazlı eşik
  satırları, hedef zararlı türleri, tekil `IPM-` referansı ve QR kodu. Tespiti,
  muayenesi veya CAPA aksiyonu olan istasyon silinemez; arşivlenir.
- **Station Checks** (`field.operation.pest.check`): rutin istasyon muayenesi;
  tarih, teknisyen, servis bağlantısı, sonuç (Aktivite Yok / Aktivite Var),
  istasyon durumu (Sağlam / Hasarlı / Kayıp / Temizlik Gerekli), sonraki
  kontrol tarihi, fotoğraf, not ve bağlı tespitler. Aktivite olmasa da kayıt
  açılır; böylece "kontrol edildi, aktivite yok" ile "kontrol edilmedi"
  ayrılır. Referans `CHK-00001` olarak otomatik üretilir.
- **IPM Detections** (`field.operation.pest.detection`): istasyonda görülen
  zararlı kaydı; tür, tarih, gözlem türü (canlı/ölü zararlı, dışkı, hasar, iz,
  yem tüketimi, yuva, diğer), adet, şiddet, fotoğraf, koordinat, pest servisi
  (`field.operation`) bağlantısı, opsiyonel istasyon muayenesi, alınan
  aksiyon/öneri ve eşik aşım bayrağı. Servis bağlantısı pest servisi olmalı,
  aynı müşteri ve şirkete ait olmalıdır. Bağlı servisteki biyosidal uygulama
  satırları (`field.operation.pesticide`) formda görünür. Enlem/boylam
  -90..90 / -180..180 aralığındadır. Normal kullanıcılar tespit silemez;
  düzeltme yöneticide kalır. Eşik aşımında eşikli tespitler için "Create CAPA"
  aksiyonu kullanılabilir.
- **Zararlı türü alt kırılımı**: `field.operation.pest.type` bu modül kurulu
  iken iki seviyeli hiyerarşi taşır (`parent_id` / `child_ids`); ör. `Fare` →
  `Ev faresi`, `Lağım faresi`. Görünen ad `Fare / Lağım faresi` olur.
- **CAPA Actions** (`field.operation.pest.capa`): düzeltici/önleyici faaliyet
  kaydı; tesis, istasyon/tespit bağlantısı, IPM müdahale kategorisi (dışlama /
  kanıtlayıcı önlem, sanitasyon, depolama-habitat düzenlemesi, mekanik,
  biyolojik, kimyasal, izleme/eğitim, diğer), problem, kök neden, aksiyon
  planı, sorumlu, açılış/termin/kapanış tarihleri, durum (Açık → Devam Ediyor →
  Tamamlandı → Doğrulandı / İptal) ve etkinlik doğrulaması (etkin / etkin
  değil / bekliyor, doğrulama tarihi, doğrulayan, doğrulama notu). Referans
  `CAPA-00001` olarak otomatik üretilir; termini geçmiş ve kapanmamış aksiyon
  `Gecikmiş` işaretlenir.
- **Threshold Exceeded**: eşiği aşan tespitlerin listesi.
- **IPM Trend Analysis**: tespitler üzerinde list/pivot/graph ekranları;
  pivot ve graph müşteri → lokasyon kırılımıyla, dönem sütunlarıyla çalışır.
- **IPM Trend Report (PDF)**: özet göstergeler, **muayene kapsama KPI'ları**
  (muayene sayısı, aktivite yok/var, pozitif muayene %, kontrol edilen
  istasyon / aktif istasyon ve kapsama %), dönem bazlı aktivite trend
  grafiği (CSS çubuklar; eşiği aşan dönemler sarı), müşteri → lokasyon
  satırları × dönem sütunları (adet), hiyerarşik zararlı türü dağılımı, eşik
  aşım tablosu, **problem alanları** (eşiği aşan tesisler; şiddet, etkilenen
  istasyon, aşım sayısı, en kötü adet/eşik, toplam adet), **istasyon tipine
  göre yakalama analizi** (istasyon, tespit, adet, pay, istasyon başına
  ortalama) ve **CAPA tablosu + etkinlik doğrulaması** (özet satırı: açık /
  devam ediyor / tamamlandı / doğrulandı / iptal / etkin / etkin değil /
  doğrulama bekliyor / gecikmiş). CAPA tablosu en yeni 30 aksiyonu basar,
  fazlası "Showing the latest 30 of N" notuyla belirtilir; özet satırı tüm
  kapsamı sayar. Müşteri, tesis ve zararlı türü filtresiyle (A4 yatay); en
  fazla 12 dönem sütunu taşır, daha uzun aralıkta gruplamayı kaba seçin.

## 2. Bağımlılıklar

- `field_operation_pest` — pest servis alanları, zararlı türü kataloğu
  (`field_operation_pest_common`) ve servis menüleri. Katalog modülüne
  dokunulmaz; `parent_id` / `child_ids` bu modülde `_inherit` ile eklenir, yani
  yalnız IPM kuruluyken vardır.
- Python `qrcode` (PIL ile) — istasyon QR kodu üretimi; `field_operation_machine`
  ile aynı bağımlılık.

## 3. Metrik tanımları

- **Kapsam**: seçilen tarih aralığındaki `field.operation.pest.detection`
  kayıtları; isteğe bağlı müşteri, tesis ve zararlı türü filtresi. Üst zararlı
  türü seçilince alt türleri de kapsama girer.
- **Eşik aşımı**: tespit kaydı anındaki yürürlükteki eşik modu ve değeri
  `threshold_mode` / `activity_threshold` alanlarına sunucu tarafından
  kopyalanır (snapshot); istemci/import değeri kabul edilmez. Eşik çözümü:
  önce tespit türü için istasyon eşik satırı, yoksa üst zararlı türü satırı,
  yoksa istasyonun varsayılan eşiği. `limit` modunda `count > threshold`,
  `zero` modunda `count > 0` aşım sayılır; `monitor` modunda hiçbir zaman aşım
  sayılmaz. İstasyon veya tür eşiği sonradan değişse bile eski tespitlerin
  snapshot'ı değişmez; yalnız yeni tespitler yeni eşiği alır.
- **Muayene kapsama KPI'ları**: dönem içindeki `field.operation.pest.check`
  kayıtları; müşteri/tesis filtreleri uygulanır, zararlı türü filtresi
  uygulanmaz. Kapsama % = dönemde en az bir kez kontrol edilen farklı
  istasyon / kapsamdaki aktif istasyon. Pozitif muayene % = aktivite bulunan
  muayene / toplam muayene.
- **Dönem**: ay (varsayılan), çeyrek veya yıl. Veri olmayan dönemler sıfır
  olarak görünür; trend çizgisi delikli olmaz.
- **Adet toplamı**: tespit satırlarındaki `count` alanının toplamı; müşteri
  satırı, tür kırılımı ve dönem toplamı bu değeri kullanır.
- **Tespit sayısı**: kayıt sayısı (`__count__`); adet toplamından farklıdır
  (bir tespit satırı birden fazla zararlı adedi taşıyabilir).
- **İstasyon sayısı**: dönemde en az bir tespiti olan farklı istasyon sayısı.
- **Müşteri / lokasyon satırları**: her müşteri için toplam satırı, altında
  tesis (lokasyon) satırları; dönem sütunları adet toplamını taşır.
- **Zararlı türü dağılımı**: üst tür satırı alt türlerinin toplamı (+ üst türe
  doğrudan girilen tespitler), altında girintili alt tür satırları.
- **Eşik aşım tablosu**: en güncel 10 tespit; toplam aşım sayısı özette tam
  görünür, tablo kısaltıldığında raporda "Showing the latest 10 of N" notu
  basılır.
- **Aktivite trend grafiği**: dönem başına toplam zararlı adedi; çubuk
  yüksekliği en yüksek döneme oranlıdır (tepe dönem 62px), o dönemde eşiği
  aşan tespit varsa çubuk amber (`#facc15`), yoksa çay yeşilidir (`#1e5b3e`).
- **Yakalama (catch) analizi**: dönemde tespit olan istasyonların tipi (yem,
  yapışkan, ışık, feromon, diğer) bazında istasyon sayısı, tespit sayısı,
  zararlı adedi, payı ve istasyon başına ortalama adedi.
- **Problem alanları**: yalnız eşiği aşan tespiti olan tesisler; satır bazında
  en yüksek tespit şiddeti (Düşük/Orta/Yüksek), etkilenen farklı istasyon
  sayısı, aşım sayısı, en kötü `adet / eşik` ve tesisteki toplam adet. Sıralama
  şiddet → aşım sayısı → toplam adet; en fazla 10 tesis listelenir, fazlası
  notla belirtilir.
- **CAPA kapsamı**: dönemle kesişen aksiyonlar (açılış tarihi dönem sonundan
  önce/aynı ve kapanış tarihi yok ya da dönem başından sonra/aynı). Müşteri ve
  tesis filtreleri uygulanır; zararlı türü filtresi CAPA'ya uygulanmaz. Tablo en
  yeni 30 kaydı gösterir (`CAPA_REPORT_LIMIT`), özet satırı tüm kapsamı sayar;
  kırpıldığında not basılır.
- **CAPA tutarlılığı**: kapanmış her durum (tamamlandı/doğrulandı/iptal)
  kapanış tarihi ister; açık veya devam eden aksiyonun kapanış tarihi olamaz;
  doğrulama alanları (tarih, doğrulayan, sonuç) birlikte doldurulur; doğrulama
  tarihi kapanıştan önce olamaz; tamamlanmış/doğrulanmış aksiyon kök neden ister.
  Aksiyonlar şirket kayıt kuralına tabidir.
- **Gecikmiş aksiyon**: termin tarihi bugünden önce ve durum Açık / Devam
  Ediyor ise doğrudur (Tamamlandı, Doğrulandı, İptal kapanmış sayılır).

## 4. Kroki ve koordinat

Kroki `floor_plan` binary alanında `ir.attachment` olarak tutulur; istasyon
koordinatları sayfanın sol-üst köşesinden itibaren yüzde (0-100) değeridir ve
`@api.constrains` ile sınırlanır. Bu sürümde kroki görseli formda gösterilir;
istasyon işaretlerinin görsel üzerine çizilmesi sonraki iterasyonda OWL
bileşeniyle eklenecektir.

## 5. Kurulum ve test

    odoo-bin -d <db> -i field_operation_pest_ipm --stop-after-init

    odoo-bin -d <db> -u field_operation_pest_ipm --test-enable \
        --test-tags /field_operation_pest_ipm --stop-after-init

## 6. Sınırlar

- Kroki etkileşimli değildir; istasyon koordinatları kayıt altına alınır,
  görsel üzerine yerleştirme henüz yoktur.
- Eşikler istasyon varsayılanı + zararlı türü satırı düzeyindedir; tesis/bölge
  bazlı ayrı eşik profili ve dönemsel kümülatif eşikler yoktur.
- QR kodu istasyon referansını taşır (`IPM-STATION:<referans>`); mobil okutma
  akışı bu modülün kapsamında değildir.
- Zararlı türü alt kırılımı iki seviyeyle sınırlıdır; `forms_pest` ve
  `field_operation_mobile_api` gibi kardeş modüller hiyerarşiyi görmez (alanlar
  yalnız IPM kuruluyken vardır).
- IPM menüleri ve ekranları `service_group_all` (Head Office) grubuna açıktır;
  saha çalışanı (`service_group_worker`) IPM modellerine ACL üzerinden erişemez.
- Trend grafiği JS/canvas kullanmadan CSS çubuklarla çizilir (wkhtmltopdf
  uyumu); çizgi grafiği yoktur. Eşik aşan dönemler hem amber renkle hem `*`
  işaretiyle gösterilir (siyah-beyaz basım için).
- İstasyon kayıp/hasar durumu muayene kaydında tutulur; yıllık derin
  değerlendirme tarihi alanı ve otomatik muayene planlama hâlâ yoktur.
- Muayene kayıtları ve istasyonlar varsayılan olarak ofis/Head Office
  gruplarına açıktır; saha çalışanı erişimi için atama tabanlı kural ayrı iş.
- Doğrulanmış (`verified`) CAPA için doğrulama tarihi, doğrulayan ve etkinlik
  sonucu zorunludur; etkinlik alanlarından biri girildiyse üçü birlikte
  doldurulmalıdır.
