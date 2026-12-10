import json
import os

import numpy as np

from resumidor.datos import ASPECTOS
from resumidor.inferencia import RedNumpy
from resumidor.modelos import FabricaModelos
from resumidor.preprocesamiento import PreprocesadorTexto, Vocabulario

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARPETA_MODELOS = os.path.join(RAIZ, "modelos")
FRASES_PRUEBA = ["Me gustó la comida, pero el servicio fue pésimo", "Tardaron mucho en traer la cuenta",
                 "Muy caro para lo que sirven", "El lugar es precioso y la música agradable", "Volveremos sin duda",
                 "Las raciones eran pequeñas y el camarero antipático, aunque el postre estaba bien"]


class ExportadorPesos:
    def __init__(self, carpetaModelos):
        self.carpetaModelos = carpetaModelos
        with open(os.path.join(carpetaModelos, "configuracion.json"), encoding="utf-8") as archivo:
            self.configuracion = json.load(archivo)
        self.vocabulario = Vocabulario.cargar(os.path.join(carpetaModelos, "vocabulario.json"))
        self.longitudMaxima = self.configuracion["longitudMaxima"]
        self.detector, self.detectorAtencion = self.cargarModelo("hpDetector", "crearDetectorAspectos",
                                                                 "detectorAspectos.weights.h5")
        self.sentimiento, self.sentimientoAtencion = self.cargarModelo("hpSentimiento", "crearClasificadorSentimiento",
                                                                       "clasificadorSentimiento.weights.h5")

    def cargarModelo(self, claveHp, metodo, archivoPesos):
        fabrica = FabricaModelos(len(self.vocabulario), self.longitudMaxima, len(ASPECTOS),
                                 self.configuracion.get(claveHp), compilar=False)
        modelo, modeloAtencion = getattr(fabrica, metodo)()
        modelo.load_weights(os.path.join(self.carpetaModelos, archivoPesos))
        return modelo, modeloAtencion

    def pesosBilstm(self, capa, prefijo):
        pesos = {}
        for nombre, subcapa in (("adelante", capa.forward_layer), ("atras", capa.backward_layer)):
            kernel, recurrente, sesgo = subcapa.get_weights()
            pesos.update({f"{prefijo}/{nombre}/kernel": kernel, f"{prefijo}/{nombre}/recurrente": recurrente,
                          f"{prefijo}/{nombre}/sesgo": sesgo})
        return pesos

    def pesosAtencion(self, capa, prefijo):
        kernel, sesgo = capa.proyeccionSecuencia.get_weights()
        pesos = {f"{prefijo}/secuencia/kernel": kernel, f"{prefijo}/secuencia/sesgo": sesgo,
                 f"{prefijo}/puntaje/kernel": capa.vectorPuntaje.get_weights()[0]}
        if capa.proyeccionConsulta is not None:
            pesos[f"{prefijo}/consulta/kernel"] = capa.proyeccionConsulta.get_weights()[0]
        return pesos

    def pesosDensa(self, capa, prefijo):
        kernel, sesgo = capa.get_weights()
        return {f"{prefijo}/kernel": kernel, f"{prefijo}/sesgo": sesgo}

    def recolectar(self):
        pesos = {"detector/aspectos": np.array(ASPECTOS),
                 "detector/embedding": self.detector.get_layer("detector_embedding").get_weights()[0]}
        pesos.update(self.pesosBilstm(self.detector.get_layer("detector_bilstm"), "detector/bilstm"))
        for i in range(len(ASPECTOS)):
            pesos.update(self.pesosAtencion(self.detector.get_layer(f"atencion_aspecto_{i}"), f"detector/atencion_{i}"))
            pesos.update(self.pesosDensa(self.detector.get_layer(f"probabilidad_aspecto_{i}"), f"detector/salida_{i}"))
        pesos["sentimiento/embedding"] = self.sentimiento.get_layer("sentimiento_embedding").get_weights()[0]
        pesos["sentimiento/aspecto"] = self.sentimiento.get_layer("aspecto_embedding").get_weights()[0]
        pesos.update(self.pesosBilstm(self.sentimiento.get_layer("sentimiento_bilstm"), "sentimiento/bilstm"))
        pesos.update(self.pesosAtencion(self.sentimiento.get_layer("atencion_sentimiento"), "sentimiento/atencion"))
        pesos.update(self.pesosDensa(self.sentimiento.get_layer("sentimiento_oculta"), "sentimiento/oculta"))
        pesos.update(self.pesosDensa(self.sentimiento.get_layer("polaridad"), "sentimiento/polaridad"))
        return pesos

    def verificar(self, rutaPesos):
        #Las dos implementaciones deben dar lo mismo en las mismas frases
        red = RedNumpy(rutaPesos)
        preprocesador = PreprocesadorTexto(self.longitudMaxima, self.configuracion.get("longitudRaiz"))
        ids = np.array([self.vocabulario.codificar(preprocesador.tokenizar(f), self.longitudMaxima)
                        for f in FRASES_PRUEBA], dtype="int32")
        idsAspecto = np.array([[i % len(ASPECTOS)] for i in range(len(FRASES_PRUEBA))], dtype="int32")
        probKeras, alfaKeras = (s.numpy() for s in self.detectorAtencion(ids, training=False))
        probNumpy, alfaNumpy = red.detectar(ids)
        diferencias = [np.abs(probKeras - probNumpy).max(), np.abs(alfaKeras - alfaNumpy).max()]
        probKeras, alfaKeras = (s.numpy() for s in self.sentimientoAtencion([ids, idsAspecto], training=False))
        probNumpy, alfaNumpy = red.clasificar(ids, idsAspecto)
        diferencias += [np.abs(probKeras - probNumpy).max(), np.abs(alfaKeras - alfaNumpy).max()]
        return max(float(d) for d in diferencias)

    def ejecutar(self):
        rutaPesos = os.path.join(self.carpetaModelos, "pesos.npz")
        pesos = self.recolectar()
        np.savez_compressed(rutaPesos, **pesos)
        tamano = os.path.getsize(rutaPesos) / 1e6
        print(f"Guardados {len(pesos)} tensores en {rutaPesos} ({tamano:.1f} MB)")
        print(f"Diferencia maxima entre Keras y NumPy: {self.verificar(rutaPesos):.2e}")


if __name__ == "__main__":
    ExportadorPesos(CARPETA_MODELOS).ejecutar()
