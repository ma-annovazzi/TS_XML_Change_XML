# -*- coding: utf-8 -*-

import json
import os
import re
import sys
import shutil
import datetime
import tkinter as tk
from tkinter import filedialog, messagebox

import customtkinter as ctk


APP_VERSION = "Versione 1.1.3"
CONFIG_FILE = "xml_nm_editor_config.json"
DEFAULT_REPLACEMENT_TEXT = "NUOVO TESTO PREDEFINITO"

DBTR_TAG_PATTERN = re.compile(
    r'(<(?:(?P<prefix>[A-Za-z_][\w.\-]*)\:)?Dbtr(?P<attrs>\s*[^>]*)>)(?P<content>.*?)(</(?:(?P=prefix)\:)?Dbtr\s*>)',
    re.DOTALL
)

NM_TAG_PATTERN = re.compile(
    r'(<(?:(?P<prefix>[A-Za-z_][\w.\-]*)\:)?Nm(?P<attrs>\s*[^>]*)>)(?P<content>.*?)(</(?:(?P=prefix)\:)?Nm\s*>)',
    re.DOTALL
)


def get_application_base_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


APP_BASE_DIR = get_application_base_dir()
LOG_DIR = os.path.join(APP_BASE_DIR, "logs")
LOG_FILE = os.path.join(LOG_DIR, "xml_nm_editor_activity.log")


def ensure_log_dir():
    if not os.path.exists(LOG_DIR):
        os.makedirs(LOG_DIR)


def append_activity_log(message):
    try:
        ensure_log_dir()
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write("[" + timestamp + "] " + message + "\n")
    except Exception:
        pass


def load_config():
    if not os.path.exists(CONFIG_FILE):
        append_activity_log("Configurazione non trovata, uso valori predefiniti.")
        return {
            "replacement_text": DEFAULT_REPLACEMENT_TEXT
        }

    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)

        replacement_text = data.get("replacement_text", DEFAULT_REPLACEMENT_TEXT)

        append_activity_log("Configurazione caricata correttamente.")
        return {
            "replacement_text": replacement_text
        }
    except Exception as e:
        append_activity_log("Errore caricamento configurazione: " + str(e))
        return {
            "replacement_text": DEFAULT_REPLACEMENT_TEXT
        }


def save_config(replacement_text):
    data = {
        "replacement_text": replacement_text
    }

    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

    append_activity_log("Configurazione salvata. Nuovo testo sostitutivo predefinito: " + replacement_text)


def detect_file_encoding_and_bom(file_path):
    with open(file_path, "rb") as f:
        raw = f.read()

    bom = b""
    encoding = None

    if raw.startswith(b"\xef\xbb\xbf"):
        bom = b"\xef\xbb\xbf"
        encoding = "utf-8"
    elif raw.startswith(b"\xff\xfe"):
        bom = b"\xff\xfe"
        encoding = "utf-16-le"
    elif raw.startswith(b"\xfe\xff"):
        bom = b"\xfe\xff"
        encoding = "utf-16-be"
    elif raw.startswith(b"\xff\xfe\x00\x00"):
        bom = b"\xff\xfe\x00\x00"
        encoding = "utf-32-le"
    elif raw.startswith(b"\x00\x00\xfe\xff"):
        bom = b"\x00\x00\xfe\xff"
        encoding = "utf-32-be"

    if encoding is not None:
        return raw, encoding, bom

    head = raw[:300]
    head_ascii = head.decode("ascii", errors="ignore")
    lower_head = head_ascii.lower()

    match = re.search(r'encoding\s*=\s*["\']([^"\']+)["\']', lower_head)
    if match:
        encoding = match.group(1)
    else:
        encoding = "utf-8"

    return raw, encoding, bom


def preserve_inner_spacing(original_content, replacement_text):
    leading_match = re.match(r'^\s*', original_content, re.DOTALL)
    trailing_match = re.search(r'\s*$', original_content, re.DOTALL)

    leading = leading_match.group(0) if leading_match else ""
    trailing = trailing_match.group(0) if trailing_match else ""

    return leading + replacement_text + trailing


