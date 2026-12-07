from resumidor.preprocesamiento import PreprocesadorTexto, Vocabulario


class TestPreprocesador:
    def setup_method(self):
        self.preprocesador = PreprocesadorTexto()

    def test_normalizaTextoRuidoso(self):
        tokens = self.preprocesador.tokenizar("La atención fue PÉSIMA!!! muuuy lento 😡 www.x.com año")
        assert tokens == ["la", "atencion", "fue", "pesima", "muy", "lento", "pesimo", "año"]

    def test_posicionesApuntanAlTextoOriginal(self):
        texto = "Comida RICA, servicio lento"
        for token, inicio, fin in self.preprocesador.tokenizarConPosiciones(texto):
            assert self.preprocesador.limpiarTexto(texto[inicio:fin]) == token

    def test_divideOraciones(self):
        oraciones = self.preprocesador.dividirOraciones("Muy rico. Pero caro!\nVolveré... ¿Quizá?")
        assert oraciones == ["Muy rico.", "Pero caro!", "Volveré...", "¿Quizá?"]

    def test_recortaARaiz(self):
        preprocesador = PreprocesadorTexto(longitudRaiz=6)
        assert preprocesador.tokenizar("deliciosa deliciosos") == ["delici", "delici"]


class TestVocabulario:
    def test_codificaConDesconocidoYRelleno(self):
        vocabulario = Vocabulario().construir([["rico", "rico", "caro"], ["caro", "unico"]])
        assert len(vocabulario) == 4
        assert vocabulario.codificar(["rico", "nuevo"], 4) == [vocabulario.indices["rico"], 1, 0, 0]

    def test_guardaYCarga(self, tmp_path):
        vocabulario = Vocabulario().construir([["a", "a", "b", "b"]])
        ruta = tmp_path / "vocabulario.json"
        vocabulario.guardar(ruta)
        assert Vocabulario.cargar(ruta).palabras == vocabulario.palabras
