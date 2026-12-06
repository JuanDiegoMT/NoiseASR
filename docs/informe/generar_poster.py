"""Póster A1 vertical de NoiseASR (59,4 × 84,1 cm) como PPTX editable.

Solo lee docs/informe/trazabilidad.json, que escribe generar_figuras_preinforme.py con las
corridas del 30 de noviembre de 2026. No mide nada nuevo: cada cifra del póster sale de ese
archivo. Las figuras se dibujan al tamaño en que se imprimen (300 ppp), de modo que los puntos
de letra de las figuras son puntos reales en el papel (ejes y leyendas de 20 a 24 pt, líneas de
4 pt). El texto se ajusta con las métricas de Arial y el programa se detiene si algo no cabe.

Requisitos: python-pptx, qrcode, matplotlib, Pillow y las fuentes Arial de Windows.

Uso, desde la raíz del repositorio:
  python docs/informe/generar_poster.py --pdf

Con --pdf exporta el PDF con PowerPoint (exportar_pdf.ps1), cambia las imágenes que PowerPoint
bajó a 200 ppp por los PNG originales y revisa el resultado con revisar_pdf.py.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import qrcode  # noqa: E402
from lxml import etree  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402
from PIL import ImageFont  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE  # noqa: E402
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN  # noqa: E402
from pptx.oxml.ns import qn  # noqa: E402
from pptx.util import Mm, Pt  # noqa: E402

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
sys.path.insert(0, str(AQUI))
from generar_preinforme import ASIGNATURA, AUTORES, ESCUDO, REFERENCIAS, TITULO  # noqa: E402

TRAZA = AQUI / "trazabilidad.json"
FIG = RAIZ / "results" / "poster" / "figuras"
SALIDA = RAIZ / "docs" / "Poster_NoiseASR_A1_v1.pptx"  # versión 1; la 2 la arma generar_poster_v2.py
REPO = "https://github.com/JuanDiegoMT/NoiseASR"
PROGRAMA = ""  # programa académico; vacío mientras no se confirme
FECHA = "7 de diciembre de 2026"

# Página y rejilla, en milímetros.
ANCHO, ALTO = 594.0, 841.0
MARGEN, CANAL = 16.0, 14.0
COLUMNA = (ANCHO - 2 * MARGEN - CANAL) / 2
X1, X2 = MARGEN, MARGEN + COLUMNA + CANAL
MM_PT = 25.4 / 72

# Dos colores y un gris: azul marino para títulos y DAE, naranja para classical, gris para raw.
AZUL, NARANJA, GRIS, TEXTO, CLARO, BLANCO = "1F3A68", "D9822B", "7F7F7F", "262626", "EEF1F6", "FFFFFF"
RAMAS = {"raw": "raw", "classical": "classical", "dae": "DAE"}
COLOR = {"raw": f"#{GRIS}", "classical": f"#{NARANJA}", "dae": f"#{AZUL}"}
MARCA = {"raw": "o", "classical": "s", "dae": "^"}
RUIDOS = {"white": "Ruido blanco", "hum": "Zumbido de 60 Hz", "environment": "Impulsivo (no visto al entrenar)"}

FUENTES = {False: ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 1000),
           True: ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 1000)}


# ------------------------------------------------------------------ cifras
def coma(x, d=1):
    return f"{x:.{d}f}".replace(".", ",").replace("-", "−")


def pct(x, d=1):
    return f"{coma(100 * x, d)} %"


def cifras(traza):
    """Todas las cifras del póster, leídas de la trazabilidad. Falla si falta alguna."""
    mod, exp = traza["modelos"], traza["experimentos"]
    e0 = {a["rama"]: a for a in exp["E0"]["agregado"] if a["condicion"] == "clean" and not a["referencia"]}
    e1 = [a for a in exp["E1"]["agregado"] if not a["referencia"]]
    e3 = [a for a in exp["E3"]["agregado"] if not a["referencia"]]
    busca = lambda filas, **k: next(a for a in filas if all(a[c] == v for c, v in k.items()))  # noqa: E731
    total_e1 = {r: sum(a["wer"] * a["palabras"] for a in e1 if a["rama"] == r)
                / sum(a["palabras"] for a in e1 if a["rama"] == r) for r in RAMAS}
    c = {
        "horas": traza["datos_smoke"]["particiones"]["train"]["horas"],
        "hablantes_train": traza["datos_smoke"]["particiones"]["train"]["hablantes"],
        "wer_dev": mod["asr"]["defecto_dev"]["wer"],
        "dae_epocas": mod["dae"]["epocas"], "snr_in": mod["dae"]["snr_entrada_db"], "snr_out": mod["dae"]["snr_salida_db"],
        "eer": mod["speaker"]["eer"], "tau": mod["agrupamiento"]["umbral"],
        "e0": e0, "e0_n": exp["E0"]["grabaciones"], "e1_n": exp["E1"]["grabaciones"], "e3_n": exp["E3"]["grabaciones"],
        "e1": e1, "e3": e3, "ic": exp["E1"]["ic95"], "total_e1": total_e1,
        "cpwer": {r: exp["E0"]["cpwer_medio"][f"{r}|False"] for r in RAMAS},
        "rtf": exp["E0"]["rtf_ramas"],
        "dif": exp["E0"]["raw_menos_dae"]["False"]["wer"],
        "e1_condiciones": len({a["condicion"] for a in e1}),
        "runs": {k: exp[k]["run"] for k in ("E0", "E1", "E3")},
        "hum": {r: busca(e1, ruido="hum", snr_db=-10.0, rama=r)["wer"] for r in RAMAS},
        "blanco10": {r: busca(e1, ruido="white", snr_db=10.0, rama=r)["wer"] for r in RAMAS},
        "blanco20": {r: busca(e1, ruido="white", snr_db=20.0, rama=r)["wer"] for r in RAMAS},
        "impulsivo20": {r: busca(e1, ruido="environment", snr_db=20.0, rama=r)["wer"] for r in RAMAS},
        # WER sumado de las 7 SNR con ruido impulsivo, por rama (las conclusiones dicen que el DAE no ayuda).
        "impulsivo_total": {r: sum(a["wer"] * a["palabras"] for a in e1 if a["ruido"] == "environment" and a["rama"] == r)
                            / sum(a["palabras"] for a in e1 if a["ruido"] == "environment" and a["rama"] == r)
                            for r in RAMAS},
        "r64": {fs: busca(e3, rama="raw", snr_db=None, fs=fs, bits=64000 // fs)["wer"] for fs in (4000, 8000, 16000)},
        "b4_min": min(a["wer"] for a in e3 if a["rama"] == "raw" and a["snr_db"] is None and a["bits"] == 4),
        "mejor_e3": busca(e3, rama="raw", snr_db=None, fs=16000, bits=16)["wer"],
    }
    for r in RAMAS:
        assert e0[r]["grabaciones"] == c["e0_n"], "E0 con un número de grabaciones distinto por rama"
    assert c["e1_n"] == c["e3_n"], "El texto supone el mismo número de conversaciones en E1 y E3"
    return c


# ------------------------------------------------------------------ figuras
def estilo_figuras():
    plt.rcParams.update({
        "font.family": "Arial", "font.size": 22, "axes.titlesize": 24, "axes.titleweight": "bold",
        "axes.titlecolor": f"#{AZUL}", "axes.labelsize": 22, "xtick.labelsize": 20, "ytick.labelsize": 20,
        "legend.fontsize": 22, "axes.linewidth": 1.6, "lines.linewidth": 4, "lines.markersize": 11,
        "xtick.major.width": 1.6, "ytick.major.width": 1.6, "xtick.major.size": 7, "ytick.major.size": 7,
        "grid.linewidth": 1.0, "grid.alpha": 0.45, "axes.edgecolor": "#404040", "text.color": f"#{TEXTO}",
        "axes.labelcolor": f"#{TEXTO}", "xtick.color": f"#{TEXTO}", "ytick.color": f"#{TEXTO}",
        "axes.spines.top": False, "axes.spines.right": False, "mathtext.fontset": "custom",
        "mathtext.rm": "Arial", "mathtext.it": "Arial:italic", "mathtext.bf": "Arial:bold",
        "axes.formatter.use_locale": False, "savefig.dpi": 300,
    })


def lienzo(w, h, **kw):
    return plt.subplots(figsize=(w / 25.4, h / 25.4), **kw)


def guardar(fig, nombre):
    FIG.mkdir(parents=True, exist_ok=True)
    ruta = FIG / f"{nombre}.png"
    fig.savefig(ruta, dpi=300, facecolor="white")  # sin bbox_inches: conserva el tamaño físico
    plt.close(fig)
    return ruta


def figura_diagrama(w, h):
    fig, ax = lienzo(w, h)
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    alto_caja = 27.0
    y1, y2, y3 = h - alto_caja / 2 - 1, h / 2, alto_caja / 2 + 1
    tres = [w / 6, w / 2, 5 * w / 6]
    cuatro = [w / 8, 3 * w / 8, 5 * w / 8, 7 * w / 8]
    filas = [
        (y1, tres, 74, [("Audio de entrada", "micrófono o archivo"), ("FFmpeg", "mono, 16 kHz"),
                        ("Canal simulado", "h[n] + ruido + PCM")], ["#EDEDED", "#EDEDED", "#FBE5D0"]),
        (y2, tres, 74, [("raw", "sin mejora"), ("classical", "filtro IIR o FFT"), ("DAE", "autoencoder")],
         ["#DCE3EF"] * 3),
        (y3, cuatro, 56, [("VAD", "WebRTC"), ("Hablantes", "TDNN + coseno"), ("ASR Kaldi", "GMM-HMM"),
                          ("Texto", "por hablante")], ["#EDEDED", "#EDEDED", "#EDEDED", "#FFF4C2"]),
    ]
    for y, xs, ancho_caja, textos, fondos in filas:
        for x, (arriba, abajo), fondo in zip(xs, textos, fondos):
            ax.add_patch(FancyBboxPatch((x - ancho_caja / 2, y - alto_caja / 2), ancho_caja, alto_caja,
                                        boxstyle="round,pad=0,rounding_size=3", fc=fondo, ec=f"#{AZUL}", lw=2.2))
            ax.text(x, y + 4.6, arriba, ha="center", va="center", fontsize=22, fontweight="bold",
                    color=f"#{AZUL}")
            ax.text(x, y - 5.4, abajo, ha="center", va="center", fontsize=20)

    def flecha(a, b):
        ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=26, color="#404040", lw=2.6,
                                     shrinkA=0, shrinkB=0))

    def linea(a, b):
        ax.plot(*zip(a, b), color="#404040", lw=2.6, solid_capstyle="butt")

    for xa, xb in zip(tres, tres[1:]):
        flecha((xa + 37, y1), (xb - 37, y1))
    bus1 = (y1 - alto_caja / 2 + y2 + alto_caja / 2) / 2
    linea((tres[2], y1 - alto_caja / 2), (tres[2], bus1))
    linea((tres[0], bus1), (tres[2], bus1))
    for x in tres:
        flecha((x, bus1), (x, y2 + alto_caja / 2))
    bus2 = (y2 - alto_caja / 2 + y3 + alto_caja / 2) / 2
    for x in tres:
        linea((x, y2 - alto_caja / 2), (x, bus2))
    linea((cuatro[0], bus2), (tres[2], bus2))
    flecha((cuatro[0], bus2), (cuatro[0], y3 + alto_caja / 2))
    for xa, xb in zip(cuatro, cuatro[1:]):
        flecha((xa + 28, y3), (xb - 28, y3))
    return guardar(fig, "poster_diagrama")


def figura_ecuaciones(w, h):
    filas = [
        ("Canal", r"$y[n] = Q_b((h * x)[n] + g\,v[n])$", "muestreada a $f_s$"),
        ("SNR", r"$\mathrm{SNR} = 10\,\log_{10}(P_x\, /\, g^2 P_v)$", "dB"),
        ("PCM", r"$R = f_s\,b \qquad \mathrm{SQNR} \approx 6{,}02\,b + 1{,}76$", "dB, seno"),
        ("Entropía", r"$H(Q) = -\sum_i\, p_i \log_2 p_i \;\leq\; b$", "bit/muestra"),
        ("Shannon [1]", r"$C = B\,\log_2(1 + \mathrm{SNR})$", "bit/s"),
        ("WER", r"$\mathrm{WER} = (S + D + I)\, /\, N$", "palabras"),
        ("DER", r"$\mathrm{DER} = (T_{\mathrm{omit}} + T_{\mathrm{FA}} + T_{\mathrm{conf}})\, /\, T_{\mathrm{voz}}$",
         "segundos"),
    ]
    fig, ax = lienzo(w, h)
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    paso = h / len(filas)
    for i, (nombre, ecuacion, unidad) in enumerate(filas):
        y = h - paso * (i + 0.5)
        if i % 2 == 0:
            ax.add_patch(FancyBboxPatch((0, y - paso / 2), w, paso, boxstyle="square,pad=0", fc=f"#{CLARO}", ec="none"))
        ax.text(3, y, nombre, ha="left", va="center", fontsize=22, fontweight="bold", color=f"#{AZUL}")
        ax.text(58, y, ecuacion, ha="left", va="center", fontsize=26)
        if unidad:
            ax.text(w - 3, y, unidad, ha="right", va="center", fontsize=20, color="#404040")
    return guardar(fig, "poster_ecuaciones")


def figura_e1(c, w, h):
    fig, ejes = lienzo(w, h, ncols=3, sharey=True, layout="constrained")
    for ax, (ruido, titulo) in zip(ejes, RUIDOS.items()):
        for rama, etiqueta in RAMAS.items():
            filas = sorted((a for a in c["e1"] if a["ruido"] == ruido and a["rama"] == rama),
                           key=lambda a: a["snr_db"])
            x = [a["snr_db"] for a in filas]
            ax.plot(x, [100 * a["wer"] for a in filas], marker=MARCA[rama], color=COLOR[rama], label=etiqueta)
            bandas = [(c["ic"].get(f"{a['condicion']}|{rama}") or {}).get("wer") for a in filas]
            if all(bandas):
                ax.fill_between(x, [100 * b[0] for b in bandas], [100 * b[1] for b in bandas], color=COLOR[rama],
                                alpha=0.13, lw=0)
        ax.set_title(titulo)
        ax.set_xlabel("SNR acústica [dB]")
        ax.set_xticks([-10, 0, 10, 20, 30])
        ax.set_ylim(0, 100)
        ax.grid(True)
    ejes[0].set_ylabel("WER [%]")
    ejes[0].legend(loc="lower left", frameon=False, handlelength=2.6)
    return guardar(fig, "poster_e1")


def figura_e3(c, w, h):
    fig, ax = lienzo(w, h, layout="constrained")
    estilo = {4000: (f"#{GRIS}", "o"), 8000: (f"#{NARANJA}", "s"), 16000: (f"#{AZUL}", "^")}
    for fs, (color, marca) in estilo.items():
        puntos = sorted((fs * a["bits"] / 1000, 100 * a["wer"]) for a in c["e3"]
                        if a["rama"] == "raw" and a["snr_db"] is None and a["fs"] == fs)
        ax.plot(*zip(*puntos), marker=marca, color=color, label=f"$f_s$ = {fs // 1000} kHz")
    ax.axvline(64, color="#404040", ls="--", lw=2)
    ax.text(64 * 1.04, 4, "64 kbit/s", fontsize=20, color="#404040", va="bottom")
    ax.set_xscale("log", base=2)
    ax.set_xticks([16, 32, 64, 128, 256], ["16", "32", "64", "128", "256"])
    ax.minorticks_off()
    ax.set_ylim(0, 100)
    ax.set_xlabel(r"Tasa PCM $R = f_s\,b$ [kbit/s]")
    ax.set_ylabel("WER [%]")
    ax.grid(True)
    ax.legend(loc="upper right", frameon=False, handlelength=2.6)
    return guardar(fig, "poster_e3")


def figura_qr():
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=24, border=2)
    qr.add_data(REPO)
    qr.make(fit=True)
    FIG.mkdir(parents=True, exist_ok=True)
    ruta = FIG / "poster_qr.png"
    qr.make_image(fill_color="black", back_color="white").save(ruta)
    return ruta


# ------------------------------------------------------------------ texto en PPTX
@dataclass
class Par:
    runs: list  # [(texto, negrita)]
    pt: float = 26
    vineta: str = ""  # "", "•" o "1." ...
    despues: float = 8  # puntos después del párrafo
    inter: float = 1.18  # interlineado exacto, en múltiplos del tamaño
    color: str = TEXTO
    centrado: bool = False
    colores: dict = field(default_factory=dict)  # índice de run -> color


SANGRIA = 9.0  # mm, para viñetas


def ancho_mm(texto, pt, negrita=False):
    return FUENTES[negrita].getlength(texto) / 1000 * pt * MM_PT


def contar_lineas(runs, pt, ancho):
    """Líneas de un párrafo con ajuste voraz por palabras, como hace PowerPoint."""
    palabras = [(p, b) for t, b, *_ in runs for p in t.split(" ") if p]
    n, linea = 1, 0.0
    for palabra, negrita in palabras:
        w, espacio = ancho_mm(palabra, pt, negrita), ancho_mm(" ", pt, negrita)
        if linea == 0:
            linea = w
        elif linea + espacio + w <= ancho:
            linea += espacio + w
        else:
            n, linea = n + 1, w
        if w > ancho:
            raise SystemExit(f"La palabra «{palabra}» no cabe en {ancho:.0f} mm a {pt} pt")
    return n


def rgb(h):
    return RGBColor.from_string(h)


def caja(slide, x, y, w, parrafos, ancla=MSO_ANCHOR.TOP):
    """Escribe párrafos en un cuadro de texto y devuelve su alto en mm (con interlineado exacto)."""
    tb = slide.shapes.add_textbox(Mm(x), Mm(y), Mm(w), Mm(10))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.auto_size = MSO_AUTO_SIZE.NONE
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = ancla
    alto = 0.0
    for i, par in enumerate(parrafos):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.line_spacing = Pt(par.pt * par.inter)
        p.space_before = Pt(0)
        p.space_after = Pt(par.despues if i < len(parrafos) - 1 else 0)
        p.alignment = PP_ALIGN.CENTER if par.centrado else PP_ALIGN.LEFT
        sangria = SANGRIA if par.vineta else 0.0
        if par.vineta:
            ppr = p._p.get_or_add_pPr()
            ppr.set("marL", str(Mm(sangria)))
            ppr.set("indent", str(-Mm(sangria)))
            fuente = etree.SubElement(ppr, qn("a:buFont"))
            fuente.set("typeface", "Arial")
            if par.vineta == "•":
                etree.SubElement(ppr, qn("a:buChar")).set("char", "•")
            else:
                auto = etree.SubElement(ppr, qn("a:buAutoNum"))
                auto.set("type", "arabicPeriod")
        for j, (texto, negrita, *extra) in enumerate(par.runs):
            r = p.add_run()
            r.text = texto
            f = r.font
            f.name, f.size, f.bold = "Arial", Pt(par.pt), negrita
            f.color.rgb = rgb(par.colores.get(j, par.color))
            rpr = r._r.get_or_add_rPr()
            rpr.set("lang", "es-CO")
            if "sub" in extra:
                rpr.set("baseline", "-25000")  # subíndice, como la s de f_s
        lineas = contar_lineas(par.runs, par.pt, w - sangria - 1.0)  # 1 mm de holgura
        alto += lineas * par.pt * par.inter * MM_PT
        if i < len(parrafos) - 1:
            alto += par.despues * MM_PT
    tb.height = Mm(alto + 0.5)
    return alto


IMAGENES = []  # (archivo, x, y, ancho, alto) en mm de cada imagen puesta en el póster


def imagen(slide, ruta, x, y, w, h):
    slide.shapes.add_picture(str(ruta), Mm(x), Mm(y), Mm(w), Mm(h))
    IMAGENES.append({"archivo": str(ruta), "x": x, "y": y, "w": w, "h": h})


def restaurar_imagenes(pdf, imagenes):
    """Cambia cada imagen del PDF por el PNG original puesto en ese mismo sitio.

    PowerPoint baja las imágenes a 200 ppp al exportar; el PNG original está a 300 ppp o más.
    Empareja por posición (tolerancia de 2 mm) y no mueve nada.
    """
    import pymupdf

    doc = pymupdf.open(pdf)
    page = doc[0]
    a_pt = 72 / 25.4
    pendientes = list(imagenes)
    for xref, *_ in page.get_images(full=True):
        for rect in page.get_image_rects(xref):
            cerca = [e for e in pendientes if max(abs(rect.x0 - e["x"] * a_pt), abs(rect.y0 - e["y"] * a_pt),
                                                   abs(rect.x1 - (e["x"] + e["w"]) * a_pt),
                                                   abs(rect.y1 - (e["y"] + e["h"]) * a_pt)) < 2 * a_pt]
            if len(cerca) != 1:
                raise SystemExit(f"No sé qué imagen original va en {rect} ({len(cerca)} candidatas)")
            page.replace_image(xref, filename=cerca[0]["archivo"])
            pendientes.remove(cerca[0])
    if pendientes:
        raise SystemExit(f"Imágenes sin su lugar en el PDF: {[e['archivo'] for e in pendientes]}")
    page.clean_contents(sanitize=True)  # replace_image deja una copia sin usar de cada imagen
    temporal = Path(pdf).with_suffix(".tmp.pdf")
    doc.save(temporal, garbage=4, deflate=True)
    doc.close()
    temporal.replace(pdf)


def exportar_y_revisar(pptx):
    import subprocess

    from revisar_pdf import revisar

    pdf = pptx.with_suffix(".pdf")
    ps1 = AQUI / "exportar_pdf.ps1"
    salida = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ps1),
                             "-Archivo", str(pptx), "-Salida", str(pdf)], capture_output=True, text=True,
                            timeout=600)
    print(salida.stdout.strip())
    if salida.returncode != 0 or not pdf.exists():
        raise SystemExit(f"PowerPoint no exportó el PDF:\n{salida.stderr}")
    restaurar_imagenes(pdf, IMAGENES)
    fallas = revisar(pdf, 300, 20, ANCHO / 10, ALTO / 10)
    if fallas:
        raise SystemExit("El PDF no cumple:\n  - " + "\n  - ".join(fallas))
    print(f"PDF listo para imprimir: {pdf}")


def rectangulo(slide, x, y, w, h, color):
    s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Mm(x), Mm(y), Mm(w), Mm(h))
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(color)
    s.line.fill.background()
    s.shadow.inherit = False
    return s


class Columna:
    """Flujo vertical de una columna: cada bloque baja el cursor."""

    def __init__(self, slide, x, y, w):
        self.slide, self.x, self.y, self.w = slide, x, y, w

    def titulo(self, texto):
        alto = caja(self.slide, self.x, self.y, self.w, [Par([(texto, True)], pt=40, inter=1.0, color=AZUL)])
        rectangulo(self.slide, self.x, self.y + alto + 1.8, self.w, 1.2, AZUL)
        self.y += alto + 1.8 + 1.2 + 5.0

    def subtitulo(self, texto):
        self.y += caja(self.slide, self.x, self.y, self.w, [Par([(texto, True)], pt=28, inter=1.1, color=AZUL)]) + 3

    def texto(self, parrafos, despues=7.0):
        self.y += caja(self.slide, self.x, self.y, self.w, parrafos) + despues

    def imagen(self, ruta, alto, despues=3.0):
        imagen(self.slide, ruta, self.x, self.y, self.w, alto)
        self.y += alto + despues


def tabla_e0(slide, x, y, w, c):
    cab = ["Rama", "WER", "DER", "cpWER", "Conteo", "RTF"]
    valores = {r: [c["e0"][r]["wer"], c["e0"][r]["der"], c["cpwer"][r],
                   c["e0"][r]["conteo_exacto"], c["rtf"][r]] for r in RAMAS}
    mejor = [min, min, min, max, min]
    filas = [cab]
    negritas = set()
    for i, (rama, etiqueta) in enumerate(RAMAS.items(), start=1):
        v = valores[rama]
        n = round(v[3] * c["e0_n"])
        filas.append([etiqueta, pct(v[0]), pct(v[1]), pct(v[2]), f"{n} de {c['e0_n']}", coma(v[4], 2)])
        for j in range(5):
            if v[j] == mejor[j](valores[r][j] for r in RAMAS):
                negritas.add((i, j + 1))
    anchos = [52, 42, 42, 46, 52, w - 234]
    alto_fila = 13.0
    gt = slide.shapes.add_table(len(filas), len(cab), Mm(x), Mm(y), Mm(w), Mm(alto_fila * len(filas)))
    tbl = gt.table
    tbl.first_row = True
    tbl.horz_banding = False
    for j, a in enumerate(anchos):
        tbl.columns[j].width = Mm(a)
    for i, fila in enumerate(filas):
        tbl.rows[i].height = Mm(alto_fila)
        for j, valor in enumerate(fila):
            celda = tbl.cell(i, j)
            celda.fill.solid()
            celda.fill.fore_color.rgb = rgb(AZUL if i == 0 else (CLARO if i % 2 == 0 else BLANCO))
            celda.vertical_anchor = MSO_ANCHOR.MIDDLE
            celda.margin_left = celda.margin_right = Mm(2)
            celda.margin_top = celda.margin_bottom = Mm(0.5)
            p = celda.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = valor
            r.font.name, r.font.size = "Arial", Pt(24)
            r.font.bold = i == 0 or j == 0 or (i, j) in negritas
            r.font.color.rgb = rgb(BLANCO if i == 0 else (AZUL if (i, j) in negritas or j == 0 else TEXTO))
            if ancho_mm(valor, 24, True) > anchos[j] - 4:
                raise SystemExit(f"«{valor}» no cabe en la columna {cab[j]} de la tabla")
    return alto_fila * len(filas)


# ------------------------------------------------------------------ póster
def encabezado(slide):
    alto_logo = 64.0  # el escudo mide 590 × 757 px: a 64 mm de alto queda a 300 ppp
    imagen(slide, ESCUDO, MARGEN, 15, alto_logo * 590 / 757, alto_logo)
    x = MARGEN + alto_logo * 590 / 757 + 10
    w = ANCHO - MARGEN - x
    partes = TITULO.split(" reconocimiento ")
    lineas_titulo = [f"{partes[0]} reconocimiento", partes[1]]
    for linea in lineas_titulo:
        if ancho_mm(linea, 72, True) > w - 2:
            raise SystemExit(f"El título «{linea}» no cabe a 72 pt en {w:.0f} mm")
    lugar = "Universidad Nacional de Colombia · Facultad de Ingeniería"
    lugar += f" · {PROGRAMA}" if PROGRAMA else " · Sede Bogotá"
    pars = [Par([(t, True)], pt=72, inter=1.0, despues=0, color=AZUL) for t in lineas_titulo]
    pars[-1].despues = 6
    pars += [
        Par([(" · ".join(a for a, _ in AUTORES), True)], pt=34, inter=1.15, despues=4),
        Par([(f"{ASIGNATURA} (2025994, grupo 01) · Docente: Oswaldo Rojas Camacho", False)], pt=24, inter=1.2,
            despues=0),
        Par([(f"{lugar} · 2026-II", False)], pt=24, inter=1.2, despues=0),
    ]
    for par in pars[2:]:
        texto = par.runs[0][0]
        if ancho_mm(texto, par.pt, par.runs[0][1]) > w - 2:
            raise SystemExit(f"La línea «{texto}» no cabe en el encabezado")
    alto = caja(slide, x, 14, w, pars)
    fondo = max(15 + alto_logo, 14 + alto) + 4
    rectangulo(slide, MARGEN, fondo, ANCHO - 2 * MARGEN, 2.5, AZUL)
    return fondo + 2.5 + 7


def construir(traza):
    c = cifras(traza)
    estilo_figuras()
    prs = Presentation()
    prs.slide_width, prs.slide_height = Mm(ANCHO), Mm(ALTO)
    prs.core_properties.title = f"Póster: {TITULO}"
    prs.core_properties.author = " y ".join(a for a, _ in AUTORES)
    prs.core_properties.language = "es-CO"
    prs._element.set("autoCompressPictures", "0")  # que PowerPoint no comprima las imágenes al guardar
    slide = prs.slides.add_slide(prs.slide_layouts[6])

    y0 = encabezado(slide)
    e0, rtf = c["e0"], c["rtf"]

    # ---- columna izquierda: introducción y modelo del sistema
    izq = Columna(slide, X1, y0, COLUMNA)
    izq.titulo("Introducción y problema")
    izq.texto([
        Par([("Un reconocedor de voz (ASR) se equivoca más si la señal llega con ruido, filtrada o con "
              "pocos bits. NoiseASR trata esa entrada como un canal y mide su efecto en conversaciones en "
              "inglés.", False)], pt=24, despues=6),
        Par([("Objetivo: ", True), ("decir quién habla y qué dice, y comparar tres entradas: sin mejora "
                                     "(raw), filtro clásico (classical) y autoencoder (DAE).", False)],
            pt=24, colores={0: AZUL}),
    ])
    izq.titulo("Modelo del sistema")
    alto_diagrama = 124
    izq.imagen(figura_diagrama(COLUMNA, alto_diagrama), alto_diagrama, despues=3)
    izq.texto([Par([("Las tres ramas comparten VAD, hablantes y Kaldi. Todo corre en CPU con Python, PyTorch, "
                     "Kaldi, FFmpeg y FastAPI.", False)], pt=22, color="404040")], despues=4)

    # ---- columna derecha: marco teórico y metodología
    der = Columna(slide, X2, y0, COLUMNA)
    der.titulo("Marco teórico")
    alto_ecuaciones = 96
    der.imagen(figura_ecuaciones(COLUMNA, alto_ecuaciones), alto_ecuaciones, despues=6)
    der.titulo("Metodología")
    vin = {"pt": 24, "vineta": "•", "despues": 4}
    der.texto([
        Par([("Datos: ", True), (f"Mini LibriSpeech, perfil smoke: {coma(c['horas'], 1)} h y "
                                 f"{c['hablantes_train']} hablantes. Ruido generado: blanco, rosa y zumbido al "
                                 "entrenar; impulsivo solo en prueba.", False)], **vin),
        Par([("ASR: ", True), (f"Kaldi [2] GMM-HMM, MFCC + CMVN + deltas; WER en desarrollo "
                               f"{pct(c['wer_dev'])}.", False)], **vin),
        Par([("DAE: ", True), (f"autoencoder convolucional [3], Adam, {c['dae_epocas']} épocas; SNR "
                               f"{coma(c['snr_in'])} → {coma(c['snr_out'])} dB.", False)], **vin),
        Par([("Hablantes: ", True), (f"TDNN (EER {pct(c['eer'])}) y agrupamiento coseno, "
                                     f"τ = {coma(c['tau'], 2)}.", False)], **vin),
        Par([("Pruebas: ", True), (f"E0 sin ruido ({c['e0_n']} conversaciones); E1 con 3 ruidos y 7 SNR, de "
                                   "−10 a 30 dB; E3 con f", False), ("s", False, "sub"),
             (f" de 4 a 16 kHz y b de 4 a 16 bit ({c['e1_n']} conversaciones).", False)],
            **(vin | {"despues": 0})),
    ], despues=4)
    print(f"Columna izquierda hasta {izq.y:.0f} mm; derecha hasta {der.y:.0f} mm")

    # ---- banda de resultados, a todo el ancho
    y_res = max(izq.y, der.y) + 2
    res = Columna(slide, X1, y_res, ANCHO - 2 * MARGEN)
    res.titulo("Resultados y análisis")
    fila1 = res.y
    a = Columna(slide, X1, fila1, COLUMNA)
    a.subtitulo(f"Sin ruido (E0, {c['e0_n']} conversaciones)")
    a.y += tabla_e0(slide, a.x, a.y, a.w, c) + 4
    d = c["dif"]
    a.texto([
        Par([("raw da el menor WER; DAE, la menor DER y el mejor conteo.", True)], pt=24, color=AZUL, despues=5),
        Par([(f"Turnos estimados por el sistema. Conteo: número exacto de hablantes. WER raw − DAE: "
              f"{coma(d['mean_difference_pp'])} pp, IC 95 % [{coma(d['ci95_pp'][0])}; {coma(d['ci95_pp'][1])}], "
              "no concluyente.", False)], pt=22, color="404040"),
    ])
    b = Columna(slide, X2, fila1, COLUMNA)
    b.subtitulo("Cuantización PCM (E3, sin ruido, raw)")
    alto_e3 = 92
    b.imagen(figura_e3(c, COLUMNA, alto_e3), alto_e3)
    r64 = c["r64"]
    b.texto([Par([("A 64 kbit/s: ", True),
                  (f"8 kHz y 8 bit, {pct(r64[8000])}; 4 kHz y 16 bit, {pct(r64[4000])}; 16 kHz y 4 bit, "
                   f"{pct(r64[16000])}. Con 4 bit, nunca menos de {pct(c['b4_min'])}.", False)], pt=24,
                 colores={0: AZUL})])
    print(f"Fila E0/E3: izquierda hasta {a.y:.0f} mm; derecha hasta {b.y:.0f} mm")
    e1 = Columna(slide, X1, max(a.y, b.y) + 1, ANCHO - 2 * MARGEN)
    e1.subtitulo(f"Ruido acústico (E1, {c['e1_n']} conversaciones, {c['e1_condiciones']} condiciones)")
    alto_e1 = 108
    e1.imagen(figura_e1(c, e1.w, alto_e1), alto_e1)
    hum, b20, imp, tot = c["hum"], c["blanco20"], c["impulsivo20"], c["total_e1"]
    it = c["impulsivo_total"]
    assert it["dae"] >= it["raw"], "Las conclusiones dicen que el DAE no ayuda con ruido impulsivo"
    assert imp["dae"] > imp["raw"] > imp["classical"], "El texto compara así las ramas con impulsivo a 20 dB"
    e1.texto([
        Par([("El DAE baja el WER con zumbido y con ruido blanco moderado: ", True),
             (f"{pct(hum['dae'])} frente a {pct(hum['raw'])} de raw con zumbido a −10 dB; {pct(b20['dae'])} "
              f"frente a {pct(b20['raw'])} con ruido blanco a 20 dB. Con ruido impulsivo a 20 dB el DAE sube a "
              f"{pct(imp['dae'])} (raw {pct(imp['raw'])}) y classical baja a {pct(imp['classical'])}. WER de todo "
              f"E1: raw {pct(tot['raw'])}, classical {pct(tot['classical'])}, DAE {pct(tot['dae'])}. Bandas: "
              f"IC 95 % con {c['e1_n']} grabaciones, solo orientativo.", False)], pt=24, colores={0: AZUL}),
    ], despues=4)

    # ---- conclusiones y referencias
    y_fin = e1.y + 1
    con = Columna(slide, X1, y_fin, COLUMNA)
    con.titulo("Conclusiones")
    rtf_min, rtf_max = min(rtf.values()), max(rtf.values())
    n_dae = round(e0["dae"]["conteo_exacto"] * c["e0_n"])
    num = {"pt": 24, "vineta": "1.", "despues": 4}
    con.texto([
        Par([(f"El sistema completo funciona en CPU; sin ruido va más rápido que el tiempo real (RTF "
              f"{coma(rtf_min, 2)} a {coma(rtf_max, 2)}).", False)], **num),
        Par([(f"Sin ruido, limpiar no mejora el texto: raw {pct(e0['raw']['wer'])}, classical "
              f"{pct(e0['classical']['wer'])}. El DAE cuenta bien {n_dae} de {c['e0_n']}.", False)], **num),
        Par([("Con zumbido o ruido blanco moderado gana el DAE; con un ruido que no vio al entrenar, no "
              "ayuda.", False)], **num),
        Par([("A igual tasa R conviene equilibrar f", False), ("s", False, "sub"),
             (" y b. Faltan más grabaciones para afinar los intervalos.", False)], **(num | {"despues": 0})),
    ], despues=0)
    ref = Columna(slide, X2, y_fin, COLUMNA)
    ref.titulo("Referencias y contacto")
    refs = ["C. E. Shannon, «A mathematical theory of communication», Bell Syst. Tech. J., vol. 27, "
            "pp. 379–423, 1948.",
            "D. Povey et al., «The Kaldi speech recognition toolkit», en Proc. IEEE ASRU, 2011.",
            "P. Vincent, H. Larochelle, Y. Bengio y P.-A. Manzagol, «Extracting and composing robust features "
            "with denoising autoencoders», en Proc. ICML, 2008, pp. 1096–1103."]
    for clave, texto in zip(("shannon", "kaldi", "vincent"), refs):  # mismas obras que el informe
        assert texto.split("«")[1].split("»")[0] in REFERENCIAS[clave][0], clave
    lado_qr = 44.0
    y_qr = ref.y
    alto_refs = caja(slide, ref.x, ref.y, ref.w - lado_qr - 6,
                     [Par([(f"[{i}] {t}", False)], pt=20, inter=1.12, despues=3) for i, t in enumerate(refs, 1)])
    imagen(slide, figura_qr(), ref.x + ref.w - lado_qr, y_qr, lado_qr, lado_qr)
    ref.y += max(alto_refs, lado_qr) + 4
    correos = " · ".join(correo for _, correo in AUTORES)
    ref.texto([Par([("github.com/JuanDiegoMT/NoiseASR", True)], pt=22, inter=1.12, despues=1, color=AZUL),
               Par([(correos, False)], pt=22, inter=1.12)], despues=0)

    pie = ("Todas las cifras salen de las corridas smoke del 30 de noviembre de 2026; detalle en "
           f"docs/informe/trazabilidad.json. Bogotá D. C., {FECHA}.")
    if contar_lineas([(pie, False)], 20, ANCHO - 2 * MARGEN - 1) > 1:
        raise SystemExit("El pie debe caber en una línea")
    y_pie = ALTO - MARGEN + 2 - 20 * 1.15 * MM_PT
    print(f"Conclusiones hasta {con.y:.0f} mm; referencias hasta {ref.y:.0f} mm")
    alto_pie = caja(slide, X1, y_pie, ANCHO - 2 * MARGEN, [Par([(pie, False)], pt=20, inter=1.15, color="595959")])
    fondo = max(con.y, ref.y)
    print(f"Encabezado hasta {y0:.0f} mm; resultados desde {y_res:.0f} mm; conclusiones desde {y_fin:.0f} mm")
    print(f"Contenido hasta {fondo:.0f} mm; pie de {y_pie:.0f} a {y_pie + alto_pie:.0f} mm (página {ALTO:.0f} mm)")
    if fondo > y_pie - 3:
        raise SystemExit(f"No cabe: el contenido llega a {fondo:.0f} mm y el pie empieza en {y_pie:.0f} mm")
    if y_pie + alto_pie > ALTO - MARGEN + 2:
        raise SystemExit("El pie se sale del margen inferior")
    print("WER de todo E1:", {k: round(100 * v, 1) for k, v in c["total_e1"].items()})
    return prs


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--salida", type=Path, default=SALIDA)
    cli.add_argument("--pdf", action="store_true",
                     help="exporta también el PDF con PowerPoint, le devuelve las imágenes de 300 ppp y lo revisa")
    args = cli.parse_args()
    traza = json.loads(TRAZA.read_text(encoding="utf-8"))
    prs = construir(traza)
    args.salida = args.salida.resolve()
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    prs.save(args.salida)
    print(f"Póster en {args.salida}; figuras en {FIG}")
    if args.pdf:
        exportar_y_revisar(args.salida)


if __name__ == "__main__":
    main()
