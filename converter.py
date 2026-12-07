"""
Motor universal de conversión de archivos.
Soporta documentos, hojas de cálculo, presentaciones, datos, imágenes, video y audio.
"""

from __future__ import annotations

import csv
import html
import io
import json
import os
import shutil
import subprocess
import tempfile
import zipfile
from pathlib import Path
from typing import Any

import filetype
import html2text
import markdown
import yaml
from PIL import Image, ImageOps

try:
    import pymupdf as fitz
except ImportError:
    try:
        import fitz  # type: ignore
    except ImportError:
        fitz = None

try:
    from pdf2docx import Converter as PDF2DocxConverter
except ImportError:
    PDF2DocxConverter = None


# ---------------------------------------------------------------------------
# Catálogo de formatos soportados
# ---------------------------------------------------------------------------

CATEGORY_META: dict[str, dict[str, str]] = {
    "document": {"label": "Documentos", "icon": "📄"},
    "spreadsheet": {"label": "Hojas de cálculo", "icon": "📊"},
    "presentation": {"label": "Presentaciones", "icon": "📽️"},
    "data": {"label": "Datos y texto", "icon": "🗂️"},
    "image": {"label": "Imágenes", "icon": "🖼️"},
    "video": {"label": "Video", "icon": "🎬"},
    "audio": {"label": "Audio", "icon": "🎵"},
}

FORMAT_INFO: dict[str, dict[str, str]] = {
    # Documentos
    "pdf": {"name": "PDF", "desc": "Documento portátil", "category": "document"},
    "docx": {"name": "DOCX", "desc": "Microsoft Word", "category": "document"},
    "doc": {"name": "DOC", "desc": "Word clásico (97-2003)", "category": "document"},
    "odt": {"name": "ODT", "desc": "LibreOffice / OpenDocument", "category": "document"},
    "rtf": {"name": "RTF", "desc": "Texto enriquecido", "category": "document"},
    "txt": {"name": "TXT", "desc": "Texto plano", "category": "document"},
    "html": {"name": "HTML", "desc": "Página web", "category": "document"},
    "htm": {"name": "HTM", "desc": "Página web", "category": "document"},
    "md": {"name": "MD", "desc": "Markdown", "category": "document"},
    # Hojas de cálculo
    "xlsx": {"name": "XLSX", "desc": "Microsoft Excel", "category": "spreadsheet"},
    "xls": {"name": "XLS", "desc": "Excel clásico (97-2003)", "category": "spreadsheet"},
    "ods": {"name": "ODS", "desc": "LibreOffice Calc", "category": "spreadsheet"},
    "csv": {"name": "CSV", "desc": "Valores separados por coma", "category": "spreadsheet"},
    "tsv": {"name": "TSV", "desc": "Valores separados por tabulador", "category": "spreadsheet"},
    # Presentaciones
    "pptx": {"name": "PPTX", "desc": "Microsoft PowerPoint", "category": "presentation"},
    "ppt": {"name": "PPT", "desc": "PowerPoint clásico", "category": "presentation"},
    "odp": {"name": "ODP", "desc": "LibreOffice Impress", "category": "presentation"},
    # Datos
    "json": {"name": "JSON", "desc": "Datos estructurados JSON", "category": "data"},
    "yaml": {"name": "YAML", "desc": "Configuración / datos YAML", "category": "data"},
    "yml": {"name": "YML", "desc": "Configuración / datos YAML", "category": "data"},
    "xml": {"name": "XML", "desc": "Documento XML", "category": "data"},
    # Imágenes
    "png": {"name": "PNG", "desc": "Sin pérdida + transparencia", "category": "image"},
    "jpg": {"name": "JPG", "desc": "JPEG fotografía comprimida", "category": "image"},
    "jpeg": {"name": "JPEG", "desc": "JPEG fotografía comprimida", "category": "image"},
    "webp": {"name": "WEBP", "desc": "Formato web moderno", "category": "image"},
    "gif": {"name": "GIF", "desc": "Imagen / animación GIF", "category": "image"},
    "bmp": {"name": "BMP", "desc": "Mapa de bits sin compresión", "category": "image"},
    "tiff": {"name": "TIFF", "desc": "Alta calidad / impresión", "category": "image"},
    "tif": {"name": "TIF", "desc": "Alta calidad / impresión", "category": "image"},
    "ico": {"name": "ICO", "desc": "Ícono de aplicación / favicon", "category": "image"},
    "avif": {"name": "AVIF", "desc": "Compresión AV1 moderna", "category": "image"},
    "jxl": {"name": "JXL", "desc": "JPEG XL alta eficiencia", "category": "image"},
    "jp2": {"name": "JP2", "desc": "JPEG 2000", "category": "image"},
    "tga": {"name": "TGA", "desc": "Truevision Targa", "category": "image"},
    "ppm": {"name": "PPM", "desc": "Portable Pixmap", "category": "image"},
    "eps": {"name": "EPS", "desc": "PostScript encapsulado", "category": "image"},
    "pcx": {"name": "PCX", "desc": "Imagen PCX clásica", "category": "image"},
    "svg": {"name": "SVG", "desc": "Gráfico vectorial SVG", "category": "image"},
    "psd": {"name": "PSD", "desc": "Adobe Photoshop", "category": "image"},
    "qoi": {"name": "QOI", "desc": "Quite OK Image", "category": "image"},
    # Video
    "mp4": {"name": "MP4", "desc": "H.264 + AAC universal", "category": "video"},
    "mkv": {"name": "MKV", "desc": "Matroska alta calidad", "category": "video"},
    "webm": {"name": "WEBM", "desc": "VP9 + Opus para web", "category": "video"},
    "mov": {"name": "MOV", "desc": "QuickTime / Apple", "category": "video"},
    "avi": {"name": "AVI", "desc": "Video clásico compatible", "category": "video"},
    "flv": {"name": "FLV", "desc": "Flash Video", "category": "video"},
    "wmv": {"name": "WMV", "desc": "Windows Media Video", "category": "video"},
    "m4v": {"name": "M4V", "desc": "Video MPEG-4 Apple", "category": "video"},
    "mpeg": {"name": "MPEG", "desc": "MPEG-2 estándar", "category": "video"},
    "mpg": {"name": "MPG", "desc": "MPEG-2 estándar", "category": "video"},
    "ogv": {"name": "OGV", "desc": "Ogg Theora libre", "category": "video"},
    "3gp": {"name": "3GP", "desc": "Video móvil ligero", "category": "video"},
    "ts": {"name": "TS", "desc": "MPEG Transport Stream", "category": "video"},
    "vob": {"name": "VOB", "desc": "DVD Video", "category": "video"},
    # Audio
    "mp3": {"name": "MP3", "desc": "Audio universal", "category": "audio"},
    "wav": {"name": "WAV", "desc": "Audio sin compresión PCM", "category": "audio"},
    "ogg": {"name": "OGG", "desc": "Ogg Vorbis libre", "category": "audio"},
    "flac": {"name": "FLAC", "desc": "Sin pérdida (lossless)", "category": "audio"},
    "aac": {"name": "AAC", "desc": "Audio comprimido moderno", "category": "audio"},
    "m4a": {"name": "M4A", "desc": "Audio MPEG-4 / Apple", "category": "audio"},
    "opus": {"name": "OPUS", "desc": "Máxima eficiencia web/voz", "category": "audio"},
    "wma": {"name": "WMA", "desc": "Windows Media Audio", "category": "audio"},
    "aiff": {"name": "AIFF", "desc": "Audio PCM Apple", "category": "audio"},
    "aif": {"name": "AIF", "desc": "Audio PCM Apple", "category": "audio"},
    "ac3": {"name": "AC3", "desc": "Dolby Digital", "category": "audio"},
    "amr": {"name": "AMR", "desc": "Audio de voz móvil", "category": "audio"},
}

