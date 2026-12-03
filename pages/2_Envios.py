"""Cotización, registro y estadísticas de envíos."""

from datetime import date
import sqlite3
import uuid

import pandas as pd
import streamlit as st

from dollarsend.db import (
    actualizar_estado_envio,
    crear_envio,
    estadisticas_envios,
    inicializar_bd,
    listar_agencias,
    listar_envios,
)
from dollarsend.services.divisas import (
    ATRIBUCION,
    MONEDAS_DESTINO,
    cotizar,
    obtener_tasas_usd,
)
from dollarsend.services.feriados import calcular_fecha_entrega
from dollarsend.perfiles import (
    exigir_acceso,
    puede_acceder,
    renderizar_barra_lateral,
)


st.set_page_config(page_title="Envios | DollarSend", layout="wide")
perfil = renderizar_barra_lateral()
exigir_acceso(perfil, "envios_operar", "envios_reportes")
inicializar_bd()

st.title("Envios")
st.caption("Simulador de remesas desde Estados Unidos")


def mostrar_estadisticas() -> None:
    st.subheader("Estadísticas")
    estadisticas = estadisticas_envios()
    general = estadisticas["general"]

    col1, col2, col3 = st.columns(3)
    col1.metric("Envíos activos", general["cantidad"])
    col2.metric("Monto enviado", f"${general['monto']:,.2f} USD")
    col3.metric("Comisiones", f"${general['comisiones']:,.2f} USD")

    if estadisticas["por_agencia"]:
        st.subheader("Por agencia")
        df_agencias = pd.DataFrame(estadisticas["por_agencia"])
        st.bar_chart(
            df_agencias.set_index("agencia")[["monto_usd"]],
            use_container_width=True,
        )
        st.dataframe(
            df_agencias,
            use_container_width=True,
            hide_index=True,
        )

    if estadisticas["por_corredor"]:
        st.subheader("Por corredor")
        df_corredores = pd.DataFrame(estadisticas["por_corredor"])
        st.dataframe(
            df_corredores,
            use_container_width=True,
            hide_index=True,
        )


puede_operar_envios = puede_acceder(perfil, "envios_operar")
if not puede_operar_envios:
    with st.tabs(["Estadísticas"])[0]:
        mostrar_estadisticas()
    st.stop()

tab_cotizar, tab_historial, tab_estadisticas = st.tabs(
    ["Cotizador y registro", "Historial", "Estadísticas"]
)

with tab_cotizar:
    tasas = obtener_tasas_usd()
    agencias = listar_agencias(solo_activas=True)

    if not agencias:
        st.warning("Primero registra al menos una agencia activa.")
    else:
        col_datos, col_resultado = st.columns([1, 1])

        with col_datos:
            st.subheader("Datos del envío")
            opciones_agencia = {
                f"{fila['id_agencia']} - {fila['nombre']}": fila["id_agencia"]
                for fila in agencias
            }
            agencia = st.selectbox(
                "Agencia",
                list(opciones_agencia),
            )
            id_agencia = opciones_agencia[agencia]

            pais = st.selectbox(
                "País destino",
                list(MONEDAS_DESTINO),
            )
            moneda = MONEDAS_DESTINO[pais]
            monto_usd = st.number_input(
                "Monto enviado (USD)",
                min_value=1.0,
                max_value=100000.0,
                value=100.0,
                step=10.0,
            )
            comision = st.number_input(
                "Comisión (USD)",
                min_value=0.0,
                max_value=float(monto_usd),
                value=5.0,
                step=0.5,
            )
            tipo_cambio = float(tasas.get(moneda, 1.0))
            tipo_cambio_editado = st.number_input(
                f"Tipo de cambio USD a {moneda}",
                min_value=0.000001,
                value=tipo_cambio,
                format="%.6f",
            )
            dias_habiles = st.slider(
                "Tiempo estimado en días hábiles",
                min_value=1,
                max_value=15,
                value=3,
            )
            fecha_envio = st.date_input(
                "Fecha de envío",
                value=date.today(),
            )

        with col_resultado:
            st.subheader("Cotización")
            try:
                monto_destino = cotizar(
                    float(monto_usd),
                    float(comision),
                    float(tipo_cambio_editado),
                )
                entrega, festivos_omitidos = calcular_fecha_entrega(
                    fecha_envio,
                    dias_habiles,
                    pais,
                )

                st.metric(
                    f"Monto para recibir ({moneda})",
                    f"{monto_destino:,.2f}",
                )
                st.write(
                    f"Después de una comisión de "
                    f"${float(comision):,.2f} USD."
                )
                st.write(f"Fecha estimada: **{entrega.isoformat()}**")
                if festivos_omitidos:
                    st.info(
                        "Festivos omitidos del cálculo: "
                        + ", ".join(festivos_omitidos)
                    )
                st.caption(ATRIBUCION)

                if st.button("Registrar envío", type="primary"):
                    folio = "DS-" + date.today().strftime("%Y%m%d") + "-" + (
                        uuid.uuid4().hex[:6].upper()
                    )
                    try:
                        id_envio = crear_envio(
                            folio=folio,
                            id_agencia=id_agencia,
                            origen_eeuu="Estados Unidos",
                            pais_destino=pais,
                            moneda_destino=moneda,
                            monto_usd=float(monto_usd),
                            tipo_cambio=float(tipo_cambio_editado),
                            monto_destino=monto_destino,
                            comision=float(comision),
                            fecha_envio=fecha_envio.isoformat(),
                            fecha_entrega_estimada=entrega.isoformat(),
                        )
                        st.success(
                            f"Envío registrado: {folio} "
                            f"(identificador {id_envio})."
                        )
                    except (sqlite3.IntegrityError, ValueError) as error:
                        st.error(f"No se pudo registrar el envío: {error}")
            except ValueError as error:
                st.error(str(error))

with tab_historial:
    st.subheader("Historial de envíos")
    envios = listar_envios()
    if envios:
        df_envios = pd.DataFrame([dict(fila) for fila in envios])
        st.dataframe(
            df_envios,
            use_container_width=True,
            hide_index=True,
        )

        opciones_envio = {
            f"{fila['folio']} - {fila['estatus']}": fila["id_envio"]
            for fila in envios
        }
        seleccion = st.selectbox(
            "Enviar estado a",
            list(opciones_envio),
        )
        nuevo_estado = st.selectbox(
            "Nuevo estado",
            ["pendiente", "entregado", "cancelado"],
        )
        if st.button("Actualizar estado"):
            actualizar_estado_envio(
                opciones_envio[seleccion],
                nuevo_estado,
            )
            st.success("Estado actualizado.")
            st.rerun()
    else:
        st.info("Todavía no existen envíos registrados.")

with tab_estadisticas:
    mostrar_estadisticas()
