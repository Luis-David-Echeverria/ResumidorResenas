import json
import os
import time

import keras
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from sklearn.feature_extraction.text import TfidfVectorizer  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_recall_fscore_support  # noqa: E402
from sklearn.multiclass import OneVsRestClassifier  # noqa: E402

from exportarPesos import ExportadorPesos  # noqa: E402
from resumidor.agregacion import VALOR_POLARIDAD, AgregadorResenas  # noqa: E402
from resumidor.analizador import AnalizadorResenas  # noqa: E402
from resumidor.datos import ASPECTOS, POLARIDADES, CargadorSemEval  # noqa: E402
from resumidor.modelos import FabricaModelos  # noqa: E402
from resumidor.preprocesamiento import PreprocesadorTexto, Vocabulario  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARPETA_MODELOS = os.path.join(RAIZ, "modelos")
CARPETA_RESULTADOS = os.path.join(RAIZ, "resultados")
CARPETA_PROCESADOS = os.path.join(RAIZ, "datos", "procesados")
CONFIGURACION_ELEGIDA = os.path.join(RAIZ, "scripts", "hiperparametros.json")
SEMILLA_DIVISION = 42


class EntrenadorModelos:
    def __init__(self, semilla=42, longitudMaxima=50, fraccionValidacion=0.12, longitudRaiz=None,
                 hpDetector=None, hpSentimiento=None, esquemaPesos="balanceado", aumento=0):
        keras.utils.set_random_seed(semilla)
        self.semilla = semilla
        self.aumento = aumento
        self.longitudMaxima = longitudMaxima
        self.longitudRaiz = longitudRaiz
        self.hpDetector = hpDetector or {}
        self.hpSentimiento = hpSentimiento or {}
        self.esquemaPesos = esquemaPesos
        self.preprocesador = PreprocesadorTexto(longitudMaxima, longitudRaiz)
        self.cargador = CargadorSemEval(os.path.join(RAIZ, "datos", "crudos"))
        self.metricas = {}
        oracionesEnt = self.cargador.leerArchivo("restaurants_spanish_training.xml")
        self.oracionesPru = self.cargador.leerArchivo("restaurants_spanish_test.xml")
        #La validacion se separa por resena completa y siempre con la misma semilla para comparar configuraciones
        idsResenas = sorted({o["idResena"] for o in oracionesEnt})
        generador = np.random.default_rng(SEMILLA_DIVISION)
        idsValidacion = set(generador.choice(idsResenas, int(len(idsResenas) * fraccionValidacion), replace=False))
        self.oracionesEnt = [o for o in oracionesEnt if o["idResena"] not in idsValidacion]
        self.oracionesVal = [o for o in oracionesEnt if o["idResena"] in idsValidacion]
        self.vocabulario = Vocabulario().construir([self.preprocesador.tokenizar(o["texto"])
                                                    for o in self.oracionesEnt])
        self.oracionesSinteticas = self.aumentarPorConcatenacion(self.oracionesEnt, aumento)
        self.metricas["datos"] = {
            "oracionesEntrenamiento": len(self.oracionesEnt), "oracionesValidacion": len(self.oracionesVal),
            "oracionesPrueba": len(self.oracionesPru), "tamVocabulario": len(self.vocabulario),
            "opinionesPorAspecto": {a: sum(1 for o in oracionesEnt if a in o["aspectos"]) for a in ASPECTOS},
            "opinionesPorPolaridad": {p: sum(1 for o in oracionesEnt for v in o["aspectos"].values() if v == p)
                                      for p in POLARIDADES}}

    def aumentarPorConcatenacion(self, oraciones, cantidad):
        #Une dos oraciones de un solo aspecto distinto para ensenar a separar opiniones dentro de una misma frase
        simples = [o for o in oraciones if len(o["aspectos"]) == 1 and None not in o["aspectos"].values()
                   and len(self.preprocesador.tokenizar(o["texto"])) <= 20]
        generador = np.random.default_rng(self.semilla)
        sinteticas = []
        while len(sinteticas) < cantidad:
            primera, segunda = (simples[i] for i in generador.choice(len(simples), 2, replace=False))
            if set(primera["aspectos"]) == set(segunda["aspectos"]):
                continue
            contraste = list(primera["aspectos"].values()) != list(segunda["aspectos"].values())
            conector = generador.choice([", pero ", ", aunque "] if contraste else [" y ", ", además "])
            izquierda = primera["texto"].strip().rstrip(".!¡")
            derecha = segunda["texto"].strip()
            derecha = derecha[:1].lower() + derecha[1:]
            sinteticas.append({"idResena": "sintetica", "lugar": "", "texto": izquierda + conector + derecha,
                               "aspectos": {**primera["aspectos"], **segunda["aspectos"]}})
        return sinteticas

    def crearFabrica(self, hiperparametros):
        return FabricaModelos(len(self.vocabulario), self.longitudMaxima, len(ASPECTOS), hiperparametros)

    def codificar(self, oraciones):
        return np.array([self.vocabulario.codificar(self.preprocesador.tokenizar(o["texto"]), self.longitudMaxima)
                         for o in oraciones], dtype="int32")

    def etiquetasAspectos(self, oraciones):
        return np.array([[1.0 if a in o["aspectos"] else 0.0 for a in ASPECTOS] for o in oraciones], dtype="float32")

    def paresSentimiento(self, oraciones):
        ids = self.codificar(oraciones)
        filas, aspectos, polaridades = [], [], []
        for i, oracion in enumerate(oraciones):
            for aspecto, polaridad in oracion["aspectos"].items():
                if polaridad is not None:
                    filas.append(i)
                    aspectos.append([ASPECTOS.index(aspecto)])
                    polaridades.append(POLARIDADES.index(polaridad))
        return ids[filas], np.array(aspectos, dtype="int32"), np.array(polaridades, dtype="int32")

    def textosConAspecto(self, oraciones):
        return [(" ".join(self.preprocesador.tokenizar(o["texto"])) + f" aspecto_{a.lower()}", p)
                for o in oraciones for a, p in o["aspectos"].items() if p is not None]

    def textosPlanos(self, oraciones):
        return [" ".join(self.preprocesador.tokenizar(o["texto"])) for o in oraciones]

    def crearParada(self, paciencia):
        return keras.callbacks.EarlyStopping(monitor="val_loss", patience=paciencia, restore_best_weights=True)

    def calcularPesosClase(self, etiquetas):
        conteo = np.bincount(etiquetas, minlength=3).astype(float)
        balanceado = len(etiquetas) / (3 * np.maximum(conteo, 1))
        #La raiz suaviza el peso para que la clase neutral, muy escasa, no domine
        if self.esquemaPesos == "raiz":
            balanceado = np.sqrt(balanceado)
        elif self.esquemaPesos == "ninguno":
            balanceado = np.ones(3)
        return {c: float(min(5.0, balanceado[c])) for c in range(3)}

    def entrenarDetector(self, epocas=60, verbose=2):
        modelo, _ = self.crearFabrica(self.hpDetector).crearDetectorAspectos()
        entrenamiento = self.oracionesEnt + self.oracionesSinteticas
        xEnt, yEnt = self.codificar(entrenamiento), self.etiquetasAspectos(entrenamiento)
        xVal, yVal = self.codificar(self.oracionesVal), self.etiquetasAspectos(self.oracionesVal)
        inicio = time.time()
        historial = modelo.fit(xEnt, yEnt, validation_data=(xVal, yVal), epochs=epocas, batch_size=32,
                               verbose=verbose, callbacks=[self.crearParada(6)]).history
        print(f"Detector: {len(historial['loss'])} epocas en {time.time() - inicio:.0f} s")
        #El umbral de cada aspecto se elige en validacion para maximizar su F1
        probVal = modelo.predict(xVal, verbose=0)
        umbrales = {}
        for j, aspecto in enumerate(ASPECTOS):
            candidatos = np.arange(0.15, 0.86, 0.05)
            f1s = [f1_score(yVal[:, j], probVal[:, j] >= u, zero_division=0) for u in candidatos]
            umbrales[aspecto] = round(float(candidatos[int(np.argmax(f1s))]), 2)
        prediccionVal = probVal >= np.array([umbrales[a] for a in ASPECTOS])
        validacion = {"f1Micro": float(f1_score(yVal, prediccionVal, average="micro")),
                      "f1Macro": float(f1_score(yVal, prediccionVal, average="macro")),
                      "perdida": float(min(historial["val_loss"]))}
        return modelo, umbrales, historial, validacion

    def entrenarSentimiento(self, epocas=60, verbose=2):
        modelo, _ = self.crearFabrica(self.hpSentimiento).crearClasificadorSentimiento()
        xEnt, aEnt, yEnt = self.paresSentimiento(self.oracionesEnt + self.oracionesSinteticas)
        xVal, aVal, yVal = self.paresSentimiento(self.oracionesVal)
        pesos = self.calcularPesosClase(yEnt)
        inicio = time.time()
        historial = modelo.fit([xEnt, aEnt], yEnt, validation_data=([xVal, aVal], yVal), epochs=epocas,
                               batch_size=32, verbose=verbose, class_weight=pesos,
                               callbacks=[self.crearParada(6)]).history
        print(f"Sentimiento: {len(historial['loss'])} epocas en {time.time() - inicio:.0f} s, pesos {pesos}")
        prediccionVal = modelo.predict([xVal, aVal], verbose=0).argmax(axis=1)
        validacion = {"exactitud": float(accuracy_score(yVal, prediccionVal)),
                      "f1Macro": float(f1_score(yVal, prediccionVal, average="macro")),
                      "perdida": float(min(historial["val_loss"]))}
        return modelo, historial, validacion

    def evaluarDetector(self, modelo, umbrales):
        xPru, yPru = self.codificar(self.oracionesPru), self.etiquetasAspectos(self.oracionesPru)
        prediccion = (modelo.predict(xPru, verbose=0) >= np.array([umbrales[a] for a in ASPECTOS])).astype(int)
        precision, recall, f1, soporte = precision_recall_fscore_support(yPru, prediccion, zero_division=0)
        resultado = {"porAspecto": {a: {"precision": round(float(precision[j]), 4),
                                        "recall": round(float(recall[j]), 4),
                                        "f1": round(float(f1[j]), 4), "soporte": int(soporte[j])}
                                    for j, a in enumerate(ASPECTOS)},
                     "f1Micro": round(float(f1_score(yPru, prediccion, average="micro")), 4),
                     "f1Macro": round(float(f1_score(yPru, prediccion, average="macro")), 4),
                     "exactitudPorEtiqueta": round(float((yPru == prediccion).mean()), 4),
                     "exactitudOracionCompleta": round(float((yPru == prediccion).all(axis=1).mean()), 4)}
        #Linea base clasica: TF-IDF con regresion logistica, un clasificador por aspecto
        vectorizador = TfidfVectorizer(ngram_range=(1, 2), min_df=2)
        xEntBase = vectorizador.fit_transform(self.textosPlanos(self.oracionesEnt + self.oracionesVal))
        base = OneVsRestClassifier(LogisticRegression(max_iter=2000, class_weight="balanced"))
        base.fit(xEntBase, self.etiquetasAspectos(self.oracionesEnt + self.oracionesVal))
        predBase = base.predict(vectorizador.transform(self.textosPlanos(self.oracionesPru)))
        resultado["lineaBase"] = {"f1Micro": round(float(f1_score(yPru, predBase, average="micro")), 4),
                                  "f1Macro": round(float(f1_score(yPru, predBase, average="macro")), 4)}
        self.metricas["detector"] = resultado
        print("Detector en prueba:", json.dumps(resultado, ensure_ascii=False))

    def sentimientoConAnalizador(self, analizador, oraciones):
        #Se usan los aspectos reales para medir solo el sentimiento, con el mismo flujo que la interfaz
        conPolaridad = [o for o in oraciones if any(p is not None for p in o["aspectos"].values())]
        fijos = [[a for a, p in o["aspectos"].items() if p is not None] for o in conPolaridad]
        analizadas = analizador.analizarOraciones([o["texto"] for o in conPolaridad], aspectosFijos=fijos)
        reales, predichas = [], []
        for oracion, analizada in zip(conPolaridad, analizadas, strict=True):
            for deteccion in analizada["aspectos"]:
                reales.append(POLARIDADES.index(oracion["aspectos"][deteccion["aspecto"]]))
                predichas.append(POLARIDADES.index(deteccion["polaridad"]))
        return np.array(reales), np.array(predichas)

    def elegirDivisionClausulas(self):
        resultados = {}
        for opcion in (False, True):
            reales, predichas = self.sentimientoConAnalizador(AnalizadorResenas(CARPETA_MODELOS, opcion),
                                                               self.oracionesVal)
            resultados["conClausulas" if opcion else "sinClausulas"] = {
                "exactitud": round(float(accuracy_score(reales, predichas)), 4),
                "f1Macro": round(float(f1_score(reales, predichas, average="macro")), 4)}
        criterio = {k: v["exactitud"] + v["f1Macro"] for k, v in resultados.items()}
        print("Clausulas en validacion:", resultados)
        return criterio["conClausulas"] > criterio["sinClausulas"], resultados

    def evaluarSentimiento(self):
        yPru, prediccion = self.sentimientoConAnalizador(AnalizadorResenas(CARPETA_MODELOS), self.oracionesPru)
        precision, recall, f1, soporte = precision_recall_fscore_support(yPru, prediccion, labels=[0, 1, 2],
                                                                         zero_division=0)
        mayoritaria = int(np.bincount(self.paresSentimiento(self.oracionesEnt)[2]).argmax())
        resultado = {"exactitud": round(float(accuracy_score(yPru, prediccion)), 4),
                     "f1Macro": round(float(f1_score(yPru, prediccion, average="macro")), 4),
                     "porClase": {p: {"precision": round(float(precision[c]), 4), "recall": round(float(recall[c]), 4),
                                      "f1": round(float(f1[c]), 4), "soporte": int(soporte[c])}
                                  for c, p in enumerate(POLARIDADES)},
                     "matrizConfusion": confusion_matrix(yPru, prediccion, labels=[0, 1, 2]).tolist(),
                     "exactitudClaseMayoritaria": round(float((yPru == mayoritaria).mean()), 4)}
        #Linea base clasica: el aspecto se agrega como una palabra especial al texto
        entBase = self.textosConAspecto(self.oracionesEnt + self.oracionesVal)
        pruBase = self.textosConAspecto(self.oracionesPru)
        vectorizador = TfidfVectorizer(ngram_range=(1, 2), min_df=2)
        base = LogisticRegression(max_iter=2000, class_weight="balanced")
        base.fit(vectorizador.fit_transform([t for t, _ in entBase]), [p for _, p in entBase])
        predBase = base.predict(vectorizador.transform([t for t, _ in pruBase]))
        reales = [p for _, p in pruBase]
        resultado["lineaBase"] = {"exactitud": round(float(accuracy_score(reales, predBase)), 4),
                                  "f1Macro": round(float(f1_score(reales, predBase, average="macro")), 4)}
        self.metricas["sentimiento"] = resultado
        print("Sentimiento en prueba:", json.dumps(resultado, ensure_ascii=False))

    def evaluarAgregacion(self, minimoResenas=3):
        analizador = AnalizadorResenas(CARPETA_MODELOS)
        agregador = AgregadorResenas()
        porLugar = {}
        for resena in self.cargador.agruparResenas(self.oracionesPru):
            porLugar.setdefault(resena["lugar"], []).append(resena)
        #Referencia humana: las etiquetas manuales de SemEval agregadas con la misma formula
        mediaEntrenamiento = {a: float(np.mean([VALOR_POLARIDAD[o["aspectos"][a]] for o in self.oracionesEnt
                                                if o["aspectos"].get(a)])) for a in ASPECTOS}
        errores, erroresBase, detalle = [], [], []
        for lugar, resenas in sorted(porLugar.items()):
            if len(resenas) < minimoResenas:
                continue
            textos = [" ".join(o["texto"] for o in r["oraciones"]) for r in resenas]
            prediccion = analizador.analizarResenas(textos, [[o["texto"] for o in r["oraciones"]] for r in resenas])
            referencia = agregador.agregarLugar([self.resenaConEtiquetas(r) for r in resenas])
            fila = {"lugar": lugar, "resenas": len(resenas), "aspectos": {}}
            for aspecto in ASPECTOS:
                real, estimado = referencia[aspecto]["puntaje"], prediccion["aspectos"][aspecto]["puntaje"]
                if real is not None and estimado is not None:
                    errores.append(abs(real - estimado))
                    erroresBase.append(abs(real - mediaEntrenamiento[aspecto]))
                    fila["aspectos"][aspecto] = {"referencia": real, "estimado": estimado}
            detalle.append(fila)
        self.metricas["agregacion"] = {"lugaresEvaluados": len(detalle), "paresEvaluados": len(errores),
                                       "minimoResenas": minimoResenas,
                                       "mae": round(float(np.mean(errores)), 3),
                                       "maeLineaBase": round(float(np.mean(erroresBase)), 3),
                                       "detalle": detalle}
        print("Agregacion:", {k: v for k, v in self.metricas["agregacion"].items() if k != "detalle"})

    def resenaConEtiquetas(self, resena):
        oraciones = [{"texto": o["texto"], "aspectos": [{"aspecto": a, "puntaje": VALOR_POLARIDAD[p], "polaridad": p}
                                                        for a, p in o["aspectos"].items() if p is not None]}
                     for o in resena["oraciones"]]
        numPalabras = sum(len(self.preprocesador.tokenizar(o["texto"])) for o in resena["oraciones"])
        return {"oraciones": oraciones, "numPalabras": numPalabras,
                "porAspecto": AgregadorResenas().agregarResena(oraciones)}

    def graficarHistoriales(self, historialDetector, historialSentimiento):
        fig, ejes = plt.subplots(1, 2, figsize=(12, 4))
        for eje, historial, titulo in ((ejes[0], historialDetector, "Detector de aspectos"),
                                       (ejes[1], historialSentimiento, "Clasificador de sentimiento")):
            epocas = range(1, len(historial["loss"]) + 1)
            eje.plot(epocas, historial["loss"], marker="o", label="Entrenamiento")
            eje.plot(epocas, historial["val_loss"], marker="o", label="Validación")
            eje.set_title(f"Pérdida - {titulo}")
            eje.set_xlabel("Época")
            eje.legend()
            eje.grid(alpha=0.4)
        plt.tight_layout()
        plt.savefig(os.path.join(CARPETA_RESULTADOS, "curvasEntrenamiento.png"), dpi=120)
        plt.close()

    def guardarEjemplos(self, minimoResenas=8):
        porLugar = {}
        for resena in self.cargador.agruparResenas(self.oracionesPru):
            porLugar.setdefault(resena["lugar"], []).append(" ".join(o["texto"] for o in resena["oraciones"]))
        ejemplos = [{"nombre": lugar, "origen": "SemEval-2016 (prueba)", "resenas": textos}
                    for lugar, textos in sorted(porLugar.items(), key=lambda par: -len(par[1]))
                    if len(textos) >= minimoResenas]
        with open(os.path.join(CARPETA_PROCESADOS, "ejemplosSemEval.json"), "w", encoding="utf-8") as archivo:
            json.dump(ejemplos, archivo, ensure_ascii=False, indent=1)
        print("Lugares de ejemplo:", [(e["nombre"], len(e["resenas"])) for e in ejemplos])

    def guardarConfiguracion(self, configuracion):
        with open(os.path.join(CARPETA_MODELOS, "configuracion.json"), "w", encoding="utf-8") as archivo:
            json.dump(configuracion, archivo, ensure_ascii=False, indent=1)

    def ejecutar(self):
        for carpeta in (CARPETA_MODELOS, CARPETA_RESULTADOS, CARPETA_PROCESADOS):
            os.makedirs(carpeta, exist_ok=True)
        print("Datos:", json.dumps(self.metricas["datos"], ensure_ascii=False))
        self.vocabulario.guardar(os.path.join(CARPETA_MODELOS, "vocabulario.json"))
        detector, umbrales, historialDetector, valDetector = self.entrenarDetector()
        sentimiento, historialSentimiento, valSentimiento = self.entrenarSentimiento()
        detector.save_weights(os.path.join(CARPETA_MODELOS, "detectorAspectos.weights.h5"))
        sentimiento.save_weights(os.path.join(CARPETA_MODELOS, "clasificadorSentimiento.weights.h5"))
        configuracion = {"longitudMaxima": self.longitudMaxima, "longitudRaiz": self.longitudRaiz,
                         "aumento": self.aumento, "esquemaPesos": self.esquemaPesos,
                         "umbrales": umbrales, "hpDetector": self.hpDetector, "hpSentimiento": self.hpSentimiento,
                         "aspectos": ASPECTOS, "polaridades": POLARIDADES}
        self.guardarConfiguracion(configuracion)
        #Los pesos se exportan a NumPy porque el analizador ya no usa TensorFlow
        ExportadorPesos(CARPETA_MODELOS).ejecutar()
        #La division en clausulas se acepta o no segun validacion, antes de tocar el conjunto de prueba
        configuracion["dividirClausulas"], validacionClausulas = self.elegirDivisionClausulas()
        self.guardarConfiguracion(configuracion)
        self.evaluarDetector(detector, umbrales)
        self.evaluarSentimiento()
        self.evaluarAgregacion()
        self.graficarHistoriales(historialDetector, historialSentimiento)
        self.metricas["entrenamiento"] = {"epocasDetector": len(historialDetector["loss"]),
                                          "epocasSentimiento": len(historialSentimiento["loss"]),
                                          "parametrosDetector": int(detector.count_params()),
                                          "parametrosSentimiento": int(sentimiento.count_params()),
                                          "validacionDetector": valDetector, "validacionSentimiento": valSentimiento,
                                          "validacionClausulas": validacionClausulas,
                                          "configuracion": configuracion}
        with open(os.path.join(CARPETA_RESULTADOS, "metricas.json"), "w", encoding="utf-8") as archivo:
            json.dump(self.metricas, archivo, ensure_ascii=False, indent=1)
        self.guardarEjemplos()


if __name__ == "__main__":
    elegida = {}
    if os.path.exists(CONFIGURACION_ELEGIDA):
        with open(CONFIGURACION_ELEGIDA, encoding="utf-8") as archivo:
            elegida = json.load(archivo)
    EntrenadorModelos(**elegida).ejecutar()
