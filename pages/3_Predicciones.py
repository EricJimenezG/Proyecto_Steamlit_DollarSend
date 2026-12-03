"""Interfaz del modelo académico de potencial de agencias."""

import pandas as pd
import streamlit as st

from dollarsend.db import inicializar_bd, listar_agencias
from dollarsend.ml import entrenar_modelo, preparar_datos, predecir_agencia
from dollarsend.perfiles import exigir_acceso, renderizar_barra_lateral
from dollarsend.services.geo import (
    agencia_mas_cercana,
    geocodificar,
)
from dollarsend.services.remesas_bm import obtener_remesa_pais


st.set_page_config(
    page_title="Predicciones | DollarSend",
    layout="wide",
)
perfil = renderizar_barra_lateral()
exigir_acceso(perfil, "predicciones")
inicializar_bd()

st.title("Predicciones")
st.caption(
    "Clasificación académica del potencial de una agencia con "
    "regresión logística."
)
st.caption(
    "Incluye 100 agencias de demostración con nombres ficticios y datos sintéticos; "
    "sus resultados no representan predicciones de mercado."
)

datos = preparar_datos()

if datos.empty:
    st.warning("Necesitas agencias registradas para preparar el modelo.")
else:
    st.subheader("Justificación del modelo")
    st.write(
        "La variable objetivo es binaria: potencial alto si el monto histórico "
        "de la agencia alcanza o supera la mediana de las agencias activas. "
        "Usamos ubicación, tamaño y volumen de envíos porque representan "
        "alcance geográfico, capacidad comercial y actividad previa."
    )
    st.write(
        "El modelo incorpora además el país destino predominante, el indicador "
        "de remesas personales recibidas del Banco Mundial y la cercanía con "
        "otras agencias. Así combina actividad comercial, mercado del corredor "
        "y cobertura geográfica."
    )

    mediana_historica = float(datos["monto_usd"].median())
    agencias_altas = int(datos["potencial_alto"].sum())
    col_datos_1, col_datos_2, col_datos_3 = st.columns(3)
    col_datos_1.metric("Agencias activas", len(datos))
    col_datos_2.metric(
        "Mediana histórica por agencia",
        f"${mediana_historica:,.2f} USD",
    )
    col_datos_3.metric(
        "Potencial alto",
        f"{agencias_altas} ({agencias_altas / len(datos):.0%})",
    )
    st.caption(
        "La clase alta corresponde a agencias cuyo monto histórico no "
        "cancelado alcanza la mediana; no es una medida de rentabilidad futura."
    )

    resultado = entrenar_modelo(datos)
    if resultado is None:
        st.warning(
            "Se requieren al menos ocho agencias, dos ejemplos de cada clase y "
            "ambas clases "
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
        col1.metric(
            "Exactitud en entrenamiento",
            f"{resultado['accuracy_entrenamiento']:.1%}",
        )
        col2.metric("Exactitud en prueba", f"{resultado['accuracy']:.1%}")
        col3.metric(
            "Línea base (clase mayoritaria)",
            f"{resultado['accuracy_linea_base']:.1%}",
        )
        col1, col2, col3 = st.columns(3)
        col1.metric("Precisión: potencial alto", f"{resultado['precision']:.1%}")
        col2.metric("Recall: potencial alto", f"{resultado['recall']:.1%}")
        col3.metric("F1: potencial alto", f"{resultado['f1']:.1%}")

        st.write(
            f"Entrenamiento: {resultado['n_entrenamiento']} agencias. "
            f"Prueba: {resultado['n_prueba']} agencias no usadas al ajustar "
            "el modelo. La línea base predice siempre la clase más frecuente "
            "en entrenamiento."
        )
        diferencia_base = (
            resultado["accuracy"] - resultado["accuracy_linea_base"]
        ) * 100
        if diferencia_base > 10:
            st.success(
                f"El modelo supera la línea base por {diferencia_base:.1f} "
                "puntos porcentuales."
            )
        elif diferencia_base > 0:
            st.warning(
                f"El modelo supera la línea base por solo "
                f"{diferencia_base:.1f} puntos."
            )
        else:
            st.error(
                "El modelo no supera la línea base; sus predicciones no "
                "aportan una mejora demostrada en esta partición."
            )

        brecha = (
            resultado["accuracy_entrenamiento"] - resultado["accuracy"]
        ) * 100
        if brecha > 10:
            st.warning(
                f"Posible sobreajuste: la exactitud baja {brecha:.1f} puntos "
                "entre entrenamiento y prueba."
            )

        st.write("Matriz de confusión:")
        st.table(pd.DataFrame(
            resultado["matriz"],
            columns=["Predijo bajo", "Predijo alto"],
            index=["Real bajo", "Real alto"],
        ))
        st.subheader("Reporte de clasificación")
        reporte = pd.DataFrame(resultado["reporte"]).T
        st.dataframe(
            reporte.loc[
                ["Potencial bajo", "Potencial alto", "macro avg"],
                ["precision", "recall", "f1-score", "support"],
            ].round(2),
            use_container_width=True,
        )

        st.subheader("Variables asociadas al potencial alto")
        st.caption(
            "Coeficientes positivos se asocian con mayor puntuación para la "
            "clase alta y los negativos con menor puntuación; no implican "
            "causalidad."
        )
        coeficientes = resultado["coeficientes"].copy()
        coeficientes["magnitud"] = coeficientes["coeficiente"].abs()
        coeficientes = coeficientes.nlargest(12, "magnitud")
        st.bar_chart(
            coeficientes.set_index("caracteristica")["coeficiente"]
        )
        st.dataframe(
            coeficientes[["caracteristica", "coeficiente"]].round(3),
            use_container_width=True,
            hide_index=True,
        )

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
                probabilidad_alto = prediccion["probabilidad_alto"]
                st.progress(
                    probabilidad_alto,
                    text=(
                        "Probabilidad estimada de potencial alto: "
                        f"{probabilidad_alto:.1%}"
                    ),
                )
                if 0.40 <= probabilidad_alto <= 0.60:
                    st.warning(
                        "La probabilidad está cerca del límite de decisión; "
                        "esta clasificación es incierta."
                    )

                if prediccion["potencial_alto"]:
                    st.success(
                        f"Potencial alto ({probabilidad_alto:.1%} de "
                        "probabilidad de clase alta)."
                    )
                    st.write(
                        "El modelo encontró características similares a agencias "
                        "con monto histórico alto."
                    )
                else:
                    st.info(
                        f"Potencial bajo ({probabilidad_alto:.1%} de "
                        "probabilidad de clase alta)."
                    )
                    st.write(
                        "El resultado es una prioridad orientativa; conviene "
                        "compararlo con mercado local y seguimiento comercial."
                    )
                st.caption(
                    f"Confianza asignada a la clase predicha: "
                    f"{prediccion['confianza']:.1%}."
                )
