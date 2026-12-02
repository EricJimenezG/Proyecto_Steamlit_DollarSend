"""Interfaz del modelo académico de potencial de agencias."""

import pandas as pd
import streamlit as st

from dollarsend.db import inicializar_bd
from dollarsend.ml import entrenar_modelo, preparar_datos, predecir_agencia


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
            latitud = st.number_input(
                "Latitud",
                min_value=-90.0,
                max_value=90.0,
                value=29.7604,
            )
            longitud = st.number_input(
                "Longitud",
                min_value=-180.0,
                max_value=180.0,
                value=-95.3698,
            )
            tamano = st.selectbox(
                "Tamaño",
                ["pequeña", "mediana", "grande"],
            )
            volumen = st.number_input(
                "Volumen estimado de envíos",
                min_value=0,
                max_value=100000,
                value=5,
                step=1,
            )
            ejecutar = st.form_submit_button(
                "Calcular potencial",
                type="primary",
            )

        if ejecutar:
            prediccion = predecir_agencia(
                modelo,
                float(latitud),
                float(longitud),
                tamano,
                int(volumen),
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
