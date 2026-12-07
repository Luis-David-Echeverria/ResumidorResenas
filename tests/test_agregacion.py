import math

import pytest

from resumidor.agregacion import AgregadorResenas


def crearDeteccion(aspecto, puntaje, polaridad):
    return {"aspecto": aspecto, "puntaje": puntaje, "polaridad": polaridad}


class TestAgregador:
    def setup_method(self):
        self.agregador = AgregadorResenas()

    def test_puntajeEsValorEsperado(self):
        assert self.agregador.puntajeDesdeProbabilidades([0.0, 0.0, 1.0]) == 5.0
        assert self.agregador.puntajeDesdeProbabilidades([1.0, 0.0, 0.0]) == 1.0
        assert self.agregador.puntajeDesdeProbabilidades([0.5, 0.0, 0.5]) == 3.0

    def test_resenaLargaPesaMas(self):
        assert self.agregador.pesoResena(1, 50) > self.agregador.pesoResena(1, 5)
        assert self.agregador.pesoResena(2, 10) == pytest.approx(2 * (1 + math.log1p(10)))

    def test_agregaLugarPonderado(self):
        corta = {"numPalabras": 3, "oraciones": [{"aspectos": [crearDeteccion("Comida", 1.0, "negativo")]}]}
        larga = {"numPalabras": 60, "oraciones": [{"aspectos": [crearDeteccion("Comida", 5.0, "positivo")]}]}
        for resena in (corta, larga):
            resena["porAspecto"] = self.agregador.agregarResena(resena["oraciones"])
        resultado = self.agregador.agregarLugar([corta, larga])
        assert resultado["Comida"]["puntaje"] > 3.0
        assert resultado["Comida"]["menciones"] == 2
        assert resultado["Comida"]["conteo"] == {"negativo": 1, "neutral": 0, "positivo": 1}
        assert resultado["Servicio"]["puntaje"] is None

    def test_resumenNombraFuertesYDebiles(self):
        porAspecto = {"Comida": {"puntaje": 4.6, "menciones": 3}, "Servicio": {"puntaje": 1.4, "menciones": 2},
                      "Precio": {"puntaje": None, "menciones": 0}, "Ambiente": {"puntaje": 3.1, "menciones": 1},
                      "General": {"puntaje": None, "menciones": 0}}
        resumen = self.agregador.redactarResumen(porAspecto, 2)
        assert "Lo mejor valorado es la comida" in resumen
        assert "Lo que más se critica es el servicio" in resumen
        assert "divididas" in resumen
        assert self.agregador.calcularGlobal(porAspecto) == pytest.approx((4.6 * 3 + 1.4 * 2 + 3.1) / 6, abs=0.01)

    def test_sinOpiniones(self):
        vacio = {a: {"puntaje": None, "menciones": 0} for a in ("Comida", "Servicio")}
        assert self.agregador.calcularGlobal(vacio) is None
        assert self.agregador.redactarResumen(vacio, 1).startswith("No se encontraron")
