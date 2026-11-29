from fastapi import FastAPI, APIRouter
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="Pol-eat-heck API", version="0.1a")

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
    return {"version": "0.1a"}



@router.post("/register", summary="Créer un compte utilisateur (mot de passe aléatoire)")
async def register(username: str):
    return {"id": 1, "username": username, "generated_password": "aB9x#kL2pQ", "role": "user"}


@router.post("/login", summary="Connexion utilisateur")
async def login(username: str, password: str):
    return {"id": 1, "username": username, "role": "user", "is_blocked": False}


@router.patch("/users/password", summary="Modifier son mot de passe")
async def change_password():
    return {"message": "Mot de passe mis à jour"}


@router.patch("/admin/users/{uid}/block", summary="Bloquer un compte utilisateur")
async def block_user(uid: int):
    return {"id": uid, "is_blocked": True}



@router.get("/products", summary="Lister les produits (accès public)")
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


@router.post("/admin/products", summary="Créer un produit")
async def create_product():
    return {"id": 3, "message": "Produit créé (mock)"}


@router.patch("/admin/products/{pid}", summary="Modifier un produit ou son stock")
async def update_product(pid: int):
    return {"id": pid, "message": "Produit mis à jour (mock)"}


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


@router.post("/admin/menus", summary="Créer un menu et ses disponibilités")
async def create_menu():
    return {"id": 3, "message": "Menu créé (mock)"}


@router.delete("/admin/menus/{mid}", summary="Désactiver un menu")
async def delete_menu(mid: int):
    return {"id": mid, "is_active": False}



@router.get("/closures", summary="Lister les jours de fermeture (accès public)")
async def list_closures():
    return [
        {"closed_date": "2026-12-25", "reason": "Noël"},
    ]


@router.post("/admin/closures", summary="Ajouter un jour de fermeture")
async def create_closure():
    return {"closed_date": "2026-12-25", "reason": "Noël", "message": "Jour de fermeture ajouté (mock)"}


@router.delete("/admin/closures/{closed_date}", summary="Supprimer un jour de fermeture")
async def delete_closure(closed_date: str):
    return {"closed_date": closed_date, "deleted": True}



@router.post("/reservations", summary="Passer une réservation à l'avance (utilisateur connecté)")
async def create_reservation():
    return {"id": 1, "status": "confirmed", "message": "Réservation enregistrée (mock)"}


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
