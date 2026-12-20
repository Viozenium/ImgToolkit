"""Installa le dipendenze di ImgToolkit in un ambiente dedicato (cartella venv).

Lo avvia l'installer, con il Python trovato sul PC. Usa solo la libreria
standard, perché gira prima che ci sia qualunque pacchetto.

L'ambiente è separato dal Python di sistema: non tocca le librerie di altri
progetti, e disinstallando ImgToolkit sparisce insieme al resto.

    python installa_dipendenze.py CARTELLA_APP [--variante cu130|cpu] [--pausa]

Esce con 0 solo se tutte le librerie sono installate e si importano davvero.
"""

import argparse
import ast
import os
import re
import shutil
import subprocess
import sys
import traceback
import venv

# cu130 = CUDA 13.0: schede NVIDIA dalla GTX 16 / RTX 20 in poi, driver 580 o successivo.
# Essenziale per riconoscere il dispositivo cuda
INDICE_TORCH = "https://download.pytorch.org/whl/"

# Creato solo a installazione riuscita, l'installer considera valido l'ambiente se trova questo file, così un'installazione a metà non viene mai usata.
COMPLETO = ".completo"

# Spazio libero richiesto, in GB: pacchetti scaricati più quelli estratti.
SPAZIO_GB = {"cpu": 2, "cu130": 7}

VERIFICA = """
import tkinter, numpy, PIL, safetensors, faiss, torch, open_clip
cuda = torch.cuda.is_available()
if cuda:
    # Un calcolo vero: is_available() da solo non dice se la scheda è supportata.
    (torch.ones(8, 8, device="cuda") @ torch.ones(8, 8, device="cuda")).sum().item()
print("PyTorch", torch.__version__, "- dispositivo:", "CUDA" if cuda else "CPU")
if not cuda and torch.version.cuda:
    print("CUDA non disponibile: serve una scheda NVIDIA con driver 580 o successivo.")
    print("ImgToolkit funziona comunque, usando il processore.")
"""

class Errore(Exception):
    """Problema già spiegato all'utente nel messaggio."""

def titolo(testo):
    print(f"\n=== {testo} ===", flush=True)

def ambiente_pulito():
    """Variabili d'ambiente senza quelle che dirottano pip o Python altrove."""
    env = dict(os.environ)
    for nome in (
        "PYTHONHOME",
        "PYTHONPATH",
        "PIP_USER",
        "PIP_TARGET",
        "PIP_PREFIX",
        "PIP_INDEX_URL",
        "PIP_EXTRA_INDEX_URL",
        "PIP_NO_INDEX",
        "PIP_NO_DEPS",
    ):
        env.pop(nome, None)
    env["PYTHONNOUSERSITE"] = "1"
    return env

def dipendenze(cartella):
    """Elenco in pyproject.toml, unico posto in cui le dipendenze sono scritte."""
    with open(os.path.join(cartella, "pyproject.toml"), encoding="utf-8") as f:
        trovato = re.search(r"^dependencies\s*=\s*(\[.*?^\])", f.read(), re.M | re.S)
    if not trovato:
        raise Errore("Elenco delle dipendenze non trovato in pyproject.toml.")
    return ast.literal_eval(trovato.group(1))

# --------------------------------------------------------------------
# AMBIENTE

def python_di(cartella_venv):
    return os.path.join(cartella_venv, "Scripts", "python.exe")

