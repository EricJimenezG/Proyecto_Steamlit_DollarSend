"""CRUD de agencias, mapa y búsqueda de la agencia más cercana."""

import sqlite3

import folium
import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from dollarsend.db import (
    actualizar_agencia,
    crear_agencia,
    eliminar_agencia,
    inicializar_bd,
    listar_agencias,
    obtener_agencia,
)
from dollarsend.perfiles import exigir_acceso, renderizar_barra_lateral
from dollarsend.services.geo import (
    agencia_mas_cercana,
    geocodificar,
)


st.set_page_config(page_title="Agencias | DollarSend", layout="wide")
perfil = renderizar_barra_lateral()
exigir_acceso(perfil, "agencias")
inicializar_bd()

st.title("Agencias")
st.caption("Captación de comercios que atienden envíos de dinero ficticios.")

tab_alta, tab_mapa, tab_cercana = st.tabs(
    ["Alta y edición", "Mapa", "Agencia más cercana"]
)

with tab_alta:
    col_crear, col_editar = st.columns([1, 1])

    with col_crear:
        st.subheader("Registrar agencia")
        with st.form("form_crear_agencia", clear_on_submit=True):
            nombre = st.text_input("Nombre comercial")
            direccion = st.text_input(
                "Dirección",
                placeholder="Ej. Google Maps: 1000 Main St, Houston, TX 77002",
            )
            ciudad = st.text_input("Ciudad")
            estado = st.text_input("Estado")
            tamano = st.selectbox(
                "Tamaño",
                ["pequeña", "mediana", "grande"],
            )
            usar_manual = st.checkbox(
                "Capturar coordenadas manualmente si falla geocodificación"
            )
            latitud_manual = st.number_input(
                "Latitud",
                min_value=-90.0,
                max_value=90.0,
                value=0.0,
                disabled=not usar_manual,
            )
            longitud_manual = st.number_input(
                "Longitud",
                min_value=-180.0,
                max_value=180.0,
                value=0.0,
                disabled=not usar_manual,
            )
            enviar = st.form_submit_button("Guardar agencia")

        if enviar:
            try:
                latitud = None
                longitud = None
                if usar_manual:
                    if latitud_manual == 0.0 and longitud_manual == 0.0:
                        raise ValueError(
                            "Introduce coordenadas reales distintas de 0,0."
                        )
                    latitud = float(latitud_manual)
                    longitud = float(longitud_manual)
                else:
                    resultado = geocodificar(
                        f"{direccion}, {ciudad}, {estado}, Estados Unidos"
                    )
                    if resultado:
                        latitud = resultado["latitud"]
                        longitud = resultado["longitud"]
                        st.success(resultado["nombre_mostrado"])
                    else:
                        st.warning(
                            "No fue posible geocodificar. "
                            "Marca coordenadas manuales o verifica la dirección."
                        )

                id_agencia = crear_agencia(
                    nombre,
                    direccion,
                    ciudad,
                    estado,
                    tamano,
                    latitud,
                    longitud,
                )
                st.success(
                    f"Agencia guardada con identificador {id_agencia}."
                )
            except (sqlite3.IntegrityError, ValueError) as error:
                st.error(f"No se pudo guardar la agencia: {error}")

    with col_editar:
        st.subheader("Editar, consultar o dar de baja")
        agencias = listar_agencias(solo_activas=False)
        opciones = {
            f"{fila['id_agencia']} - {fila['nombre']}": fila["id_agencia"]
            for fila in agencias
        }
        if opciones:
            seleccion = st.selectbox("Agencia", list(opciones.keys()))
            id_agencia = opciones[seleccion]
            agencia = obtener_agencia(id_agencia)

            with st.form("form_editar_agencia"):
                nombre_editar = st.text_input(
                    "Nombre",
                    value=agencia["nombre"],
                )
                direccion_editar = st.text_input(
                    "Dirección",
                    value=agencia["direccion"],
                )
                ciudad_editar = st.text_input(
                    "Ciudad",
                    value=agencia["ciudad"],
                )
                estado_editar = st.text_input(
                    "Estado",
                    value=agencia["estado"],
                )
                tamano_editar = st.selectbox(
                    "Tamaño",
                    ["pequeña", "mediana", "grande"],
                    index=["pequeña", "mediana", "grande"].index(
                        agencia["tamano"]
                    ),
                )
                activo_editar = st.checkbox(
                    "Activa",
                    value=bool(agencia["activo"]),
                )
                geocodificar_edicion = st.checkbox(
                    "Geocodificar dirección al guardar",
                    value=False,
                )
                guardar_edicion = st.form_submit_button("Actualizar")

            if guardar_edicion:
                latitud = agencia["latitud"]
                longitud = agencia["longitud"]
                if geocodificar_edicion:
                    resultado = geocodificar(
                        f"{direccion_editar}, {ciudad_editar}, "
                        f"{estado_editar}, Estados Unidos"
                    )
                    if resultado:
                        latitud = resultado["latitud"]
                        longitud = resultado["longitud"]
                        st.success(resultado["nombre_mostrado"])
                    else:
                        st.warning(
                            "No se obtuvo ubicación; se conservarán las "
                            "coordenadas anteriores."
                        )
                try:
                    actualizar_agencia(
                        id_agencia,
                        nombre_editar,
                        direccion_editar,
                        ciudad_editar,
                        estado_editar,
                        tamano_editar,
                        latitud,
                        longitud,
                        int(activo_editar),
                    )
                    st.success("Agencia actualizada.")
                except (sqlite3.IntegrityError, ValueError) as error:
                    st.error(f"No se pudo actualizar: {error}")

            if st.button("Eliminar o dar de baja", type="secondary"):
                try:
                    resultado = eliminar_agencia(id_agencia)
                    st.success(resultado)
                except sqlite3.IntegrityError as error:
                    st.error(f"No se pudo eliminar la agencia: {error}")

    st.subheader("Listado de agencias")
    tabla_agencias = listar_agencias(solo_activas=False)
    if tabla_agencias:
        dataframe = pd.DataFrame(
            [dict(fila) for fila in tabla_agencias]
        )
        st.dataframe(dataframe, use_container_width=True, hide_index=True)
    else:
        st.info("Todavía no existen agencias registradas.")

