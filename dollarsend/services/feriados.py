"""Cálculo de fechas estimadas considerando festivos públicos."""

from datetime import date, timedelta

import requests
import streamlit as st

from dollarsend.db import conectar, registrar_llamada_api


# En la fecha de implementación, el Nager Community v4 publica OpenAPI
# pero sus rutas públicas prueban con 404. Se usa la v3 vigente y registrada
# por su compatibilidad; está prevista su transición antes de enero de 2027.
URL_V3 = "https://date.nager.at/api/v3/PublicHolidays/{anio}/{codigo}"

CODIGOS_PAISES = {
    "Mexico": "MX",
    "Guatemala": "GT",
    "El Salvador": "SV",
    "Honduras": "HN",
    "Colombia": "CO",
    "Republica Dominicana": "DO",
}


def _registrar(api: str, estado: str, detalle: str) -> None:
    conexion = conectar()
    try:
        registrar_llamada_api(conexion, api, estado, detalle[:1000])
        conexion.commit()
    finally:
        conexion.close()


@st.cache_data(ttl=24 * 60 * 60, show_spinner=False)
def obtener_festivos(pais: str, anio: int) -> list[date]:
    """Consulta festivos; ante fallo devuelve lista vacía para no detener la app."""
    codigo = CODIGOS_PAISES.get(pais)
    if not codigo:
        return []

    try:
        respuesta = requests.get(
            URL_V3.format(anio=anio, codigo=codigo),
            timeout=10,
        )
        respuesta.raise_for_status()
        datos = respuesta.json()
        if not isinstance(datos, list):
            raise ValueError("Formato inesperado de Nager.Date.")

        festivos = [
            date.fromisoformat(fila["date"])
            for fila in datos
            if isinstance(fila, dict) and fila.get("date")
        ]
        _registrar(
            "Nager.Date v3",
            "correcto",
            f"{pais}/{anio}: {len(festivos)} festivos",
        )
        return festivos
    except (
        requests.RequestException,
        ValueError,
        KeyError,
        TypeError,
    ) as error:
        _registrar(
            "Nager.Date v3",
            "error",
            f"{type(error).__name__}: {str(error)[:300]}",
        )
        return []


def calcular_fecha_entrega(
    fecha_envio: date,
    dias_habiles: int,
    pais: str,
) -> tuple[date, list[str]]:
    """Avanza únicamente por lunes a viernes y omite festivos del país."""
    if dias_habiles < 1:
        raise ValueError("Debe existir al menos un día hábil.")

    festivos = {
        fecha
        for fecha in obtener_festivos(pais, fecha_envio.year)
    }
    avisos = []
    actual = fecha_envio
    contados = 0

    while contados < dias_habiles:
        actual += timedelta(days=1)
        if actual.weekday() >= 5:
            continue
        if actual in festivos:
            avisos.append(actual.isoformat())
            continue
        contados += 1

    return actual, avisos
