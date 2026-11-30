from datetime import date, datetime, timezone
from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from auth import (
    create_session_token,
    create_user,
    find_user_by_id,
    find_user_by_username,
    generate_random_password,
    get_all_users,
    get_current_user,
    hash_password,
    require_active_user,
    require_admin,
    save_users,
    verify_password,
)
from schemas import (
    BlockUserIn,
    ClosureCreate,
    ClosureOut,
    LoginIn,
    LoginOut,
    MenuCreate,
    PasswordChangeIn,
    ProductCreate,
    ProductOut,
    ProductUpdate,
    RegisterIn,
    RegisterOut,
    ReservationCreate,
    ReservationStatusUpdate,
    UserOut,
)
from store import (
    closures_db,
    find_closure,
    find_menu,
    find_product,
    find_reservation,
    format_menu,
    is_menu_available_on,
    menus_db,
    next_menu_id,
    next_product_id,
    next_reservation_id,
    products_db,
    reservations_db,
)

app = FastAPI(title="Pol-eat-heck API", version="0.4a")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

router = APIRouter()




#vérifie que le serveur tourne et renvoie la version de l'API
@router.get("/", summary="Afficher la version de l'API")
async def home():
    return {"version": "0.4a"}



#crée un compte standard avec un mot de passe aléatoire renvoyé une seule fois
@router.post(
    "/register",
    summary="Créer un compte utilisateur (mot de passe aléatoire)",
    response_model=RegisterOut,
    status_code=status.HTTP_201_CREATED,
)
async def register(payload: RegisterIn):
    if find_user_by_username(payload.username) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ce nom d'utilisateur est déjà pris",
        )
    raw_password = generate_random_password()
    user = create_user(username=payload.username, password=raw_password, role="user")
    # Le mot de passe en clair est renvoyé uniquement à la création du compte
    return {
        "id": user["id"],
        "username": user["username"],
        "generated_password": raw_password,
        "role": user["role"],
    }


#vérifie les identifiants et renvoie un token Bearer de session
@router.post("/login", summary="Connexion utilisateur", response_model=LoginOut)
async def login(payload: LoginIn):
    user = find_user_by_username(payload.username)
    if user is None or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identifiants incorrects",
        )
    token = create_session_token(user["id"])
    return {
        "id": user["id"],
        "username": user["username"],
        "role": user["role"],
        "is_blocked": user["is_blocked"],
        "token": token,
    }


#vérifie l'ancien mot de passe puis enregistre le nouveau hash
@router.patch("/users/password", summary="Modifier son mot de passe")
async def change_password(
    payload: PasswordChangeIn,
    current_user: dict = Depends(get_current_user),
):
    if not verify_password(payload.old_password, current_user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ancien mot de passe incorrect",
        )
    current_user["password_hash"] = hash_password(payload.new_password)
    save_users()
    return {"message": "Mot de passe mis à jour"}


#liste tous les utilisateurs (sans exposer les hashs de mots de passe)
@router.get("/admin/users", summary="Lister les utilisateurs (admin)", response_model=list[UserOut])
async def list_users(_admin: dict = Depends(require_admin)):
    return get_all_users()


#bloque ou débloque un compte utilisateur (empêche les réservations)
@router.patch("/admin/users/{uid}/block", summary="Bloquer ou débloquer un compte utilisateur")
async def block_user(
    uid: int,
    payload: BlockUserIn = BlockUserIn(),
    _admin: dict = Depends(require_admin),
):
    user = find_user_by_id(uid)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Utilisateur introuvable")
    user["is_blocked"] = payload.is_blocked
    save_users()
    return {"id": user["id"], "username": user["username"], "is_blocked": user["is_blocked"]}


#renvoie la liste de tous les produits (prix en centimes et stock)
@router.get("/products", summary="Lister les produits (accès public)", response_model=list[ProductOut])
async def list_products():
    return products_db


#ajoute un nouveau produit au catalogue
@router.post(
    "/admin/products",
    summary="Créer un produit",
    response_model=ProductOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_product(payload: ProductCreate, _admin: dict = Depends(require_admin)):
    product = {"id": next_product_id(), **payload.model_dump(), "is_active": True}
    products_db.append(product)
    return product


#met à jour partiellement un produit (nom, prix, stock ou disponibilité)
@router.patch("/admin/products/{pid}", summary="Modifier un produit ou son stock", response_model=ProductOut)
async def update_product(pid: int, payload: ProductUpdate, _admin: dict = Depends(require_admin)):
    product = find_product(pid)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Produit introuvable")
    updates = payload.model_dump(exclude_unset=True)
    product.update(updates)
    return product


#désactive un produit (soft-delete via is_active=False pour garder l'historique)
@router.delete("/admin/products/{pid}", summary="Désactiver un produit")
async def delete_product(pid: int, _admin: dict = Depends(require_admin)):
    product = find_product(pid)
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Produit introuvable")
    product["is_active"] = False
    return {"id": product["id"], "is_active": False}


#renvoie tous les menus avec leurs produits détaillés et leurs disponibilités
@router.get("/menus", summary="Lister les menus (accès public)")
async def list_menus():
    return [format_menu(menu) for menu in menus_db]

#crée un menu en validant ses produits composants et ses règles de disponibilité
@router.post(
    "/admin/menus",
    summary="Créer un menu et ses disponibilités",
    status_code=status.HTTP_201_CREATED,
)
async def create_menu(payload: MenuCreate, _admin: dict = Depends(require_admin)):
    for item in payload.products:
        if find_product(item.product_id) is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Produit {item.product_id} introuvable",
            )

    for rule in payload.availability:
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

    menu = {
        "id": next_menu_id(),
        "name": payload.name,
        "description": payload.description,
        "price_cents": payload.price_cents,
        "is_active": True,
        "products": [item.model_dump() for item in payload.products],
        "availability": [rule.model_dump() for rule in payload.availability],
    }
    menus_db.append(menu)
    return format_menu(menu)