# Alias de extensiones para normalización
EXT_ALIASES: dict[str, str] = {
    "jpeg": "jpg",
    "tif": "tiff",
    "htm": "html",
    "yml": "yaml",
    "mpg": "mpeg",
    "aif": "aiff",
}

IMAGE_INPUTS = [
    "png", "jpg", "jpeg", "webp", "gif", "bmp", "tiff", "tif",
    "ico", "avif", "jxl", "jp2", "tga", "ppm", "eps", "pcx",
    "svg", "psd", "qoi",
]
IMAGE_OUTPUTS = [
    "png", "jpg", "webp", "gif", "bmp", "tiff", "ico", "pdf",
    "avif", "jxl", "jp2", "tga", "ppm", "eps", "pcx",
]

VIDEO_INPUTS = [
    "mp4", "mkv", "webm", "mov", "avi", "flv", "wmv", "m4v",
    "mpeg", "mpg", "ogv", "3gp", "ts", "vob",
]
VIDEO_OUTPUTS = [
    "mp4", "mkv", "webm", "mov", "avi", "flv", "wmv", "m4v",
    "mpeg", "ogv", "3gp", "ts", "gif",
]
AUDIO_FROM_VIDEO_OUTPUTS = ["mp3", "wav", "ogg", "flac", "aac", "m4a", "opus"]

AUDIO_INPUTS = [
    "mp3", "wav", "ogg", "flac", "aac", "m4a", "opus", "wma",
    "aiff", "aif", "ac3", "amr",
]
AUDIO_OUTPUTS = [
    "mp3", "wav", "ogg", "flac", "aac", "m4a", "opus", "wma",
    "aiff", "ac3",
]

DOC_WORD_INPUTS = ["docx", "doc", "odt", "rtf"]
DOC_TEXT_INPUTS = ["txt", "html", "htm", "md"]
SPREADSHEET_INPUTS = ["xlsx", "xls", "ods", "csv", "tsv"]
PRESENTATION_INPUTS = ["pptx", "ppt", "odp"]
DATA_INPUTS = ["json", "yaml", "yml", "xml"]


def normalize_ext(ext: str) -> str:
    return ext.lower().lstrip(".").strip()


def canonical_ext(ext: str) -> str:
    e = normalize_ext(ext)
    return EXT_ALIASES.get(e, e)


def get_targets_for_format(ext: str) -> list[dict[str, str]]:
    """Devuelve todos los formatos destino posibles para una extensión de entrada."""
    raw = normalize_ext(ext)
    canon = canonical_ext(raw)

    targets: list[tuple[str, str]] = []  # (target_ext, group_label)

    if canon == "pdf":
        for t in ["docx", "doc", "odt", "rtf", "txt", "html", "md"]:
            targets.append((t, "Documentos"))
        for t in ["png", "jpg", "webp", "tiff", "svg"]:
            targets.append((t, "Imágenes (por página)"))

    elif canon in DOC_WORD_INPUTS:
        for t in ["pdf", "docx", "doc", "odt", "rtf", "txt", "html", "md"]:
            targets.append((t, "Documentos"))
        for t in ["png", "jpg"]:
            targets.append((t, "Imágenes (por página)"))

    elif canon in ("txt", "html", "md"):
        for t in ["pdf", "docx", "doc", "odt", "rtf", "txt", "html", "md"]:
            targets.append((t, "Documentos"))
        for t in ["png", "jpg"]:
            targets.append((t, "Imágenes (por página)"))

    elif canon in ("xlsx", "xls", "ods"):
        for t in ["pdf", "xlsx", "xls", "ods", "csv", "tsv", "html", "json"]:
            targets.append((t, "Hojas de cálculo y datos"))

    elif canon in ("csv", "tsv"):
        for t in ["xlsx", "xls", "ods", "pdf", "csv", "tsv", "html", "json", "yaml", "txt"]:
            targets.append((t, "Hojas de cálculo y datos"))

    elif canon in PRESENTATION_INPUTS:
        for t in ["pdf", "pptx", "ppt", "odp", "html"]:
            targets.append((t, "Presentaciones y documentos"))
        for t in ["png", "jpg"]:
            targets.append((t, "Imágenes (por diapositiva)"))

    elif canon in ("json", "yaml"):
        for t in ["json", "yaml", "csv", "html", "txt", "pdf"]:
            targets.append((t, "Datos y documentos"))

    elif canon == "xml":
        for t in ["txt", "html", "pdf"]:
            targets.append((t, "Documentos"))

    elif raw in IMAGE_INPUTS or canon in IMAGE_INPUTS:
        for t in IMAGE_OUTPUTS:
            group = "Documento" if t == "pdf" else "Formatos de imagen"
            targets.append((t, group))
        if canon == "gif":
            for t in ["mp4", "webm", "mov", "mkv", "avi"]:
                targets.append((t, "Convertir animación a video"))

    elif raw in VIDEO_INPUTS or canon in VIDEO_INPUTS:
        for t in VIDEO_OUTPUTS:
            group = "Animación" if t == "gif" else "Formatos de video"
            targets.append((t, group))
        for t in AUDIO_FROM_VIDEO_OUTPUTS:
            targets.append((t, "Extraer solo audio"))

    elif raw in AUDIO_INPUTS or canon in AUDIO_INPUTS:
        for t in AUDIO_OUTPUTS:
            targets.append((t, "Formatos de audio"))

    # Excluir el propio formato origen (y su equivalente canónico)
    seen: set[str] = set()
    result: list[dict[str, str]] = []
    for t, group in targets:
        if t == raw or t == canon or t in seen:
            continue
        seen.add(t)
        info = FORMAT_INFO.get(t, {"name": t.upper(), "desc": "", "category": "document"})
        result.append({
            "ext": t,
            "name": info["name"],
            "desc": info["desc"],
            "category": info["category"],
            "group": group,
        })
    return result


