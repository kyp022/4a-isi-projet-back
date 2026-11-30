from datetime import date
from typing import Optional

from fastapi import HTTPException, status
from sqlmodel import SQLModel, Session, select

from db.database import engine
from db.models import (
    ClosureDay,
    Menu,
    MenuAvailability,
    MenuProduct,
    Product,
    Reservation,
    ReservationItem,
    User,
)

# Traduction entre les statuts FR (Front / API) et EN (contrainte CHECK de Ralph en BDD)
STATUS_TO_DB = {
    "en_attente": "pending",
    "recuperee": "collected",
    "annulee": "cancelled",
    "non_honoree": "no_show",
}
STATUS_FROM_DB = {v: k for k, v in STATUS_TO_DB.items()}


def init_db() -> None:
    """Crée toutes les tables SQLite définies par Ralph si elles n'existent pas."""
    SQLModel.metadata.create_all(engine)


# --- Helpers de formatage ---

def _product_to_dict(p: Product) -> dict:
    return {
        "id": p.id,
        "name": p.name,
        "description": p.description or "",
        "price_cents": p.price_cents,
        "stock_quantity": p.stock_quantity,
        "is_available": p.is_available,
        "is_active": p.is_active,
    }


def _menu_to_dict(session: Session, menu: Menu) -> dict:
    links = session.exec(select(MenuProduct).where(MenuProduct.menu_id == menu.id)).all()
    products = []
    for link in links:
        prod = session.get(Product, link.product_id)
        products.append(
            {
                "product_id": link.product_id,
                "name": prod.name if prod else "Produit inconnu",
                "quantity": link.quantity,
            }
        )

    rules = session.exec(select(MenuAvailability).where(MenuAvailability.menu_id == menu.id)).all()
    availability = []
    for rule in rules:
        if rule.weekday is not None:
            # BDD Ralph : 0..6 -> API/Front Zyad : 1..7
            availability.append({"weekday": rule.weekday + 1})
        else:
            availability.append(
                {
                    "start_date": rule.start_date.isoformat(),
                    "end_date": rule.end_date.isoformat(),
                }
            )

    return {
        "id": menu.id,
        "name": menu.name,
        "description": menu.description or "",
        "price_cents": menu.price_cents,
        "is_active": menu.is_active,
        "products": products,
        "availability": availability,
    }


def _reservation_to_dict(session: Session, reservation: Reservation, include_username: bool = False) -> dict:
    items = session.exec(
        select(ReservationItem).where(ReservationItem.reservation_id == reservation.id)
    ).all()
    data = {
        "id": reservation.id,
        "user_id": reservation.user_id,
        "pickup_date": reservation.pickup_date.isoformat(),
        "status": STATUS_FROM_DB.get(reservation.status, reservation.status),
        "created_at": reservation.created_at.isoformat(),
        "items": [
            {
                "product_id": it.product_id,
                "menu_id": it.menu_id,
                "quantity": it.quantity,
                "unit_price_cents": it.unit_price_cents,
                "item_name_snapshot": it.item_name_snapshot,
            }
            for it in items
        ],
    }
    if include_username:
        user = session.get(User, reservation.user_id)
        data["username"] = user.username if user else "inconnu"
    return data


def _is_menu_available_on(session: Session, menu_id: int, target_date: date) -> bool:
    """Vérifie si le menu est proposé à la date demandée (weekday 0..6 ou plage de dates)."""
    rules = session.exec(select(MenuAvailability).where(MenuAvailability.menu_id == menu_id)).all()
    if not rules:
        return True

    target_weekday = target_date.weekday()  # 0 = lundi .. 6 = dimanche (schéma Ralph)
    for rule in rules:
        if rule.weekday is not None and rule.weekday == target_weekday:
            return True
        if rule.start_date is not None and rule.end_date is not None:
            if rule.start_date <= target_date <= rule.end_date:
                return True
    return False


# --- Produits ---

def list_products_db() -> list[dict]:
    with Session(engine) as session:
        return [_product_to_dict(p) for p in session.exec(select(Product)).all()]


def create_product_db(data: dict) -> dict:
    with Session(engine) as session:
        product = Product(**data, is_active=True)
        session.add(product)
        session.commit()
        session.refresh(product)
        return _product_to_dict(product)


def update_product_db(pid: int, updates: dict) -> Optional[dict]:
    with Session(engine) as session:
        product = session.get(Product, pid)
        if product is None:
            return None
        for key, value in updates.items():
            setattr(product, key, value)
        session.add(product)
        session.commit()
        session.refresh(product)
        return _product_to_dict(product)


def deactivate_product_db(pid: int) -> Optional[dict]:
    with Session(engine) as session:
        product = session.get(Product, pid)
        if product is None:
            return None
        product.is_active = False
        session.add(product)
        session.commit()
        return {"id": product.id, "is_active": False}


# --- Menus ---

def list_menus_db() -> list[dict]:
    with Session(engine) as session:
        menus = session.exec(select(Menu)).all()
        return [_menu_to_dict(session, m) for m in menus]


def create_menu_db(name: str, description: str, price_cents: int, products: list, availability: list) -> dict:
    with Session(engine) as session:
        for item in products:
            if session.get(Product, item.product_id) is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Produit {item.product_id} introuvable",
                )

        for rule in availability:
            has_weekday = rule.weekday is not None
            has_period = rule.start_date is not None and rule.end_date is not None
            if not has_weekday and not has_period:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Chaque disponibilité doit indiquer un weekday ou une période (start_date et end_date)",
                )
            if has_period and rule.start_date > rule.end_date:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="start_date doit être antérieure ou égale à end_date",
                )

        menu = Menu(name=name, description=description, price_cents=price_cents, is_active=True)
        session.add(menu)
        session.flush()  # génère menu.id dans la transaction

        for item in products:
            session.add(MenuProduct(menu_id=menu.id, product_id=item.product_id, quantity=item.quantity))

        for rule in availability:
            session.add(
                MenuAvailability(
                    menu_id=menu.id,
                    weekday=(rule.weekday - 1) if rule.weekday is not None else None,
                    start_date=rule.start_date,
                    end_date=rule.end_date,
                )
            )

        session.commit()
        session.refresh(menu)
        return _menu_to_dict(session, menu)