#désactive un menu (soft-delete via is_active=False)
@router.delete("/admin/menus/{mid}", summary="Désactiver un menu")
async def delete_menu(mid: int, _admin: dict = Depends(require_admin)):
    menu = find_menu(mid)
    if menu is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Menu introuvable")
    menu["is_active"] = False
    return {"id": menu["id"], "is_active": False}


#renvoie la liste des dates où l'établissement est fermé
@router.get("/closures", summary="Lister les jours de fermeture (accès public)", response_model=list[ClosureOut])
async def list_closures():
    return closures_db

#ajoute un nouveau jour de fermeture (refuse les doublons)
@router.post(
    "/admin/closures",
    summary="Ajouter un jour de fermeture",
    response_model=ClosureOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_closure(payload: ClosureCreate, _admin: dict = Depends(require_admin)):
    if find_closure(payload.closed_date) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ce jour de fermeture existe déjà",
        )
    closure = payload.model_dump()
    closures_db.append(closure)
    return closure

#supprime un jour de fermeture existant par sa date
@router.delete("/admin/closures/{closed_date}", summary="Supprimer un jour de fermeture")
async def delete_closure(closed_date: date, _admin: dict = Depends(require_admin)):
    closure = find_closure(closed_date)
    if closure is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Jour de fermeture introuvable")
    closures_db.remove(closure)
    return {"closed_date": closed_date, "deleted": True}

#valide date, disponibilités et stocks puis crée la réservation
@router.post(
    "/reservations",
    summary="Passer une réservation à l'avance (utilisateur connecté non bloqué)",
    status_code=status.HTTP_201_CREATED,
)
async def create_reservation(
    payload: ReservationCreate,
    current_user: dict = Depends(require_active_user),
):
    # 1. Vérifier que l'établissement n'est pas fermé à cette date
    if find_closure(payload.pickup_date) is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Établissement fermé à cette date",
        )

    # 2. Valider tous les articles et calculer les stocks nécessaires avant toute modification
    needed_stock: dict[int, int] = {}
    reservation_items: list[dict] = []

    for item in payload.items:
        if (item.product_id is None) == (item.menu_id is None):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Chaque article doit préciser soit product_id, soit menu_id (pas les deux)",
            )

        if item.product_id is not None:
            product = find_product(item.product_id)
            if product is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Produit {item.product_id} introuvable",
                )
            if not product["is_active"] or not product["is_available"]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Produit indisponible : {product['name']}",
                )
            needed_stock[product["id"]] = needed_stock.get(product["id"], 0) + item.quantity
            reservation_items.append(
                {
                    "product_id": product["id"],
                    "menu_id": None,
                    "quantity": item.quantity,
                    "unit_price_cents": product["price_cents"],
                    "item_name_snapshot": product["name"],
                }
            )
        else:
            menu = find_menu(item.menu_id)
            if menu is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=f"Menu {item.menu_id} introuvable",
                )
            if not menu["is_active"]:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Menu indisponible : {menu['name']}",
                )
            if not is_menu_available_on(menu, payload.pickup_date):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Le menu '{menu['name']}' n'est pas proposé à cette date",
                )
            for comp in menu["products"]:
                prod = find_product(comp["product_id"])
                if prod is None or not prod["is_active"] or not prod["is_available"]:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Un produit du menu '{menu['name']}' est indisponible",
                    )
                needed_stock[prod["id"]] = needed_stock.get(prod["id"], 0) + comp["quantity"] * item.quantity
            reservation_items.append(
                {
                    "product_id": None,
                    "menu_id": menu["id"],
                    "quantity": item.quantity,
                    "unit_price_cents": menu["price_cents"],
                    "item_name_snapshot": menu["name"],
                }
            )

    # 3. Vérifier que tous les stocks demandés sont disponibles
    for pid, qty in needed_stock.items():
        product = find_product(pid)
        if product["stock_quantity"] < qty:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Stock insuffisant pour {product['name']}",
            )

    # 4. Décrémenter les stocks et enregistrer la réservation
    for pid, qty in needed_stock.items():
        find_product(pid)["stock_quantity"] -= qty

    reservation = {
        "id": next_reservation_id(),
        "user_id": current_user["id"],
        "pickup_date": payload.pickup_date.isoformat(),
        "status": "en_attente",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "items": reservation_items,
    }
    reservations_db.append(reservation)
    return reservation


#renvoie uniquement les réservations de l'utilisateur courant
@router.get("/reservations", summary="Consulter ses réservations (utilisateur connecté)")
async def list_my_reservations(current_user: dict = Depends(get_current_user)):
    return [r for r in reservations_db if r["user_id"] == current_user["id"]]


#renvoie toutes les réservations en ajoutant le username du client
@router.get("/admin/reservations", summary="Lister toutes les réservations avec le username (admin)")
async def list_all_reservations(_admin: dict = Depends(require_admin)):
    result = []
    for reservation in reservations_db:
        user = find_user_by_id(reservation["user_id"])
        result.append(
            {
                **reservation,
                "username": user["username"] if user else "inconnu",
            }
        )
    return result


#modifie le statut d'une réservation (en_attente, recuperee, annulee, non_honoree)
@router.patch("/admin/reservations/{rid}/status", summary="Mettre à jour le statut d'une réservation (admin)")
async def update_reservation_status(
    rid: int,
    payload: ReservationStatusUpdate,
    _admin: dict = Depends(require_admin),
):
    reservation = find_reservation(rid)
    if reservation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Réservation introuvable")
    reservation["status"] = payload.status
    return reservation


app.include_router(router, prefix="/api")
