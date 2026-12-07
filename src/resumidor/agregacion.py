import math

from resumidor.datos import ASPECTOS, POLARIDADES

VALOR_POLARIDAD = {"negativo": 1.0, "neutral": 3.0, "positivo": 5.0}
NOMBRES_EN_FRASE = {"Comida": "la comida", "Servicio": "el servicio", "Precio": "el precio",
                    "Ambiente": "el ambiente", "General": "la experiencia general"}


class AgregadorResenas:
    def __init__(self, umbralBueno=3.8, umbralMalo=2.6):
        self.umbralBueno = umbralBueno
        self.umbralMalo = umbralMalo

    def puntajeDesdeProbabilidades(self, probabilidades):
        #Valor esperado de la calificacion: negativo vale 1, neutral 3 y positivo 5
        return sum(VALOR_POLARIDAD[p] * probabilidades[i] for i, p in enumerate(POLARIDADES))

    def pesoResena(self, menciones, numPalabras):
        #Una resena pesa mas si menciona varias veces el aspecto y si es mas extensa
        return menciones * (1.0 + math.log1p(numPalabras))

    def agregarResena(self, oraciones):
        porAspecto = {}
        for oracion in oraciones:
            for deteccion in oracion["aspectos"]:
                porAspecto.setdefault(deteccion["aspecto"], []).append(deteccion["puntaje"])
        return {a: {"puntaje": sum(p) / len(p), "menciones": len(p)} for a, p in porAspecto.items()}

    def agregarLugar(self, resenas):
        acumulado = {a: {"suma": 0.0, "pesos": 0.0, "menciones": 0, "resenas": 0,
                         "conteo": dict.fromkeys(POLARIDADES, 0)} for a in ASPECTOS}
        for resena in resenas:
            for aspecto, valor in resena["porAspecto"].items():
                peso = self.pesoResena(valor["menciones"], resena["numPalabras"])
                datos = acumulado[aspecto]
                datos["suma"] += peso * valor["puntaje"]
                datos["pesos"] += peso
                datos["menciones"] += valor["menciones"]
                datos["resenas"] += 1
            for oracion in resena["oraciones"]:
                for deteccion in oracion["aspectos"]:
                    acumulado[deteccion["aspecto"]]["conteo"][deteccion["polaridad"]] += 1
        resultado = {}
        for aspecto, datos in acumulado.items():
            puntaje = datos["suma"] / datos["pesos"] if datos["pesos"] else None
            resultado[aspecto] = {"puntaje": round(puntaje, 2) if puntaje is not None else None,
                                  "menciones": datos["menciones"], "resenas": datos["resenas"],
                                  "conteo": datos["conteo"]}
        return resultado

    def calcularGlobal(self, porAspecto):
        validos = [(v["puntaje"], v["menciones"]) for v in porAspecto.values() if v["puntaje"] is not None]
        if not validos:
            return None
        return round(sum(p * m for p, m in validos) / sum(m for _, m in validos), 2)

    def redactarResumen(self, porAspecto, numResenas):
        evaluados = sorted(((a, v) for a, v in porAspecto.items() if v["puntaje"] is not None),
                           key=lambda par: par[1]["puntaje"], reverse=True)
        if not evaluados:
            return "No se encontraron opiniones sobre comida, servicio, precio, ambiente o experiencia general."
        fuertes = [a for a, v in evaluados if v["puntaje"] >= self.umbralBueno]
        debiles = [a for a, v in evaluados if v["puntaje"] < self.umbralMalo]
        partes = [f"Se analizaron {numResenas} reseña{'s' if numResenas != 1 else ''}."]
        if fuertes:
            partes.append(f"Lo mejor valorado es {self.unirNombres(fuertes)}.")
        if debiles:
            partes.append(f"Lo que más se critica es {self.unirNombres(debiles)}.")
        intermedios = [a for a, _ in evaluados if a not in fuertes and a not in debiles]
        if intermedios:
            partes.append(f"Las opiniones sobre {self.unirNombres(intermedios)} están divididas.")
        return " ".join(partes)

    def unirNombres(self, aspectos):
        nombres = [NOMBRES_EN_FRASE[a] for a in aspectos]
        return nombres[0] if len(nombres) == 1 else ", ".join(nombres[:-1]) + " y " + nombres[-1]

    def elegirCitas(self, resenas, porAspecto):
        citas = {}
        for aspecto in ASPECTOS:
            candidatas = [(d["puntaje"], o["texto"]) for r in resenas for o in r["oraciones"]
                          for d in o["aspectos"] if d["aspecto"] == aspecto]
            if candidatas:
                mejor, peor = max(candidatas), min(candidatas)
                citas[aspecto] = {"positiva": mejor[1] if mejor[0] >= 3.5 else None,
                                  "negativa": peor[1] if peor[0] <= 2.5 else None}
        return citas
