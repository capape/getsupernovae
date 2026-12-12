"""Configuration dialog for application-wide settings."""

import tkinter as tk
from tkinter import messagebox
from typing import Any

import customtkinter as ctk

from app.config.snconfig import (
    DEFAULT_API_URLS,
    load_api_urls,
    load_equipment_profiles,
    load_pdf_settings,
    save_api_urls,
    save_equipment_profiles,
    save_pdf_settings,
)
from app.i18n import _
from app.models.equipment_profile import EquipmentProfile


class ConfigurationDialog(ctk.CTkToplevel):
    """Dialog for application APIs and telescope-camera profiles."""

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
        self.geometry("900x560")
        self.minsize(760, 500)
        self.result = None
        self.equipment_profiles_result: list[EquipmentProfile] | None = None
        self.pdf_settings_result: dict[str, float] | None = None
        self.entries: dict[str, Any] = {}
        self.default_buttons: dict[str, Any] = {}
        self.profile_fields: dict[str, Any] = {}
        self.pdf_sky_chart_fov_entry: Any = None
        self.profiles = {profile.name: profile for profile in load_equipment_profiles()}
        self._build()

        self.grab_set()

    def _build(self) -> None:
        self.tabs = ctk.CTkTabview(self)
        self.tabs.grid(row=0, column=0, sticky="nsew", padx=20, pady=16)
        api_tab = self.tabs.add(_("3rd Party APIs"))
        pdf_tab = self.tabs.add(_("PDF"))
        equipment_tab = self.tabs.add(_("Equipment"))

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

        self._build_pdf_tab(pdf_tab)
        self._build_equipment_tab(equipment_tab)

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

    def _build_pdf_tab(self, tab: Any) -> None:
        """Build PDF export settings."""
        tab.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            tab,
            text=_("SkyChart field of view (arcminutes, square)"),
        ).grid(row=0, column=0, sticky=tk.W, padx=8, pady=8)
        self.pdf_sky_chart_fov_entry = ctk.CTkEntry(tab, width=180)
        self.pdf_sky_chart_fov_entry.insert(
            0, str(load_pdf_settings()["sky_chart_fov_arcmin"])
        )
        self.pdf_sky_chart_fov_entry.grid(
            row=0, column=1, sticky=tk.W, padx=8, pady=8
        )

    def _build_equipment_tab(self, tab: Any) -> None:
        """Build profile selection and telescope-camera fields."""
        tab.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(
            tab,
            text=_("Equipment profiles pair one telescope with one camera."),
            anchor=tk.W,
        ).grid(row=0, column=0, columnspan=4, sticky=tk.W, padx=8, pady=(8, 12))

        ctk.CTkLabel(tab, text=_("Existing profile:")).grid(
            row=1, column=0, sticky=tk.W, padx=8, pady=5
        )
        self.profile_selector = ctk.CTkComboBox(
            tab,
            values=[""] + sorted(self.profiles),
            command=self._load_selected_profile,
            width=250,
        )
        self.profile_selector.grid(
            row=1, column=1, columnspan=2, sticky="ew", padx=8, pady=5
        )
        self.profile_selector.set("")
        ctk.CTkButton(
            tab, text=_("New"), command=self._new_profile, width=90
        ).grid(row=1, column=3, padx=8, pady=5)

        fields = (
            ("name", _("Profile name")),
            ("telescope_name", _("Telescope name")),
            ("aperture_mm", _("Aperture (mm)")),
            ("focal_length_mm", _("Focal length (mm)")),
            ("camera_name", _("Camera name")),
            ("pixel_size_um", _("Pixel size (µm)")),
            ("sensor_width_px", _("Sensor width (pixels)")),
            ("sensor_height_px", _("Sensor height (pixels)")),
        )
        for index, (field_name, label) in enumerate(fields):
            row = 2 + index // 2
            column = (index % 2) * 2
            ctk.CTkLabel(tab, text=_(label)).grid(
                row=row, column=column, sticky=tk.W, padx=8, pady=(8, 2)
            )
            entry = ctk.CTkEntry(tab)
            entry.grid(
                row=row,
                column=column + 1,
                sticky="ew",
                padx=8,
                pady=(8, 2),
            )
            self.profile_fields[field_name] = entry

        self.profile_fov_label = ctk.CTkLabel(tab, text=_("FOV: —"), anchor=tk.W)
        self.profile_fov_label.grid(
            row=6, column=0, columnspan=4, sticky=tk.W, padx=8, pady=(12, 4)
        )
        ctk.CTkButton(
            tab,
            text=_("Add / Update profile"),
            command=self._save_profile,
            width=170,
        ).grid(row=7, column=2, padx=8, pady=12, sticky=tk.E)
        ctk.CTkButton(
            tab,
            text=_("Delete profile"),
            command=self._delete_profile,
            width=130,
        ).grid(row=7, column=3, padx=8, pady=12, sticky=tk.E)

    def _read_profile(self) -> EquipmentProfile:
        """Build and validate a profile from the currently entered values."""
        values = {name: entry.get().strip() for name, entry in self.profile_fields.items()}
        return EquipmentProfile(
            name=values["name"],
            telescope_name=values["telescope_name"],
            aperture_mm=float(values["aperture_mm"]),
            focal_length_mm=float(values["focal_length_mm"]),
            camera_name=values["camera_name"],
            pixel_size_um=float(values["pixel_size_um"]),
            sensor_width_px=int(values["sensor_width_px"]),
            sensor_height_px=int(values["sensor_height_px"]),
        )

    def _save_profile(self) -> None:
        """Add or replace a validated equipment profile."""
        try:
            profile = self._read_profile()
        except (TypeError, ValueError) as error:
            messagebox.showerror(
                _("Invalid equipment profile"),
                _("Check the profile fields: {error}").format(error=error),
                parent=self,
            )
            return

        existing_name = next(
            (
                name
                for name in self.profiles
                if name.casefold() == profile.name.casefold()
            ),
            None,
        )
        if existing_name is not None:
            del self.profiles[existing_name]
        self.profiles[profile.name] = profile
        self.profile_selector.configure(values=[""] + sorted(self.profiles))
        self.profile_selector.set(profile.name)
        self._show_profile_fov(profile)

    def _load_selected_profile(self, name: str) -> None:
        """Populate fields for the selected profile."""
        profile = self.profiles.get(name)
        if profile is None:
            return
        for field_name, entry in self.profile_fields.items():
            entry.delete(0, tk.END)
            entry.insert(0, str(getattr(profile, field_name)))
        self._show_profile_fov(profile)

    def _show_profile_fov(self, profile: EquipmentProfile) -> None:
        """Display the profile's horizontal and vertical field of view."""
        width, height = profile.field_of_view_degrees()
        self.profile_fov_label.configure(
            text=_("FOV: {width:.2f}′ × {height:.2f}′").format(
                width=width * 60, height=height * 60
            )
        )

    def _new_profile(self) -> None:
        """Clear profile fields to start a new pairing."""
        self.profile_selector.set("")
        for entry in self.profile_fields.values():
            entry.delete(0, tk.END)
        self.profile_fov_label.configure(text=_("FOV: —"))

    def _delete_profile(self) -> None:
        """Delete the selected profile from the pending configuration."""
        name = self.profile_selector.get()
        if name not in self.profiles:
            return
        del self.profiles[name]
        self.profile_selector.configure(values=[""] + sorted(self.profiles))
        self._new_profile()

    def _set_default_url(self, name: str) -> None:
        """Restore one URL field to its built-in default."""
        entry = self.entries[name]
        entry.delete(0, tk.END)
        entry.insert(0, DEFAULT_API_URLS[name])

    def _save(self) -> None:
        urls = {name: entry.get().strip() for name, entry in self.entries.items()}
        try:
            pdf_settings = {
                "sky_chart_fov_arcmin": float(
                    self.pdf_sky_chart_fov_entry.get().strip()
                )
            }
            save_pdf_settings(pdf_settings)
            save_api_urls(urls)
            profiles = list(self.profiles.values())
            save_equipment_profiles(profiles)
        except (OSError, ValueError) as error:
            messagebox.showerror(
                _("Configuration error"),
                _("Could not save configuration: {error}").format(error=error),
                parent=self,
            )
            return

        self.result = urls
        self.equipment_profiles_result = profiles
        self.pdf_settings_result = pdf_settings
        self.destroy()
