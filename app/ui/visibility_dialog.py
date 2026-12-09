"""Visibility windows editor dialog.

Provides `VisibilityDialog` which extracts the inline editor from
`getsupernovae.on_add_visibility_window` into a testable component.
"""

# pylint: disable=duplicate-code  # Similar UI patterns to sites_dialog

import json
import os
import tkinter as tk
from tkinter import messagebox, ttk
from typing import Dict, Optional

import customtkinter as ctk

from app.config.snconfig import get_user_config_dir, load_visibility_windows
from app.config.ui_constants import THEME_COLORS
from app.i18n import _


class VisibilityDialog(ctk.CTkToplevel):
    """Dialog to view, add, edit and persist named visibility windows.

    Usage: dlg = VisibilityDialog(parent, visibility_windows_mapping, path=optional_path)
    After the dialog closes, `dlg.result` will be the effective mapping.
    """

    def __init__(self, parent, current: Dict[str, dict], path: Optional[str] = None):
        super().__init__(parent)
        self.parent = parent
        self.path = path
        self.title(_("Edit visibility windows"))
        self.geometry("1300x420")
        self.minsize(850, 360)

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=3)
        self.grid_columnconfigure(1, weight=1)

        self._effective_path = self._determine_path()
        self._current = self._load_current(current)
        try:
            self.transient(parent)
            self.grab_set()
        except (AttributeError, tk.TclError):
            pass

        self._build_ui()
        self._populate_tree()
        self.result = None

    def _determine_path(self):
        try:
            cfgdir = get_user_config_dir()
            os.makedirs(cfgdir, exist_ok=True)
            return (
                os.path.join(cfgdir, "visibility_windows.json") if self.path is None else self.path
            )
        except (OSError, IOError):
            return (
                os.path.join(os.path.dirname(__file__), "visibility_windows.json")
                if self.path is None
                else self.path
            )

    def _normalize(self, v):
        try:
            return {
                "min_alt": float(v.get("min_alt", 0.0)),
                "max_alt": float(v.get("max_alt", 90.0)),
                "min_az": float(v.get("min_az", 0.0)),
                "max_az": float(v.get("max_az", 360.0)),
            }
        except (ValueError, TypeError, KeyError, AttributeError):
            return {"min_alt": 0.0, "max_alt": 90.0, "min_az": 0.0, "max_az": 360.0}

    def _load_current(self, current):
        try:
            # if current is a path-like mapping, normalize; otherwise default
            items = current.items() if isinstance(current, dict) else {}
            loaded = {k: self._normalize(v) for k, v in items}
        except (AttributeError, TypeError, ValueError, KeyError):
            loaded = {}
        return loaded

    def _build_ui(self):
        frame_left = ctk.CTkFrame(self, fg_color="transparent")
        frame_left.grid(column=0, row=0, sticky="nsew", padx=8, pady=8)
        frame_left.grid_rowconfigure(0, weight=1)
        frame_left.grid_columnconfigure(0, weight=1)

        self.columns = ("name", "min_alt", "max_alt", "min_az", "max_az")
        try:
            style = ttk.Style()
            style.configure("VisTreeview.Treeview", rowheight=26)
            self.tree = ttk.Treeview(
                frame_left,
                columns=self.columns,
                show="headings",
                selectmode="browse",
                style="VisTreeview.Treeview",
                height=12,
            )
        except (AttributeError, tk.TclError):
            self.tree = ttk.Treeview(
                frame_left, columns=self.columns, show="headings", selectmode="browse", height=12
            )
        for col in self.columns:
            self.tree.heading(col, text=col.capitalize())
            self.tree.column(col, width=100, anchor=tk.CENTER)

        vsb = ctk.CTkScrollbar(frame_left, orientation="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.grid(column=0, row=0, sticky="nsew")
        vsb.grid(column=1, row=0, sticky="ns")

        frame_right = ctk.CTkFrame(self, fg_color="transparent")
        frame_right.grid(column=1, row=0, sticky="ne", padx=8, pady=8)

        ctk.CTkLabel(frame_right, text=_("Name:")).grid(
            column=0, row=0, sticky=tk.E, padx=5, pady=5
        )
        self.name_var = tk.StringVar()
        ctk.CTkEntry(frame_right, textvariable=self.name_var, width=220).grid(
            column=1, row=0, padx=5, pady=5
        )

        ctk.CTkLabel(frame_right, text=_("Min Alt (deg):")).grid(
            column=0, row=1, sticky=tk.E, padx=5, pady=5
        )
        self.min_alt_var = tk.StringVar()
        ctk.CTkEntry(frame_right, textvariable=self.min_alt_var, width=160).grid(
            column=1, row=1, padx=5, pady=5
        )

        ctk.CTkLabel(frame_right, text=_("Max Alt (deg):")).grid(
            column=0, row=2, sticky=tk.E, padx=5, pady=5
        )
        self.max_alt_var = tk.StringVar()
        ctk.CTkEntry(frame_right, textvariable=self.max_alt_var, width=160).grid(
            column=1, row=2, padx=5, pady=5
        )

        ctk.CTkLabel(frame_right, text=_("Min Az (deg):")).grid(
            column=0, row=3, sticky=tk.E, padx=5, pady=5
        )
        self.min_az_var = tk.StringVar()
        ctk.CTkEntry(frame_right, textvariable=self.min_az_var, width=160).grid(
            column=1, row=3, padx=5, pady=5
        )

        ctk.CTkLabel(frame_right, text=_("Max Az (deg):")).grid(
            column=0, row=4, sticky=tk.E, padx=5, pady=5
        )
        self.max_az_var = tk.StringVar()
        ctk.CTkEntry(frame_right, textvariable=self.max_az_var, width=160).grid(
            column=1, row=4, padx=5, pady=5
        )

        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.grid(column=0, row=1, columnspan=2, sticky="ew", padx=8, pady=8)

        self._selected_name = {"value": None}

        self.tree.bind("<<TreeviewSelect>>", lambda ev=None: self._on_select())

        save_btn = ctk.CTkButton(btn_frame, text=_("Save"), command=self._on_save)
        save_btn.grid(column=0, row=0, sticky="w", padx=6)
        delete_btn = ctk.CTkButton(btn_frame, text=_("Delete"), command=self._on_delete)
        delete_btn.grid(column=1, row=0, padx=6)
        close_btn = ctk.CTkButton(btn_frame, text=_("Close"), command=self._on_close)
        close_btn.grid(column=2, row=0, sticky="e", padx=6)

        self._configure_tree_style()

    def _configure_tree_style(self) -> None:
        """Match the retained Treeview to the current CustomTkinter appearance."""
        dark_mode_var = getattr(self.parent, "dark_mode", None)
        dark_mode = bool(dark_mode_var and dark_mode_var.get())
        tree_bg = THEME_COLORS.DARK_TREE_BG if dark_mode else THEME_COLORS.LIGHT_TREE_BG
        foreground = THEME_COLORS.DARK_FG if dark_mode else THEME_COLORS.LIGHT_FG
        background = THEME_COLORS.DARK_BG if dark_mode else THEME_COLORS.LIGHT_BG
        selection = THEME_COLORS.DARK_SELECTION if dark_mode else THEME_COLORS.LIGHT_SELECTION
        style = ttk.Style(self)
        style.configure(
            "VisTreeview.Treeview",
            background=tree_bg,
            fieldbackground=tree_bg,
            foreground=foreground,
            rowheight=26,
        )
        style.configure("VisTreeview.Treeview.Heading", background=background, foreground=foreground)
        style.map("VisTreeview.Treeview", background=[("selected", selection)])

    def _populate_tree(self):
        self.tree.delete(*self.tree.get_children())
        for nm, info in sorted(self._current.items(), key=lambda kv: kv[0].lower()):
            try:
                ma = float(info.get("min_alt", 0.0))
                xa = float(info.get("max_alt", 90.0))
                mz = float(info.get("min_az", 0.0))
                xz = float(info.get("max_az", 360.0))
                self.tree.insert(
                    "", "end", values=(nm, f"{ma:.1f}", f"{xa:.1f}", f"{mz:.1f}", f"{xz:.1f}")
                )
            except (ValueError, TypeError, KeyError, AttributeError):
                self.tree.insert("", "end", values=(nm, "", "", "", ""))

    def _persist_current(self):
        normalized = {
            k: {
                "min_alt": float(v.get("min_alt", 0.0)),
                "max_alt": float(v.get("max_alt", 90.0)),
                "min_az": float(v.get("min_az", 0.0)),
                "max_az": float(v.get("max_az", 360.0)),
            }
            for k, v in self._current.items()
        }
        try:
            cfg_dir = get_user_config_dir()
            os.makedirs(cfg_dir, exist_ok=True)
            user_path = os.path.join(cfg_dir, "visibility_windows.json")
            with open(user_path, "w", encoding="utf-8") as fh:
                json.dump(normalized, fh, indent=2)
        except (OSError, IOError, TypeError):
            try:
                with open(self._effective_path, "w", encoding="utf-8") as fh:
                    json.dump(normalized, fh, indent=2)
            except (OSError, IOError, TypeError):
                pass

    def _on_select(self):
        sel = self.tree.selection()
        if not sel:
            self._selected_name["value"] = None
            return
        vals = self.tree.item(sel[0], "values")
        if not vals:
            self._selected_name["value"] = None
            return
        nm, mina, maxa, minz, maxz = vals
        self._selected_name["value"] = nm
        self.name_var.set(nm)
        self.min_alt_var.set(str(mina))
        self.max_alt_var.set(str(maxa))
        self.min_az_var.set(str(minz))
        self.max_az_var.set(str(maxz))

    def _on_save(self):
        nm = self.name_var.get().strip()
        if not nm:
            messagebox.showerror(_("Error"), _("Name is required"), parent=self)
            return
        try:
            mina = float(self.min_alt_var.get())
            maxa = float(self.max_alt_var.get())
            minz = float(self.min_az_var.get())
            maxz = float(self.max_az_var.get())
        except (ValueError, TypeError) as e:
            messagebox.showerror(
                _("Error"), _("Invalid numeric input: {e}").format(e=e), parent=self
            )
            return

        old = self._selected_name["value"]
        if nm in self._current and old is not None and nm != old:
            if not messagebox.askyesno(
                _("Overwrite"),
                _("Window '{nm}' already exists. Overwrite?").format(nm=nm),
                parent=self,
            ):
                return

        if old and old != nm and old in self._current:
            try:
                del self._current[old]
            except (KeyError, TypeError):
                pass

        self._current[nm] = {"min_alt": mina, "max_alt": maxa, "min_az": minz, "max_az": maxz}
        try:
            self._persist_current()
            load_visibility_windows()
        except (OSError, IOError, TypeError) as e:
            messagebox.showerror(
                _("Error"), _("Failed to save visibility windows: {e}").format(e=e), parent=self
            )
            return

        self._populate_tree()
        # set result for caller
        self.result = self._current

    def _on_add(self):
        nm = self.name_var.get().strip()
        if not nm:
            messagebox.showerror(_("Invalid input"), _("Name is required."), parent=self)
            return
        try:
            mina = float(self.min_alt_var.get())
            maxa = float(self.max_alt_var.get())
            minz = float(self.min_az_var.get())
            maxz = float(self.max_az_var.get())
        except (ValueError, TypeError):
            messagebox.showerror(
                _("Invalid input"), _("Numeric fields must be valid numbers."), parent=self
            )
            return
        if nm in self._current:
            messagebox.showerror(
                _("Invalid input"), _("A window with that name already exists."), parent=self
            )
            return
        self._current[nm] = {"min_alt": mina, "max_alt": maxa, "min_az": minz, "max_az": maxz}
        try:
            self._persist_current()
        except (OSError, IOError, TypeError) as e:
            messagebox.showerror(
                _("Error"), _("Failed to add window: {e}").format(e=e), parent=self
            )
            return
        self._populate_tree()
        self.result = self._current

    def _on_delete(self):
        nm = self._selected_name["value"]
        if not nm:
            return
        if not messagebox.askyesno(
            _("Delete"), _("Delete visibility window '{nm}'?").format(nm=nm), parent=self
        ):
            return
        try:
            if nm in self._current:
                del self._current[nm]
            self._persist_current()
        except (KeyError, TypeError, OSError, IOError) as e:
            messagebox.showerror(
                _("Error"), _("Failed to delete window: {e}").format(e=e), parent=self
            )
            return
        self._populate_tree()
        self.result = self._current

    def _on_close(self):
        self.destroy()
