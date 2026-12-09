import tkinter as tk
from tkinter import ttk

import customtkinter as ctk

from app.ui.visibility_dialog import VisibilityDialog


def test_visibility_dialog_uses_ctk_controls_and_keeps_treeview(tmp_path):
    root = tk.Tk()
    root.withdraw()
    dialog = None

    try:
        dialog = VisibilityDialog(
            root,
            {"Night": {"min_alt": 20, "max_alt": 80, "min_az": 0, "max_az": 360}},
            path=str(tmp_path / "visibility.json"),
        )

        assert isinstance(dialog, ctk.CTkToplevel)
        assert isinstance(dialog.tree, ttk.Treeview)
        assert len(dialog.tree.get_children()) == 1
        assert sum(
            isinstance(widget, ctk.CTkEntry)
            for frame in dialog.winfo_children()
            for widget in frame.winfo_children()
        ) == 5
    finally:
        if dialog is not None:
            dialog.destroy()
        root.destroy()
