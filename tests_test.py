"""Pruebas básicas de base y cálculos de DollarSend."""

import math
from pathlib import Path
import tempfile

import pytest
from streamlit.errors import StreamlitSecretNotFoundError

from dollarsend.db import conectar, inicializar_bd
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
        finally:
            db.close()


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
