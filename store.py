from datetime import date
from typing import Optional



products_db: list[dict] = [
    {
        "id": 1,
        "name": "Sandwich jambon",
        "description": "Pain frais, jambon, beurre",
        "price_cents": 350,
        "stock_quantity": 10,
        "is_available": True,
        "is_active": True,
    },
    {
        "id": 2,
        "name": "Salade César",
        "description": "Salade, poulet, parmesan",
        "price_cents": 500,
        "stock_quantity": 4,
        "is_available": True,
        "is_active": True,
    },
    {
        "id": 3,
        "name": "Cookie",
        "description": "Pépites de chocolat",
        "price_cents": 120,
        "stock_quantity": 8,
        "is_available": True,
        "is_active": True,
    },
]
_next_product_id: int = 4

menus_db: list[dict] = [
    {
        "id": 1,
        "name": "Menu midi",
        "description": "Formule complète du midi",
        "price_cents": 450,
        "is_active": True,
        "products": [
            {"product_id": 1, "quantity": 1},
            {"product_id": 3, "quantity": 1},
        ],
        "availability": [
            {"weekday": 1, "start_date": None, "end_date": None},
            {"weekday": 2, "start_date": None, "end_date": None},
            {"weekday": 3, "start_date": None, "end_date": None},
            {"weekday": 4, "start_date": None, "end_date": None},
            {"weekday": 5, "start_date": None, "end_date": None},
        ],
    },
    {
        "id": 2,
        "name": "Menu de Noël",
        "description": "Spécial fêtes",
        "price_cents": 900,
        "is_active": True,
        "products": [
            {"product_id": 2, "quantity": 1},
            {"product_id": 3, "quantity": 2},
        ],
        "availability": [
            {"weekday": None, "start_date": date(2026, 12, 20), "end_date": date(2026, 12, 24)},
        ],
    },
]
_next_menu_id: int = 3

closures_db: list[dict] = [
    {"closed_date": date(2026, 12, 25), "reason": "Noël"},
    {"closed_date": date(2027, 1, 1), "reason": "Jour de l'an"},
]

reservations_db: list[dict] = []
_next_reservation_id: int = 1


def next_product_id() -> int:
    global _next_product_id
    pid = _next_product_id
    _next_product_id += 1
    return pid


def next_menu_id() -> int:
    global _next_menu_id
    mid = _next_menu_id
    _next_menu_id += 1
    return mid


def next_reservation_id() -> int:
    global _next_reservation_id
    rid = _next_reservation_id
    _next_reservation_id += 1
    return rid


def find_product(pid: int) -> Optional[dict]:
    for product in products_db:
        if product["id"] == pid:
            return product
    return None


def find_menu(mid: int) -> Optional[dict]:
    for menu in menus_db:
        if menu["id"] == mid:
            return menu
    return None


def find_closure(target_date: date) -> Optional[dict]:
    for closure in closures_db:
        if closure["closed_date"] == target_date:
            return closure
    return None


def find_reservation(rid: int) -> Optional[dict]:
    for reservation in reservations_db:
        if reservation["id"] == rid:
            return reservation
    return None


def is_menu_available_on(menu: dict, target_date: date) -> bool:
    """Vérifie si un menu est proposé à la date demandée (jour de semaine ou période)."""
    rules = menu["availability"]
    if not rules:
        return True

    target_weekday = target_date.isoweekday()  # 1 = lundi .. 7 = dimanche
    for rule in rules:
        if rule["weekday"] is not None and rule["weekday"] == target_weekday:
            return True
        if rule["start_date"] is not None and rule["end_date"] is not None:
            if rule["start_date"] <= target_date <= rule["end_date"]:
                return True
    return False


def format_menu(menu: dict) -> dict:
    """Enrichit les produits du menu avec leur nom pour le front-end."""
    formatted_products = []
    for entry in menu["products"]:
        product = find_product(entry["product_id"])
        formatted_products.append(
            {
                "product_id": entry["product_id"],
                "name": product["name"] if product else "Produit inconnu",
                "quantity": entry["quantity"],
            }
        )

    formatted_availability = []
    for rule in menu["availability"]:
        if rule["weekday"] is not None:
            formatted_availability.append({"weekday": rule["weekday"]})
        else:
            formatted_availability.append(
                {
                    "start_date": rule["start_date"].isoformat(),
                    "end_date": rule["end_date"].isoformat(),
                }
            )

    return {
        "id": menu["id"],
        "name": menu["name"],
        "description": menu["description"],
        "price_cents": menu["price_cents"],
        "is_active": menu["is_active"],
        "products": formatted_products,
        "availability": formatted_availability,
    }
