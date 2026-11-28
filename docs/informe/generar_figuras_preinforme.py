"""Controles DSP sintéticos y figuras del preinforme de NoiseASR.

Usa las funciones del repositorio (speechlab.audio.noise, pcm, filters e
information) sobre señales generadas. No usa voz, corpus ni modelos: ninguna
cifra de este script es un resultado de reconocimiento o diarización.

Salidas:
  results/preinforme/figuras/*.png|svg   (ignorado por Git)
  docs/informe/trazabilidad.json         (cifras, funciones y entorno)

Uso, desde la raíz del repositorio:
  python docs/informe/generar_figuras_preinforme.py
"""
from __future__ import annotations

import json
import platform
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import matplotlib
import numpy as np
import scipy
from scipy import signal

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))

from speechlab.audio.filters import apply_classical, filter_sos  # noqa: E402
from speechlab.audio.information import capacity, entropy, signal_statistics  # noqa: E402
from speechlab.audio.io import AudioRecord  # noqa: E402
from speechlab.audio.noise import generate_noise, mix_noise  # noqa: E402
from speechlab.audio.pcm import deserialize, quantize, serialize  # noqa: E402

FIG = RAIZ / "results" / "preinforme" / "figuras"
TRAZA = RAIZ / "docs" / "informe" / "trazabilidad.json"
FS = 16000
N_FFT, HOP = 512, 128  # mismos valores que speechlab/audio/stft.py
AZUL, VERDE, ROJO, GRIS, NARANJA = "#3366bf", "#409959", "#cc4033", "#7f7f7f", "#d9822b"
plt.rcParams.update({"font.family": "Arial", "font.size": 11, "svg.fonttype": "none"})


