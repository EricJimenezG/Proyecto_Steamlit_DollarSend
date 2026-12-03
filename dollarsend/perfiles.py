"""Perfiles académicos y navegación basada en permisos de demostración."""

import streamlit as st


PERFILES = (
    "Administrador",
    "Ejecutivo de captación",
    "Encargado de agencia",
    "Analista",
)

PERMISOS = {
    "Administrador": {
        "agencias",
        "envios_operar",
        "envios_reportes",
        "predicciones",
    },
    "Ejecutivo de captación": {"agencias"},
    "Encargado de agencia": {"envios_operar", "envios_reportes"},
    "Analista": {"envios_reportes", "predicciones"},
}


def _guardar_perfil_seleccionado() -> None:
    st.session_state["perfil_activo"] = st.session_state["selector_perfil"]


def puede_acceder(perfil: str, recurso: str) -> bool:
    """Indica si el perfil de demostración tiene acceso a un recurso."""
    return recurso in PERMISOS.get(perfil, set())


def renderizar_barra_lateral() -> str:
    """Muestra el perfil y solo los módulos permitidos para la sesión."""
    if "perfil_activo" not in st.session_state:
        st.session_state["perfil_activo"] = PERFILES[0]
    if "selector_perfil" not in st.session_state:
        st.session_state["selector_perfil"] = st.session_state["perfil_activo"]

    with st.sidebar:
        st.header("DollarSend")
        st.selectbox(
            "Rol de demostración",
            PERFILES,
            key="selector_perfil",
            on_change=_guardar_perfil_seleccionado,
        )
        perfil = st.session_state["perfil_activo"]
        st.success(f"Perfil seleccionado: {perfil}")
        st.caption("Perfiles de demostración; no verifican identidad.")
        st.divider()
        st.page_link("app.py", label="Inicio", icon="🏠")

        if puede_acceder(perfil, "agencias"):
            st.page_link(
                "pages/1_Agencias.py",
                label="Agencias",
                icon="🏢",
            )
        if puede_acceder(perfil, "envios_operar"):
            st.page_link(
                "pages/2_Envios.py",
                label="Envíos",
                icon="💸",
            )
        elif puede_acceder(perfil, "envios_reportes"):
            st.page_link(
                "pages/2_Envios.py",
                label="Reportes de envíos",
                icon="📊",
            )
        if puede_acceder(perfil, "predicciones"):
            st.page_link(
                "pages/3_Predicciones.py",
                label="Predicciones",
                icon="📈",
            )

    return perfil


def exigir_acceso(perfil: str, *recursos: str) -> None:
    """Detiene una página si el perfil no tiene alguno de sus permisos."""
    if any(puede_acceder(perfil, recurso) for recurso in recursos):
        return

    st.error(f"El perfil «{perfil}» no tiene acceso a este módulo.")
    st.page_link("app.py", label="Volver al inicio", icon="🏠")
    st.stop()
