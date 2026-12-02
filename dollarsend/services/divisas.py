"""Servicio de tipos de cambio para cotizaciones en dólares."""

import requests
import streamlit as st

from dollarsend.db import conectar, registrar_llamada_api


URL_TASAS_USD = "https://open.er-api.com/v6/latest/USD"
ATRIBUCION = "Datos proporcionados por exchangerate-api.com"

MONEDAS_DESTINO = {
    "Mexico": "MXN",
    "Guatemala": "GTQ",
    "El Salvador": "USD",
    "Honduras": "HNL",
    "Colombia": "COP",
    "Republica Dominicana": "DOP",
}

RESPALDO = {
    "MXN": 19.645526,
    "GTQ": 7.653669,
    "USD": 1.0,
    "HNL": 26.915914,
    "COP": 3511.605373,
    "DOP": 60.522289,
}


def _registrar(api: str, estado: str, detalle: str) -> None:
    conexion = conectar()
    try:
        registrar_llamada_api(conexion, api, estado, detalle[:1000])
        conexion.commit()
    finally:
        conexion.close()


@st.cache_data(ttl=6 * 60 * 60, show_spinner=False)
def obtener_tasas_usd() -> dict:
    """Consulta tasas una vez cada seis horas y usa respaldo si falla."""
    try:
        respuesta = requests.get(URL_TASAS_USD, timeout=10)
        respuesta.raise_for_status()
        datos = respuesta.json()
        if datos.get("result") != "success" or not isinstance(
            datos.get("rates"), dict
        ):
            raise ValueError("La respuesta no contiene tasas válidas.")

        tasas = {
            moneda: float(tasa)
            for moneda, tasa in datos["rates"].items()
            if isinstance(tasa, (int, float))
        }
        _registrar(
            "ExchangeRate-API",
            "correcto",
            f"Proveedor: {datos.get('provider', 'exchangerate-api.com')}",
        )
        return tasas
    except (requests.RequestException, ValueError, KeyError, TypeError) as error:
        _registrar(
            "ExchangeRate-API",
            "error",
            f"{type(error).__name__}: {str(error)[:300]}; se usa respaldo.",
        )
        return RESPALDO.copy()


def cotizar(monto_usd: float, comision: float, tipo_cambio: float) -> float:
    """Calcula cuánto recibe el beneficiario después de la comisión."""
    if monto_usd <= 0:
        raise ValueError("El monto debe ser mayor que cero.")
    if comision < 0 or comision > monto_usd:
        raise ValueError("La comisión debe estar entre cero y el monto.")
    if tipo_cambio <= 0:
        raise ValueError("El tipo de cambio debe ser positivo.")
    return round((monto_usd - comision) * tipo_cambio, 2)