def guardar(fig, nombre):
    FIG.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "svg"):
        fig.savefig(FIG / f"{nombre}.{ext}", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def snr_salida(s, y):
    """SNR respecto a la referencia limpia alineada: 10 log10(sum s^2 / sum (s-y)^2)."""
    s, y = np.asarray(s, np.float64), np.asarray(y, np.float64)
    return float(10 * np.log10(np.sum(s * s) / np.sum((s - y) ** 2)))


def senal_armonica(segundos=2.0, f0=150.0, seed=7):
    """Señal armónica sintética con tres tramos activos. No es voz."""
    t = np.arange(int(segundos * FS)) / FS
    fase = 2 * np.pi * np.cumsum(f0 * (1 + 0.03 * np.sin(2 * np.pi * 3 * t))) / FS
    rng = np.random.default_rng(seed)
    x = sum(np.sin(h * fase + rng.uniform(0, 2 * np.pi)) / h for h in range(1, 21))
    envolvente = np.zeros_like(t)
    for a, b in [(0.15, 0.6), (0.8, 1.25), (1.45, 1.85)]:
        m = (t >= a) & (t < b)
        envolvente[m] = np.sin(np.pi * (t[m] - a) / (b - a)) ** 0.5
    x = x * envolvente
    return (0.5 * x / np.max(np.abs(x))).astype(np.float32)


# ------------------------------------------------------------------ figura 1
def flujo_sistema():
    fig, ax = plt.subplots(figsize=(6.6, 7.4))
    ax.set_xlim(0, 10)
    ax.set_ylim(-0.3, 13)
    ax.axis("off")
    cajas = [
        (5, 12.2, "Grabación o archivo\n(navegador)", "#ebebeb"),
        (5, 10.8, "Decodificación FFmpeg\nmono, 16 kHz", "#ebebeb"),
        (5, 9.4, "Canal simulado\nLTI + ruido + PCM", "#fde9d9"),
        (1.8, 7.7, "raw\nsin mejora", "#dbeedb"),
        (5, 7.7, "classical\nfiltro IIR o FFT", "#dbeedb"),
        (8.2, 7.7, "dae\nautoencoder CDAE", "#dbeedb"),
        (5, 6.0, "VAD WebRTC\n30 ms, modo 2", "#dde7f5"),
        (5, 4.6, "Embeddings TDNN\n+ agrupamiento coseno", "#dde7f5"),
        (5, 3.2, "Kaldi GMM-HMM\nMFCC + CMVN + deltas", "#dde7f5"),
        (5, 1.8, "Transcripción por hablante\nJSON, TXT, RTTM, CSV", "#ebebeb"),
        (5, 0.5, "Métricas: WER, DER,\ncpWER, SNR, RTF", "#fff4c2"),
    ]
    pos = {}
    for x, y, txt, fc in cajas:
        w = 2.7 if x != 5 or y in (7.7,) else 4.2
        ax.add_patch(FancyBboxPatch((x - w / 2, y - 0.5), w, 1.0, boxstyle="round,pad=0.05",
                                    fc=fc, ec="#4d4d4d", lw=1))
        ax.text(x, y, txt, ha="center", va="center", fontsize=10)
        pos[txt.split("\n")[0]] = (x, y)

    def flecha(a, b):
        (x1, y1), (x2, y2) = pos[a], pos[b]
        ax.add_patch(FancyArrowPatch((x1, y1 - 0.55), (x2, y2 + 0.55), arrowstyle="-|>",
                                     mutation_scale=12, color="#595959", lw=1.1))

    orden = ["Grabación o archivo", "Decodificación FFmpeg", "Canal simulado"]
    for a, b in zip(orden, orden[1:]):
        flecha(a, b)
    for rama in ("raw", "classical", "dae"):
        flecha("Canal simulado", rama)
        flecha(rama, "VAD WebRTC")
    resto = ["VAD WebRTC", "Embeddings TDNN", "Kaldi GMM-HMM", "Transcripción por hablante",
             "Métricas: WER, DER,"]
    for a, b in zip(resto, resto[1:]):
        flecha(a, b)
    guardar(fig, "fig_01_flujo_sistema")


# ------------------------------------------------------------------ figura 2
def espectros_ruido(traza):
    n = 2 ** 16
    fig, ejes = plt.subplots(2, 2, figsize=(6.6, 4.8), sharex=True, sharey=True)
    nombres = {"white": "Blanco", "pink": "Rosa", "hum": "Zumbido 60 Hz", "impulsive": "Impulsivo"}
    datos = {}
    for ax, (kind, titulo) in zip(ejes.ravel(), nombres.items()):
        v = generate_noise(kind, n, FS, seed=42).astype(np.float64)
        v /= np.sqrt(np.mean(v * v))
        f, pxx = signal.welch(v, FS, nperseg=4096)
        ax.semilogx(f[1:], 10 * np.log10(pxx[1:]), color=AZUL, lw=1)
        ax.set_title(titulo, fontsize=11)
        ax.grid(alpha=0.35, which="both")
        ax.set_xlim(20, FS / 2)
        pend = np.polyfit(np.log10(f[(f > 100) & (f < 4000)]),
                          10 * np.log10(pxx[(f > 100) & (f < 4000)]), 1)[0]
        datos[kind] = {"pendiente_dB_por_decada_100_4000Hz": round(float(pend), 2),
                       "pico_Hz": float(f[np.argmax(pxx)])}
    for ax in ejes[1]:
        ax.set_xlabel("Frecuencia [Hz]")
    for ax in ejes[:, 0]:
        ax.set_ylabel("DEP [dB/Hz]")
    fig.tight_layout()
    guardar(fig, "fig_02_espectros_ruido")
    traza["ruidos"] = {"funcion": "speechlab.audio.noise.generate_noise", "muestras": n,
                       "normalizacion": "potencia unitaria", "welch_nperseg": 4096, "datos": datos}


# ------------------------------------------------------------------ figura 3
def filtros(traza):
    f = np.logspace(np.log10(10), np.log10(7990), 4000)
    perfiles = [("highpass", "Butterworth pasa-altos 80 Hz", AZUL),
                ("bandpass", "Butterworth pasa-banda 100–3800 Hz", VERDE),
                ("notch", "Notch 60 Hz, Q = 30", ROJO)]
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(6.6, 6.2))
    tabla = {}
    for perfil, etiqueta, color in perfiles:
        sos = filter_sos(perfil, FS)
        _, h = signal.sosfreqz(sos, worN=f, fs=FS)
        mag = 20 * np.log10(np.maximum(np.abs(h), 1e-12))
        ax1.semilogx(f, mag, color=color, lw=1.4, label=etiqueta)
        puntos = [50, 60, 80, 100, 1000, 3800, 6000]
        _, hp = signal.sosfreqz(sos, worN=puntos, fs=FS)
        tabla[perfil] = {str(p): round(float(20 * np.log10(abs(v))), 2) for p, v in zip(puntos, hp)}
    ideal = np.where((f >= 100) & (f <= 3800), 0.0, -80.0)
    ax1.semilogx(f, ideal, color=GRIS, lw=1.2, ls="--", label="Máscara ideal 100–3800 Hz")
    ax1.set_ylim(-60, 5)
    ax1.set_xlim(10, 8000)
    ax1.set_xlabel("Frecuencia [Hz]")
    ax1.set_ylabel("|H(f)| [dB]")
    ax1.grid(alpha=0.35, which="both")
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2, frameon=False, fontsize=10)

    # Respuesta a un impulso centrado: filtfilt (cero fase) frente a máscara FFT ideal.
    n = 4096
    d = np.zeros(n, np.float32)
    d[n // 2] = 1.0
    y_bp = apply_classical(AudioRecord(d, FS), "bandpass").samples
    y_id = apply_classical(AudioRecord(d, FS), "ideal").samples
    t = (np.arange(n) - n // 2) / FS * 1000
    ax2.plot(t, y_id, color=GRIS, lw=1.1, label="Máscara FFT ideal (no causal)")
    ax2.plot(t, y_bp, color=VERDE, lw=1.3, label="Butterworth pasa-banda, filtfilt")
    ax2.set_xlim(-12, 12)
    ax2.set_xlabel("Tiempo respecto al impulso [ms]")
    ax2.set_ylabel("Amplitud")
    ax2.grid(alpha=0.35)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.22), ncol=2, frameon=False, fontsize=10)
    fig.tight_layout(h_pad=2.2)
    guardar(fig, "fig_03_filtros")

    lejos = np.abs(t) > 5
    traza["filtros"] = {
        "funciones": ["speechlab.audio.filters.filter_sos", "speechlab.audio.filters.apply_classical"],
        "ganancia_dB": tabla,
        "energia_fuera_de_5ms_pct": {
            "ideal": round(float(100 * np.sum(y_id[lejos] ** 2) / np.sum(y_id ** 2)), 3),
            "bandpass_filtfilt": round(float(100 * np.sum(y_bp[lejos] ** 2) / np.sum(y_bp ** 2)), 3),
        },
    }


