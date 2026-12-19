"""Modal calendar and 24-hour time picker for observation filters."""

import calendar
from datetime import date
import tkinter as tk
from typing import Any, Optional, Tuple

import customtkinter as ctk

from app.i18n import _


class DateTimePickerDialog(ctk.CTkToplevel):
    """Let the user select an observation date and a 24-hour start time."""

    def __init__(
        self, parent: Any, initial_date: date, initial_time: str
    ) -> None:
        super().__init__(parent)
        self.title(_("Select date and time"))
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.protocol("WM_DELETE_WINDOW", self.cancel)

        self.result: Optional[Tuple[str, str]] = None
        self.selected_date = initial_date
        self.displayed_year = initial_date.year
        self.displayed_month = initial_date.month
        hour, minute = initial_time.split(":")[:2]

        content = ctk.CTkFrame(self, fg_color="transparent")
        content.grid(row=0, column=0, padx=14, pady=14, sticky="nsew")
        for column in range(7):
            content.grid_columnconfigure(column, weight=1)

        month_header = ctk.CTkFrame(content, fg_color="transparent")
        month_header.grid(row=0, column=0, columnspan=7, sticky="ew", pady=(0, 8))
        month_header.grid_columnconfigure(1, weight=1)
        ctk.CTkButton(
            month_header, text="<", width=34, command=lambda: self._shift_month(-1)
        ).grid(row=0, column=0, padx=(0, 6))
        self.month_label = ctk.CTkLabel(month_header, text="")
        self.month_label.grid(row=0, column=1)
        ctk.CTkButton(
            month_header, text=">", width=34, command=lambda: self._shift_month(1)
        ).grid(row=0, column=2, padx=(6, 0))

        self.calendar_frame = ctk.CTkFrame(content, fg_color="transparent")
        self.calendar_frame.grid(row=1, column=0, columnspan=7, sticky="ew")
        for column in range(7):
            self.calendar_frame.grid_columnconfigure(column, weight=1)

        ctk.CTkLabel(content, text=_("Time (24-hour):")).grid(
            row=2, column=0, columnspan=7, sticky="w", pady=(12, 4)
        )
        self.hour_var = tk.StringVar(master=self, value=hour)
        self.minute_var = tk.StringVar(master=self, value=minute)
        ctk.CTkOptionMenu(
            content,
            values=[f"{value:02d}" for value in range(24)],
            variable=self.hour_var,
            width=90,
        ).grid(row=3, column=0, columnspan=3, sticky="ew", padx=(0, 4))
        ctk.CTkLabel(content, text=":").grid(row=3, column=3)
        self.minute_menu = ctk.CTkOptionMenu(
            content,
            values=[f"{value:02d}" for value in range(0, 60, 5)],
            variable=self.minute_var,
            width=90,
        )
        self.minute_menu.grid(
            row=3, column=4, columnspan=3, sticky="ew", padx=(4, 0)
        )

        actions = ctk.CTkFrame(content, fg_color="transparent")
        actions.grid(row=4, column=0, columnspan=7, sticky="e", pady=(14, 0))
        ctk.CTkButton(actions, text=_("Cancel"), command=self.cancel).grid(
            row=0, column=0, padx=(0, 8)
        )
        ctk.CTkButton(actions, text=_("Apply"), command=self.apply).grid(
            row=0, column=1
        )

        self._render_calendar()
        self.grab_set()

    def _render_calendar(self) -> None:
        self.month_label.configure(
            text=f"{self.displayed_year:04d}-{self.displayed_month:02d}"
        )
        for child in self.calendar_frame.winfo_children():
            child.destroy()

        weekdays = (
            _("Mon"),
            _("Tue"),
            _("Wed"),
            _("Thu"),
            _("Fri"),
            _("Sat"),
            _("Sun"),
        )
        for column, weekday in enumerate(weekdays):
            ctk.CTkLabel(
                self.calendar_frame, text=weekday, width=34
            ).grid(row=0, column=column, padx=1, pady=2)

        month_weeks = calendar.Calendar(firstweekday=calendar.MONDAY).monthdayscalendar(
            self.displayed_year, self.displayed_month
        )
        for row, week in enumerate(month_weeks, start=1):
            for column, day_number in enumerate(week):
                if day_number == 0:
                    ctk.CTkLabel(self.calendar_frame, text="", width=34).grid(
                        row=row, column=column, padx=1, pady=1
                    )
                    continue
                day = date(self.displayed_year, self.displayed_month, day_number)
                selected = day == self.selected_date
                ctk.CTkButton(
                    self.calendar_frame,
                    text=str(day_number),
                    width=34,
                    height=30,
                    fg_color=("gray75", "gray25") if selected else "transparent",
                    text_color=("gray10", "gray90"),
                    command=lambda selected_day=day: self._select_day(selected_day),
                ).grid(row=row, column=column, padx=1, pady=1)

    def _select_day(self, selected_date: date) -> None:
        self.selected_date = selected_date
        self._render_calendar()

    def _shift_month(self, offset: int) -> None:
        month_index = self.displayed_year * 12 + self.displayed_month - 1 + offset
        self.displayed_year, zero_based_month = divmod(month_index, 12)
        self.displayed_month = zero_based_month + 1
        self._render_calendar()

    def apply(self) -> None:
        """Return the chosen date and time and close the dialog."""
        self.result = (
            self.selected_date.isoformat(),
            f"{int(self.hour_var.get()):02d}:{int(self.minute_var.get()):02d}",
        )
        self.destroy()

    def cancel(self) -> None:
        """Close the dialog without changing the selected values."""
        self.result = None
        self.destroy()
