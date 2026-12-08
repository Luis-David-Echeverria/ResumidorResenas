import json
import os
import re

import numpy as np

from resumidor.agregacion import AgregadorResenas
from resumidor.datos import ASPECTOS, POLARIDADES
from resumidor.modelos import FabricaModelos
from resumidor.preprocesamiento import PreprocesadorTexto, Vocabulario

PATRON_CONTRASTE = re.compile(r"\b(?:pero|aunque|sin embargo|no obstante|mientras que)\b", re.IGNORECASE)


class AnalizadorResenas:
    def __init__(self, carpetaModelos, dividirClausulas=None):
        with open(os.path.join(carpetaModelos, "configuracion.json"), encoding="utf-8") as archivo:
            self.configuracion = json.load(archivo)
        self.vocabulario = Vocabulario.cargar(os.path.join(carpetaModelos, "vocabulario.json"))
        self.longitudMaxima = self.configuracion["longitudMaxima"]
        self.umbrales = np.array([self.configuracion["umbrales"][a] for a in ASPECTOS])
        self.dividirClausulas = (self.configuracion.get("dividirClausulas", False) if dividirClausulas is None
                                 else dividirClausulas)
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

    def separarClausulas(self, texto):
        #Se corta antes de cada conector de contraste; el conector queda al inicio de la clausula siguiente
        cortes = [0] + [c.start() for c in PATRON_CONTRASTE.finditer(texto) if c.start() > 0] + [len(texto)]
        clausulas = [(a, b) for a, b in zip(cortes[:-1], cortes[1:], strict=True)
                     if self.preprocesador.tokenizar(texto[a:b])]
        return clausulas if len(clausulas) > 1 else []

    def elegirClausulas(self, oraciones, pares):
        #Para cada par oracion-aspecto se elige la clausula donde el detector ve mas probable ese aspecto
        elegidas = {}
        if not self.dividirClausulas:
            return elegidas
        clausulasPorOracion = {i: self.separarClausulas(oraciones[i]) for i in {i for i, _ in pares}}
        planas = [(i, a, b) for i, clausulas in clausulasPorOracion.items() for a, b in clausulas]
        if not planas:
            return elegidas
        _, ids = self.codificarOraciones([oraciones[i][a:b] for i, a, b in planas])
        probClausulas, _ = self.predecir(self.detectorAtencion, ids)
        for i, j in pares:
            candidatas = [(probClausulas[k, j], a, b) for k, (o, a, b) in enumerate(planas) if o == i]
            if candidatas:
                _, a, b = max(candidatas)
                elegidas[(i, j)] = (a, b)
        return elegidas

    def alinearAtencion(self, tokensOracion, tokensClausula, desplazamiento, alfa):
        #La atencion calculada sobre la clausula se coloca en las posiciones de la oracion completa
        indices = {(inicio, fin, token): k for k, (token, inicio, fin) in enumerate(tokensOracion)}
        alineada = [0.0] * len(tokensOracion)
        for k, (token, inicio, fin) in enumerate(tokensClausula):
            posicion = indices.get((inicio + desplazamiento, fin + desplazamiento, token))
            if posicion is not None and k < len(alfa):
                alineada[posicion] = float(alfa[k])
        return alineada

    def analizarOraciones(self, oraciones, aspectosFijos=None):
        tokensPorOracion, ids = self.codificarOraciones(oraciones)
        probAspectos, atencionAspectos = self.predecir(self.detectorAtencion, ids)
        if aspectosFijos is None:
            detectados = probAspectos >= self.umbrales
        else:
            detectados = np.array([[a in fijos for a in ASPECTOS] for fijos in aspectosFijos])
        pares = [(i, j) for i in range(len(oraciones)) for j in range(len(ASPECTOS)) if detectados[i, j]]
        clausulas = self.elegirClausulas(oraciones, pares)
        textosSentimiento = [oraciones[i][slice(*clausulas[(i, j)])] if (i, j) in clausulas else oraciones[i]
                             for i, j in pares]
        probPolaridad, atencionPolaridad = (np.zeros((0, 3)), np.zeros((0, self.longitudMaxima)))
        tokensSentimiento = []
        if pares:
            tokensSentimiento, idsSentimiento = self.codificarOraciones(textosSentimiento)
            idsAspecto = np.array([[j] for _, j in pares], dtype="int32")
            probPolaridad, atencionPolaridad = self.predecir(self.sentimientoAtencion, [idsSentimiento, idsAspecto])
        resultados = [{"texto": o, "tokens": [{"inicio": a, "fin": b} for _, a, b in tokensPorOracion[i]],
                       "probAspectos": {a: round(float(probAspectos[i, j]), 3) for j, a in enumerate(ASPECTOS)},
                       "aspectos": []} for i, o in enumerate(oraciones)]
        for k, (i, j) in enumerate(pares):
            probabilidades = [float(p) for p in probPolaridad[k]]
            numTokens = len(tokensPorOracion[i])
            desplazamiento = clausulas[(i, j)][0] if (i, j) in clausulas else 0
            atencion = self.alinearAtencion(tokensPorOracion[i], tokensSentimiento[k], desplazamiento,
                                            atencionPolaridad[k])
            resultados[i]["aspectos"].append({
                "aspecto": ASPECTOS[j], "probabilidadAspecto": round(float(probAspectos[i, j]), 3),
                "probabilidades": {p: round(probabilidades[c], 3) for c, p in enumerate(POLARIDADES)},
                "polaridad": POLARIDADES[int(np.argmax(probabilidades))],
                "puntaje": round(self.agregador.puntajeDesdeProbabilidades(probabilidades), 2),
                "clausula": textosSentimiento[k] if (i, j) in clausulas else None,
                "atencion": [round(v, 4) for v in atencion],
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