# ------------------------------------------------------------------ figura 4
def stft_triplete(traza):
    s = senal_armonica()
    casos = {}
    for kind, snr_obj, perfil in [("hum", 0, "notch"), ("hum", 0, "highpass"),
                                  ("white", 5, "bandpass"), ("pink", 5, "bandpass")]:
        v = generate_noise(kind, len(s), FS, seed=42)
        mezcla = mix_noise(AudioRecord(s, FS), v, snr_obj, seed=42)
        y = apply_classical(mezcla.mixture, perfil).samples
        casos[f"{kind}_{snr_obj}dB_{perfil}"] = {
            "snr_objetivo_dB": snr_obj,
            "snr_realizada_dB": round(mezcla.realized_snr_db, 6),
            "snr_entrada_dB": round(snr_salida(mezcla.clean.samples, mezcla.mixture.samples), 4),
            "snr_salida_dB": round(snr_salida(mezcla.clean.samples, y), 4),
            "ganancia_comun": round(mezcla.gain, 6),
        }
        if kind == "hum" and perfil == "notch":
            panel = (mezcla.clean.samples, mezcla.mixture.samples, y)

    titulos = ["Señal sintética limpia", "Con zumbido de 60 Hz a 0 dB", "Tras el filtro notch de 60 Hz"]
    especs = []
    for x in panel:
        f, t, z = signal.stft(x, FS, window="hann", nperseg=N_FFT, noverlap=N_FFT - HOP,
                              boundary="zeros", padded=True)
        especs.append((f, t, 20 * np.log10(np.abs(z) + 1e-8)))
    vmax = max(e[2].max() for e in especs)
    fig, ejes = plt.subplots(3, 1, figsize=(6.6, 7.2), sharex=True)
    for ax, (f, t, db), titulo in zip(ejes, especs, titulos):
        im = ax.pcolormesh(t, f, db, vmin=vmax - 80, vmax=vmax, cmap="magma", shading="auto")
        ax.set_ylim(0, 1200)
        ax.set_ylabel("Frecuencia [Hz]")
        ax.set_title(titulo, fontsize=11)
    ejes[-1].set_xlabel("Tiempo [s]")
    fig.tight_layout()
    fig.colorbar(im, ax=ejes, location="right", shrink=0.9, label="Magnitud [dB]")
    guardar(fig, "fig_04_stft_limpia_ruido_filtro")

    pruebas = []
    for kind in ("white", "pink", "hum", "impulsive"):
        for obj in (-5, 0, 5, 10, 20):
            m = mix_noise(AudioRecord(s, FS), generate_noise(kind, len(s), FS, seed=3), obj, seed=3)
            pruebas.append(abs(m.realized_snr_db - obj))
    traza["stft_y_snr"] = {
        "funciones": ["speechlab.audio.noise.mix_noise", "speechlab.audio.filters.apply_classical",
                      "scipy.signal.stft (Hann 512, salto 128; mismos parámetros que stft.py)"],
        "senal": "armónica sintética f0 = 150 Hz, 20 armónicos, 2 s, pico 0,5 (no es voz)",
        "casos": casos,
        "error_max_snr_realizada_dB": float(max(pruebas)),
        "pares_snr_probados": len(pruebas),
    }


