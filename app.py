"""Página principal de DollarSend."""

import streamlit as st

from dollarsend.db import inicializar_bd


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

st.subheader("Módulos disponibles")
st.page_link("pages/1_Agencias.py", label="Agencias y geolocalización", icon="🏢")
