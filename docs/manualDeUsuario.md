# Manual de usuario · Resumidor de Reseñas

> Redes Neuronales y Aprendizaje Profundo · ESCOM-IPN · Calva Guzmán Alan Alexis, Martínez Meneses Monserrat Alejandra y Echeverría Pérez Luis David

El Resumidor de Reseñas lee reseñas de restaurantes en español y dice qué opina la gente de la **comida**, el **servicio**, el **precio**, el **ambiente** y la **experiencia general**, con una calificación de 1 a 5 para cada aspecto. Por dentro usa dos redes BiLSTM con atención entrenadas desde cero con SemEval-2016, y la interfaz muestra en qué palabras se fijó cada red.

![Pantalla de inicio](imagenes/inicio.png)

Hay dos formas de usarlo: abrir la demo en línea o instalarlo en una computadora. Las dos muestran exactamente la misma aplicación.

## 1. Usar la demo en línea

Abre **https://resumidor-resenas.onrender.com** en cualquier navegador. No hay que instalar nada.

La demo está en un servidor gratuito que se duerme cuando nadie la usa, así que la primera carga puede tardar hasta un minuto. Después responde al instante.

## 2. Instalar en una computadora

### Requisitos
- Windows 10 u 11 (también funciona en macOS y Linux; los comandos cambian poco y se indican al final de esta sección).
- Python 3.10 o más reciente (probado con 3.12 y 3.14). Para saber si ya está instalado, abre PowerShell y escribe `python --version`. Si no aparece una versión, descárgalo de https://www.python.org/downloads/ y, al instalarlo, marca la casilla **Add python.exe to PATH**.
- Unos 300 MB libres en disco e internet solo durante la instalación. No necesita tarjeta gráfica.

### Paso 1. Obtener el código
Opción A, sin Git: entra a **https://github.com/Luis-David-Echeverria/ResumidorResenas**, pulsa el botón verde **Code** y luego **Download ZIP**. Descomprime el archivo donde quieras, por ejemplo en el Escritorio. Queda una carpeta llamada `ResumidorResenas-main`.

Opción B, con Git:

```
git clone https://github.com/Luis-David-Echeverria/ResumidorResenas.git
```

Los modelos ya entrenados vienen dentro de la carpeta `modelos/`, así que no hace falta entrenar nada.

### Paso 2. Abrir PowerShell en la carpeta del proyecto
Abre la carpeta del proyecto en el Explorador de archivos (la que contiene `README.md` y `requirements.txt`), haz clic en la barra de direcciones, escribe `powershell` y pulsa Enter. Se abre una ventana azul o negra ya situada en esa carpeta.

### Paso 3. Instalar
Copia y pega estas tres líneas, una por una, y espera a que cada una termine:

```
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

La primera crea un entorno de Python solo para este proyecto, la segunda lo activa (aparece `(.venv)` al inicio de la línea) y la tercera descarga las cuatro librerías que usa la aplicación. Tarda entre uno y tres minutos según la conexión.

### Paso 4. Arrancar
```
python -m resumidor
```

Al cabo de unos segundos se abre el navegador en **http://localhost:8000** con la aplicación lista. Si no se abre solo, escribe esa dirección en el navegador. La ventana de PowerShell debe quedarse abierta mientras se usa la aplicación; para detenerla pulsa `Ctrl+C` en esa ventana o ciérrala.

Las siguientes veces solo hacen falta los pasos 2 y 4 (con la línea `.\.venv\Scripts\Activate.ps1` antes de arrancar).

### En macOS o Linux
Los mismos pasos desde una terminal, en la carpeta del proyecto:

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m resumidor
```

---

## 3. Cómo se usa

La aplicación tiene cuatro pestañas en la parte superior: **Analizar**, **Probar una frase**, **Cómo funciona** y **Resultados**.

### Analizar un restaurante
Es la pestaña principal. Las reseñas se pueden dar de tres maneras:

1. **Ejemplos**: una tarjeta por cada restaurante del conjunto de prueba de SemEval-2016. Con un clic se analizan todas sus reseñas.
2. **Pegar reseñas**: escribe o pega las reseñas en el cuadro de texto, una por línea, y pulsa **Analizar**. El botón **Cargar muestra** llena el cuadro con ocho reseñas de prueba. El nombre del lugar es opcional.
3. **Subir CSV**: arrastra un archivo CSV al recuadro o haz clic para elegirlo. Se usa la columna llamada `texto` (también valen `reseña`, `review`, `comentario` u `opinion`); si no hay encabezado, se toma la columna con los textos más largos. El archivo `docs/ejemploResenas.csv` sirve para probar.

![Resultado del análisis](imagenes/analisis.png)

El resultado tiene tres partes:

- **Resumen**: una frase con lo mejor y lo peor valorado, la calificación global y cuántas reseñas, oraciones y opiniones se analizaron.
- **Una tarjeta por aspecto**: calificación de 1 a 5, estrellas, número de menciones, la barra con cuántas opiniones fueron negativas, neutrales y positivas, y una cita positiva y una negativa tomadas de las reseñas. Los aspectos de los que nadie habló aparecen atenuados.
- **Reseña por reseña**: cada oración con una etiqueta por aspecto detectado y su calificación. Al hacer clic en una etiqueta, las palabras de la oración se colorean según cuánto pesaron en esa calificación; otro clic quita el color. Los dos menús de la derecha filtran por aspecto y por tipo de opinión, y el botón **Mostrar más** carga el resto de las reseñas.

Límites: hasta 400 reseñas por análisis, 3 000 caracteres por reseña y archivos CSV de hasta 5 MB.

### Probar una frase
Escribe una opinión corta y pulsa **Analizar** (o Enter). Los botones de abajo traen frases listas, incluida la de la descriptiva del proyecto: «Me gustó la comida, pero el servicio fue pésimo».

![Prueba de una frase](imagenes/frase.png)

Se muestra la probabilidad de cada aspecto con la línea vertical que marca su umbral y, para cada aspecto detectado, la polaridad con su calificación, las palabras que miró el clasificador de sentimiento, las que miró el detector y las tres probabilidades. Cuando la frase tiene un «pero» o un «aunque», se indica con qué parte de la oración se calificó cada aspecto.

### Cómo funciona
Explica en cinco pasos el camino del texto a la calificación, las dos arquitecturas con sus capas y la metodología CRISP-DM que se siguió.

### Resultados
Métricas reales en el conjunto de prueba de SemEval-2016: precisión, recall y F1 del detector por aspecto, exactitud y matriz de confusión del clasificador de sentimiento, el error absoluto medio de la calificación por restaurante frente a las etiquetas humanas, y las curvas de entrenamiento. Cada métrica se compara con una línea base clásica.

![Pestaña de resultados](imagenes/resultados.png)

---

## 4. Problemas frecuentes

**«python» no se reconoce como un comando.** Python no está instalado o no se agregó al PATH. Instálalo desde python.org marcando **Add python.exe to PATH**, cierra PowerShell y vuelve a abrirlo. Si instalaste Python desde la Microsoft Store, prueba con `py -m venv .venv` en lugar de `python -m venv .venv`.

**No se puede cargar el archivo Activate.ps1 porque la ejecución de scripts está deshabilitada.** Ejecuta una vez `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, responde `S` y repite el paso. También se puede saltar la activación y usar siempre `.\.venv\Scripts\python.exe` en lugar de `python`, por ejemplo `.\.venv\Scripts\python.exe -m resumidor`.

**El puerto 8000 está ocupado.** Arranca en otro puerto con `$env:PORT=8010; python -m resumidor` y abre http://localhost:8010.

**Aparece «No se encontraron los modelos en la carpeta modelos/».** La carpeta `modelos/` debe contener `pesos.npz`, `vocabulario.json` y `configuracion.json`. Vuelve a descargar el ZIP completo del repositorio.

**Windows pregunta si permitir el acceso de Python a la red.** La aplicación solo escucha en la propia computadora; se puede permitir o cancelar, funciona igual.

**La demo en línea tarda en abrir.** El servidor gratuito se duerme tras 15 minutos sin visitas; la primera carga despierta el servicio y puede tardar hasta un minuto.

## 5. Para desarrolladores

Con `pip install -r requirements-desarrollo.txt` se instalan además TensorFlow, scikit-learn, matplotlib, pytest, ruff y reportlab.

- Pruebas: `python -m pytest` (24 pruebas; la que compara la red en NumPy con Keras se salta si no hay TensorFlow).
- Linter: `ruff check .`
- Reentrenar desde cero: `python scripts/descargarDatos.py` y luego `python scripts/entrenar.py`. Entrena las dos redes en CPU en unos minutos, evalúa en el conjunto de prueba, escribe `resultados/metricas.json` y exporta los pesos a `modelos/pesos.npz`.
- Buscar hiperparámetros (opcional, unos 10 minutos): `python scripts/buscarHiperparametros.py`.
- Regenerar este manual en PDF: `python scripts/generarManual.py`.

Estructura del proyecto:

```
src/resumidor/   paquete: preprocesamiento, inferencia en NumPy, analizador, agregación, API e interfaz web
scripts/         descarga de datos, búsqueda de hiperparámetros, entrenamiento, exportación de pesos y manual
modelos/         pesos exportados, vocabulario y configuración
resultados/      métricas, búsqueda de hiperparámetros y curvas de entrenamiento
datos/           ejemplos procesados para la demo (los crudos se descargan con el script)
docs/            descripción, registro de decisiones, este manual y un CSV de ejemplo
tests/           pruebas con pytest
```

Los datos son de SemEval-2016 Tarea 5 (Pontiki et al., 2016), restaurantes en español, para uso académico.