def detect_file_format(file_path: Path, original_filename: str = "") -> str | None:
    """Detecta el formato del archivo usando extensión y magic bytes."""
    ext = normalize_ext(Path(original_filename or file_path.name).suffix)
    if ext and get_targets_for_format(ext):
        return ext

    kind = filetype.guess(str(file_path))
    if kind and kind.extension:
        guessed = normalize_ext(kind.extension)
        if get_targets_for_format(guessed):
            return guessed

    # Fallback para archivos de texto plano / JSON / YAML / XML / HTML / SVG
    try:
        sample = file_path.read_bytes()[:4096].decode("utf-8")
        stripped = sample.lstrip()
        if stripped.startswith("<svg") or "<svg " in sample:
            return "svg"
        if stripped.lower().startswith("<!doctype html") or stripped.lower().startswith("<html"):
            return "html"
        if stripped.startswith("<?xml"):
            return "xml"
        if stripped.startswith("{") or stripped.startswith("["):
            try:
                json.loads(file_path.read_text(encoding="utf-8"))
                return "json"
            except Exception:
                pass
        return "txt"
    except Exception:
        return None


def get_full_catalog() -> dict[str, Any]:
    """Devuelve el catálogo completo para el frontend."""
    all_inputs = sorted(set(
        ["pdf"]
        + DOC_WORD_INPUTS
        + DOC_TEXT_INPUTS
        + SPREADSHEET_INPUTS
        + PRESENTATION_INPUTS
        + DATA_INPUTS
        + IMAGE_INPUTS
        + VIDEO_INPUTS
        + AUDIO_INPUTS
    ))

    formats_map: dict[str, Any] = {}
    by_category: dict[str, list[str]] = {k: [] for k in CATEGORY_META}

    for ext in all_inputs:
        info = FORMAT_INFO.get(ext, {"name": ext.upper(), "desc": "", "category": "document"})
        cat = info["category"]
        targets = get_targets_for_format(ext)
        formats_map[ext] = {
            "ext": ext,
            "name": info["name"],
            "desc": info["desc"],
            "category": cat,
            "category_label": CATEGORY_META[cat]["label"],
            "category_icon": CATEGORY_META[cat]["icon"],
            "targets": targets,
        }
        if ext not in EXT_ALIASES:
            by_category[cat].append(ext)

    return {
        "categories": CATEGORY_META,
        "by_category": by_category,
        "formats": formats_map,
    }


# ---------------------------------------------------------------------------
# Utilidades de ejecución
# ---------------------------------------------------------------------------

class ConversionError(Exception):
    """Error controlado durante la conversión."""


def _run_cmd(cmd: list[str], timeout: int = 300) -> subprocess.CompletedProcess[str]:
    try:
        proc = subprocess.run(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise ConversionError("La conversión excedió el tiempo máximo permitido.") from exc
    except FileNotFoundError as exc:
        raise ConversionError(f"Herramienta requerida no encontrada: {cmd[0]}") from exc

    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "").strip()
        last_lines = "\n".join(err.splitlines()[-6:])
        raise ConversionError(f"Error al ejecutar {cmd[0]}: {last_lines or 'código ' + str(proc.returncode)}")
    return proc


def _libreoffice_convert(
    input_path: Path,
    target_ext: str,
    out_dir: Path,
    infilter: str | None = None,
    convert_filter: str | None = None,
) -> Path:
    """Convierte con LibreOffice usando un perfil de usuario aislado."""
    profile_dir = out_dir / f".lo_profile_{os.getpid()}_{next(tempfile._get_candidate_names())}"
    profile_dir.mkdir(parents=True, exist_ok=True)
    try:
        fmt_arg = f"{target_ext}:{convert_filter}" if convert_filter else target_ext
        cmd = [
            "libreoffice",
            "--headless",
            "--nologo",
            "--nodefault",
            "--nofirststartwizard",
            f"-env:UserInstallation=file://{profile_dir}",
        ]
        if infilter:
            cmd.append(f"--infilter={infilter}")
        cmd.extend(["--convert-to", fmt_arg, "--outdir", str(out_dir), str(input_path)])
        _run_cmd(cmd, timeout=240)

        expected = out_dir / f"{input_path.stem}.{target_ext}"
        if expected.exists():
            return expected

        # Buscar cualquier archivo nuevo con esa extensión
        matches = sorted(out_dir.glob(f"*.{target_ext}"), key=lambda p: p.stat().st_mtime, reverse=True)
        if matches:
            return matches[0]
        raise ConversionError(f"LibreOffice no generó el archivo .{target_ext} esperado.")
    finally:
        shutil.rmtree(profile_dir, ignore_errors=True)


def _zip_files(files: list[Path], zip_path: Path) -> Path:
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            zf.write(f, arcname=f.name)
    return zip_path


# ---------------------------------------------------------------------------
# Conversores especializados
# ---------------------------------------------------------------------------

def _pdf_to_docx(input_path: Path, out_dir: Path, base_stem: str) -> Path:
    out_docx = out_dir / f"{base_stem}.docx"
    if PDF2DocxConverter is not None:
        try:
            cv = PDF2DocxConverter(str(input_path))
            try:
                cv.convert(str(out_docx), start=0, end=None)
            finally:
                cv.close()
            if out_docx.exists() and out_docx.stat().st_size > 0:
                return out_docx
        except Exception:
            # Si pdf2docx falla con un PDF complejo, recurrimos a LibreOffice
            pass

    converted = _libreoffice_convert(input_path, "docx", out_dir, infilter="writer_pdf_import")
    if converted != out_docx:
        shutil.move(str(converted), str(out_docx))
    return out_docx


