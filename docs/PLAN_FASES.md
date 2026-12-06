# Plan por fases para terminar NoiseASR

Actualizado: lunes 30 de noviembre de 2026, 22:30 (Bogotá); la tabla de estado se revisó a esa hora y
el resto del plan conserva la versión del domingo a las 16:30. Entrega: lunes 30 de noviembre de 2026.

Este plan reemplaza al anterior. De ese plan ya se cerraron la fase 0 (documentación en `main`) y la
fase 2 (entorno de WSL). Aquí la numeración vuelve a empezar desde lo que falta.

## 1. Estado verificado

| Parte | Estado | Evidencia |
|---|---|---|
| `main` en GitHub | `4d35ac8`, sin cambios; 0 pull requests | `git ls-remote --heads origin` y la API de GitHub, 30 nov 22:04 |
| README y preinforme | Versión del 30 de noviembre en `fase-6-experimentos`; entra a `main` por PR | Commit `1782c63` (54 páginas) |
| Python 3.11 en WSL | Listo en `~/.cache/speechlab-runtime/.venv` | `python -V` → `Python 3.11.18` |
| Paquetes de `requirements.lock` | Instalados (67) | Reporte de la fase 2 anterior |
| F1: `speechlab/data/` | Reescrito; `.gitignore` anclado a `/data/` | Commit `76beb6d`, decisión 14 |
| F2: ruff y pruebas | 51 pasan; la de integración pasa con los modelos | `51 passed, 1 deselected in 24.38s`; `1 passed` en integración |
| F3: Kaldi | Compilado el 30 nov en 43 min con 2 hilos | Decisión 15; `logs/dia_kaldi_build.log` del clon |
| F4: corpus en `data/` | Smoke listo en `~/NoiseASR/data` | `audit.json`: 1427, 1089 y 92 enunciados; 30 conversaciones |
| F5: modelos en `artifacts/smoke/` | `dae`, `speaker` y `asr` entrenados; fuera de Git | WER de desarrollo del ASR: 30,66 % con peso 10 |
| F6: validación y experimentos | Validación pasa; E0, E1, E3 y E5 sin fallas | `artifacts/smoke/validated.json`; corridas en `docs/VERIFICATION.md` |
| F7: informe y presentación | PR #1 en `main` (5 dic); E1 y E3 rehechos con 10 grabaciones (6 dic); informe final, póster A1 V1 y V2 y 11 diapositivas en `fase-7-entrega`; pruebas del sistema sin fallas; falta la demo con micrófono por los autores para el 7 dic | `docs/Informe_Proyecto_Final_NoiseASR.docx`, `docs/Poster_NoiseASR_A1_v2.pptx`, `docs/Presentacion_NoiseASR.pptx` |
| Recursos de WSL | 8 núcleos, 7 GiB de RAM (5 libres), 951 GB libres en `/` | `nproc`, `free -g`, `df -h /` |

## 2. Mapa de fases

```mermaid
flowchart LR
    F1["F1 speechlab/data + .gitignore"] --> F2["F2 Pruebas completas"]
    F3["F3 Compilar Kaldi"] --> F5
    F2 --> F4["F4 Datos smoke"]
    F4 --> F5["F5 Entrenar ASR, CDAE, TDNN"]
    F5 --> F6["F6 Validación y experimentos"]
    F6 --> F7["F7 Informe final y video"]
    F7 -.-> F8["F8 Extensiones (después)"]
```

F3 no depende de F1: Kaldi se compila mientras se escribe `speechlab/data/`. Esa es la única forma de llegar
a tiempo.

## 3. Ruta crítica hasta la entrega

Los tiempos son estimaciones, no mediciones. Se corrigen con lo que tarde cada paso real.

| Ventana | Terminal A (código) | Terminal B (cómputo en WSL) |
|---|---|---|
| Dom 16:30–17:00 | Clonar en WSL y preparar variables | Lanzar F3 (Kaldi, 45–90 min) |
| Dom 17:00–19:30 | F1: escribir `speechlab/data/` y sus pruebas | F3 sigue |
| Dom 19:30–20:00 | F2: pruebas completas y `scripts.health` | — |
| Dom 20:00–21:00 | — | F4: descargar unos 500 MB y preparar manifiestos |
| Dom 21:00–Lun 03:00 | Redactar secciones fijas del informe final | F5: ASR, CDAE y TDNN (varias horas en CPU) |
| Lun 07:00–10:00 | — | F6: validación, E0 con 1 grabación, medir tiempo y luego E0, E1, E3, E5 |
| Lun 10:00–hora de entrega | F7: resultados reales al Word, PDF y video | Demo web para el video |

