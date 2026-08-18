"""Crea colecciones y carga datos de ejemplo en MongoDB.

Uso:
    python -m siglog.seed_mongo --drop --entregas 450
"""

from __future__ import annotations

import argparse
import random
from datetime import datetime, timedelta
from typing import Any

import numpy as np

from siglog.auth import DEMO_CREDENTIALS, build_default_users
from siglog.config import COLLECTIONS, MONGO_DB_NAME
from siglog.database import check_connection, collection_names, ensure_indexes, get_database


RANDOM_SEED = 42


CIUDADES = [
    "Ciudad de Mexico",
    "Guadalajara",
    "Monterrey",
    "Puebla",
    "Queretaro",
    "Toluca",
    "Leon",
    "Merida",
    "Tijuana",
    "Aguascalientes",
    "San Luis Potosi",
    "Veracruz",
]

TIPOS_CLIENTE = ["Retail", "Industrial", "Farmaceutico", "Alimentario", "E-commerce"]
TIPOS_VEHICULO = ["Van", "Camion ligero", "Torton", "Trailer"]
ESTADOS_VEHICULO = ["Activo", "En mantenimiento", "Disponible"]
TIPOS_RUTA = ["Urbana", "Regional", "Larga distancia"]
CLIMAS = ["Despejado", "Lluvia", "Niebla", "Calor extremo"]
TRAFICO = ["Bajo", "Medio", "Alto"]
CAUSAS_RETRASO = [
    "Trafico",
    "Clima",
    "Carga tardia",
    "Falla mecanica",
    "Documentacion",
    "Accidente vial",
]
TIPOS_MANTENIMIENTO = ["Preventivo", "Correctivo", "Cambio de llantas", "Frenos", "Motor"]


def code(prefix: str, number: int) -> str:
    return f"{prefix}{number:03d}"


def random_phone() -> str:
    return f"55{random.randint(1000, 9999)}{random.randint(1000, 9999)}"


def build_clientes(total: int = 30) -> list[dict[str, Any]]:
    clientes = []
    for i in range(1, total + 1):
        ciudad = random.choice(CIUDADES)
        clientes.append(
            {
                "cliente_id": code("CLI", i),
                "nombre": f"Cliente {i:02d} {random.choice(['Norte', 'Sur', 'Centro', 'Express'])}",
                "tipo_cliente": random.choice(TIPOS_CLIENTE),
                "ciudad": ciudad,
                "contacto": f"Contacto {i:02d}",
                "telefono": random_phone(),
                "email": f"cliente{i:02d}@siglog.demo",
                "estado": "Activo",
                "fecha_alta": datetime(2025, random.randint(1, 12), random.randint(1, 28)),
            }
        )
    return clientes


def build_vehiculos(total: int = 18) -> list[dict[str, Any]]:
    vehiculos = []
    for i in range(1, total + 1):
        tipo = random.choice(TIPOS_VEHICULO)
        capacidad = {
            "Van": random.randint(800, 1500),
            "Camion ligero": random.randint(2500, 4500),
            "Torton": random.randint(7000, 12000),
            "Trailer": random.randint(18000, 28000),
        }[tipo]
        consumo_base = {
            "Van": random.uniform(9.0, 13.0),
            "Camion ligero": random.uniform(14.0, 19.0),
            "Torton": random.uniform(22.0, 31.0),
            "Trailer": random.uniform(32.0, 42.0),
        }[tipo]
        anio = random.randint(2015, 2026)
        vehiculos.append(
            {
                "vehiculo_id": code("VEH", i),
                "placas": f"SIG-{random.randint(100, 999)}-{chr(64 + i)}",
                "tipo": tipo,
                "marca": random.choice(["Isuzu", "Freightliner", "Kenworth", "Mercedes", "Nissan"]),
                "modelo": f"Modelo {random.choice(['A', 'B', 'C', 'X'])}{random.randint(10, 99)}",
                "anio": anio,
                "capacidad_kg": capacidad,
                "kilometraje": random.randint(35000, 420000),
                "consumo_base_litros_100km": round(consumo_base, 2),
                "estado": random.choices(ESTADOS_VEHICULO, weights=[0.72, 0.08, 0.20])[0],
            }
        )
    return vehiculos


def build_operadores(total: int = 22) -> list[dict[str, Any]]:
    nombres = [
        "Carlos",
        "Miguel",
        "Jose",
        "Ana",
        "Luis",
        "Maria",
        "Sofia",
        "Diego",
        "Fernando",
        "Elena",
        "Rafael",
        "Daniela",
    ]
    apellidos = ["Lopez", "Garcia", "Hernandez", "Martinez", "Perez", "Sanchez", "Ramirez"]
    operadores = []
    for i in range(1, total + 1):
        operadores.append(
            {
                "operador_id": code("OPE", i),
                "nombre": f"{random.choice(nombres)} {random.choice(apellidos)}",
                "licencia": f"LIC-{random.randint(100000, 999999)}",
                "telefono": random_phone(),
                "experiencia_anios": random.randint(1, 18),
                "estado": random.choices(["Activo", "Descanso", "Inactivo"], weights=[0.78, 0.17, 0.05])[0],
            }
        )
    return operadores