def replace_dbtr_nm_values_in_text(xml_text, replacement_text):
    modified_count = 0

    def dbtr_replacer(dbtr_match):
        nonlocal modified_count

        opening_tag = dbtr_match.group(1)
        dbtr_content = dbtr_match.group("content")
        closing_tag = dbtr_match.group(5)

        def nm_replacer(nm_match):
            nonlocal modified_count

            nm_opening_tag = nm_match.group(1)
            nm_content = nm_match.group("content")
            nm_closing_tag = nm_match.group(5)

            modified_count += 1
            new_nm_content = preserve_inner_spacing(nm_content, replacement_text)

            return nm_opening_tag + new_nm_content + nm_closing_tag

        new_dbtr_content, replacements = NM_TAG_PATTERN.subn(nm_replacer, dbtr_content, count=1)

        if replacements > 0:
            return opening_tag + new_dbtr_content + closing_tag

        return dbtr_match.group(0)

    new_text = DBTR_TAG_PATTERN.sub(dbtr_replacer, xml_text)
    return new_text, modified_count


def process_xml_file(file_path, replacement_text, create_backup):
    if create_backup:
        backup_path = file_path + ".bak"
        shutil.copy2(file_path, backup_path)

    raw, encoding, bom = detect_file_encoding_and_bom(file_path)

    try:
        if bom:
            xml_text = raw[len(bom):].decode(encoding)
        else:
            xml_text = raw.decode(encoding)
    except Exception as e:
        raise Exception("Impossibile leggere il file con encoding '" + encoding + "': " + str(e))

    new_text, modified_count = replace_dbtr_nm_values_in_text(
        xml_text=xml_text,
        replacement_text=replacement_text
    )

    if modified_count > 0:
        try:
            new_raw = bom + new_text.encode(encoding)
        except Exception as e:
            raise Exception("Impossibile riscrivere il file con encoding '" + encoding + "': " + str(e))

        with open(file_path, "wb") as f:
            f.write(new_raw)

    return modified_count


