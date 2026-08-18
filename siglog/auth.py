"""Usuarios, roles y datos iniciales de acceso para SIG-LOG."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pymongo.database import Database
from werkzeug.security import generate_password_hash


ROLE_LABELS = {
    "admin": "Administrador",
    "analista": "Analista",
    "capturista": "Capturista",
}


DEMO_CREDENTIALS = [
    {
        "usuario_id": "USR001",
        "username": "admin",
        "password": "admin123",
        "nombre": "Administrador SIG-LOG",
        "rol": "admin",
    },
    {
        "usuario_id": "USR002",
        "username": "analista",
        "password": "analisis123",
        "nombre": "Analista de reportes",
        "rol": "analista",
    },
    {
        "usuario_id": "USR003",
        "username": "capturista",
        "password": "captura123",
        "nombre": "Capturista operativo",
        "rol": "capturista",
    },
]


def build_default_users() -> list[dict[str, Any]]:
    """Crea usuarios iniciales con password hash para MongoDB."""
    now = datetime.now()
    users = []
    for item in DEMO_CREDENTIALS:
        users.append(
            {
                "usuario_id": item["usuario_id"],
                "username": item["username"],
                "nombre": item["nombre"],
                "rol": item["rol"],
                "estado": "Activo",
                "password_hash": generate_password_hash(item["password"]),
                "fecha_alta": now,
            }
        )
    return users


def ensure_default_users(db: Database) -> None:
    """Inserta usuarios demo si la colección usuarios está vacía."""
    if db["usuarios"].count_documents({}) == 0:
        db["usuarios"].insert_many(build_default_users(), ordered=False)
