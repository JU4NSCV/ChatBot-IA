"""División del borrador en párrafos, con los límites del Revisor."""

from __future__ import annotations

import re
import unicodedata

MAX_PARAGRAPHS = 15
MAX_WORDS = 2500


class DraftError(ValueError):
    """El borrador no se puede revisar. El mensaje se muestra al usuario."""


def split_draft(text: str) -> list[str]:
    # NFC: una letra con tilde = un carácter, para que los tramos resaltados coincidan.
    text = unicodedata.normalize("NFC", text).replace("\r\n", "\n")
    paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", text)]
    paragraphs = [p for p in paragraphs if p]
    if len(paragraphs) == 1 and "\n" in text.strip():  # pegado sin líneas en blanco
        paragraphs = [" ".join(p.split()) for p in text.split("\n") if p.strip()]
    if not paragraphs:
        raise DraftError("El borrador está vacío. Pega el texto de tu nota para revisarlo.")
    words = sum(len(p.split()) for p in paragraphs)
    if len(paragraphs) > MAX_PARAGRAPHS or words > MAX_WORDS:
        raise DraftError(
            f"El borrador tiene {len(paragraphs)} párrafos y {words} palabras. El máximo es "
            f"{MAX_PARAGRAPHS} párrafos y {MAX_WORDS} palabras: divídelo y revísalo por partes."
        )
    return paragraphs
