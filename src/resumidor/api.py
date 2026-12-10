import csv
import io
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from resumidor.analizador import AnalizadorResenas

RAIZ = Path(__file__).resolve().parents[2]
CARPETA_WEB = Path(__file__).resolve().parent / "web"
CARPETA_MODELOS = Path(os.environ.get("RESUMIDOR_MODELOS", RAIZ / "modelos"))
CARPETA_RESULTADOS = RAIZ / "resultados"
CARPETA_PROCESADOS = RAIZ / "datos" / "procesados"
MAXIMO_RESENAS = 400
MAXIMO_CARACTERES = 3000
MAXIMO_BYTES_CSV = 5_000_000
COLUMNAS_TEXTO = ("texto", "resena", "reseña", "review", "text", "comentario", "opinion", "opinión")


class PeticionResenas(BaseModel):
    resenas: list[str] = Field(min_length=1)


class PeticionOracion(BaseModel):
    texto: str = Field(min_length=1, max_length=MAXIMO_CARACTERES)


class ServicioResumidor:
    def __init__(self, carpetaModelos, carpetaResultados, carpetaProcesados):
        self.carpetaModelos = Path(carpetaModelos)
        self.rutaMetricas = Path(carpetaResultados) / "metricas.json"
        self.rutaCurvas = Path(carpetaResultados) / "curvasEntrenamiento.png"
        self.rutaEjemplos = Path(carpetaProcesados) / "ejemplosSemEval.json"
        self.analizador = None

    def obtenerAnalizador(self):
        if self.analizador is None:
            if not (self.carpetaModelos / "pesos.npz").exists():
                raise HTTPException(503, "No se encontraron los modelos en la carpeta modelos/")
            self.analizador = AnalizadorResenas(self.carpetaModelos)
        return self.analizador

    def limpiarResenas(self, resenas):
        limpias = [r.strip()[:MAXIMO_CARACTERES] for r in resenas if r and r.strip()]
        if not limpias:
            raise HTTPException(422, "No hay reseñas con texto para analizar")
        if len(limpias) > MAXIMO_RESENAS:
            raise HTTPException(422, f"Se aceptan como máximo {MAXIMO_RESENAS} reseñas por análisis")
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
        filas = [f for f in csv.reader(io.StringIO(texto), dialecto) if any(c.strip() for c in f)]
        if not filas:
            raise HTTPException(422, "El archivo CSV está vacío")
        encabezado = [c.strip().lower() for c in filas[0]]
        #Se usa la columna con nombre de texto; si no hay encabezado se toma la columna con textos mas largos
        indice = next((i for i, c in enumerate(encabezado) if c in COLUMNAS_TEXTO), None)
        if indice is None:
            columnas = max(len(f) for f in filas)
            largos = [sum(len(f[i]) for f in filas if i < len(f)) for i in range(columnas)]
            indice = largos.index(max(largos))
        else:
            filas = filas[1:]
        return [f[indice] for f in filas if indice < len(f)]

    def leerJson(self, ruta, mensaje):
        if not ruta.exists():
            raise HTTPException(404, mensaje)
        with open(ruta, encoding="utf-8") as archivo:
            return json.load(archivo)


servicio = ServicioResumidor(CARPETA_MODELOS, CARPETA_RESULTADOS, CARPETA_PROCESADOS)


@asynccontextmanager
async def cicloDeVida(aplicacion):
    #Los modelos se cargan al arrancar para que el primer analisis sea inmediato
    try:
        servicio.obtenerAnalizador()
    except HTTPException as error:
        print("Aviso:", error.detail)
    yield


app = FastAPI(title="Resumidor de Reseñas", lifespan=cicloDeVida)
app.mount("/static", StaticFiles(directory=CARPETA_WEB), name="static")


@app.get("/")
def paginaPrincipal():
    return FileResponse(CARPETA_WEB / "index.html")


@app.get("/api/salud")
def consultarSalud():
    return {"estado": "ok", "modelosCargados": servicio.analizador is not None}


@app.get("/api/ejemplos")
def listarEjemplos():
    return servicio.leerJson(servicio.rutaEjemplos, "No hay ejemplos generados")


@app.get("/api/metricas")
def obtenerMetricas():
    return servicio.leerJson(servicio.rutaMetricas, "No hay métricas generadas")


@app.get("/api/curvas")
def obtenerCurvas():
    if not servicio.rutaCurvas.exists():
        raise HTTPException(404, "No hay curvas generadas")
    return FileResponse(servicio.rutaCurvas)


@app.post("/api/analizar")
def analizarResenas(peticion: PeticionResenas):
    return servicio.analizar(peticion.resenas)


@app.post("/api/analizar-csv")
async def analizarCsv(archivo: UploadFile = File(...)):
    contenido = await archivo.read()
    if len(contenido) > MAXIMO_BYTES_CSV:
        raise HTTPException(413, "El archivo supera 5 MB")
    return servicio.analizar(servicio.leerCsv(contenido))


@app.post("/api/oracion")
def analizarOracion(peticion: PeticionOracion):
    return servicio.analizarOracion(peticion.texto)
