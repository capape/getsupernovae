"""Tabbed configuration dialog for application-wide settings."""

import tkinter as tk
from tkinter import messagebox, ttk

from app.config.snconfig import DEFAULT_API_URLS, load_api_urls, save_api_urls
from app.i18n import _


class ConfigurationDialog(tk.Toplevel):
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
        self.result = None
        self.entries: dict[str, ttk.Entry] = {}
        self.default_buttons: dict[str, ttk.Button] = {}
        self._build()

        self.grab_set()

    def _build(self) -> None:
        notebook = ttk.Notebook(self)
        notebook.grid(row=0, column=0, sticky="nsew", padx=10, pady=10)

        api_tab = ttk.Frame(notebook, padding=10)
        notebook.add(api_tab, text=_("3rd Party APIs"))
        api_tab.grid_columnconfigure(1, weight=1)

        current_urls = load_api_urls()
        for row, (name, label) in enumerate(self.URL_FIELDS):
            ttk.Label(api_tab, text=_(label)).grid(
                row=row, column=0, sticky=tk.W, padx=(0, 10), pady=5
            )
            entry = ttk.Entry(api_tab, width=65)
            entry.insert(0, current_urls[name])
            entry.grid(row=row, column=1, sticky="ew", pady=5)
            self.entries[name] = entry

            default_button = ttk.Button(
                api_tab,
                text=_("Default"),
                command=lambda url_name=name: self._set_default_url(url_name),
            )
            default_button.grid(row=row, column=2, padx=(8, 0), pady=5)
            self.default_buttons[name] = default_button

        buttons = ttk.Frame(self)
        buttons.grid(row=1, column=0, sticky=tk.E, padx=10, pady=(0, 10))
        ttk.Button(buttons, text=_("Save"), command=self._save).grid(
            row=0, column=0, padx=(0, 5)
        )
        ttk.Button(buttons, text=_("Cancel"), command=self.destroy).grid(row=0, column=1)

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