def _pdf_to_images(input_path: Path, target_ext: str, out_dir: Path, base_stem: str, dpi: int = 180) -> Path:
    pages_dir = out_dir / "_pdf_pages"
    pages_dir.mkdir(parents=True, exist_ok=True)
    generated: list[Path] = []

    if target_ext == "svg":
        if fitz is None:
            raise ConversionError("PyMuPDF no está instalado para exportar PDF a SVG.")
        doc = fitz.open(str(input_path))
        try:
            for idx, page in enumerate(doc, start=1):
                svg_text = page.get_svg_image()
                out_svg = pages_dir / f"{base_stem}_pagina_{idx:03d}.svg"
                out_svg.write_text(svg_text, encoding="utf-8")
                generated.append(out_svg)
        finally:
            doc.close()
    elif fitz is not None:
        doc = fitz.open(str(input_path))
        try:
            zoom = dpi / 72.0
            mat = fitz.Matrix(zoom, zoom)
            pil_pages: list[Image.Image] = []
            for idx, page in enumerate(doc, start=1):
                pix = page.get_pixmap(matrix=mat, alpha=False)
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                if target_ext == "tiff":
                    pil_pages.append(img)
                else:
                    out_img = pages_dir / f"{base_stem}_pagina_{idx:03d}.{target_ext}"
                    save_fmt = "JPEG" if target_ext == "jpg" else target_ext.upper()
                    save_kwargs: dict[str, Any] = {}
                    if target_ext in ("jpg", "webp"):
                        save_kwargs["quality"] = 92
                    img.save(out_img, format=save_fmt, **save_kwargs)
                    generated.append(out_img)

            if target_ext == "tiff":
                if not pil_pages:
                    raise ConversionError("El PDF no contiene páginas.")
                out_tiff = out_dir / f"{base_stem}.tiff"
                pil_pages[0].save(
                    out_tiff,
                    format="TIFF",
                    save_all=True,
                    append_images=pil_pages[1:],
                    compression="tiff_deflate",
                )
                return out_tiff
        finally:
            doc.close()
    else:
        # Fallback usando pdftoppm
        prefix = pages_dir / f"{base_stem}_pagina"
        flag = "-jpeg" if target_ext == "jpg" else "-png"
        _run_cmd(["pdftoppm", flag, "-r", str(dpi), str(input_path), str(prefix)])
        raw_files = sorted(pages_dir.glob(f"{base_stem}_pagina*"))
        if target_ext in ("png", "jpg"):
            for idx, f in enumerate(raw_files, start=1):
                dest = pages_dir / f"{base_stem}_pagina_{idx:03d}.{target_ext}"
                shutil.move(str(f), str(dest))
                generated.append(dest)
        elif target_ext == "webp":
            for idx, f in enumerate(raw_files, start=1):
                dest = pages_dir / f"{base_stem}_pagina_{idx:03d}.webp"
                with Image.open(f) as im:
                    im.save(dest, format="WEBP", quality=92)
                generated.append(dest)
        elif target_ext == "tiff":
            pil_pages = [Image.open(f).convert("RGB") for f in raw_files]
            if not pil_pages:
                raise ConversionError("El PDF no contiene páginas.")
            out_tiff = out_dir / f"{base_stem}.tiff"
            pil_pages[0].save(out_tiff, format="TIFF", save_all=True, append_images=pil_pages[1:])
            return out_tiff

    if not generated:
        raise ConversionError("No se pudieron renderizar páginas del PDF.")
    if len(generated) == 1:
        final = out_dir / f"{base_stem}.{target_ext}"
        shutil.move(str(generated[0]), str(final))
        return final

    zip_out = out_dir / f"{base_stem}_{target_ext}.zip"
    return _zip_files(generated, zip_out)


def _convert_pdf(input_path: Path, target_ext: str, out_dir: Path, base_stem: str, options: dict[str, Any]) -> Path:
    if target_ext == "docx":
        return _pdf_to_docx(input_path, out_dir, base_stem)

    if target_ext in ("doc", "odt", "rtf"):
        work = out_dir / "_pdf_tmp"
        work.mkdir(parents=True, exist_ok=True)
        docx_path = _pdf_to_docx(input_path, work, base_stem)
        res = _libreoffice_convert(docx_path, target_ext, out_dir)
        final = out_dir / f"{base_stem}.{target_ext}"
        if res != final:
            shutil.move(str(res), str(final))
        return final

    if target_ext == "txt":
        out_txt = out_dir / f"{base_stem}.txt"
        if shutil.which("pdftotext"):
            _run_cmd(["pdftotext", "-layout", str(input_path), str(out_txt)])
            return out_txt
        if fitz is not None:
            doc = fitz.open(str(input_path))
            try:
                text = "\n\n".join(page.get_text("text") for page in doc)
            finally:
                doc.close()
            out_txt.write_text(text, encoding="utf-8")
            return out_txt
        raise ConversionError("No hay herramienta disponible para extraer texto de PDF.")

    if target_ext == "html":
        out_html = out_dir / f"{base_stem}.html"
        if fitz is not None:
            doc = fitz.open(str(input_path))
            try:
                body_parts = [f"<section class='pdf-page'>{page.get_text('html')}</section>" for page in doc]
            finally:
                doc.close()
            html_doc = (
                "<!DOCTYPE html><html lang='es'><head><meta charset='utf-8'>"
                f"<title>{html.escape(base_stem)}</title>"
                "<style>body{font-family:system-ui,sans-serif;max-width:900px;margin:2rem auto;padding:0 1rem;}"
                ".pdf-page{margin-bottom:2rem;padding-bottom:1.5rem;border-bottom:1px solid #ddd;}</style>"
                "</head><body>" + "\n".join(body_parts) + "</body></html>"
            )
            out_html.write_text(html_doc, encoding="utf-8")
            return out_html
        res = _libreoffice_convert(input_path, "html", out_dir, infilter="writer_pdf_import")
        if res != out_html:
            shutil.move(str(res), str(out_html))
        return out_html

    if target_ext == "md":
        work = out_dir / "_pdf_md"
        work.mkdir(parents=True, exist_ok=True)
        html_path = _convert_pdf(input_path, "html", work, base_stem, options)
        converter = html2text.HTML2Text()
        converter.ignore_links = False
        converter.body_width = 0
        md_text = converter.handle(html_path.read_text(encoding="utf-8", errors="replace"))
        out_md = out_dir / f"{base_stem}.md"
        out_md.write_text(md_text.strip() + "\n", encoding="utf-8")
        return out_md

    if target_ext in ("png", "jpg", "webp", "tiff", "svg"):
        dpi = int(options.get("dpi", 180))
        dpi = max(72, min(dpi, 300))
        return _pdf_to_images(input_path, target_ext, out_dir, base_stem, dpi=dpi)

    raise ConversionError(f"Conversión no soportada: PDF -> {target_ext.upper()}")


