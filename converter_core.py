"""Conversione delle immagini in JPG: nessuna dipendenza da tkinter."""

import io
import os

from PIL import Image, ImageCms, ImageOps

# --------------------------------------------------------------------
# FORMATI SORGENTE ACCETTATI

FORMATS = [
    ("PNG", (".png",)),
    ("JPEG", (".jpeg",)),
    ("JPE", (".jpe",)),
    ("BMP", (".bmp",)),
    ("TIFF", (".tiff", ".tif")),
    ("WEBP", (".webp",)),
]

# --------------------------------------------------------------------
# LOGICA


def _unique_dest(destinazione, file_name):
    """Percorso di destinazione che non sovrascrive file esistenti."""
    dest = os.path.join(destinazione, f"{file_name}.jpg")
    n = 1
    while os.path.exists(dest):
        dest = os.path.join(destinazione, f"{file_name}_{n}.jpg")
        n += 1
    return dest


# Tag descrittivi da portare nel JPG.
# Gli altri tag di un TIFF descrivono come sono disposti i suoi pixel e nel JPG sarebbero sbagliati.
_TIFF_TAGS = (270, 271, 272, 305, 306, 315, 33432, 40091, 40092, 40093, 40094, 40095)
_EXIF_IFDS = (0x8769, 0x8825)       # dati di scatto, GPS
_MAX_SEGMENTO = 65000               # un segmento JPEG non supera i 64 KB


def _tiff_exif(src):
    """EXIF di un TIFF, che Pillow non espone in info. None se assente o rovinato."""
    try:
        origine = src.getexif()
        exif = Image.Exif()
        for tag in _TIFF_TAGS:
            if tag in origine:
                exif[tag] = origine[tag]
        for tag in _EXIF_IFDS:
            ifd = origine.get_ifd(tag)
            if ifd:
                exif[tag] = dict(ifd)
        dati = exif.tobytes() if len(exif) else None
    except Exception:
        return None
    return dati


def _apply_transparent_color(image):
    """Trasforma in canale alfa il colore trasparente dei PNG che non ne hanno uno."""
    trasparente = image.info.get("transparency")
    if image.mode in ("1", "L", "RGB") and isinstance(trasparente, (int, tuple)):
        return image.convert("LA" if image.mode == "L" else "RGBA")
    return image


def _reduce_to_8_bit(image):
    """Riscala le immagini in grigio a 16 bit, che Pillow convertirebbe in bianco."""
    if image.mode.startswith("I;16") or (
        image.mode == "I" and image.getextrema()[1] > 255
    ):
        return image.convert("I").point(lambda v: v * (1 / 257)).convert("L")
    return image


def _normalize_colors(image, icc):
    """Porta l'immagine a 8 bit e a un profilo valido per un JPG in RGB.

    Ritorna (immagine, profilo da incorporare o None). Un profilo CMYK o in
    scala di grigi non vale più dopo la conversione in RGB: lo si applica ai
    pixel, passando a sRGB, invece di ricopiarlo nel file.
    """

    image = _reduce_to_8_bit(image)

    if not icc:
        return image, None
    spazio = icc[16:20]
    if spazio == b"RGB " and image.mode != "CMYK":
        return image, icc

    alpha = image.getchannel("A") if image.mode == "LA" else None
    base = image.getchannel("L") if alpha else image
    if (spazio, base.mode) in ((b"CMYK", "CMYK"), (b"GRAY", "L")):
        try:
            convertita = ImageCms.profileToProfile(
                base,
                ImageCms.ImageCmsProfile(io.BytesIO(icc)),
                ImageCms.createProfile("sRGB"),
                outputMode="RGB",
            )
        except (ImageCms.PyCMSError, OSError):
            return image, None
        if alpha:
            convertita.putalpha(alpha)
        return convertita, None
    return image, None


def _flatten_transparency(image, sfondo=(255, 255, 255)):
    """Compone le aree trasparenti su sfondo bianco (invece che nero)."""
    if image.mode == "P":
        image = image.convert("RGBA")
    if image.mode in ("RGBA", "LA"):
        background = Image.new("RGB", image.size, sfondo)
        background.paste(image, mask=image.getchannel("A"))
        return background
    if image.mode != "RGB":
        return image.convert("RGB")
    return image


def _drop_long_comment(image):
    """Toglie il commento che Pillow ricopierebbe da sé, se non sta in un segmento JPEG."""
    commento = image.info.get("comment") or b""
    if isinstance(commento, str):
        commento = commento.encode("utf-8", "replace")
    if len(commento) > _MAX_SEGMENTO:
        del image.info["comment"]


def _convert_to_jpg(
    destinazione, paths, quality, log=None, progress=None, fine=None, stop=None
):
    """Converte i file. stop (threading.Event) interrompe fra un file e l'altro."""
    ok, failed = 0, 0
    total = len(paths)
    for i, file_path in enumerate(paths, start=1):
        if stop is not None and stop.is_set():
            break
        try:
            with Image.open(file_path) as src:
                tiff_exif = _tiff_exif(src) if src.format == "TIFF" else None
                image = ImageOps.exif_transpose(src)
                exif = image.info.get("exif") or tiff_exif
                icc = src.info.get("icc_profile")

            image = _apply_transparent_color(image)
            image, icc = _normalize_colors(image, icc)
            image = _flatten_transparency(image)
            _drop_long_comment(image)

            file_name = os.path.splitext(os.path.basename(file_path))[0]
            jpg_file_path = _unique_dest(destinazione, file_name)

            save_kwargs = {"format": "JPEG", "quality": quality}
            if quality >= 95:
                save_kwargs["subsampling"] = 0
            if exif and len(exif) <= _MAX_SEGMENTO:
                save_kwargs["exif"] = exif
            if icc:
                save_kwargs["icc_profile"] = icc

            image.save(jpg_file_path, **save_kwargs)
            ok += 1
            if log:
                out_name = os.path.basename(jpg_file_path)
                suffix = f" → {out_name}" if out_name != f"{file_name}.jpg" else ""
                log(f"✅ {os.path.basename(file_path)}{suffix}")
        except Exception as e:
            failed += 1
            if log:
                log(f"❎ {os.path.basename(file_path)}: {e}")
        if progress:
            progress(i, total)
    if log:
        log(f"-- {ok} convertiti, {failed} falliti --")
    if fine:
        fine()