with tab_mapa:
    st.subheader("Mapa de agencias geolocalizadas")
    agencias_mapa = [
        fila
        for fila in listar_agencias(solo_activas=True)
        if fila["latitud"] is not None and fila["longitud"] is not None
    ]

    if agencias_mapa:
        centro_latitud = sum(
            float(fila["latitud"]) for fila in agencias_mapa
        ) / len(agencias_mapa)
        centro_longitud = sum(
            float(fila["longitud"]) for fila in agencias_mapa
        ) / len(agencias_mapa)
        mapa = folium.Map(
            location=[centro_latitud, centro_longitud],
            zoom_start=4,
        )
        for fila in agencias_mapa:
            folium.Marker(
                location=[fila["latitud"], fila["longitud"]],
                popup=(
                    f"<b>{fila['nombre']}</b><br>"
                    f"{fila['direccion']}<br>"
                    f"Tamaño: {fila['tamano']}"
                ),
                tooltip=fila["nombre"],
            ).add_to(mapa)
        st_folium(mapa, width=None, height=500)
    else:
        st.warning(
            "No hay agencias con coordenadas. Registra una o usa la edición "
            "con geocodificación."
        )

with tab_cercana:
    st.subheader("Buscar la agencia más cercana")
    direccion_busqueda = st.text_input(
        "Dirección de origen",
        placeholder="Ej. 1 Market St, Houston, TX",
    )
    buscar = st.button("Buscar agencia", type="primary")

    if buscar:
        if not direccion_busqueda.strip():
            st.error("Escribe una dirección para realizar la búsqueda.")
        else:
            resultado = geocodificar(direccion_busqueda)
            if not resultado:
                st.error(
                    "No se pudo geocodificar la dirección. "
                    "Verifica que exista y vuelve a intentarlo."
                )
            else:
                cercana = agencia_mas_cercana(
                    resultado["latitud"],
                    resultado["longitud"],
                    listar_agencias(solo_activas=True),
                )
                if not cercana:
                    st.warning(
                        "No hay agencias activas con coordenadas disponibles."
                    )
                else:
                    distancia, agencia = cercana
                    st.success(
                        f"{agencia['nombre']} — "
                        f"{distancia:.2f} km en línea recta"
                    )
                    st.write(
                        f"{agencia['direccion']}, "
                        f"{agencia['ciudad']}, {agencia['estado']}"
                    )