def deactivate_menu_db(mid: int) -> Optional[dict]:
    with Session(engine) as session:
        menu = session.get(Menu, mid)
        if menu is None:
            return None
        menu.is_active = False
        session.add(menu)
        session.commit()
        return {"id": menu.id, "is_active": False}


# --- Jours de fermeture ---

def list_closures_db() -> list[dict]:
    with Session(engine) as session:
        closures = session.exec(select(ClosureDay)).all()
        return [{"closed_date": c.closed_date, "reason": c.reason} for c in closures]


def create_closure_db(closed_date: date, reason: Optional[str]) -> dict:
    with Session(engine) as session:
        if session.get(ClosureDay, closed_date) is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ce jour de fermeture existe déjà",
            )
        closure = ClosureDay(closed_date=closed_date, reason=reason)
        session.add(closure)
        session.commit()
        return {"closed_date": closure.closed_date, "reason": closure.reason}


def delete_closure_db(closed_date: date) -> bool:
    with Session(engine) as session:
        closure = session.get(ClosureDay, closed_date)
        if closure is None:
            return False
        session.delete(closure)
        session.commit()
        return True


# --- Réservations ---

def create_reservation_db(user_id: int, pickup_date: date, items: list) -> dict:
    with Session(engine) as session:
        # 1. Vérifier que l'établissement n'est pas fermé à cette date
        if session.get(ClosureDay, pickup_date) is not None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Établissement fermé à cette date",
            )

        # 2. Valider tous les articles et cumuler les stocks nécessaires
        needed_stock: dict[int, int] = {}
        prepared_items: list[dict] = []

        for item in items:
            if (item.product_id is None) == (item.menu_id is None):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Chaque article doit préciser soit product_id, soit menu_id (pas les deux)",
                )

            if item.product_id is not None:
                product = session.get(Product, item.product_id)
                if product is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Produit {item.product_id} introuvable",
                    )
                if not product.is_active or not product.is_available:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Produit indisponible : {product.name}",
                    )
                needed_stock[product.id] = needed_stock.get(product.id, 0) + item.quantity
                prepared_items.append(
                    {
                        "product_id": product.id,
                        "menu_id": None,
                        "quantity": item.quantity,
                        "unit_price_cents": product.price_cents,
                        "item_name_snapshot": product.name,
                    }
                )
            else:
                menu = session.get(Menu, item.menu_id)
                if menu is None:
                    raise HTTPException(
                        status_code=status.HTTP_404_NOT_FOUND,
                        detail=f"Menu {item.menu_id} introuvable",
                    )
                if not menu.is_active:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Menu indisponible : {menu.name}",
                    )
                if not _is_menu_available_on(session, menu.id, pickup_date):
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Le menu '{menu.name}' n'est pas proposé à cette date",
                    )
                links = session.exec(select(MenuProduct).where(MenuProduct.menu_id == menu.id)).all()
                for link in links:
                    prod = session.get(Product, link.product_id)
                    if prod is None or not prod.is_active or not prod.is_available:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=f"Un produit du menu '{menu.name}' est indisponible",
                        )
                    needed_stock[prod.id] = needed_stock.get(prod.id, 0) + link.quantity * item.quantity
                prepared_items.append(
                    {
                        "product_id": None,
                        "menu_id": menu.id,
                        "quantity": item.quantity,
                        "unit_price_cents": menu.price_cents,
                        "item_name_snapshot": menu.name,
                    }
                )

        # 3. Vérifier que tous les stocks demandés sont disponibles
        for pid, qty in needed_stock.items():
            product = session.get(Product, pid)
            if product.stock_quantity < qty:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Stock insuffisant pour {product.name}",
                )

        # 4. Décrémenter les stocks et enregistrer la réservation dans la même transaction SQLite
        for pid, qty in needed_stock.items():
            product = session.get(Product, pid)
            product.stock_quantity -= qty
            session.add(product)

        reservation = Reservation(user_id=user_id, pickup_date=pickup_date, status="pending")
        session.add(reservation)
        session.flush()

        for p_item in prepared_items:
            session.add(ReservationItem(reservation_id=reservation.id, **p_item))

        session.commit()
        session.refresh(reservation)
        return _reservation_to_dict(session, reservation)


def list_user_reservations_db(user_id: int) -> list[dict]:
    with Session(engine) as session:
        reservations = session.exec(select(Reservation).where(Reservation.user_id == user_id)).all()
        return [_reservation_to_dict(session, r) for r in reservations]


def list_all_reservations_db() -> list[dict]:
    with Session(engine) as session:
        reservations = session.exec(select(Reservation)).all()
        return [_reservation_to_dict(session, r, include_username=True) for r in reservations]


def update_reservation_status_db(rid: int, new_status_fr: str) -> Optional[dict]:
    with Session(engine) as session:
        reservation = session.get(Reservation, rid)
        if reservation is None:
            return None
        reservation.status = STATUS_TO_DB[new_status_fr]
        session.add(reservation)
        session.commit()
        session.refresh(reservation)
        return _reservation_to_dict(session, reservation)
