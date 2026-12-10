import os
import threading
import webbrowser

import uvicorn


class Lanzador:
    def __init__(self):
        #En un servidor como Render la plataforma define PORT; en una computadora se usa el 8000 local
        self.enServidor = "PORT" in os.environ
        self.puerto = int(os.environ.get("PORT", "8000"))
        self.anfitrion = "0.0.0.0" if self.enServidor else "127.0.0.1"

    def abrirNavegador(self):
        webbrowser.open(f"http://localhost:{self.puerto}")

    def ejecutar(self):
        if not self.enServidor and os.environ.get("RESUMIDOR_SIN_NAVEGADOR") != "1":
            threading.Timer(1.5, self.abrirNavegador).start()
        print(f"Resumidor de Reseñas en http://localhost:{self.puerto}  (Ctrl+C para detener)")
        uvicorn.run("resumidor.api:app", host=self.anfitrion, port=self.puerto, log_level="warning")


if __name__ == "__main__":
    Lanzador().ejecutar()
