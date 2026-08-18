"""Configuracion del proyecto SIG-LOG."""

from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover - permite compilar sin dependencias instaladas
    load_dotenv = None


BASE_DIR = Path(__file__).resolve().parent.parent

if load_dotenv:
    load_dotenv(BASE_DIR / ".env")


MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/")
MONGO_DB_NAME = os.getenv("MONGO_DB_NAME", "sig_log")
SECRET_KEY = os.getenv("SECRET_KEY", "sig-log-local-dev")


COLLECTIONS = {
    "clientes": "clientes",
    "vehiculos": "vehiculos",
    "operadores": "operadores",
    "rutas": "rutas",
    "entregas": "entregas",
    "combustible": "combustible",
    "mantenimiento": "mantenimiento",
    "usuarios": "usuarios",
}
