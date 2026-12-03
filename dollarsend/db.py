"""Esquema SQLite, migraciones seguras y datos ficticios de DollarSend."""

from datetime import date, timedelta
from pathlib import Path
import random
import sqlite3
from typing import Optional, Union


PROJECT_DIR = Path(__file__).resolve().parent
DATA_DIR = PROJECT_DIR / "data"
DB_PATH = DATA_DIR / "dollarsend.db"
PathLike = Union[str, Path]

NOMBRES_AGENCIAS_SEMILLA = {
    "Agencia Ficticia Sol": "Remesas del Golfo",
    "Agencia Ficticia Horizonte": "Envíos Horizonte Latino",
    "Agencia Ficticia Estrella": "Agencia de Remesas La Estrella",
    "Agencia Ficticia Camino": "Envíos Camino Real",
    "Agencia Ficticia Palma": "Remesas Palma Express",
    "Agencia Ficticia Aurora": "Casa de Envíos Aurora",
    "Agencia Ficticia Roble": "Remesas Roble y Asociados",
    "Agencia Ficticia Nube": "Envíos Brisa Latina",
    "Agencia Ficticia Brisa": "Centro de Remesas Denver",
    "Agencia Ficticia Laguna": "Envíos Laguna Azul",
}
MARCAS_DEMO = (
    "Puente",
    "Camino",
    "Horizonte",
    "Esperanza",
    "Estrella",
    "Frontera",
    "Amistad",
    "Progreso",
    "Sendero",
)
VARIANTES_DEMO = (
    "Latino",
    "del Norte",
    "del Sur",
    "del Valle",
    "Express",
    "Familiar",
    "Seguro",
    "Continental",
    "del Sol",
    "Unido",
)


def conectar(ruta: PathLike = DB_PATH) -> sqlite3.Connection:
    """Abre SQLite con filas por nombre y llaves foráneas habilitadas."""
    conexion = sqlite3.connect(str(ruta))
    conexion.row_factory = sqlite3.Row
    conexion.execute("PRAGMA foreign_keys = ON")
    return conexion


def _agregar_columna_si_falta(
    conexion: sqlite3.Connection,
    tabla: str,
    columna: str,
    definicion: str,
) -> None:
    """Agrega una columna solo si PRAGMA table_info confirma que no existe."""
    columnas = {
        fila["name"] for fila in conexion.execute(f"PRAGMA table_info({tabla})")
    }
    if columna not in columnas:
        conexion.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} {definicion}")


