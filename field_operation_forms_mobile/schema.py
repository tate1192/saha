"""Form whitelists for the mobile API.

The generic helpers (``field_schema``, ``shape``, ``writable``) stay in
``field_operation_mobile_api.schema``; what is specific to forms lives here so
the base API does not have to know that ``field_operation_forms`` exists.
"""

FORM_FIELDS = [
    "name",
    "subject",
    "status",
    "start_date",
    "end_date",
    "customer_id",
    "operation_id",
    "person_ids",
    "description",
    "solution",
    "signed",
    "customer_signed_by",
    "signed_on",
    "staff_signed_by",
]

#: Extra form fields per service type, contributed by the extension modules.
TYPE_FIELDS = {
    "pest": [
        "hygiene",
        "infestation",
        "insulation",
        "storage",
        "efk_ift",
        "monitors",
        "others",
        "residence",
        "place",
        "application_method",
        "application_place",
        "security_precautions",
        "pest_type_ids",
        "responsible_manager_id",
    ],
    "disinfect": [
        "before_ph",
        "after_ph",
        "before_cl",
        "after_cl",
    ],
    "grease_duct": [
        "grease_duct_no",
        "grease_access_status",
        "grease_access_note",
        "grease_next_cleaning_date",
        "grease_total_length",
    ],
}

#: One2many line model per service type: the field on the form, the model and
#: the columns the app may show and write.
TYPE_LINES = {
    "pest": {
        "field": "pesticide_ids",
        "model": "field.operation.forms.pest",
        "fields": ["product_id", "product_qty", "used_equipment"],
    },
    "disinfect": {
        "field": "disinfect_ids",
        "model": "field.operation.forms.disinfect",
        "fields": [
            "product_id",
            "tank_dimensions",
            "cleaning",
            "disinfection",
            "ozone",
            "filter_change",
        ],
    },
    "grease_duct": {
        "field": "grease_duct_ids",
        "model": "field.operation.forms.grease_duct",
        "fields": ["duct_type", "quantity", "length", "note"],
    },
}

SIGNATURE_FIELDS = {
    "customer": ("customer_signature", "customer_signed_by"),
    "staff": ("staff_signature", "staff_signed_by"),
}


def service_type_of(form):
    return form.service_type_id.type or ""
