import os

import pytest

from resumidor.datos import CargadorSemEval

CARPETA_CRUDOS = os.path.join(os.path.dirname(os.path.dirname(__file__)), "datos", "crudos")
HAY_DATOS = os.path.exists(os.path.join(CARPETA_CRUDOS, "restaurants_spanish_training.xml"))


class TestCargador:
    def setup_method(self):
        self.cargador = CargadorSemEval(CARPETA_CRUDOS)

    def test_obtieneLugarDeAmbosFormatos(self):
        assert self.cargador.obtenerLugar("es_9Reinas_1_1") == "9Reinas"
        assert self.cargador.obtenerLugar("es_l_olive_comment-123") == "L Olive"

    def test_conflictoNoTienePolaridad(self):
        assert self.cargador.resolverPolaridad(["positivo", "negativo"]) is None
        assert self.cargador.resolverPolaridad(["mixto"]) is None
        assert self.cargador.resolverPolaridad(["positivo", "positivo", "neutral"]) == "positivo"

    @pytest.mark.skipif(not HAY_DATOS, reason="Faltan los XML; ejecuta scripts/descargarDatos.py")
    def test_leeEntrenamiento(self):
        oraciones = self.cargador.leerArchivo("restaurants_spanish_training.xml")
        assert len(oraciones) == 2070
        assert sum(1 for o in oraciones if "Comida" in o["aspectos"]) == 775
