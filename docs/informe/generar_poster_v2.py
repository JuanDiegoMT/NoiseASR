"""Póster A1 vertical de NoiseASR, versión 2 (59,4 × 84,1 cm), como PPTX editable.

La versión 1 (generar_poster.py) queda igual. Esta versión sigue la guía de identidad visual de
la UNAL (colores del escudo, franja institucional, escudo sobre fondo blanco) y la idea del
«better poster»: el hallazgo principal va arriba, en grande y en lenguaje simple, junto a la
evidencia (espectrogramas del audio real) y el código QR. Menos texto y secciones numeradas.

Solo lee datos ya medidos: docs/informe/trazabilidad.json, los WAV que guardó la corrida E1 del
30 de noviembre y el registro de la prueba de la API del 5 de diciembre (ver estilo_unal.py).

Uso, desde la raíz del repositorio:
  python docs/informe/generar_poster_v2.py --pdf
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import generar_poster as gp  # noqa: E402
import estilo_unal as eu  # noqa: E402
from generar_preinforme import ASIGNATURA, AUTORES, ESCUDO, REFERENCIAS  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.util import Mm  # noqa: E402

Par, caja = gp.Par, gp.caja
FIG = eu.RAIZ / "results" / "poster_v2" / "figuras"
SALIDA = eu.RAIZ / "docs" / "Poster_NoiseASR_A1_v2.pptx"
ANCHO, ALTO, M, CANAL = gp.ANCHO, gp.ALTO, 18.0, 12.0
CW = (ANCHO - 2 * M - 2 * CANAL) / 3
XS = [M + k * (CW + CANAL) for k in range(3)]
PROGRAMA = gp.PROGRAMA


class Col:
    def __init__(self, slide, x, y, w):
        self.slide, self.x, self.y, self.w = slide, x, y, w

    def seccion(self, numero, texto):
        eu.rectangulo(self.slide, self.x, self.y, self.w, 16, eu.VERDE_OSC)
        eu.texto_simple(self.slide, self.x + 5, self.y, self.w - 10, 16, f"{numero}   {texto}", 36,
                        color=eu.BLANCO, negrita=True)
        self.y += 16 + 6

    def subtitulo(self, texto):
        self.y += caja(self.slide, self.x, self.y, self.w,
                       [Par([(texto, True)], pt=28, inter=1.1, color=eu.VERDE_OSC)]) + 3

    def texto(self, pars, despues=7.0):
        self.y += caja(self.slide, self.x, self.y, self.w, pars) + despues

    def imagen(self, ruta, alto, despues=4.0):
        gp.imagen(self.slide, ruta, self.x, self.y, self.w, alto)
        self.y += alto + despues


def encabezado(slide):
    alto_logo = 62.0  # 757 px de alto a 62 mm: 310 ppp
    ancho_logo = alto_logo * 590 / 757
    gp.imagen(slide, ESCUDO, M, 14, ancho_logo, alto_logo)
    x = M + ancho_logo + 14
    w = ANCHO - M - x
    subtitulo = "Diarización y reconocimiento de voz en inglés con ruido"
    pt_sub = next(pt for pt in (48, 46, 44, 42, 40) if gp.ancho_mm(subtitulo, pt) <= w - 2)
    curso = f"{ASIGNATURA} (2025994, grupo 01). Docente: Oswaldo Rojas Camacho"
    for texto, pt, negrita in ((curso, 24, False), (" y ".join(a for a, _ in AUTORES), 32, True)):
        if gp.ancho_mm(texto, pt, negrita) > w - 2:
            raise SystemExit(f"«{texto}» no cabe en el encabezado")
    pars = [Par([("NoiseASR", True)], pt=100, inter=0.95, despues=2, color=eu.VERDE_OSC),
            Par([(subtitulo, False)], pt=pt_sub, inter=1.05, despues=8, color=eu.TEXTO),
            Par([(" y ".join(a for a, _ in AUTORES), True)], pt=32, inter=1.1, despues=2),
            Par([(curso, False)], pt=24, inter=1.15, despues=0, color=eu.SUAVE)]
    alto = caja(slide, x, 10, w, pars)
    y = max(14 + alto_logo, 10 + alto) + 6
    partes = ["Universidad Nacional de Colombia", "Facultad de Ingeniería"] + ([PROGRAMA] if PROGRAMA else []) + \
        ["Sede Bogotá", "2026-II"]
    eu.rectangulo(slide, 0, y, ANCHO, 16, eu.VERDE)
    eu.texto_simple(slide, M, y, ANCHO - 2 * M, 16, "   |   ".join(partes), 26, color=eu.BLANCO, negrita=True,
                    centrado=True)
    return y + 16


def hallazgo(slide, y, c, extra):
    """Banda del hallazgo principal: frase grande, evidencia (espectrogramas reales) y QR."""
    tot, e0 = c["total_e1"], c["e0"]
    assert tot["dae"] < tot["raw"] and tot["dae"] < tot["classical"], "La frase dice que el DAE gana en E1"
    assert e0["raw"]["wer"] < e0["dae"]["wer"], "La frase dice que sin ruido no conviene limpiar"
    alto_esp, ancho_esp, lado_qr = 74.0, 196.0, 44.0
    x_qr = ANCHO - M - 8 - lado_qr
    x_esp = x_qr - 10 - ancho_esp
    x_txt, w_txt = M + 16, x_esp - 10 - (M + 16)
    pars = [Par([(f"Con ruido, el autoencoder (DAE) baja el error de palabras de {eu.pct(tot['raw'])} a "
                  f"{eu.pct(tot['dae'])}.", True)], pt=40, inter=1.08, despues=8, color=eu.VERDE_OSC),
            Par([(f"Sin ruido no conviene limpiar: raw falla {eu.pct(e0['raw']['wer'])} de las palabras y el DAE "
                  f"{eu.pct(e0['dae']['wer'])}.", False)], pt=28, inter=1.12, despues=0)]
    alto_txt = sum(gp.contar_lineas(p.runs, p.pt, w_txt - 1) * p.pt * p.inter * gp.MM_PT for p in pars) + 8 * gp.MM_PT
    alto = max(alto_txt, alto_esp, lado_qr + 12) + 16
    eu.rectangulo(slide, M, y, ANCHO - 2 * M, alto, eu.FONDO_VERDE)
    eu.rectangulo(slide, M, y, 7, alto, eu.VERDE)
    caja(slide, x_txt, y + (alto - alto_txt) / 2, w_txt, pars)
    esp = eu.figura_espectrogramas(extra, FIG, ancho_esp, alto_esp, base=20, variantes=("ruido", "dae"))
    gp.imagen(slide, esp, x_esp, y + (alto - alto_esp) / 2, ancho_esp, alto_esp)
    y_qr = y + (alto - lado_qr - 10) / 2
    gp.imagen(slide, gp.figura_qr(), x_qr, y_qr, lado_qr, lado_qr)
    eu.texto_simple(slide, x_qr - 6, y_qr + lado_qr + 1, lado_qr + 12, 9, "Código y datos", 20, color=eu.SUAVE,
                    centrado=True)
    return y + alto


def construir(traza, extra):
    c = gp.cifras(traza)
    eu.estilo(20)
    prs = Presentation()
    prs.slide_width, prs.slide_height = Mm(ANCHO), Mm(ALTO)
    prs.core_properties.title = "Póster NoiseASR, versión 2"
    prs.core_properties.author = " y ".join(a for a, _ in AUTORES)
    prs.core_properties.language = "es-CO"
    prs._element.set("autoCompressPictures", "0")
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    gp.IMAGENES.clear()

    y = encabezado(slide) + 8
    y = hallazgo(slide, y, c, extra) + 10
    e0 = c["e0"]

    # ---- columna 1: introducción y modelo del sistema
    a = Col(slide, XS[0], y, CW)
    a.seccion(1, "Introducción")
    a.texto([Par([("Un reconocedor de voz recibe la señal como el receptor de un canal: con ruido, filtrada y "
                   "digitalizada. Medimos cuánto se dañan el texto y la cuenta de hablantes, y si limpiar la "
                   "señal antes ayuda.", False)], pt=26, inter=1.16)], despues=5)
    a.texto([Par([("Objetivo: ", True), ("comparar tres receptores (sin mejora, filtro clásico y autoencoder) en "
                                         "conversaciones en inglés con ruido y PCM controlados.", False)],
                 pt=24, inter=1.16, colores={0: eu.VERDE_OSC})], despues=8)
    a.seccion(2, "Modelo del sistema")
    a.imagen(eu.figura_diagrama_vertical(FIG, CW, 172, base=22), 172, despues=0)

    # ---- columna 2: marco teórico y metodología
    b = Col(slide, XS[1], y, CW)
    b.seccion(3, "Marco teórico")
    b.imagen(eu.figura_ecuaciones(FIG, CW, 112, base=21), 112, despues=8)
    b.seccion(4, "Metodología")
    vin = {"pt": 24, "vineta": "•", "despues": 5, "inter": 1.14}
    b.texto([
        Par([(f"Mini LibriSpeech: {eu.coma(c['horas'])} h y {c['hablantes_train']} hablantes para entrenar; "
              "prueba con hablantes nuevos.", False)], **vin),
        Par([("Ruido generado: blanco, rosa y zumbido al entrenar; impulsivo solo en prueba.", False)], **vin),
        Par([("Kaldi GMM-HMM [2], autoencoder convolucional [3] con Adam y TDNN con agrupamiento coseno.",
              False)], **vin),
        Par([(f"E0: {c['e0_n']} conversaciones sin ruido. E1: 3 ruidos y 7 SNR. E3: 3 f", False), ("s", False, "sub"),
             (f" por 3 b. E1 y E3 con {c['e1_n']} conversaciones.", False)], **vin),
        Par([("Python, PyTorch, Kaldi y FastAPI, solo en CPU.", False)], **(vin | {"despues": 0})),
    ], despues=0)

    # ---- columna 3: resultados sin ruido y la aplicación web
    r = Col(slide, XS[2], y, CW)
    r.seccion(5, "Resultados")
    r.subtitulo(f"Sin ruido (E0, {c['e0_n']} conversaciones)")
    filas, negritas = eu.filas_e0(c)
    r.y += eu.tabla(slide, r.x, r.y, [42, 34, 34, 38, CW - 148], filas, 24, 13, negritas, gp.ancho_mm) + 3
    r.texto([Par([("Conteo: número exacto de hablantes. RTF < 1: más rápido que el tiempo real.", False)], pt=22,
                 color=eu.SUAVE)], despues=8)
    api = extra["prueba_api"]
    r.subtitulo("La aplicación web, de punta a punta")
    r.y += eu.tabla(slide, r.x, r.y, [50, 36, 46, CW - 132], eu.filas_api(extra), 22, 12, (), gp.ancho_mm) + 3
    r.texto([Par([(f"Una conversación de prueba de {eu.coma(api['conversacion']['duracion_s'], 0)} s con 2 "
                   "hablantes; las cuatro subidas terminaron. WebM es el formato del micrófono del navegador. "
                   "Simulador: 8 kHz, 8 bit y ruido blanco a 10 dB.", False)], pt=22, color=eu.SUAVE)], despues=0)

    # ---- resultados con ruido, a todo el ancho
    y2 = max(a.y, b.y, r.y) + 9
    ancho = ANCHO - 2 * M
    e1 = Col(slide, M, y2, ancho)
    e1.subtitulo(f"Con ruido (E1, {c['e1_n']} conversaciones, {c['e1_condiciones']} condiciones)")
    alto_e1 = 100
    e1.imagen(eu.figura_e1(c, FIG, ancho, alto_e1, base=20), alto_e1, despues=2)
    hum, b20, imp = c["hum"], c["blanco20"], c["impulsivo20"]
    assert hum["dae"] < hum["raw"] and b20["dae"] < b20["raw"], "El texto dice que el DAE gana con zumbido y blanco"
    assert imp["dae"] > imp["raw"] > imp["classical"], "El texto compara así las ramas con impulsivo a 20 dB"
    e1.texto([Par([(f"El DAE gana con zumbido ({eu.pct(hum['dae'])} frente a {eu.pct(hum['raw'])} a −10 dB) y con "
                    f"ruido blanco moderado ({eu.pct(b20['dae'])} frente a {eu.pct(b20['raw'])} a 20 dB). Con el "
                    "ruido impulsivo, que no vio al entrenar, no gana; el filtro clásico sí, a 20 dB. Bandas: "
                    f"IC 95 % con {c['e1_n']} conversaciones, solo orientativo.", False)], pt=24, inter=1.14)],
             despues=0)

    # ---- fila de abajo: PCM, conclusiones y referencias
    y3 = e1.y + 9
    p = Col(slide, XS[0], y3, CW)
    p.subtitulo("Cuantización PCM (E3, raw)")
    alto_e3 = 82
    p.imagen(eu.figura_e3(c, FIG, CW, alto_e3, base=19), alto_e3, despues=2)
    r64 = c["r64"]
    assert r64[8000] < r64[4000] and r64[8000] < r64[16000], "El texto dice que gana 8 kHz con 8 bit"
    p.texto([Par([(f"A 64 kbit/s gana 8 kHz con 8 bit ({eu.pct(r64[8000])}). Con 4 bit nunca baja de "
                   f"{eu.pct(c['b4_min'])}.", False)], pt=22, inter=1.12)], despues=0)

    k = Col(slide, XS[1], y3, CW)
    k.seccion(6, "Conclusiones")
    n_dae = round(e0["dae"]["conteo_exacto"] * c["e0_n"])
    num = {"pt": 24, "vineta": "1.", "despues": 4, "inter": 1.12}
    k.texto([
        Par([("Funciona completo en CPU, también desde la web y con audio del navegador.", False)], **num),
        Par([(f"Sin ruido, limpiar no mejora el texto; el DAE sí cuenta mejor ({n_dae} de {c['e0_n']}).", False)],
            **num),
        Par([("Con zumbido o ruido blanco moderado gana el DAE; con un ruido nuevo, no.", False)], **num),
        Par([("A igual tasa R conviene equilibrar f", False), ("s", False, "sub"), (" y b.", False)],
            **(num | {"despues": 0})),
    ], despues=0)

    f = Col(slide, XS[2], y3, CW)
    f.seccion(7, "Referencias")
    refs = ["C. E. Shannon, «A mathematical theory of communication», Bell Syst. Tech. J., vol. 27, 1948.",
            "D. Povey et al., «The Kaldi speech recognition toolkit», en Proc. IEEE ASRU, 2011.",
            "P. Vincent et al., «Extracting and composing robust features with denoising autoencoders», en "
            "Proc. ICML, 2008."]
    for clave, texto in zip(("shannon", "kaldi", "vincent"), refs):  # mismas obras que el informe
        assert texto.split("«")[1].split("»")[0] in REFERENCIAS[clave][0], clave
    f.texto([Par([(f"[{i}] {t}", False)], pt=20, inter=1.1, despues=3) for i, t in enumerate(refs, 1)], despues=0)

    # ---- franja inferior con el contacto
    y_franja = ALTO - 18
    fondo = max(p.y, k.y, f.y)
    print(f"Encabezado y hallazgo hasta {y:.0f} mm; columnas hasta {y2:.0f}; E1 hasta {y3:.0f}; "
          f"contenido hasta {fondo:.0f} mm; franja inferior en {y_franja:.0f} mm")
    if fondo > y_franja - 5:
        raise SystemExit(f"No cabe: el contenido llega a {fondo:.0f} mm y la franja empieza en {y_franja:.0f} mm")
    eu.rectangulo(slide, 0, y_franja, ANCHO, 18, eu.VERDE_OSC)
    contacto = "github.com/JuanDiegoMT/NoiseASR      " + "      ".join(correo for _, correo in AUTORES)
    eu.texto_simple(slide, M, y_franja, ANCHO - 2 * M, 18, contacto, 22, color=eu.BLANCO, centrado=True)
    from generar_preinforme import fecha_corrida

    runs = c["runs"]
    nota = (f"Cifras de las corridas smoke: E0 del {fecha_corrida(runs['E0'], False)}; E1 y E3 del "
            f"{fecha_corrida(runs['E1'], False)} de 2026, con {c['e1_n']} conversaciones; prueba web del 5 de "
            "diciembre.")
    if runs["E1"][:8] != runs["E3"][:8]:
        raise SystemExit("E1 y E3 son de días distintos: ajustar la nota de las cifras")
    if gp.ancho_mm(nota, 20) > ANCHO - 2 * M:
        raise SystemExit("La nota de las cifras no cabe en una línea")
    eu.texto_simple(slide, M, y_franja - 10, ANCHO - 2 * M, 8, nota, 20, color=eu.SUAVE)
    if fondo > y_franja - 12:
        raise SystemExit("La nota de las cifras se cruza con el contenido")
    return prs


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("--salida", type=Path, default=SALIDA)
    cli.add_argument("--clon", default=None, help="raíz del clon de WSL con results/ y logs/")
    cli.add_argument("--pdf", action="store_true", help="exporta el PDF con PowerPoint y lo revisa")
    args = cli.parse_args()
    traza = json.loads(gp.TRAZA.read_text(encoding="utf-8"))
    extra = eu.datos_extra(traza, args.clon)
    if "prueba_api" not in extra or extra["prueba_api"]["fallas"]:
        raise SystemExit("Falta un registro de prueba_api.py sin fallas")
    prs = construir(traza, extra)
    args.salida = args.salida.resolve()
    prs.save(args.salida)
    print(f"Póster V2 en {args.salida}")
    if args.pdf:
        gp.exportar_y_revisar(args.salida)


if __name__ == "__main__":
    main()
