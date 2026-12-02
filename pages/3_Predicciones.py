"""Interfaz del modelo académico de potencial de agencias."""

import pandas as pd
import streamlit as st

from dollarsend.db import inicializar_bd, listar_agencias
from dollarsend.ml import entrenar_modelo, preparar_datos, predecir_agencia
from dollarsend.services.geo import (
    agencia_mas_cercana,
    geocodificar,
)
from dollarsend.services.remesas_bm import obtener_remesa_pais


st.set_page_config(
    page_title="Predicciones | DollarSend",
    layout="wide",
)
inicializar_bd()

st.title("Predicciones")
st.caption(
    "Clasificación académica del potencial de una agencia con "
    "regresión logística."
)
st.caption(
    "Incluye 90 agencias de demostración con datos sintéticos; "
    "sus resultados no representan predicciones de mercado."
)

datos = preparar_datos()

if datos.empty:
    st.warning("Necesitas agencias registradas para preparar el modelo.")
else:
    st.subheader("Justificación del modelo")
    st.write(
        "La variable objetivo es binaria: potencial alto si el monto histórico "
        "del agente alcanza o supera la mediana de las agencias activas. "
        "Usamos ubicación, tamaño y volumen de envíos porque representan "
        "alcance geográfico, capacidad comercial y actividad previa."
    )
    st.write(
        "El modelo incorpora además el país destino predominante, el indicador "
        "de remesas personales recibidas del Banco Mundial y la cercanía con "
        "otras agencias. Así combina actividad comercial, mercado del corredor "
        "y cobertura geográfica."
    )

    resultado = entrenar_modelo(datos)
    if resultado is None:
        st.warning(
            "Se requieren al menos ocho agencias y ambas clases "
            "(potencial alto y bajo) para entrenar y medir el modelo."
        )
        st.dataframe(
            datos[
                [
                    "nombre",
                    "tamano",
                    "latitud",
                    "longitud",
                    "volumen_envios",
                    "monto_usd",
                    "potencial_alto",
                ]
            ],
            use_container_width=True,
            hide_index=True,
        )
    else:
        modelo = resultado["modelo"]

        col1, col2, col3 = st.columns(3)
        col1.metric("Accuracy", f"{resultado['accuracy']:.1%}")
        col2.metric("Precision", f"{resultado['precision']:.1%}")
        col3.metric("Recall", f"{resultado['recall']:.1%}")

        st.write(
            "Estas métricas muestran qué tan acertado fue el modelo sobre "
            "una partición de prueba separada del entrenamiento."
        )
        st.write("Matriz de confusión:")
        st.table(pd.DataFrame(
            resultado["matriz"],
            columns=["Predijo bajo", "Predijo alto"],
            index=["Real bajo", "Real alto"],
        ))

        st.subheader("Predecir una agencia nueva")
        with st.form("form_prediccion_agencia"):
            nombre_ubicacion = st.text_input(
                "Dirección completa de la agencia nueva",
                placeholder="Ej. Google Maps: 99-13 Northern Blvd, Flushing, NY 11368",
            )
            st.caption(
                "Puedes pegar una dirección completa de Google Maps o un "
                "enlace compartido que contenga la dirección."
            )
            latitud = None
            longitud = None
            tamano_agencia = "mediana"

            tamano = st.selectbox(
                "Tamaño",
                ["pequeña", "mediana", "grande"],
                index=["pequeña", "mediana", "grande"].index(
                    tamano_agencia
                ),
            )
            volumen = st.number_input(
                "Volumen estimado de envíos",
                min_value=0,
                max_value=100000,
                value=5,
                step=1,
            )
            pais_principal = st.selectbox(
                "Principal país destino",
                [
                    "Mexico",
                    "Guatemala",
                    "El Salvador",
                    "Honduras",
                    "Colombia",
                    "Republica Dominicana",
                ],
            )
            ejecutar = st.form_submit_button(
                "Calcular potencial",
                type="primary",
            )

        if ejecutar:
            if not nombre_ubicacion.strip():
                st.error("Escribe una dirección completa.")
                st.stop()
            ubicacion = geocodificar(nombre_ubicacion)
            if not ubicacion:
                st.error(
                    "No fue posible geocodificar la dirección. "
                    "Verifica que exista y usa el formato completo."
                )
                st.stop()
            latitud = ubicacion["latitud"]
            longitud = ubicacion["longitud"]
            st.success(
                f"Dirección resuelta: {ubicacion['nombre_mostrado']}"
            )
            st.caption(
                f"Coordenadas obtenidas: "
                f"{latitud:.5f}, {longitud:.5f}"
            )

            if latitud is None or longitud is None:
                st.error(
                    "Selecciona una agencia registrada con coordenadas."
                )
            else:
                dato_remesas = obtener_remesa_pais(pais_principal)
                agencias_ubicadas = listar_agencias(solo_activas=True)
                candidata_cercana = agencia_mas_cercana(
                    float(latitud),
                    float(longitud),
                    [
                        fila
                        for fila in agencias_ubicadas
                        if fila["latitud"] is not None
                        and fila["longitud"] is not None
                    ],
                )
                distancia_cercana = (
                    candidata_cercana[0]
                    if candidata_cercana is not None
                    else 0.0
                )

                prediccion = predecir_agencia(
                    modelo,
                    float(latitud),
                    float(longitud),
                    tamano,
                    int(volumen),
                    float(dato_remesas["valor"] or 0.0),
                    float(distancia_cercana),
                    pais_principal,
                )
                if prediccion["potencial_alto"]:
                    st.success(
                        f"Potencial alto "
                        f"({prediccion['probabilidad']:.1%} de probabilidad)."
                    )
                    st.write(
                        "El modelo encontró características similares a agencias "
                        "con monto histórico alto."
                    )
                else:
                    st.info(
                        f"Potencial bajo "
                        f"({prediccion['probabilidad']:.1%} de probabilidad)."
                    )
                    st.write(
                        "El resultado es una prioridad orientativa; conviene "
                        "compararlo con mercado local y seguimiento comercial."
                    )
