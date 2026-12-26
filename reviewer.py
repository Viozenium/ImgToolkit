import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
from tkinter import font as tkfont
from PIL import ImageTk

from reviewer_core import (
    CHECK_FOLDER,
    INPUT_FILE,
    apply_state,
    chiave_coppia,
    clear_state,
    find_results,
    load_image_fast,
    load_results,
    load_state,
    load_undo,
    move_to_check_folder,
    open_in_system_viewer,
    restore_from_check_folder,
    save_state,
)
from theme import (
    ACCENT,
    BG,
    CARD,
    DANGER,
    DONE_TAB,
    FG,
    FONT,
    FONT_BOLD,
    FONT_LG,
    FONT_SM,
    FONT_XS,
    HIGHLIGHT,
    MUTED,
    NEUTRAL,
    SKIP_TAB,
    TAB_ACT,
    TAB_HOVER,
    TAB_IDLE,
    TABBAR,
    imposta_icona,
)

# --------------------------------------------------------------------
# REVIEWER

class Reviewer:
    def __init__(self, root, pairs, input_file=INPUT_FILE, undo=None):
        self.root = root
        self.pairs = pairs
        self._input_file = input_file
        self.current = 0
        self._tab_buttons = []
        self._pil_cache = {}
        self._cache_lock = threading.Lock()
        self._mancanti = {
            x for x in {p[k] for p in pairs for k in ("a", "b")} if not os.path.exists(x)
        }
        self._count_done = sum(1 for p in pairs if p["state"] == "done")
        self._count_skipped = sum(1 for p in pairs if p["state"] == "skipped")
        self._load_token = 0
        self._closing = False
        self._undo_stack = undo or []

        self.root.title(f"Duplicate Image Manager · {os.path.basename(input_file)}")
        self.root.configure(bg=BG)
        # I 90 pixel tolti sono la barra del titolo e quella delle applicazioni.
        larghezza = min(1280, self.root.winfo_screenwidth())
        altezza = min(780, self.root.winfo_screenheight() - 90)
        self.root.geometry(f"{larghezza}x{altezza}")
        self.root.minsize(900, min(altezza, 600))
        self._resize_job = None
        self._last_target = None

        self._build_ui()
        self._render_tabs()
        self._show(next((i for i, p in enumerate(pairs) if self._aperta(p)), 0))

        # --------------------------------------------------------------------
        # Scorciatoie da tastiera

        for tasto, azione in [
            ("a", self._move_a),
            ("b", self._move_b),
            ("s", self._move_both),
            ("n", self._skip),
            ("z", self._undo),
            ("q", self._close),
        ]:
            for t in (tasto, tasto.upper()):
                self.root.bind(t, lambda e, f=azione: self._scorciatoia(e, f))
        self.root.bind("<Left>", lambda e: self._go(self.current - 1))
        self.root.bind("<Right>", lambda e: self._go(self.current + 1))
        self.root.protocol("WM_DELETE_WINDOW", self._close)
        self.root.bind("<Configure>", self._on_resize)

    def _scorciatoia(self, event, azione):
        """Ignora i tasti premuti con Ctrl o Alt: Ctrl+S non deve spostare nulla.

        Tk chiama il comando di "s" anche per Ctrl+S. Resta valido Ctrl+Z.
        """
        alt = 0x20000 if sys.platform == "win32" else 0x8
        if event.state & (0x4 | alt) and azione != self._undo:
            return
        azione()

    # --------------------------------------------------------------------
    # COPPIE ANCORA DA DECIDERE

    def _aperta(self, pair):
        """Da decidere: in attesa e con entrambi i file al loro posto."""
        return self._stato_visibile(pair) == "pending"

    def _stato_visibile(self, pair):
        """Stato da mostrare: "solved" se un altro spostamento l'ha già risolta."""
        if pair["state"] == "pending" and (
            pair["a"] in self._mancanti or pair["b"] in self._mancanti
        ):
            return "solved"
        return pair["state"]

    # --------------------------------------------------------------------
    # COSTRUZIONE UI

    def _build_ui(self):

        # --------------------------------------------------------------------
        # Barra schede

        self.tabbar_outer = tk.Frame(self.root, bg=TABBAR, height=38)
        self.tabbar_outer.pack(fill="x", side="top")
        self.tabbar_outer.pack_propagate(False)
        self.tabbar = tk.Frame(self.tabbar_outer, bg=TABBAR)
        self.counter_lbl = tk.Label(
            self.tabbar_outer,
            text="",
            font=FONT_SM,
            bg=TABBAR,
            fg=MUTED,
            padx=12,
        )
        self.counter_lbl.pack(side="right", fill="y")
        self.tabbar.pack(side="left", fill="both", expand=True)
        tk.Frame(self.root, bg=HIGHLIGHT, height=2).pack(fill="x")
        tk.Frame(self.root, bg=ACCENT, height=1).pack(fill="x", side="bottom")
        action_bar = tk.Frame(self.root, bg=BG, height=72)
        action_bar.pack(fill="x", side="bottom")
        action_bar.pack_propagate(False)

        def btn(parent, text, color, cmd, key_hint=""):
            f = tk.Frame(parent, bg=BG)
            f.pack(side="left", padx=8)
            b = tk.Button(
                f,
                text=text,
                font=FONT_BOLD,
                bg=color,
                fg=FG,
                activebackground=HIGHLIGHT,
                activeforeground=FG,
                relief="flat",
                bd=0,
                padx=18,
                pady=10,
                command=cmd,
            )
            b.pack(pady=(8, 2))
            if key_hint:
                tk.Label(f, text=key_hint, font=FONT_XS, bg=BG, fg=MUTED).pack()
            return b

        lgroup = tk.Frame(action_bar, bg=BG)
        lgroup.pack(side="left", padx=(24, 0))
        btn(lgroup, "MOVE A", DANGER, self._move_a, "tasto A")
        btn(lgroup, "MOVE B", DANGER, self._move_b, "tasto B")
        btn(lgroup, "MOVE BOTH", HIGHLIGHT, self._move_both, "tasto S")

        rgroup = tk.Frame(action_bar, bg=BG)
        rgroup.pack(side="right", padx=(0, 24))
        btn(rgroup, "✕ CHIUDI", NEUTRAL, self._close, "tasto Q")
        self._undo_btn = btn(rgroup, "↩ ANNULLA", NEUTRAL, self._undo, "tasto Z")
        btn(rgroup, "◀ PREV", ACCENT, lambda: self._go(self.current - 1), "← freccia")
        btn(rgroup, "SKIP", ACCENT, self._skip, "tasto N")
        btn(rgroup, "NEXT ▶", ACCENT, lambda: self._go(self.current + 1), "→ freccia")
        content = tk.Frame(self.root, bg=BG)
        content.pack(fill="both", expand=True)

        # --------------------------------------------------------------------
        # Intestazione: punteggio e nomi file

        header = tk.Frame(content, bg=CARD, pady=10)
        header.pack(fill="x", padx=16, pady=(14, 0))

        self.score_lbl = tk.Label(header, text="", font=FONT_LG, bg=CARD, fg=HIGHLIGHT)
        self.score_lbl.pack(side="left", padx=16)

        self.state_lbl = tk.Label(header, text="", font=FONT, bg=CARD, fg=MUTED)
        self.state_lbl.pack(side="right", padx=16)

        self.names_lbl = tk.Label(header, text="", font=FONT_SM, bg=CARD, fg=MUTED)
        self.names_lbl.pack(side="left", padx=8)

        # --------------------------------------------------------------------
        # Pannelli immagini
        # Sempre larghi uguali: senza pack_propagate(False) si allargherebbero con la foto o con il nome del file, tagliando l'altro.

        img_area = tk.Frame(content, bg=BG)
        img_area.pack(fill="both", expand=True, padx=16, pady=12)
        img_area.rowconfigure(0, weight=1)
        img_area.columnconfigure((0, 1), weight=1, uniform="lato")

        # --------------------------------------------------------------------
        # Pannello sinistro

        left_wrap = tk.Frame(img_area, bg=CARD)
        left_wrap.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        left_wrap.pack_propagate(False)

        self.lbl_a_title = tk.Label(
            left_wrap,
            text="A",
            font=FONT,
            bg=CARD,
            fg=MUTED,
            anchor="w",
            padx=10,
            pady=4,
        )
        self.lbl_a_title.pack(fill="x")
        tk.Frame(left_wrap, bg=ACCENT, height=1).pack(fill="x")

        self.img_lbl_a = tk.Label(
            left_wrap, bg=CARD, cursor="hand2", fg=MUTED, font=FONT, bd=0, padx=0, pady=0
        )
        self.img_lbl_a.pack(fill="both", expand=True, padx=8, pady=8)
        self.img_lbl_a.bind(
            "<Button-1>", lambda e: self._open_file(self.pairs[self.current]["a"])
        )

        # --------------------------------------------------------------------
        # Pannello destro

        right_wrap = tk.Frame(img_area, bg=CARD)
        right_wrap.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        right_wrap.pack_propagate(False)

        self.lbl_b_title = tk.Label(
            right_wrap,
            text="B",
            font=FONT,
            bg=CARD,
            fg=MUTED,
            anchor="w",
            padx=10,
            pady=4,
        )
        self.lbl_b_title.pack(fill="x")
        tk.Frame(right_wrap, bg=ACCENT, height=1).pack(fill="x")

        self.img_lbl_b = tk.Label(
            right_wrap, bg=CARD, cursor="hand2", fg=MUTED, font=FONT, bd=0, padx=0, pady=0
        )
        self.img_lbl_b.pack(fill="both", expand=True, padx=8, pady=8)
        self.img_lbl_b.bind(
            "<Button-1>", lambda e: self._open_file(self.pairs[self.current]["b"])
        )

    # --------------------------------------------------------------------
    # SCHEDE

    def _render_tabs(self):
        self.counter_lbl.config(
            text=f"{self.current + 1}/{len(self.pairs)}  "
            f"✓{self._count_done}  ↷{self._count_skipped}"
        )

        larghezza = self.tabbar_outer.winfo_width()
        if larghezza <= 1:
            larghezza = 1280
        font = tkfont.Font(root=self.root, font=FONT_SM)
        scheda = font.measure(f" {len(self.pairs)}  0.00 ") + 20
        spazio = larghezza - self.counter_lbl.winfo_reqwidth()
        quante = max(1, min(30, spazio // scheda))
        start = max(0, min(self.current - quante // 2, len(self.pairs) - quante))
        visible = self.pairs[start : start + quante]
        existing = self.tabbar.winfo_children()
        need_rebuild = len(existing) != len(visible)

        if need_rebuild:
            for w in existing:
                w.destroy()
            self._tab_buttons = []

        color_map_state = {"done": DONE_TAB, "solved": DONE_TAB, "skipped": SKIP_TAB}

        for rel_i, pair in enumerate(visible):
            abs_i = start + rel_i
            state = self._stato_visibile(pair)
            is_active = abs_i == self.current
            tab_bg = TAB_ACT if is_active else TAB_IDLE
            bg = color_map_state.get(state, tab_bg)
            fg = FG if is_active else MUTED
            label = f" {abs_i + 1}  {pair['score']:.2f} "

            if need_rebuild:
                tab = tk.Frame(self.tabbar, bg=bg, padx=0, pady=0)
                tab.pack(side="left", fill="y", padx=(0, 1))
                accent = tk.Frame(tab, bg=HIGHLIGHT if is_active else bg, height=2)
                accent.pack(fill="x")
                inner = tk.Button(
                    tab,
                    text=label,
                    font=FONT_SM,
                    bg=bg,
                    fg=fg,
                    activebackground=TAB_HOVER,
                    activeforeground=FG,
                    relief="flat",
                    bd=0,
                    padx=6,
                    pady=6,
                    command=lambda i=abs_i: self._go(i),
                )
                inner.pack(fill="both", expand=True)
                inner._accent = accent
                self._tab_buttons.append(inner)
            else:
                inner = self._tab_buttons[rel_i]
                tab = inner.master
                inner.configure(
                    text=label, bg=bg, fg=fg, command=lambda i=abs_i: self._go(i)
                )
                tab.configure(bg=bg)
                accent_color = HIGHLIGHT if is_active else bg
                inner._accent.configure(bg=accent_color)

    # --------------------------------------------------------------------
    # VISUALIZZAZIONE

    def _show(self, index):
        if not self.pairs:
            messagebox.showinfo("Vuoto", "Nessuna coppia trovata.")
            self.root.destroy()
            return

        index = max(0, min(index, len(self.pairs) - 1))
        self.current = index
        pair = self.pairs[index]
        self._load_pair_async(pair["a"], pair["b"])
        self.score_lbl.config(text=f"sim = {pair['score']:.4f}")
        self.names_lbl.config(
            text=f"{os.path.basename(pair['a'])}  ↔  {os.path.basename(pair['b'])}"
        )
        state_map = {
            "pending": "- in attesa",
            "done": "✓ spostata",
            "skipped": "↷ saltata",
            "solved": "✓ risolta: un file non è più al suo posto",
        }
        self.state_lbl.config(text=state_map.get(self._stato_visibile(pair), ""))
        self.lbl_a_title.config(text=f"  A  ·  {os.path.basename(pair['a'])}")
        self.lbl_b_title.config(text=f"  B  ·  {os.path.basename(pair['b'])}")

        self._render_tabs()

    # --------------------------------------------------------------------
    # RIDIMENSIONAMENTO

    def _on_resize(self, event):
        if event.widget is not self.root:
            return
        if self._resize_job is not None:
            self.root.after_cancel(self._resize_job)
        self._resize_job = self.root.after(300, self._resize_done)

    def _resize_done(self):
        self._resize_job = None
        self._render_tabs()
        target = self._misura_riquadro()
        if target == self._last_target:
            return
        self._last_target = target
        with self._cache_lock:
            self._pil_cache.clear()
        if self.pairs:
            pair = self.pairs[self.current]
            self._load_pair_async(pair["a"], pair["b"])

    def _misura_riquadro(self):
        """Spazio per un'immagine; un valore plausibile se la finestra non c'è ancora."""
        w = min(self.img_lbl_a.winfo_width(), self.img_lbl_b.winfo_width())
        h = min(self.img_lbl_a.winfo_height(), self.img_lbl_b.winfo_height())
        return (w, h) if w > 1 and h > 1 else (500, 440)

    # --------------------------------------------------------------------
    # CARICAMENTO IMMAGINI ASINCRONO

    def _load_pair_async(self, path_a, path_b):
        self.root.update_idletasks()
        target = self._misura_riquadro()
        self._last_target = target
        self._load_token += 1
        token = self._load_token

        threading.Thread(
            target=self._load_pair_worker,
            args=(path_a, path_b, target, token),
            daemon=True,
        ).start()

    def _load_pair_worker(self, path_a, path_b, target, token):
        """Solo lavoro PIL qui: niente oggetti Tk fuori dal main thread."""
        results = {}
        for path, key in [(path_a, "a"), (path_b, "b")]:
            if token != self._load_token:
                return
            chiave = (path, target)
            with self._cache_lock:
                img = self._pil_cache.pop(chiave, None)
                if img is not None:
                    self._pil_cache[chiave] = img
            if img is None:
                img = load_image_fast(path, target)
                if img is not None:
                    with self._cache_lock:
                        self._pil_cache[chiave] = img
                        if len(self._pil_cache) > 20:
                            self._pil_cache.pop(next(iter(self._pil_cache)))
            results[key] = img
        if token == self._load_token and not self._closing:
            try:
                self.root.after(0, self._apply_images, results["a"], results["b"], token)
            except (RuntimeError, tk.TclError):
                pass

    def _apply_images(self, pil_a, pil_b, token):
        """Gira nel main thread: qui è sicuro creare i PhotoImage."""
        if token != self._load_token:
            return
        for pil_img, lbl in [(pil_a, self.img_lbl_a), (pil_b, self.img_lbl_b)]:
            if pil_img is not None:
                ph = ImageTk.PhotoImage(pil_img)
                lbl.config(image=ph, text="")
                lbl.image = ph
            else:
                lbl.config(
                    image="", text="⚠ immagine non caricabile\n(spostata o corrotta?)"
                )
                lbl.image = None

    # --------------------------------------------------------------------
    # AZIONI

    def _dimentica_anteprima(self, path):
        with self._cache_lock:
            for chiave in [k for k in self._pil_cache if k[0] == path]:
                del self._pil_cache[chiave]

    def _move(self, path):
        """Sposta il file e toglie l'anteprima dalla cache.

        Ritorna (origine, destinazione) se lo spostamento è avvenuto: serve
        a _annota() per poterlo annullare.
        """
        dest = move_to_check_folder(path)
        self._mancanti.add(path)
        self._dimentica_anteprima(path)
        return (path, dest) if dest else None

    def _salva_stato(self):
        """Salva le decisioni, o toglie il file di stato se non resta nulla da decidere.

        Un file mancante conta come già spostato solo se la sua cartella c'è:
        con il disco scollegato sembrerebbe tutto deciso, e le decisioni prese
        fin lì verrebbero cancellate.
        """
        cartelle = {os.path.dirname(x) for x in self._mancanti}
        assenti = {c for c in cartelle if c and not os.path.isdir(c)}
        spostati = {x for x in self._mancanti if os.path.dirname(x) not in assenti}
        save_state(self.pairs, self._input_file, self._undo_stack, spostati)

    def _annota(self, spostamenti):
        """Registra l'azione appena fatta in cima alla pila degli annullamenti.

        La coppia è identificata dai percorsi e non dalla posizione, che cambia
        quando si rilancia il Finder fra una sessione e l'altra.
        """
        pair = self.pairs[self.current]
        self._undo_stack.append(
            {
                "a": pair["a"],
                "b": pair["b"],
                "stato_precedente": pair["state"],
                "spostamenti": spostamenti,
            }
        )

    def _sposta_e_avanza(self, *lati):
        """Sposta i lati indicati ("a", "b"): o tutti, o nessuno."""
        pair = self.pairs[self.current]
        spostati = []
        for lato in lati:
            try:
                spostato = self._move(pair[lato])
            except OSError as e:
                self._spostamento_fallito(pair[lato], spostati, e)
                return
            if spostato:
                spostati.append(spostato)
        if not spostati:
            if pair["state"] == "pending":
                self._salva_stato()
                self._advance()
            else:
                self._show(self.current)
            return
        self._annota(spostati)
        self._set_state(self.current, "done")
        self._salva_stato()
        self._advance()

    def _spostamento_fallito(self, path, spostati, errore):
        """Rimette a posto quanto già spostato e lascia la coppia com'era."""
        rimasti = []
        for origine, dest in spostati:
            try:
                riuscito = restore_from_check_folder(dest, origine)
            except OSError:
                riuscito = False
            if riuscito:
                self._mancanti.discard(origine)
            else:
                rimasti.append((origine, dest))
        if rimasti:
            self._annota(rimasti)
            self._salva_stato()
        self._show(self.current)
        messagebox.showerror(
            "Spostamento non riuscito",
            f"Non sono riuscito a spostare:\n{path}\n\n{errore.strerror or errore}\n\n"
            "Il file potrebbe essere aperto in un altro programma. "
            "La coppia resta da decidere: chiudilo e riprova."
            + (
                "\n\nGià spostati, premi ANNULLA per riportarli indietro:\n"
                + "\n".join(os.path.basename(o) for o, _ in rimasti)
                if rimasti
                else ""
            ),
        )

    def _move_a(self):
        self._sposta_e_avanza("a")

    def _move_b(self):
        self._sposta_e_avanza("b")

    def _move_both(self):
        self._sposta_e_avanza("a", "b")

    def _skip(self):
        """Segna come saltata una coppia da decidere; se è già decisa passa oltre."""
        if self._aperta(self.pairs[self.current]):
            self._annota([])
            self._set_state(self.current, "skipped")
            self._salva_stato()
        self._advance()

    def _trova_coppia(self, azione):
        """Posizione attuale della coppia di un'azione, None se non è in elenco."""
        a, b = azione.get("a"), azione.get("b")
        if a and b:
            chiave = chiave_coppia(a, b)
            return next(
                (
                    i
                    for i, p in enumerate(self.pairs)
                    if chiave_coppia(p["a"], p["b"]) == chiave
                ),
                None,
            )
        i = azione.get("index", -1)
        if 0 <= i < len(self.pairs):
            pair = self.pairs[i]
            if all(o in (pair["a"], pair["b"]) for o, _ in azione["spostamenti"]):
                return i
        return None

    def _undo(self):
        """Annulla l'ultima azione: riporta indietro i file e ripristina lo stato."""
        if not self._undo_stack:
            return
        azione = self._undo_stack.pop()
        index = self._trova_coppia(azione)

        falliti, bloccati = [], []
        for origine, dest in azione["spostamenti"]:
            try:
                riuscito = restore_from_check_folder(dest, origine)
            except OSError:
                bloccati.append((origine, dest))
                continue
            if riuscito:
                self._mancanti.discard(origine)
                self._dimentica_anteprima(origine)
            else:
                falliti.append(os.path.basename(origine))

        if bloccati:
            self._undo_stack.append({**azione, "spostamenti": bloccati})
        elif index is not None:
            self._set_state(index, azione["stato_precedente"])
        self._salva_stato()
        self._show(self.current if index is None else index)

        if bloccati:
            messagebox.showwarning(
                "Annullamento non riuscito",
                "Questi file sono bloccati, forse aperti in un altro programma:\n"
                + "\n".join(os.path.basename(o) for o, _ in bloccati)
                + "\n\nChiudili e premi di nuovo ANNULLA.",
            )
        if falliti:
            messagebox.showwarning(
                "Annullamento parziale",
                "Non sono riuscito a riportare indietro:\n"
                + "\n".join(falliti)
                + "\n\nIl file non è più nella cartella dei duplicati, "
                "oppure al posto di partenza ne è comparso un altro con lo "
                "stesso nome.",
            )
        elif index is None and not bloccati:
            messagebox.showinfo(
                "Coppia non più in elenco",
                "L'azione annullata riguardava una coppia che non è più nei "
                "risultati del Finder. Gli eventuali file spostati sono tornati "
                "al loro posto.",
            )

    def _set_state(self, index, new_state):
        old_state = self.pairs[index]["state"]
        if old_state == new_state:
            return
        self.pairs[index]["state"] = new_state
        if old_state == "done":
            self._count_done -= 1
        elif old_state == "skipped":
            self._count_skipped -= 1
        if new_state == "done":
            self._count_done += 1
        elif new_state == "skipped":
            self._count_skipped += 1

    def _advance(self):
        pending = [i for i, p in enumerate(self.pairs) if self._aperta(p)]
        if pending:
            next_i = next((i for i in pending if i > self.current), pending[0])
            self._show(next_i)
        else:
            self._render_tabs()
            self._fine_revisione()

    def _fine_revisione(self):
        """Riepilogo finale, con scorciatoia alla cartella dei duplicati."""
        riepilogo = (
            "Tutte le coppie sono state processate.\n\n"
            f"Coppie gestite: {self._count_done}\n"
            f"Coppie saltate: {self._count_skipped}"
        )
        risolte = sum(1 for p in self.pairs if self._stato_visibile(p) == "solved")
        if risolte:
            riepilogo += f"\nRisolte da altri spostamenti: {risolte}"
        if not os.path.isdir(CHECK_FOLDER):
            messagebox.showinfo("Completato", riepilogo)
            return
        if messagebox.askyesno(
            "Completato",
            f"{riepilogo}\n\nLe immagini spostate sono in:\n{CHECK_FOLDER}\n\n"
            "Aprire la cartella?",
        ):
            open_in_system_viewer(CHECK_FOLDER)

    def _close(self):
        """Chiude segnalando ai thread di caricamento di non toccare più la UI."""
        self._closing = True
        if self._resize_job is not None:
            self.root.after_cancel(self._resize_job)
            self._resize_job = None
        self.root.destroy()

    def _go(self, index):
        if 0 <= index < len(self.pairs):
            self._show(index)

    def _open_file(self, path):
        open_in_system_viewer(path)


# --------------------------------------------------------------------
# ESECUZIONE

def _scegli_risultati():
    """File da aprire: argomento, ultimo del Finder, o scelto dall'utente."""
    percorso = sys.argv[1] if len(sys.argv) > 1 else find_results()
    if percorso and os.path.isfile(percorso):
        return percorso
    messagebox.showinfo(
        "File non trovato",
        f"Non trovo {percorso or INPUT_FILE}.\n\n"
        "Scegli il file dei risultati prodotto da Finder.",
    )
    return filedialog.askopenfilename(
        title="Apri i risultati di Finder",
        filetypes=[("Text file", "*.txt"), ("All files", "*.*")],
    )

# Tiene viva la finestra fino alla fine del processo.
# Se l'ultimo riferimento restasse a un thread di caricamento, Tcl verrebbe chiuso dal thread sbagliato e il programma terminerebbe con un errore.
_aperto = None


def run():
    global _aperto
    root = tk.Tk()
    imposta_icona(root)
    root.withdraw()

    input_file = _scegli_risultati()
    if not input_file:
        root.destroy()
        return

    try:
        pairs = load_results(input_file)
    except (OSError, UnicodeDecodeError) as e:
        messagebox.showerror(
            "Elenco non leggibile",
            f"Non riesco a leggere:\n{input_file}\n\n{e}\n\n"
            "Scegli il file di testo prodotto da Finder.",
        )
        root.destroy()
        return
    if not pairs:
        messagebox.showinfo("Vuoto", f"Nessun risultato nel file:\n{input_file}")
        root.destroy()
        return

    stato = load_state(input_file)
    azioni = []
    if stato:
        ritrovate = sum(1 for p in pairs if chiave_coppia(p["a"], p["b"]) in stato)
        if ritrovate and messagebox.askyesno(
            "Revisione precedente",
            f"Trovate {ritrovate} coppie già decise in una sessione "
            "precedente.\n\nRiprendere da dove avevi lasciato?\n"
            "(No ricomincia da capo e scarta le decisioni salvate)",
        ):
            apply_state(pairs, stato)
            azioni = load_undo(input_file)
        else:
            clear_state(input_file)

    root.deiconify()
    reviewer = _aperto = Reviewer(root, pairs, input_file=input_file, undo=azioni)
    if not any(reviewer._aperta(p) for p in pairs):
        messagebox.showinfo(
            "Niente da decidere",
            "Ogni coppia è già stata decisa, oppure le manca almeno un file.\n\n"
            "Se non te lo aspettavi, controlla che il disco con le immagini sia "
            "collegato, o rilancia Finder.",
        )
    root.mainloop()


if __name__ == "__main__":
    run()
