import json
import os

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="Happy Kids - Inventory Service")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_DIR = os.getenv("DATA_DIR", "./data")
DB_FILE = os.path.join(DATA_DIR, "inventory_db.json")
INVENTORY_TOKEN = os.getenv("INVENTORY_TOKEN", "super-secreto-m2m-123")


class ReservaRequest(BaseModel):
    producto_id: str
    cantidad: int


def _ensure_db() -> list[dict]:
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(DB_FILE):
        initial_data = [
            {
                "id": "PROD-101",
                "nombre": "Oso de Peluche Educativo",
                "emoji": "🧸",
                "precio": 12990,
                "desc": "Suave oso de peluche con texturas interactivas.",
                "stock": 15,
            },
            {
                "id": "PROD-102",
                "nombre": "Rompecabezas de Madera",
                "emoji": "🧩",
                "precio": 8500,
                "desc": "Rompecabezas de 20 piezas con formas de animales.",
                "stock": 30,
            },
        ]
        _save_db(initial_data)
        return initial_data
    with open(DB_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_db(data: list[dict]) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _validar_m2m(token: str | None) -> None:
    if not token or token != INVENTORY_TOKEN:
        raise HTTPException(status_code=403, detail="Acceso interno denegado")


@app.get("/api/v1/products")
def consultar_catalogo():
    db = _ensure_db()
    productos_disponibles = [
        {
            "id": j["id"],
            "nombre": j["nombre"],
            "emoji": j["emoji"],
            "precio": j["precio"],
            "desc": j["desc"],
        }
        for j in db
        if j["stock"] > 0
    ]
    return {"productos": productos_disponibles}


@app.get("/internal/stock")
def verificar_stock_interno(
    producto_id: str, x_internal_token: str | None = Header(None)
):
    _validar_m2m(x_internal_token)
    db = _ensure_db()
    for juguete in db:
        if juguete["id"] == producto_id:
            return {
                "producto_id": juguete["id"],
                "nombre": juguete["nombre"],
                "precio": juguete["precio"],
                "emoji": juguete["emoji"],
                "stock_disponible": juguete["stock"],
            }
    raise HTTPException(status_code=404, detail="Producto no encontrado en catálogo")


@app.post("/internal/reserve")
def reservar_stock_interno(
    reserva: ReservaRequest, x_internal_token: str | None = Header(None)
):
    _validar_m2m(x_internal_token)
    if reserva.cantidad <= 0:
        raise HTTPException(status_code=400, detail="La cantidad debe ser mayor a cero")

    db = _ensure_db()
    for juguete in db:
        if juguete["id"] == reserva.producto_id:
            if juguete["stock"] < reserva.cantidad:
                raise HTTPException(
                    status_code=400,
                    detail=f"Stock insuficiente para {reserva.producto_id}",
                )
            juguete["stock"] -= reserva.cantidad
            _save_db(db)
            return {
                "producto_id": juguete["id"],
                "nombre": juguete["nombre"],
                "precio": juguete["precio"],
                "emoji": juguete["emoji"],
                "cantidad_reservada": reserva.cantidad,
                "stock_restante": juguete["stock"],
            }

    raise HTTPException(status_code=404, detail="Producto no encontrado en catálogo")


@app.post("/internal/release")
def liberar_stock_interno(
    reserva: ReservaRequest, x_internal_token: str | None = Header(None)
):
    _validar_m2m(x_internal_token)
    db = _ensure_db()
    for juguete in db:
        if juguete["id"] == reserva.producto_id:
            juguete["stock"] += reserva.cantidad
            _save_db(db)
            return {"producto_id": juguete["id"], "stock_actual": juguete["stock"]}
    raise HTTPException(status_code=404, detail="Producto no encontrado en catálogo")
