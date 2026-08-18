"""Conexion y utilidades de MongoDB para SIG-LOG."""

from __future__ import annotations

from typing import Any

from pymongo import ASCENDING, MongoClient
from pymongo.database import Database

from siglog.config import COLLECTIONS, MONGO_DB_NAME, MONGO_URI


def get_client() -> MongoClient:
    """Crea el cliente de MongoDB usando variables de entorno."""
    return MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)


def get_database() -> Database:
    """Devuelve la base de datos principal del sistema."""
    return get_client()[MONGO_DB_NAME]


def check_connection() -> tuple[bool, str]:
    """Verifica que MongoDB este disponible."""
    try:
        client = get_client()
        client.admin.command("ping")
        return True, "Conexion exitosa con MongoDB."
    except Exception as exc:  # pragma: no cover - depende del servidor externo
        return False, str(exc)


def ensure_indexes(db: Database) -> None:
    """Crea indices unicos para los identificadores de negocio."""
    index_specs = {
        "clientes": "cliente_id",
        "vehiculos": "vehiculo_id",
        "operadores": "operador_id",
        "rutas": "ruta_id",
        "entregas": "entrega_id",
        "combustible": "combustible_id",
        "mantenimiento": "mantenimiento_id",
        "usuarios": "usuario_id",
    }

    for collection_name, field in index_specs.items():
        db[collection_name].create_index([(field, ASCENDING)], unique=True)

    db["usuarios"].create_index([("username", ASCENDING)], unique=True)
    db["usuarios"].create_index([("rol", ASCENDING)])
    db["entregas"].create_index([("fecha_salida", ASCENDING)])
    db["entregas"].create_index([("ruta_id", ASCENDING)])
    db["combustible"].create_index([("vehiculo_id", ASCENDING)])
    db["mantenimiento"].create_index([("vehiculo_id", ASCENDING)])


def collection_names() -> list[str]:
    """Lista de colecciones del sistema."""
    return list(COLLECTIONS.values())


def list_documents(db: Database, collection_name: str) -> list[dict[str, Any]]:
    """Obtiene documentos de una coleccion como lista de diccionarios."""
    return list(db[collection_name].find({}))


def insert_document(db: Database, collection_name: str, document: dict[str, Any]) -> Any:
    """Inserta un documento en la coleccion indicada."""
    return db[collection_name].insert_one(document).inserted_id


def delete_by_field(db: Database, collection_name: str, field: str, value: Any) -> int:
    """Elimina documentos por campo de negocio."""
    result = db[collection_name].delete_one({field: value})
    return result.deleted_count
