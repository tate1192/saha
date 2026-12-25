# Field Operation Mobile API

> Teknik modül adı `field_operation_api`. `saha-mobil` deposundaki
> `/saha` PWA'sı `field_operation_mobile` adıyla ayrı bir modüldür; bu modül
> token'lı JSON API'sini (`/api/mobile/v1`) sağlar.

Saha mobil uygulaması (`tate1192/saha-mobile-app`) için token tabanlı JSON API.
Odoo 19 uçları `/api/mobile/v1` altında; oturum, iş kaydı ve push uçları
buradan açılır. Form uçları (`/forms*`, `/meta/forms`, `/meta/service-types`)
`field_operation_forms_api` modülündedir: bu modül `field_operation_forms`'a
bağımlı değildir, form modülünü istemeyen kurulum yalnız bunu kurar.
Foto/konum uçları henüz yok.

## Uçlar

| Metot | Yol | Ne yapar |
|---|---|---|
| POST | `/api/mobile/v1/auth/login` | `login`, `password`, `device_name` → access + refresh token |
| POST | `/api/mobile/v1/auth/refresh` | refresh token'ı yenisiyle değiştirir (rotation) |
| POST | `/api/mobile/v1/auth/logout` | sunulan token'ları iptal eder |
| GET | `/api/mobile/v1/me` | kullanıcı + bağlı personel kaydı |
| GET | `/api/mobile/v1/jobs` | atanmış işler; `page`, `page_size`, `status` |
| GET | `/api/mobile/v1/jobs/<id>` | iş detayı + servis şeması + değerler + satırlar |
| POST | `/api/mobile/v1/jobs/<id>` | beyaz listedeki iş alanlarını ve satırları kaydet |
| POST | `/api/mobile/v1/jobs/<id>/status` | `progress` veya `done` |
| GET | `/api/mobile/v1/meta/jobs` | kullanıcının görebildiği iş alanları; `?type=<t>` servis bloğunu da ekler |
| GET | `/api/mobile/v1/meta/lookup` | beyaz listedeki modellerde isim araması (`model`, `q`, `limit`) |
| POST | `/api/mobile/v1/device/push` | cihazın push hedefini (FID) kaydeder/tazeler |
| POST | `/api/mobile/v1/device/push/unregister` | çıkışta cihazın push hedefini siler |

Form uçları (`GET /jobs/<id>/forms`, `GET/POST /forms/<id>`,
`/forms/<id>/signature`, `/forms/<id>/complete`, `GET /meta/forms`,
`GET /meta/service-types`) `field_operation_forms_api` modülündedir; aynı
`/api/mobile/v1` öneki ve aynı bearer token'ı kullanır.

Kimlik doğrulama: `Authorization: Bearer <access_token>` başlığı. Tarayıcı
istemcisi için CORS kapalıdır; yalnızca `field_operation_api.cors_origins`
parametresine eklenen origin'ler `OPTIONS` ön kontrolüne ve özel başlıklara
(`X-Client-Request-Id`, `X-Expected-Write-Date`) izin alır.

## Push bildirimleri (FCM HTTP v1)

İş bildirimleri Firebase Cloud Messaging HTTP v1 ile, şirketin kendi Firebase
projesinden gider; araya gateway ya da ek servis girmez, Odoo service account
JWT'sini kendisi imzalar (`requests` + `cryptography`).

- **Yapılandırma**: `field_operation.push.service_account` sistem parametresi
  service account JSON'unu ya kendisi ya da sunucudaki dosya yolunu tutar.
  Üretimde dosya yolu verilir (ör. `/etc/odoo/odoo-saha-fcm.json`, sahibi Odoo
  kullanıcısı, `chmod 600`): anahtar veritabanına ve yedeğine girmez. Anahtar
  repoya, ayar dosyasına ya da loga yazılmaz.