def build_rutas(total: int = 24) -> list[dict[str, Any]]:
    rutas = []
    pares = set()
    while len(rutas) < total:
        origen, destino = random.sample(CIUDADES, 2)
        if (origen, destino) in pares:
            continue
        pares.add((origen, destino))

        distancia = random.randint(18, 1150)
        tipo = "Urbana" if distancia <= 80 else "Regional" if distancia <= 420 else "Larga distancia"
        velocidad_prom = {"Urbana": 35, "Regional": 70, "Larga distancia": 82}[tipo]
        tiempo = distancia / velocidad_prom + random.uniform(0.2, 1.4)

        rutas.append(
            {
                "ruta_id": code("RUT", len(rutas) + 1),
                "origen": origen,
                "destino": destino,
                "distancia_km": round(distancia, 2),
                "tiempo_estimado_horas": round(tiempo, 2),
                "tipo_ruta": tipo,
                "frecuencia_estimada_semana": random.randint(2, 25),
                "costo_peaje": round(max(0, distancia * random.uniform(0.45, 1.35)), 2),
                "estado": "Activa",
            }
        )
    return rutas


def delay_minutes(route: dict[str, Any], operator: dict[str, Any], vehicle: dict[str, Any], salida_hour: int) -> tuple[int, str | None]:
    trafico = random.choices(TRAFICO, weights=[0.35, 0.43, 0.22])[0]
    clima = random.choices(CLIMAS, weights=[0.70, 0.18, 0.06, 0.06])[0]

    base = np.random.normal(5, 12)
    if route["tipo_ruta"] == "Urbana":
        base += random.uniform(2, 12)
    if trafico == "Medio":
        base += random.uniform(5, 18)
    if trafico == "Alto":
        base += random.uniform(20, 55)
    if clima == "Lluvia":
        base += random.uniform(12, 36)
    if clima == "Niebla":
        base += random.uniform(18, 48)
    if clima == "Calor extremo":
        base += random.uniform(4, 20)
    if vehicle["estado"] == "En mantenimiento":
        base += random.uniform(18, 60)
    if operator["experiencia_anios"] < 3:
        base += random.uniform(8, 22)
    if salida_hour in {7, 8, 9, 17, 18, 19}:
        base += random.uniform(12, 40)
    if random.random() < 0.07:
        base += random.uniform(30, 90)

    delay = max(0, int(round(base)))
    if delay <= 15:
        return delay, None

    if trafico == "Alto":
        return delay, "Trafico"
    if clima in {"Lluvia", "Niebla", "Calor extremo"}:
        return delay, "Clima"
    if vehicle["estado"] == "En mantenimiento":
        return delay, "Falla mecanica"
    return delay, random.choice(CAUSAS_RETRASO)


def build_entregas(
    clientes: list[dict[str, Any]],
    vehiculos: list[dict[str, Any]],
    operadores: list[dict[str, Any]],
    rutas: list[dict[str, Any]],
    total: int,
) -> list[dict[str, Any]]:
    entregas = []
    start_date = datetime(2026, 1, 1)

    rutas_ponderadas = random.choices(rutas, k=len(rutas) * 3)
    for i in range(1, total + 1):
        ruta = random.choice(rutas_ponderadas)
        vehiculo = random.choice(vehiculos)
        operador = random.choice(operadores)
        cliente = random.choice(clientes)
        fecha = start_date + timedelta(days=random.randint(0, 210))
        hora = random.choices(
            population=[5, 6, 7, 8, 9, 10, 11, 12, 14, 15, 16, 17, 18, 19, 20],
            weights=[3, 4, 9, 11, 10, 6, 5, 4, 5, 5, 6, 10, 12, 8, 2],
            k=1,
        )[0]
        fecha_salida = fecha.replace(hour=hora, minute=random.choice([0, 15, 30, 45]))
        retraso, causa = delay_minutes(ruta, operador, vehiculo, hora)
        duracion_real = ruta["tiempo_estimado_horas"] + retraso / 60 + max(0, random.gauss(0.15, 0.25))
        fecha_llegada = fecha_salida + timedelta(hours=duracion_real)
        carga = random.randint(80, max(100, int(vehiculo["capacidad_kg"] * random.uniform(0.35, 0.96))))

        entregas.append(
            {
                "entrega_id": code("ENT", i),
                "cliente_id": cliente["cliente_id"],
                "vehiculo_id": vehiculo["vehiculo_id"],
                "operador_id": operador["operador_id"],
                "ruta_id": ruta["ruta_id"],
                "fecha_salida": fecha_salida,
                "fecha_llegada": fecha_llegada,
                "hora_salida": hora,
                "dia_semana": fecha_salida.strftime("%A"),
                "carga_kg": carga,
                "distancia_km": ruta["distancia_km"],
                "tiempo_estimado_horas": ruta["tiempo_estimado_horas"],
                "duracion_real_horas": round(duracion_real, 2),
                "retraso_min": retraso,
                "llego_tarde": retraso > 15,
                "causa_retraso": causa or "Sin retraso",
                "clima": random.choice(CLIMAS),
                "trafico": random.choice(TRAFICO),
                "estado_entrega": "Tarde" if retraso > 15 else "Entregada",
            }
        )
    return entregas


