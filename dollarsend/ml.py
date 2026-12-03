"""Modelo académico de potencial de agencias con scikit-learn."""

from typing import Optional

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)

from dollarsend.db import conectar, listar_agencias
from dollarsend.services.geo import agencia_mas_cercana
from dollarsend.services.remesas_bm import obtener_remesa_pais


def preparar_datos() -> pd.DataFrame:
    """Construye una tabla de agencias y calcula su potencial histórico."""
    conexion = conectar()
    try:
        filas = conexion.execute(
            """
            SELECT a.id_agencia, a.nombre, a.latitud, a.longitud, a.tamano,
                   COUNT(
                       CASE WHEN e.estatus != 'cancelado' THEN e.id_envio END
                   ) AS volumen_envios,
                   COALESCE(SUM(
                       CASE WHEN e.estatus != 'cancelado' THEN e.monto_usd ELSE 0 END
                   ), 0) AS monto_usd
            FROM agencias a
            LEFT JOIN envios e ON e.id_agencia = a.id_agencia
            WHERE a.activo = 1
            GROUP BY a.id_agencia, a.latitud, a.longitud, a.tamano
            """
        ).fetchall()
    finally:
        conexion.close()

    datos = pd.DataFrame([dict(fila) for fila in filas])
    if datos.empty:
        return datos

    datos["latitud"] = datos["latitud"].fillna(0)
    datos["longitud"] = datos["longitud"].fillna(0)

    # Agrega el corredor predominante de cada agencia y su dato de mercado.
    corredores = []
    remesas = []
    for _, fila in datos.iterrows():
        conexion = conectar()
        try:
            corredor = conexion.execute(
                """
                SELECT pais_destino
                FROM envios
                WHERE id_agencia = ? AND estatus != 'cancelado'
                GROUP BY pais_destino
                ORDER BY COUNT(*) DESC, pais_destino
                LIMIT 1
                """,
                (int(fila["id_agencia"]),),
            ).fetchone()
        finally:
            conexion.close()

        pais = corredor["pais_destino"] if corredor else "Mexico"
        dato_remesa = obtener_remesa_pais(pais)
        corredores.append(pais)
        remesas.append(
            dato_remesa["valor"] if dato_remesa["valor"] is not None else 0.0
        )

    datos["pais_destino"] = corredores
    datos["remesas_pais_usd"] = remesas

    agencias_existentes = listar_agencias(solo_activas=True)
    distancias = []
    for _, fila in datos.iterrows():
        candidatas = [
            otra
            for otra in agencias_existentes
            if int(otra["id_agencia"]) != int(fila["id_agencia"])
            and otra["latitud"] is not None
            and otra["longitud"] is not None
        ]
        cercana = agencia_mas_cercana(
            float(fila["latitud"]),
            float(fila["longitud"]),
            candidatas,
        )
        distancias.append(
            cercana[0] if cercana is not None else 0.0
        )
    datos["distancia_cercana_km"] = distancias

    # Un monto histórico igual o superior a la mediana se considera alto.
    mediana = datos["monto_usd"].median()
    datos["potencial_alto"] = (datos["monto_usd"] >= mediana).astype(int)
    return datos


def entrenar_modelo(datos: pd.DataFrame) -> Optional[dict]:
    """Entrena regresión logística con variables de ubicación y tamaño."""
    if len(datos) < 8:
        return None

    caracteristicas = [
        "latitud",
        "longitud",
        "tamano",
        "volumen_envios",
        "remesas_pais_usd",
        "distancia_cercana_km",
        "pais_destino",
    ]
    x = datos[caracteristicas]
    y = datos["potencial_alto"]

    if y.nunique() < 2 or y.value_counts().min() < 2:
        return None

    transformacion = ColumnTransformer(
        transformers=[
            (
                "numero",
                StandardScaler(),
                [
                    "latitud",
                    "longitud",
                    "volumen_envios",
                    "remesas_pais_usd",
                    "distancia_cercana_km",
                ],
            ),
            (
                "categoria",
                OneHotEncoder(handle_unknown="ignore"),
                ["tamano", "pais_destino"],
            ),
        ]
    )
    modelo = Pipeline(
        steps=[
            ("transformacion", transformacion),
            (
                "clasificador",
                LogisticRegression(
                    random_state=42,
                    max_iter=1000,
                ),
            ),
        ]
    )

    x_entrenamiento, x_prueba, y_entrenamiento, y_prueba = train_test_split(
        x,
        y,
        test_size=0.25,
        random_state=42,
        stratify=y,
    )
    modelo.fit(x_entrenamiento, y_entrenamiento)
    predicciones = modelo.predict(x_prueba)
    clase_mayoritaria = int(y_entrenamiento.mode().iloc[0])
    predicciones_base = [clase_mayoritaria] * len(y_prueba)
    transformacion_ajustada = modelo.named_steps["transformacion"]
    nombres_caracteristicas = transformacion_ajustada.get_feature_names_out()
    coeficientes = modelo.named_steps["clasificador"].coef_[0]

    return {
        "modelo": modelo,
        "accuracy": accuracy_score(y_prueba, predicciones),
        "accuracy_entrenamiento": accuracy_score(
            y_entrenamiento,
            modelo.predict(x_entrenamiento),
        ),
        "accuracy_linea_base": accuracy_score(y_prueba, predicciones_base),
        "precision": precision_score(
            y_prueba,
            predicciones,
            zero_division=0,
        ),
        "recall": recall_score(
            y_prueba,
            predicciones,
            zero_division=0,
        ),
        "f1": f1_score(y_prueba, predicciones, zero_division=0),
        "matriz": confusion_matrix(
            y_prueba,
            predicciones,
            labels=[0, 1],
        ).tolist(),
        "reporte": classification_report(
            y_prueba,
            predicciones,
            labels=[0, 1],
            target_names=["Potencial bajo", "Potencial alto"],
            output_dict=True,
            zero_division=0,
        ),
        "n_entrenamiento": len(y_entrenamiento),
        "n_prueba": len(y_prueba),
        "coeficientes": pd.DataFrame(
            {
                "caracteristica": nombres_caracteristicas,
                "coeficiente": coeficientes,
            }
        ).sort_values("coeficiente", ascending=False),
        "datos": datos,
    }


def predecir_agencia(
    modelo,
    latitud: float,
    longitud: float,
    tamano: str,
    volumen_envios: int,
    remesas_pais_usd: float,
    distancia_cercana_km: float,
    pais_destino: str,
) -> dict:
    """Predice potencial alto o bajo y devuelve la probabilidad."""
    entrada = pd.DataFrame(
        [{
            "latitud": latitud,
            "longitud": longitud,
            "tamano": tamano,
            "volumen_envios": volumen_envios,
            "remesas_pais_usd": remesas_pais_usd,
            "distancia_cercana_km": distancia_cercana_km,
            "pais_destino": pais_destino,
        }]
    )
    clase = int(modelo.predict(entrada)[0])
    probabilidades = modelo.predict_proba(entrada)[0]

    return {
        "potencial_alto": clase == 1,
        "probabilidad_alto": float(probabilidades[1]),
        "confianza": float(max(probabilidades)),
    }
