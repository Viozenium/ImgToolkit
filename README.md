# ImgToolkit

## Italiano

Suite desktop in Python con interfaccia grafica per gestire librerie di immagini su Windows, Linux e macOS.
Trova duplicati/simili tramite embedding CLIP, converte formati e permette la revisione manuale dei doppioni trovati, con manuale d'uso integrato.

### Descrizione

L'applicazione è composta da un launcher, tre strumenti indipendenti e un manuale d'uso integrato, tutti realizzati con Tkinter, che permettono di:
- Analizzare una cartella di immagini e trovare coppie simili/duplicate tramite embedding CLIP (`open_clip`) e ricerca per similarità con FAISS.
- Rivedere le coppie trovate una per una, con anteprima affiancata, e spostare l'immagine A, la B o entrambe in una cartella dedicata.
- Convertire in blocco immagini PNG, JPEG, BMP, TIFF e WEBP nel formato JPG a qualità massima.
- Consultare il manuale d'uso dell'applicazione, con indice navigabile, direttamente dal launcher.

Il modulo `finder_core.py` gestisce il caricamento del modello CLIP (locale se già presente, altrimenti scaricato automaticamente al primo avvio) e tutta la pipeline di calcolo degli embedding, separatamente dall'interfaccia in `finder.py`.

### Funzionalità principali

- Ricerca di immagini simili/duplicate con CLIP ViT-B-32 (`laion2b_s34b_b79k`) + indice FAISS
- Soglia di similarità, batch size e limite di thread CPU regolabili dalla UI
- Revisione manuale a coppie con scorciatoie da tastiera (A / B / S per spostare, N per saltare, frecce per navigare)
- Conversione batch in JPG con selezione dei formati sorgente
- Manuale d'uso integrato con indice per sezioni, flusso di lavoro consigliato e risoluzione dei problemi frequenti
- Rilevamento automatico GPU (CUDA) con fallback su CPU
- Download automatico del modello CLIP al primo avvio, se non già presente in locale

### Struttura del progetto

```
ImgToolkit/
├── launcher.py         # punto di ingresso, hub per avviare gli altri strumenti
├── theme.py            # palette e font condivisi da tutte le finestre
├── finder.py           # interfaccia della ricerca duplicati
├── finder_core.py      # motore, modello CLIP, embeddings, indice FAISS, ricerca
├── reviewer.py         # interfaccia della revisione a coppie
├── reviewer_core.py    # lettura risultati, spostamento file, caricamento immagini
├── converter.py        # interfaccia della conversione in JPG
├── converter_core.py   # conversione vera e propria
├── manual.py           # manuale d'uso integrato
└── info.py             # finestra informazioni / about
```

### Requisiti

1. Python >= 3.10
2. Connessione internet al primo avvio di `finder.py`, per scaricare il checkpoint CLIP (~600MB), se non già presente in cache locale
3. GPU con CUDA opzionale, per accelerare il calcolo degli embedding

#### Librerie necessarie

```
torch
open_clip_torch
faiss-cpu
numpy
Pillow
safetensors
```

`tkinter` è incluso nella libreria standard di Python.

### Utilizzo

```bash
python launcher.py
```

Oppure avviare direttamente il singolo strumento:

```bash
python finder.py
python reviewer.py
python converter.py
python manual.py
```

### Note

- `finder.py` cerca il checkpoint CLIP prima nella cache HuggingFace locale, poi in una cartella `models/` accanto allo script; se non lo trova in nessuno dei due, lo scarica automaticamente.
- `reviewer.py` apre l'ultimo elenco salvato da `finder.py` (predefinito `Risultati_somiglianza.txt`), oppure quello passato come argomento, e sposta i duplicati in `~/Desktop/Immagini Duplicate`.
- Il modello CLIP usato (`laion/CLIP-ViT-B-32-laion2B-s34B-b79K`) è rilasciato con licenza MIT; la relativa model card sconsiglia deployment commerciale non testato e vieta esplicitamente usi di sorveglianza/riconoscimento facciale.

---

## English

A Python desktop GUI suite for managing image libraries on Windows, Linux and macOS.
Find duplicate/similar images via CLIP embeddings, convert formats and manually review the matches found, with a built-in user manual.

### Description

The application consists of a launcher, three independent tools and a built-in user manual, all built with Tkinter, letting the user:
- Scan a folder of images and find similar/duplicate pairs using CLIP embeddings (`open_clip`) and FAISS similarity search.
- Review the found pairs one by one, with a side-by-side preview, and move image A, B, or both to a dedicated folder.
- Batch convert PNG, JPEG, BMP, TIFF and WEBP images to full-quality JPG.
- Read the application's user manual, with a navigable index, straight from the launcher.

The `finder_core.py` module handles loading the CLIP model (from local cache if present, otherwise downloaded automatically on first run) and the whole embedding pipeline, kept separate from the GUI in `finder.py`.

