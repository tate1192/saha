{
    "name": "Field Operation Forms API",
    "version": "19.0.1.2.0",
    "category": "Services/Field Service",
    "summary": "Forms mobile API: form queue, detail, save, signature, complete",
    "author": "Softteknik Bilişim",
    "website": "https://softteknik.com",
    "contributors": ["Softteknik Bilişim"],
    "images": ["static/description/icon.png"],
    "license": "AGPL-3",
    "sequence": 121,
    "depends": [
        "field_operation_api",
        "field_operation_forms",
    ],
    # Bu modul model/view/menu tanimlamiyor: kuyruk ve form uclari mevcut
    # kayitlar uzerinde calisiyor, yetkiyi field_operation_forms'un ACL'i ve
    # record rule'lari veriyor. Yuklenecek veri dosyasi yok.
    "data": [],
    "pre_init_hook": "pre_init_hook",
    "installable": True,
    "auto_install": False,
    "application": False,
}
