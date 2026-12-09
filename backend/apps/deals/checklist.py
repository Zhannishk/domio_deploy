"""Default checklist template. Extend here for cash, mortgage, multi-owner and representative scenarios.

Each entry: (stage, title, mandatory). Mortgage and combined deals add financing tasks.
"""

from apps.deals.models import PaymentMethod

DEFAULT_STAGES = [
    "TERMS_AGREEMENT",
    "DOCUMENT_COLLECTION",
    "PROPERTY_VERIFICATION",
    "PROFESSIONAL_REVIEW",
    "PAYMENT_PREPARATION",
    "REGISTRATION",
    "COMPLETION",
]

BASE_TASKS = [
    ("TERMS_AGREEMENT", "Согласовать условия сделки обеими сторонами", True),
    ("DOCUMENT_COLLECTION", "Загрузить правоустанавливающие документы продавца", True),
    ("DOCUMENT_COLLECTION", "Загрузить документы покупателя", True),
    ("PROPERTY_VERIFICATION", "Проверить право собственности на объект", True),
    ("PROFESSIONAL_REVIEW", "Получить заключение юриста", False),
    ("PAYMENT_PREPARATION", "Подготовить расчёт и подтвердить порядок оплаты", True),
    ("REGISTRATION", "Подать документы на регистрацию перехода права", True),
    ("COMPLETION", "Подтвердить передачу объекта и взаиморасчёты", True),
]

FINANCING_TASKS = {
    PaymentMethod.MORTGAGE: [
        ("PAYMENT_PREPARATION", "Получить одобрение ипотечного кредита", True),
        ("PAYMENT_PREPARATION", "Согласовать страхование и оценку залога", True),
    ],
    PaymentMethod.COMBINED: [
        ("PAYMENT_PREPARATION", "Получить одобрение ипотечного кредита на часть суммы", True),
    ],
}


def checklist_for(payment_method: str) -> list[tuple[str, str, bool]]:
    return BASE_TASKS + FINANCING_TASKS.get(payment_method, [])
