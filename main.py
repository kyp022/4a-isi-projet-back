from datetime import date
from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from auth import (
    create_session_token,
    create_user,
    find_user_by_username,
    generate_random_password,
    get_all_users,
    get_current_user,
    require_active_user,
    require_admin,
    set_user_blocked,
    update_user_password,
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
    create_closure_db,
    create_menu_db,
    create_product_db,
    create_reservation_db,
    deactivate_menu_db,
    deactivate_product_db,
    delete_closure_db,
    init_db,
    list_all_reservations_db,
    list_closures_db,
    list_menus_db,
    list_products_db,
    list_user_reservations_db,
    update_product_db,
    update_reservation_status_db,
)

# Crée les tables SQLite de Ralph au démarrage si elles n'existent pas encore
init_db()

app = FastAPI(title="Pol-eat-heck API", version="1.0")

# Autorise le front-end (HTML/JS avec fetch) à appeler l'API depuis un autre port/domaine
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
    return {"version": "1.0"}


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
    update_user_password(current_user["id"], payload.new_password)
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
    user = set_user_blocked(uid, payload.is_blocked)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Utilisateur introuvable")
    return {"id": user["id"], "username": user["username"], "is_blocked": user["is_blocked"]}


#renvoie la liste de tous les produits (prix en centimes et stock)
@router.get("/products", summary="Lister les produits (accès public)", response_model=list[ProductOut])
async def list_products():
    return list_products_db()


#ajoute un nouveau produit au catalogue
@router.post(
    "/admin/products",
    summary="Créer un produit",
    response_model=ProductOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_product(payload: ProductCreate, _admin: dict = Depends(require_admin)):
    return create_product_db(payload.model_dump())


#met à jour partiellement un produit (nom, prix, stock ou disponibilité)
@router.patch("/admin/products/{pid}", summary="Modifier un produit ou son stock", response_model=ProductOut)
async def update_product(pid: int, payload: ProductUpdate, _admin: dict = Depends(require_admin)):
    product = update_product_db(pid, payload.model_dump(exclude_unset=True))
    if product is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Produit introuvable")
    return product


#désactive un produit (soft-delete via is_active=False pour garder l'historique)
@router.delete("/admin/products/{pid}", summary="Désactiver un produit")
async def delete_product(pid: int, _admin: dict = Depends(require_admin)):
    result = deactivate_product_db(pid)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Produit introuvable")
    return result


#renvoie tous les menus avec leurs produits détaillés et leurs disponibilités
@router.get("/menus", summary="Lister les menus (accès public)")
async def list_menus():
    return list_menus_db()


#crée un menu en validant ses produits composants et ses règles de disponibilité
@router.post(
    "/admin/menus",
    summary="Créer un menu et ses disponibilités",
    status_code=status.HTTP_201_CREATED,
)
async def create_menu(payload: MenuCreate, _admin: dict = Depends(require_admin)):
    return create_menu_db(
        name=payload.name,
        description=payload.description,
        price_cents=payload.price_cents,
        products=payload.products,
        availability=payload.availability,
    )


#désactive un menu (soft-delete via is_active=False)
@router.delete("/admin/menus/{mid}", summary="Désactiver un menu")
async def delete_menu(mid: int, _admin: dict = Depends(require_admin)):
    result = deactivate_menu_db(mid)
    if result is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Menu introuvable")
    return result


#renvoie la liste des dates où l'établissement est fermé
@router.get("/closures", summary="Lister les jours de fermeture (accès public)", response_model=list[ClosureOut])
async def list_closures():
    return list_closures_db()


#ajoute un nouveau jour de fermeture (refuse les doublons)
@router.post(
    "/admin/closures",
    summary="Ajouter un jour de fermeture",
    response_model=ClosureOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_closure(payload: ClosureCreate, _admin: dict = Depends(require_admin)):
    return create_closure_db(payload.closed_date, payload.reason)


#supprime un jour de fermeture existant par sa date
@router.delete("/admin/closures/{closed_date}", summary="Supprimer un jour de fermeture")
async def delete_closure(closed_date: date, _admin: dict = Depends(require_admin)):
    if not delete_closure_db(closed_date):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Jour de fermeture introuvable")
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
    return create_reservation_db(current_user["id"], payload.pickup_date, payload.items)


#renvoie uniquement les réservations de l'utilisateur courant
@router.get("/reservations", summary="Consulter ses réservations (utilisateur connecté)")
async def list_my_reservations(current_user: dict = Depends(get_current_user)):
    return list_user_reservations_db(current_user["id"])


#renvoie toutes les réservations en ajoutant le username du client
@router.get("/admin/reservations", summary="Lister toutes les réservations avec le username (admin)")
async def list_all_reservations(_admin: dict = Depends(require_admin)):
    return list_all_reservations_db()


#modifie le statut d'une réservation (en_attente, recuperee, annulee, non_honoree)
@router.patch("/admin/reservations/{rid}/status", summary="Mettre à jour le statut d'une réservation (admin)")
async def update_reservation_status(
    rid: int,
    payload: ReservationStatusUpdate,
    _admin: dict = Depends(require_admin),
):
    reservation = update_reservation_status_db(rid, payload.status)
    if reservation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Réservation introuvable")
    return reservation


app.include_router(router, prefix="/api")
