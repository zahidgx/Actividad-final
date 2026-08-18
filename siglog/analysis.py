"""Análisis, ETL y modelos de Machine Learning para SIG-LOG."""

from __future__ import annotations

from dataclasses import dataclass
from math import sqrt
from typing import Any

import numpy as np
import pandas as pd
from pymongo.database import Database
from sklearn.cluster import KMeans
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    silhouette_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from siglog.config import COLLECTIONS


@dataclass
class ModelResult:
    title: str
    metrics: dict[str, float]
    data: pd.DataFrame
    extra: dict[str, Any]


def _drop_mongo_id(df: pd.DataFrame) -> pd.DataFrame:
    if "_id" in df.columns:
        df = df.drop(columns=["_id"])
    return df


def collection_to_dataframe(db: Database, collection_name: str) -> pd.DataFrame:
    """Extrae documentos de MongoDB y los convierte a DataFrame."""
    documents = list(db[collection_name].find({}))
    if not documents:
        return pd.DataFrame()
    return _drop_mongo_id(pd.DataFrame(documents))


def get_dataframes(db: Database) -> dict[str, pd.DataFrame]:
    """Extrae todas las colecciones como DataFrames."""
    return {
        key: collection_to_dataframe(db, collection)
        for key, collection in COLLECTIONS.items()
    }


def prepare_logistics_dataframe(db: Database) -> pd.DataFrame:
    """ETL principal: extrae, transforma y une datos para análisis."""
    dfs = get_dataframes(db)
    entregas = dfs["entregas"].copy()
    if entregas.empty:
        return entregas

    rutas = dfs["rutas"].copy()
    vehiculos = dfs["vehiculos"].copy()
    operadores = dfs["operadores"].copy()
    clientes = dfs["clientes"].copy()
    combustible = dfs["combustible"].copy()

    for date_col in ["fecha_salida", "fecha_llegada"]:
        if date_col in entregas.columns:
            entregas[date_col] = pd.to_datetime(entregas[date_col])

    entregas["fecha"] = entregas["fecha_salida"].dt.date
    entregas["mes"] = entregas["fecha_salida"].dt.to_period("M").astype(str)
    entregas["dia_mes"] = entregas["fecha_salida"].dt.day
    entregas["semana"] = entregas["fecha_salida"].dt.isocalendar().week.astype(int)

    if not rutas.empty:
        rutas = rutas.rename(columns={"origen": "origen_ruta", "destino": "destino_ruta", "tipo_ruta": "tipo_ruta_catalogo"})
        entregas = entregas.merge(rutas, on="ruta_id", how="left", suffixes=("", "_ruta"))

    if not vehiculos.empty:
        vehiculos["antiguedad_vehiculo"] = 2026 - vehiculos["anio"]
        vehiculos = vehiculos.rename(columns={"estado": "estado_vehiculo", "tipo": "tipo_vehiculo"})
        entregas = entregas.merge(vehiculos, on="vehiculo_id", how="left", suffixes=("", "_vehiculo"))

    if not operadores.empty:
        operadores = operadores.rename(columns={"nombre": "nombre_operador", "estado": "estado_operador"})
        entregas = entregas.merge(operadores, on="operador_id", how="left", suffixes=("", "_operador"))

    if not clientes.empty:
        clientes = clientes.rename(columns={"nombre": "nombre_cliente", "ciudad": "ciudad_cliente", "estado": "estado_cliente"})
        entregas = entregas.merge(clientes, on="cliente_id", how="left", suffixes=("", "_cliente"))

    if not combustible.empty:
        combustible = combustible.rename(columns={"costo": "costo_combustible", "litros": "litros_combustible"})
        keep_cols = ["entrega_id", "combustible_id", "litros_combustible", "costo_combustible", "rendimiento_km_l"]
        entregas = entregas.merge(combustible[keep_cols], on="entrega_id", how="left")

    numeric_cols = [
        "distancia_km",
        "tiempo_estimado_horas",
        "duracion_real_horas",
        "retraso_min",
        "carga_kg",
        "litros_combustible",
        "costo_combustible",
        "rendimiento_km_l",
        "capacidad_kg",
        "kilometraje",
        "consumo_base_litros_100km",
        "experiencia_anios",
        "costo_peaje",
        "antiguedad_vehiculo",
    ]
    for col in numeric_cols:
        if col in entregas.columns:
            entregas[col] = pd.to_numeric(entregas[col], errors="coerce")

    return entregas


def dataframe_profile(df: pd.DataFrame) -> pd.DataFrame:
    """Resumen del DataFrame para justificar gráficas y preparación."""
    if df.empty:
        return pd.DataFrame()
    profile = pd.DataFrame(
        {
            "tipo_dato": df.dtypes.astype(str),
            "nulos": df.isna().sum(),
            "nulos_pct": (df.isna().mean() * 100).round(2),
            "valores_unicos": df.nunique(dropna=True),
        }
    )
    return profile.reset_index(names="columna")