def _wrap_html(body: str, title: str) -> str:
    return (
        "<!DOCTYPE html>\n<html lang='es'>\n<head>\n<meta charset='utf-8'>\n"
        f"<title>{html.escape(title)}</title>\n"
        "<style>"
        "body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;"
        "line-height:1.6;max-width:860px;margin:2rem auto;padding:0 1.25rem;color:#1f2937;}"
        "pre{background:#f3f4f6;padding:1rem;border-radius:6px;overflow-x:auto;}"
        "code{background:#f3f4f6;padding:0.15rem 0.35rem;border-radius:4px;font-family:monospace;}"
        "table{border-collapse:collapse;width:100%;margin:1rem 0;}"
        "th,td{border:1px solid #d1d5db;padding:0.5rem 0.75rem;text-align:left;}"
        "th{background:#f9fafb;}"
        "blockquote{border-left:4px solid #cbd5e1;margin:1rem 0;padding-left:1rem;color:#4b5563;}"
        "</style>\n</head>\n<body>\n"
        f"{body}\n</body>\n</html>\n"
    )


def _convert_document(
    input_path: Path,
    src_ext: str,
    target_ext: str,
    out_dir: Path,
    base_stem: str,
    options: dict[str, Any],
) -> Path:
    if src_ext == "pdf":
        return _convert_pdf(input_path, target_ext, out_dir, base_stem, options)

    # Documento/Presentación -> Imágenes (vía PDF intermedio)
    if target_ext in ("png", "jpg"):
        work = out_dir / "_doc_to_img"
        work.mkdir(parents=True, exist_ok=True)
        pdf_path = _convert_document(input_path, src_ext, "pdf", work, base_stem, options)
        dpi = int(options.get("dpi", 180))
        return _pdf_to_images(pdf_path, target_ext, out_dir, base_stem, dpi=max(72, min(dpi, 300)))

    # Markdown origen
    if src_ext == "md":
        md_content = input_path.read_text(encoding="utf-8", errors="replace")
        if target_ext == "txt":
            out_txt = out_dir / f"{base_stem}.txt"
            out_txt.write_text(md_content, encoding="utf-8")
            return out_txt

        html_body = markdown.markdown(
            md_content,
            extensions=["extra", "tables", "fenced_code", "sane_lists", "nl2br"],
        )
        full_html = _wrap_html(html_body, base_stem)
        if target_ext == "html":
            out_html = out_dir / f"{base_stem}.html"
            out_html.write_text(full_html, encoding="utf-8")
            return out_html

        work = out_dir / "_md_work"
        work.mkdir(parents=True, exist_ok=True)
        tmp_html = work / f"{base_stem}.html"
        tmp_html.write_text(full_html, encoding="utf-8")
        res = _libreoffice_convert(tmp_html, target_ext, out_dir)
        final = out_dir / f"{base_stem}.{target_ext}"
        if res != final:
            shutil.move(str(res), str(final))
        return final

    # Cualquier documento -> Markdown
    if target_ext == "md":
        if src_ext == "txt":
            out_md = out_dir / f"{base_stem}.md"
            out_md.write_text(input_path.read_text(encoding="utf-8", errors="replace"), encoding="utf-8")
            return out_md

        if src_ext == "html":
            html_content = input_path.read_text(encoding="utf-8", errors="replace")
        else:
            work = out_dir / "_to_md"
            work.mkdir(parents=True, exist_ok=True)
            html_file = _libreoffice_convert(input_path, "html", work)
            html_content = html_file.read_text(encoding="utf-8", errors="replace")

        h2t = html2text.HTML2Text()
        h2t.ignore_links = False
        h2t.body_width = 0
        out_md = out_dir / f"{base_stem}.md"
        out_md.write_text(h2t.handle(html_content).strip() + "\n", encoding="utf-8")
        return out_md

    # TXT -> HTML limpio
    if src_ext == "txt" and target_ext == "html":
        text = input_path.read_text(encoding="utf-8", errors="replace")
        body = f"<pre>{html.escape(text)}</pre>"
        out_html = out_dir / f"{base_stem}.html"
        out_html.write_text(_wrap_html(body, base_stem), encoding="utf-8")
        return out_html

    # Conversión directa con LibreOffice
    res = _libreoffice_convert(input_path, target_ext, out_dir)
    final = out_dir / f"{base_stem}.{target_ext}"
    if res != final:
        shutil.move(str(res), str(final))
    return final


def _read_delimited_rows(path: Path, delimiter: str) -> list[list[str]]:
    with path.open("r", encoding="utf-8-sig", errors="replace", newline="") as f:
        return list(csv.reader(f, delimiter=delimiter))


def _rows_to_html(rows: list[list[str]], title: str) -> str:
    if not rows:
        return _wrap_html("<p>(Vacío)</p>", title)
    header = "".join(f"<th>{html.escape(c)}</th>" for c in rows[0])
    body_rows = []
    for row in rows[1:]:
        tds = "".join(f"<td>{html.escape(c)}</td>" for c in row)
        body_rows.append(f"<tr>{tds}</tr>")
    table = f"<table><thead><tr>{header}</tr></thead><tbody>{''.join(body_rows)}</tbody></table>"
    return _wrap_html(table, title)


