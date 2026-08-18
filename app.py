"""SIG-LOG en Python + HTML.

Ejecutar:
    python app.py
"""

from __future__ import annotations

from datetime import datetime, time
from functools import wraps
from typing import Any

import pandas as pd
from flask import Flask, make_response, redirect, render_template, request, send_file, session, url_for
from pymongo.errors import DuplicateKeyError
from werkzeug.security import check_password_hash

from siglog.analysis import (
    classification_late_delivery,
    dataframe_profile,
    delayed_routes,
    deliveries_by_hour,
    deliveries_by_month,
    delay_causes,
    fuel_by_vehicle,
    get_dataframes,
    kpi_summary,
    linear_regression_fuel,
    maintenance_due,
    multiple_regression_delay,
    operator_deliveries,
    prepare_logistics_dataframe,
    route_clusters,
    top_routes,
    vehicle_costs,
)
from siglog.auth import ROLE_LABELS, ensure_default_users
from siglog.config import MONGO_DB_NAME, SECRET_KEY
from siglog.database import check_connection, delete_by_field, ensure_indexes, get_database
from siglog.text_utils import accent_text


app = Flask(__name__)
app.config["SECRET_KEY"] = SECRET_KEY


COLLECTION_ID_FIELDS = {
    "clientes": "cliente_id",
    "vehiculos": "vehiculo_id",
    "operadores": "operador_id",
    "rutas": "ruta_id",
    "entregas": "entrega_id",
    "combustible": "combustible_id",
    "mantenimiento": "mantenimiento_id",
}


COLLECTION_LABELS = {
    "clientes": "Clientes",
    "vehiculos": "Vehículos",
    "operadores": "Operadores",
    "rutas": "Rutas",
    "entregas": "Entregas",
    "combustible": "Combustible",
    "mantenimiento": "Mantenimiento",
    "usuarios": "Usuarios",
}


CAPTURE_ROLES = ("admin", "capturista")
ANALYSIS_ROLES = ("admin", "analista")
DELETE_ROLES = ("admin",)


def logged_user() -> dict[str, Any] | None:
    return session.get("user")


def has_role(*roles: str) -> bool:
    user = logged_user()
    return bool(user and user.get("rol") in roles)


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not logged_user():
            return redirect(url_for("login", next=request.full_path))
        return view(*args, **kwargs)

    return wrapped


def roles_required(*roles: str):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not logged_user():
                return redirect(url_for("login", next=request.full_path))
            if not has_role(*roles):
                return redirect(url_for("inicio", error="No tienes permiso para acceder a ese módulo."))
            return view(*args, **kwargs)

        return wrapped

    return decorator


def db_or_error():
    ok, message = check_connection()
    if not ok:
        return None, message
    db = get_database()
    ensure_indexes(db)
    ensure_default_users(db)
    return db, None


def next_code(db, collection: str, field: str, prefix: str) -> str:
    last = db[collection].find_one({field: {"$regex": f"^{prefix}"}}, sort=[(field, -1)])
    if not last:
        return f"{prefix}001"
    digits = "".join(ch for ch in str(last.get(field, "")) if ch.isdigit())
    number = int(digits or 0) + 1
    return f"{prefix}{number:03d}"


def collection_df(db, collection: str) -> pd.DataFrame:
    df = pd.DataFrame(list(db[collection].find({})))
    return df.drop(columns=["_id"], errors="ignore")


def table_payload(df: pd.DataFrame, max_rows: int = 80) -> dict[str, Any]:
    if df.empty:
        return {"columns": [], "rows": []}
    out = df.head(max_rows).copy()
    for column in out.columns:
        out[column] = out[column].map(format_value)
    return {"columns": list(out.columns), "rows": out.to_dict(orient="records")}


