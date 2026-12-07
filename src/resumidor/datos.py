import os
import re
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict

ASPECTOS = ["Comida", "Servicio", "Precio", "Ambiente", "General"]
POLARIDADES = ["negativo", "neutral", "positivo"]
MAPEO_CATEGORIAS = {
    "FOOD#QUALITY": "Comida", "FOOD#STYLE_OPTIONS": "Comida", "DRINKS#QUALITY": "Comida",
    "DRINKS#STYLE_OPTIONS": "Comida", "SERVICE#GENERAL": "Servicio", "FOOD#PRICES": "Precio",
    "DRINKS#PRICES": "Precio", "RESTAURANT#PRICES": "Precio", "AMBIENCE#GENERAL": "Ambiente",
    "LOCATION#GENERAL": "Ambiente", "RESTAURANT#GENERAL": "General", "RESTAURANT#MISCELLANEOUS": "General",
}
MAPEO_POLARIDAD = {"negative": "negativo", "neutral": "neutral", "positive": "positivo", "conflict": "mixto"}


class CargadorSemEval:
    def __init__(self, carpetaCrudos):
        self.carpetaCrudos = carpetaCrudos

    def obtenerLugar(self, idResena):
        #El id empieza con el restaurante: es_<lugar>_<numero>_<autor> o es_es-<lugar>_comment-<numero>
        coincidencia = re.match(r"^es_(.+?)_(?:\d+_|comment-)", idResena)
        nombre = coincidencia.group(1) if coincidencia else idResena
        nombre = re.sub(r"^es-", "", nombre)
        return re.sub(r"[-_]+", " ", nombre).title()

    def resolverPolaridad(self, polaridades):
        #Las opiniones mixtas (conflicto, o positivo y negativo en la misma oracion) no tienen polaridad unica
        unicas = set(polaridades)
        if "mixto" in unicas or {"positivo", "negativo"} <= unicas:
            return None
        return Counter(polaridades).most_common(1)[0][0]

    def leerArchivo(self, nombreArchivo):
        raiz = ET.parse(os.path.join(self.carpetaCrudos, nombreArchivo)).getroot()
        oraciones = []
        for resena in raiz.iter("Review"):
            idResena = resena.get("rid")
            for oracion in resena.iter("sentence"):
                porAspecto = defaultdict(list)
                for opinion in oracion.iter("Opinion"):
                    aspecto = MAPEO_CATEGORIAS.get(opinion.get("category"))
                    if aspecto:
                        porAspecto[aspecto].append(MAPEO_POLARIDAD[opinion.get("polarity")])
                aspectos = {a: self.resolverPolaridad(p) for a, p in porAspecto.items()}
                oraciones.append({"idResena": idResena, "lugar": self.obtenerLugar(idResena),
                                  "texto": oracion.findtext("text", default=""), "aspectos": aspectos})
        return oraciones

    def agruparResenas(self, oraciones):
        resenas = {}
        for oracion in oraciones:
            resena = resenas.setdefault(oracion["idResena"], {"idResena": oracion["idResena"],
                                                              "lugar": oracion["lugar"], "oraciones": []})
            resena["oraciones"].append(oracion)
        return list(resenas.values())
