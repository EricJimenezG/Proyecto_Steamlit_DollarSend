# DollarSend

Aplicación académica en Python y Streamlit para simular agencias y envíos de
remesas desde Estados Unidos hacia Latinoamérica.

## Requisitos

- Windows 10/11 o sistema compatible.
- Python 3.10 o superior.
- Conexión a Internet para las APIs.

## Instalación

Desde la carpeta del proyecto:

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .streamlit\secrets.toml.example .streamlit\secrets.toml
.\venv\Scripts\python.exe -m dollarsend.db
.\venv\Scripts\python.exe -m streamlit run app.py
```

Abre `http://localhost:8501`. En `.streamlit/secrets.toml`, reemplaza el
correo de ejemplo por un identificador propio para Nominatim:

```toml
NOMINATIM_USER_AGENT = "DollarSend-Academico/1.0 (tu-correo@ejemplo.edu)"
```

No publiques ni comprimas `secrets.toml`.

### Solución de problemas

Si aparece `ModuleNotFoundError: No module named 'folium'`, instala las
dependencias en el mismo entorno de Python con el que ejecutas Streamlit:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m streamlit run app.py
```

Estos comandos usan el Python del entorno virtual directamente, sin ejecutar
`Activate.ps1` ni cambiar la política de ejecución de PowerShell. Si aún no
creaste el entorno virtual, ejecuta primero `python -m venv venv`.
`folium` y `streamlit-folium` ya están declarados en `requirements.txt`.

## Estructura

```text
app.py
pages/
  1_Agencias.py
  2_Envios.py
  3_Predicciones.py
dollarsend/
  db.py
  ml.py
  services/
    geo.py
    divisas.py
    remesas_bm.py
    feriados.py
  data/
    dollarsend.db
.streamlit/
  secrets.toml.example
requirements.txt
README.md
```

## Módulos

- Inicio: resumen y estado de las APIs.
- Agencias: CRUD, geocodificación Nominatim, mapa y agencia más cercana.
- Envíos: cotización, registro, festivos, historial y estadísticas.
- Predicciones: clasificación de potencial con regresión logística, línea base,
  matriz de confusión, reporte por clase, coeficientes e incertidumbre.

La interfaz usa un tema claro con acentos verdes, configurado en
`.streamlit/config.toml`. La página de inicio funciona como menú principal e
incluye el resumen de agencias y envíos, accesos a los módulos y estado de las
APIs.

## Perfiles de demostración

- Administrador: acceso a todos los módulos y acciones.
- Ejecutivo de captación: administración de agencias.
- Encargado de agencia: cotización, registro, seguimiento y reportes de envíos.
- Analista: predicciones y reportes de envíos en modo de solo lectura.

Los perfiles solo muestran permisos de interfaz para fines académicos; no hay
autenticación ni asignación de encargados a una agencia específica. No deben
considerarse controles de seguridad para datos reales.

## APIs

- Nominatim: geocodificación directa e inversa, caché de 24 horas y máximo
  aproximado de una consulta por segundo.
- ExchangeRate-API: tipo USD, caché de seis horas y atribución visible.
- Banco Mundial: indicador `BX.TRF.PWKR.CD.DT`, datos anuales y licencia
  CC BY 4.0 citada en la interfaz.
- Nager.Date: v3 probada para calcular días hábiles. Durante la implementación
  la v4 mostró rutas públicas con 404; la migración debe completarse antes
  del 31 de enero de 2027.

Las llamadas tienen timeout y caché. Ante un fallo se muestra respaldo o
mensaje claro, sin detener la aplicación. Los resultados quedan registrados
en `log_api`.

## Datos ficticios

La base incluye 100 agencias de demostración con nombres comerciales ficticios
y sus envíos, generados de forma determinista para probar el modelo y las
pantallas. Son datos sintéticos, no observaciones reales ni una validación de
la capacidad predictiva. Las tasas históricas mostradas no son cotizaciones
vigentes. La aplicación no mueve dinero real, no usa bancos ni verifica
identidades.

## Prueba básica

```powershell
python -m compileall -q app.py pages dollarsend
python -m dollarsend.db
python -m streamlit run app.py
```
