"""Lettura dei risultati, spostamento dei doppioni e caricamento immagini.

Tutto quello che il Reviewer fa su file e immagini, senza tkinter di mezzo:
si può usare (e provare) senza aprire una finestra.
"""

import errno
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import time

from PIL import Image, ImageFile, ImageOps

from converter_core import (
    _apply_transparent_color,
    _flatten_transparency,
    _reduce_to_8_bit,
)

ImageFile.LOAD_TRUNCATED_IMAGES = True

def _desktop():
    """Il Desktop vero: su Windows OneDrive può averlo spostato fuori da ~/Desktop."""
    if sys.platform == "win32":
        import winreg

        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders",
            ) as chiave:
                percorso = os.path.expandvars(winreg.QueryValueEx(chiave, "Desktop")[0])
            if os.path.isdir(percorso):
                return percorso
        except (OSError, TypeError):
            pass
    return os.path.join(os.path.expanduser("~"), "Desktop")

INPUT_FILE = "Risultati_somiglianza.txt"
CHECK_FOLDER = os.path.join(_desktop(), "Immagini Duplicate")

LAST_RESULTS_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "ultimo_risultato.txt"
)

# --------------------------------------------------------------------
# RISULTATI

def remember_results(output_file):
    """Annota il percorso dell'ultimo elenco prodotto dal Finder."""
    try:
        with open(LAST_RESULTS_FILE, "w", encoding="utf-8") as f:
            f.write(os.path.abspath(output_file))
    except OSError:
        pass

def find_results():
    """Elenco da aprire: l'ultimo del Finder, poi quello predefinito, o None."""
    try:
        with open(LAST_RESULTS_FILE, encoding="utf-8") as f:
            ultimo = f.read().strip()
    except (OSError, ValueError):
        ultimo = ""
    for percorso in (ultimo, INPUT_FILE):
        if percorso and os.path.isfile(percorso):
            return percorso
    return None

def load_results(input_file=INPUT_FILE):
    """Legge le coppie prodotte da Finder: 'percorso a | percorso b | score'.

    Solleva OSError o UnicodeDecodeError se il file non si può leggere, o se
    non è un testo UTF-8: l'utente può averne scelto uno qualsiasi.
    """
    results = []
    if not os.path.exists(input_file):
        return results
    with open(input_file, "r", encoding="utf-8-sig", errors="surrogatepass") as f:
        for line in f:
            parts = line.strip().split(" | ")
            if len(parts) != 3:
                continue
            a, b, score = parts
            try:
                score = float(score)
            except ValueError:
                continue
            results.append({"a": a, "b": b, "score": score, "state": "pending"})
    return results

# --------------------------------------------------------------------
# STATO DELLA REVISIONE

# Le decisioni prese finiscono in un file affiancato ai risultati, non nei risultati stessi
# quelli restano il dato prodotto dal Finder, e si può sempre ricominciare da capo.
# La chiave è la coppia di percorsi, non la posizione nell'elenco, così rilanciando il Finder con un'altra soglia le coppie che ricompaiono si riprendono la decisione già presa.

STATE_SUFFIX = ".stato.json"

def state_path(input_file=INPUT_FILE):
    return os.path.splitext(input_file)[0] + STATE_SUFFIX

def chiave_coppia(a, b):
    """Identità di una coppia, la stessa per C:/foto/a.jpg e C:\\foto\\a.jpg."""
    return tuple(os.path.normcase(os.path.normpath(p)) for p in (a, b))

def _leggi_stato(input_file, campo):
    """Le voci di un campo del file di stato, [] se manca o è rovinato."""
    try:
        with open(state_path(input_file), encoding="utf-8", errors="surrogatepass") as f:
            dati = json.load(f)
    except (OSError, ValueError):
        return []
    voci = dati.get(campo) if isinstance(dati, dict) else None
    return [v for v in voci if isinstance(v, dict)] if isinstance(voci, list) else []

def load_state(input_file=INPUT_FILE):
    """Ritorna {chiave_coppia: stato} di una revisione precedente, {} se non c'è."""
    return {
        chiave_coppia(voce["a"], voce["b"]): voce["state"]
        for voce in _leggi_stato(input_file, "pairs")
        if voce.get("state") in ("done", "skipped") and voce.get("a") and voce.get("b")
    }