- **Cihaz kaydı**: uygulama girişten sonra `/device/push` ucuna Firebase
  Installation ID'sini (`target_type: "fid"`) yollar; eski sürümler klasik
  registration token'ı (`"token"`) gönderir, ikisi de desteklenir. Aynı hedef
  tekrar gelince satır tazelenir; telefona başka personel girerse satır onun
  üstüne taşınır. Çıkışta uygulama `/device/push/unregister` çağırır.
- **Tetikler**: işe **yeni** eklenen personel/takım lideri/takım şefi ve iş
  `cancel` durumuna geçince işteki herkes; değişikliği yapan kullanıcının kendi
  telefonu hariç. Cihazı kayıtlı olmayan kullanıcıya mesaj üretilmez.
- **Kuyruk**: `field.operation.push.message` satırları commit sonrası hemen
  tetiklenen `ir.cron` ile (5 dakikalık güvenlik ağı) gönderilir. FCM
  `UNREGISTERED`/404 derse cihaz satırı silinir; geçici hatalarda 5 denemeye
  kadar tekrar denenir, sonra `failed`. Gönderilmiş/başarısız kayıtlar 30 gün
  sonra günlük cron ile temizlenir.
- **Payload**: `{type: "job", job_id, event}` — `assigned` ya da `cancelled`.
  Bildirim metinleri Türkçedir; tutar/içerik taşımaz.
- **Android kanalı**: `saha_jobs` (uygulama oluşturur).

## İş şeması modüle göre gelir

`GET /jobs/<id>` yanıtı eski alanların yanında `service_type` (servis kodu),
`fields` (alan şeması), `values` (değerler) ve `lines` (satır blokları) taşır.
`fields`/`lines` sunucudaki kurulu modüllere göre kurulur:

