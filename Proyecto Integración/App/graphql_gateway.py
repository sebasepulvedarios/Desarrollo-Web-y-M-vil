import os

import requests
import strawberry
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from strawberry.fastapi import GraphQLRouter

ORDERS_BASE_URL = os.getenv("ORDERS_BASE_URL", "http://orders-service:8002")
INVENTORY_BASE_URL = os.getenv("INVENTORY_BASE_URL", "http://inventory-service:9001")
INVENTORY_TOKEN = os.getenv("INVENTORY_TOKEN", "super-secreto-m2m-123")


@strawberry.type
class ProductoDetalle:
    id: str
    nombre: str
    precio: int
    emoji: str


@strawberry.type
class ItemCarritoResumen:
    producto_id: str
    cantidad: int
    subtotal: int
    info_producto: ProductoDetalle


@strawberry.type
class PedidoResumen:
    order_id: str
    client_id: str
    estado: str
    total: int
    items: list[ItemCarritoResumen]


@strawberry.type
class Query:
    @strawberry.field
    def resumen_pedido(self, order_id: str) -> PedidoResumen:
        resp_order = requests.get(
            f"{ORDERS_BASE_URL}/api/v1/orders/{order_id}", timeout=5
        )
        if resp_order.status_code == 404:
            raise HTTPException(status_code=404, detail="Pedido no encontrado")
        if resp_order.status_code != 200:
            raise HTTPException(
                status_code=502, detail="Error consultando servicio de pedidos"
            )

        pedido = resp_order.json()
        items_agregados: list[ItemCarritoResumen] = []
        headers = {"x-internal-token": INVENTORY_TOKEN}

        for item in pedido.get("items", []):
            prod_id = item["producto_id"]
            cantidad = int(item["cantidad"])
            resp_stock = requests.get(
                f"{INVENTORY_BASE_URL}/internal/stock",
                params={"producto_id": prod_id},
                headers=headers,
                timeout=5,
            )
            if resp_stock.status_code != 200:
                raise HTTPException(
                    status_code=502,
                    detail=f"No se pudo obtener detalle de inventario para {prod_id}",
                )

            prod_info = resp_stock.json()
            precio_real = int(prod_info["precio"])

            items_agregados.append(
                ItemCarritoResumen(
                    producto_id=prod_id,
                    cantidad=cantidad,
                    subtotal=precio_real * cantidad,
                    info_producto=ProductoDetalle(
                        id=prod_id,
                        nombre=prod_info["nombre"],
                        precio=precio_real,
                        emoji=prod_info["emoji"],
                    ),
                )
            )

        return PedidoResumen(
            order_id=pedido["order_id"],
            client_id=pedido.get("client_id", "CLI-001"),
            estado=pedido["estado"],
            total=int(pedido["total"]),
            items=items_agregados,
        )


schema = strawberry.Schema(query=Query)
graphql_app = GraphQLRouter(schema)

app = FastAPI(title="Happy Kids - GraphQL Gateway")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(graphql_app, prefix="/graphql")