def format_value(value: Any) -> str:
    if pd.isna(value) if not isinstance(value, (list, dict, tuple)) else False:
        return ""
    if isinstance(value, float):
        return f"{value:,.2f}"
    if isinstance(value, (datetime, pd.Timestamp)):
        return value.strftime("%Y-%m-%d %H:%M")
    if isinstance(value, str):
        return accent_text(value)
    return str(value)


def parse_date(value: str) -> datetime:
    return datetime.strptime(value, "%Y-%m-%d")


def parse_float(value: str, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def parse_int(value: str, default: int = 0) -> int:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return default


def insert_document(db, collection: str, document: dict[str, Any], endpoint: str):
    try:
        db[collection].insert_one(document)
        return redirect(url_for(endpoint, mensaje="Registro guardado correctamente."))
    except DuplicateKeyError:
        return redirect(url_for(endpoint, error="Ya existe un registro con ese ID."))


def select_options(db, collection: str, field: str, label_field: str) -> list[dict[str, str]]:
    rows = list(db[collection].find({}))
    return [
        {
            "value": str(row.get(field, "")),
            "label": f"{row.get(field, '')} - {row.get(label_field, '')}",
        }
        for row in rows
    ]


def render_reportes(**context):
    response = make_response(render_template("reportes.html", **context))
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


def collection_count_cards(db) -> dict[str, int]:
    return {
        label: db[collection].count_documents({})
        for collection, label in COLLECTION_LABELS.items()
    }


def _details_from_df(df: pd.DataFrame, mapping: dict[str, str]) -> list[dict[str, Any]]:
    details = []
    for _, row in df.iterrows():
        detail = {}
        for column, label in mapping.items():
            if column in row:
                value = row[column]
                detail[label] = accent_text(value) if isinstance(value, str) else value
        details.append(detail)
    return details


def _series_chart(
    chart_type: str,
    title: str,
    labels,
    values,
    x_label: str,
    y_label: str,
    details: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    label_values = [accent_text(label) for label in labels]
    numeric_values = [float(value) for value in values]
    meta = []
    if x_label:
        meta.append(f"Eje X: {x_label}")
    if y_label:
        meta.append(f"Eje Y: {y_label}")
    meta.append(f"Elementos: {len(label_values)}")
    return {
        "type": chart_type,
        "title": title,
        "labels": label_values,
        "values": numeric_values,
        "xLabel": x_label,
        "yLabel": y_label,
        "meta": meta,
        "details": details or [],
    }


def _line_from_df(
    df: pd.DataFrame,
    title: str,
    label_col: str,
    value_col: str,
    x_label: str,
    y_label: str,
    details: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return _series_chart("line", title, df[label_col].astype(str).tolist(), df[value_col].tolist(), x_label, y_label, details)


def _bar_from_df(
    df: pd.DataFrame,
    title: str,
    label_col: str,
    value_col: str,
    x_label: str,
    y_label: str,
    horizontal: bool = False,
    details: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    chart_type = "bar-horizontal" if horizontal else "bar"
    return _series_chart(chart_type, title, df[label_col].astype(str).tolist(), df[value_col].tolist(), x_label, y_label, details)


def _pie_from_df(
    df: pd.DataFrame,
    title: str,
    label_col: str,
    value_col: str,
    details: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    return _series_chart("pie", title, df[label_col].astype(str).tolist(), df[value_col].tolist(), "Causa", "Casos", details)


def _regression_chart(data: pd.DataFrame) -> dict[str, Any] | None:
    if data.empty:
        return None
    sorted_data = data.sort_values("distancia_km")
    return {
        "type": "scatter",
        "title": "Regresión lineal: distancia vs litros",
        "xLabel": "Distancia km",
        "yLabel": "Litros",
        "meta": ["Puntos: entregas reales", "Línea: predicción", "Unidad X: km", "Unidad Y: litros"],
        "legend": [
            {"label": "Entregas reales", "color": "#1f77b4", "shape": "circle"},
            {"label": "Predicción", "color": "#d62728", "shape": "line"},
        ],
        "points": [
            {
                "x": float(row["distancia_km"]),
                "y": float(row["real_litros"]),
                "label": "Valor real",
                "detail": {
                    "Distancia recorrida (km)": float(row["distancia_km"]),
                    "Litros reales": float(row["real_litros"]),
                    "Litros estimados": float(row["pred_litros"]),
                    "Diferencia absoluta": abs(float(row["real_litros"]) - float(row["pred_litros"])),
                },
            }
            for _, row in sorted_data.iterrows()
        ],
        "line": [
            {
                "x": float(row["distancia_km"]),
                "y": float(row["pred_litros"]),
                "label": "Predicción",
            }
            for _, row in sorted_data.iterrows()
        ],
    }


def _confusion_chart(matrix) -> dict[str, Any] | None:
    if matrix is None:
        return None
    return {
        "type": "heatmap",
        "title": "Matriz de confusión",
        "xLabels": ["Predicción a tiempo", "Predicción tarde"],
        "yLabels": ["Real a tiempo", "Real tarde"],
        "matrix": matrix.tolist() if hasattr(matrix, "tolist") else matrix,
        "meta": ["Filas: resultado real", "Columnas: predicción", "Diagonal: aciertos"],
    }


def _cluster_chart(data: pd.DataFrame) -> dict[str, Any] | None:
    if data.empty:
        return None
    return {
        "type": "cluster-scatter",
        "title": "PCA de rutas agrupadas con KMeans",
        "xLabel": "Componente principal 1",
        "yLabel": "Componente principal 2",
        "meta": ["Punto: ruta", "Color: cluster", "Tamaño: envíos"],
        "sizeLabel": "Tamaño = envíos",
        "points": [
            {
                "x": float(row["PCA_1"]),
                "y": float(row["PCA_2"]),
                "group": str(row["cluster"]),
                "label": str(row["ruta_id"]),
                "size": float(row["envios"]),
                "detail": {
                    "Ruta": str(row["ruta_id"]),
                    "Cluster": str(row["cluster"]),
                    "Envíos": float(row["envios"]),
                    "Distancia promedio (km)": float(row["distancia_km"]),
                    "Tiempo estimado (h)": float(row["tiempo_estimado_horas"]),
                    "Retraso promedio (min)": float(row["retraso_promedio_min"]),
                    "Tasa de retraso (%)": float(row["tasa_retraso"]) * 100,
                    "Carga promedio (kg)": float(row["carga_promedio_kg"]),
                    "Litros promedio": float(row["litros_promedio"]),
                    "Costo promedio": float(row["costo_promedio"]),
                },
            }
            for _, row in data.iterrows()
        ],
    }


def cluster_summary_dataframe(data: pd.DataFrame) -> pd.DataFrame:
    if data.empty:
        return pd.DataFrame()
    summary = (
        data.groupby("cluster", as_index=False)
        .agg(
            rutas=("ruta_id", "count"),
            envios_totales=("envios", "sum"),
            distancia_promedio_km=("distancia_km", "mean"),
            retraso_promedio_min=("retraso_promedio_min", "mean"),
            tasa_retraso_promedio_pct=("tasa_retraso", lambda values: values.mean() * 100),
            carga_promedio_kg=("carga_promedio_kg", "mean"),
            litros_promedio=("litros_promedio", "mean"),
            costo_promedio=("costo_promedio", "mean"),
        )
        .round(2)
    )
    return summary.rename(
        columns={
            "cluster": "Cluster",
            "rutas": "Rutas",
            "envios_totales": "Envíos totales",
            "distancia_promedio_km": "Distancia promedio km",
            "retraso_promedio_min": "Retraso promedio min",
            "tasa_retraso_promedio_pct": "Tasa de retraso promedio %",
            "carga_promedio_kg": "Carga promedio kg",
            "litros_promedio": "Litros promedio",
            "costo_promedio": "Costo promedio",
        }
    )


def build_interactive_charts(
    top_rutas: pd.DataFrame,
    costos: pd.DataFrame,
    horas: pd.DataFrame,
    causas: pd.DataFrame,
    meses: pd.DataFrame,
    rutas_retraso: pd.DataFrame,
    linear,
    classifier,
    clusters,
) -> dict[str, Any]:
    return {
        "rutas": _bar_from_df(
            top_rutas,
            "Rutas más utilizadas",
            "ruta",
            "envios",
            "Número de envíos",
            "Ruta",
            horizontal=True,
            details=_details_from_df(top_rutas, {"envios": "Envíos", "retraso_promedio_min": "Retraso promedio (min)"}),
        ),
        "horas": _line_from_df(
            horas,
            "Horarios de mayor saturación",
            "hora_salida",
            "envios",
            "Hora de salida (24 h)",
            "Entregas registradas",
            details=_details_from_df(horas, {"envios": "Entregas", "tasa_retraso": "Tasa de retraso (%)"}),
        ),
        "costos": _bar_from_df(
            costos,
            "Vehículos con mayor costo operativo",
            "vehiculo_id",
            "costo_total",
            "Vehículo",
            "Costo total",
            details=_details_from_df(costos, {"entregas": "Entregas", "litros": "Litros", "costo_combustible": "Costo combustible", "costo_mantenimiento": "Costo mantenimiento", "costo_total": "Costo total"}),
        ),
        "causas": _pie_from_df(
            causas,
            "Causas principales de retraso",
            "causa_retraso",
            "casos",
            details=_details_from_df(causas, {"casos": "Casos", "retraso_promedio_min": "Retraso promedio (min)"}),
        ),
        "meses": _line_from_df(
            meses,
            "Demanda mensual de servicios",
            "mes",
            "envios",
            "Mes",
            "Entregas registradas",
            details=_details_from_df(meses, {"envios": "Envíos", "retrasos": "Entregas tarde", "costo_combustible": "Costo combustible"}),
        ),
        "rutas_retraso": _bar_from_df(
            rutas_retraso,
            "Rutas con mayor porcentaje de retraso",
            "ruta",
            "tasa_retraso",
            "Tasa de retraso (%)",
            "Ruta",
            horizontal=True,
            details=_details_from_df(rutas_retraso, {"entregas": "Entregas", "tasa_retraso": "Tasa de retraso (%)", "retraso_promedio_min": "Retraso promedio (min)"}),
        ),
        "linear": _regression_chart(linear.data),
        "confusion": _confusion_chart(classifier.extra.get("matriz_confusion")) if classifier.extra else None,
        "codo": _line_from_df(
            clusters.extra.get("scores"),
            "Método del codo",
            "k",
            "inercia",
            "Número de clusters",
            "Inercia",
            details=_details_from_df(clusters.extra.get("scores"), {"k": "Clusters", "inercia": "Inercia", "indice_silueta": "Índice de silueta"}),
        ) if clusters.extra and "scores" in clusters.extra else None,
        "silueta": _line_from_df(
            clusters.extra.get("scores"),
            "Índice de silueta",
            "k",
            "indice_silueta",
            "Número de clusters",
            "Índice de silueta",
            details=_details_from_df(clusters.extra.get("scores"), {"k": "Clusters", "inercia": "Inercia", "indice_silueta": "Índice de silueta"}),
        ) if clusters.extra and "scores" in clusters.extra else None,
        "pca": _cluster_chart(clusters.data),
    }


def build_report_context(db) -> dict[str, Any]:
    dfs = get_dataframes(db)
    main_df = prepare_logistics_dataframe(db)
    mantenimiento_df = dfs.get("mantenimiento", pd.DataFrame())
    vehiculos_df = dfs.get("vehiculos", pd.DataFrame())
    updated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    counts = collection_count_cards(db)

    if main_df.empty:
        return {
            "empty": True,
            "updated_at": updated_at,
            "collection_counts": counts,
            "pdf_data": {},
        }

    top_rutas = top_routes(main_df)
    costos = vehicle_costs(main_df, mantenimiento_df).head(10)
    horas = deliveries_by_hour(main_df)
    causas = delay_causes(main_df)
    meses = deliveries_by_month(main_df)
    rutas_retraso = delayed_routes(main_df)
    operadores_top = operator_deliveries(main_df)
    combustible_top = fuel_by_vehicle(main_df).head(10)
    mantenimiento_pendiente = maintenance_due(mantenimiento_df, vehiculos_df)
    profile = dataframe_profile(main_df)
    describe = main_df.select_dtypes(include="number").describe().round(2).reset_index()

    linear = linear_regression_fuel(main_df)
    multiple = multiple_regression_delay(main_df)
    classifier = classification_late_delivery(main_df)
    clusters = route_clusters(main_df)
    cluster_summary = cluster_summary_dataframe(clusters.data)

    chart_data = build_interactive_charts(
        top_rutas=top_rutas,
        costos=costos,
        horas=horas,
        causas=causas,
        meses=meses,
        rutas_retraso=rutas_retraso,
        linear=linear,
        classifier=classifier,
        clusters=clusters,
    )

    return {
        "empty": False,
        "kpis": kpi_summary(main_df, mantenimiento_df),
        "chart_data": chart_data,
        "updated_at": updated_at,
        "collection_counts": counts,
        "top_rutas": table_payload(top_rutas),
        "operadores": table_payload(operadores_top),
        "combustible": table_payload(combustible_top),
        "mantenimiento": table_payload(mantenimiento_pendiente),
        "profile": table_payload(profile, max_rows=120),
        "describe": table_payload(describe),
        "linear": linear,
        "multiple": multiple,
        "classifier": classifier,
        "clusters": clusters,
        "coeficientes": table_payload(multiple.extra.get("coeficientes", pd.DataFrame())) if multiple.extra else {"columns": [], "rows": []},
        "cluster_table": table_payload(clusters.data),
        "cluster_summary": table_payload(cluster_summary),
        "db_shape": main_df.shape,
        "pdf_data": {
            "top_rutas": top_rutas,
            "costos": costos,
            "horas": horas,
            "causas": causas,
            "meses": meses,
            "rutas_retraso": rutas_retraso,
            "operadores_top": operadores_top,
            "combustible_top": combustible_top,
            "mantenimiento_pendiente": mantenimiento_pendiente,
            "profile": profile,
            "describe": describe,
            "cluster_summary": cluster_summary,
        },
    }


@app.context_processor
def inject_globals():
    return {
        "mongo_db_name": MONGO_DB_NAME,
        "active_path": request.path,
        "current_user": logged_user(),
        "role_labels": ROLE_LABELS,
        "can_capture": has_role(*CAPTURE_ROLES),
        "can_analyze": has_role(*ANALYSIS_ROLES),
        "can_delete": has_role(*DELETE_ROLES),
    }


@app.route("/login", methods=["GET", "POST"])
def login():
    if logged_user():
        return redirect(url_for("inicio"))

    db, error = db_or_error()
    username = request.form.get("username", "").strip().lower()

    if request.method == "POST" and not error:
        password = request.form.get("password", "")
        user = db["usuarios"].find_one({"username": username})
        valid_password = bool(user and check_password_hash(user.get("password_hash", ""), password))
        active_user = bool(user and user.get("estado", "Activo") == "Activo")

        if valid_password and active_user:
            session["user"] = {
                "usuario_id": user.get("usuario_id"),
                "username": user.get("username"),
                "nombre": user.get("nombre"),
                "rol": user.get("rol"),
                "rol_label": ROLE_LABELS.get(user.get("rol"), user.get("rol", "")),
            }
            next_url = request.args.get("next") or url_for("inicio")
            if not next_url.startswith("/") or next_url.startswith("//"):
                next_url = url_for("inicio")
            return redirect(next_url)

        error = "Usuario o contraseña incorrectos."

    return render_template("login.html", error=error, username=username)


@app.get("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("login", mensaje="Sesión cerrada correctamente."))


@app.get("/")
@login_required
def inicio():
    db, error = db_or_error()
    if error:
        return render_template("error.html", error=error)

    main_df = prepare_logistics_dataframe(db)
    dfs = get_dataframes(db)
    kpis = kpi_summary(main_df, dfs.get("mantenimiento", pd.DataFrame()))
    return render_template("index.html", kpis=kpis)


@app.route("/clientes", methods=["GET", "POST"])
@roles_required(*CAPTURE_ROLES)
def clientes():
    db, error = db_or_error()
    if error:
        return render_template("error.html", error=error)

    if request.method == "POST":
        document = {
            "cliente_id": request.form["cliente_id"],
            "nombre": request.form["nombre"],
            "tipo_cliente": request.form["tipo_cliente"],
            "ciudad": request.form["ciudad"],
            "contacto": request.form["contacto"],
            "telefono": request.form["telefono"],
            "email": request.form["email"],
            "estado": request.form["estado"],
            "fecha_alta": datetime.now(),
        }
        return insert_document(db, "clientes", document, "clientes")

    df = collection_df(db, "clientes")
    return render_template(
        "collection.html",
        title="Clientes",
        collection="clientes",
        id_field="cliente_id",
        form_type="clientes",
        next_id=next_code(db, "clientes", "cliente_id", "CLI"),
        table=table_payload(df),
    )


@app.route("/vehiculos", methods=["GET", "POST"])
@roles_required(*CAPTURE_ROLES)
def vehiculos():
    db, error = db_or_error()
    if error:
        return render_template("error.html", error=error)

    if request.method == "POST":
        document = {
            "vehiculo_id": request.form["vehiculo_id"],
            "placas": request.form["placas"],
            "tipo": request.form["tipo"],
            "marca": request.form["marca"],
            "modelo": request.form["modelo"],
            "anio": parse_int(request.form["anio"]),
            "capacidad_kg": parse_float(request.form["capacidad_kg"]),
            "kilometraje": parse_float(request.form["kilometraje"]),
            "consumo_base_litros_100km": parse_float(request.form["consumo_base_litros_100km"]),
            "estado": request.form["estado"],
        }
        return insert_document(db, "vehiculos", document, "vehiculos")

    df = collection_df(db, "vehiculos")
    return render_template(
        "collection.html",
        title="Vehículos",
        collection="vehiculos",
        id_field="vehiculo_id",
        form_type="vehiculos",
        next_id=next_code(db, "vehiculos", "vehiculo_id", "VEH"),
        table=table_payload(df),
    )


@app.route("/operadores", methods=["GET", "POST"])
@roles_required(*CAPTURE_ROLES)
def operadores():
    db, error = db_or_error()
    if error:
        return render_template("error.html", error=error)

    if request.method == "POST":
        document = {
            "operador_id": request.form["operador_id"],
            "nombre": request.form["nombre"],
            "licencia": request.form["licencia"],
            "telefono": request.form["telefono"],
            "experiencia_anios": parse_int(request.form["experiencia_anios"]),
            "estado": request.form["estado"],
        }
        return insert_document(db, "operadores", document, "operadores")

    df = collection_df(db, "operadores")
    return render_template(
        "collection.html",
        title="Operadores",
        collection="operadores",
        id_field="operador_id",
        form_type="operadores",
        next_id=next_code(db, "operadores", "operador_id", "OPE"),
        table=table_payload(df),
    )


@app.route("/rutas", methods=["GET", "POST"])
@roles_required(*CAPTURE_ROLES)
def rutas():
    db, error = db_or_error()
    if error:
        return render_template("error.html", error=error)

    if request.method == "POST":
        document = {
            "ruta_id": request.form["ruta_id"],
            "origen": request.form["origen"],
            "destino": request.form["destino"],
            "distancia_km": parse_float(request.form["distancia_km"]),
            "tiempo_estimado_horas": parse_float(request.form["tiempo_estimado_horas"]),
            "tipo_ruta": request.form["tipo_ruta"],
            "frecuencia_estimada_semana": parse_int(request.form["frecuencia_estimada_semana"]),
            "costo_peaje": parse_float(request.form["costo_peaje"]),
            "estado": request.form["estado"],
        }
        return insert_document(db, "rutas", document, "rutas")

    df = collection_df(db, "rutas")
    return render_template(
        "collection.html",
        title="Rutas",
        collection="rutas",
        id_field="ruta_id",
        form_type="rutas",
        next_id=next_code(db, "rutas", "ruta_id", "RUT"),
        table=table_payload(df),
    )


@app.route("/entregas", methods=["GET", "POST"])
@roles_required(*CAPTURE_ROLES)
def entregas():
    db, error = db_or_error()
    if error:
        return render_template("error.html", error=error)

    if request.method == "POST":
        ruta = db["rutas"].find_one({"ruta_id": request.form["ruta_id"]}) or {}
        fecha = parse_date(request.form["fecha_salida"])
        hora = parse_int(request.form["hora_salida"])
        fecha_salida = datetime.combine(fecha.date(), time(hour=hora))
        retraso = parse_int(request.form["retraso_min"])
        duracion_real = parse_float(ruta.get("tiempo_estimado_horas", 0)) + retraso / 60
        document = {
            "entrega_id": request.form["entrega_id"],
            "cliente_id": request.form["cliente_id"],
            "vehiculo_id": request.form["vehiculo_id"],
            "operador_id": request.form["operador_id"],
            "ruta_id": request.form["ruta_id"],
            "fecha_salida": fecha_salida,
            "fecha_llegada": fecha_salida + pd.Timedelta(hours=duracion_real),
            "hora_salida": hora,
            "dia_semana": fecha_salida.strftime("%A"),
            "carga_kg": parse_float(request.form["carga_kg"]),
            "distancia_km": parse_float(ruta.get("distancia_km", 0)),
            "tiempo_estimado_horas": parse_float(ruta.get("tiempo_estimado_horas", 0)),
            "duracion_real_horas": round(duracion_real, 2),
            "retraso_min": retraso,
            "llego_tarde": retraso > 15,
            "causa_retraso": request.form["causa_retraso"],
            "clima": request.form["clima"],
            "trafico": request.form["trafico"],
            "estado_entrega": "Tarde" if retraso > 15 else "Entregada",
        }
        return insert_document(db, "entregas", document, "entregas")

    df = collection_df(db, "entregas")
    options = {
        "clientes": select_options(db, "clientes", "cliente_id", "nombre"),
        "vehiculos": select_options(db, "vehiculos", "vehiculo_id", "placas"),
        "operadores": select_options(db, "operadores", "operador_id", "nombre"),
        "rutas": select_options(db, "rutas", "ruta_id", "destino"),
    }
    return render_template(
        "collection.html",
        title="Entregas",
        collection="entregas",
        id_field="entrega_id",
        form_type="entregas",
        next_id=next_code(db, "entregas", "entrega_id", "ENT"),
        options=options,
        table=table_payload(df),
    )


@app.route("/combustible", methods=["GET", "POST"])
@roles_required(*CAPTURE_ROLES)
def combustible():
    db, error = db_or_error()
    if error:
        return render_template("error.html", error=error)

    if request.method == "POST":
        document = {
            "combustible_id": request.form["combustible_id"],
            "entrega_id": request.form.get("entrega_id") or None,
            "vehiculo_id": request.form["vehiculo_id"],
            "fecha": parse_date(request.form["fecha"]),
            "litros": parse_float(request.form["litros"]),
            "costo": parse_float(request.form["costo"]),
            "kilometraje_registrado": parse_int(request.form["kilometraje_registrado"]),
            "rendimiento_km_l": parse_float(request.form["rendimiento_km_l"]),
        }
        return insert_document(db, "combustible", document, "combustible")

    df = collection_df(db, "combustible")
    options = {"vehiculos": select_options(db, "vehiculos", "vehiculo_id", "placas")}
    return render_template(
        "collection.html",
        title="Combustible",
        collection="combustible",
        id_field="combustible_id",
        form_type="combustible",
        next_id=next_code(db, "combustible", "combustible_id", "COM"),
        options=options,
        table=table_payload(df),
    )


@app.route("/mantenimiento", methods=["GET", "POST"])
@roles_required(*CAPTURE_ROLES)
def mantenimiento():
    db, error = db_or_error()
    if error:
        return render_template("error.html", error=error)

    if request.method == "POST":
        proximo = parse_date(request.form["proximo_mantenimiento"])
        document = {
            "mantenimiento_id": request.form["mantenimiento_id"],
            "vehiculo_id": request.form["vehiculo_id"],
            "fecha": parse_date(request.form["fecha"]),
            "tipo_mantenimiento": request.form["tipo_mantenimiento"],
            "descripcion": request.form["descripcion"],
            "costo": parse_float(request.form["costo"]),
            "proximo_mantenimiento": proximo,
            "requiere_atencion": request.form.get("requiere_atencion") == "on",
            "estado": request.form["estado"],
        }
        return insert_document(db, "mantenimiento", document, "mantenimiento")

    df = collection_df(db, "mantenimiento")
    options = {"vehiculos": select_options(db, "vehiculos", "vehiculo_id", "placas")}
    return render_template(
        "collection.html",
        title="Mantenimiento",
        collection="mantenimiento",
        id_field="mantenimiento_id",
        form_type="mantenimiento",
        next_id=next_code(db, "mantenimiento", "mantenimiento_id", "MAN"),
        options=options,
        table=table_payload(df),
    )


@app.post("/eliminar/<collection>/<field>/<value>")
@roles_required(*DELETE_ROLES)
def eliminar(collection: str, field: str, value: str):
    if collection not in COLLECTION_ID_FIELDS or COLLECTION_ID_FIELDS[collection] != field:
        return redirect(url_for("inicio", error="Solicitud invalida."))
    db, error = db_or_error()
    if error:
        return render_template("error.html", error=error)
    delete_by_field(db, collection, field, value)
    return redirect(url_for(collection, mensaje="Registro eliminado."))


@app.get("/reportes")
@roles_required(*ANALYSIS_ROLES)
def reportes():
    db, error = db_or_error()
    if error:
        return render_template("error.html", error=error)

    return render_reportes(**build_report_context(db))


@app.get("/reportes/exportar-pdf")
@roles_required(*ANALYSIS_ROLES)
def exportar_reporte_pdf():
    db, error = db_or_error()
    if error:
        return render_template("error.html", error=error)

    try:
        from siglog.report_pdf import build_report_pdf
    except ModuleNotFoundError as exc:
        if exc.name and exc.name.startswith("reportlab"):
            return redirect(url_for("reportes", error="Instala reportlab con: pip install -r requirements.txt"))
        raise

    report_context = build_report_context(db)
    if report_context.get("empty"):
        return redirect(url_for("reportes", error="No hay datos suficientes para exportar el PDF."))

    pdf_buffer = build_report_pdf(report_context, logged_user())
    filename = f"SIG-LOG_reporte_analisis_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
    return send_file(
        pdf_buffer,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename,
    )


@app.get("/metodologias")
@login_required
def metodologias():
    return render_template("metodologias.html")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True, use_reloader=False)
