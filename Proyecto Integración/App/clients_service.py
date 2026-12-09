import hashlib
import hmac
import json
import os
import secrets

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr

app = FastAPI(title="Happy Kids - Clients Service")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

DATA_DIR = os.getenv("DATA_DIR", "./data")
DB_FILE = os.path.join(DATA_DIR, "clients_db.json")
AUTH_SECRET = os.getenv("AUTH_SECRET", "happy-kids-auth-secret-key")


class NuevoCliente(BaseModel):
    nombre: str
    email: EmailStr
    password: str
    direccion: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


def _ensure_db() -> list[dict]:
    os.makedirs(DATA_DIR, exist_ok=True)
    if not os.path.exists(DB_FILE):
        salt = secrets.token_hex(16)
        initial_data = [
            {
                "client_id": "CLI-001",
                "email": "ana@ejemplo.com",
                "nombre": "Ana",
                "direccion": "Las Condes 123",
                "role": "cliente_auth",
                "password_salt": salt,
                "password_hash": _hash_password("PasswordSegura123!", salt),
            }
        ]
        _save_db(initial_data)
        return initial_data
    with open(DB_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def _save_db(data: list[dict]) -> None:
    os.makedirs(DATA_DIR, exist_ok=True)
    with open(DB_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _hash_password(password: str, salt_hex: str) -> str:
    dk = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), 100_000
    )
    return dk.hex()


def _create_token(client_id: str, role: str) -> str:
    payload = f"{client_id}:{role}"
    sig = hmac.new(
        AUTH_SECRET.encode("utf-8"), payload.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return f"{payload}:{sig}"


def _verify_token(token: str | None) -> dict | None:
    if not token or not token.startswith("Bearer "):
        return None
    raw = token.removeprefix("Bearer ").strip()
    parts = raw.split(":")
    if len(parts) != 3:
        return None
    client_id, role, sig = parts
    expected = hmac.new(
        AUTH_SECRET.encode("utf-8"),
        f"{client_id}:{role}".encode(),
        hashlib.sha256,
    ).hexdigest()
    if not hmac.compare_digest(sig, expected):
        return None
    return {"client_id": client_id, "role": role}


def _perfil_publico(cliente: dict) -> dict:
    return {
        "client_id": cliente["client_id"],
        "nombre": cliente["nombre"],
        "email": cliente["email"],
        "direccion": cliente["direccion"],
        "role": cliente.get("role", "cliente_auth"),
    }


@app.post("/api/v1/clients", status_code=201)
def registrar_cliente(cliente: NuevoCliente):
    db = _ensure_db()
    for c in db:
        if c["email"].lower() == cliente.email.lower():
            raise HTTPException(status_code=409, detail="El email ya está registrado")

    nuevo_id = f"CLI-{len(db) + 1:03d}"
    salt = secrets.token_hex(16)
    nuevo_registro = {
        "client_id": nuevo_id,
        "nombre": cliente.nombre,
        "email": cliente.email,
        "direccion": cliente.direccion,
        "role": "cliente_auth",
        "password_salt": salt,
        "password_hash": _hash_password(cliente.password, salt),
    }

    db.append(nuevo_registro)
    _save_db(db)
    return {
        "mensaje": "Cuenta creada exitosamente",
        "perfil": _perfil_publico(nuevo_registro),
    }


@app.post("/api/v1/clients/login")
def login_cliente(credenciales: LoginRequest):
    db = _ensure_db()
    for c in db:
        if c["email"].lower() == credenciales.email.lower():
            calculado = _hash_password(credenciales.password, c["password_salt"])
            if hmac.compare_digest(calculado, c["password_hash"]):
                token = _create_token(c["client_id"], c.get("role", "cliente_auth"))
                return {
                    "mensaje": "Autenticación exitosa",
                    "access_token": token,
                    "token_type": "bearer",
                    "perfil": _perfil_publico(c),
                }
    raise HTTPException(status_code=401, detail="Credenciales inválidas")


@app.get("/api/v1/clients/{client_id}")
def obtener_cliente(client_id: str, authorization: str | None = Header(None)):
    sesion = _verify_token(authorization)
    if not sesion:
        raise HTTPException(status_code=401, detail="Token de autenticación requerido")
    if sesion["client_id"] != client_id and sesion["role"] != "admin":
        raise HTTPException(
            status_code=403, detail="No autorizado para consultar este perfil"
        )

    db = _ensure_db()
    for c in db:
        if c["client_id"] == client_id:
            return _perfil_publico(c)
    raise HTTPException(status_code=404, detail="Cliente no encontrado")