def kpi_summary(df: pd.DataFrame, mantenimiento: pd.DataFrame) -> dict[str, Any]:
    if df.empty:
        return {
            "Entregas": 0,
            "Tasa de retraso (%)": 0,
            "Costo de combustible": 0,
            "Retraso promedio (min)": 0,
            "Vehículos por atender": 0,
        }
    vehiculos_atencion = 0
    if not mantenimiento.empty and "requiere_atencion" in mantenimiento.columns:
        vehiculos_atencion = int(mantenimiento.loc[mantenimiento["requiere_atencion"], "vehiculo_id"].nunique())

    return {
        "Entregas": int(df["entrega_id"].nunique()),
        "Tasa de retraso (%)": round(float(df["llego_tarde"].mean() * 100), 2),
        "Costo de combustible": round(float(df["costo_combustible"].sum()), 2) if "costo_combustible" in df else 0,
        "Retraso promedio (min)": round(float(df["retraso_min"].mean()), 2),
        "Vehículos por atender": vehiculos_atencion,
    }


def top_routes(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    label = df["origen_ruta"].fillna("") + " -> " + df["destino_ruta"].fillna("")
    out = (
        df.assign(ruta=label)
        .groupby(["ruta_id", "ruta"], as_index=False)
        .agg(envios=("entrega_id", "count"), retraso_promedio_min=("retraso_min", "mean"))
        .sort_values("envios", ascending=False)
        .head(n)
    )
    out["retraso_promedio_min"] = out["retraso_promedio_min"].round(2)
    return out


def vehicle_costs(df: pd.DataFrame, mantenimiento: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    fuel = (
        df.groupby("vehiculo_id", as_index=False)
        .agg(
            entregas=("entrega_id", "count"),
            litros=("litros_combustible", "sum"),
            costo_combustible=("costo_combustible", "sum"),
            retraso_promedio_min=("retraso_min", "mean"),
        )
    )
    if not mantenimiento.empty:
        maint = mantenimiento.groupby("vehiculo_id", as_index=False).agg(costo_mantenimiento=("costo", "sum"))
        fuel = fuel.merge(maint, on="vehiculo_id", how="left")
    else:
        fuel["costo_mantenimiento"] = 0
    fuel["costo_mantenimiento"] = fuel["costo_mantenimiento"].fillna(0)
    fuel["costo_total"] = fuel["costo_combustible"].fillna(0) + fuel["costo_mantenimiento"]
    return fuel.sort_values("costo_total", ascending=False).round(2)


def operator_deliveries(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    return (
        df.groupby(["operador_id", "nombre_operador"], as_index=False)
        .agg(entregas=("entrega_id", "count"), retrasos=("llego_tarde", "sum"), retraso_promedio_min=("retraso_min", "mean"))
        .sort_values("entregas", ascending=False)
        .head(n)
        .round(2)
    )


def delayed_routes(df: pd.DataFrame, n: int = 10) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    label = df["origen_ruta"].fillna("") + " -> " + df["destino_ruta"].fillna("")
    return (
        df.assign(ruta=label)
        .groupby(["ruta_id", "ruta"], as_index=False)
        .agg(
            entregas=("entrega_id", "count"),
            tasa_retraso=("llego_tarde", "mean"),
            retraso_promedio_min=("retraso_min", "mean"),
        )
        .assign(tasa_retraso=lambda x: (x["tasa_retraso"] * 100).round(2))
        .sort_values(["tasa_retraso", "retraso_promedio_min"], ascending=False)
        .head(n)
        .round(2)
    )


def fuel_by_vehicle(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    return (
        df.groupby("vehiculo_id", as_index=False)
        .agg(litros=("litros_combustible", "sum"), costo=("costo_combustible", "sum"), rendimiento_promedio=("rendimiento_km_l", "mean"))
        .sort_values("litros", ascending=False)
        .round(2)
    )


def delay_causes(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    return (
        df[df["causa_retraso"] != "Sin retraso"]
        .groupby("causa_retraso", as_index=False)
        .agg(casos=("entrega_id", "count"), retraso_promedio_min=("retraso_min", "mean"))
        .sort_values("casos", ascending=False)
        .round(2)
    )


def maintenance_due(mantenimiento: pd.DataFrame, vehiculos: pd.DataFrame) -> pd.DataFrame:
    if mantenimiento.empty:
        return pd.DataFrame()
    df = mantenimiento.copy()
    if "proximo_mantenimiento" in df.columns:
        df["proximo_mantenimiento"] = pd.to_datetime(df["proximo_mantenimiento"])
    df = df.sort_values("proximo_mantenimiento")
    if not vehiculos.empty:
        cols = ["vehiculo_id", "placas", "tipo", "kilometraje", "estado"]
        df = df.merge(vehiculos[cols], on="vehiculo_id", how="left", suffixes=("", "_vehiculo"))
    return df[df["requiere_atencion"]].head(20)


def deliveries_by_hour(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    return (
        df.groupby("hora_salida", as_index=False)
        .agg(envios=("entrega_id", "count"), tasa_retraso=("llego_tarde", "mean"))
        .assign(tasa_retraso=lambda x: (x["tasa_retraso"] * 100).round(2))
        .sort_values("hora_salida")
    )


def deliveries_by_month(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame()
    return (
        df.groupby("mes", as_index=False)
        .agg(envios=("entrega_id", "count"), retrasos=("llego_tarde", "sum"), costo_combustible=("costo_combustible", "sum"))
        .sort_values("mes")
        .round(2)
    )


def _one_hot_encoder() -> OneHotEncoder:
    try:
        return OneHotEncoder(handle_unknown="ignore", sparse_output=False)
    except TypeError:  # pragma: no cover - compatibilidad sklearn anterior
        return OneHotEncoder(handle_unknown="ignore", sparse=False)


def linear_regression_fuel(df: pd.DataFrame) -> ModelResult:
    """Regresión lineal: distancia -> litros de combustible."""
    cols = ["distancia_km", "litros_combustible"]
    data = df[cols].dropna()
    if len(data) < 20:
        return ModelResult("Regresión lineal", {}, data, {"error": "Se necesitan al menos 20 registros."})

    x = data[["distancia_km"]]
    y = data["litros_combustible"]
    x_train, x_test, y_train, y_test = train_test_split(x, y, test_size=0.25, random_state=42)
    model = LinearRegression()
    model.fit(x_train, y_train)
    pred = model.predict(x_test)

    result_df = x_test.copy()
    result_df["real_litros"] = y_test.values
    result_df["pred_litros"] = pred
    result_df = result_df.sort_values("distancia_km")

    metrics = {
        "MAE": float(mean_absolute_error(y_test, pred)),
        "MSE": float(mean_squared_error(y_test, pred)),
        "RMSE": float(sqrt(mean_squared_error(y_test, pred))),
        "R2": float(r2_score(y_test, pred)),
    }
    extra = {"intercepto": float(model.intercept_), "pendiente_distancia": float(model.coef_[0])}
    return ModelResult("Regresión lineal: consumo de combustible", metrics, result_df.round(3), extra)


def multiple_regression_delay(df: pd.DataFrame) -> ModelResult:
    """Regresión múltiple: estima minutos de retraso."""
    features = [
        "distancia_km",
        "carga_kg",
        "hora_salida",
        "tiempo_estimado_horas",
        "capacidad_kg",
        "kilometraje",
        "consumo_base_litros_100km",
        "experiencia_anios",
        "costo_peaje",
        "antiguedad_vehiculo",
    ]
    target = "retraso_min"
    available = [col for col in features if col in df.columns]
    data = df[available + [target]].dropna()
    if len(data) < 30:
        return ModelResult("Regresión múltiple", {}, data, {"error": "Se necesitan al menos 30 registros."})

    x = data[available]
    y = data[target]
    x_train, x_test, y_train, y_test = train_test_split(x, y, test_size=0.25, random_state=42)
    model = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("regressor", LinearRegression()),
        ]
    )
    model.fit(x_train, y_train)
    pred = model.predict(x_test)

    coefficients = model.named_steps["regressor"].coef_
    coef_df = pd.DataFrame({"variable": available, "coeficiente": coefficients}).sort_values("coeficiente", key=abs, ascending=False)

    metrics = {
        "MAE": float(mean_absolute_error(y_test, pred)),
        "MSE": float(mean_squared_error(y_test, pred)),
        "RMSE": float(sqrt(mean_squared_error(y_test, pred))),
        "R2": float(r2_score(y_test, pred)),
    }
    output = pd.DataFrame({"real_retraso_min": y_test.values, "pred_retraso_min": pred}).round(2)
    return ModelResult("Regresión múltiple: predicción de retraso", metrics, output, {"coeficientes": coef_df.round(4)})


def classification_late_delivery(df: pd.DataFrame) -> ModelResult:
    """Clasificación: predice si una entrega llegará tarde."""
    numeric_features = [
        "distancia_km",
        "carga_kg",
        "hora_salida",
        "tiempo_estimado_horas",
        "capacidad_kg",
        "kilometraje",
        "consumo_base_litros_100km",
        "experiencia_anios",
        "costo_peaje",
        "antiguedad_vehiculo",
    ]
    categorical_features = ["clima", "trafico", "tipo_ruta_catalogo", "tipo_vehiculo", "dia_semana"]
    target = "llego_tarde"

    available_numeric = [col for col in numeric_features if col in df.columns]
    available_categorical = [col for col in categorical_features if col in df.columns]
    needed = available_numeric + available_categorical + [target]
    data = df[needed].dropna(subset=[target]).copy()

    if len(data) < 40 or data[target].nunique() < 2:
        return ModelResult("Clasificación", {}, data, {"error": "Se necesitan al menos 40 registros y dos clases."})

    x = data[available_numeric + available_categorical]
    y = data[target].astype(int)

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())]), available_numeric),
            ("cat", Pipeline([("imputer", SimpleImputer(strategy="most_frequent")), ("encoder", _one_hot_encoder())]), available_categorical),
        ]
    )
    model = Pipeline(
        steps=[
            ("preprocessor", preprocessor),
            ("classifier", RandomForestClassifier(n_estimators=180, max_depth=8, random_state=42, class_weight="balanced")),
        ]
    )

    stratify = y if y.nunique() == 2 else None
    x_train, x_test, y_train, y_test = train_test_split(x, y, test_size=0.25, random_state=42, stratify=stratify)
    model.fit(x_train, y_train)
    pred = model.predict(x_test)

    metrics = {
        "Accuracy": float(accuracy_score(y_test, pred)),
        "Precision": float(precision_score(y_test, pred, zero_division=0)),
        "Recall": float(recall_score(y_test, pred, zero_division=0)),
        "F1": float(f1_score(y_test, pred, zero_division=0)),
    }
    matrix = confusion_matrix(y_test, pred, labels=[0, 1])
    output = pd.DataFrame({"real_llego_tarde": y_test.values, "pred_llego_tarde": pred})
    return ModelResult("Clasificación: entrega tarde", metrics, output, {"matriz_confusion": matrix})