# ------------------------------------------------------------------ figura 5
def pcm(traza):
    t = np.arange(FS) / FS
    seno = (0.9 * np.sin(2 * np.pi * 441 * t)).astype(np.float32)
    armonica = senal_armonica()
    filas = []
    for b in (4, 8, 16):
        q, xh, recortes = quantize(seno, b)
        sqnr = 10 * np.log10(np.mean(seno.astype(np.float64) ** 2) /
                             np.mean((seno.astype(np.float64) - xh) ** 2))
        teorica = 6.02 * b + 1.76 + 20 * np.log10(0.9)
        qa, _, _ = quantize(armonica, b)
        bits = serialize(qa, b)
        assert np.array_equal(deserialize(bits, b), qa)
        filas.append({"bits": b, "niveles": 2 ** b, "sqnr_seno_dB": round(float(sqnr), 3),
                      "sqnr_teorica_dB": round(float(teorica), 3), "recortes": recortes,
                      "entropia_seno": round(entropy(q), 4), "entropia_armonica": round(entropy(qa), 4),
                      "bits_serializados_2s": int(len(bits))})
    b = [r["bits"] for r in filas]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(6.6, 3.2))
    ax1.plot(b, [r["sqnr_teorica_dB"] for r in filas], "--", color=GRIS, label="6,02b + 1,76 + 20 log A")
    ax1.plot(b, [r["sqnr_seno_dB"] for r in filas], "o", color=AZUL, label="Medida (seno)")
    ax1.set_xlabel("Bits por muestra b")
    ax1.set_ylabel("SQNR [dB]")
    ax1.set_xticks(b)
    ax1.grid(alpha=0.35)
    ax1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.25), frameon=False, fontsize=9.5)
    ax2.plot(b, b, "--", color=GRIS, label="Cota H = b")
    ax2.plot(b, [r["entropia_seno"] for r in filas], "o-", color=AZUL, label="Seno")
    ax2.plot(b, [r["entropia_armonica"] for r in filas], "s-", color=VERDE, label="Armónica")
    ax2.set_xlabel("Bits por muestra b")
    ax2.set_ylabel("H(Q) [bits/muestra]")
    ax2.set_xticks(b)
    ax2.grid(alpha=0.35)
    ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.25), ncol=3, frameon=False, fontsize=9.5)
    fig.tight_layout(w_pad=2)
    guardar(fig, "fig_05_pcm_sqnr_entropia")

    tasas = {f"{fs // 1000}k_{bb}b": fs * bb for fs in (4000, 8000, 16000) for bb in (4, 8, 16)}
    # Aliasing: seno de 5 kHz llevado a 8 kHz sin y con filtro anti-aliasing.
    x5 = np.sin(2 * np.pi * 5000 * t)
    directo = x5[::2]
    filtrado = signal.resample_poly(x5, 1, 2)
    f8 = np.fft.rfftfreq(len(directo), 1 / 8000)
    pico = float(f8[np.argmax(np.abs(np.fft.rfft(directo)))])
    atenuacion = 10 * np.log10(np.mean(filtrado[200:-200] ** 2) / np.mean(directo ** 2))
    traza["pcm"] = {"funciones": ["speechlab.audio.pcm.quantize", "speechlab.audio.pcm.serialize",
                                  "speechlab.audio.information.entropy"],
                    "filas": filas, "tasas_bps": tasas,
                    "aliasing_5kHz_a_8kHz": {"pico_sin_filtro_Hz": pico,
                                            "atenuacion_con_resample_poly_dB": round(float(atenuacion), 2)}}


