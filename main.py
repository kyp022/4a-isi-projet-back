from datetime import date
from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from auth import (
    create_session_token,
    create_user,
    find_user_by_id,
    find_user_by_username,
    generate_random_password,
    get_current_user,
    hash_password,
    require_active_user,
    require_admin,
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
)

app = FastAPI(title="Pol-eat-heck API", version="0.3a")


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

router = APIRouter()



@router.get("/", summary="Afficher la version de l'API")
async def home():
    return {"version": "0.3a"}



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
    return {"message": "Mot de passe mis à jour"}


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
    return {"id": user["id"], "username": user["username"], "is_blocked": user["is_blocked"]}



@router.get("/products", summary="Lister les produits (accès public)", response_model=list[ProductOut])
async def list_products():
    return [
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
    ]


@router.post(
    "/admin/products",
    summary="Créer un produit",
    response_model=ProductOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_product(payload: ProductCreate, _admin: dict = Depends(require_admin)):
    return {"id": 3, **payload.model_dump(), "is_active": True}


@router.patch("/admin/products/{pid}", summary="Modifier un produit ou son stock")
async def update_product(pid: int, payload: ProductUpdate, _admin: dict = Depends(require_admin)):
    return {"id": pid, "updated_fields": payload.model_dump(exclude_unset=True)}


@router.delete("/admin/products/{pid}", summary="Désactiver un produit")
async def delete_product(pid: int, _admin: dict = Depends(require_admin)):
    return {"id": pid, "is_active": False}



@router.get("/menus", summary="Lister les menus (accès public)")
async def list_menus():
    return [
        {
            "id": 1,
            "name": "Menu midi",
            "description": "Formule complète du midi",
            "price_cents": 450,
            "is_active": True,
            "products": [
                {"product_id": 1, "name": "Sandwich jambon", "quantity": 1},
            ],
            "availability": [
                {"weekday": 1},
                {"weekday": 2},
                {"weekday": 3},
                {"weekday": 4},
                {"weekday": 5},
            ],
        },
        {
            "id": 2,
            "name": "Menu de Noël",
            "description": "Spécial fêtes",
            "price_cents": 900,
            "is_active": True,
            "products": [
                {"product_id": 2, "name": "Salade César", "quantity": 1},
            ],
            "availability": [
                {"start_date": "2026-12-20", "end_date": "2026-12-24"},
            ],
        },
    ]


@router.post(
    "/admin/menus",
    summary="Créer un menu et ses disponibilités",
    status_code=status.HTTP_201_CREATED,
)
async def create_menu(payload: MenuCreate, _admin: dict = Depends(require_admin)):
    return {"id": 3, **payload.model_dump(), "is_active": True}


@router.delete("/admin/menus/{mid}", summary="Désactiver un menu")
async def delete_menu(mid: int, _admin: dict = Depends(require_admin)):
    return {"id": mid, "is_active": False}



@router.get("/closures", summary="Lister les jours de fermeture (accès public)", response_model=list[ClosureOut])
async def list_closures():
    return [
        {"closed_date": date(2026, 12, 25), "reason": "Noël"},
    ]


@router.post(
    "/admin/closures",
    summary="Ajouter un jour de fermeture",
    response_model=ClosureOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_closure(payload: ClosureCreate, _admin: dict = Depends(require_admin)):
    return payload


@router.delete("/admin/closures/{closed_date}", summary="Supprimer un jour de fermeture")
async def delete_closure(closed_date: date, _admin: dict = Depends(require_admin)):
    return {"closed_date": closed_date, "deleted": True}



@router.post(
    "/reservations",
    summary="Passer une réservation à l'avance (utilisateur connecté non bloqué)",
    status_code=status.HTTP_201_CREATED,
)
async def create_reservation(
    payload: ReservationCreate,
    current_user: dict = Depends(require_active_user),
):
    return {
        "id": 1,
        "user_id": current_user["id"],
        "pickup_date": payload.pickup_date,
        "status": "confirmed",
        "items": [item.model_dump() for item in payload.items],
    }


@router.get("/reservations", summary="Consulter ses réservations (utilisateur connecté)")
async def list_reservations(current_user: dict = Depends(get_current_user)):
    return [
        {
            "id": 1,
            "user_id": current_user["id"],
            "pickup_date": "2026-12-01",
            "status": "confirmed",
            "items": [
                {
                    "product_id": 1,
                    "menu_id": None,
                    "quantity": 1,
                    "unit_price_cents": 350,
                    "item_name_snapshot": "Sandwich jambon",
                }
            ],
        }
    ]


app.include_router(router, prefix="/api")