def _crear_esquema(conexion: sqlite3.Connection) -> None:
    """Crea las tablas CRM conservadas y las entidades propias de DollarSend."""
    conexion.executescript(
        """
        CREATE TABLE IF NOT EXISTS canales_captacion (
            id_canal INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL UNIQUE,
            tipo TEXT NOT NULL CHECK (
                tipo IN ('digital', 'presencial', 'referido', 'telefonico')
            ),
            activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1))
        );

        CREATE TABLE IF NOT EXISTS campanas (
            id_campana INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            id_canal INTEGER NOT NULL,
            fecha_inicio TEXT NOT NULL,
            fecha_fin TEXT,
            presupuesto NUMERIC NOT NULL DEFAULT 0,
            objetivo TEXT,
            FOREIGN KEY (id_canal) REFERENCES canales_captacion(id_canal),
            CHECK (fecha_fin IS NULL OR fecha_fin >= fecha_inicio)
        );

        CREATE TABLE IF NOT EXISTS empleados (
            id_empleado INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            apellidos TEXT NOT NULL,
            correo TEXT NOT NULL UNIQUE,
            telefono TEXT,
            puesto TEXT NOT NULL,
            activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1))
        );

        CREATE TABLE IF NOT EXISTS prospectos (
            id_prospecto INTEGER PRIMARY KEY AUTOINCREMENT,
            nombre TEXT NOT NULL,
            apellidos TEXT NOT NULL,
            correo TEXT,
            telefono TEXT,
            empresa TEXT,
            id_canal INTEGER NOT NULL,
            id_campana INTEGER,
            id_empleado INTEGER,
            estatus TEXT NOT NULL DEFAULT 'nuevo' CHECK (
                estatus IN (
                    'nuevo', 'contactado', 'interesado',
                    'negociacion', 'convertido', 'descartado'
                )
            ),
            fecha_registro TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (id_canal) REFERENCES canales_captacion(id_canal),
            FOREIGN KEY (id_campana) REFERENCES campanas(id_campana)
                ON DELETE SET NULL,
            FOREIGN KEY (id_empleado) REFERENCES empleados(id_empleado)
                ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS seguimientos (
            id_seguimiento INTEGER PRIMARY KEY AUTOINCREMENT,
            id_prospecto INTEGER NOT NULL,
            id_empleado INTEGER NOT NULL,
            tipo_contacto TEXT NOT NULL CHECK (
                tipo_contacto IN ('llamada', 'correo', 'whatsapp', 'reunion', 'visita')
            ),
            fecha_contacto TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            resultado TEXT,
            notas TEXT,
            proximo_contacto TEXT,
            FOREIGN KEY (id_prospecto) REFERENCES prospectos(id_prospecto)
                ON DELETE CASCADE,
            FOREIGN KEY (id_empleado) REFERENCES empleados(id_empleado)
        );

        -- Se conserva como registro de conversión del CRM previo.
        CREATE TABLE IF NOT EXISTS clientes (
            id_cliente INTEGER PRIMARY KEY AUTOINCREMENT,
            id_prospecto INTEGER NOT NULL UNIQUE,
            fecha_conversion TEXT NOT NULL,
            tipo_cliente TEXT NOT NULL DEFAULT 'persona'
                CHECK (tipo_cliente IN ('persona', 'empresa')),
            rfc TEXT,
            monto_primer_compra NUMERIC,
            activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
            FOREIGN KEY (id_prospecto) REFERENCES prospectos(id_prospecto)
        );

        CREATE TABLE IF NOT EXISTS agencias (
            id_agencia INTEGER PRIMARY KEY AUTOINCREMENT,
            id_cliente INTEGER UNIQUE,
            nombre TEXT NOT NULL UNIQUE,
            direccion TEXT NOT NULL,
            ciudad TEXT NOT NULL,
            estado TEXT NOT NULL,
            pais TEXT NOT NULL DEFAULT 'Estados Unidos',
            latitud REAL,
            longitud REAL,
            tamano TEXT NOT NULL CHECK (
                tamano IN ('pequeña', 'mediana', 'grande')
            ),
            fecha_alta TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            activo INTEGER NOT NULL DEFAULT 1 CHECK (activo IN (0, 1)),
            FOREIGN KEY (id_cliente) REFERENCES clientes(id_cliente)
                ON DELETE SET NULL,
            CHECK (latitud IS NULL OR latitud BETWEEN -90 AND 90),
            CHECK (longitud IS NULL OR longitud BETWEEN -180 AND 180)
        );

        CREATE TABLE IF NOT EXISTS envios (
            id_envio INTEGER PRIMARY KEY AUTOINCREMENT,
            folio TEXT NOT NULL UNIQUE,
            id_agencia INTEGER NOT NULL,
            origen_eeuu TEXT NOT NULL,
            pais_destino TEXT NOT NULL,
            moneda_destino TEXT NOT NULL,
            monto_usd NUMERIC NOT NULL CHECK (monto_usd > 0),
            tipo_cambio NUMERIC NOT NULL CHECK (tipo_cambio > 0),
            monto_destino NUMERIC NOT NULL CHECK (monto_destino >= 0),
            comision NUMERIC NOT NULL DEFAULT 0 CHECK (
                comision >= 0 AND comision <= monto_usd
            ),
            fecha_envio TEXT NOT NULL,
            fecha_entrega_estimada TEXT,
            estatus TEXT NOT NULL DEFAULT 'pendiente' CHECK (
                estatus IN ('pendiente', 'entregado', 'cancelado')
            ),
            FOREIGN KEY (id_agencia) REFERENCES agencias(id_agencia)
                ON DELETE RESTRICT
        );

        CREATE TABLE IF NOT EXISTS log_api (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            api TEXT NOT NULL,
            fecha TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            estado TEXT NOT NULL CHECK (estado IN ('correcto', 'error')),
            detalle TEXT
        );

        """
    )

    # Estas comprobaciones permiten actualizar una base anterior sin duplicar
    # columnas ni fallar al ejecutar de nuevo la inicialización.
    columnas_agencia = (
        ("direccion", "TEXT"),
        ("latitud", "REAL"),
        ("longitud", "REAL"),
        (
            "tamano",
            "TEXT CHECK (tamano IS NULL OR tamano IN ('pequeña', 'mediana', 'grande'))",
        ),
    )
    for columna, definicion in columnas_agencia:
        _agregar_columna_si_falta(conexion, "agencias", columna, definicion)

    columnas_envio = (
        ("id_agencia", "INTEGER REFERENCES agencias(id_agencia)"),
        ("origen_eeuu", "TEXT"),
        ("pais_destino", "TEXT"),
        ("moneda_destino", "TEXT"),
        ("monto_usd", "NUMERIC"),
        ("tipo_cambio", "NUMERIC"),
        ("monto_destino", "NUMERIC"),
        ("comision", "NUMERIC NOT NULL DEFAULT 0"),
        ("fecha_envio", "TEXT"),
        ("fecha_entrega_estimada", "TEXT"),
    )
    for columna, definicion in columnas_envio:
        _agregar_columna_si_falta(conexion, "envios", columna, definicion)

    conexion.executescript(
        """
        CREATE INDEX IF NOT EXISTS idx_prospectos_estatus
            ON prospectos(estatus);
        CREATE INDEX IF NOT EXISTS idx_prospectos_campana
            ON prospectos(id_campana);
        CREATE INDEX IF NOT EXISTS idx_seguimientos_fecha
            ON seguimientos(fecha_contacto);
        CREATE INDEX IF NOT EXISTS idx_envios_agencia_fecha
            ON envios(id_agencia, fecha_envio);
        CREATE INDEX IF NOT EXISTS idx_envios_corredor
            ON envios(pais_destino, moneda_destino);
        CREATE INDEX IF NOT EXISTS idx_log_api_fecha
            ON log_api(fecha);
        """
    )