# ------------------------------------------------------------------ figura 6
def capacidad_fig(traza):
    snr = np.linspace(-10, 40, 501)
    fig, ax = plt.subplots(figsize=(6.6, 3.8))
    for B, color in ((4000, NARANJA), (8000, AZUL), (16000, VERDE)):
        ax.semilogy(snr, [capacity(B, s) / 1000 for s in snr], color=color, lw=1.6,
                    label=f"C con B = {B // 1000} kHz")
    for R, txt in ((256000, "PCM 16 kHz × 16 b"), (64000, "PCM 8 kHz × 8 b")):
        ax.axhline(R / 1000, color=GRIS, ls="--", lw=1)
        ax.text(-9.5, R / 1000 * 1.08, txt, fontsize=9.5, color="#404040")
    c_ej = capacity(8000, 20)
    ax.plot([20], [c_ej / 1000], "o", color=ROJO, label=f"B = 8 kHz, 20 dB: {c_ej / 1000:.1f} kbit/s")
    ax.set_ylim(top=900)
    ax.set_xlabel("SNR del enlace [dB]")
    ax.set_ylabel("Capacidad [kbit/s]")
    ax.grid(alpha=0.35, which="both")
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.18), ncol=2, frameon=False, fontsize=10)
    guardar(fig, "fig_06_capacidad_shannon")

    directa = 8000 * np.log2(1 + 10 ** (20 / 10))
    casos = []
    for B, s, R in [(8000, 20, 256000), (8000, 20, 64000), (16000, 30, 256000), (16000, 30, 64000),
                    (4000, 10, 32000)]:
        C = capacity(B, s)
        casos.append({"B_Hz": B, "snr_enlace_dB": s, "R_bps": R, "C_bps": round(C, 3),
                      "R_sobre_C": round(R / C, 4), "factible_en_principio": bool(R <= C)})
    traza["capacidad"] = {"funcion": "speechlab.audio.information.capacity",
                          "C_8kHz_20dB_bps": c_ej, "C_formula_directa_bps": float(directa),
                          "diferencia_bps": abs(c_ej - float(directa)), "casos": casos}


def main():
    traza = {"generado": datetime.now().isoformat(timespec="seconds")}
    commit = subprocess.run(["git", "-C", str(RAIZ), "rev-parse", "--short", "HEAD"],
                            capture_output=True, text=True).stdout.strip()
    traza["entorno"] = {"commit": commit, "python": platform.python_version(),
                        "sistema": platform.platform(), "numpy": np.__version__,
                        "scipy": scipy.__version__, "matplotlib": matplotlib.__version__,
                        "nota": "Entorno Windows de documentación, no el entorno fijado en requirements.lock."}
    flujo_sistema()
    espectros_ruido(traza)
    filtros(traza)
    stft_triplete(traza)
    pcm(traza)
    capacidad_fig(traza)
    s = senal_armonica()
    traza["senal_armonica_estadisticas"] = {k: round(v, 6) for k, v in signal_statistics(s).items()}
    TRAZA.parent.mkdir(parents=True, exist_ok=True)
    TRAZA.write_text(json.dumps(traza, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Figuras en {FIG}; trazabilidad en {TRAZA}")


if __name__ == "__main__":
    main()
