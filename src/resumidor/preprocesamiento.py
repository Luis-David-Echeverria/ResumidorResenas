import json
import re
import unicodedata
from collections import Counter

EMOJIS_CON_SENTIDO = {
    "😍": " excelente ", "😋": " delicioso ", "👍": " bueno ", "👌": " bueno ", "😊": " bueno ", "🙂": " bueno ",
    "❤": " excelente ", "⭐": " bueno ", "👎": " malo ", "😡": " pesimo ", "😠": " malo ", "🤮": " asqueroso ",
    "😞": " malo ", "🙁": " malo ", "😒": " malo ",
}
TOKEN_RELLENO = "<pad>"
TOKEN_DESCONOCIDO = "<unk>"


class PreprocesadorTexto:
    def __init__(self, longitudMaxima=50, longitudRaiz=None):
        self.longitudMaxima = longitudMaxima
        #Recortar palabras a su raiz junta formas como delicioso, deliciosa y deliciosos
        self.longitudRaiz = longitudRaiz
        self.patronUrl = re.compile(r"https?://\S+|www\.\S+")
        self.patronRepetidas = re.compile(r"([a-zñ])\1{2,}")
        self.patronToken = re.compile(r"[a-zñ0-9]+")
        self.patronOracion = re.compile(r"(?<=[.!?¡¿…])\s+|\n+")
        emojis = "".join(re.escape(e) for e in EMOJIS_CON_SENTIDO)
        self.patronFragmento = re.compile(rf"https?://\S+|www\.\S+|[^\W_]+|[{emojis}]")

    def normalizarAcentos(self, texto):
        #La ñ se protege porque NFKD la separaria en n + tilde
        texto = texto.replace("ñ", "\x01").replace("Ñ", "\x01")
        texto = "".join(c for c in unicodedata.normalize("NFKD", texto) if not unicodedata.combining(c))
        return texto.replace("\x01", "ñ")

    def limpiarTexto(self, texto):
        texto = self.patronUrl.sub(" ", texto)
        for emoji, palabra in EMOJIS_CON_SENTIDO.items():
            texto = texto.replace(emoji, palabra)
        texto = self.normalizarAcentos(texto.lower())
        #Las letras alargadas como "muuuy" se reducen a una sola
        return self.patronRepetidas.sub(r"\1", texto)

    def tokenizarConPosiciones(self, texto):
        #Cada token guarda donde empieza y termina en el texto original para resaltarlo en la interfaz
        tokens = []
        for coincidencia in self.patronFragmento.finditer(texto):
            fragmento = coincidencia.group(0)
            if self.patronUrl.fullmatch(fragmento):
                continue
            for token in self.patronToken.findall(self.limpiarTexto(fragmento)):
                token = token[:self.longitudRaiz] if self.longitudRaiz else token
                tokens.append((token, coincidencia.start(), coincidencia.end()))
        return tokens

    def tokenizar(self, texto):
        return [token for token, _, _ in self.tokenizarConPosiciones(texto)]

    def dividirOraciones(self, resena):
        oraciones = [o.strip() for o in self.patronOracion.split(resena) if o and o.strip()]
        return [o for o in oraciones if self.tokenizar(o)]


class Vocabulario:
    def __init__(self, palabras=None):
        self.palabras = palabras or [TOKEN_RELLENO, TOKEN_DESCONOCIDO]
        self.indices = {p: i for i, p in enumerate(self.palabras)}

    def construir(self, listasTokens, frecuenciaMinima=2):
        conteo = Counter(t for tokens in listasTokens for t in tokens)
        nuevas = sorted(p for p, n in conteo.items() if n >= frecuenciaMinima)
        self.palabras = [TOKEN_RELLENO, TOKEN_DESCONOCIDO] + nuevas
        self.indices = {p: i for i, p in enumerate(self.palabras)}
        return self

    def codificar(self, tokens, longitudMaxima):
        ids = [self.indices.get(t, 1) for t in tokens[:longitudMaxima]]
        return ids + [0] * (longitudMaxima - len(ids))

    def __len__(self):
        return len(self.palabras)

    def guardar(self, ruta):
        with open(ruta, "w", encoding="utf-8") as archivo:
            json.dump(self.palabras, archivo, ensure_ascii=False)

    @classmethod
    def cargar(cls, ruta):
        with open(ruta, encoding="utf-8") as archivo:
            return cls(json.load(archivo))
