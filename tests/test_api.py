import os

import pytest
from fastapi.testclient import TestClient

from servidor import app

RAIZ = os.path.dirname(os.path.dirname(__file__))
HAY_MODELOS = os.path.exists(os.path.join(RAIZ, "modelos", "configuracion.json"))
requiereModelos = pytest.mark.skipif(not HAY_MODELOS, reason="Entrena primero con scripts/entrenar.py")


class TestApi:
    def setup_method(self):
        self.cliente = TestClient(app)

    def test_paginaPrincipal(self):
        respuesta = self.cliente.get("/")
        assert respuesta.status_code == 200
        assert "Resumidor de Reseñas" in respuesta.text

    def test_rechazaListaVacia(self):
        assert self.cliente.post("/api/analizar", json={"resenas": []}).status_code == 422

    def test_rechazaSoloEspacios(self):
        assert self.cliente.post("/api/analizar", json={"resenas": ["   "]}).status_code == 422

    @requiereModelos
    def test_analizaEjemploDeLaDescriptiva(self):
        respuesta = self.cliente.post("/api/oracion", json={"texto": "Me gustó la comida, pero el servicio fue pésimo"})
        assert respuesta.status_code == 200
        datos = respuesta.json()
        assert set(datos["umbrales"]) == {"Comida", "Servicio", "Precio", "Ambiente", "General"}
        for deteccion in datos["aspectos"]:
            assert 1.0 <= deteccion["puntaje"] <= 5.0
            assert len(deteccion["atencion"]) == len(datos["tokens"])
            assert sum(deteccion["atencion"]) == pytest.approx(1.0, abs=0.01)

    @requiereModelos
    def test_separaOpinionesContrariasDeLaDescriptiva(self):
        texto = "Me gustó la comida, pero el servicio fue pésimo"
        datos = self.cliente.post("/api/oracion", json={"texto": texto}).json()
        puntajes = {d["aspecto"]: d["puntaje"] for d in datos["aspectos"]}
        assert puntajes["Comida"] >= 3.5
        assert puntajes["Servicio"] <= 2.5

    @requiereModelos
    def test_analizaVariasResenas(self):
        resenas = ["La comida estaba deliciosa.", "El servicio fue lento y el mesero grosero.", "Muy caro."]
        datos = self.cliente.post("/api/analizar", json={"resenas": resenas}).json()
        assert len(datos["resenas"]) == 3
        assert datos["numOraciones"] == 3
        assert isinstance(datos["resumen"], str) and datos["resumen"]

    @requiereModelos
    def test_analizaCsvConEncabezado(self):
        contenido = "id;texto\n1;La comida riquísima\n2;El servicio pésimo\n".encode()
        respuesta = self.cliente.post("/api/analizar-csv", files={"archivo": ("resenas.csv", contenido, "text/csv")})
        assert respuesta.status_code == 200
        assert [r["texto"] for r in respuesta.json()["resenas"]] == ["La comida riquísima", "El servicio pésimo"]
