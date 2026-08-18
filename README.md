# SIG-LOG: Sistema Integral de Gestion Logistica

Proyecto en Python para administrar y analizar información de una empresa de
transporte y distribución. Usa MongoDB como base de datos, Pandas como motor de
DataFrames, HTML/CSS como interfaz web y Scikit-learn para Machine Learning.

## Modulos incluidos

- Clientes
- Vehículos
- Operadores
- Rutas
- Entregas
- Combustible
- Mantenimiento
- Usuarios y roles de acceso
- Reportes y análisis

## Tecnologias

- Python
- MongoDB
- Flask para servir las paginas HTML desde Python
- PyMongo
- Pandas y NumPy
- Matplotlib y Seaborn
- Scikit-learn
- ReportLab para exportar reportes PDF
- JavaScript local para gráficas interactivas en HTML

## Instalación

Desde PowerShell, dentro de la carpeta del proyecto:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Configurar MongoDB

Opcion local:

```text
MONGO_URI=mongodb://localhost:27017/
MONGO_DB_NAME=sig_log
SECRET_KEY=cambia_esta_clave_en_produccion
```

Opcion MongoDB Atlas:

```text
MONGO_URI=mongodb+srv://usuario:password@cluster.mongodb.net/?retryWrites=true&w=majority
MONGO_DB_NAME=sig_log
SECRET_KEY=cambia_esta_clave_en_produccion
```

Copia `.env.example` como `.env` y ajusta la cadena si usas Atlas.

## Crear base de datos y cargar datos

El script crea las colecciones de MongoDB y carga datos de ejemplo para que el
sistema funcione desde el inicio.

```powershell
python -m siglog.seed_mongo --drop --entregas 450
```

Colecciones creadas:

- `clientes`
- `vehiculos`
- `operadores`
- `rutas`
- `entregas`
- `combustible`
- `mantenimiento`
- `usuarios`

Usuarios demo creados por el seed:

- `admin` / `admin123`: acceso completo, captura, consulta, eliminación, reportes y PDF.
- `analista` / `analisis123`: inicio, reportes, metodologías y exportación PDF.
- `capturista` / `captura123`: inicio, captura y consulta de módulos administrativos.

## Ejecutar la interfaz

```powershell
python app.py
```

Después abre:

```text
http://127.0.0.1:5000
```

## Cómo cumple la actividad

### Caso de estudio

SIG-LOG centraliza datos que normalmente estarían dispersos en archivos o
sistemas separados. Permite consultar rutas usadas, costos por vehículo,
entregas por operador, causas de retraso, consumo de combustible y vehículos que
requieren mantenimiento.

### Objetivo general

El sistema administra información logística y genera conocimiento para apoyar la
toma de decisiones: demanda de servicios, horarios de saturación, frecuencia de
rutas, retrasos, costos y predicciones.

### Cinco unidades aplicadas

1. **CRISP-DM**: comprensión del negocio, datos, preparación, modelado,
   evaluación y despliegue.
2. **KDD**: selección, preprocesamiento, transformación, minería de datos e
   interpretación de patrones.
3. **ETL / ELT**: extracción desde MongoDB, transformación con Pandas y carga al
   módulo de análisis. También se almacenan datos crudos y se transforman bajo
   demanda.
4. **Machine Learning**:
   - Regresión lineal para consumo de combustible.
   - Regresión múltiple para estimar retrasos.
   - Clasificación para predecir si una entrega llegará tarde.
   - PCA y KMeans para encontrar rutas similares.
5. **Evaluación y visualización**:
   - MAE, MSE, RMSE y R2.
   - Accuracy, precision, recall, F1 y matriz de confusión.
   - Inercia, método del codo e índice de silueta.
   - Gráficas de barras, línea, pastel, dispersión, matriz y PCA.

## Estructura del proyecto

```text
app.py            Servidor web en Python
templates/        Paginas HTML
static/           Estilos CSS
siglog/
  analysis.py     ETL, DataFrames, reportes y modelos
  auth.py         Usuarios iniciales y roles
  charts.py       Gráficas con Matplotlib/Seaborn
  config.py       Variables de entorno
  database.py     Conexión e índices de MongoDB
  report_pdf.py   Exportación PDF del análisis
  seed_mongo.py   Script para crear colecciones y datos
```

## Preguntas que responde

- Qué rutas son más utilizadas.
- Qué vehículos generan mayores costos.
- Qué operadores realizan más entregas.
- Qué rutas presentan mayores retrasos.
- Qué vehículos consumen más combustible.
- Cuáles son las causas principales de retraso.
- Qué vehículos requieren mantenimiento.
- Si es posible predecir si una entrega llegara tarde.
- Si se pueden identificar grupos de rutas similares.
- Actualizar gráficas desde la pantalla de reportes leyendo los datos reales de MongoDB, sin insertar datos de prueba desde esa vista.