def variante_installata(cartella_venv):
    """Variante di PyTorch già presente ("cu130", "cpu"…), None se manca."""
    try:
        esito = subprocess.run(
            [
                python_di(cartella_venv),
                "-c",
                "import importlib.metadata as m; print(m.version('torch'))",
            ],
            capture_output=True,
            text=True,
            timeout=120,
            env=ambiente_pulito(),
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if esito.returncode != 0:
        return None
    return esito.stdout.strip().partition("+")[2] or None

def in_uso(cartella_venv):
    """Windows non lascia aprire in scrittura un programma in esecuzione."""
    for nome in ("python.exe", "pythonw.exe"):
        try:
            open(os.path.join(cartella_venv, "Scripts", nome), "r+b").close()
        except FileNotFoundError:
            continue
        except OSError:
            return True
    return False

def crea_venv(cartella_venv):
    try:
        venv.EnvBuilder(clear=True, with_pip=True).create(cartella_venv)
    except (OSError, subprocess.CalledProcessError) as e:
        raise Errore(f"Creazione dell'ambiente non riuscita: {e}") from e

def pip(cartella_venv, log, *argomenti):
    comando = [
        python_di(cartella_venv),
        "-m",
        "pip",
        "--disable-pip-version-check",
        "--no-input",
        "--timeout",
        "60",
        "--log",
        log,
        "install",
        "--no-user",
        "--only-binary",
        ":all:",
        *argomenti,
    ]
    if subprocess.run(comando, env=ambiente_pulito()).returncode != 0:
        raise Errore(
            "pip non è riuscito a installare i pacchetti: il motivo è nelle righe qui "
            "sopra.\nControlla la connessione a Internet e riprova: riparte da dove era "
            "arrivato."
        )

def controlla_spazio(cartella, variante):
    servono = SPAZIO_GB[variante]
    liberi = shutil.disk_usage(cartella).free / 1024**3
    if liberi < servono:
        raise Errore(
            f"Spazio insufficiente in {cartella}: servono circa {servono} GB, "
            f"ne restano {liberi:.1f}."
        )

# --------------------------------------------------------------------

def installa(cartella, variante):
    cartella_venv = os.path.join(cartella, "venv")
    marcatore = os.path.join(cartella_venv, COMPLETO)
    log = os.path.join(cartella, "installa_dipendenze.log")

    librerie = dipendenze(cartella)

    titolo("Dipendenze di ImgToolkit")
    print(f"Python {sys.version.split()[0]} - {sys.executable}")
    print(f"PyTorch: {'solo processore' if variante == 'cpu' else 'CUDA 13.0'}")
    print("Non chiudere questa finestra: si chiude da sola alla fine.")
    da_creare = variante_installata(cartella_venv) != variante
    if da_creare:
        if in_uso(cartella_venv):
            raise Errore("ImgToolkit è aperto: chiudi tutte le sue finestre e riprova.")
        controlla_spazio(cartella, variante)

    if os.path.exists(marcatore):
        os.remove(marcatore)
    if os.path.exists(log):
        os.remove(log)

    titolo("1/4  Ambiente Python")
    if da_creare:
        crea_venv(cartella_venv)
    else:
        print("Ambiente già presente: completo quello che manca.")

    # torch va preso dal suo indice, quello su PyPI per Windows è solo CPU.
    titolo("2/4  PyTorch")
    pip(cartella_venv, log, "--index-url", INDICE_TORCH + variante, "torch", "torchvision")

    titolo("3/4  Altre librerie")
    pip(cartella_venv, log, *librerie)

    titolo("4/4  Verifica")
    esito = subprocess.run(
        [python_di(cartella_venv), "-c", VERIFICA], env=ambiente_pulito()
    )
    if esito.returncode != 0:
        raise Errore(
            "Le librerie sono installate ma non si avviano: vedi qui sopra.\n"
            + (
                "Se la scheda video è precedente alle GTX 16 / RTX 20, rilancia Setup e "
                "scegli «Solo processore»."
                if variante != "cpu"
                else ""
            )
        )

    with open(marcatore, "w", encoding="ascii") as f:
        f.write(variante)
    titolo("Completato")

def main():
    for flusso in (sys.stdout, sys.stderr):
        if flusso is not None:
            flusso.reconfigure(errors="replace")

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("cartella")
    parser.add_argument("--variante", choices=("cu130", "cpu"), default="cu130")
    parser.add_argument(
        "--pausa", action="store_true", help="in caso di errore aspetta Invio"
    )
    argomenti = parser.parse_args()
    try:
        installa(os.path.abspath(argomenti.cartella), argomenti.variante)
        return 0
    except Errore as e:
        print(f"\nERRORE: {e}", flush=True)
    except KeyboardInterrupt:
        print("\nInterrotto.", flush=True)
        return 2
    except Exception:
        traceback.print_exc()
    if argomenti.pausa:
        input("\nPremi Invio per chiudere questa finestra...")
    return 1


if __name__ == "__main__":
    sys.exit(main())
