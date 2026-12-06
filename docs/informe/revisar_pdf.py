"""Revisa un PDF de póster o diapositivas antes de imprimir o presentar.

Comprueba el tamaño de página, la resolución real de cada imagen (píxeles / tamaño impreso),
el tamaño de letra más pequeño, que el texto no salga de la página y que las fuentes vengan
incrustadas. Escribe una vista previa PNG por página en results/revision_pdf/.

Uso, desde la raíz del repositorio:
  python docs/informe/revisar_pdf.py docs/Poster_NoiseASR_A1.pdf --ppp 300 --letra 20
Sale con código 1 si algo no cumple.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pymupdf as fitz

PT_CM = 2.54 / 72
VISTAS = Path(__file__).resolve().parents[2] / "results" / "revision_pdf"  # fuera de Git


def revisar(pdf, ppp_min, letra_min, ancho_cm=None, alto_cm=None):
    doc = fitz.open(pdf)
    fallas = []
    for n, page in enumerate(doc, 1):
        w, h = page.rect.width * PT_CM, page.rect.height * PT_CM
        print(f"Página {n}: {w:.1f} × {h:.1f} cm")
        if ancho_cm and (abs(w - ancho_cm) > 0.2 or abs(h - alto_cm) > 0.2):
            fallas.append(f"página {n}: mide {w:.1f} × {h:.1f} cm y debía medir {ancho_cm} × {alto_cm} cm")
        for img in page.get_images(full=True):
            xref, px_w, px_h = img[0], img[2], img[3]
            for rect in page.get_image_rects(xref):
                ppp = min(px_w / (rect.width / 72), px_h / (rect.height / 72))
                estado = "ok" if ppp >= ppp_min - 1 else "BAJA"
                print(f"  imagen {xref}: {px_w}×{px_h} px en {rect.width * PT_CM:.1f}×{rect.height * PT_CM:.1f} cm "
                      f"-> {ppp:.0f} ppp {estado}")
                if estado != "ok":
                    fallas.append(f"página {n}: imagen {xref} a {ppp:.0f} ppp (mínimo {ppp_min})")
        tamanos, minimo = {}, None
        for bloque in page.get_text("dict")["blocks"]:
            for linea in bloque.get("lines", []):
                for span in linea["spans"]:
                    if not span["text"].strip():
                        continue
                    t = round(span["size"], 1)
                    tamanos[t] = tamanos.get(t, 0) + len(span["text"])
                    if len(span["text"].strip()) > 2:  # 1 o 2 letras sueltas: subíndices como la s de f_s
                        minimo = t if minimo is None else min(minimo, t)
                    x0, y0, x1, y1 = span["bbox"]
                    if x0 < -1 or y0 < -1 or x1 > page.rect.width + 1 or y1 > page.rect.height + 1:
                        fallas.append(f"página {n}: texto fuera de la página: «{span['text'][:40]}»")
        if tamanos:
            print("  letra (pt: caracteres):", ", ".join(f"{t:g}: {c}" for t, c in sorted(tamanos.items())))
            if minimo is not None and minimo < letra_min - 0.05:
                fallas.append(f"página {n}: hay texto de {minimo:g} pt (mínimo {letra_min} pt)")
        fuentes = page.get_fonts(full=True)
        sin_incrustar = [f[3] for f in fuentes if f[1] in ("", "n/a")]
        print("  fuentes:", ", ".join(sorted({f[3] for f in fuentes})))
        if sin_incrustar:
            fallas.append(f"página {n}: fuentes sin incrustar: {sin_incrustar}")
        VISTAS.mkdir(parents=True, exist_ok=True)
        vista = VISTAS / f"{Path(pdf).stem}_pagina_{n}.png"
        page.get_pixmap(dpi=40 if w > 50 else 80).save(vista)
        print(f"  vista previa: {vista}")
    return fallas


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("pdf", type=Path)
    cli.add_argument("--ppp", type=float, default=300, help="resolución mínima de las imágenes impresas")
    cli.add_argument("--letra", type=float, default=20, help="tamaño mínimo de letra, en puntos")
    cli.add_argument("--pagina", default=None, help="tamaño esperado en cm, p. ej. 59.4x84.1")
    args = cli.parse_args()
    ancho = alto = None
    if args.pagina:
        ancho, alto = (float(v) for v in args.pagina.lower().split("x"))
    fallas = revisar(args.pdf, args.ppp, args.letra, ancho, alto)
    if fallas:
        print("NO CUMPLE:")
        for f in fallas:
            print("  -", f)
        sys.exit(1)
    print("Cumple: tamaño, resolución, letra mínima, texto dentro de la página y fuentes incrustadas.")


if __name__ == "__main__":
    main()