- Taban iş alanları `JOB_FIELDS` (saha-mobile-app'in kullandığı gövde).
- `field_operation_pest` kuruluysa `pest` tipi işlerde pest alanları
  (`pest_type_ids`, `hygiene`, `application_method`, ...) ve `pesticide_ids`
  satır bloğu; `field_operation_grease_duct` kuruluysa `grease_duct` tipi
  işlerde baca alanları ve `grease_duct_ids` satırları gelir.
- `field_operation_machine` kuruluysa her işte makine alanları (`alarm_number`,
  `machine_fault`, garanti alanları; web formunda tip kapısı yok).
- Modül kurulu değilse alan modelde olmadığı için `fields_get` onu düşürür,
  satır modeli de `lines` içine girmez; `field_operation_api` servis
  modüllerine import/bağımlılık ile bağlanmaz.

`POST /jobs/<id>` gövdesi `{"values": {...}, "lines": [{"field": "...",
"records": [...]}]}` alır. Yazılabilir alanlar: `description`, `solution` ve
kurulu eklentinin `readonly` olmayan alanları; `status`/`name`/`signed` ve
müşteri/takım/tarih gibi temel alanlar yok sayılır (durum yine
`/jobs/<id>/status`). Satırlarda `id` varsa satır güncellenir, yoksa yeni satır
açılır; satır silmek ofis yetkisi (`perm_unlink`) olduğu için mobil istemci
satır silemez. İstek kaydetme, idempotency ve 409 çakışma kuralları form
kaydetme ile aynıdır.

## Güvenlik kararları

- Token'lar veritabanında yalnızca SHA-256 özetiyle durur; ham değer sadece login
  yanıtında bir kez çıkar. DB yedeği sızsa bile oturum açılamaz.
- Access token 12 saat, refresh token 30 gün; refresh her kullanımda döner.
- Login denemeleri (login + IP başına 15 dakikada 10 hata) kilitlenir; kayıtlar
  bir gün sonra temizlenir.
- CORS varsayılan kapalı. Web istemcisi için
  `field_operation_api.cors_origins` sistem parametresine virgülle ayrılmış
  origin listesi yazılır.
- Kayıt kuralları delinmez: istek kullanıcının env'ine geçirilir
  (`request.update_env(user=user)`), böylece saha personeli yalnızca kendi
  işlerini okur/yazar. API'nin kendi domain filtresi bunu daraltır, genişletmez.

## Çevrimdışı yazmalar: idempotency ve çakışma

İstemci kuyruktaki her yazmayı benzersiz bir `X-Client-Request-Id` ile gönderir.
Sunucu yazmayı işleyip cevap kaybolduğunda yapılan tekrar **aynı anahtarı**
taşır; `field.operation.mobile.request` tablosunda `(user_id, request_key)`
tekil olduğundan ikinci istek yazmayı tekrar çalıştırmaz, saklanan ilk `data`
cevabını döner.

- Yalnızca **başarılı POST yazma** yanıtları önbelleğe alınır; 4xx/5xx/HTML
  yanıtlar kaydedilmez (gerçekten yeniden denenmelidir).
- `@idempotent` yalnızca yazma uçlarında (`jobs/<id>`, `jobs/<id>/status`;
  form yazmalarında `field_operation_forms_api` aynı dekoratörü kullanır);
  okuma ve auth uçları asla önbelleğe alınmaz. Anahtar kullanıcıya bağlıdır:
  ortak cihazda bir personelin anahtarı başkasının cevabını döndürmez.
- Aynı anahtarın eşzamanlı tekrarları, yazmadan önce
  `INSERT ... ON CONFLICT DO NOTHING` ile atomik olarak rezerve edilir; bekleyen
  istek kazanan commit ettikten sonra önbelleği (gerekirse taze bağlantıdan,
  çünkü istenin REPEATABLE READ snapshot'ı commit'i görmez) okur. Anahtar
  `UNIQUE(user_id, request_key)` ile tekildir; 128 karakterden uzun anahtarlar
  400 döner.
- Kayıtlar günlük `ir.cron` ile 30 günde bir temizlenir
  (`field.operation.mobile.request.purge()`).

İş/form yanıtlarında `write_date` (naive UTC, `YYYY-MM-DD HH:MM:SS`) döner.
İstemci bu değeri bir sonraki yazmada `X-Expected-Write-Date` başlığıyla ya da
gövdedeki `expected_write_date` alanıyla geri gönderebilir. Kayıt o arada
(ofis tarafından) değişmişse **409 `CONFLICT`** döner ve `error.details`
içinde `write_date` ile güncel kayıt (`current`) bulunur; istemci yenileyip
kullanıcıya sorabilir. Başlık/alan gönderilmezse davranış eskisi gibi sürer
(eski mobil sürümlerle uyumlu).

## Kurulum

Temiz kurulum: `-i field_operation_api`. Eski adlarla (`field_operation_mobile`,
`field_operation_mobile_api`) kurulu bir veritabanına geçiş için migration
hook'u yoktur; eski kayıtları elle kaldırıp yeni adla kurun.

```bash
odoo-bin -c odoo.conf -d <db> -i field_operation_api --stop-after-init
```

Testler:

```bash
odoo-bin -c odoo.conf -d <db> -u field_operation_api \
  --test-enable --test-tags=/field_operation_api --stop-after-init
```

## Görünürlük

Alan listesi iki katmandan geçer: modüldeki beyaz liste (hangi alan hiç
konuşulabilir) ve Odoo grubu (`fields_get` kullanıcının göremediği alanı hiç
döndürmez). Müşteri fiyatı saha personeline göstermek isterse Odoo'da o
kullanıcıya yetkiyi verir; API kodu değişmez, `sudo` ile grup atlanmaz.

Durum (`status`), referans ve iş bağlantısı genel kaydetme ucundan yazılamaz;
durum yalnızca `POST /jobs/<id>/status` ucuyla `progress` veya `done` olarak
ilerler. `done`/`cancel` kapanmış iş sayılır; iptal (`cancel`) ofis yetkisidir.

## Sıradaki adım

Foto/ek yükleme (`/media`), konum (`/gps/ping`) ve hizmet tipi satırlarının
(pest/disinfect/grease_duct) uçtan uca testi. `X-Expected-Write-Date` sunucu
tarafında hazırdır; istemcinin `write_date`'i saklayıp göndermesi mobil
uygulamada ayrı bir iştir.
