# Resumidor de Reseñas

Lee reseñas de restaurantes en español y resume qué opina la gente de la **comida**, el **servicio**, el
**precio**, el **ambiente** y la **experiencia general**, con una calificación de 1 a 5 para cada aspecto.
Usa dos redes **BiLSTM con atención** entrenadas desde cero, y la interfaz muestra en qué palabras se fijó cada red.

Proyecto final de *Redes Neuronales y Aprendizaje Profundo*, ESCOM-IPN.
Equipo: Calva Guzmán Alan Alexis, Martínez Meneses Monserrat Alejandra y Echeverría Pérez Luis David.

**Demo en línea:** https://resumidor-resenas.onrender.com (servidor gratuito; la primera carga puede tardar un minuto).
**Manual de usuario:** [docs/manualDeUsuario.md](docs/manualDeUsuario.md) · [PDF](docs/manualDeUsuario.pdf)

[![Desplegar en Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Luis-David-Echeverria/ResumidorResenas)

![Interfaz del resumidor](docs/captura.png)

## Qué hace
- **Analizar**: elige un restaurante de ejemplo, pega reseñas (una por línea) o sube un CSV. Devuelve una frase de
  resumen, la calificación global, una tarjeta por aspecto con su distribución de opiniones y citas, y el desglose
  oración por oración. Al hacer clic en una etiqueta se ve la atención del modelo sobre el texto.
- **Probar una frase**: probabilidad de cada aspecto contra su umbral, polaridad y las dos atenciones (la del
  detector y la del clasificador de sentimiento).
- **Cómo funciona** y **Resultados**: arquitectura, metodología CRISP-DM y métricas reales en el conjunto de prueba.

Enlaces directos: `/?ejemplo=Barceloneta` abre un restaurante y `/?vista=frase&frase=texto` analiza una frase.

## Cómo ejecutarlo
Requiere Python 3.10 o más reciente (probado con 3.12 y 3.14). En PowerShell, desde esta carpeta:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m resumidor
```

Se abre http://localhost:8000. La aplicación solo depende de NumPy, FastAPI y uvicorn: la red corre en NumPy con
los pesos exportados de Keras que ya vienen en `modelos/pesos.npz`, así que no hace falta TensorFlow ni entrenar.

Para desarrollar, reentrenar o generar el manual:

```powershell
pip install -r requirements-desarrollo.txt
python scripts/descargarDatos.py
python scripts/buscarHiperparametros.py   # opcional, unos 10 min
python scripts/entrenar.py                # entrena, evalúa y exporta modelos/pesos.npz
python -m pytest
ruff check .
```

## Resultados (conjunto de prueba de SemEval-2016)
| Módulo | Métrica | BiLSTM con atención | Línea base |
|---|---|---|---|
| Detector de aspectos (881 oraciones) | F1 micro | 74.1 % | 74.3 % (TF-IDF + regresión logística) |
| | F1 macro | **75.6 %** | 75.1 % |
| Sentimiento por aspecto (924 opiniones) | Exactitud | 78.3 % | **82.1 %** (TF-IDF) · 70.1 % (siempre positivo) |
| | F1 macro | 58.2 % | **62.9 %** |
| Calificación por restaurante (21 lugares) | MAE en escala 1 a 5 | **0.56** | 0.94 (promedio de entrenamiento) |

Lectura honesta: el detector empata con la línea base clásica y la agregación por restaurante la mejora con
claridad, pero el clasificador de sentimiento queda por debajo de TF-IDF. Con unas 2 000 oraciones, una red
entrenada desde cero no supera a un modelo lineal; la ventaja de la BiLSTM aquí es la atención (se puede ver por qué
decide) y la separación de opiniones contrarias dentro de una misma oración. Detalle en `resultados/metricas.json`,
`resultados/busquedaHiperparametros.json` y `docs/decisiones.md`.

## Estructura
```
src/resumidor/   paquete: preprocesamiento, modelos Keras, inferencia en NumPy, analizador, agregación, API y web
scripts/         descarga de datos, búsqueda de hiperparámetros, entrenamiento, exportación de pesos y manual
modelos/         pesos (Keras y NumPy), vocabulario y configuración
resultados/      métricas, búsqueda de hiperparámetros y curvas de entrenamiento
datos/           crudos (ignorados en git) y ejemplos procesados para la demo
docs/            descripción, registro de decisiones, manual de usuario y CSV de ejemplo
tests/           pruebas con pytest
render.yaml      despliegue en Render
```

## Estado
Versión 1.0. Limitaciones conocidas:
- Entrenado con unas 2 000 oraciones de restaurantes de España; el español de México y otros giros pueden fallar.
- La clase neutral casi no aparece en los datos y es la que peor se clasifica.
- Los ejemplos de la demo son reseñas de SemEval, no de Google Maps; para reseñas de Google Maps se pegan a mano o
  se sube un CSV.

## Datos
SemEval-2016 Task 5 (Pontiki et al., 2016), restaurantes en español, descargado del espejo
`hienbm/SemEval-2016` de Hugging Face. Uso académico.
