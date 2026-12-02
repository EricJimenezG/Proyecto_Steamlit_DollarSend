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
    confusion_matrix,
    precision_score,
    recall_score,
)

from dollarsend.db import conectar
from dollarsend.services.remesas_bm import CODIGOS_PAISES


TAMANOS = {"pequeña": 1, "mediana": 2, "grande": 3}


def preparar_datos() -> pd.DataFrame:
    """Construye una tabla de agencias y calcula su potencial histórico."""
    conexion = conectar()
    try:
        filas = conexion.execute(
            """
            SELECT a.id_agencia, a.nombre, a.latitud, a.longitud, a.tamano,
                   COUNT(e.id_envio) AS volumen_envios,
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

    datos["tamano_num"] = datos["tamano"].map(TAMANOS).fillna(1)
    datos["latitud"] = datos["latitud"].fillna(0)
    datos["longitud"] = datos["longitud"].fillna(0)

    # Un volumen igual o superior a la mediana se considera potencial alto.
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
    ]
    x = datos[caracteristicas]
    y = datos["potencial_alto"]

    if y.nunique() < 2:
        return None

    transformacion = ColumnTransformer(
        transformers=[
            ("numero", StandardScaler(), ["latitud", "longitud", "volumen_envios"]),
            (
                "categoria",
                OneHotEncoder(handle_unknown="ignore"),
                ["tamano"],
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

    return {
        "modelo": modelo,
        "accuracy": accuracy_score(y_prueba, predicciones),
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
        "matriz": confusion_matrix(y_prueba, predicciones).tolist(),
        "datos": datos,
    }


def predecir_agencia(
    modelo,
    latitud: float,
    longitud: float,
    tamano: str,
    volumen_envios: int,
) -> dict:
    """Predice potencial alto o bajo y devuelve la probabilidad."""
    entrada = pd.DataFrame(
        [{
            "latitud": latitud,
            "longitud": longitud,
            "tamano": tamano,
            "volumen_envios": volumen_envios,
        }]
    )
    clase = int(modelo.predict(entrada)[0])
    probabilidades = modelo.predict_proba(entrada)[0]
    if clase == 1:
        probabilidad = float(probabilidades[1])
    else:
        probabilidad = float(probabilidades[0])

    return {
        "potencial_alto": clase == 1,
        "probabilidad": probabilidad,
    }
