# Registro de decisiones

## 2026-12-07 · Empezar de cero con SemEval-2016 en español
- **Decisión:** no reutilizar código previo; usar SemEval-2016 Tarea 5 (restaurantes, español) como datos etiquetados.
- **Por qué:** no hay un conjunto público de reseñas de Google Maps etiquetado por aspecto y polaridad. SemEval tiene
  reseñas reales de restaurantes con etiquetas humanas, que sirven para entrenar y para medir el MAE contra una
  referencia humana.
- **Consecuencia:** la demo muestra restaurantes de SemEval y deja pegar texto o subir un CSV con reseñas de
  Google Maps copiadas a mano. No se hace scraping de Google Maps.

## 2026-12-07 · Cinco aspectos
- **Decisión:** agrupar las 12 categorías de SemEval en Comida, Servicio, Precio, Ambiente (incluye ubicación) y General.
- **Por qué:** son los aspectos de la descriptiva y cada uno tiene suficientes ejemplos (Precio, el más chico, 245).

## 2026-12-07 · Solo BiLSTM con atención (pedido por el equipo)
- **Decisión:** detector y clasificador son BiLSTM con atención aditiva entrenadas desde cero; sin transformers ni
  embeddings preentrenados.
- **Por qué:** es el tema del curso y la atención permite mostrar en qué palabras se fija el modelo.
- **Costo conocido:** con unas 2 000 oraciones, una red desde cero rinde parecido a una línea base TF-IDF.
  Se reporta la comparación tal cual.

## 2026-12-07 · Calificación 1 a 5 como valor esperado
- **Decisión:** puntaje = 1·P(negativo) + 3·P(neutral) + 5·P(positivo).
- **Por qué:** SemEval solo tiene tres polaridades. El valor esperado da una escala continua y deja en medio las
  opiniones dudosas en vez de forzarlas a un extremo.

## 2026-12-07 · Pesos de agregación
- **Decisión:** peso de una reseña para un aspecto = menciones × (1 + ln(1 + palabras)).
- **Por qué:** la descriptiva pide ponderar por menciones y longitud. El logaritmo evita que una sola reseña
  muy larga domine el promedio.

## 2026-12-07 · Guardar solo pesos
- **Decisión:** guardar `.weights.h5` y reconstruir la arquitectura con `FabricaModelos` y `configuracion.json`.
- **Por qué:** la capa `Lambda` y la capa de atención propia dan problemas al serializar el modelo completo en Keras 3.

## 2026-12-07 · Hiperparámetros elegidos solo con validación
- **Decisión:** 12 % de las reseñas de entrenamiento (separadas por reseña) forman la validación. `scripts/buscarHiperparametros.py`
  prueba 8 configuraciones con 2 semillas y elige la de mejor promedio de F1 micro del detector, exactitud y F1
  macro del sentimiento en validación. Prueba se usa una sola vez al final.
- **Por qué:** elegir con el conjunto de prueba inflaría las métricas reportadas.

## 2026-12-07 · Aumento de datos por concatenación
- **Decisión:** generar oraciones sintéticas uniendo dos oraciones de entrenamiento con un solo aspecto cada una
  (aspectos distintos) con conectores como «, pero » o « y ». Cada mitad conserva su etiqueta. Solo en entrenamiento.
- **Por qué:** en el primer entrenamiento el modelo fallaba justo en el ejemplo de la descriptiva («Me gustó la
  comida, pero el servicio fue pésimo»): casi no hay oraciones con dos aspectos de polaridad opuesta y el modelo no
  aprendía a separar a qué aspecto se refiere cada opinión.
- **Se acepta o no según validación:** entra en la búsqueda de hiperparámetros como una configuración más.
- **Resultado:** ganó `raiz6Aumento1500Regularizado` (palabras recortadas a 6 letras, 1 500 sintéticas, dropout
  0.4/0.5 y L2 1e-5) con criterio 0.730 contra 0.721 de la base. La diferencia es pequeña frente al ruido de una
  validación de 250 oraciones; se adopta porque no empeora nada y ayuda al detector.

## 2026-12-07 · División en cláusulas de contraste al calificar
- **Decisión:** si una oración tiene «pero», «aunque», «sin embargo», «no obstante» o «mientras que», se parte en
  cláusulas; cada aspecto detectado se califica con la cláusula donde el detector le da más probabilidad.
- **Por qué:** aun con el aumento de datos, el ejemplo de la descriptiva seguía dando Comida 2.0. En validación,
  con los aspectos reales, la exactitud del sentimiento pasó de 78.4 % a 79.4 % y el F1 macro de 0.586 a 0.624, así
  que `scripts/entrenar.py` la activa automáticamente (`dividirClausulas` en `modelos/configuracion.json`).
- **Resultado en prueba (reportado una sola vez):** exactitud 78.3 %, F1 macro 0.582, MAE por restaurante 0.56.
  El sentimiento sigue por debajo de la línea base TF-IDF (82.1 %); se reporta tal cual.
- **Límite conocido:** falla cuando el aspecto contrario no se nombra en su cláusula, por ejemplo «La comida
  estaba fría aunque el mesero fue muy amable» da Comida neutral y Servicio negativo.