### Main features

- Similar/duplicate image search with CLIP ViT-B-32 (`laion2b_s34b_b79k`) + FAISS index
- Adjustable similarity threshold, batch size and CPU thread limit from the UI
- Manual pair-by-pair review with keyboard shortcuts (A / B / S to move, N to skip, arrow keys to navigate)
- Batch conversion to JPG with source format selection
- Built-in user manual with per-section index, recommended workflow and troubleshooting
- Automatic GPU (CUDA) detection with CPU fallback
- Automatic CLIP model download on first run, if not already available locally

### Requirements

1. Python >= 3.10
2. Internet connection on first run of `finder.py`, to download the CLIP checkpoint (~600MB) if not already cached locally
3. CUDA-capable GPU optional, to speed up embedding computation

#### Required libraries

```
torch
open_clip_torch
faiss-cpu
numpy
Pillow
safetensors
```

`tkinter` is included in Python's standard library.

### Usage

```bash
python launcher.py
```

Or launch a single tool directly:

```bash
python finder.py
python reviewer.py
python converter.py
python manual.py
```

---

## Changelog

### v1.3.1
- `finder_core.py` - immagini diverse con sfondo trasparente, o in scala di grigi a 16 bit, non risultano più duplicate fra loro, le cache esistenti vengono ricalcolate una volta
- `finder_core.py` - la cache controlla data e dimensione esatte dei file, scambiando i nomi di due immagini non si riusa più il calcolo sbagliato
- `finder_core.py` - viene caricato solo il modello CLIP previsto, prima poteva usarne uno simile lasciato in cache da un altro programma
- `finder_core.py` - "Includi sottocartelle" salta la cartella "Immagini Duplicate", le immagini già scartate non vengono trovate di nuovo
- `finder.py` - la finestra si adatta agli schermi bassi, prima il pulsante AVVIA ANALISI finiva fuori
- `reviewer.py` - le scorciatoie ignorano i tasti premuti con Ctrl o Alt, prima Ctrl+S spostava entrambe le immagini, Ctrl+Z annulla come Z
- `reviewer.py` - le decisioni salvate non si perdono più con il disco scollegato, o se la cartella è stata indicata in modo diverso
- `reviewer.py` - i due riquadri sono sempre larghi uguali, prima una foto o un nome lungo poteva tagliare l'altro
- `reviewer.py` - SKIP su una coppia già decisa passa oltre senza cambiarla, un elenco illeggibile viene segnalato invece di chiudere il programma
- `reviewer_core.py` - i file di sola lettura si spostano anche su un altro disco, e un'immagine si può spostare mentre l'anteprima si sta ancora caricando
- `reviewer_core.py` - la cartella "Immagini Duplicate" viene creata nel Desktop vero, anche se OneDrive lo ha spostato
- `reviewer_core.py` - anteprime corrette per trasparenze e 16 bit, un file di stato rovinato non blocca più l'apertura, una coppia riportata a mano al suo posto torna da decidere
- `converter_core.py` - EXIF o commenti oltre i 64 KB, che un JPG non può contenere, vengono tralasciati invece di far fallire la conversione
- `converter.py` - la destinazione proposta segue i nuovi file selezionati, se non ne è stata scelta una a mano
- `launcher.py` - la barra di stato resta corretta aprendo o chiudendo il Manuale insieme a un altro strumento
- `theme.py` - tutte le finestre e la barra delle applicazioni mostrano l'icona di ImgToolkit invece della penna predefinita di Tkinter (solo su Windows)
- `icon.ico` - nuova icona a colori con sfondo trasparente, che si vede bene anche sulla barra scura di Windows

**Bug noto**
- `finder.py` - in casi rari Finder può restare fermo su "Caricamento librerie…" e l'analisi non parte, visto una volta su circa 160 avvii di prova, con tre copie avviate insieme. La causa non è ancora nota, se succede chiudere Finder e riaprirlo, dalla Gestione attività se non si chiude

### v1.3.0
- `reviewer.py` - gli spostamenti sono tutto o niente, con un file bloccato da un altro programma la coppia resta da decidere e nessuna immagine viene spostata a metà
- `reviewer.py` - ANNULLA riconosce la coppia dai percorsi e non dalla posizione, quindi funziona anche dopo aver rilanciato Finder con un'altra soglia
- `reviewer.py` - spostata un'immagine, le altre coppie che la contengono risultano risolte e vengono saltate
- `reviewer.py` - apre l'ultimo elenco salvato da Finder, anche con un nome diverso da quello predefinito
- `reviewer.py` - anteprime raddrizzate secondo l'EXIF, scorciatoie attive anche con Bloc Maiusc, scheda corrente e contatore sempre visibili
- `finder_core.py` - la soglia 1.00 trova di nuovo i duplicati esatti, prima persi per gli arrotondamenti
- `finder_core.py` - le immagini vengono raddrizzate secondo l'EXIF prima del confronto, le cache esistenti vengono ricalcolate una volta
- `finder_core.py` - la cache viene salvata anche dopo un errore o chiudendo la finestra durante l'analisi
- `finder.py` - valori vuoti o fuori limite corretti da soli, i risultati precedenti non ricompaiono durante una nuova analisi
- `converter_core.py` - PNG a 16 bit non più bianchi, immagini CMYK e in scala di grigi convertite in sRGB secondo il loro profilo, colore trasparente dei PNG reso bianco, EXIF dei TIFF conservato
- `converter.py` - accetta anche i file `.tif`, chiudendo durante una conversione il file in corso viene completato

