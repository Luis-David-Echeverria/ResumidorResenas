import os
import re

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    Image,
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
)

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA_MANUAL = os.path.join(RAIZ, "docs", "manualDeUsuario.md")
RUTA_PDF = os.path.join(RAIZ, "docs", "manualDeUsuario.pdf")
FUENTE = "Helvetica"
FUENTE_NEGRITA = "Helvetica-Bold"
FUENTE_MONO = "Courier"


class GeneradorManual:
    def __init__(self, rutaMarkdown, rutaPdf):
        self.rutaMarkdown = rutaMarkdown
        self.rutaPdf = rutaPdf
        self.carpeta = os.path.dirname(rutaMarkdown)
        self.estilos = self.crearEstilos()
        self.elementos = []

    def crearEstilos(self):
        base = ParagraphStyle("base", fontName=FUENTE, fontSize=10.5, leading=15, alignment=TA_LEFT, spaceAfter=6)
        return {
            "base": base,
            "titulo": ParagraphStyle("titulo", parent=base, fontName=FUENTE_NEGRITA, fontSize=22, leading=27,
                                     spaceAfter=4),
            "subtitulo": ParagraphStyle("subtitulo", parent=base, fontSize=12, leading=16,
                                        textColor=colors.HexColor("#555555"), spaceAfter=18),
            "h2": ParagraphStyle("h2", parent=base, fontName=FUENTE_NEGRITA, fontSize=15, leading=19, spaceBefore=16,
                                 spaceAfter=6),
            "h3": ParagraphStyle("h3", parent=base, fontName=FUENTE_NEGRITA, fontSize=12, leading=15, spaceBefore=10,
                                 spaceAfter=4),
            "codigo": ParagraphStyle("codigo", parent=base, fontName=FUENTE_MONO, fontSize=9, leading=12,
                                     backColor=colors.HexColor("#f2f3f5"), borderPadding=6, leftIndent=4,
                                     spaceBefore=4, spaceAfter=10),
            "pie": ParagraphStyle("pie", parent=base, fontSize=8.5, textColor=colors.HexColor("#777777")),
        }

    def enLinea(self, texto):
        #Convierte negritas, codigo y enlaces de Markdown a las etiquetas de reportlab
        texto = texto.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        texto = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", texto)
        texto = re.sub(r"`(.+?)`", rf'<font face="{FUENTE_MONO}" size="9">\1</font>', texto)
        texto = re.sub(r"\[(.+?)\]\((.+?)\)", r'<link href="\2" color="#3457d5">\1</link>', texto)
        return texto

    def agregarImagen(self, ruta, pie):
        rutaCompleta = os.path.join(self.carpeta, ruta)
        if not os.path.exists(rutaCompleta):
            return
        imagen = Image(rutaCompleta)
        anchoMaximo = 16 * cm
        escala = min(anchoMaximo / imagen.imageWidth, 1.0)
        imagen.drawWidth = imagen.imageWidth * escala
        imagen.drawHeight = imagen.imageHeight * escala
        self.elementos += [Spacer(1, 4), imagen, Paragraph(pie, self.estilos["pie"]), Spacer(1, 8)]

    def cerrarLista(self, lista, numerada):
        if lista:
            elementos = [ListItem(Paragraph(self.enLinea(t), self.estilos["base"]), leftIndent=12) for t in lista]
            self.elementos.append(ListFlowable(elementos, bulletType="1" if numerada else "bullet", leftIndent=14,
                                               bulletFontName=FUENTE, bulletFontSize=10))
            lista.clear()

    def construir(self):
        with open(self.rutaMarkdown, encoding="utf-8") as archivo:
            lineas = archivo.read().splitlines()
        lista, numerada, codigo, enCodigo = [], False, [], False
        for linea in lineas:
            if linea.startswith("```"):
                if enCodigo:
                    self.elementos.append(Preformatted("\n".join(codigo), self.estilos["codigo"]))
                    codigo = []
                enCodigo = not enCodigo
                continue
            if enCodigo:
                codigo.append(linea)
                continue
            esVineta, esNumero = linea.startswith("- "), bool(re.match(r"^\d+\. ", linea))
            if not (esVineta or esNumero):
                self.cerrarLista(lista, numerada)
            if linea.startswith("# "):
                self.elementos.append(Paragraph(self.enLinea(linea[2:]), self.estilos["titulo"]))
            elif linea.startswith("## "):
                self.elementos.append(Paragraph(self.enLinea(linea[3:]), self.estilos["h2"]))
            elif linea.startswith("### "):
                self.elementos.append(Paragraph(self.enLinea(linea[4:]), self.estilos["h3"]))
            elif linea.startswith("> "):
                self.elementos.append(Paragraph(self.enLinea(linea[2:]), self.estilos["subtitulo"]))
            elif linea.startswith("!["):
                pie, ruta = re.match(r"!\[(.*?)\]\((.*?)\)", linea).groups()
                self.agregarImagen(ruta, pie)
            elif linea.strip() == "---":
                self.elementos.append(PageBreak())
            elif esVineta or esNumero:
                numerada = esNumero
                lista.append(re.sub(r"^(- |\d+\. )", "", linea))
            elif linea.strip():
                self.elementos.append(Paragraph(self.enLinea(linea), self.estilos["base"]))
        self.cerrarLista(lista, numerada)

    def ejecutar(self):
        self.construir()
        documento = SimpleDocTemplate(self.rutaPdf, pagesize=letter, leftMargin=2.2 * cm, rightMargin=2.2 * cm,
                                      topMargin=2 * cm, bottomMargin=2 * cm, title="Manual de usuario",
                                      author="Calva Guzmán, Martínez Meneses y Echeverría Pérez")
        documento.build(self.elementos)
        print(f"Manual generado en {self.rutaPdf}")


if __name__ == "__main__":
    GeneradorManual(RUTA_MANUAL, RUTA_PDF).ejecutar()