def save_state(pairs, input_file=INPUT_FILE, undo=None, missing=frozenset()):
    """Salva le coppie già decise e la pila degli annullamenti.

    Scrive su file temporaneo e poi rinomina, così un'interruzione non lascia
    uno stato mezzo scritto. Se non resta nulla da decidere il file viene
    rimosso: a revisione finita non ha più motivo di esistere. Le coppie con
    un file in missing (già spostato) non contano fra quelle da decidere.
    """
    percorso = state_path(input_file)
    decise = [
        {"a": p["a"], "b": p["b"], "state": p["state"]}
        for p in pairs
        if p["state"] != "pending"
    ]
    restano = any(
        p["state"] == "pending" and p["a"] not in missing and p["b"] not in missing
        for p in pairs
    )
    if not decise or not restano:
        clear_state(input_file)
        return
    tmp = percorso + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8", errors="surrogatepass") as f:
            json.dump(
                {"version": 3, "pairs": decise, "undo": undo or []},
                f,
                ensure_ascii=False,
            )
        os.replace(tmp, percorso)
    except OSError:
        pass

def load_undo(input_file=INPUT_FILE):
    """Pila degli annullamenti salvata, così Z funziona anche dopo una riapertura."""
    azioni = []
    for voce in _leggi_stato(input_file, "undo"):
        try:
            azioni.append(
                {
                    "a": voce.get("a"),
                    "b": voce.get("b"),
                    "index": int(voce.get("index", -1)),
                    "stato_precedente": voce["stato_precedente"],
                    "spostamenti": [tuple(s) for s in voce.get("spostamenti", [])],
                }
            )
        except (KeyError, TypeError, ValueError):
            continue
    return azioni

def clear_state(input_file=INPUT_FILE):
    try:
        os.remove(state_path(input_file))
    except OSError:
        pass

def apply_state(pairs, stato):
    """Applica gli stati salvati alle coppie. Ritorna quante ne ha ritrovate.

    Una coppia spostata che ha di nuovo entrambi i file al loro posto torna da
    decidere: qualcuno li ha riportati indietro a mano.
    """
    trovate = 0
    for p in pairs:
        salvato = stato.get(chiave_coppia(p["a"], p["b"]))
        if salvato == "done" and os.path.exists(p["a"]) and os.path.exists(p["b"]):
            continue
        if salvato:
            p["state"] = salvato
            trovate += 1
    return trovate

# --------------------------------------------------------------------
# SPOSTAMENTO

def _sposta_file(origine, dest, tentativi=5, attesa=0.1):
    """Sposta un file tutto o niente: se fallisce, l'originale resta al suo posto.

    shutil.move, con l'originale aperto da un altro programma, su Windows ne
    lascia una copia a destinazione e poi solleva l'errore. Qui si rinomina, e
    si copia solo verso un altro disco, togliendo la copia se non si conclude.

    Riprova per qualche istante: spesso il file è occupato solo dall'anteprima
    che si sta caricando. Solleva OSError se non ci riesce.
    """
    for n in range(tentativi):
        try:
            _rinomina_o_copia(origine, dest)
            return
        except PermissionError:
            if n == tentativi - 1:
                raise
            time.sleep(attesa)

def _rinomina_o_copia(origine, dest):
    try:
        os.rename(origine, dest)
        return
    except OSError as e:
        if e.errno != errno.EXDEV and getattr(e, "winerror", None) != 17:
            raise
    try:
        shutil.copy2(origine, dest)
        _elimina(origine)
    except OSError:
        if os.path.exists(origine) and os.path.exists(dest):
            _elimina(dest)
        raise

def _elimina(path):
    """os.remove che su Windows accetta anche i file di sola lettura."""
    try:
        os.remove(path)
    except PermissionError:
        modo = os.stat(path).st_mode
        if modo & stat.S_IWRITE:
            raise
        os.chmod(path, modo | stat.S_IWRITE)
        try:
            os.remove(path)
        except OSError:
            os.chmod(path, modo)
            raise

