"""Página principal de DollarSend."""

import streamlit as st

from dollarsend.db import conectar, inicializar_bd
from dollarsend.perfiles import puede_acceder, renderizar_barra_lateral
from dollarsend.services.divisas import ATRIBUCION, obtener_tasas_usd
from dollarsend.services.feriados import CODIGOS_PAISES as PAISES_FERIADOS
from dollarsend.services.remesas_bm import obtener_panel_mercado


st.set_page_config(
    page_title="DollarSend | Inicio",
    page_icon="💸",
    layout="wide",
)

inicializar_bd()
perfil = renderizar_barra_lateral()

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
modulos = []
if puede_acceder(perfil, "agencias"):
    modulos.append(
        (
            "🏢 Agencias",
            "Registra y administra sucursales, consulta su ubicación y "
            "encuentra la más cercana.",
            "pages/1_Agencias.py",
            "Administrar agencias",
        )
    )
if puede_acceder(perfil, "envios_operar"):
    modulos.append(
        (
            "💸 Envíos",
            "Cotiza y registra remesas, revisa su estado y consulta las "
            "estadísticas de operación.",
            "pages/2_Envios.py",
            "Gestionar envíos",
        )
    )
elif puede_acceder(perfil, "envios_reportes"):
    modulos.append(
        (
            "📊 Reportes de envíos",
            "Consulta las estadísticas y el historial de remesas en modo "
            "de solo lectura.",
            "pages/2_Envios.py",
            "Consultar reportes",
        )
    )
if puede_acceder(perfil, "predicciones"):
    modulos.append(
        (
            "📈 Predicciones",
            "Evalúa el potencial de una nueva ubicación con el modelo "
            "académico y revisa sus métricas.",
            "pages/3_Predicciones.py",
            "Abrir predicciones",
        )
    )

for columna, (titulo, descripcion, pagina, etiqueta) in zip(
    st.columns(len(modulos), gap="large"),
    modulos,
):
    with columna:
        with st.container(border=True):
            st.markdown(f"### {titulo}")
            st.write(descripcion)
            st.page_link(
                pagina,
                label=etiqueta,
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
