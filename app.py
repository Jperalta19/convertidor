"""
Aplicación web Flask para el Convertidor Universal de Archivos.
"""

from __future__ import annotations

import os
import shutil
import tempfile
import time
import uuid
from pathlib import Path

from flask import Flask, jsonify, render_template, request, send_from_directory
from werkzeug.exceptions import RequestEntityTooLarge

from converter import (
    ConversionError,
    convert_file,
    detect_file_format,
    get_full_catalog,
    get_targets_for_format,
)

BASE_DIR = Path(__file__).resolve().parent
JOBS_ROOT = Path(tempfile.gettempdir()) / "convertidor_universal_jobs"
JOBS_ROOT.mkdir(parents=True, exist_ok=True)
JOB_TTL_SECONDS = 30 * 60  # 30 minutos

app = Flask(__name__, template_folder=str(BASE_DIR / "templates"), static_folder=str(BASE_DIR / "static"))
app.config["MAX_CONTENT_LENGTH"] = 500 * 1024 * 1024  # 500 MB


def cleanup_old_jobs() -> None:
    """Elimina carpetas de trabajos expirados para no llenar el disco."""
    now = time.time()
    try:
        for entry in JOBS_ROOT.iterdir():
            if not entry.is_dir():
                continue
            try:
                if now - entry.stat().st_mtime > JOB_TTL_SECONDS:
                    shutil.rmtree(entry, ignore_errors=True)
            except OSError:
                pass
    except OSError:
        pass


@app.errorhandler(RequestEntityTooLarge)
def handle_large_file(_err: RequestEntityTooLarge):
    return jsonify({"error": "El archivo supera el límite máximo permitido de 500 MB."}), 413


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/formats", methods=["GET"])
def api_formats():
    return jsonify(get_full_catalog())


@app.route("/api/inspect", methods=["POST"])
def api_inspect():
    """Detecta el formato real de un archivo (útil si no tiene extensión conocida)."""
    uploaded = request.files.get("file")
    if not uploaded or not uploaded.filename:
        return jsonify({"error": "No se recibió ningún archivo."}), 400

    tmp_dir = Path(tempfile.mkdtemp(prefix="inspect_", dir=JOBS_ROOT))
    try:
        sample_path = tmp_dir / "sample.bin"
        # Leer primeros 256 KB es suficiente para detección por magic bytes o texto
        sample_path.write_bytes(uploaded.stream.read(256 * 1024))
        detected = detect_file_format(sample_path, uploaded.filename)
        if not detected:
            return jsonify({"detected": None, "targets": []})

        catalog = get_full_catalog()
        info = catalog["formats"].get(detected)
        return jsonify({
            "detected": detected,
            "format_info": info,
            "targets": get_targets_for_format(detected),
        })
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


@app.route("/api/convert", methods=["POST"])
def api_convert():
    cleanup_old_jobs()

    uploaded = request.files.get("file")
    target_format = (request.form.get("target_format") or "").strip().lower().lstrip(".")
    quality = (request.form.get("quality") or "high").strip().lower()
    dpi_raw = request.form.get("dpi", "180")

    if not uploaded or not uploaded.filename:
        return jsonify({"error": "Por favor selecciona un archivo para convertir."}), 400
    if not target_format:
        return jsonify({"error": "Por favor selecciona un formato de destino."}), 400

    try:
        dpi = int(dpi_raw)
    except ValueError:
        dpi = 180

    job_id = uuid.uuid4().hex
    job_dir = JOBS_ROOT / job_id
    in_dir = job_dir / "in"
    out_dir = job_dir / "out"
    in_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    original_name = Path(uploaded.filename).name
    in_ext = Path(original_name).suffix.lower()
    input_path = in_dir / f"source{in_ext}"
    uploaded.save(str(input_path))
    input_size = input_path.stat().st_size

    started = time.perf_counter()
    try:
        output_path = convert_file(
            input_path=input_path,
            original_filename=original_name,
            target_ext=target_format,
            out_dir=out_dir,
            options={"quality": quality, "dpi": dpi},
        )
    except ConversionError as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        return jsonify({"error": str(exc)}), 400
    except Exception as exc:
        shutil.rmtree(job_dir, ignore_errors=True)
        return jsonify({"error": f"Error inesperado durante la conversión: {exc}"}), 500
    finally:
        # Ya no necesitamos conservar el archivo origen
        shutil.rmtree(in_dir, ignore_errors=True)

    elapsed_ms = int((time.perf_counter() - started) * 1000)
    output_size = output_path.stat().st_size
    output_name = output_path.name

    return jsonify({
        "job_id": job_id,
        "output_filename": output_name,
        "output_size": output_size,
        "input_size": input_size,
        "duration_ms": elapsed_ms,
        "is_zip": output_path.suffix.lower() == ".zip",
        "download_url": f"/api/download/{job_id}/{output_name}",
    })


@app.route("/api/download/<job_id>/<path:filename>", methods=["GET"])
def api_download(job_id: str, filename: str):
    if not job_id.isalnum():
        return jsonify({"error": "ID de trabajo inválido."}), 400
    out_dir = JOBS_ROOT / job_id / "out"
    safe_name = Path(filename).name
    target = out_dir / safe_name
    if not target.exists():
        return jsonify({"error": "El archivo convertido ya expiró o no existe."}), 404
    return send_from_directory(str(out_dir), safe_name, as_attachment=True, download_name=safe_name)


if __name__ == "__main__":
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "5050"))
    print(f"Convertidor Universal corriendo en http://127.0.0.1:{port}")
    app.run(host=host, port=port, debug=False, threaded=True)
