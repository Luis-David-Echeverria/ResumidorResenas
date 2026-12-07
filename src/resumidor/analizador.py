import json
import os

import numpy as np

from resumidor.agregacion import AgregadorResenas
from resumidor.datos import ASPECTOS, POLARIDADES
from resumidor.modelos import FabricaModelos
from resumidor.preprocesamiento import PreprocesadorTexto, Vocabulario


class AnalizadorResenas:
    def __init__(self, carpetaModelos):
        with open(os.path.join(carpetaModelos, "configuracion.json"), encoding="utf-8") as archivo:
            self.configuracion = json.load(archivo)
        self.vocabulario = Vocabulario.cargar(os.path.join(carpetaModelos, "vocabulario.json"))
        self.longitudMaxima = self.configuracion["longitudMaxima"]
        self.umbrales = np.array([self.configuracion["umbrales"][a] for a in ASPECTOS])
        self.preprocesador = PreprocesadorTexto(self.longitudMaxima, self.configuracion.get("longitudRaiz"))
        self.agregador = AgregadorResenas()
        #Se reconstruye la arquitectura con los mismos hiperparametros y se cargan los pesos entrenados
        detector, self.detectorAtencion = self.crearFabrica("hpDetector").crearDetectorAspectos()
        detector.load_weights(os.path.join(carpetaModelos, "detectorAspectos.weights.h5"))
        sentimiento, self.sentimientoAtencion = self.crearFabrica("hpSentimiento").crearClasificadorSentimiento()
        sentimiento.load_weights(os.path.join(carpetaModelos, "clasificadorSentimiento.weights.h5"))

    def crearFabrica(self, clave):
        return FabricaModelos(len(self.vocabulario), self.longitudMaxima, len(ASPECTOS),
                              self.configuracion.get(clave), compilar=False)

    def predecir(self, modelo, entradas):
        #La llamada directa evita que Keras recompile la funcion para cada tamano de lote
        return [salida.numpy() for salida in modelo(entradas, training=False)]

    def codificarOraciones(self, oraciones):
        tokensPorOracion = [self.preprocesador.tokenizarConPosiciones(o)[:self.longitudMaxima] for o in oraciones]
        ids = np.array([self.vocabulario.codificar([t for t, _, _ in tokens], self.longitudMaxima)
                        for tokens in tokensPorOracion], dtype="int32")
        return tokensPorOracion, ids

    def analizarOraciones(self, oraciones, aspectosFijos=None):
        tokensPorOracion, ids = self.codificarOraciones(oraciones)
        probAspectos, atencionAspectos = self.predecir(self.detectorAtencion, ids)
        if aspectosFijos is None:
            detectados = probAspectos >= self.umbrales
        else:
            detectados = np.array([[a in fijos for a in ASPECTOS] for fijos in aspectosFijos])
        pares = [(i, j) for i in range(len(oraciones)) for j in range(len(ASPECTOS)) if detectados[i, j]]
        probPolaridad, atencionPolaridad = (np.zeros((0, 3)), np.zeros((0, self.longitudMaxima)))
        if pares:
            filas = np.array([i for i, _ in pares])
            idsAspecto = np.array([[j] for _, j in pares], dtype="int32")
            probPolaridad, atencionPolaridad = self.predecir(self.sentimientoAtencion, [ids[filas], idsAspecto])
        resultados = [{"texto": o, "tokens": [{"inicio": a, "fin": b} for _, a, b in tokensPorOracion[i]],
                       "probAspectos": {a: round(float(probAspectos[i, j]), 3) for j, a in enumerate(ASPECTOS)},
                       "aspectos": []} for i, o in enumerate(oraciones)]
        for k, (i, j) in enumerate(pares):
            probabilidades = [float(p) for p in probPolaridad[k]]
            numTokens = len(tokensPorOracion[i])
            resultados[i]["aspectos"].append({
                "aspecto": ASPECTOS[j], "probabilidadAspecto": round(float(probAspectos[i, j]), 3),
                "probabilidades": {p: round(probabilidades[c], 3) for c, p in enumerate(POLARIDADES)},
                "polaridad": POLARIDADES[int(np.argmax(probabilidades))],
                "puntaje": round(self.agregador.puntajeDesdeProbabilidades(probabilidades), 2),
                "atencion": [round(float(v), 4) for v in atencionPolaridad[k][:numTokens]],
                "atencionDeteccion": [round(float(v), 4) for v in atencionAspectos[i, j][:numTokens]]})
        return resultados

    def analizarResenas(self, textos, oracionesPorResena=None):
        #Se aceptan oraciones ya separadas (datos de SemEval) o se dividen aqui
        if oracionesPorResena is None:
            oracionesPorResena = [self.preprocesador.dividirOraciones(t) for t in textos]
        planas = [o for oraciones in oracionesPorResena for o in oraciones]
        analizadas = self.analizarOraciones(planas) if planas else []
        resenas, inicio = [], 0
        for texto, oraciones in zip(textos, oracionesPorResena, strict=True):
            propias = analizadas[inicio:inicio + len(oraciones)]
            inicio += len(oraciones)
            resenas.append({"texto": texto, "numPalabras": len(self.preprocesador.tokenizar(texto)),
                            "oraciones": propias, "porAspecto": self.agregador.agregarResena(propias)})
        porAspecto = self.agregador.agregarLugar(resenas)
        return {"resumen": self.agregador.redactarResumen(porAspecto, len(resenas)),
                "puntajeGlobal": self.agregador.calcularGlobal(porAspecto),
                "aspectos": porAspecto, "citas": self.agregador.elegirCitas(resenas, porAspecto),
                "resenas": resenas, "numOraciones": len(planas)}
