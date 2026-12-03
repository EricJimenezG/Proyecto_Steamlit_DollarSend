"""Página principal de DollarSend."""

import streamlit as st

from dollarsend.db import conectar, inicializar_bd
from dollarsend.services.divisas import ATRIBUCION, obtener_tasas_usd
from dollarsend.services.feriados import CODIGOS_PAISES as PAISES_FERIADOS
from dollarsend.services.remesas_bm import obtener_panel_mercado


st.set_page_config(
    page_title="DollarSend | Inicio",
    page_icon="💸",
    layout="wide",
)

inicializar_bd()

with st.sidebar:
    st.header("DollarSend")
    rol = st.selectbox(
        "Rol de demostración",
        [
            "Administrador",
            "Ejecutivo de captación",
            "Encargado de agencia",
            "Analista",
        ],
    )
    st.success(f"Perfil seleccionado: {rol}")
    st.caption("Simulador académico de remesas.")

st.title("DollarSend")
st.markdown("### Tu centro de operaciones de remesas")
st.write(
    "Administra agencias, consulta envíos y explora el potencial de nuevas "
    "ubicaciones desde un solo lugar."
)
st.caption(
    "Entorno académico: no realiza transferencias reales, no usa bancos ni "
    "verifica identidades."
)

conexion = conectar()
try:
    agencias_activas = conexion.execute(
        "SELECT COUNT(*) FROM agencias WHERE activo = 1"
    ).fetchone()[0]
    envios_registrados = conexion.execute(
        "SELECT COUNT(*) FROM envios"
    ).fetchone()[0]
    envios_pendientes = conexion.execute(
        "SELECT COUNT(*) FROM envios WHERE estatus = 'pendiente'"
    ).fetchone()[0]
finally:
    conexion.close()

st.subheader("Resumen")
col_agencias, col_envios, col_pendientes = st.columns(3)
col_agencias.metric("Agencias activas", f"{agencias_activas:,}")
col_envios.metric("Envíos registrados", f"{envios_registrados:,}")
col_pendientes.metric("Envíos pendientes", f"{envios_pendientes:,}")

st.subheader("Menú principal")
col_agencias, col_envios, col_predicciones = st.columns(3, gap="large")

with col_agencias:
    with st.container(border=True):
        st.markdown("### 🏢 Agencias")
        st.write(
            "Registra y administra sucursales, consulta su ubicación y "
            "encuentra la más cercana."
        )
        st.page_link(
            "pages/1_Agencias.py",
            label="Administrar agencias",
            icon="➡️",
            use_container_width=True,
        )

with col_envios:
    with st.container(border=True):
        st.markdown("### 💸 Envíos")
        st.write(
            "Cotiza y registra remesas, revisa su estado y consulta las "
            "estadísticas de operación."
        )
        st.page_link(
            "pages/2_Envios.py",
            label="Gestionar envíos",
            icon="➡️",
            use_container_width=True,
        )

with col_predicciones:
    with st.container(border=True):
        st.markdown("### 📈 Predicciones")
        st.write(
            "Evalúa el potencial de una nueva ubicación con el modelo "
            "académico y revisa sus métricas."
        )
        st.page_link(
            "pages/3_Predicciones.py",
            label="Abrir predicciones",
            icon="➡️",
            use_container_width=True,
        )

st.subheader("Estado de los servicios")
if st.button("Consultar disponibilidad de APIs"):
    with st.spinner("Consultando servicios externos..."):
        tasas = obtener_tasas_usd()
        mercado = obtener_panel_mercado()
        datos_mercado = sum(
            1 for fila in mercado if fila["origen"] == "Banco Mundial"
        )
        st.session_state["estado_servicios"] = {
            "tasas_disponibles": len(tasas) > 0,
            "paises_banco_mundial": datos_mercado,
            "total_paises": len(mercado),
        }

estado_servicios = st.session_state.get("estado_servicios")
if estado_servicios is None:
    st.caption(
        "La consulta es bajo demanda para que el menú principal cargue sin "
        "esperar a los servicios externos."
    )
else:
    columnas_estado = st.columns(3)
    columnas_estado[0].metric(
        "ExchangeRate-API",
        "Disponible" if estado_servicios["tasas_disponibles"] else "Respaldo",
    )
    columnas_estado[0].caption(ATRIBUCION)
    columnas_estado[1].metric(
        "Banco Mundial",
        f"{estado_servicios['paises_banco_mundial']}/"
        f"{estado_servicios['total_paises']} países",
    )
    columnas_estado[1].caption(
        "Indicador BX.TRF.PWKR.CD.DT — CC BY 4.0"
    )
    columnas_estado[2].metric(
        "Nager.Date",
        f"{len(PAISES_FERIADOS)} países",
    )
    columnas_estado[2].caption("Versión 3 vigente; documentada deprecación")
