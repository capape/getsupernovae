"""Configuration dialog for application-wide settings."""

import tkinter as tk
from tkinter import messagebox
from typing import Any

import customtkinter as ctk

from app.config.snconfig import DEFAULT_API_URLS, load_api_urls, save_api_urls
from app.i18n import _


class ConfigurationDialog(ctk.CTkToplevel):
    """Dialog for configuring third-party API endpoints."""

    URL_FIELDS = (
        ("rochester", "Rochester active supernovae URL"),
        ("simbad", "SIMBAD query URL"),
        ("tns", "TNS object URL"),
        ("gaia", "Gaia Archive TAP URL"),
    )

    def __init__(self, parent: tk.Tk):
        super().__init__(parent)
        self.title(_("Configuration"))
        self.transient(parent)
        self.geometry("850x340")
        self.minsize(700, 300)
        self.result = None
        self.entries: dict[str, Any] = {}
        self.default_buttons: dict[str, Any] = {}
        self._build()

        self.grab_set()

    def _build(self) -> None:
        api_tab = ctk.CTkFrame(self, fg_color="transparent")
        api_tab.grid(row=0, column=0, sticky="nsew", padx=20, pady=16)
        api_tab.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            api_tab,
            text=_("3rd Party APIs"),
            font=ctk.CTkFont(size=18, weight="bold"),
        ).grid(row=0, column=0, columnspan=3, sticky=tk.W, pady=(0, 12))

        current_urls = load_api_urls()
        for row, (name, label) in enumerate(self.URL_FIELDS, start=1):
            ctk.CTkLabel(api_tab, text=_(label)).grid(
                row=row, column=0, sticky=tk.W, padx=(0, 14), pady=6
            )
            entry = ctk.CTkEntry(api_tab, width=500)
            entry.insert(0, current_urls[name])
            entry.grid(row=row, column=1, sticky="ew", pady=6)
            self.entries[name] = entry

            default_button = ctk.CTkButton(
                api_tab,
                text=_("Default"),
                command=lambda url_name=name: self._set_default_url(url_name),
                width=90,
            )
            default_button.grid(row=row, column=2, padx=(12, 0), pady=6)
            self.default_buttons[name] = default_button

        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.grid(row=1, column=0, sticky=tk.E, padx=20, pady=(0, 16))
        ctk.CTkButton(buttons, text=_("Save"), command=self._save, width=100).grid(
            row=0, column=0, padx=(0, 8)
        )
        ctk.CTkButton(buttons, text=_("Cancel"), command=self.destroy, width=100).grid(
            row=0, column=1
        )

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)
        self.resizable(True, False)

    def _set_default_url(self, name: str) -> None:
        """Restore one URL field to its built-in default."""
        entry = self.entries[name]
        entry.delete(0, tk.END)
        entry.insert(0, DEFAULT_API_URLS[name])

    def _save(self) -> None:
        urls = {name: entry.get().strip() for name, entry in self.entries.items()}
        try:
            save_api_urls(urls)
        except (OSError, ValueError) as error:
            messagebox.showerror(
                _("Configuration error"),
                _("Could not save API configuration: {error}").format(error=error),
                parent=self,
            )
            return

        self.result = urls
        self.destroy()