def route_clusters(df: pd.DataFrame) -> ModelResult:
    """KMeans + PCA para identificar grupos de rutas similares."""
    if df.empty:
        return ModelResult("KMeans y PCA", {}, pd.DataFrame(), {"error": "No hay datos."})

    group = (
        df.groupby("ruta_id", as_index=False)
        .agg(
            distancia_km=("distancia_km", "mean"),
            tiempo_estimado_horas=("tiempo_estimado_horas", "mean"),
            envios=("entrega_id", "count"),
            retraso_promedio_min=("retraso_min", "mean"),
            tasa_retraso=("llego_tarde", "mean"),
            carga_promedio_kg=("carga_kg", "mean"),
            litros_promedio=("litros_combustible", "mean"),
            costo_promedio=("costo_combustible", "mean"),
        )
        .dropna()
    )
    if len(group) < 4:
        return ModelResult("KMeans y PCA", {}, group, {"error": "Se necesitan al menos 4 rutas."})

    feature_cols = [
        "distancia_km",
        "tiempo_estimado_horas",
        "envios",
        "retraso_promedio_min",
        "tasa_retraso",
        "carga_promedio_kg",
        "litros_promedio",
        "costo_promedio",
    ]
    x = group[feature_cols]
    scaler = StandardScaler()
    x_scaled = scaler.fit_transform(x)

    max_k = min(7, len(group) - 1)
    scores = []
    best_k = 2
    best_silhouette = -1.0
    for k in range(2, max_k + 1):
        model = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = model.fit_predict(x_scaled)
        inertia = float(model.inertia_)
        silhouette = float(silhouette_score(x_scaled, labels)) if len(set(labels)) > 1 else -1
        scores.append({"k": k, "inercia": inertia, "indice_silueta": silhouette})
        if silhouette > best_silhouette:
            best_silhouette = silhouette
            best_k = k

    final_model = KMeans(n_clusters=best_k, random_state=42, n_init=10)
    group["cluster"] = final_model.fit_predict(x_scaled).astype(str)

    pca = PCA(n_components=2, random_state=42)
    pca_points = pca.fit_transform(x_scaled)
    group["PCA_1"] = pca_points[:, 0]
    group["PCA_2"] = pca_points[:, 1]

    metrics = {
        "clusters": float(best_k),
        "inercia": float(final_model.inertia_),
        "indice_silueta": float(best_silhouette),
        "varianza_pca_1": float(pca.explained_variance_ratio_[0]),
        "varianza_pca_2": float(pca.explained_variance_ratio_[1]),
    }
    return ModelResult("KMeans + PCA: rutas similares", metrics, group.round(3), {"scores": pd.DataFrame(scores).round(4)})
