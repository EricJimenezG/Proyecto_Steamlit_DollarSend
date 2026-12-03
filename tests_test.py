"""Pruebas básicas de base y cálculos de DollarSend."""

import math
from pathlib import Path
import tempfile

import pandas as pd
import pytest
from streamlit.errors import StreamlitSecretNotFoundError

from dollarsend.db import conectar, inicializar_bd
from dollarsend.ml import entrenar_modelo, predecir_agencia
from dollarsend.perfiles import puede_acceder
from dollarsend.services.divisas import cotizar
from dollarsend.services.geo import distancia_haversine_km
from dollarsend.services import geo


def test_user_agent_fallback_si_no_hay_secrets(monkeypatch):
    class SecretsFaltantes:
        def get(self, clave):
            raise StreamlitSecretNotFoundError(clave)

    monkeypatch.setattr(geo.st, "secrets", SecretsFaltantes())
    assert geo._obtener_user_agent() == (
        "DollarSend-Academico/1.0 (proyecto universitario)"
    )


def test_user_agent_expone_errores_de_configuracion(monkeypatch):
    class SecretsInvalidos:
        def get(self, clave):
            raise RuntimeError(clave)

    monkeypatch.setattr(geo.st, "secrets", SecretsInvalidos())
    with pytest.raises(RuntimeError, match="NOMINATIM_USER_AGENT"):
        geo._obtener_user_agent()


def test_inicializacion_idempotente():
    with tempfile.TemporaryDirectory() as directorio:
        ruta = Path(directorio) / "prueba.sqlite"
        inicializar_bd(ruta)

        db = conectar(ruta)
        try:
            conteo_inicial = (
                db.execute("SELECT COUNT(*) FROM agencias").fetchone()[0],
                db.execute("SELECT COUNT(*) FROM envios").fetchone()[0],
            )
            assert conteo_inicial[0] >= 100
            assert conteo_inicial[1] >= 500
        finally:
            db.close()

        inicializar_bd(ruta)
        db = conectar(ruta)
        try:
            conteo_repetido = (
                db.execute("SELECT COUNT(*) FROM agencias").fetchone()[0],
                db.execute("SELECT COUNT(*) FROM envios").fetchone()[0],
            )
            assert conteo_repetido == conteo_inicial
            assert db.execute(
                "PRAGMA foreign_key_check"
            ).fetchall() == []
            assert db.execute(
                "SELECT COUNT(*) FROM agencias WHERE nombre LIKE 'Agencia Demo %' "
                "OR nombre LIKE 'Agencia Ficticia %'"
            ).fetchone()[0] == 0
        finally:
            db.close()


def test_migra_nombres_anteriores_de_agencias():
    with tempfile.TemporaryDirectory() as directorio:
        ruta = Path(directorio) / "prueba.sqlite"
        inicializar_bd(ruta)

        db = conectar(ruta)
        try:
            db.execute(
                "UPDATE agencias SET nombre = 'Agencia Ficticia Sol' "
                "WHERE nombre = 'Remesas del Golfo'"
            )
            db.execute(
                "UPDATE prospectos SET empresa = 'Agencia Ficticia Sol' "
                "WHERE empresa = 'Remesas del Golfo'"
            )
            db.commit()
        finally:
            db.close()

        inicializar_bd(ruta)
        db = conectar(ruta)
        try:
            assert db.execute(
                "SELECT COUNT(*) FROM agencias WHERE nombre = 'Remesas del Golfo'"
            ).fetchone()[0] == 1
            assert db.execute(
                "SELECT COUNT(*) FROM prospectos WHERE empresa = 'Remesas del Golfo'"
            ).fetchone()[0] == 1
            assert db.execute("SELECT COUNT(*) FROM agencias").fetchone()[0] == 100
        finally:
            db.close()


def test_modelo_expone_evaluacion_y_probabilidad_de_clase_alta():
    datos = pd.DataFrame(
        {
            "latitud": [30 + indice / 100 for indice in range(20)],
            "longitud": [-100 + indice / 100 for indice in range(20)],
            "tamano": [
                ("pequeña", "mediana", "grande")[indice % 3]
                for indice in range(20)
            ],
            "volumen_envios": list(range(20)),
            "remesas_pais_usd": [1000 + indice * 100 for indice in range(20)],
            "distancia_cercana_km": [float(indice % 5) for indice in range(20)],
            "pais_destino": [
                ("Mexico", "Guatemala")[indice % 2]
                for indice in range(20)
            ],
            "potencial_alto": [indice % 2 for indice in range(20)],
        }
    )

    resultado = entrenar_modelo(datos)
    assert resultado is not None
    assert resultado["n_entrenamiento"] + resultado["n_prueba"] == len(datos)
    assert 0 <= resultado["accuracy_linea_base"] <= 1
    assert resultado["matriz"] and len(resultado["matriz"]) == 2
    assert not resultado["coeficientes"].empty

    clases_insuficientes = datos.iloc[:8].copy()
    clases_insuficientes["potencial_alto"] = [1] * 7 + [0]
    assert entrenar_modelo(clases_insuficientes) is None

    prediccion = predecir_agencia(
        resultado["modelo"],
        30.1,
        -99.9,
        "mediana",
        10,
        2000,
        3.0,
        "Mexico",
    )
    assert 0 <= prediccion["probabilidad_alto"] <= 1
    assert 0 <= prediccion["confianza"] <= 1


def test_permisos_de_perfiles_de_demostracion():
    assert puede_acceder("Administrador", "agencias")
    assert puede_acceder("Administrador", "envios_operar")
    assert puede_acceder("Administrador", "predicciones")
    assert puede_acceder("Ejecutivo de captación", "agencias")
    assert not puede_acceder("Ejecutivo de captación", "envios_operar")
    assert puede_acceder("Encargado de agencia", "envios_operar")
    assert not puede_acceder("Encargado de agencia", "predicciones")
    assert puede_acceder("Analista", "envios_reportes")
    assert puede_acceder("Analista", "predicciones")
    assert not puede_acceder("Analista", "envios_operar")
    assert not puede_acceder("Desconocido", "agencias")


def test_cotizacion_y_distancia():
    recibido = cotizar(100.0, 5.0, 19.645526)
    assert math.isclose(recibido, 1866.32, abs_tol=0.01)

    distancia = distancia_haversine_km(
        29.7604,
        -95.3698,
        29.7600,
        -95.3700,
    )
    assert distancia < 0.1
