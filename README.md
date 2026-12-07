# Convertidor Universal de Archivos

Aplicación web sencilla en Python (Flask) para convertir archivos de forma **100% local**. Al subir un archivo, detecta automáticamente su formato y muestra **todas las opciones de conversión compatibles**.

## Formatos soportados

- **Documentos**: `PDF`, `DOCX`, `DOC`, `ODT`, `RTF`, `TXT`, `HTML`, `MD` (incluye PDF ↔ Word y exportación de páginas a imágenes PNG/JPG/WEBP/TIFF/SVG)
- **Hojas de cálculo y datos**: `XLSX`, `XLS`, `ODS`, `CSV`, `TSV`, `JSON`, `YAML`, `XML`
- **Presentaciones**: `PPTX`, `PPT`, `ODP` (a PDF, HTML o imágenes por diapositiva)
- **Imágenes**: `PNG`, `JPG`, `WEBP`, `GIF`, `BMP`, `TIFF`, `ICO`, `AVIF`, `JXL`, `JP2`, `TGA`, `PPM`, `EPS`, `PCX`, `SVG`, `PSD`, `QOI` y exportación a `PDF`
- **Video**: `MP4`, `MKV`, `WEBM`, `MOV`, `AVI`, `FLV`, `WMV`, `M4V`, `MPEG`, `OGV`, `3GP`, `TS`, `VOB`, conversión a `GIF` animado y extracción de audio (`MP3`, `WAV`, `OGG`, `FLAC`, `AAC`, `M4A`, `OPUS`)
- **Audio**: `MP3`, `WAV`, `OGG`, `FLAC`, `AAC`, `M4A`, `OPUS`, `WMA`, `AIFF`, `AC3`, `AMR`

## Cómo ejecutarla

```bash
cd /home/jperaltar/Desktop/soc/convertidor
.venv/bin/python app.py
```

Luego abre en tu navegador:

```
http://127.0.0.1:5050
```

Para usar otro puerto:

```bash
PORT=8080 .venv/bin/python app.py
```
