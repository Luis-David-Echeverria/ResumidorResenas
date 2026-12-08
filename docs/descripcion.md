# Descripción del proyecto

## Problema
Un restaurante en Google Maps puede tener cientos de reseñas. Leerlas todas para saber si la comida es buena
pero el servicio lento toma mucho tiempo. La calificación de estrellas tampoco ayuda: un 3 no dice qué falló.

## Objetivo
Construir un sistema que lea reseñas en español y entregue, por establecimiento:
1. Qué aspectos se mencionan (comida, servicio, precio, ambiente o experiencia general).
2. Una calificación de 1 a 5 para cada aspecto.
3. Un resumen en una frase con lo mejor y lo peor valorado.

Ejemplo de la descriptiva: «Me gustó la comida, pero el servicio fue pésimo» → Comida 5/5, Servicio 2/5.
También deben captarse aspectos implícitos: «tardaron mucho» habla del servicio sin nombrarlo.

## Enfoque: análisis de sentimiento basado en aspectos (ABSA)
Tres módulos encadenados:
1. **Detector de aspectos** (multietiqueta): Embedding → BiLSTM → una capa de atención aditiva por aspecto → sigmoide.
   El umbral de cada aspecto se elige en validación.
2. **Clasificador de sentimiento por aspecto** (estilo ATAE-LSTM): el vector del aspecto se concatena a cada
   palabra, una BiLSTM recorre la oración y una atención consultada por el aspecto elige las palabras relevantes.
   Salida: P(negativo), P(neutral) y P(positivo). Si la oración tiene un conector de contraste («pero», «aunque»…),
   cada aspecto se califica con la cláusula donde el detector lo ubica.
3. **Agregación**: la calificación de cada opinión es el valor esperado 1·P(neg) + 3·P(neu) + 5·P(pos). Por lugar,
   cada reseña pesa `menciones × (1 + ln(1 + número de palabras))` y se promedia.

## Datos
SemEval-2016 Tarea 5, subtarea 1, restaurantes en español: 2 070 oraciones de entrenamiento (627 reseñas,
36 restaurantes) y 881 de prueba (268 reseñas, 34 restaurantes), etiquetadas a mano con categoría y polaridad.
Las 12 categorías originales se agrupan en 5 aspectos (ver `src/resumidor/datos.py`).

## Metodología CRISP-DM
1. Comprensión del negocio: resumir reseñas por aspecto.
2. Comprensión de los datos: conteos por aspecto y polaridad (la clase neutral es menos del 5 %).
3. Preparación: limpieza, agrupación de categorías, descarte de opiniones en conflicto para el sentimiento.
4. Modelado: dos BiLSTM con atención entrenadas desde cero, parada temprana y pesos por clase.
5. Evaluación: precisión, recall y F1 por módulo contra una línea base TF-IDF; MAE de la calificación agregada
   por restaurante contra la referencia humana.
6. Despliegue: API FastAPI e interfaz web.

## Evaluación
- Detector: precisión, recall y F1 por aspecto; F1 micro y macro.
- Sentimiento: exactitud, F1 macro, matriz de confusión; comparado con TF-IDF + regresión logística y con la clase
  mayoritaria.
- Agregación: MAE entre la calificación estimada y la calculada con las etiquetas humanas, en restaurantes de
  prueba con al menos 3 reseñas; comparado con usar el promedio de entrenamiento de cada aspecto.

Los números actuales están en `resultados/metricas.json` y en la pestaña «Resultados» de la interfaz.