def move_to_check_folder(path, folder=CHECK_FOLDER):
    """Sposta il file evitando di sovrascrivere omonimi. Ritorna la destinazione.

    Ritorna None se il file non c'è più, capita quando la stessa immagine compare in più coppie ed è già stata spostata.
    Solleva OSError se il file c'è ma non si può spostare, e in quel caso resta dov'era.

    La cartella viene creata qui e non all'import, aprire il modulo senza spostare nulla non deve lasciare cartelle sul Desktop.
    """
    if not os.path.exists(path):
        return None
    os.makedirs(folder, exist_ok=True)
    base = os.path.basename(path)
    dest = os.path.join(folder, base)
    if os.path.exists(dest):
        name, ext = os.path.splitext(base)
        n = 1
        while os.path.exists(os.path.join(folder, f"{name}_{n}{ext}")):
            n += 1
        dest = os.path.join(folder, f"{name}_{n}{ext}")
    _sposta_file(path, dest)
    return dest

def restore_from_check_folder(dest, original):
    """Riporta indietro un file spostato. Ritorna True se ci è riuscito.

    Non sovrascrive: se al posto di partenza è nel frattempo comparso un file
    con lo stesso nome, l'annullamento fallisce invece di distruggerlo.
    Solleva OSError se il file è bloccato: in quel caso si può riprovare.
    """
    if not dest or not os.path.exists(dest):
        return False
    if os.path.exists(original):
        return False
    cartella = os.path.dirname(original)
    if cartella:
        os.makedirs(cartella, exist_ok=True)
    _sposta_file(dest, original)
    return True

# --------------------------------------------------------------------
# IMMAGINI

def raddrizza(img):
    """Applica l'orientamento EXIF. Con metadati rovinati lascia l'immagine com'è."""
    try:
        return ImageOps.exif_transpose(img)
    except Exception:
        return img

def in_rgb(img):
    """Immagine RGB a 8 bit come la mostrerebbe un visualizzatore.

    convert("RGB") da solo butta via la trasparenza e satura i 16 bit: disegni
    diversi su fondo trasparente diventerebbero lo stesso rettangolo nero.
    Lo sfondo è bianco, o nero se sul bianco il disegno non si vedrebbe.
    """
    img = _reduce_to_8_bit(_apply_transparent_color(img))
    if img.mode == "PA" or (img.mode == "P" and "transparency" in img.info):
        img = img.convert("RGBA")
    if img.mode not in ("RGBA", "LA"):
        return img.convert("RGB")
    minimo, massimo = img.getchannel("A").getextrema()
    if minimo == 255 or massimo == 0:  # tutta opaca, o tutta trasparente
        return img.convert("RGB")
    rgb = _flatten_transparency(img)
    if all(alto - basso < 16 for basso, alto in rgb.getextrema()):
        rgb = _flatten_transparency(img, (0, 0, 0))
    return rgb

def _di_traverso(img):
    """Vero se l'orientamento EXIF scambia larghezza e altezza."""
    try:
        return img.getexif().get(0x0112) in (5, 6, 7, 8)
    except Exception:
        return False

def load_image_fast(path, target):
    """Ritorna un'immagine PIL ridimensionata (NON un PhotoImage).

    Il draft di JPEG evita di decodificare a piena risoluzione quello che poi verrebbe comunque rimpicciolito.
    Il file viene letto tutto subito: decodificandolo da disco resterebbe aperto, e su Windows non si potrebbe spostare finché l'anteprima non è pronta.
    """
    try:
        with open(path, "rb") as f:
            dati = io.BytesIO(f.read())
        with Image.open(dati) as src:
            tw, th = reversed(target) if _di_traverso(src) else target
            ow, oh = src.size
            scale = max(ow / tw, oh / th)
            if scale >= 8:
                src.draft("RGB", (ow // 8, oh // 8))
            elif scale >= 4:
                src.draft("RGB", (ow // 4, oh // 4))
            elif scale >= 2:
                src.draft("RGB", (ow // 2, oh // 2))
            img = in_rgb(raddrizza(src))
        img.thumbnail(target, Image.BILINEAR)
        return img
    except Exception:
        return None

def open_in_system_viewer(path):
    """Apre il file con il visualizzatore predefinito del sistema."""
    try:
        if sys.platform == "win32":
            os.startfile(path)
        elif sys.platform == "darwin":
            subprocess.call(["open", path])
        else:
            subprocess.call(["xdg-open", path])
    except Exception:
        pass
