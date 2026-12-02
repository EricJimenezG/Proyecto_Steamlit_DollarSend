"""Cliente Nominatim: geocodificación con caché y limitador de frecuencia."""

import math
import threading
import time
from typing import Optional

import requests
import streamlit as st

from dollarsend.db import conectar, registrar_llamada_api


BUSQUEDA_URL = "https://nominatim.openstreetmap.org/search"
REVERSA_URL = "https://nominatim.openstreetmap.org/reverse"
_ULTIMA_CONSULTA = 0.0
_LOCK_NOMINATIM = threading.Lock()


def _obtener_user_agent() -> str:
    """Lee el User-Agent propio de secrets o usa un identificador académico."""
    try:
        configurado = st.secrets.get("NOMINATIM_USER_AGENT")
        if configurado:
            return str(configurado)
    except Exception:
        pass
    return "DollarSend-Academico/1.0 (proyecto universitario)"


def _esperar_turno_nominatim() -> None:
    """Impide realizar más de una consulta por segundo con Nominatim."""
    global _ULTIMA_CONSULTA
    with _LOCK_NOMINATIM:
        espera = 1.0 - (time.monotonic() - _ULTIMA_CONSULTA)
        if espera > 0:
            time.sleep(espera)
        _ULTIMA_CONSULTA = time.monotonic()


def _registrar_log(api: str, estado: str, detalle: str) -> None:
    conexion = conectar()
    try:
        registrar_llamada_api(conexion, api, estado, detalle)
        conexion.commit()
    finally:
        conexion.close()


@st.cache_data(ttl=24 * 60 * 60, show_spinner=False)
def geocodificar(direccion: str) -> Optional[dict]:
    """Convierte una dirección en latitud y longitud usando Nominatim."""
    direccion = direccion.strip()
    if not direccion:
        return None

    try:
        _esperar_turno_nominatim()
        respuesta = requests.get(
            BUSQUEDA_URL,
            params={"q": direccion, "format": "jsonv2", "limit": 1},
            headers={"User-Agent": _obtener_user_agent()},
            timeout=10,
        )
        respuesta.raise_for_status()
        resultados = respuesta.json()
        if not isinstance(resultados, list) or not resultados:
            _registrar_log(
                "Nominatim búsqueda",
                "error",
                "Sin resultados para la dirección indicada.",
            )
            return None

        mejor = resultados[0]
        valor = {
            "latitud": float(mejor["lat"]),
            "longitud": float(mejor["lon"]),
            "nombre_mostrado": mejor.get("display_name", direccion),
        }
        _registrar_log(
            "Nominatim búsqueda",
            "correcto",
            f"Dirección resuelta: {valor['nombre_mostrado']}",
        )
        return valor
    except (requests.RequestException, KeyError, TypeError, ValueError) as error:
        _registrar_log(
            "Nominatim búsqueda",
            "error",
            f"{type(error).__name__}: {str(error)[:300]}",
        )
        return None


@st.cache_data(ttl=24 * 60 * 60, show_spinner=False)
def geocodificacion_inversa(latitud: float, longitud: float) -> Optional[str]:
    """Convierte coordenadas en una dirección aproximada mediante Nominatim."""
    try:
        _esperar_turno_nominatim()
        respuesta = requests.get(
            REVERSA_URL,
            params={
                "lat": latitud,
                "lon": longitud,
                "format": "jsonv2",
            },
            headers={"User-Agent": _obtener_user_agent()},
            timeout=10,
        )
        respuesta.raise_for_status()
        datos = respuesta.json()
        direccion = datos.get("display_name")
        _registrar_log(
            "Nominatim reversa",
            "correcto",
            direccion or "Coordenadas resueltas",
        )
        return direccion
    except (requests.RequestException, KeyError, TypeError, ValueError) as error:
        _registrar_log(
            "Nominatim reversa",
            "error",
            f"{type(error).__name__}: {str(error)[:300]}",
        )
        return None


def distancia_haversine_km(
    latitud1: float,
    longitud1: float,
    latitud2: float,
    longitud2: float,
) -> float:
    """Calcula distancia aproximada en línea recta sobre la esfera terrestre."""
    radio_tierra = 6371.0
    diferencia_latitud = math.radians(latitud2 - latitud1)
    diferencia_longitud = math.radians(longitud2 - longitud1)
    a = (
        math.sin(diferencia_latitud / 2) ** 2
        + math.cos(math.radians(latitud1))
        * math.cos(math.radians(latitud2))
        * math.sin(diferencia_longitud / 2) ** 2
    )
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return radio_tierra * c


def agencia_mas_cercana(
    latitud: float,
    longitud: float,
    agencias: list,
) -> Optional[tuple]:
    """Encuentra la agencia con menor distancia a coordenadas dadas."""
    candidatas = [
        fila
        for fila in agencias
        if fila["latitud"] is not None and fila["longitud"] is not None
    ]
    if not candidatas:
        return None

    resultados = [
        (
            distancia_haversine_km(
                latitud,
                longitud,
                float(fila["latitud"]),
                float(fila["longitud"]),
            ),
            fila,
        )
        for fila in candidatas
    ]
    return min(resultados, key=lambda elemento: elemento[0])