def build_combustible(entregas: list[dict[str, Any]], vehiculos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    vehiculo_map = {vehiculo["vehiculo_id"]: vehiculo for vehiculo in vehiculos}
    combustible = []
    precio_litro = 24.7

    for i, entrega in enumerate(entregas, start=1):
        vehiculo = vehiculo_map[entrega["vehiculo_id"]]
        factor_carga = 1 + min(0.35, entrega["carga_kg"] / max(vehiculo["capacidad_kg"], 1) * 0.18)
        factor_retraso = 1 + min(0.25, entrega["retraso_min"] / 300)
        litros = entrega["distancia_km"] * vehiculo["consumo_base_litros_100km"] / 100
        litros = litros * factor_carga * factor_retraso * random.uniform(0.92, 1.11)
        costo = litros * precio_litro * random.uniform(0.96, 1.08)

        combustible.append(
            {
                "combustible_id": code("COM", i),
                "entrega_id": entrega["entrega_id"],
                "vehiculo_id": entrega["vehiculo_id"],
                "fecha": entrega["fecha_salida"],
                "litros": round(litros, 2),
                "costo": round(costo, 2),
                "kilometraje_registrado": int(vehiculo["kilometraje"] + random.randint(0, 15000)),
                "rendimiento_km_l": round(entrega["distancia_km"] / max(litros, 0.1), 2),
            }
        )
    return combustible


def build_mantenimiento(vehiculos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    mantenimiento = []
    counter = 1
    today = datetime(2026, 8, 16)

    for vehiculo in vehiculos:
        servicios = random.randint(2, 5)
        for _ in range(servicios):
            tipo = random.choice(TIPOS_MANTENIMIENTO)
            fecha = today - timedelta(days=random.randint(15, 320))
            proximo = fecha + timedelta(days=random.randint(60, 180))
            costo_base = {
                "Preventivo": random.uniform(2500, 6500),
                "Correctivo": random.uniform(7000, 24000),
                "Cambio de llantas": random.uniform(9000, 42000),
                "Frenos": random.uniform(5000, 19000),
                "Motor": random.uniform(15000, 65000),
            }[tipo]
            mantenimiento.append(
                {
                    "mantenimiento_id": code("MAN", counter),
                    "vehiculo_id": vehiculo["vehiculo_id"],
                    "fecha": fecha,
                    "tipo_mantenimiento": tipo,
                    "descripcion": f"Servicio {tipo.lower()} para {vehiculo['placas']}",
                    "costo": round(costo_base, 2),
                    "proximo_mantenimiento": proximo,
                    "requiere_atencion": proximo <= today + timedelta(days=30),
                    "estado": "Pendiente" if proximo <= today else "Realizado",
                }
            )
            counter += 1
    return mantenimiento


def seed_database(drop: bool, total_entregas: int) -> None:
    random.seed(RANDOM_SEED)
    np.random.seed(RANDOM_SEED)

    ok, message = check_connection()
    if not ok:
        raise RuntimeError(f"No se pudo conectar a MongoDB: {message}")

    db = get_database()
    if drop:
        for collection_name in collection_names():
            db[collection_name].drop()

    ensure_indexes(db)

    clientes = build_clientes()
    vehiculos = build_vehiculos()
    operadores = build_operadores()
    rutas = build_rutas()
    entregas = build_entregas(clientes, vehiculos, operadores, rutas, total_entregas)
    combustible = build_combustible(entregas, vehiculos)
    mantenimiento = build_mantenimiento(vehiculos)
    usuarios = build_default_users()

    payload = {
        COLLECTIONS["clientes"]: clientes,
        COLLECTIONS["vehiculos"]: vehiculos,
        COLLECTIONS["operadores"]: operadores,
        COLLECTIONS["rutas"]: rutas,
        COLLECTIONS["entregas"]: entregas,
        COLLECTIONS["combustible"]: combustible,
        COLLECTIONS["mantenimiento"]: mantenimiento,
        COLLECTIONS["usuarios"]: usuarios,
    }

    for collection_name, documents in payload.items():
        if documents:
            db[collection_name].insert_many(documents, ordered=False)

    print(f"Base de datos '{MONGO_DB_NAME}' lista.")
    for collection_name in collection_names():
        print(f"- {collection_name}: {db[collection_name].count_documents({})} documentos")
    print("\nUsuarios demo:")
    for user in DEMO_CREDENTIALS:
        print(f"- {user['username']} / {user['password']} ({user['rol']})")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Carga datos de ejemplo para SIG-LOG en MongoDB.")
    parser.add_argument("--drop", action="store_true", help="Elimina las colecciones antes de cargar datos.")
    parser.add_argument("--entregas", type=int, default=450, help="Cantidad de entregas de ejemplo.")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    seed_database(drop=args.drop, total_entregas=args.entregas)
