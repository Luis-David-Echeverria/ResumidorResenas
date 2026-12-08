# Resumidor de Reseñas

Lee reseñas de restaurantes en español y resume qué opina la gente de la **comida**, el **servicio**, el
**precio**, el **ambiente** y la **experiencia general**, con una calificación de 1 a 5 para cada aspecto.
Usa dos redes **BiLSTM con atención** entrenadas desde cero, y la interfaz muestra en qué palabras se fijó el modelo.

Proyecto final de *Redes Neuronales y Aprendizaje Profundo*, ESCOM-IPN.
Equipo: Calva Guzmán Alan Alexis, Martínez Meneses Monserrat Alejandra y Echeverría Pérez Luis David.

![Interfaz del resumidor](docs/captura.png)

Para abrir un restaurante directamente: http://localhost:8000/?ejemplo=Barceloneta

## Qué hace
- **Analizar lugar**: elige un restaurante de ejemplo, pega reseñas (una por línea) o sube un CSV. Devuelve una
  frase de resumen, la calificación global, una tarjeta por aspecto con su distribución de opiniones y citas, y el
  desglose oración por oración. Al hacer clic en una etiqueta se ve la atención del modelo sobre el texto.
- **Probar una frase**: muestra la probabilidad de cada aspecto contra su umbral, la polaridad y las dos atenciones
  (la del detector y la del clasificador de sentimiento).
- **Cómo funciona** y **Resultados**: arquitectura, metodología CRISP-DM y métricas reales en el conjunto de prueba.

## Cómo ejecutarlo
Requiere Python 3.10 o superior. En PowerShell, desde esta carpeta:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
.\scripts\iniciar.ps1
```

Se abre http://localhost:8000. Los modelos entrenados ya vienen en `modelos/`, así que no hace falta entrenar.

Para reentrenar desde cero:

```powershell
python scripts/descargarDatos.py
$env:PYTHONPATH="src;scripts"; python scripts/buscarHiperparametros.py
$env:PYTHONPATH="src"; python scripts/entrenar.py
```

Pruebas y linter: `python -m pytest` y `ruff check .`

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
app/            API FastAPI (servidor.py) e interfaz web (static/)
src/resumidor/  preprocesamiento, carga de SemEval, modelos, analizador y agregación
scripts/        descarga de datos, búsqueda de hiperparámetros, entrenamiento y arranque
modelos/        pesos entrenados, vocabulario y configuración
resultados/     métricas, búsqueda de hiperparámetros y curvas de entrenamiento
datos/          crudos (ignorados en git) y ejemplos procesados para la demo
docs/           descripción del proyecto y registro de decisiones
tests/          pruebas con pytest
```

## Estado
Versión 1.0 lista para la presentación. Limitaciones conocidas:
- Entrenado con unas 2 000 oraciones de restaurantes de España; el español de México y otros giros pueden fallar.
- La clase neutral casi no aparece en los datos y es la que peor se clasifica.
- Los ejemplos de la demo son reseñas de SemEval, no de Google Maps; para reseñas de Google Maps se pegan a mano o
  se sube un CSV.

## Datos
SemEval-2016 Task 5 (Pontiki et al., 2016), restaurantes en español, descargado del espejo
`hienbm/SemEval-2016` de Hugging Face. Uso académico.
