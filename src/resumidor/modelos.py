import keras
import tensorflow as tf
from keras import layers, models, regularizers


@keras.saving.register_keras_serializable(package="resumidor")
class CapaAtencion(layers.Layer):
    def __init__(self, unidades=64, conConsulta=False, **kwargs):
        super().__init__(**kwargs)
        self.unidades = unidades
        self.conConsulta = conConsulta
        self.proyeccionSecuencia = layers.Dense(unidades, use_bias=True)
        self.proyeccionConsulta = layers.Dense(unidades, use_bias=False) if conConsulta else None
        self.vectorPuntaje = layers.Dense(1, use_bias=False)

    def call(self, secuencia, ids, consulta=None):
        proyeccion = self.proyeccionSecuencia(secuencia)
        if self.conConsulta:
            #La consulta (el aspecto) cambia que palabras reciben mas peso
            proyeccion = proyeccion + tf.expand_dims(self.proyeccionConsulta(consulta), 1)
        puntajes = tf.squeeze(self.vectorPuntaje(tf.tanh(proyeccion)), -1)
        #Las posiciones de relleno (id 0) no pueden recibir atencion
        puntajes = tf.where(tf.not_equal(ids, 0), puntajes, tf.fill(tf.shape(puntajes), -1e9))
        alfa = tf.nn.softmax(puntajes, axis=1)
        contexto = tf.reduce_sum(tf.expand_dims(alfa, -1) * secuencia, axis=1)
        return contexto, alfa

    def get_config(self):
        configuracion = super().get_config()
        configuracion.update({"unidades": self.unidades, "conConsulta": self.conConsulta})
        return configuracion


HIPERPARAMETROS_BASE = {"dimEmbedding": 128, "unidadesLstm": 64, "dropoutEmbedding": 0.25, "dropoutSalida": 0.4,
                        "tasaAprendizaje": 2e-3, "l2Embedding": 0.0, "dimAspecto": 32}


class FabricaModelos:
    def __init__(self, tamVocabulario, longitudMaxima, numAspectos, hiperparametros=None, compilar=True):
        self.tamVocabulario = tamVocabulario
        self.longitudMaxima = longitudMaxima
        self.numAspectos = numAspectos
        self.hp = {**HIPERPARAMETROS_BASE, **(hiperparametros or {})}
        self.compilar = compilar

    def crearCodificador(self, ids, nombre):
        regularizador = regularizers.l2(self.hp["l2Embedding"]) if self.hp["l2Embedding"] else None
        x = layers.Embedding(self.tamVocabulario, self.hp["dimEmbedding"], embeddings_regularizer=regularizador,
                             name=f"{nombre}_embedding")(ids)
        x = layers.SpatialDropout1D(self.hp["dropoutEmbedding"], name=f"{nombre}_dropoutEmbedding")(x)
        return x

    def crearDetectorAspectos(self):
        ids = layers.Input(shape=(self.longitudMaxima,), dtype="int32", name="ids")
        x = self.crearCodificador(ids, "detector")
        secuencia = layers.Bidirectional(layers.LSTM(self.hp["unidadesLstm"], return_sequences=True),
                                         name="detector_bilstm")(x)
        salidas, atenciones = [], []
        #Cada aspecto tiene su propia atencion para buscar las palabras que lo delatan
        for i in range(self.numAspectos):
            contexto, alfa = CapaAtencion(64, name=f"atencion_aspecto_{i}")(secuencia, ids)
            contexto = layers.Dropout(self.hp["dropoutSalida"], name=f"dropout_aspecto_{i}")(contexto)
            salidas.append(layers.Dense(1, activation="sigmoid", name=f"probabilidad_aspecto_{i}")(contexto))
            atenciones.append(alfa)
        probabilidades = layers.Concatenate(name="probabilidades_aspectos")(salidas)
        alfas = layers.Lambda(lambda a: tf.stack(a, axis=1), name="atenciones_aspectos")(atenciones)
        modelo = models.Model(ids, probabilidades, name="DetectorAspectos")
        if self.compilar:
            modelo.compile(optimizer=keras.optimizers.Adam(self.hp["tasaAprendizaje"]), loss="binary_crossentropy",
                           metrics=[keras.metrics.BinaryAccuracy(name="exactitud"), keras.metrics.AUC(name="auc")])
        modeloAtencion = models.Model(ids, [probabilidades, alfas], name="DetectorAspectosConAtencion")
        return modelo, modeloAtencion

    def crearClasificadorSentimiento(self, numClases=3):
        ids = layers.Input(shape=(self.longitudMaxima,), dtype="int32", name="ids")
        idAspecto = layers.Input(shape=(1,), dtype="int32", name="id_aspecto")
        x = self.crearCodificador(ids, "sentimiento")
        vectorAspecto = layers.Flatten(name="aspecto_vector")(
            layers.Embedding(self.numAspectos, self.hp["dimAspecto"], name="aspecto_embedding")(idAspecto))
        #El aspecto se pega a cada palabra para que la BiLSTM lea la oracion pensando en ese aspecto
        aspectoRepetido = layers.RepeatVector(self.longitudMaxima, name="aspecto_repetido")(vectorAspecto)
        x = layers.Concatenate(name="palabra_mas_aspecto")([x, aspectoRepetido])
        secuencia = layers.Bidirectional(layers.LSTM(self.hp["unidadesLstm"], return_sequences=True),
                                         name="sentimiento_bilstm")(x)
        contexto, alfa = CapaAtencion(64, conConsulta=True, name="atencion_sentimiento")(secuencia, ids,
                                                                                          vectorAspecto)
        x = layers.Concatenate(name="contexto_mas_aspecto")([contexto, vectorAspecto])
        x = layers.Dropout(self.hp["dropoutSalida"], name="sentimiento_dropout")(x)
        x = layers.Dense(64, activation="relu", name="sentimiento_oculta")(x)
        probabilidades = layers.Dense(numClases, activation="softmax", name="polaridad")(x)
        modelo = models.Model([ids, idAspecto], probabilidades, name="ClasificadorSentimiento")
        if self.compilar:
            modelo.compile(optimizer=keras.optimizers.Adam(self.hp["tasaAprendizaje"]),
                           loss="sparse_categorical_crossentropy", metrics=["accuracy"])
        modeloAtencion = models.Model([ids, idAspecto], [probabilidades, alfa], name="SentimientoConAtencion")
        return modelo, modeloAtencion
