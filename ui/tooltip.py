"""Tooltip widget for CustomTkinter."""

import customtkinter as ctk


class Tooltip:
    """Hover tooltip for any widget."""

    def __init__(self, widget, text: str, delay: int = 400):
        self.widget = widget
        self.text = text
        self.delay = delay
        self.tooltip_window = None
        self.scheduled_id = None

        widget.bind('<Enter>', self._schedule_show)
        widget.bind('<Leave>', self._hide)
        widget.bind('<Button-1>', self._hide)

    def _schedule_show(self, event=None):
        """Schedule tooltip to show after delay."""
        self._cancel_scheduled()
        self.scheduled_id = self.widget.after(self.delay, self._show)

    def _cancel_scheduled(self):
        """Cancel any scheduled tooltip."""
        if self.scheduled_id:
            self.widget.after_cancel(self.scheduled_id)
            self.scheduled_id = None

    def _show(self, event=None):
        """Show the tooltip."""
        if self.tooltip_window:
            return

        # Get widget position
        x = self.widget.winfo_rootx() + 20
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 5

        # Create tooltip window
        self.tooltip_window = tw = ctk.CTkToplevel(self.widget)
        tw.wm_overrideredirect(True)  # No window decorations
        tw.wm_attributes('-topmost', True)

        # Tooltip frame with border effect
        frame = ctk.CTkFrame(
            tw,
            fg_color='#1a1a2e',
            border_width=1,
            border_color='#00d4aa',
            corner_radius=6
        )
        frame.pack(fill='both', expand=True)

        # Tooltip text
        label = ctk.CTkLabel(
            frame,
            text=self.text,
            font=ctk.CTkFont(size=11),
            text_color='#e0e0e0',
            wraplength=300,
            justify='left',
            padx=10,
            pady=8
        )
        label.pack()

        # Position tooltip
        tw.update_idletasks()

        # Make sure tooltip doesn't go off screen
        screen_width = tw.winfo_screenwidth()
        screen_height = tw.winfo_screenheight()
        tw_width = tw.winfo_width()
        tw_height = tw.winfo_height()

        if x + tw_width > screen_width:
            x = screen_width - tw_width - 10
        if y + tw_height > screen_height:
            y = self.widget.winfo_rooty() - tw_height - 5

        tw.wm_geometry(f'+{x}+{y}')

    def _hide(self, event=None):
        """Hide the tooltip."""
        self._cancel_scheduled()
        if self.tooltip_window:
            self.tooltip_window.destroy()
            self.tooltip_window = None

    def update_text(self, text: str):
        """Update tooltip text."""
        self.text = text
