from datetime import date
from fastapi import FastAPI, APIRouter, status
from fastapi.middleware.cors import CORSMiddleware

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

app = FastAPI(title="Pol-eat-heck API", version="0.2a")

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
    return {"version": "0.2a"}



@router.post(
    "/register",
    summary="Créer un compte utilisateur (mot de passe aléatoire)",
    response_model=RegisterOut,
    status_code=status.HTTP_201_CREATED,
)
async def register(payload: RegisterIn):
    return {
        "id": 1,
        "username": payload.username,
        "generated_password": "aB9x#kL2pQ",
        "role": "user",
    }


@router.post("/login", summary="Connexion utilisateur", response_model=LoginOut)
async def login(payload: LoginIn):
    return {
        "id": 1,
        "username": payload.username,
        "role": "user",
        "is_blocked": False,
        "token": "mock-token",
    }


@router.patch("/users/password", summary="Modifier son mot de passe")
async def change_password(payload: PasswordChangeIn):
    return {"message": "Mot de passe mis à jour"}


@router.patch("/admin/users/{uid}/block", summary="Bloquer ou débloquer un compte utilisateur")
async def block_user(uid: int, payload: BlockUserIn = BlockUserIn()):
    return {"id": uid, "is_blocked": payload.is_blocked}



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
async def create_product(payload: ProductCreate):
    return {"id": 3, **payload.model_dump(), "is_active": True}


@router.patch("/admin/products/{pid}", summary="Modifier un produit ou son stock")
async def update_product(pid: int, payload: ProductUpdate):
    return {"id": pid, "updated_fields": payload.model_dump(exclude_unset=True)}


@router.delete("/admin/products/{pid}", summary="Désactiver un produit")
async def delete_product(pid: int):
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
async def create_menu(payload: MenuCreate):
    return {"id": 3, **payload.model_dump(), "is_active": True}


@router.delete("/admin/menus/{mid}", summary="Désactiver un menu")
async def delete_menu(mid: int):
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
async def create_closure(payload: ClosureCreate):
    return payload


@router.delete("/admin/closures/{closed_date}", summary="Supprimer un jour de fermeture")
async def delete_closure(closed_date: date):
    return {"closed_date": closed_date, "deleted": True}



@router.post(
    "/reservations",
    summary="Passer une réservation à l'avance (utilisateur connecté)",
    status_code=status.HTTP_201_CREATED,
)
async def create_reservation(payload: ReservationCreate):
    return {
        "id": 1,
        "pickup_date": payload.pickup_date,
        "status": "confirmed",
        "items": [item.model_dump() for item in payload.items],
    }


@router.get("/reservations", summary="Consulter ses réservations (utilisateur connecté)")
async def list_reservations():
    return [
        {
            "id": 1,
            "user_id": 1,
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
