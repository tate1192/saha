# Field Operation Forms Mobile

Formlar için mobil API. `field_operation_forms` **kuruluysa** kullanılır; iş
listesi uygulaması yalnız `field_operation_mobile_api` kurar (o modül bu
modüle ve `field_operation_forms`'a bağımlı değildir).

`depends`: `field_operation_mobile_api` + `field_operation_forms`. Kimlik
doğrulama, token yenileme ve ortak hata/idempotency yardımcıları
`field_operation_mobile_api`'den gelir; uçlar aynı `/api/mobile/v1` öneki ve
aynı bearer token altındadır.

## Uçlar

| Metot | Yol | Ne yapar |
|---|---|---|
| GET | `/api/mobile/v1/forms` | kendi form kuyruğu (`status`, `q`, `limit`, `offset`, `mine`) |
| GET | `/api/mobile/v1/jobs/<id>/forms` | bir işin formları |
| GET | `/api/mobile/v1/forms/<id>` | form şeması + değerler + satırlar |
| POST | `/api/mobile/v1/forms/<id>` | beyaz listedeki alanları ve satırları kaydet |
| POST | `/api/mobile/v1/forms/<id>/signature` | müşteri/personel imzası (base64 PNG) |
| POST | `/api/mobile/v1/forms/<id>/complete` | new → completed (imzalar tamamsa) |
| GET | `/api/mobile/v1/meta/forms?type=<t>` | form + hizmet tipi alan şeması |
| GET | `/api/mobile/v1/meta/service-types` | kurulu form eklentileri |
| GET | `/api/mobile/v1/meta/forms-queue` | form-only istemcinin kuyruk modülünü gördüğünü doğrular |

Form alanları ve satır şemaları `schema.py`'de (whitelist, hizmet tipi
eklentileri, imza alanları); kuyruk ucu `controllers/queue.py`, form uçları
`controllers/forms.py`, meta uçları `controllers/meta.py`.

## Kurulum / test

```bash
odoo-bin -c odoo.conf -d <db> -i field_operation_forms_mobile --stop-after-init
odoo-bin -c odoo.conf -d <db> -u field_operation_forms_mobile \
  --test-enable --test-tags=/field_operation_forms_mobile --stop-after-init
```

## Davranış

- **Çevrimdışı:** Kaydet/imza/tamamla çağrıları outbox'a yazılır.
- **Çakışma (409):** Ofis aynı formu değiştirdiyse `X-Expected-Write-Date` /
  `expected_write_date` ile `CONFLICT` döner; istemci alan alan "Benimki /
  Ofisinki" ekranı çıkarır.
- **İmza:** İmza uçtan uca `customer_signature` + `staff_signature` yazar;
  `signed` iki imza gelince hesaplanır.