Si una ventana se pasa más de una hora, se aplica el plan B de la sección 6.

## 4. Preparación común (una vez)

Los corpus y el entrenamiento van en un clon dentro del disco Linux de WSL. En `/mnt/c` la lectura es muy lenta
(ver `docs/DECISIONS.md`, punto 5). La copia de Windows queda solo para el Word.

```bash
# En la terminal de Ubuntu-24.04
git clone https://github.com/JuanDiegoMT/NoiseASR.git ~/NoiseASR
cd ~/NoiseASR
cat > ~/noiseasr-env.sh <<'EOF'
cd ~/NoiseASR
source "$HOME/.cache/speechlab-runtime/.venv/bin/activate"
export PYTHONPATH="$HOME/NoiseASR"
export SPEECHLAB_PYTHON="$HOME/.cache/speechlab-runtime/.venv/bin/python"
export SPEECHLAB_KALDI_ROOT="$HOME/.cache/speechlab-runtime/kaldi"
export KALDI_BUILD_JOBS=2
export OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MKL_NUM_THREADS=2
EOF
source ~/noiseasr-env.sh
python -c "import torch, scipy, webrtcvad, jiwer; print('ok', torch.__version__)"
```

Los procesos largos se lanzan desde la terminal propia de Ubuntu, dentro de `tmux`, con su salida en `logs/`.
Así siguen vivos aunque se cierre el chat o el editor.

```bash
sudo apt-get install -y tmux
tmux new -s kaldi      # salir sin cortar: Ctrl+B y luego D; volver: tmux attach -t kaldi
```

## 5. Fases

### F1. Recuperar `speechlab/data/` y corregir `.gitignore` (crítica)

**Objetivo.** Que `import speechlab.data` funcione y los 18 archivos que lo usan arranquen.

**Causa.** La línea 7 de `.gitignore` (`data/`) no está anclada. Oculta la carpeta de corpus de la raíz y
también el paquete `speechlab/data/`, que nunca llegó a Git.

**Decisión (Juan Diego).** Plazo sugerido: una hora.

- **A. Restaurar.** Juan Diego copia `speechlab/data/` de su equipo original (Ubuntu 26.04). Conserva el
  formato exacto de los manifiestos y permite comparar con los conteos de `docs/VERIFICATION.md`
  (1427 / 1089 / 92 enunciados; 26 / 26 / 2 hablantes).
- **B. Rehacer.** Si no aparece, se escribe desde los contratos de la tabla siguiente. Es código nuevo y se
  declara así en `docs/DECISIONS.md`.

**Contratos que debe cumplir (tomados de los 18 archivos que lo usan).**

| Módulo | Función | Quién la usa | Qué debe hacer |
|---|---|---|---|
| `manifests.py` | `sha256(path)` | API, entrenamiento, benchmark, scripts | Hash hexadecimal del archivo, leído por bloques |
| | `atomic_json(path, value)` | 22 llamadas en API, scripts, entrenamiento y benchmark | Crear carpetas, escribir en temporal y `os.replace`; rechazar NaN e infinito en JSON |
| | `read_jsonl(path)` | Entrenamiento, benchmark, scripts | Lista de diccionarios; acepta `str` o `Path` |
| | `write_jsonl(path, rows, force=False)` | `prepare_data`, `generate_conversations`, `generate_stress`, `prepare_ami` | Escritura atómica; si el archivo existe con otro contenido, exigir `force` |
| | `audit_splits(splits)` | `prepare_data`, `common.py`, prueba unitaria | Lanzar `ValueError` con «leakage» si un `sha256`, `utt_id`, `speaker_id` o `noise_id` aparece en dos particiones; devolver conteos por partición |
| `librispeech.py` | `parse_librispeech(dir, split)` | `prepare_data` | Leer `*.trans.txt` y `.flac`; filas con `utt_id`, `speaker_id`, `chapter_id`, `audio_path` absoluto, `transcript`, `duration_s`, `sample_rate_hz`, `sha256`, `split` |
| | `write_kaldi(rows, dir)` | `prepare_data` | `wav.scp` (vía `sox … -t wav - \|`), `text`, `utt2spk`, `spk2utt`, ordenados; deben pasar `utils/validate_data_dir.sh --no-feats` |
| `musan.py` | `prepare_noise(dir, seed)` | `prepare_data` | `{train, dev, test}` con `noise_id`, `audio_path`, `split`, `source`, `category`, `duration_s`, `sample_rate_hz`, `sha256`; una categoría entera solo en prueba; sin duplicados |
| `synthetic.py` | `generate_conversation(rows, noise, out_dir, key, split, k, seed)` | `generate_conversations` (reintenta 100 veces si hay `ValueError`) | Unir enunciados completos de k hablantes con pausas de 0,15–0,9 s y duración de 15–120 s; guardar limpio y ruidoso; devolver `recording_id`, `clean_path`, `noisy_path`, `split`, `speaker_count`, `segments` (`speaker_id`, `start_s`, `end_s`, `text`, `source_utt_id`), `noise_id`, `gain`, `seed`, `duration_s` y guardar `<key>.json` |
| `ami.py` | `prepare_ami_session(session, audio, words_dir)` | `prepare_ami` (solo E6, opcional) | Leer las palabras NXT con tiempos y devolver `recording_id`, `audio_path`, `segments` |
| `__init__.py` | — | — | Paquete vacío |

