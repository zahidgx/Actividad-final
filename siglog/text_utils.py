"""Utilidades de texto para mostrar etiquetas en español correctamente."""

from __future__ import annotations


SPANISH_REPLACEMENTS = {
    "Ciudad de Mexico": "Ciudad de México",
    "Queretaro": "Querétaro",
    "Merida": "Mérida",
    "Leon": "León",
    "San Luis Potosi": "San Luis Potosí",
    "Trafico": "Tráfico",
    "Documentacion": "Documentación",
    "Falla mecanica": "Falla mecánica",
    "Carga tardia": "Carga tardía",
    "Calor extremo": "Calor extremo",
    "Sin retraso": "Sin retraso",
}


def accent_text(value: object) -> str:
    """Corrige acentos frecuentes en etiquetas que vienen desde MongoDB."""
    text = str(value)
    for old, new in SPANISH_REPLACEMENTS.items():
        text = text.replace(old, new)
    return text
