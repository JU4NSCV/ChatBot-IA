"""Extrae el texto de un borrador .txt, .md, .docx o .pdf, en memoria y sin guardarlo."""

from __future__ import annotations

import io
import zipfile
from xml.etree import ElementTree

MAX_BYTES = 5 * 1024 * 1024
MAX_XML_BYTES = 20 * 1024 * 1024
MAX_PDF_PAGES = 30
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


class DocumentError(ValueError):
    """El archivo no se puede leer. El mensaje se muestra al usuario."""


def extract_text(name: str, data: bytes) -> str:
    if len(data) > MAX_BYTES:
        raise DocumentError("El archivo supera los 5 MB.")
    readers = {"txt": _text, "md": _text, "docx": _docx, "pdf": _pdf}
    reader = readers.get(name.lower().rsplit(".", 1)[-1])
    if reader is None:
        raise DocumentError("Formato no admitido. Usa .txt, .docx o .pdf, o pega el texto.")
    try:
        text = reader(data).strip()
    except DocumentError:
        raise
    except Exception as exc:  # archivos dañados: cada biblioteca lanza errores distintos
        raise DocumentError("No se pudo leer el archivo. Prueba a pegar el texto.") from exc
    if not text:
        raise DocumentError("El archivo no tiene texto (puede ser un escaneo). Pega el texto a mano.")
    return text


def _text(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def _docx(data: bytes) -> str:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if archive.getinfo("word/document.xml").file_size > MAX_XML_BYTES:
            raise DocumentError("El documento es demasiado grande. Pega solo la nota.")
        xml = archive.read("word/document.xml")
    if b"<!DOCTYPE" in xml:  # un .docx legítimo no lo trae: evita la expansión de entidades
        raise DocumentError("No se pudo leer el archivo. Prueba a pegar el texto.")
    paragraphs = ElementTree.fromstring(xml).iter(f"{W}p")
    return "\n\n".join("".join(t.text or "" for t in p.iter(f"{W}t")) for p in paragraphs)


def _pdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    if len(reader.pages) > MAX_PDF_PAGES:
        raise DocumentError(f"El PDF tiene más de {MAX_PDF_PAGES} páginas. Pega solo la nota.")
    return "\n\n".join(page.extract_text() or "" for page in reader.pages)
