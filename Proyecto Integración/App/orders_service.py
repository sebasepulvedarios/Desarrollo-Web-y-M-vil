import json
import os

import requests
from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="Happy Kids - Orders Service")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_DIR = os.getenv("DATA_DIR", "./data")
DB_FILE = os.path.join(DATA_DIR, "orders_db.json")
INVENTORY_TOKEN = os.getenv("INVENTORY_TOKEN", "super-secreto-m2m-123")
INVENTORY_BASE_URL = os.getenv("INVENTORY_BASE_URL", "http://inventory-service:9001")


class ItemCarrito(BaseModel):
    producto_id: str
    cantidad: int


class NuevoPedido(BaseModel):
    client_id: str | None = None
    items: list[ItemCarrito]


class ActualizarEstadoPedido(BaseModel):
    estado: str


def _ensure_db() -> list[dict]:
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(DB_FILE):
        _save_db([])
        return []
    with open(DB_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_db(data: list[dict]) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


@app.get("/api/v1/orders/{order_id}")
def obtener_pedido(order_id: str):
    db = _ensure_db()
    for orden in db:
        if orden["order_id"] == order_id:
            return orden
    raise HTTPException(status_code=404, detail="Pedido no encontrado")


@app.patch("/api/v1/orders/{order_id}/status")
def actualizar_estado_pedido(
    order_id: str,
    payload: ActualizarEstadoPedido,
    x_internal_token: str | None = Header(None),
):
    if x_internal_token != INVENTORY_TOKEN:
        raise HTTPException(status_code=403, detail="Token interno inválido")

    db = _ensure_db()
    for orden in db:
        if orden["order_id"] == order_id:
            orden["estado"] = payload.estado
            _save_db(db)
            return orden
    raise HTTPException(status_code=404, detail="Pedido no encontrado")


@app.post("/api/v1/orders", status_code=201)
def crear_pedido(pedido: NuevoPedido, x_client_id: str | None = Header(None)):
    if not pedido.items:
        raise HTTPException(
            status_code=400, detail="El pedido debe contener al menos un ítem"
        )

    cliente_asignado = pedido.client_id or x_client_id or "CLI-001"
    headers = {"x-internal-token": INVENTORY_TOKEN}
    items_reservados: list[dict] = []
    total_calculado = 0

    for item in pedido.items:
        if item.cantidad <= 0:
            raise HTTPException(status_code=400, detail="Cantidad inválida")

        resp_stock = requests.get(
            f"{INVENTORY_BASE_URL}/internal/stock",
            params={"producto_id": item.producto_id},
            headers=headers,
            timeout=5,
        )

        if resp_stock.status_code == 403:
            raise HTTPException(
                status_code=500, detail="Error de autenticación M2M con inventario"
            )
        if resp_stock.status_code == 404:
            raise HTTPException(
                status_code=409, detail=f"Producto {item.producto_id} no existe"
            )
        if resp_stock.status_code != 200:
            raise HTTPException(
                status_code=502,
                detail=f"Error consultando inventario para {item.producto_id}",
            )

        datos_stock = resp_stock.json()
        if datos_stock["stock_disponible"] < item.cantidad:
            for prev in items_reservados:
                requests.post(
                    f"{INVENTORY_BASE_URL}/internal/release",
                    json={
                        "producto_id": prev["producto_id"],
                        "cantidad": prev["cantidad"],
                    },
                    headers=headers,
                    timeout=5,
                )
            raise HTTPException(
                status_code=400, detail=f"Sin stock suficiente para {item.producto_id}"
            )

        resp_reserva = requests.post(
            f"{INVENTORY_BASE_URL}/internal/reserve",
            json={"producto_id": item.producto_id, "cantidad": item.cantidad},
            headers=headers,
            timeout=5,
        )
        if resp_reserva.status_code != 200:
            for prev in items_reservados:
                requests.post(
                    f"{INVENTORY_BASE_URL}/internal/release",
                    json={
                        "producto_id": prev["producto_id"],
                        "cantidad": prev["cantidad"],
                    },
                    headers=headers,
                    timeout=5,
                )
            raise HTTPException(
                status_code=409,
                detail=f"No se pudo reservar stock para {item.producto_id}",
            )

        datos_reserva = resp_reserva.json()
        precio_unit = int(datos_reserva["precio"])
        subtotal = precio_unit * item.cantidad
        total_calculado += subtotal

        items_reservados.append(
            {
                "producto_id": item.producto_id,
                "nombre": datos_reserva["nombre"],
                "cantidad": item.cantidad,
                "precio_unitario": precio_unit,
                "subtotal": subtotal,
            }
        )

    db = _ensure_db()
    nuevo_id = f"ORD-{len(db) + 1000}"
    orden_guardada = {
        "order_id": nuevo_id,
        "client_id": cliente_asignado,
        "items": items_reservados,
        "total": total_calculado,
        "estado": "pendiente_pago",
    }

    db.append(orden_guardada)
    _save_db(db)
    return orden_guardada
