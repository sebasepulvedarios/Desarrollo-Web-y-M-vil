import json
import os

import requests
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

app = FastAPI(title="Happy Kids - Payments Service")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_DIR = os.getenv("DATA_DIR", "./data")
DB_FILE = os.path.join(DATA_DIR, "payments_db.json")
ORDERS_BASE_URL = os.getenv("ORDERS_BASE_URL", "http://orders-service:8002")
INVENTORY_TOKEN = os.getenv("INVENTORY_TOKEN", "super-secreto-m2m-123")


class SolicitudPago(BaseModel):
    order_id: str
    metodo_pago: str
    monto: int | None = None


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


@app.post("/api/v1/payments", status_code=200)
def procesar_pago(pago: SolicitudPago):
    resp_order = requests.get(
        f"{ORDERS_BASE_URL}/api/v1/orders/{pago.order_id}", timeout=5
    )
    if resp_order.status_code == 404:
        raise HTTPException(status_code=404, detail="La orden indicada no existe")
    if resp_order.status_code != 200:
        raise HTTPException(status_code=502, detail="Error al consultar el pedido")

    orden = resp_order.json()
    if orden.get("estado") == "pagado":
        raise HTTPException(
            status_code=409, detail="La orden ya fue pagada anteriormente"
        )

    monto_oficial = int(orden["total"])
    if pago.monto is not None and int(pago.monto) != monto_oficial:
        raise HTTPException(
            status_code=400,
            detail=f"El monto enviado ({pago.monto}) no coincide con el total oficial ({monto_oficial})",
        )

    resp_update = requests.patch(
        f"{ORDERS_BASE_URL}/api/v1/orders/{pago.order_id}/status",
        json={"estado": "pagado"},
        headers={"x-internal-token": INVENTORY_TOKEN},
        timeout=5,
    )
    if resp_update.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail="No se pudo confirmar el cambio de estado del pedido",
        )

    db = _ensure_db()
    nuevo_pago_id = f"PAY-{len(db) + 100:03d}"
    registro_pago = {
        "payment_id": nuevo_pago_id,
        "order_id": pago.order_id,
        "client_id": orden.get("client_id"),
        "metodo_pago": pago.metodo_pago,
        "monto_cobrado": monto_oficial,
        "status": "aprobado",
    }

    db.append(registro_pago)
    _save_db(db)
    return registro_pago
