"""Pruebas básicas de base y cálculos de DollarSend."""

import math
from pathlib import Path
import tempfile

from dollarsend.db import conectar, inicializar_bd
from dollarsend.services.divisas import cotizar
from dollarsend.services.geo import distancia_haversine_km


def test_inicializacion_idempotente():
    with tempfile.TemporaryDirectory() as directorio:
        ruta = Path(directorio) / "prueba.sqlite"
        inicializar_bd(ruta)
        inicializar_bd(ruta)

        db = conectar(ruta)
        try:
            assert db.execute(
                "SELECT COUNT(*) FROM agencias"
            ).fetchone()[0] == 10
            assert db.execute(
                "SELECT COUNT(*) FROM envios"
            ).fetchone()[0] == 15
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