La SNR de las conversaciones ruidosas no está fijada en la especificación. Si se rehace, se elige una (por
ejemplo, el rango de `configs/smoke.yaml`) y se anota en `docs/DECISIONS.md`.

**Pasos.**

1. Rama nueva: `git switch -c fase-1-speechlab-data`.
2. Cambiar la línea 7 de `.gitignore` de `data/` a `/data/`.
3. Restaurar (A) o escribir (B) los seis archivos.
4. Agregar `tests/unit/test_data.py` con señales generadas, sin corpus: ida y vuelta de JSONL, JSON atómico,
   fuga entre particiones, lectura de un árbol LibriSpeech mínimo, formato Kaldi y reglas de las conversaciones.
5. Registrar lo hecho en `docs/DECISIONS.md` y `docs/VERIFICATION.md`.
6. Commit y `git push -u origin fase-1-speechlab-data`; abrir PR hacia `main`.

**Cierre (comandos que deben pasar).**

```bash
git check-ignore -v speechlab/data/manifests.py   # no debe imprimir nada
git check-ignore -v data/raw/x                    # debe imprimir /data/
python -c "import speechlab.data.manifests, speechlab.data.librispeech, speechlab.data.musan, speechlab.data.synthetic, speechlab.data.ami"
git ls-files speechlab/data                        # seis archivos
```

**Tiempo.** A: 15 min. B: 2–3 h.

### F2. Pruebas completas

**Objetivo.** Repetir en esta copia la verificación que hoy solo existe del equipo original.

```bash
source ~/noiseasr-env.sh
python -m scripts.health
python -m pytest -q -m 'not integration' 2>&1 | tee logs/unit_fase2.log
python -m ruff check app speechlab scripts experiments tests
node --check app/static/app.js   # si node está instalado
```

**Atención.** La prueba `test_real_worker_silence_partial_and_reference_privacy` falló una vez en el equipo
original (`docs/VERIFICATION.md`). Si vuelve a fallar, se corrige antes de seguir.

**Cierre.** Todas las pruebas unitarias pasan y la única omitida es la de integración. El resultado exacto se
anota en `docs/VERIFICATION.md`.

**Tiempo.** 15–30 min.

### F3. Compilar Kaldi (en paralelo con F1)

**Objetivo.** Binarios reales al commit `e02e35f0254bb033fab73d1df99fc34123e31d56` (`artifacts/kaldi_version.txt`).

```bash
tmux new -s kaldi
source ~/noiseasr-env.sh
mkdir -p logs
bash scripts/setup_kaldi.sh 2>&1 | tee logs/kaldi_build.log
test -x "$SPEECHLAB_KALDI_ROOT/src/gmmbin/gmm-latgen-faster" && echo gmm-latgen-faster ok
test -x "$SPEECHLAB_KALDI_ROOT/src/featbin/compute-mfcc-feats" && echo compute-mfcc-feats ok
```

`setup_kaldi.sh` no importa `speechlab.data`, así que puede correr antes de F1. Ya incluye `CC="gcc -std=gnu11"`
para `sph2pipe` y el enlace con LAPACKE.

**Riesgos.** Con más de 2 hilos el enlace puede agotar la RAM. Si falla, guardar `logs/kaldi_build.log`,
leer el primer error y volver a lanzar el mismo comando: el script retoma lo ya compilado.

