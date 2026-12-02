"""Cliente Nominatim: geocodificación con caché y limitador de frecuencia."""

import math
import re
import threading
import time
from typing import Optional

import requests
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

from dollarsend.db import conectar, registrar_llamada_api


BUSQUEDA_URL = "https://nominatim.openstreetmap.org/search"
REVERSA_URL = "https://nominatim.openstreetmap.org/reverse"
CENSUS_URL = "https://geocoding.geo.census.gov/geocoder/locations/onelineaddress"
_ULTIMA_CONSULTA = 0.0
_LOCK_NOMINATIM = threading.Lock()


def _obtener_user_agent() -> str:
    """Lee el User-Agent propio de secrets o usa un identificador académico."""
    try:
        configurado = st.secrets.get("NOMINATIM_USER_AGENT")
    except StreamlitSecretNotFoundError:
        configurado = None
    return str(configurado) if configurado else (
        "DollarSend-Academico/1.0 (proyecto universitario)"
    )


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


def _normalizar_direccion(direccion: str) -> str:
    """Normaliza formatos copiados de Google Maps sin cambiar su significado."""
    direccion = re.sub(r"\s+", " ", direccion.strip())

    # Un enlace compartido de Google Maps puede contener la dirección en
    # el parámetro "q". Extraerla permite pegar el enlace completo.
    coincidencia_q = re.search(
        r"[?&]q=([^&]+)",
        direccion,
        flags=re.I,
    )
    if coincidencia_q:
        direccion = requests.utils.unquote(coincidencia_q.group(1))
        direccion = re.sub(r"\+", " ", direccion)

    coincidencia_search = re.search(
        r"google\.[^/]+/maps/search/([^/?]+)",
        direccion,
        flags=re.I,
    )
    if coincidencia_search:
        direccion = requests.utils.unquote(coincidencia_search.group(1))
        direccion = re.sub(r"\+", " ", direccion)
        direccion = direccion.replace("/@", "")

    direccion = re.sub(r"\bU\.?\s*S\.?\s*A\.?\b", "United States", direccion, flags=re.I)
    direccion = re.sub(r"\bEE\.?\s*UU\.?\b", "United States", direccion, flags=re.I)

    # Quita sufijo redundante para que los dos proveedores reciban la misma
    # dirección postal. Esto mejora coincidencias con números y códigos ZIP.
    for sufijo in (
        ", Estados Unidos",
        ", United States",
        ", USA",
    ):
        if direccion.lower().endswith(sufijo.lower()):
            direccion = direccion[: -len(sufijo)].strip()
    return direccion


def _buscar_census(direccion: str) -> Optional[dict]:
    """Consulta el geocodificador público del US Census."""
    try:
        respaldo = requests.get(
            CENSUS_URL,
            params={
                "address": direccion,
                "benchmark": "Public_AR_Current",
                "format": "json",
            },
            timeout=10,
        )
        respaldo.raise_for_status()
        coincidencias = respaldo.json().get("result", {}).get(
            "addressMatches",
            [],
        )
        if coincidencias:
            coincidencia = coincidencias[0]
            coordenadas = coincidencia["coordinates"]
            resultado = {
                "latitud": float(coordenadas["y"]),
                "longitud": float(coordenadas["x"]),
                "nombre_mostrado": coincidencia.get(
                    "matchedAddress",
                    direccion,
                ),
            }
            _registrar_log(
                "Census Geocoder",
                "correcto",
                f"Coincidencia exacta: {resultado['nombre_mostrado']}",
            )
            return resultado
    except (requests.RequestException, KeyError, TypeError, ValueError) as error:
        _registrar_log(
            "Census Geocoder",
            "error",
            f"{type(error).__name__}: {str(error)[:300]}",
        )
    return None


@st.cache_data(ttl=24 * 60 * 60, show_spinner=False)
def geocodificar(direccion: str) -> Optional[dict]:
    """Convierte una dirección en latitud y longitud usando Nominatim."""
    direccion = _normalizar_direccion(direccion)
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
            if any(caracter.isdigit() for caracter in direccion):
                respaldo = _buscar_census(direccion)
                if respaldo:
                    return respaldo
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

        # En EE. UU., si Nominatim solo resuelve la calle y omite el número,
        # se usa el servicio gratuito del Censo para obtener la dirección exacta.
        numero_dirección = any(
            caracter.isdigit()
            for caracter in direccion
        )
        if numero_dirección:
            respaldo = _buscar_census(direccion)
            if respaldo:
                valor = respaldo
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
