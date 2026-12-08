import csv
import io
import json
import os
import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))

from resumidor.analizador import AnalizadorResenas  # noqa: E402

CARPETA_ESTATICA = os.path.join(RAIZ, "app", "static")
MAXIMO_RESENAS = 400
MAXIMO_CARACTERES = 3000
COLUMNAS_TEXTO = ("texto", "resena", "reseña", "review", "text", "comentario", "opinion", "opinión")


class PeticionResenas(BaseModel):
    resenas: list[str] = Field(min_length=1)


class PeticionOracion(BaseModel):
    texto: str = Field(min_length=1, max_length=MAXIMO_CARACTERES)


class ServicioResumidor:
    def __init__(self, carpetaModelos, carpetaResultados, carpetaProcesados):
        self.carpetaModelos = carpetaModelos
        self.rutaMetricas = os.path.join(carpetaResultados, "metricas.json")
        self.rutaEjemplos = os.path.join(carpetaProcesados, "ejemplosSemEval.json")
        self.analizador = None

    def obtenerAnalizador(self):
        #Los modelos se cargan una sola vez, en la primera peticion que los necesita
        if self.analizador is None:
            if not os.path.exists(os.path.join(self.carpetaModelos, "configuracion.json")):
                raise HTTPException(503, "Los modelos no estan entrenados. Ejecuta scripts/entrenar.py")
            self.analizador = AnalizadorResenas(self.carpetaModelos)
        return self.analizador

    def limpiarResenas(self, resenas):
        limpias = [r.strip()[:MAXIMO_CARACTERES] for r in resenas if r and r.strip()]
        if not limpias:
            raise HTTPException(422, "No hay reseñas con texto para analizar")
        if len(limpias) > MAXIMO_RESENAS:
            raise HTTPException(422, f"Se aceptan como maximo {MAXIMO_RESENAS} reseñas por analisis")
        return limpias

    def analizar(self, resenas):
        return self.obtenerAnalizador().analizarResenas(self.limpiarResenas(resenas))

    def analizarOracion(self, texto):
        analizador = self.obtenerAnalizador()
        resultado = analizador.analizarOraciones([texto.strip()])[0]
        return {**resultado, "umbrales": analizador.configuracion["umbrales"]}

    def leerCsv(self, contenido):
        texto = contenido.decode("utf-8-sig", errors="replace")
        try:
            dialecto = csv.Sniffer().sniff(texto[:4096], delimiters=",;\t|")
        except csv.Error:
            dialecto = csv.excel
        filas = list(csv.reader(io.StringIO(texto), dialecto))
        if not filas:
            raise HTTPException(422, "El archivo CSV esta vacio")
        encabezado = [c.strip().lower() for c in filas[0]]
        #Se usa la columna con nombre de texto; si no hay encabezado se toma la columna con textos mas largos
        indice = next((i for i, c in enumerate(encabezado) if c in COLUMNAS_TEXTO), None)
        if indice is None:
            largos = [sum(len(f[i]) for f in filas if i < len(f)) for i in range(max(len(f) for f in filas))]
            indice = largos.index(max(largos))
        else:
            filas = filas[1:]
        return [f[indice] for f in filas if indice < len(f)]

    def leerJson(self, ruta, mensaje):
        if not os.path.exists(ruta):
            raise HTTPException(404, mensaje)
        with open(ruta, encoding="utf-8") as archivo:
            return json.load(archivo)


servicio = ServicioResumidor(os.path.join(RAIZ, "modelos"), os.path.join(RAIZ, "resultados"),
                             os.path.join(RAIZ, "datos", "procesados"))


@asynccontextmanager
async def cicloDeVida(aplicacion):
    #Se cargan los modelos al arrancar para que el primer analisis de la demo sea rapido
    try:
        servicio.obtenerAnalizador()
    except HTTPException as error:
        print("Aviso:", error.detail)
    yield


app = FastAPI(title="Resumidor de Reseñas", lifespan=cicloDeVida)
app.mount("/static", StaticFiles(directory=CARPETA_ESTATICA), name="static")


@app.get("/")
def paginaPrincipal():
    return FileResponse(os.path.join(CARPETA_ESTATICA, "index.html"))


@app.get("/api/ejemplos")
def listarEjemplos():
    return servicio.leerJson(servicio.rutaEjemplos, "No hay ejemplos generados")


@app.get("/api/metricas")
def obtenerMetricas():
    return servicio.leerJson(servicio.rutaMetricas, "No hay metricas generadas")


@app.get("/api/curvas")
def obtenerCurvas():
    ruta = os.path.join(RAIZ, "resultados", "curvasEntrenamiento.png")
    if not os.path.exists(ruta):
        raise HTTPException(404, "No hay curvas generadas")
    return FileResponse(ruta)


@app.post("/api/analizar")
def analizarResenas(peticion: PeticionResenas):
    return servicio.analizar(peticion.resenas)


@app.post("/api/analizar-csv")
async def analizarCsv(archivo: UploadFile = File(...)):
    contenido = await archivo.read()
    if len(contenido) > 5_000_000:
        raise HTTPException(413, "El archivo supera 5 MB")
    return servicio.analizar(servicio.leerCsv(contenido))


@app.post("/api/oracion")
def analizarOracion(peticion: PeticionOracion):
    return servicio.analizarOracion(peticion.texto)
