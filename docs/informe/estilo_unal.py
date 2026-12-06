"""Estilo compartido del póster V2 y de las diapositivas de NoiseASR.

Colores tomados del escudo de la Universidad (verde institucional, verde oscuro, rojo alterno y
gris), como pide la guía de identidad visual de la UNAL. Las figuras se dibujan al tamaño en que
se muestran, así que los puntos de letra de matplotlib son puntos reales en el papel o la
pantalla. Solo se leen datos ya medidos: trazabilidad.json, los WAV de una corrida de E1 y el
registro de la prueba de la API.
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE  # noqa: E402
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN  # noqa: E402
from pptx.util import Mm, Pt  # noqa: E402

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parents[1]
EXTRA = AQUI / "trazabilidad_extra.json"  # espectrograma real y prueba de la API

# Colores del escudo (muestreados de docs/informe/recursos/escudo.png).
VERDE, VERDE_OSC, ROJO, GRIS = "94B43B", "3E6B3F", "9E1B32", "575756"
TEXTO, SUAVE, FONDO, FONDO_VERDE, BLANCO = "262626", "4D4D4D", "F2F2F2", "EEF3E2", "FFFFFF"
RAMAS = {"raw": "raw", "classical": "classical", "dae": "DAE"}
LINEA = {"raw": ("#7A7A7A", "o", (0, (4, 2))), "classical": (f"#{ROJO}", "s", "-"),
         "dae": (f"#{VERDE_OSC}", "^", "-")}
RUIDOS = {"white": "Ruido blanco", "hum": "Zumbido de 60 Hz", "environment": "Impulsivo (nuevo)"}


def rgb(h):
    return RGBColor.from_string(h)


def coma(x, d=1):
    return f"{x:.{d}f}".replace(".", ",").replace("-", "−")


def pct(x, d=1):
    return f"{coma(100 * x, d)} %"


# ------------------------------------------------------------------ figuras
def estilo(base):
    """rcParams de matplotlib con letra base de `base` puntos."""
    plt.rcParams.update({
        "font.family": "Arial", "font.size": base, "axes.titlesize": base + 1, "axes.titleweight": "bold",
        "axes.titlecolor": f"#{VERDE_OSC}", "axes.labelsize": base, "xtick.labelsize": base - 2,
        "ytick.labelsize": base - 2, "legend.fontsize": base - 1, "axes.linewidth": 1.4,
        "lines.linewidth": max(2.5, base / 6), "lines.markersize": base / 2.2, "grid.linewidth": 0.9,
        "grid.alpha": 0.5, "grid.color": "#BFBFBF", "axes.edgecolor": "#595959", "text.color": f"#{TEXTO}",
        "axes.labelcolor": f"#{TEXTO}", "xtick.color": f"#{TEXTO}", "ytick.color": f"#{TEXTO}",
        "axes.spines.top": False, "axes.spines.right": False, "mathtext.fontset": "custom",
        "mathtext.rm": "Arial", "mathtext.it": "Arial:italic", "mathtext.bf": "Arial:bold", "savefig.dpi": 300,
    })


def lienzo(w, h, **kw):
    return plt.subplots(figsize=(w / 25.4, h / 25.4), **kw)


def guardar(fig, carpeta, nombre):
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{nombre}.png"
    fig.savefig(ruta, dpi=300, facecolor="white")  # sin bbox_inches: conserva el tamaño físico
    plt.close(fig)
    return ruta


def caja_diagrama(ax, x, y, w, h, arriba, abajo, fondo, base):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=2",
                                fc=fondo, ec=f"#{VERDE_OSC}", lw=1.8))
    if abajo:
        ax.text(x, y + h * 0.17, arriba, ha="center", va="center", fontsize=base, fontweight="bold",
                color=f"#{VERDE_OSC}")
        ax.text(x, y - h * 0.2, abajo, ha="center", va="center", fontsize=base - 2)
    else:
        ax.text(x, y, arriba, ha="center", va="center", fontsize=base, fontweight="bold", color=f"#{VERDE_OSC}")


def flecha(ax, a, b, base):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=base, color="#404040", lw=2,
                                 shrinkA=0, shrinkB=0))


def figura_diagrama_vertical(carpeta, w, h, base=20):
    """Diagrama de bloques en columna: entrada, canal, tres ramas, VAD, hablantes, Kaldi, texto."""
    fig, ax = lienzo(w, h)
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, w), ylim=(0, h))
    ax.axis("off")
    filas = [[("Audio de entrada", "micrófono o archivo", FONDO)],
             [("Canal simulado", "h[n] + ruido + PCM", "FBE3E7")],
             [("raw", "sin mejora", FONDO_VERDE), ("classical", "filtro IIR", FONDO_VERDE),
              ("DAE", "autoencoder", FONDO_VERDE)],
             [("VAD", "WebRTC", FONDO)], [("Hablantes", "TDNN + coseno", FONDO)],
             [("ASR Kaldi", "GMM-HMM", FONDO)], [("Texto por hablante", "", "FFF2C7")]]
    paso = h / len(filas)
    alto = paso * 0.74
    centros = []
    for i, fila in enumerate(filas):
        y = h - paso * (i + 0.5)
        n = len(fila)
        ancho = (w - 4) / n - 3 if n > 1 else w * 0.62
        xs = [w / 2] if n == 1 else [2 + (w - 4) * (k + 0.5) / n for k in range(n)]
        for x, (arriba, abajo, fondo) in zip(xs, fila):
            caja_diagrama(ax, x, y, ancho, alto, arriba, abajo, f"#{fondo}", base)
        centros.append((xs, y))
    for (xs_a, ya), (xs_b, yb) in zip(centros, centros[1:]):
        for xa in xs_a:
            for xb in xs_b:
                if len(xs_a) == 1 or len(xs_b) == 1:
                    flecha(ax, (xa, ya - alto / 2), (xb, yb + alto / 2), base)
    return guardar(fig, carpeta, f"diagrama_vertical_{int(w)}x{int(h)}")


def figura_diagrama_horizontal(carpeta, w, h, base=16):
    """Diagrama de bloques en tres filas, para un espacio ancho (diapositivas)."""
    fig, ax = lienzo(w, h)
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, w), ylim=(0, h))
    ax.axis("off")
    alto = h / 4.2
    y1, y2, y3 = h - alto / 2 - 1, h / 2, alto / 2 + 1
    tres = [w / 6, w / 2, 5 * w / 6]
    cuatro = [w / 8, 3 * w / 8, 5 * w / 8, 7 * w / 8]
    a3, a4 = w / 3 - 8, w / 4 - 7
    for x, (t, s, f) in zip(tres, [("Audio de entrada", "micrófono o archivo", FONDO),
                                   ("FFmpeg", "mono, 16 kHz", FONDO), ("Canal simulado", "h[n] + ruido + PCM", "FBE3E7")]):
        caja_diagrama(ax, x, y1, a3, alto, t, s, f"#{f}", base)
    for x, (t, s) in zip(tres, [("raw", "sin mejora"), ("classical", "filtro clásico"), ("DAE", "autoencoder")]):
        caja_diagrama(ax, x, y2, a3, alto, t, s, f"#{FONDO_VERDE}", base)
    for x, (t, s, f) in zip(cuatro, [("VAD", "WebRTC", FONDO), ("Hablantes", "TDNN + coseno", FONDO),
                                     ("ASR Kaldi", "GMM-HMM", FONDO), ("Texto", "por hablante", "FFF2C7")]):
        caja_diagrama(ax, x, y3, a4, alto, t, s, f"#{f}", base)
    for xa, xb in zip(tres, tres[1:]):
        flecha(ax, (xa + a3 / 2, y1), (xb - a3 / 2, y1), base)
    bus1 = (y1 + y2) / 2
    ax.plot([tres[2], tres[2]], [y1 - alto / 2, bus1], color="#404040", lw=2)
    ax.plot([tres[0], tres[2]], [bus1, bus1], color="#404040", lw=2)
    for x in tres:
        flecha(ax, (x, bus1), (x, y2 + alto / 2), base)
    bus2 = (y2 + y3) / 2
    for x in tres:
        ax.plot([x, x], [y2 - alto / 2, bus2], color="#404040", lw=2)
    ax.plot([cuatro[0], tres[2]], [bus2, bus2], color="#404040", lw=2)
    flecha(ax, (cuatro[0], bus2), (cuatro[0], y3 + alto / 2), base)
    for xa, xb in zip(cuatro, cuatro[1:]):
        flecha(ax, (xa + a4 / 2, y3), (xb - a4 / 2, y3), base)
    return guardar(fig, carpeta, f"diagrama_horizontal_{int(w)}x{int(h)}")


ECUACIONES = [
    ("Canal", r"$y[n] = Q_b((h * x)[n] + g\,v[n])$"),
    ("SNR", r"$\mathrm{SNR} = 10\,\log_{10}(P_x\, /\, g^2 P_v)$  dB"),
    ("PCM", r"$R = f_s\,b, \quad \mathrm{SQNR} \approx 6{,}02\,b + 1{,}76$  dB"),
    ("Entropía", r"$H(Q) = -\sum_i p_i \log_2 p_i \;\leq\; b$"),
    ("Shannon [1]", r"$C = B\,\log_2(1 + \mathrm{SNR})$  bit/s"),
    ("WER", r"$(S + D + I)\, /\, N$"),
    ("DER", r"$(T_{\mathrm{omit}} + T_{\mathrm{FA}} + T_{\mathrm{conf}})\, /\, T_{\mathrm{voz}}$"),
]


def figura_ecuaciones(carpeta, w, h, base=22, filas=ECUACIONES):
    fig, ax = lienzo(w, h)
    fig.subplots_adjust(0, 0, 1, 1)
    ax.set(xlim=(0, w), ylim=(0, h))
    ax.axis("off")
    paso = h / len(filas)
    columna = max(ancho_texto(n, base) for n, _ in filas) + 8
    for i, (nombre, ecuacion) in enumerate(filas):
        y = h - paso * (i + 0.5)
        if i % 2 == 0:
            ax.add_patch(FancyBboxPatch((0, y - paso / 2), w, paso, boxstyle="square,pad=0", fc=f"#{FONDO}",
                                        ec="none"))
        ax.text(3, y, nombre, ha="left", va="center", fontsize=base, fontweight="bold", color=f"#{VERDE_OSC}")
        ax.text(columna, y, ecuacion, ha="left", va="center", fontsize=base + 2)
    return guardar(fig, carpeta, f"ecuaciones_{int(w)}x{int(h)}")


def ancho_texto(texto, pt):
    from PIL import ImageFont

    fuente = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 1000)
    return fuente.getlength(texto) / 1000 * pt * 25.4 / 72


def figura_e1(c, carpeta, w, h, base=20):
    fig, ejes = lienzo(w, h, ncols=3, sharey=True, layout="constrained")
    for ax, (ruido, titulo) in zip(ejes, RUIDOS.items()):
        for rama, etiqueta in RAMAS.items():
            color, marca, trazo = LINEA[rama]
            filas = sorted((a for a in c["e1"] if a["ruido"] == ruido and a["rama"] == rama), key=lambda a: a["snr_db"])
            x = [a["snr_db"] for a in filas]
            ax.plot(x, [100 * a["wer"] for a in filas], marker=marca, color=color, ls=trazo, label=etiqueta)
            bandas = [(c["ic"].get(f"{a['condicion']}|{rama}") or {}).get("wer") for a in filas]
            if all(bandas):
                ax.fill_between(x, [100 * b[0] for b in bandas], [100 * b[1] for b in bandas], color=color,
                                alpha=0.12, lw=0)
        ax.set_title(titulo)
        ax.set_xlabel("SNR acústica [dB]")
        ax.set_xticks([-10, 0, 10, 20, 30])
        ax.set_ylim(0, 100)
        ax.grid(True)
    ejes[0].set_ylabel("WER [%]")
    ejes[0].legend(loc="lower left", frameon=False, handlelength=2.8)
    return guardar(fig, carpeta, f"e1_{int(w)}x{int(h)}")


def figura_e3(c, carpeta, w, h, base=20):
    fig, ax = lienzo(w, h, layout="constrained")
    estilos = {4000: ("#7A7A7A", "o", (0, (4, 2))), 8000: (f"#{ROJO}", "s", "-"), 16000: (f"#{VERDE_OSC}", "^", "-")}
    for fs, (color, marca, trazo) in estilos.items():
        puntos = sorted((fs * a["bits"] / 1000, 100 * a["wer"]) for a in c["e3"]
                        if a["rama"] == "raw" and a["snr_db"] is None and a["fs"] == fs)
        ax.plot(*zip(*puntos), marker=marca, color=color, ls=trazo, label=f"$f_s$ = {fs // 1000} kHz")
    ax.axvline(64, color="#404040", ls=":", lw=2)
    ax.text(64 * 1.05, 4, "64 kbit/s", fontsize=base - 2, color="#404040", va="bottom")
    ax.set_xscale("log", base=2)
    ax.set_xticks([16, 32, 64, 128, 256], ["16", "32", "64", "128", "256"])
    ax.minorticks_off()
    ax.set(ylim=(0, 100), xlabel=r"Tasa PCM $R = f_s\,b$ [kbit/s]", ylabel="WER [%]")
    ax.grid(True)
    ax.legend(loc="lower left", frameon=False, handlelength=2.8)  # abajo a la izquierda no hay puntos
    return guardar(fig, carpeta, f"e3_{int(w)}x{int(h)}")


def figura_espectrogramas(extra, carpeta, w, h, base=20, variantes=("limpia", "ruido", "dae"), vertical=False):
    """Espectrogramas de audio real de la corrida E1 (WAV guardados por el benchmark)."""
    from scipy import signal
    from scipy.io import wavfile

    esp = extra["espectrograma"]
    titulos = {"limpia": "Voz limpia", "ruido": f"Con {esp['ruido_texto']}", "dae": "Salida del DAE"}
    n = len(variantes)
    fig, ejes = lienzo(w, h, nrows=n if vertical else 1, ncols=1 if vertical else n, sharex=True, sharey=True,
                       layout="constrained")
    ejes = np.atleast_1d(ejes)
    for ax, v in zip(ejes, variantes):
        fs, x = wavfile.read(esp["archivos"][v])
        x = x.astype(np.float64) / 32768.0 if x.dtype == np.int16 else x.astype(np.float64)
        x = x[int(esp["desde_s"] * fs): int(esp["hasta_s"] * fs)]
        f, t, z = signal.stft(x, fs, nperseg=512, noverlap=384)
        db = 20 * np.log10(np.abs(z) + 1e-6)
        ax.pcolormesh(t + esp["desde_s"], f / 1000, db, cmap="magma", vmin=esp["vmin_db"], vmax=esp["vmax_db"],
                      shading="auto", rasterized=True)
        ax.set_title(titulos[v])
        ax.set_ylim(0, 8)
        ax.set_xlim(esp["desde_s"], esp["hasta_s"])
        ax.set_xticks(np.arange(esp["desde_s"], esp["hasta_s"], 2))  # sin la última marca: no choca con el panel vecino
        if vertical or ax is ejes[0]:
            ax.set_ylabel("f [kHz]")
        if not vertical or ax is ejes[-1]:
            ax.set_xlabel("t [s]")
    return guardar(fig, carpeta, f"espectrogramas_{'_'.join(variantes)}_{int(w)}x{int(h)}")


# ------------------------------------------------------------------ datos extra (ya medidos)
def leer_csv(ruta):
    with open(ruta, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def datos_extra(traza, clon=None, condicion="white_10dB", grabacion="syn_test_0000", desde=0.0, hasta=6.0):
    """Lee el audio real de una condición de E1 y el último registro de la prueba de la API.

    Escribe docs/informe/trazabilidad_extra.json para que cada cifra quede trazable.
    """
    clon = Path(clon) if clon else Path(traza["datos_smoke"]["origen"]).parent
    run = traza["experimentos"]["E1"]["run"]
    base = clon / "results" / run / "audio" / "E1" / condicion / grabacion
    archivos = {"limpia": base / "clean_reference.wav", "ruido": base / "condition.wav",
                "dae": base / "predicted" / "dae.wav", "classical": base / "predicted" / "classical.wav"}
    faltan = [str(p) for p in archivos.values() if not p.exists()]
    if faltan:
        raise SystemExit(f"Faltan los WAV de la corrida E1: {faltan}")
    from scipy.io import wavfile

    def leer(p):
        _, x = wavfile.read(p)
        return x.astype(np.float64) / 32768.0 if x.dtype == np.int16 else x.astype(np.float64)

    limpia = leer(archivos["limpia"])

    def snr(y):
        n = min(len(limpia), len(y))
        s, y = limpia[:n], y[:n]
        return float(10 * np.log10(np.sum(s * s) / np.sum((s - y) ** 2)))

    filas = [f for f in leer_csv(clon / "results" / run / "per_recording.csv")
             if f["experiment_id"] == "E1" and f["condition"] == condicion and f["recording_id"] == grabacion
             and f["oracle_turns"].strip().lower() in ("false", "0")]
    wer = {f["branch"]: float(f["wer"]) for f in filas if f.get("wer")}
    ruido, snr_nominal = condicion.rsplit("_", 1)
    extra = {"espectrograma": {
        "run": run, "condicion": condicion, "grabacion": grabacion, "desde_s": desde, "hasta_s": hasta,
        "ruido_texto": f"{RUIDOS[ruido].lower()} a {snr_nominal.removesuffix('dB')} dB",
        "archivos": {k: str(p) for k, p in archivos.items()},
        "snr_db": {"ruido": round(snr(leer(archivos["ruido"])), 2), "classical": round(snr(leer(archivos["classical"])), 2),
                   "dae": round(snr(leer(archivos["dae"])), 2)},
        "wer_grabacion": wer, "vmin_db": -100, "vmax_db": -20,
        "nota": "SNR frente a clean_reference.wav de la grabación completa; WER de per_recording.csv"}}
    registros = sorted((clon / "logs").glob("prueba_api_*.json"))
    if registros:
        r = json.loads(registros[-1].read_text(encoding="utf-8"))
        extra["prueba_api"] = {
            "registro": f"logs/{registros[-1].name}", "fallas": r["fallas"], "conversacion": r["conversacion"],
            "rechazos": r["rechazos"],
            "trabajos": {k: {"estado": v["estado"], "segundos": v["segundos"],
                             "codec": (v.get("entrada") or {}).get("codec"),
                             "wer": {rama: d["wer_texto_completo"] for rama, d in (v.get("ramas") or {}).items()},
                             "hablantes": {rama: d["hablantes"] for rama, d in (v.get("ramas") or {}).items()}}
                         for k, v in r["trabajos"].items()}}
    EXTRA.write_text(json.dumps(extra, indent=2, ensure_ascii=False), encoding="utf-8")
    return extra


# ------------------------------------------------------------------ piezas de PPTX
def rectangulo(slide, x, y, w, h, color, linea=None):
    s = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Mm(x), Mm(y), Mm(w), Mm(h))
    s.fill.solid()
    s.fill.fore_color.rgb = rgb(color)
    if linea:
        s.line.color.rgb = rgb(linea)
        s.line.width = Pt(1)
    else:
        s.line.fill.background()
    s.shadow.inherit = False
    return s


def texto_simple(slide, x, y, w, h, texto, pt, color=TEXTO, negrita=False, centrado=False, ancla=MSO_ANCHOR.MIDDLE):
    tb = slide.shapes.add_textbox(Mm(x), Mm(y), Mm(w), Mm(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = ancla
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER if centrado else PP_ALIGN.LEFT
    r = p.add_run()
    r.text = texto
    r.font.name, r.font.size, r.font.bold = "Arial", Pt(pt), negrita
    r.font.color.rgb = rgb(color)
    r._r.get_or_add_rPr().set("lang", "es-CO")
    return tb


def tabla(slide, x, y, anchos, filas, pt, alto_fila, negritas=(), ancho_texto_mm=None, izquierda=(0,)):
    """Tabla con cabecera verde oscuro; `negritas` son celdas (fila, columna) a resaltar.

    Las columnas de `izquierda` (texto) van alineadas a la izquierda; las demás (cifras), centradas.
    """
    gt = slide.shapes.add_table(len(filas), len(anchos), Mm(x), Mm(y), Mm(sum(anchos)), Mm(alto_fila * len(filas)))
    t = gt.table
    t.first_row = True
    t.horz_banding = False
    for j, a in enumerate(anchos):
        t.columns[j].width = Mm(a)
    for i, fila in enumerate(filas):
        t.rows[i].height = Mm(alto_fila)
        for j, valor in enumerate(fila):
            celda = t.cell(i, j)
            celda.fill.solid()
            celda.fill.fore_color.rgb = rgb(VERDE_OSC if i == 0 else (FONDO if i % 2 == 0 else BLANCO))
            celda.vertical_anchor = MSO_ANCHOR.MIDDLE
            celda.margin_left = celda.margin_right = Mm(1.5)
            celda.margin_top = celda.margin_bottom = Mm(0.3)
            p = celda.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j in izquierda else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = valor
            resaltada = (i, j) in negritas
            r.font.name, r.font.size = "Arial", Pt(pt)
            r.font.bold = i == 0 or j == 0 or resaltada
            r.font.color.rgb = rgb(BLANCO if i == 0 else (VERDE_OSC if resaltada or j == 0 else TEXTO))
            if ancho_texto_mm and ancho_texto_mm(valor, pt) > anchos[j] - 3:
                raise SystemExit(f"«{valor}» no cabe en la columna {j} ({anchos[j]} mm)")
    return alto_fila * len(filas)


def filas_e0(c, con_cpwer=False):
    """Filas de la tabla de E0 y celdas con el mejor valor de cada columna."""
    columnas = [("WER", lambda r: c["e0"][r]["wer"], min, pct), ("DER", lambda r: c["e0"][r]["der"], min, pct)]
    if con_cpwer:
        columnas.append(("cpWER", lambda r: c["cpwer"][r], min, pct))
    n = c["e0_n"]
    columnas += [("Conteo", lambda r: c["e0"][r]["conteo_exacto"], max, lambda v: f"{round(v * n)} de {n}"),
                 ("RTF", lambda r: c["rtf"][r], min, lambda v: coma(v, 2))]
    filas, negritas = [["Rama"] + [k for k, *_ in columnas]], set()
    for i, (rama, etiqueta) in enumerate(RAMAS.items(), start=1):
        fila = [etiqueta]
        for j, (_, valor, mejor, formato) in enumerate(columnas, start=1):
            v = valor(rama)
            fila.append(formato(v))
            if v == mejor(valor(r) for r in RAMAS):
                negritas.add((i, j))
        filas.append(fila)
    return filas, negritas


def filas_api(extra):
    """Filas de la tabla de la prueba de la aplicación web (una conversación de prueba)."""
    nombres = {"wav_comparar": "WAV", "webm_microfono": "WebM", "mp3_raw": "MP3",
               "simulador_8k_8bit_blanco10": "Simulador"}
    filas = [["Entrada", "Espera", "WER raw", "WER DAE"]]
    for clave, nombre in nombres.items():
        t = extra["prueba_api"]["trabajos"][clave]
        if t["estado"] != "completed":
            raise SystemExit(f"La prueba de la API no terminó {clave}: no se puede mostrar como lograda")
        dae = t["wer"].get("dae")
        filas.append([nombre, f"{coma(t['segundos'], 0)} s", pct(t["wer"]["raw"]), pct(dae) if dae is not None else "—"])
    return filas