def _obtener_o_crear_prospecto(
    conexion: sqlite3.Connection,
    empresa: str,
    id_canal: int,
) -> int:
    fila = conexion.execute(
        "SELECT id_prospecto FROM prospectos WHERE empresa = ? LIMIT 1",
        (empresa,),
    ).fetchone()
    if fila:
        return int(fila["id_prospecto"])

    cursor = conexion.execute(
        """
        INSERT INTO prospectos (
            nombre, apellidos, empresa, id_canal, estatus
        ) VALUES (?, ?, ?, ?, 'convertido')
        """,
        ("Contacto ficticio", "DollarSend", empresa, id_canal),
    )
    return int(cursor.lastrowid)


def _nombre_agencia_demo(numero: int) -> str:
    """Devuelve un nombre comercial ficticio, estable y único para la semilla."""
    indice = numero - 11
    marca = MARCAS_DEMO[indice // len(VARIANTES_DEMO)]
    variante = VARIANTES_DEMO[indice % len(VARIANTES_DEMO)]
    return f"Remesas {marca} {variante}"


def _migrar_nombres_agencias_demo(conexion: sqlite3.Connection) -> None:
    """Actualiza los nombres de demostración anteriores sin afectar agencias propias."""
    nombres = list(NOMBRES_AGENCIAS_SEMILLA.items())
    nombres.extend(
        (f"Agencia Demo {numero:03d}", _nombre_agencia_demo(numero))
        for numero in range(11, 101)
    )
    for anterior, nuevo in nombres:
        conexion.execute(
            "UPDATE agencias SET nombre = ? WHERE nombre = ?",
            (nuevo, anterior),
        )
        conexion.execute(
            "UPDATE prospectos SET empresa = ? WHERE empresa = ?",
            (nuevo, anterior),
        )


def _sembrar_agencias_demo(
    conexion: sqlite3.Connection,
    id_canal: int,
) -> None:
    """Agrega agencias y envíos sintéticos para ampliar el conjunto académico."""
    if conexion.execute(
        "SELECT 1 FROM agencias WHERE nombre = ?",
        (_nombre_agencia_demo(11),),
    ).fetchone():
        return

    generador = random.Random(2026)
    ciudades = (
        ("Houston", "Texas", 29.7604, -95.3698),
        ("Los Angeles", "California", 34.0522, -118.2437),
        ("Chicago", "Illinois", 41.8781, -87.6298),
        ("Phoenix", "Arizona", 33.4484, -112.0740),
        ("Miami", "Florida", 25.7617, -80.1918),
        ("Dallas", "Texas", 32.7767, -96.7970),
        ("Atlanta", "Georgia", 33.7490, -84.3880),
        ("New York", "New York", 40.7128, -74.0060),
        ("Denver", "Colorado", 39.7392, -104.9903),
        ("Orlando", "Florida", 28.5383, -81.3792),
        ("Lafayette", "Louisiana", 30.2241, -92.0198),
        ("San Francisco", "California", 37.7749, -122.4194),
        ("Seattle", "Washington", 47.6062, -122.3321),
        ("Boston", "Massachusetts", 42.3601, -71.0589),
        ("San Diego", "California", 32.7157, -117.1611),
        ("Austin", "Texas", 30.2672, -97.7431),
        ("San Antonio", "Texas", 29.4241, -98.4936),
        ("Las Vegas", "Nevada", 36.1699, -115.1398),
        ("Tampa", "Florida", 27.9506, -82.4572),
        ("Charlotte", "North Carolina", 35.2271, -80.8431),
    )
    destinos = (
        ("Mexico", "MXN", 19.645526),
        ("Guatemala", "GTQ", 7.653669),
        ("El Salvador", "USD", 1.0),
        ("Honduras", "HNL", 26.915914),
        ("Colombia", "COP", 3511.605373),
        ("Republica Dominicana", "DOP", 60.522289),
    )
    fecha_base = date(2025, 1, 1)

    for numero in range(11, 101):
        ciudad, estado, centro_latitud, centro_longitud = generador.choice(
            ciudades
        )
        nombre = _nombre_agencia_demo(numero)
        id_prospecto = _obtener_o_crear_prospecto(
            conexion,
            nombre,
            id_canal,
        )
        cliente = conexion.execute(
            "SELECT id_cliente FROM clientes WHERE id_prospecto = ?",
            (id_prospecto,),
        ).fetchone()
        if cliente is None:
            cursor = conexion.execute(
                """
                INSERT INTO clientes (id_prospecto, fecha_conversion, tipo_cliente)
                VALUES (?, '2026-11-20', 'empresa')
                """,
                (id_prospecto,),
            )
            id_cliente = int(cursor.lastrowid)
        else:
            id_cliente = int(cliente["id_cliente"])

        latitud = centro_latitud + generador.uniform(-0.15, 0.15)
        longitud = centro_longitud + generador.uniform(-0.15, 0.15)
        tamano = generador.choice(("pequeña", "mediana", "grande"))
        conexion.execute(
            """
            INSERT OR IGNORE INTO agencias (
                id_cliente, nombre, direccion, ciudad, estado,
                pais, latitud, longitud, tamano
            ) VALUES (?, ?, ?, ?, ?, 'Estados Unidos', ?, ?, ?)
            """,
            (
                id_cliente,
                nombre,
                f"Ubicacion simulada {numero:03d}",
                ciudad,
                estado,
                latitud,
                longitud,
                tamano,
            ),
        )
        id_agencia = int(
            conexion.execute(
                "SELECT id_agencia FROM agencias WHERE nombre = ?",
                (nombre,),
            ).fetchone()["id_agencia"]
        )

        for envio_numero in range(1, generador.randint(6, 16) + 1):
            pais, moneda, tipo_cambio = generador.choice(destinos)
            monto_usd = round(generador.uniform(40.0, 600.0), 2)
            comision = round(monto_usd * generador.uniform(0.01, 0.05), 2)
            fecha_envio = fecha_base + timedelta(
                days=generador.randint(0, 700)
            )
            entrega = fecha_envio + timedelta(days=generador.randint(2, 8))
            estado_envio = (
                "cancelado" if generador.random() < 0.08
                else generador.choice(("pendiente", "entregado"))
            )
            conexion.execute(
                """
                INSERT OR IGNORE INTO envios (
                    folio, id_agencia, origen_eeuu, pais_destino,
                    moneda_destino, monto_usd, tipo_cambio, monto_destino,
                    comision, fecha_envio, fecha_entrega_estimada, estatus
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    f"DEMO-{numero:03d}-{envio_numero:02d}",
                    id_agencia,
                    f"{ciudad}, {estado}",
                    pais,
                    moneda,
                    monto_usd,
                    tipo_cambio,
                    round((monto_usd - comision) * tipo_cambio, 2),
                    comision,
                    fecha_envio.isoformat(),
                    entrega.isoformat(),
                    estado_envio,
                ),
            )


def _sembrar_datos_ejemplo(conexion: sqlite3.Connection) -> None:
    """Inserta filas deterministas e idempotentes, sin datos personales reales."""
    conexion.execute(
        """
        INSERT OR IGNORE INTO canales_captacion (nombre, tipo)
        VALUES ('Prospeccion academica', 'referido')
        """
    )
    id_canal = int(
        conexion.execute(
            "SELECT id_canal FROM canales_captacion "
            "WHERE nombre = 'Prospeccion academica'"
        ).fetchone()["id_canal"]
    )

    agencias = (
        (
            "Remesas del Golfo",
            "Centro de Houston",
            "Houston",
            "Texas",
            29.7604,
            -95.3698,
            "mediana",
        ),
        (
            "Envíos Horizonte Latino",
            "Centro de Los Angeles",
            "Los Angeles",
            "California",
            34.0522,
            -118.2437,
            "grande",
        ),
        (
            "Agencia de Remesas La Estrella",
            "Centro de Chicago",
            "Chicago",
            "Illinois",
            41.8781,
            -87.6298,
            "pequeña",
        ),
        (
            "Envíos Camino Real",
            "Centro de Phoenix",
            "Phoenix",
            "Arizona",
            33.4484,
            -112.0740,
            "mediana",
        ),
        (
            "Remesas Palma Express",
            "Centro de Miami",
            "Miami",
            "Florida",
            25.7617,
            -80.1918,
            "grande",
        ),
        (
            "Casa de Envíos Aurora",
            "Centro de Dallas",
            "Dallas",
            "Texas",
            32.7767,
            -96.7970,
            "mediana",
        ),
        (
            "Remesas Roble y Asociados",
            "Centro de Atlanta",
            "Atlanta",
            "Georgia",
            33.7490,
            -84.3880,
            "pequeña",
        ),
        (
            "Envíos Brisa Latina",
            "Centro de Nueva York",
            "Nueva York",
            "Nueva York",
            40.7128,
            -74.0060,
            "grande",
        ),
        (
            "Centro de Remesas Denver",
            "Centro de Denver",
            "Denver",
            "Colorado",
            39.7392,
            -104.9903,
            "mediana",
        ),
        (
            "Envíos Laguna Azul",
            "Centro de Orlando",
            "Orlando",
            "Florida",
            28.5383,
            -81.3792,
            "pequeña",
        ),
    )

    for nombre, direccion, ciudad, estado, latitud, longitud, tamano in agencias:
        id_prospecto = _obtener_o_crear_prospecto(conexion, nombre, id_canal)
        cliente = conexion.execute(
            "SELECT id_cliente FROM clientes WHERE id_prospecto = ?",
            (id_prospecto,),
        ).fetchone()
        if cliente is None:
            cursor = conexion.execute(
                """
                INSERT INTO clientes (id_prospecto, fecha_conversion, tipo_cliente)
                VALUES (?, '2026-11-20', 'empresa')
                """,
                (id_prospecto,),
            )
            id_cliente: Optional[int] = int(cursor.lastrowid)
        else:
            id_cliente = int(cliente["id_cliente"])

        conexion.execute(
            """
            INSERT OR IGNORE INTO agencias (
                id_cliente, nombre, direccion, ciudad, estado,
                pais, latitud, longitud, tamano
            ) VALUES (?, ?, ?, ?, ?, 'Estados Unidos', ?, ?, ?)
            """,
            (
                id_cliente,
                nombre,
                direccion,
                ciudad,
                estado,
                latitud,
                longitud,
                tamano,
            ),
        )

    # Tasas ficticias para demostrar cálculos; no son cotizaciones vigentes.
    envios = (
        (
            "DS-0001", "Houston, Texas", "Mexico", "MXN",
            180, 17.8, 3115.18, 4.99, "2026-11-20", "2026-11-24",
            "entregado", "Remesas del Golfo",
        ),
        (
            "DS-0002", "Houston, Texas", "Guatemala", "GTQ",
            240, 7.65, 1790.18, 5.99, "2026-11-21", "2026-11-25",
            "entregado", "Remesas del Golfo",
        ),
        (
            "DS-0003", "Los Angeles, California", "El Salvador", "USD",
            125, 1.0, 120.00, 5.00, "2026-11-22", "2026-11-26",
            "entregado", "Envíos Horizonte Latino",
        ),
        (
            "DS-0004", "Los Angeles, California", "Mexico", "MXN",
            320, 17.8, 5589.38, 5.99, "2026-11-23", "2026-11-27",
            "entregado", "Envíos Horizonte Latino",
        ),
        (
            "DS-0005", "Chicago, Illinois", "Colombia", "COP",
            210, 4050.0, 830250.00, 5.00, "2026-11-24", "2026-11-30",
            "pendiente", "Agencia de Remesas La Estrella",
        ),
        (
            "DS-0006", "Phoenix, Arizona", "Honduras", "HNL",
            160, 26.2, 4047.90, 5.50, "2026-11-24", "2026-11-30",
            "pendiente", "Envíos Camino Real",
        ),
        (
            "DS-0007", "Miami, Florida", "Republica Dominicana", "DOP",
            275, 62.1, 16735.95, 5.50, "2026-11-25", "2026-12-01",
            "pendiente", "Remesas Palma Express",
        ),
        (
            "DS-0008", "Houston, Texas", "Mexico", "MXN",
            90, 17.8, 1513.00, 5.00, "2026-11-26", "2026-12-01",
            "pendiente", "Remesas del Golfo",
        ),
        (
            "DS-0009", "Miami, Florida", "Guatemala", "GTQ",
            400, 7.65, 3014.10, 6.00, "2026-11-27", "2026-12-02",
            "pendiente", "Remesas Palma Express",
        ),
        (
            "DS-0010", "Chicago, Illinois", "Colombia", "COP",
            135, 4050.0, 526500.00, 5.00, "2026-11-28", "2026-12-03",
            "pendiente", "Agencia de Remesas La Estrella",
        ),
        (
            "DS-0011", "Dallas, Texas", "Mexico", "MXN",
            220, 19.645526, 3216.67, 5.99, "2026-11-29", "2026-12-04",
            "entregado", "Casa de Envíos Aurora",
        ),
        (
            "DS-0012", "Atlanta, Georgia", "Guatemala", "GTQ",
            75, 7.653669, 529.46, 4.99, "2026-11-29", "2026-12-04",
            "pendiente", "Remesas Roble y Asociados",
        ),
        (
            "DS-0013", "Nueva York, Nueva York", "Mexico", "MXN",
            500, 19.645526, 9667.88, 6.50, "2026-11-30", "2026-12-05",
            "entregado", "Envíos Brisa Latina",
        ),
        (
            "DS-0014", "Denver, Colorado", "Colombia", "COP",
            180, 3511.605373, 617240.14, 5.50, "2026-11-30", "2026-12-06",
            "pendiente", "Centro de Remesas Denver",
        ),
        (
            "DS-0015", "Orlando, Florida", "Republica Dominicana", "DOP",
            65, 60.522289, 3626.34, 4.99, "2026-12-01", "2026-12-07",
            "pendiente", "Envíos Laguna Azul",
        ),
    )

    for envio in envios:
        (
            folio,
            origen,
            pais_destino,
            moneda,
            monto_usd,
            tipo_cambio,
            monto_destino,
            comision,
            fecha_envio,
            entrega,
            estatus,
            nombre_agencia,
        ) = envio
        id_agencia = conexion.execute(
            "SELECT id_agencia FROM agencias WHERE nombre = ?",
            (nombre_agencia,),
        ).fetchone()["id_agencia"]
        conexion.execute(
            """
            INSERT OR IGNORE INTO envios (
                folio, id_agencia, origen_eeuu, pais_destino, moneda_destino,
                monto_usd, tipo_cambio, monto_destino, comision,
                fecha_envio, fecha_entrega_estimada, estatus
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                folio,
                id_agencia,
                origen,
                pais_destino,
                moneda,
                monto_usd,
                tipo_cambio,
                monto_destino,
                comision,
                fecha_envio,
                entrega,
                estatus,
            ),
        )

    _sembrar_agencias_demo(conexion, id_canal)


def registrar_llamada_api(
    conexion: sqlite3.Connection,
    api: str,
    estado: str,
    detalle: Optional[str] = None,
) -> None:
    """Registra el resultado de una llamada; estado debe ser correcto o error."""
    if estado not in {"correcto", "error"}:
        raise ValueError("El estado de API debe ser 'correcto' o 'error'.")
    conexion.execute(
        "INSERT INTO log_api (api, estado, detalle) VALUES (?, ?, ?)",
        (api, estado, detalle),
    )


def listar_agencias(solo_activas: bool = True) -> list[sqlite3.Row]:
    """Consulta agencias para alimentar tablas y mapas."""
    conexion = conectar()
    try:
        condicion = "WHERE activo = 1" if solo_activas else ""
        return conexion.execute(
            f"""
            SELECT id_agencia, nombre, direccion, ciudad, estado, pais,
                   latitud, longitud, tamano, activo, fecha_alta
            FROM agencias
            {condicion}
            ORDER BY nombre
            """
        ).fetchall()
    finally:
        conexion.close()


def obtener_agencia(id_agencia: int) -> Optional[sqlite3.Row]:
    """Obtiene una agencia por identificador."""
    conexion = conectar()
    try:
        return conexion.execute(
            "SELECT * FROM agencias WHERE id_agencia = ?",
            (id_agencia,),
        ).fetchone()
    finally:
        conexion.close()


def crear_agencia(
    nombre: str,
    direccion: str,
    ciudad: str,
    estado: str,
    tamano: str,
    latitud: Optional[float] = None,
    longitud: Optional[float] = None,
) -> int:
    """Crea una agencia ficticia o real con datos validados."""
    if not nombre.strip() or not direccion.strip():
        raise ValueError("Nombre y dirección son obligatorios.")
    if tamano not in {"pequeña", "mediana", "grande"}:
        raise ValueError("Tamaño no válido.")
    if (latitud is None) != (longitud is None):
        raise ValueError("Debes proporcionar latitud y longitud juntas.")

    conexion = conectar()
    try:
        cursor = conexion.execute(
            """
            INSERT INTO agencias (
                nombre, direccion, ciudad, estado, pais,
                latitud, longitud, tamano
            ) VALUES (?, ?, ?, ?, 'Estados Unidos', ?, ?, ?)
            """,
            (
                nombre.strip(),
                direccion.strip(),
                ciudad.strip(),
                estado.strip(),
                latitud,
                longitud,
                tamano,
            ),
        )
        conexion.commit()
        return int(cursor.lastrowid)
    finally:
        conexion.close()


def actualizar_agencia(
    id_agencia: int,
    nombre: str,
    direccion: str,
    ciudad: str,
    estado: str,
    tamano: str,
    latitud: Optional[float],
    longitud: Optional[float],
    activo: int = 1,
) -> None:
    """Actualiza todos los campos editables de una agencia."""
    if tamano not in {"pequeña", "mediana", "grande"}:
        raise ValueError("Tamaño no válido.")
    conexion = conectar()
    try:
        conexion.execute(
            """
            UPDATE agencias
            SET nombre = ?, direccion = ?, ciudad = ?, estado = ?,
                latitud = ?, longitud = ?, tamano = ?, activo = ?
            WHERE id_agencia = ?
            """,
            (
                nombre.strip(),
                direccion.strip(),
                ciudad.strip(),
                estado.strip(),
                latitud,
                longitud,
                tamano,
                activo,
                id_agencia,
            ),
        )
        conexion.commit()
    finally:
        conexion.close()


def eliminar_agencia(id_agencia: int) -> str:
    """Elimina físicamente si no tiene envíos; conserva historia si sí los tiene."""
    conexion = conectar()
    try:
        tiene_envios = conexion.execute(
            "SELECT 1 FROM envios WHERE id_agencia = ? LIMIT 1",
            (id_agencia,),
        ).fetchone()
        if tiene_envios:
            conexion.execute(
                "UPDATE agencias SET activo = 0 WHERE id_agencia = ?",
                (id_agencia,),
            )
            conexion.commit()
            return "La agencia tiene envíos; fue dada de baja."

        conexion.execute(
            "DELETE FROM agencias WHERE id_agencia = ?",
            (id_agencia,),
        )
        conexion.commit()
        return "Agencia eliminada físicamente."
    finally:
        conexion.close()


def crear_envio(
    folio: str,
    id_agencia: int,
    origen_eeuu: str,
    pais_destino: str,
    moneda_destino: str,
    monto_usd: float,
    tipo_cambio: float,
    monto_destino: float,
    comision: float,
    fecha_envio: str,
    fecha_entrega_estimada: Optional[str],
    estatus: str = "pendiente",
) -> int:
    """Registra un envío validando la agencia y los valores de cotización."""
    if monto_usd <= 0 or tipo_cambio <= 0:
        raise ValueError("Monto y tipo de cambio deben ser positivos.")
    if comision < 0 or comision > monto_usd:
        raise ValueError("La comisión debe estar entre cero y el monto.")
    if estatus not in {"pendiente", "entregado", "cancelado"}:
        raise ValueError("Estado de envío no válido.")

    conexion = conectar()
    try:
        existe = conexion.execute(
            "SELECT 1 FROM agencias WHERE id_agencia = ?",
            (id_agencia,),
        ).fetchone()
        if not existe:
            raise ValueError("La agencia seleccionada no existe.")

        cursor = conexion.execute(
            """
            INSERT INTO envios (
                folio, id_agencia, origen_eeuu, pais_destino,
                moneda_destino, monto_usd, tipo_cambio, monto_destino,
                comision, fecha_envio, fecha_entrega_estimada, estatus
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                folio.strip(),
                id_agencia,
                origen_eeuu.strip(),
                pais_destino,
                moneda_destino,
                round(monto_usd, 2),
                round(tipo_cambio, 8),
                round(monto_destino, 2),
                round(comision, 2),
                fecha_envio,
                fecha_entrega_estimada,
                estatus,
            ),
        )
        conexion.commit()
        return int(cursor.lastrowid)
    finally:
        conexion.close()


def actualizar_estado_envio(id_envio: int, estatus: str) -> None:
    """Actualiza el estado operativo de un envío."""
    if estatus not in {"pendiente", "entregado", "cancelado"}:
        raise ValueError("Estado de envío no válido.")
    conexion = conectar()
    try:
        conexion.execute(
            "UPDATE envios SET estatus = ? WHERE id_envio = ?",
            (estatus, id_envio),
        )
        conexion.commit()
    finally:
        conexion.close()


def listar_envios() -> list[sqlite3.Row]:
    """Consulta envíos con el nombre de la agencia para reportes."""
    conexion = conectar()
    try:
        return conexion.execute(
            """
            SELECT e.*, a.nombre AS agencia
            FROM envios e
            JOIN agencias a ON a.id_agencia = e.id_agencia
            ORDER BY e.fecha_envio DESC, e.id_envio DESC
            """
        ).fetchall()
    finally:
        conexion.close()


def estadisticas_envios() -> dict:
    """Resume volumen, comisión y número de envíos por estado."""
    conexion = conectar()
    try:
        general = conexion.execute(
            """
            SELECT COUNT(*) AS cantidad,
                   COALESCE(SUM(monto_usd), 0) AS monto,
                   COALESCE(SUM(comision), 0) AS comisiones
            FROM envios
            WHERE estatus != 'cancelado'
            """
        ).fetchone()
        por_agencia = conexion.execute(
            """
            SELECT a.nombre AS agencia,
                   COUNT(e.id_envio) AS envios,
                   COALESCE(SUM(e.monto_usd), 0) AS monto_usd
            FROM agencias a
            LEFT JOIN envios e
              ON e.id_agencia = a.id_agencia
             AND e.estatus != 'cancelado'
            GROUP BY a.id_agencia, a.nombre
            ORDER BY monto_usd DESC
            """
        ).fetchall()
        por_corredor = conexion.execute(
            """
            SELECT pais_destino,
                   moneda_destino,
                   COUNT(*) AS envios,
                   COALESCE(SUM(monto_usd), 0) AS monto_usd
            FROM envios
            WHERE estatus != 'cancelado'
            GROUP BY pais_destino, moneda_destino
            ORDER BY monto_usd DESC
            """
        ).fetchall()
        return {
            "general": dict(general),
            "por_agencia": [dict(fila) for fila in por_agencia],
            "por_corredor": [dict(fila) for fila in por_corredor],
        }
    finally:
        conexion.close()


def inicializar_bd(
    ruta: PathLike = DB_PATH,
    incluir_datos_ejemplo: bool = True,
) -> Path:
    """Crea o actualiza el esquema, y opcionalmente carga datos repetibles."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)

    conexion = conectar(ruta)
    try:
        with conexion:
            _crear_esquema(conexion)
            _migrar_nombres_agencias_demo(conexion)
            if incluir_datos_ejemplo:
                _sembrar_datos_ejemplo(conexion)
    finally:
        conexion.close()

    return ruta


if __name__ == "__main__":
    print(f"Base DollarSend lista: {inicializar_bd()}")
