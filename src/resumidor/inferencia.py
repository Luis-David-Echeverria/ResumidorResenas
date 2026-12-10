import numpy as np


class RedNumpy:
    def __init__(self, rutaPesos):
        with np.load(rutaPesos) as archivo:
            self.pesos = {nombre: archivo[nombre] for nombre in archivo.files}
        self.numAspectos = self.pesos["detector/aspectos"].shape[0]

    def sigmoide(self, x):
        return 1.0 / (1.0 + np.exp(-x))

    def softmax(self, x):
        exponentes = np.exp(x - x.max(axis=-1, keepdims=True))
        return exponentes / exponentes.sum(axis=-1, keepdims=True)

    def lstm(self, entradas, kernel, recurrente, sesgo, invertir=False):
        if invertir:
            entradas = entradas[:, ::-1]
        lotes, pasos, _ = entradas.shape
        unidades = recurrente.shape[0]
        #La parte que depende de la entrada se calcula de una vez para todos los pasos
        proyecciones = entradas @ kernel + sesgo
        h = np.zeros((lotes, unidades), dtype=np.float32)
        c = np.zeros((lotes, unidades), dtype=np.float32)
        salidas = np.empty((lotes, pasos, unidades), dtype=np.float32)
        for t in range(pasos):
            z = proyecciones[:, t] + h @ recurrente
            #Compuertas en el orden de Keras: entrada, olvido, candidata y salida
            entrada = self.sigmoide(z[:, :unidades])
            olvido = self.sigmoide(z[:, unidades:2 * unidades])
            candidata = np.tanh(z[:, 2 * unidades:3 * unidades])
            salida = self.sigmoide(z[:, 3 * unidades:])
            c = olvido * c + entrada * candidata
            h = salida * np.tanh(c)
            salidas[:, t] = h
        return salidas[:, ::-1] if invertir else salidas

    def bilstm(self, entradas, prefijo):
        adelante = self.lstm(entradas, self.pesos[f"{prefijo}/adelante/kernel"],
                             self.pesos[f"{prefijo}/adelante/recurrente"], self.pesos[f"{prefijo}/adelante/sesgo"])
        atras = self.lstm(entradas, self.pesos[f"{prefijo}/atras/kernel"], self.pesos[f"{prefijo}/atras/recurrente"],
                          self.pesos[f"{prefijo}/atras/sesgo"], invertir=True)
        return np.concatenate([adelante, atras], axis=-1)

    def atencion(self, secuencia, ids, prefijo, consulta=None):
        proyeccion = secuencia @ self.pesos[f"{prefijo}/secuencia/kernel"] + self.pesos[f"{prefijo}/secuencia/sesgo"]
        if consulta is not None:
            proyeccion = proyeccion + (consulta @ self.pesos[f"{prefijo}/consulta/kernel"])[:, None, :]
        puntajes = (np.tanh(proyeccion) @ self.pesos[f"{prefijo}/puntaje/kernel"])[..., 0]
        #Las posiciones de relleno no reciben atencion
        puntajes = np.where(ids != 0, puntajes, np.float32(-1e9))
        alfa = self.softmax(puntajes)
        contexto = (alfa[..., None] * secuencia).sum(axis=1)
        return contexto, alfa

    def detectar(self, ids):
        secuencia = self.bilstm(self.pesos["detector/embedding"][ids], "detector/bilstm")
        probabilidades, alfas = [], []
        for i in range(self.numAspectos):
            contexto, alfa = self.atencion(secuencia, ids, f"detector/atencion_{i}")
            logit = contexto @ self.pesos[f"detector/salida_{i}/kernel"] + self.pesos[f"detector/salida_{i}/sesgo"]
            probabilidades.append(self.sigmoide(logit)[:, 0])
            alfas.append(alfa)
        return np.stack(probabilidades, axis=1), np.stack(alfas, axis=1)

    def clasificar(self, ids, idsAspecto):
        palabras = self.pesos["sentimiento/embedding"][ids]
        vectorAspecto = self.pesos["sentimiento/aspecto"][idsAspecto[:, 0]]
        #El vector del aspecto se repite en cada posicion y se pega a cada palabra
        repetido = np.broadcast_to(vectorAspecto[:, None, :], palabras.shape[:2] + vectorAspecto.shape[1:])
        secuencia = self.bilstm(np.concatenate([palabras, repetido], axis=-1), "sentimiento/bilstm")
        contexto, alfa = self.atencion(secuencia, ids, "sentimiento/atencion", vectorAspecto)
        oculta = np.concatenate([contexto, vectorAspecto], axis=-1) @ self.pesos["sentimiento/oculta/kernel"]
        oculta = np.maximum(oculta + self.pesos["sentimiento/oculta/sesgo"], 0.0)
        logits = oculta @ self.pesos["sentimiento/polaridad/kernel"] + self.pesos["sentimiento/polaridad/sesgo"]
        return self.softmax(logits), alfa