def _convert_spreadsheet_or_data(
    input_path: Path,
    src_ext: str,
    target_ext: str,
    out_dir: Path,
    base_stem: str,
) -> Path:
    # CSV / TSV
    if src_ext in ("csv", "tsv"):
        delim = "\t" if src_ext == "tsv" else ","
        rows = _read_delimited_rows(input_path, delim)

        if target_ext in ("csv", "tsv"):
            out_delim = "\t" if target_ext == "tsv" else ","
            out_path = out_dir / f"{base_stem}.{target_ext}"
            with out_path.open("w", encoding="utf-8", newline="") as f:
                csv.writer(f, delimiter=out_delim).writerows(rows)
            return out_path

        if target_ext in ("json", "yaml"):
            data: Any
            if len(rows) >= 2:
                headers = rows[0]
                data = [
                    {headers[i] if i < len(headers) else f"col_{i+1}": row[i] if i < len(row) else "" for i in range(max(len(headers), len(row)))}
                    for row in rows[1:]
                ]
            else:
                data = rows
            out_path = out_dir / f"{base_stem}.{target_ext}"
            if target_ext == "json":
                out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            else:
                out_path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False), encoding="utf-8")
            return out_path

        if target_ext == "txt":
            out_path = out_dir / f"{base_stem}.txt"
            out_path.write_text("\n".join("\t".join(r) for r in rows) + "\n", encoding="utf-8")
            return out_path

        if target_ext == "html":
            out_path = out_dir / f"{base_stem}.html"
            out_path.write_text(_rows_to_html(rows, base_stem), encoding="utf-8")
            return out_path

        # Para xlsx/xls/ods/pdf: si es TSV primero convertir a CSV
        source_for_lo = input_path
        if src_ext == "tsv":
            work = out_dir / "_tsv_tmp"
            work.mkdir(parents=True, exist_ok=True)
            source_for_lo = work / f"{base_stem}.csv"
            with source_for_lo.open("w", encoding="utf-8", newline="") as f:
                csv.writer(f).writerows(rows)
        res = _libreoffice_convert(source_for_lo, target_ext, out_dir)
        final = out_dir / f"{base_stem}.{target_ext}"
        if res != final:
            shutil.move(str(res), str(final))
        return final

    # XLSX / XLS / ODS
    if src_ext in ("xlsx", "xls", "ods"):
        if target_ext in ("tsv", "json"):
            work = out_dir / "_sheet_tmp"
            work.mkdir(parents=True, exist_ok=True)
            csv_file = _libreoffice_convert(input_path, "csv", work)
            return _convert_spreadsheet_or_data(csv_file, "csv", target_ext, out_dir, base_stem)

        res = _libreoffice_convert(input_path, target_ext, out_dir)
        final = out_dir / f"{base_stem}.{target_ext}"
        if res != final:
            shutil.move(str(res), str(final))
        return final

    # JSON / YAML
    if src_ext in ("json", "yaml"):
        raw_text = input_path.read_text(encoding="utf-8", errors="replace")
        try:
            parsed = json.loads(raw_text) if src_ext == "json" else yaml.safe_load(raw_text)
        except Exception as exc:
            raise ConversionError(f"El archivo .{src_ext} no tiene una sintaxis válida: {exc}") from exc

        if target_ext == "json":
            out = out_dir / f"{base_stem}.json"
            out.write_text(json.dumps(parsed, ensure_ascii=False, indent=2), encoding="utf-8")
            return out

        if target_ext == "yaml":
            out = out_dir / f"{base_stem}.yaml"
            out.write_text(yaml.safe_dump(parsed, allow_unicode=True, sort_keys=False), encoding="utf-8")
            return out

        if target_ext == "csv":
            out = out_dir / f"{base_stem}.csv"
            if isinstance(parsed, list) and parsed and all(isinstance(x, dict) for x in parsed):
                keys: list[str] = []
                for item in parsed:
                    for k in item.keys():
                        if k not in keys:
                            keys.append(k)
                with out.open("w", encoding="utf-8", newline="") as f:
                    writer = csv.DictWriter(f, fieldnames=keys)
                    writer.writeheader()
                    for item in parsed:
                        writer.writerow({k: json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v for k, v in item.items()})
                return out
            if isinstance(parsed, dict):
                with out.open("w", encoding="utf-8", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow(["clave", "valor"])
                    for k, v in parsed.items():
                        writer.writerow([k, json.dumps(v, ensure_ascii=False) if isinstance(v, (dict, list)) else v])
                return out
            raise ConversionError("Este archivo JSON/YAML no tiene una estructura tabular convertible a CSV.")

        pretty = json.dumps(parsed, ensure_ascii=False, indent=2) if src_ext == "json" else yaml.safe_dump(parsed, allow_unicode=True, sort_keys=False)
        if target_ext == "txt":
            out = out_dir / f"{base_stem}.txt"
            out.write_text(pretty, encoding="utf-8")
            return out

        html_content = _wrap_html(f"<pre>{html.escape(pretty)}</pre>", base_stem)
        if target_ext == "html":
            out = out_dir / f"{base_stem}.html"
            out.write_text(html_content, encoding="utf-8")
            return out

        if target_ext == "pdf":
            work = out_dir / "_data_pdf"
            work.mkdir(parents=True, exist_ok=True)
            tmp_html = work / f"{base_stem}.html"
            tmp_html.write_text(html_content, encoding="utf-8")
            res = _libreoffice_convert(tmp_html, "pdf", out_dir)
            final = out_dir / f"{base_stem}.pdf"
            if res != final:
                shutil.move(str(res), str(final))
            return final

    # XML
    if src_ext == "xml":
        xml_text = input_path.read_text(encoding="utf-8", errors="replace")
        if target_ext == "txt":
            out = out_dir / f"{base_stem}.txt"
            out.write_text(xml_text, encoding="utf-8")
            return out
        html_content = _wrap_html(f"<pre>{html.escape(xml_text)}</pre>", base_stem)
        if target_ext == "html":
            out = out_dir / f"{base_stem}.html"
            out.write_text(html_content, encoding="utf-8")
            return out
        if target_ext == "pdf":
            work = out_dir / "_xml_pdf"
            work.mkdir(parents=True, exist_ok=True)
            tmp_html = work / f"{base_stem}.html"
            tmp_html.write_text(html_content, encoding="utf-8")
            res = _libreoffice_convert(tmp_html, "pdf", out_dir)
            final = out_dir / f"{base_stem}.pdf"
            if res != final:
                shutil.move(str(res), str(final))
            return final

    raise ConversionError(f"Conversión no soportada: {src_ext.upper()} -> {target_ext.upper()}")


def _flatten_alpha(img: Image.Image, bg_color: tuple[int, int, int] = (255, 255, 255)) -> Image.Image:
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, bg_color)
        bg.paste(rgba, mask=rgba.split()[-1])
        return bg
    if img.mode != "RGB":
        return img.convert("RGB")
    return img


