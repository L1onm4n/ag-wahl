"""Aufbereitung hochgeladener AG-Fotos.

Fotos werden neu gespeichert: verkleinert und ohne Aufnahmedaten (EXIF, etwa
GPS-Standort, Kameramodell oder Zeitpunkt).
"""

import io
from pathlib import PurePath

from django.core.files.base import ContentFile
from PIL import Image, ImageOps

MAX_EDGE = 1600  # längste Seite in Pixeln; genügt für die Karten auch auf scharfen Bildschirmen


def check_readable(file):
    """Liest das Bild vollständig, damit beschädigte Dateien vor dem Speichern auffallen."""
    file.seek(0)
    try:
        with Image.open(file) as image:
            image.load()
    finally:
        file.seek(0)


def prepare_photo(file, name):
    """Gibt das Foto verkleinert und ohne Metadaten als neue Datei zurück."""
    file.seek(0)
    with Image.open(file) as original:
        # Die Drehung steht in den Aufnahmedaten und muss vor dem Entfernen angewendet werden.
        image = ImageOps.exif_transpose(original)
        # Das Farbprofil verrät nichts Persönliches und erhält die Farben.
        profile = image.info.get("icc_profile") if image.mode in ("RGB", "RGBA") else None
        transparent = image.mode in ("RGBA", "LA", "PA") or "transparency" in image.info
        image = image.convert("RGBA" if transparent else "RGB")

    image.thumbnail((MAX_EDGE, MAX_EDGE), Image.Resampling.LANCZOS)
    image.info = {}  # sonst übernimmt Pillow vorhandene Metadaten in die neue Datei

    options = {"icc_profile": profile} if profile else {}
    if transparent:
        fmt, suffix = "PNG", ".png"
        options["optimize"] = True
    else:
        fmt, suffix = "JPEG", ".jpg"
        options.update(quality=85, optimize=True, progressive=True)

    buffer = io.BytesIO()
    image.save(buffer, fmt, **options)
    return ContentFile(buffer.getvalue(), name=PurePath(name).stem + suffix)