**Cierre.** El log termina con `Kaldi compilation verified` y las dos comprobaciones dicen `ok`.

**Tiempo.** 45–90 min.

### F4. Datos del perfil smoke

**Objetivo.** Voz real con particiones auditadas, sin hablantes repetidos entre particiones.

```bash
source ~/noiseasr-env.sh
python -m scripts.download_data --profile smoke --datasets librispeech lm 2>&1 | tee logs/download_smoke.log
python -m scripts.prepare_data --profile smoke --noise-source generated 2>&1 | tee logs/prepare_smoke.log
python -m scripts.generate_conversations --profile smoke 2>&1 | tee logs/conversations_smoke.log
cat data/manifests/smoke/audit.json
```

**Decisión sobre el ruido.** MUSAN pesa unos 11 GB. Para llegar a tiempo se usa `--noise-source generated`
(blanco, rosa y zumbido para entrenar; impulsivo solo para prueba). En el informe se declara que no hay ruido
ambiental real. Por eso la condición `environment` de E1 usa ruido impulsivo generado, no grabado.

**Cierre.** Existen `audit.json` sin fugas, `train/dev/test.jsonl`, `noise_*.jsonl`, `conversations_*.jsonl`
(10 por partición) y `data/kaldi/smoke/{train,dev,test}` válidos.

**Tiempo.** 30–60 min (unos 500 MB entre Mini LibriSpeech y el modelo de lenguaje).

### F5. Entrenar el perfil smoke

**Objetivo.** Los tres modelos reales en `artifacts/smoke/`, usando solo `train` y `dev`.

Orden recomendado. Los pasos 2 y 3 pueden correr en otra sesión de `tmux` mientras corre el paso 1, porque cada
uno usa 2 hilos.

```bash
source ~/noiseasr-env.sh
# 1. Kaldi GMM-HMM: monofonos → alineamiento → trifonos con deltas → grafo HCLG → decodificación de dev
bash scripts/train_asr.sh --profile smoke --jobs 2 2>&1 | tee logs/asr_smoke.log
# 2. Autoencoder con Adam
python -m speechlab.training.train_dae --config configs/smoke.yaml --device cpu 2>&1 | tee logs/dae_smoke.log
# 3. Modelo de hablante con Adam
python -m speechlab.training.train_speaker --config configs/smoke.yaml --device cpu 2>&1 | tee logs/speaker_smoke.log
# 4. Umbral de agrupamiento con dev (después de 3)
python -m scripts.tune_diarization --config configs/smoke.yaml 2>&1 | tee logs/tune_smoke.log
ls artifacts/smoke/asr artifacts/smoke/dae artifacts/smoke/speaker
```

**Qué anotar para el informe.** WER de `exp/tri1/decode_dev`; curvas de pérdida del CDAE; EER del modelo de
hablante; umbral elegido y DER de desarrollo en `calibration.json`; tiempo de cada paso.

**Riesgo de tiempo.** Si el CDAE o el modelo de hablante no terminan a tiempo, se usa `--max-steps`. Es un
límite de prueba que queda registrado en los metadatos, y el informe debe decir que el entrenamiento fue
recortado.

**Cierre.** Los tres bundles existen con `training_manifest.json`, y `train_asr.sh` terminó sin error.

**Tiempo.** 3–6 h en CPU (estimación sin medir).

### F6. Validación de extremo a extremo y experimentos

**Objetivo.** Las primeras cifras reales de WER, DER, cpWER, conteo, ΔSNR, SI-SDR y RTF.

```bash
source ~/noiseasr-env.sh
python -m scripts.validate_models --profile smoke 2>&1 | tee logs/validate_smoke.log
python -m pytest -q -m integration 2>&1 | tee logs/integration.log
# Piloto: medir cuánto tarda una grabación
time python -m speechlab.evaluation.benchmark --config configs/smoke.yaml --experiments E0 --limit 1
```

**Presupuesto.** E1 tiene 21 condiciones y E3 tiene 18. Cada condición corre las tres ramas, y por defecto en dos
modos de turnos. Con el tiempo del piloto, el costo total es: tiempo por grabación × condiciones × grabaciones ×
modos. Si no alcanza el tiempo, se recorta así, en este orden:

