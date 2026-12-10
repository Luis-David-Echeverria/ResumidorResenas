import json
import os

import numpy as np
import pytest

from resumidor.datos import ASPECTOS
from resumidor.inferencia import RedNumpy
from resumidor.preprocesamiento import PreprocesadorTexto, Vocabulario

CARPETA_MODELOS = os.path.join(os.path.dirname(os.path.dirname(__file__)), "modelos")
HAY_PESOS = os.path.exists(os.path.join(CARPETA_MODELOS, "pesos.npz"))
FRASES = ["Me gustó la comida, pero el servicio fue pésimo", "Tardaron mucho en traer la cuenta", "Caro",
          "El lugar es precioso y la música agradable aunque el postre estaba seco y el café frío"]


@pytest.mark.skipif(not HAY_PESOS, reason="Faltan los pesos; ejecuta scripts/exportarPesos.py")
class TestRedNumpy:
    def setup_method(self):
        with open(os.path.join(CARPETA_MODELOS, "configuracion.json"), encoding="utf-8") as archivo:
            self.configuracion = json.load(archivo)
        self.vocabulario = Vocabulario.cargar(os.path.join(CARPETA_MODELOS, "vocabulario.json"))
        self.longitud = self.configuracion["longitudMaxima"]
        preprocesador = PreprocesadorTexto(self.longitud, self.configuracion.get("longitudRaiz"))
        self.ids = np.array([self.vocabulario.codificar(preprocesador.tokenizar(f), self.longitud) for f in FRASES],
                            dtype="int32")
        self.idsAspecto = np.array([[i % len(ASPECTOS)] for i in range(len(FRASES))], dtype="int32")
        self.red = RedNumpy(os.path.join(CARPETA_MODELOS, "pesos.npz"))

    def test_salidasSonProbabilidades(self):
        probAspectos, alfas = self.red.detectar(self.ids)
        probPolaridad, alfa = self.red.clasificar(self.ids, self.idsAspecto)
        assert probAspectos.shape == (len(FRASES), len(ASPECTOS)) and probPolaridad.shape == (len(FRASES), 3)
        assert ((probAspectos >= 0) & (probAspectos <= 1)).all()
        assert np.allclose(probPolaridad.sum(axis=1), 1.0, atol=1e-5)
        assert np.allclose(alfas.sum(axis=2), 1.0, atol=1e-5) and np.allclose(alfa.sum(axis=1), 1.0, atol=1e-5)

    def test_rellenoSinAtencion(self):
        _, alfas = self.red.detectar(self.ids)
        _, alfa = self.red.clasificar(self.ids, self.idsAspecto)
        relleno = self.ids == 0
        assert (alfas[:, 0][relleno] == 0).all() and (alfa[relleno] == 0).all()

    def test_coincideConKeras(self):
        pytest.importorskip("tensorflow")
        from resumidor.modelos import FabricaModelos

        def cargar(claveHp, metodo, archivo):
            fabrica = FabricaModelos(len(self.vocabulario), self.longitud, len(ASPECTOS),
                                     self.configuracion.get(claveHp), compilar=False)
            modelo, modeloAtencion = getattr(fabrica, metodo)()
            modelo.load_weights(os.path.join(CARPETA_MODELOS, archivo))
            return modeloAtencion

        detector = cargar("hpDetector", "crearDetectorAspectos", "detectorAspectos.weights.h5")
        sentimiento = cargar("hpSentimiento", "crearClasificadorSentimiento", "clasificadorSentimiento.weights.h5")
        probKeras, alfasKeras = (s.numpy() for s in detector(self.ids, training=False))
        probNumpy, alfasNumpy = self.red.detectar(self.ids)
        assert np.abs(probKeras - probNumpy).max() < 1e-4 and np.abs(alfasKeras - alfasNumpy).max() < 1e-4
        probKeras, alfaKeras = (s.numpy() for s in sentimiento([self.ids, self.idsAspecto], training=False))
        probNumpy, alfaNumpy = self.red.clasificar(self.ids, self.idsAspecto)
        assert np.abs(probKeras - probNumpy).max() < 1e-4 and np.abs(alfaKeras - alfaNumpy).max() < 1e-4