def _convert_image(
    input_path: Path,
    src_ext: str,
    target_ext: str,
    out_dir: Path,
    base_stem: str,
    options: dict[str, Any],
) -> Path:
    # GIF animado -> Video
    if src_ext == "gif" and target_ext in VIDEO_OUTPUTS and target_ext != "gif":
        return _convert_video(input_path, target_ext, out_dir, base_stem, options)

    quality_preset = options.get("quality", "high")
    jpg_quality = {"high": 94, "medium": 82, "low": 65}.get(quality_preset, 90)

    # Si entrada es SVG, AVIF o JXL, rasterizamos primero a PNG con FFmpeg
    working_input = input_path
    if src_ext in ("svg", "avif", "jxl"):
        work = out_dir / "_img_decode"
        work.mkdir(parents=True, exist_ok=True)
        decoded_png = work / f"{base_stem}.png"
        _run_cmd(["ffmpeg", "-y", "-i", str(input_path), "-frames:v", "1", str(decoded_png)])
        working_input = decoded_png

    # Si salida es AVIF o JXL, preparamos PNG normalizado y codificamos con FFmpeg
    if target_ext in ("avif", "jxl"):
        work = out_dir / "_img_encode"
        work.mkdir(parents=True, exist_ok=True)
        norm_png = work / f"{base_stem}.png"
        with Image.open(working_input) as im:
            im = ImageOps.exif_transpose(im)
            if im.mode not in ("RGB", "RGBA"):
                im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
            im.save(norm_png, format="PNG")

        out_path = out_dir / f"{base_stem}.{target_ext}"
        if target_ext == "avif":
            crf = {"high": "24", "medium": "32", "low": "42"}.get(quality_preset, "28")
            _run_cmd([
                "ffmpeg", "-y", "-i", str(norm_png),
                "-c:v", "libaom-av1", "-still-picture", "1", "-crf", crf,
                "-cpu-used", "6", "-pix_fmt", "yuv420p",
                str(out_path),
            ])
        else:  # jxl
            dist = {"high": "1.0", "medium": "2.5", "low": "5.0"}.get(quality_preset, "1.5")
            _run_cmd([
                "ffmpeg", "-y", "-i", str(norm_png),
                "-c:v", "libjxl", "-distance", dist,
                str(out_path),
            ])
        return out_path

    # Conversión directa con Pillow
    out_path = out_dir / f"{base_stem}.{target_ext}"
    pil_format_map = {
        "png": "PNG",
        "jpg": "JPEG",
        "webp": "WEBP",
        "gif": "GIF",
        "bmp": "BMP",
        "tiff": "TIFF",
        "ico": "ICO",
        "pdf": "PDF",
        "jp2": "JPEG2000",
        "tga": "TGA",
        "ppm": "PPM",
        "eps": "EPS",
        "pcx": "PCX",
    }
    pil_fmt = pil_format_map.get(target_ext)
    if not pil_fmt:
        raise ConversionError(f"Formato de imagen destino no soportado: {target_ext.upper()}")

    with Image.open(working_input) as im:
        im = ImageOps.exif_transpose(im)

        if target_ext in ("jpg", "bmp", "pdf", "ppm", "eps"):
            out_im = _flatten_alpha(im)
            save_kwargs: dict[str, Any] = {}
            if target_ext == "jpg":
                save_kwargs = {"quality": jpg_quality, "optimize": True}
            elif target_ext == "pdf":
                save_kwargs = {"resolution": 150.0}
            out_im.save(out_path, format=pil_fmt, **save_kwargs)

        elif target_ext == "ico":
            out_im = im.convert("RGBA")
            max_side = max(out_im.size)
            if max_side > 256:
                out_im.thumbnail((256, 256), Image.Resampling.LANCZOS)
            sizes = [(s, s) for s in (16, 32, 48, 64, 128, 256) if s <= max(out_im.size)]
            if not sizes:
                sizes = [out_im.size]
            out_im.save(out_path, format="ICO", sizes=sizes)

        elif target_ext == "pcx":
            out_im = _flatten_alpha(im).convert("P", palette=Image.Palette.ADAPTIVE)
            out_im.save(out_path, format="PCX")

        elif target_ext == "jp2":
            out_im = _flatten_alpha(im)
            out_im.save(out_path, format="JPEG2000")

        elif target_ext == "webp":
            out_im = im.convert("RGBA") if "A" in im.getbands() else im.convert("RGB")
            out_im.save(out_path, format="WEBP", quality=jpg_quality, method=4)

        elif target_ext == "gif":
            out_im = im.convert("RGBA") if "A" in im.getbands() else im.convert("RGB")
            out_im.save(out_path, format="GIF")

        else:
            # PNG, TIFF, TGA
            if im.mode not in ("RGB", "RGBA", "L"):
                out_im = im.convert("RGBA" if "A" in im.getbands() else "RGB")
            else:
                out_im = im
            out_im.save(out_path, format=pil_fmt)

    return out_path


