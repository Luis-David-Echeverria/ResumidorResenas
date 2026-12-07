import json
import os

import keras
import numpy as np

from entrenar import CARPETA_RESULTADOS, CONFIGURACION_ELEGIDA, EntrenadorModelos

CONFIGURACIONES = {
    "base": {},
    "pesosRaiz": {"esquemaPesos": "raiz"},
    "raizPalabra6": {"longitudRaiz": 6},
    "regularizado": {"hp": {"dropoutEmbedding": 0.4, "dropoutSalida": 0.5, "l2Embedding": 1e-5}},
    "aumento1500": {"aumento": 1500},
    "raiz6Aumento1500": {"longitudRaiz": 6, "aumento": 1500},
    "raiz6Aumento3000": {"longitudRaiz": 6, "aumento": 3000},
    "raiz6Aumento1500Regularizado": {"longitudRaiz": 6, "aumento": 1500,
                                     "hp": {"dropoutEmbedding": 0.4, "dropoutSalida": 0.5, "l2Embedding": 1e-5}},
}
SEMILLAS = (1, 2)


class BuscadorHiperparametros:
    def __init__(self, configuraciones, semillas):
        self.configuraciones = configuraciones
        self.semillas = semillas

    def argumentos(self, configuracion, semilla):
        hp = configuracion.get("hp", {})
        return {"semilla": semilla, "longitudRaiz": configuracion.get("longitudRaiz"), "hpDetector": hp,
                "hpSentimiento": hp, "esquemaPesos": configuracion.get("esquemaPesos", "balanceado"),
                "aumento": configuracion.get("aumento", 0)}

    def evaluar(self, nombre, configuracion):
        corridas = []
        for semilla in self.semillas:
            entrenador = EntrenadorModelos(**self.argumentos(configuracion, semilla))
            _, _, _, valDetector = entrenador.entrenarDetector(verbose=0)
            _, _, valSentimiento = entrenador.entrenarSentimiento(verbose=0)
            corridas.append({"detectorF1Micro": valDetector["f1Micro"],
                             "sentimientoExactitud": valSentimiento["exactitud"],
                             "sentimientoF1Macro": valSentimiento["f1Macro"]})
            keras.backend.clear_session()
        promedio = {k: round(float(np.mean([c[k] for c in corridas])), 4) for k in corridas[0]}
        #Criterio unico: promedio de las tres metricas de validacion
        promedio["criterio"] = round(float(np.mean(list(promedio.values()))), 4)
        print(nombre, promedio, flush=True)
        return promedio

    def ejecutar(self):
        resultados = {nombre: self.evaluar(nombre, c) for nombre, c in self.configuraciones.items()}
        ganadora = max(resultados, key=lambda n: resultados[n]["criterio"])
        print("Ganadora:", ganadora)
        with open(os.path.join(CARPETA_RESULTADOS, "busquedaHiperparametros.json"), "w", encoding="utf-8") as archivo:
            json.dump({"semillas": list(self.semillas), "configuraciones": self.configuraciones,
                       "resultadosValidacion": resultados, "ganadora": ganadora}, archivo, ensure_ascii=False, indent=1)
        argumentos = self.argumentos(self.configuraciones[ganadora], 42)
        with open(CONFIGURACION_ELEGIDA, "w", encoding="utf-8") as archivo:
            json.dump(argumentos, archivo, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    BuscadorHiperparametros(CONFIGURACIONES, SEMILLAS).ejecutar()