### v1.2.0
- `reviewer.py` - nuovo comando ANNULLA (tasto Z), riporta indietro i file dell'ultima azione e rimette la coppia in attesa, anche più volte di seguito
- `reviewer.py` - la revisione si può interrompere e riprendere, le decisioni finiscono in `Risultati_somiglianza.stato.json` accanto ai risultati e alla riapertura viene chiesto se continuare o ricominciare
- `finder.py` - la finestra si apre in circa 0,2 secondi invece di 4, torch, faiss e open_clip vengono caricati in sottofondo mentre si sceglie la cartella
- `finder_core.py` - la cache degli embeddings non viene più potata cambiando "Includi sottocartelle", si aggiorna mantenendo quanto già calcolato e scarta solo le voci dei file spariti
- `launcher.py` - il Manuale non blocca più gli altri strumenti e si consulta mentre l'analisi gira, ma ne resta aperta una copia sola
- `reviewer.py` - chiudendo la finestra mentre prepara un'anteprima non compare più un errore in console
- `reviewer.py` - a revisione completata il file di stato viene rimosso, e un riepilogo propone di aprire la cartella dei duplicati
- `converter.py` - chiudendo durante una conversione viene chiesta conferma e il thread non parla più con una finestra distrutta, prima moriva con un errore
- `launcher.py` - l'avviso di chiusura elenca anche il Manuale, non solo gli strumenti che bloccano le schede
- `finder_core.py` - il download del modello non fallisce più quando l'applicazione è avviata senza console (con `pythonw`): le barre di avanzamento di HuggingFace sono sempre disattivate e `sys.stdout`/`sys.stderr` assenti vengono sostituiti

### v1.1.2
- Separazione fra interfaccia e logica, `finder.py`, `reviewer.py` e `converter.py` restano la sola interfaccia, mentre `finder_core.py`, `reviewer_core.py` e `converter_core.py` contengono la logica e non dipendono da tkinter
- `theme.py` - palette e font condivisi, prima ripetuti in cinque file
- Nessun cambiamento di comportamento o di aspetto, stessa resa a schermo e stessi tempi di analisi

### v1.1.1
- `finder.py` - "Num workers", che su Windows veniva ignorato, sostituito da "Limite thread CPU", imposta `torch.set_num_threads`, default 1 con GPU e 4 senza.
    Su 1200 immagini con GPU, da 299 a 19 secondi-CPU, da 13,4 a 1 core occupato in media, analisi anche leggermente più rapida
- `converter.py` - il tag EXIF Orientation non viene più ricopiato dopo aver raddrizzato i pixel, niente più foto ruotate due volte
- `manual.py` - frecce e PagSu/PagGiù non saltano più a fine pagina, colonne chiave/valore allineate anche con chiavi lunghe
- `reviewer.py` - la cartella "Immagini Duplicate" viene creata al primo spostamento e non più al solo import del modulo
- `pyproject.toml` - descrizione allineata alla suite attuale

### v1.1.0
- `unzipper.py` sostituito da `manual.py`, l'estrazione batch degli archivi ZIP è stata rimossa dalla suite
- `manual.py` - manuale d'uso integrato, indice navigabile per sezioni
- `launcher.py` - la quarta scheda apre il Manuale al posto dell'Unzipper
- README aggiornato, descrizione, funzionalità, struttura del progetto e comandi d'uso

### v1.0.0
- Prima release pubblica
- `launcher.py` - hub di avvio con card per ciascuno strumento
- `finder.py` - ricerca di immagini duplicate/simili con CLIP ViT-B-32 (open_clip) + indice FAISS, soglia di similarità, batch size e numero di worker regolabili, esportazione risultati su file
- `reviewer.py` - revisione a coppie dei risultati di Finder, spostamento di A, B o entrambe in una cartella dedicata, scorciatoie da tastiera
- `converter.py` - conversione batch di immagini (PNG, JPEG, BMP, TIFF, WEBP) in JPG a qualità massima
- `unzipper.py` - estrazione batch di tutti i file .zip di una cartella, con rilevamento archivi protetti da password
- `info.py` - finestra informazioni/about con link GitHub

## Schema / Diagram

### Italiano

![Schema del progetto](docs/schema_it.png)

### English

![Project diagram](docs/schema.png)