def _convert_video(
    input_path: Path,
    target_ext: str,
    out_dir: Path,
    base_stem: str,
    options: dict[str, Any],
) -> Path:
    # Extraer audio de video
    if target_ext in AUDIO_OUTPUTS:
        return _convert_audio(input_path, target_ext, out_dir, base_stem, options)

    quality_preset = options.get("quality", "high")
    crf_h264 = {"high": "20", "medium": "24", "low": "29"}.get(quality_preset, "23")
    crf_vp9 = {"high": "28", "medium": "33", "low": "38"}.get(quality_preset, "32")
    even_scale = "scale=trunc(iw/2)*2:trunc(ih/2)*2"
    out_path = out_dir / f"{base_stem}.{target_ext}"

    if target_ext == "gif":
        fps = {"high": "15", "medium": "12", "low": "8"}.get(quality_preset, "12")
        width = {"high": "640", "medium": "480", "low": "320"}.get(quality_preset, "480")
        vf = (
            f"fps={fps},scale='min({width},iw)':-1:flags=lanczos,"
            "split[s0][s1];[s0]palettegen=stats_mode=diff[p];[s1][p]paletteuse=dither=bayer"
        )
        _run_cmd(["ffmpeg", "-y", "-i", str(input_path), "-vf", vf, "-loop", "0", str(out_path)], timeout=300)
        return out_path

    cmd = ["ffmpeg", "-y", "-i", str(input_path)]

    if target_ext in ("mp4", "m4v", "mov"):
        cmd += [
            "-vf", even_scale,
            "-c:v", "libx264", "-preset", "fast", "-crf", crf_h264, "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart",
        ]
    elif target_ext == "mkv":
        cmd += [
            "-vf", even_scale,
            "-c:v", "libx264", "-preset", "fast", "-crf", crf_h264, "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
        ]
    elif target_ext == "webm":
        cmd += [
            "-vf", even_scale,
            "-c:v", "libvpx-vp9", "-crf", crf_vp9, "-b:v", "0", "-deadline", "realtime", "-cpu-used", "5",
            "-c:a", "libopus", "-b:a", "128k",
        ]
    elif target_ext == "avi":
        qscale = {"high": "3", "medium": "5", "low": "8"}.get(quality_preset, "4")
        cmd += [
            "-vf", even_scale,
            "-c:v", "mpeg4", "-q:v", qscale,
            "-c:a", "libmp3lame", "-b:a", "192k",
        ]
    elif target_ext == "flv":
        cmd += [
            "-vf", even_scale,
            "-c:v", "libx264", "-preset", "fast", "-crf", crf_h264, "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "44100", "-b:a", "128k",
        ]
    elif target_ext == "wmv":
        qscale = {"high": "3", "medium": "5", "low": "8"}.get(quality_preset, "4")
        cmd += [
            "-vf", even_scale,
            "-c:v", "wmv2", "-q:v", qscale,
            "-c:a", "wmav2", "-b:a", "160k",
        ]
    elif target_ext == "mpeg":
        qscale = {"high": "3", "medium": "5", "low": "8"}.get(quality_preset, "4")
        cmd += [
            "-vf", even_scale,
            "-c:v", "mpeg2video", "-q:v", qscale,
            "-c:a", "mp2", "-b:a", "192k",
        ]
    elif target_ext == "ogv":
        qscale = {"high": "7", "medium": "5", "low": "3"}.get(quality_preset, "6")
        cmd += [
            "-vf", even_scale,
            "-c:v", "libtheora", "-q:v", qscale,
            "-c:a", "libvorbis", "-q:a", "5",
        ]
    elif target_ext == "3gp":
        cmd += [
            "-vf", "scale=352:288:force_original_aspect_ratio=decrease,pad=ceil(iw/2)*2:ceil(ih/2)*2",
            "-c:v", "libx264", "-preset", "fast", "-crf", "26", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ac", "1", "-ar", "16000", "-b:a", "64k",
        ]
    elif target_ext == "ts":
        cmd += [
            "-vf", even_scale,
            "-c:v", "libx264", "-preset", "fast", "-crf", crf_h264, "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k",
            "-f", "mpegts",
        ]
    else:
        raise ConversionError(f"Formato de video destino no soportado: {target_ext.upper()}")

    cmd.append(str(out_path))
    _run_cmd(cmd, timeout=600)
    return out_path


def _convert_audio(
    input_path: Path,
    target_ext: str,
    out_dir: Path,
    base_stem: str,
    options: dict[str, Any],
) -> Path:
    quality_preset = options.get("quality", "high")
    bitrate = {"high": "256k", "medium": "160k", "low": "96k"}.get(quality_preset, "192k")
    out_path = out_dir / f"{base_stem}.{target_ext}"

    cmd = ["ffmpeg", "-y", "-i", str(input_path), "-vn"]

    codec_args: dict[str, list[str]] = {
        "mp3": ["-c:a", "libmp3lame", "-b:a", bitrate],
        "wav": ["-c:a", "pcm_s16le"],
        "ogg": ["-c:a", "libvorbis", "-b:a", bitrate],
        "flac": ["-c:a", "flac"],
        "aac": ["-c:a", "aac", "-b:a", bitrate],
        "m4a": ["-c:a", "aac", "-b:a", bitrate],
        "opus": ["-c:a", "libopus", "-b:a", bitrate],
        "wma": ["-c:a", "wmav2", "-b:a", bitrate],
        "aiff": ["-c:a", "pcm_s16be"],
        "ac3": ["-c:a", "ac3", "-b:a", bitrate],
    }
    args = codec_args.get(target_ext)
    if not args:
        raise ConversionError(f"Formato de audio destino no soportado: {target_ext.upper()}")

    cmd.extend(args)
    cmd.append(str(out_path))
    _run_cmd(cmd, timeout=300)
    return out_path


# ---------------------------------------------------------------------------
# Punto de entrada unificado
# ---------------------------------------------------------------------------

def convert_file(
    input_path: Path,
    original_filename: str,
    target_ext: str,
    out_dir: Path,
    options: dict[str, Any] | None = None,
) -> Path:
    """Convierte input_path al formato target_ext y devuelve la ruta del archivo resultante."""
    opts = options or {}
    src_raw = detect_file_format(input_path, original_filename)
    if not src_raw:
        raise ConversionError("No se pudo identificar el formato del archivo subido.")

    src_ext = canonical_ext(src_raw)
    tgt_ext = canonical_ext(target_ext)

    valid_targets = {t["ext"] for t in get_targets_for_format(src_raw)}
    if tgt_ext not in valid_targets:
        raise ConversionError(
            f"La conversión de .{src_raw.upper()} a .{tgt_ext.upper()} no está soportada."
        )

    base_stem = Path(original_filename).stem or input_path.stem or "archivo"
    # Limpiar caracteres problemáticos en el nombre resultante
    safe_stem = "".join(c if c.isalnum() or c in " -_." else "_" for c in base_stem).strip(" .") or "archivo"

    out_dir.mkdir(parents=True, exist_ok=True)

    # Enrutar según categoría origen
    if src_ext == "pdf" or src_ext in DOC_WORD_INPUTS or src_ext in ("txt", "html", "md") or src_ext in PRESENTATION_INPUTS:
        return _convert_document(input_path, src_ext, tgt_ext, out_dir, safe_stem, opts)

    if src_ext in ("xlsx", "xls", "ods", "csv", "tsv", "json", "yaml", "xml"):
        return _convert_spreadsheet_or_data(input_path, src_ext, tgt_ext, out_dir, safe_stem)

    if src_raw in IMAGE_INPUTS or src_ext in IMAGE_INPUTS:
        return _convert_image(input_path, src_ext, tgt_ext, out_dir, safe_stem, opts)

    if src_raw in VIDEO_INPUTS or src_ext in VIDEO_INPUTS:
        return _convert_video(input_path, tgt_ext, out_dir, safe_stem, opts)

    if src_raw in AUDIO_INPUTS or src_ext in AUDIO_INPUTS:
        return _convert_audio(input_path, tgt_ext, out_dir, safe_stem, opts)

    raise ConversionError(f"Formato origen no soportado: .{src_raw.upper()}")
