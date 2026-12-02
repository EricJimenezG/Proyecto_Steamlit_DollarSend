"""Página principal de DollarSend."""

import streamlit as st

from dollarsend.db import inicializar_bd
from dollarsend.services.divisas import ATRIBUCION, obtener_tasas_usd
from dollarsend.services.feriados import CODIGOS_PAISES as PAISES_FERIADOS
from dollarsend.services.remesas_bm import obtener_panel_mercado


st.set_page_config(
    page_title="DollarSend",
    page_icon="DS",
    layout="wide",
)

inicializar_bd()

st.title("DollarSend")
st.write(
    "Simulador académico de agencias de envío de dinero desde Estados Unidos "
    "hacia Latinoamérica."
)

rol = st.sidebar.selectbox(
    "Rol de demostración",
    ["Administrador", "Ejecutivo de captación", "Encargado de agencia", "Analista"],
)
st.sidebar.success(f"Perfil seleccionado: {rol}")

st.info(
    "Esta aplicación no realiza transferencias reales, no usa bancos ni verifica "
    "identidades."
)

st.subheader("Estado de las APIs")
columnas_estado = st.columns(4)

tasas = obtener_tasas_usd()
columnas_estado[0].metric(
    "ExchangeRate-API",
    "Disponible" if len(tasas) > 0 else "Respaldo",
)
columnas_estado[0].caption(ATRIBUCION)

mercado = obtener_panel_mercado()
datos_mercado = sum(
    1 for fila in mercado if fila["origen"] == "Banco Mundial"
)
columnas_estado[1].metric(
    "Banco Mundial",
    f"{datos_mercado}/{len(mercado)} países",
)
columnas_estado[1].caption(
    "Indicador BX.TRF.PWKR.CD.DT — CC BY 4.0"
)

columnas_estado[2].metric(
    "Nager.Date",
    f"{len(PAISES_FERIADOS)} países",
)
columnas_estado[2].caption("Versión 3 vigente; documentada deprecación")

st.subheader("Módulos disponibles")
st.page_link("pages/1_Agencias.py", label="Agencias y geolocalización", icon="🏢")
st.page_link("pages/2_Envios.py", label="Envíos y estadísticas", icon="💸")
st.page_link("pages/3_Predicciones.py", label="Predicciones", icon="📈")
