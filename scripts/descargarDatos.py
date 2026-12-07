import os
import urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL_BASE = "https://huggingface.co/datasets/hienbm/SemEval-2016/resolve/main/"
ARCHIVOS = ("restaurants_spanish_training.xml", "restaurants_spanish_test.xml")


class DescargadorSemEval:
    def __init__(self, carpetaDestino):
        self.carpetaDestino = carpetaDestino

    def descargar(self):
        os.makedirs(self.carpetaDestino, exist_ok=True)
        for nombre in ARCHIVOS:
            ruta = os.path.join(self.carpetaDestino, nombre)
            if os.path.exists(ruta):
                print("Ya existe", nombre)
                continue
            urllib.request.urlretrieve(URL_BASE + nombre, ruta)
            print("Descargado", nombre, os.path.getsize(ruta), "bytes")


if __name__ == "__main__":
    DescargadorSemEval(os.path.join(RAIZ, "datos", "crudos")).descargar()
