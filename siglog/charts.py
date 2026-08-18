"""Gráficas generadas con Python para mostrarse dentro de HTML."""

from __future__ import annotations

import base64
import os
import tempfile
from io import BytesIO
from pathlib import Path
from typing import Any

os.environ.setdefault("MPLCONFIGDIR", str(Path(tempfile.gettempdir()) / "siglog_matplotlib"))

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

from siglog.text_utils import accent_text


sns.set_theme(style="whitegrid", palette="deep")
plt.rcParams["font.family"] = "DejaVu Sans"
plt.rcParams["axes.unicode_minus"] = False

def fig_to_base64(fig) -> str:
    buffer = BytesIO()
    fig.tight_layout()
    fig.savefig(buffer, format="png", dpi=140, bbox_inches="tight")
    plt.close(fig)
    buffer.seek(0)
    return base64.b64encode(buffer.read()).decode("utf-8")


def empty_chart(title: str) -> str:
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.text(0.5, 0.5, "Sin datos", ha="center", va="center", fontsize=13)
    ax.set_title(title)
    ax.axis("off")
    return fig_to_base64(fig)


def chart_routes(df: pd.DataFrame) -> str:
    title = "Rutas más utilizadas"
    if df is None or df.empty:
        return empty_chart(title)
    fig, ax = plt.subplots(figsize=(9, 5))
    data = df.sort_values("envios", ascending=True).copy()
    data["ruta"] = data["ruta"].map(accent_text)
    ax.barh(data["ruta"], data["envios"], color="#1f77b4")
    ax.set_title(title)
    ax.set_xlabel("Número de envíos")
    ax.set_ylabel("Ruta")
    return fig_to_base64(fig)


def chart_deliveries_by_hour(df: pd.DataFrame) -> str:
    title = "Horarios de mayor saturación"
    if df is None or df.empty:
        return empty_chart(title)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(df["hora_salida"], df["envios"], marker="o", color="#2ca02c", linewidth=2)
    ax.set_title(title)
    ax.set_xlabel("Hora de salida")
    ax.set_ylabel("Número de entregas")
    ax.set_xticks(df["hora_salida"].tolist())
    return fig_to_base64(fig)


def chart_vehicle_costs(df: pd.DataFrame) -> str:
    title = "Vehículos con mayores costos"
    if df is None or df.empty:
        return empty_chart(title)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.bar(df["vehiculo_id"], df["costo_total"], color="#ff7f0e")
    ax.set_title(title)
    ax.set_xlabel("Vehículo")
    ax.set_ylabel("Costo total")
    ax.tick_params(axis="x", rotation=45)
    return fig_to_base64(fig)


def chart_delay_causes(df: pd.DataFrame) -> str:
    title = "Causas principales de retraso"
    if df is None or df.empty:
        return empty_chart(title)
    fig, ax = plt.subplots(figsize=(7, 5))
    labels = df["causa_retraso"].map(accent_text)
    ax.pie(df["casos"], labels=labels, autopct="%1.1f%%", startangle=90)
    ax.set_title(title)
    return fig_to_base64(fig)


def chart_deliveries_by_month(df: pd.DataFrame) -> str:
    title = "Demanda de servicios por mes"
    if df is None or df.empty:
        return empty_chart(title)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.plot(df["mes"], df["envios"], marker="o", color="#9467bd", linewidth=2)
    ax.set_title(title)
    ax.set_xlabel("Mes")
    ax.set_ylabel("Número de entregas")
    ax.tick_params(axis="x", rotation=35)
    return fig_to_base64(fig)


def chart_delayed_routes(df: pd.DataFrame) -> str:
    title = "Rutas con mayor porcentaje de retraso"
    if df is None or df.empty:
        return empty_chart(title)
    fig, ax = plt.subplots(figsize=(9, 5))
    data = df.sort_values("tasa_retraso", ascending=True).copy()
    data["ruta"] = data["ruta"].map(accent_text)
    ax.barh(data["ruta"], data["tasa_retraso"], color="#d62728")
    ax.set_title(title)
    ax.set_xlabel("Tasa de retraso (%)")
    ax.set_ylabel("Ruta")
    return fig_to_base64(fig)


def chart_linear_regression(df: pd.DataFrame) -> str:
    title = "Regresión lineal: distancia vs litros"
    if df is None or df.empty:
        return empty_chart(title)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.scatter(df["distancia_km"], df["real_litros"], alpha=0.7, label="Real", color="#1f77b4")
    ax.plot(df["distancia_km"], df["pred_litros"], label="Predicción", color="#d62728", linewidth=2)
    ax.set_title(title)
    ax.set_xlabel("Distancia km")
    ax.set_ylabel("Litros")
    ax.legend()
    return fig_to_base64(fig)


def chart_confusion_matrix(matrix: Any) -> str | None:
    title = "Matriz de confusión"
    if matrix is None:
        return None
    fig, ax = plt.subplots(figsize=(5, 4))
    sns.heatmap(
        matrix,
        annot=True,
        fmt="d",
        cmap="Blues",
        xticklabels=["Pred a tiempo", "Pred tarde"],
        yticklabels=["Real a tiempo", "Real tarde"],
        ax=ax,
    )
    ax.set_title(title)
    return fig_to_base64(fig)


def chart_elbow(df: pd.DataFrame) -> str | None:
    title = "Método del codo"
    if df is None or df.empty:
        return None
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(df["k"], df["inercia"], marker="o", color="#1f77b4")
    ax.set_title(title)
    ax.set_xlabel("Número de clusters")
    ax.set_ylabel("Inercia")
    return fig_to_base64(fig)


def chart_silhouette(df: pd.DataFrame) -> str | None:
    title = "Índice de silueta"
    if df is None or df.empty:
        return None
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(df["k"], df["indice_silueta"], marker="o", color="#2ca02c")
    ax.set_title(title)
    ax.set_xlabel("Número de clusters")
    ax.set_ylabel("Índice de silueta")
    return fig_to_base64(fig)


def chart_pca_clusters(df: pd.DataFrame) -> str:
    title = "PCA de rutas agrupadas con KMeans"
    if df is None or df.empty:
        return empty_chart(title)
    fig, ax = plt.subplots(figsize=(8, 5))
    sns.scatterplot(data=df, x="PCA_1", y="PCA_2", hue="cluster", size="envios", sizes=(60, 260), ax=ax)
    ax.set_title(title)
    ax.set_xlabel("Componente principal 1")
    ax.set_ylabel("Componente principal 2")
    return fig_to_base64(fig)