class XmlNmEditorApp(ctk.CTk):

    def __init__(self):
        super().__init__()

        self.title("Editor XML - AZIENDA SERVIZI MORTARA S.P.A.")
        self.geometry("1450x860")
        self.minsize(1180, 700)

        ctk.set_appearance_mode("system")
        ctk.set_default_color_theme("blue")

        self.selected_files = []
        self.config_data = load_config()

        self.replacement_text_var = tk.StringVar(value=self.config_data["replacement_text"])
        self.backup_var = tk.BooleanVar(value=True)
        self.theme_var = tk.StringVar(value="Sistema")
        self.selected_path_var = tk.StringVar(value="")

        self.total_files_var = tk.StringVar(value="0")
        self.modified_files_var = tk.StringVar(value="0")
        self.replacements_var = tk.StringVar(value="0")
        self.errors_var = tk.StringVar(value="0")

        self.last_confirmed_replacement_text = self.config_data["replacement_text"]

        self.build_ui()
        self.refresh_file_list()
        self.apply_selected_path_box_theme()
        self.after(100, self.start_maximized)

        append_activity_log("Applicazione avviata.")

    def start_maximized(self):
        try:
            self.state("zoomed")
            append_activity_log("Finestra avviata massimizzata.")
        except Exception as e:
            append_activity_log("Impossibile massimizzare la finestra: " + str(e))

    def build_ui(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)
        self.grid_rowconfigure(2, weight=0)

        self.header_frame = ctk.CTkFrame(self, corner_radius=18)
        self.header_frame.grid(row=0, column=0, sticky="nsew", padx=18, pady=(18, 12))
        self.header_frame.grid_columnconfigure(0, weight=1)

        self.title_label = ctk.CTkLabel(
            self.header_frame,
            text="Editor XML",
            font=ctk.CTkFont(size=26, weight="bold")
        )
        self.title_label.grid(row=0, column=0, sticky="w", padx=18, pady=(16, 4))

        self.subtitle_label = ctk.CTkLabel(
            self.header_frame,
            text="AZIENDA SERVIZI MORTARA S.P.A.",
            font=ctk.CTkFont(size=14)
        )
        self.subtitle_label.grid(row=1, column=0, sticky="w", padx=18, pady=(0, 16))

        self.theme_segmented = ctk.CTkSegmentedButton(
            self.header_frame,
            values=["Sistema", "Chiaro", "Scuro"],
            variable=self.theme_var,
            command=self.change_theme
        )
        self.theme_segmented.grid(row=0, column=1, rowspan=2, sticky="e", padx=18, pady=16)

        self.content_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.content_frame.grid(row=1, column=0, sticky="nsew", padx=18, pady=(0, 8))
        self.content_frame.grid_columnconfigure(0, weight=4)
        self.content_frame.grid_columnconfigure(1, weight=2)
        self.content_frame.grid_rowconfigure(0, weight=1)

        self.left_panel = ctk.CTkFrame(self.content_frame, corner_radius=18)
        self.left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        self.left_panel.grid_columnconfigure(0, weight=1)
        self.left_panel.grid_rowconfigure(0, weight=0)
        self.left_panel.grid_rowconfigure(1, weight=0)
        self.left_panel.grid_rowconfigure(2, weight=1)
        self.left_panel.grid_rowconfigure(3, weight=0)

        self.right_panel = ctk.CTkFrame(self.content_frame, corner_radius=18)
        self.right_panel.grid(row=0, column=1, sticky="nsew", padx=(10, 0))
        self.right_panel.grid_columnconfigure(0, weight=1)
        self.right_panel.grid_rowconfigure(0, weight=0)
        self.right_panel.grid_rowconfigure(1, weight=1)

        self.footer_frame = ctk.CTkFrame(self, corner_radius=12, height=36)
        self.footer_frame.grid(row=2, column=0, sticky="ew", padx=18, pady=(0, 12))
        self.footer_frame.grid_columnconfigure(0, weight=1)
        self.footer_frame.grid_columnconfigure(1, weight=1)

        self.footer_left_label = ctk.CTkLabel(
            self.footer_frame,
            text=APP_VERSION,
            font=ctk.CTkFont(size=12)
        )
        self.footer_left_label.grid(row=0, column=0, sticky="w", padx=14, pady=8)

        self.footer_right_label = ctk.CTkLabel(
            self.footer_frame,
            text="Powered by Vega S.p.A.",
            font=ctk.CTkFont(size=12)
        )
        self.footer_right_label.grid(row=0, column=1, sticky="e", padx=14, pady=8)

        self.build_left_panel()
        self.build_right_panel()

    def build_left_panel(self):
        self.config_card = ctk.CTkFrame(self.left_panel, corner_radius=16)
        self.config_card.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 10))
        self.config_card.grid_columnconfigure(0, weight=1)

        self.config_title = ctk.CTkLabel(
            self.config_card,
            text="Configurazione",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        self.config_title.grid(row=0, column=0, sticky="w", padx=16, pady=(14, 6))

        self.replacement_label = ctk.CTkLabel(
            self.config_card,
            text="Testo sostitutivo"
        )
        self.replacement_label.grid(row=1, column=0, sticky="w", padx=16, pady=(8, 4))

        self.replacement_entry = ctk.CTkEntry(
            self.config_card,
            textvariable=self.replacement_text_var,
            height=38
        )
        self.replacement_entry.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 12))

        self.config_buttons_frame = ctk.CTkFrame(self.config_card, fg_color="transparent")
        self.config_buttons_frame.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 12))
        self.config_buttons_frame.grid_columnconfigure((0, 1), weight=1)

        self.save_defaults_button = ctk.CTkButton(
            self.config_buttons_frame,
            text="Salva come predefinito",
            height=38,
            command=self.save_defaults
        )
        self.save_defaults_button.grid(row=0, column=0, sticky="ew", padx=(0, 6))

        self.reload_defaults_button = ctk.CTkButton(
            self.config_buttons_frame,
            text="Ricarica predefiniti",
            height=38,
            fg_color="#4b5563",
            hover_color="#374151",
            command=self.reload_defaults
        )
        self.reload_defaults_button.grid(row=0, column=1, sticky="ew", padx=(6, 0))

        self.backup_switch = ctk.CTkSwitch(
            self.config_card,
            text="Crea backup .bak prima della modifica",
            variable=self.backup_var,
            onvalue=True,
            offvalue=False
        )
        self.backup_switch.grid(row=4, column=0, sticky="w", padx=16, pady=(0, 14))

        self.actions_card = ctk.CTkFrame(self.left_panel, corner_radius=16)
        self.actions_card.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 10))
        self.actions_card.grid_columnconfigure((0, 1), weight=1)

        self.actions_title = ctk.CTkLabel(
            self.actions_card,
            text="Selezione file",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        self.actions_title.grid(row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(14, 10))

        self.add_files_button = ctk.CTkButton(
            self.actions_card,
            text="Aggiungi file XML",
            height=38,
            command=self.add_files
        )
        self.add_files_button.grid(row=1, column=0, sticky="ew", padx=(16, 8), pady=(0, 10))

        self.add_folder_button = ctk.CTkButton(
            self.actions_card,
            text="Aggiungi cartella",
            height=38,
            command=self.add_folder
        )
        self.add_folder_button.grid(row=1, column=1, sticky="ew", padx=(8, 16), pady=(0, 10))

        self.remove_selected_button = ctk.CTkButton(
            self.actions_card,
            text="Rimuovi selezionati",
            height=38,
            fg_color="#f59e0b",
            hover_color="#d97706",
            command=self.remove_selected_files
        )
        self.remove_selected_button.grid(row=2, column=0, sticky="ew", padx=(16, 8), pady=(0, 14))

        self.clear_files_button = ctk.CTkButton(
            self.actions_card,
            text="Svuota elenco",
            height=38,
            fg_color="#ef4444",
            hover_color="#dc2626",
            command=self.clear_files
        )
        self.clear_files_button.grid(row=2, column=1, sticky="ew", padx=(8, 16), pady=(0, 14))

        self.file_list_card = ctk.CTkFrame(self.left_panel, corner_radius=16)
        self.file_list_card.grid(row=2, column=0, sticky="nsew", padx=16, pady=(0, 12))
        self.file_list_card.grid_columnconfigure(0, weight=1)
        self.file_list_card.grid_rowconfigure(0, weight=0)
        self.file_list_card.grid_rowconfigure(1, weight=1)
        self.file_list_card.grid_rowconfigure(2, weight=0)
        self.file_list_card.grid_rowconfigure(3, weight=0)

        self.file_list_title = ctk.CTkLabel(
            self.file_list_card,
            text="File da elaborare",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        self.file_list_title.grid(row=0, column=0, sticky="w", padx=16, pady=(14, 10))

        self.listbox_frame = ctk.CTkFrame(self.file_list_card, corner_radius=12)
        self.listbox_frame.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 10))
        self.listbox_frame.grid_columnconfigure(0, weight=1)
        self.listbox_frame.grid_rowconfigure(0, weight=1)

        self.files_listbox = tk.Listbox(
            self.listbox_frame,
            selectmode=tk.EXTENDED,
            font=("Segoe UI", 11),
            bd=0,
            relief="flat",
            activestyle="none",
            background="#1f2937",
            foreground="white",
            selectbackground="#2563eb",
            selectforeground="white",
            highlightthickness=0,
            exportselection=False
        )
        self.files_listbox.grid(row=0, column=0, sticky="nsew", padx=(12, 0), pady=12)
        self.files_listbox.bind("<<ListboxSelect>>", self.on_file_select)

        self.files_scrollbar = ctk.CTkScrollbar(
            self.listbox_frame,
            orientation="vertical",
            command=self.files_listbox.yview
        )
        self.files_scrollbar.grid(row=0, column=1, sticky="ns", padx=(8, 12), pady=12)
        self.files_listbox.configure(yscrollcommand=self.files_scrollbar.set)

        self.selected_path_label = ctk.CTkLabel(
            self.file_list_card,
            text="Percorso completo del file selezionato",
            anchor="w"
        )
        self.selected_path_label.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 6))

        self.selected_path_entry = tk.Entry(
            self.file_list_card,
            textvariable=self.selected_path_var,
            font=("Consolas", 11),
            relief="flat",
            bd=0,
            highlightthickness=1
        )
        self.selected_path_entry.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 14), ipady=8)
        self.selected_path_entry.configure(state="readonly")

        self.process_button = ctk.CTkButton(
            self.left_panel,
            text="Avvia modifica",
            height=46,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self.process_files
        )
        self.process_button.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 16))

    def build_right_panel(self):
        self.stats_card = ctk.CTkFrame(self.right_panel, corner_radius=16)
        self.stats_card.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 10))
        self.stats_card.grid_columnconfigure((0, 1, 2, 3), weight=1)

        self.stats_title = ctk.CTkLabel(
            self.stats_card,
            text="Riepilogo",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        self.stats_title.grid(row=0, column=0, columnspan=4, sticky="w", padx=16, pady=(14, 12))

        self.create_stat_box(self.stats_card, 1, 0, "File analizzati", self.total_files_var)
        self.create_stat_box(self.stats_card, 1, 1, "File modificati", self.modified_files_var)
        self.create_stat_box(self.stats_card, 1, 2, "Sostituzioni", self.replacements_var)
        self.create_stat_box(self.stats_card, 1, 3, "Errori", self.errors_var)

        self.log_card = ctk.CTkFrame(self.right_panel, corner_radius=16)
        self.log_card.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 16))
        self.log_card.grid_columnconfigure(0, weight=1)
        self.log_card.grid_rowconfigure(1, weight=1)

        self.log_title = ctk.CTkLabel(
            self.log_card,
            text="Log operazioni",
            font=ctk.CTkFont(size=18, weight="bold")
        )
        self.log_title.grid(row=0, column=0, sticky="w", padx=16, pady=(14, 10))

        self.log_text = ctk.CTkTextbox(
            self.log_card,
            corner_radius=12,
            font=("Consolas", 11)
        )
        self.log_text.grid(row=1, column=0, sticky="nsew", padx=16, pady=(0, 16))
        self.log_text.configure(state="disabled")

    def create_stat_box(self, parent, row, column, title, value_var):
        frame = ctk.CTkFrame(parent, corner_radius=14)
        frame.grid(row=row, column=column, sticky="nsew", padx=8, pady=(0, 14))

        value_label = ctk.CTkLabel(
            frame,
            textvariable=value_var,
            font=ctk.CTkFont(size=28, weight="bold")
        )
        value_label.pack(anchor="w", padx=16, pady=(14, 4))

        title_label = ctk.CTkLabel(
            frame,
            text=title,
            font=ctk.CTkFont(size=13)
        )
        title_label.pack(anchor="w", padx=16, pady=(0, 14))

    def apply_selected_path_box_theme(self):
        mode = str(ctk.get_appearance_mode()).lower()

        if mode == "dark":
            bg_color = "#1f2937"
            fg_color = "#f3f4f6"
            border_color = "#374151"
            select_bg = "#2563eb"
            select_fg = "#ffffff"
            insert_bg = "#f3f4f6"
        else:
            bg_color = "#f3f4f6"
            fg_color = "#111827"
            border_color = "#9ca3af"
            select_bg = "#93c5fd"
            select_fg = "#111827"
            insert_bg = "#111827"

        self.selected_path_entry.configure(state="normal")
        self.selected_path_entry.configure(
            bg=bg_color,
            fg=fg_color,
            readonlybackground=bg_color,
            disabledforeground=fg_color,
            highlightbackground=border_color,
            highlightcolor=border_color,
            selectbackground=select_bg,
            selectforeground=select_fg,
            insertbackground=insert_bg
        )
        self.selected_path_entry.configure(state="readonly")

    def change_theme(self, value):
        if value == "Chiaro":
            ctk.set_appearance_mode("light")
        elif value == "Scuro":
            ctk.set_appearance_mode("dark")
        else:
            ctk.set_appearance_mode("system")

        self.apply_selected_path_box_theme()
        append_activity_log("Tema impostato su: " + value)

    def log(self, message):
        append_activity_log(message)
        self.log_text.configure(state="normal")
        self.log_text.insert("end", message + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")
        self.update_idletasks()

    def clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def set_selected_path_text(self, text_value):
        self.selected_path_entry.configure(state="normal")
        self.selected_path_var.set(text_value)
        self.selected_path_entry.configure(state="readonly")
        self.selected_path_entry.xview_moveto(0)

    def on_file_select(self, event=None):
        selected_indices = list(self.files_listbox.curselection())

        if len(selected_indices) == 1:
            index = selected_indices[0]
            if index < len(self.selected_files):
                self.set_selected_path_text(self.selected_files[index])
                return

        if len(selected_indices) > 1:
            self.set_selected_path_text("Selezionati " + str(len(selected_indices)) + " file.")
            return

        self.set_selected_path_text("")

    def refresh_file_list(self):
        self.files_listbox.delete(0, "end")

        for file_path in self.selected_files:
            file_name = os.path.basename(file_path)
            if not file_name:
                file_name = file_path
            self.files_listbox.insert("end", file_name)

        self.on_file_select()

    def reset_stats(self):
        self.total_files_var.set("0")
        self.modified_files_var.set("0")
        self.replacements_var.set("0")
        self.errors_var.set("0")

    def update_stats(self, total_files, modified_files, replacements, errors):
        self.total_files_var.set(str(total_files))
        self.modified_files_var.set(str(modified_files))
        self.replacements_var.set(str(replacements))
        self.errors_var.set(str(errors))

    def save_defaults(self):
        replacement_text = self.replacement_text_var.get().strip()

        if not replacement_text:
            messagebox.showwarning("Attenzione", "Il testo sostitutivo non può essere vuoto.")
            append_activity_log("Tentativo di salvataggio predefinito bloccato: testo sostitutivo vuoto.")
            return

        current_saved_text = self.config_data.get("replacement_text", DEFAULT_REPLACEMENT_TEXT)

        if replacement_text != current_saved_text:
            confirm = messagebox.askyesno(
                "Conferma modifica testo sostitutivo",
                "Confermi di salvare questo nuovo testo sostitutivo come predefinito?\n\n" + replacement_text
            )

            append_activity_log(
                "Richiesta conferma salvataggio nuovo testo sostitutivo predefinito: " + replacement_text
            )

            if not confirm:
                append_activity_log("Salvataggio nuovo testo sostitutivo predefinito annullato dall'utente.")
                return

        try:
            save_config(replacement_text)
            self.config_data["replacement_text"] = replacement_text
            self.last_confirmed_replacement_text = replacement_text
            messagebox.showinfo("OK", "Valore salvato come predefinito.")
        except Exception as e:
            append_activity_log("Errore durante il salvataggio dei predefiniti: " + str(e))
            messagebox.showerror("Errore", "Errore durante il salvataggio dei predefiniti:\n\n" + str(e))

    def reload_defaults(self):
        self.config_data = load_config()
        self.replacement_text_var.set(self.config_data["replacement_text"])
        self.last_confirmed_replacement_text = self.config_data["replacement_text"]
        append_activity_log("Predefiniti ricaricati.")
        messagebox.showinfo("OK", "Predefiniti ricaricati.")

    def add_files(self):
        files = filedialog.askopenfilenames(
            title="Seleziona file XML",
            filetypes=[("File XML", "*.xml"), ("Tutti i file", "*.*")]
        )

        if not files:
            append_activity_log("Selezione file annullata.")
            return

        added = 0

        for file_path in files:
            if file_path not in self.selected_files:
                self.selected_files.append(file_path)
                added += 1

        self.refresh_file_list()
        append_activity_log("Aggiunti " + str(added) + " file XML manualmente.")

    def add_folder(self):
        folder = filedialog.askdirectory(title="Seleziona cartella contenente XML")
        if not folder:
            append_activity_log("Selezione cartella annullata.")
            return

        added = 0

        for root_dir, dirs, files in os.walk(folder):
            for file_name in files:
                if file_name.lower().endswith(".xml"):
                    full_path = os.path.join(root_dir, file_name)
                    if full_path not in self.selected_files:
                        self.selected_files.append(full_path)
                        added += 1

        self.refresh_file_list()
        append_activity_log("Cartella analizzata: " + folder + " | File XML aggiunti: " + str(added))
        messagebox.showinfo("Cartella analizzata", "File XML aggiunti: " + str(added))

    def remove_selected_files(self):
        selected_indices = list(self.files_listbox.curselection())

        if not selected_indices:
            append_activity_log("Tentativo di rimozione file senza selezione.")
            messagebox.showwarning("Attenzione", "Seleziona almeno un file da rimuovere.")
            return

        removed = len(selected_indices)
        selected_indices.reverse()

        for index in selected_indices:
            if index < len(self.selected_files):
                del self.selected_files[index]

        self.refresh_file_list()
        append_activity_log("Rimossi " + str(removed) + " file selezionati dall'elenco.")

    def clear_files(self):
        total = len(self.selected_files)
        self.selected_files = []
        self.refresh_file_list()
        append_activity_log("Elenco file svuotato. File rimossi dall'elenco: " + str(total))

    def process_files(self):
        replacement_text = self.replacement_text_var.get().strip()
        create_backup = self.backup_var.get()

        if not replacement_text:
            append_activity_log("Elaborazione bloccata: testo sostitutivo vuoto.")
            messagebox.showwarning("Attenzione", "Il testo sostitutivo non può essere vuoto.")
            return

        if not self.selected_files:
            append_activity_log("Elaborazione bloccata: nessun file selezionato.")
            messagebox.showwarning("Attenzione", "Seleziona almeno un file XML.")
            return

        if replacement_text != self.last_confirmed_replacement_text:
            confirm = messagebox.askyesno(
                "Conferma modifica testo sostitutivo",
                "Confermi di utilizzare questo nuovo testo sostitutivo per l'elaborazione?\n\n" + replacement_text
            )

            append_activity_log(
                "Richiesta conferma utilizzo nuovo testo sostitutivo per elaborazione: " + replacement_text
            )

            if not confirm:
                append_activity_log("Elaborazione annullata dall'utente durante conferma testo sostitutivo.")
                return

            self.last_confirmed_replacement_text = replacement_text
            append_activity_log("Nuovo testo sostitutivo confermato per elaborazione.")

        self.clear_log()
        self.reset_stats()

        self.log("Avvio elaborazione...")
        self.log("Testo sostitutivo: " + replacement_text)
        self.log("Backup attivo: " + ("Sì" if create_backup else "No"))
        self.log("Numero file da processare: " + str(len(self.selected_files)))
        self.log("Log incrementale attività: " + LOG_FILE)
        self.log("")

        total_files = 0
        modified_files = 0
        total_replacements = 0
        error_files = 0

        for file_path in self.selected_files:
            total_files += 1

            try:
                replacements = process_xml_file(
                    file_path=file_path,
                    replacement_text=replacement_text,
                    create_backup=create_backup
                )

                if replacements > 0:
                    modified_files += 1
                    total_replacements += replacements
                    self.log("[MODIFICATO] " + file_path + " | tag <Nm> modificati in <Dbtr>: " + str(replacements))
                else:
                    self.log("[NESSUN <Nm> IN <Dbtr>] " + file_path)

            except Exception as e:
                error_files += 1
                self.log("[ERRORE] " + file_path + " | " + str(e))

            self.update_stats(
                total_files=total_files,
                modified_files=modified_files,
                replacements=total_replacements,
                errors=error_files
            )

        self.log("")
        self.log("Elaborazione completata.")
        self.log("File analizzati: " + str(total_files))
        self.log("File modificati: " + str(modified_files))
        self.log("Sostituzioni totali: " + str(total_replacements))
        self.log("File con errore: " + str(error_files))

        messagebox.showinfo(
            "Elaborazione completata",
            "File analizzati: " + str(total_files) +
            "\nFile modificati: " + str(modified_files) +
            "\nSostituzioni totali: " + str(total_replacements) +
            "\nFile con errore: " + str(error_files)
        )


def main():
    app = XmlNmEditorApp()
    app.mainloop()


if __name__ == "__main__":
    main()