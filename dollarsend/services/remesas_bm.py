"""Datos del Banco Mundial sobre remesas personales recibidas."""

import requests
import streamlit as st

from dollarsend.db import conectar, registrar_llamada_api


INDICADOR = "BX.TRF.PWKR.CD.DT"
URL_INDICADOR = (
    "https://api.worldbank.org/v2/country/{codigo}/indicator/"
    f"{INDICADOR}?format=json&per_page=20"
)

CODIGOS_PAISES = {
    "Mexico": "MX",
    "Guatemala": "GT",
    "El Salvador": "SV",
    "Honduras": "HN",
    "Colombia": "CO",
    "Republica Dominicana": "DO",
}

RESPALDO_USD = {
    "Mexico": 66895_000_000,
    "Guatemala": 21000_000_000,
    "El Salvador": 7900_000_000,
    "Honduras": 8700_000_000,
    "Colombia": 11800_000_000,
    "Republica Dominicana": 11000_000_000,
}


def _registrar(api: str, estado: str, detalle: str) -> None:
    conexion = conectar()
    try:
        registrar_llamada_api(conexion, api, estado, detalle[:1000])
        conexion.commit()
    finally:
        conexion.close()


@st.cache_data(ttl=24 * 60 * 60, show_spinner=False)
def obtener_remesa_pais(pais: str) -> dict:
    """Consulta el último dato anual disponible para un país."""
    codigo = CODIGOS_PAISES.get(pais)
    if not codigo:
        return {
            "pais": pais,
            "anio": None,
            "valor": None,
            "origen": "pais_no_soportado",
        }

    try:
        respuesta = requests.get(
            URL_INDICADOR.format(codigo=codigo),
            timeout=15,
        )
        respuesta.raise_for_status()
        datos = respuesta.json()
        if not isinstance(datos, list) or len(datos) < 2:
            raise ValueError("Formato inesperado del Banco Mundial.")

        for fila in datos[1]:
            if fila.get("value") is not None:
                resultado = {
                    "pais": pais,
                    "anio": int(fila["date"]),
                    "valor": float(fila["value"]),
                    "origen": "Banco Mundial",
                }
                _registrar(
                    "Banco Mundial",
                    "correcto",
                    f"{pais}: dato anual {resultado['anio']}",
                )
                return resultado

        raise ValueError("No hay datos numéricos disponibles.")
    except (requests.RequestException, ValueError, KeyError, TypeError) as error:
        valor = RESPALDO_USD.get(pais)
        _registrar(
            "Banco Mundial",
            "error",
            f"{type(error).__name__}: {str(error)[:300]}; se usa respaldo.",
        )
        return {
            "pais": pais,
            "anio": None,
            "valor": valor,
            "origen": "respaldo_academico",
        }


@st.cache_data(ttl=24 * 60 * 60, show_spinner=False)
def obtener_panel_mercado() -> list[dict]:
    """Obtiene los datos de todos los países destino configurados."""
    return [
        obtener_remesa_pais(pais)
        for pais in CODIGOS_PAISES
    ]
