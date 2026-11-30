from datetime import date
from typing import Literal, Optional
from pydantic import BaseModel, Field


# --- Authentification & Utilisateurs ---

class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=50)


class RegisterOut(BaseModel):
    id: int
    username: str
    generated_password: str
    role: str


class LoginIn(BaseModel):
    username: str
    password: str


class LoginOut(BaseModel):
    id: int
    username: str
    role: str
    is_blocked: bool
    token: str


class PasswordChangeIn(BaseModel):
    old_password: str
    new_password: str = Field(min_length=4)


class BlockUserIn(BaseModel):
    is_blocked: bool = True


class UserOut(BaseModel):
    id: int
    username: str
    role: str
    is_blocked: bool


# --- Produits ---

class ProductCreate(BaseModel):
    name: str
    description: str = ""
    price_cents: int = Field(ge=0)
    stock_quantity: int = Field(default=0, ge=0)
    is_available: bool = True


class ProductUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price_cents: Optional[int] = Field(default=None, ge=0)
    stock_quantity: Optional[int] = Field(default=None, ge=0)
    is_available: Optional[bool] = None
    is_active: Optional[bool] = None


class ProductOut(BaseModel):
    id: int
    name: str
    description: str
    price_cents: int
    stock_quantity: int
    is_available: bool
    is_active: bool


# --- Menus ---

class MenuProductIn(BaseModel):
    product_id: int
    quantity: int = Field(default=1, gt=0)


class MenuAvailabilityIn(BaseModel):
    weekday: Optional[int] = Field(default=None, ge=1, le=7)
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class MenuCreate(BaseModel):
    name: str
    description: str = ""
    price_cents: int = Field(ge=0)
    products: list[MenuProductIn] = []
    availability: list[MenuAvailabilityIn] = []


# --- Jours de fermeture ---

class ClosureCreate(BaseModel):
    closed_date: date
    reason: Optional[str] = None


class ClosureOut(BaseModel):
    closed_date: date
    reason: Optional[str] = None


# --- Réservations ---

class ReservationItemIn(BaseModel):
    product_id: Optional[int] = None
    menu_id: Optional[int] = None
    quantity: int = Field(default=1, gt=0)


class ReservationCreate(BaseModel):
    pickup_date: date
    items: list[ReservationItemIn] = Field(min_length=1)


ReservationStatus = Literal["en_attente", "recuperee", "annulee", "non_honoree"]


class ReservationStatusUpdate(BaseModel):
    status: ReservationStatus