```bash
python -m speechlab.evaluation.benchmark --config configs/smoke.yaml --experiments E0 E5
python -m speechlab.evaluation.benchmark --config configs/smoke.yaml --experiments E1 E3 --limit 3 --turns predicted
```

**Demo web para el video.**

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Abrir `http://127.0.0.1:8000`, subir una conversación de prueba y una grabación propia, comparar las tres ramas
y mostrar `/api/health`. Seguir la lista de `docs/DEMO.md`.

**Cierre.** Existe `results/<run_id>/` con `per_recording.csv`, `aggregate.csv` y `failures.json`; la prueba de
integración pasa; la demo funciona con audio real.

**Tiempo.** 2–3 h.

### F7. Informe final, presentación y video

**Objetivo.** Pasar del preinforme al informe final con las cifras reales.

1. Copiar `results/<run_id>/` de WSL a Windows (`\\wsl$\Ubuntu-24.04\home\<usuario>\NoiseASR\results`).
2. En `docs/informe/generar_preinforme.py`:
   - portada «Informe final» y fecha de entrega;
   - sección 4 con fechas y estados reales;
   - sección 5 con conteos reales, umbral calibrado y parámetros congelados;
   - sección 6.7 con tablas de WER, DER, cpWER, conteo, ΔSNR, SI-SDR y RTF, intervalos bootstrap y
     denominadores; curvas de entrenamiento; un caso favorable y uno desfavorable;
   - secciones 7 y 8 que respondan la pregunta de investigación con cifras;
   - resumen escrito al final.
3. Ampliar `docs/informe/trazabilidad.json` con el `run_id`, el commit y el comando de cada cifra.
4. Generar `docs/Informe_Proyecto_Final_NoiseASR.docx` y el PDF con `revisar_word.ps1 -Pdf`; revisar todas
   las páginas.
5. Presentación de 7 diapositivas o video de 6–8 min: problema, flujo, teoría usada, diseño experimental,
   demo, resultados y límites.

**Cierre.** Word y PDF revisados, video probado (audio, tamaño de letra y enlace), PR fusionado en `main`.

**Tiempo.** 3–4 h.

### F8. Extensiones (después de la entrega)

| Extensión | Requiere |
|---|---|
| Ruido ambiental real (MUSAN) y E2 | Descargar unos 11 GB y repetir F4–F6 |
| Perfil final (LibriSpeech 100 h) | Más disco, RAM y muchas horas de CPU |
| E4 (distorsión LTI) | Solo tiempo de cómputo |
| E6 (AMI) | Corpus con licencia y `speechlab/data/ami.py` completo |
| E8 (solapamiento) | `scripts/generate_stress.py` y una corrida |
| Huffman sobre índices PCM y códigos Hamming o convolucionales (E7) | Código nuevo (especificación §5.4) |

## 6. Plan B si no alcanza el tiempo

Se recorta en este orden y cada recorte se declara en el informe:

1. E1 y E3 con `--limit 3 --turns predicted`.
2. Sin E1 ni E3: solo E0 y E5.
3. CDAE y modelo de hablante con `--max-steps`.
4. Si F5 no termina, el informe final mantiene los controles DSP y la teoría, muestra lo que sí corrió
   (por ejemplo la WER de dev de Kaldi) y deja el resto como pendiente. No se inventan cifras.

## 7. Reparto sugerido

| Persona | Tareas |
|---|---|
| Juan Diego Mendoza Torres | Buscar `speechlab/data/` (decisión A/B en una hora); revisar y fusionar los PR; grabar la demo |
| Juan David Ardila Pacheco | Lanzar F3 ya; F1 (B) si toca; F4–F6 en WSL; F7 informe final |

## 8. Flujo de Git

- Una rama por fase: `fase-1-speechlab-data`, `fase-2-pruebas`, `fase-5-entrenamiento`, `fase-7-informe-final`.
- Cada rama se sube con `git push -u origin <rama>` y entra a `main` por PR.
- Nunca se suben `data/`, `artifacts/*`, `results/`, `logs/`, audios ni checkpoints (ya están en `.gitignore`).
- Las cifras del informe se respaldan con `trazabilidad.json`, no con archivos de resultados en Git.

## 9. Reglas del proyecto que no cambian

Tomadas de `AGENTS.md`: no inventar datos, entrenamientos, transcripciones ni métricas; Adam para los modelos
neuronales nuevos y re-estimación estadística para Kaldi; smoke antes de escalar; registrar decisiones y
comprobaciones reales en `docs/`; no usar servicios externos de audio.
