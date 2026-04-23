"""Main application window for ZeroSlate."""

import customtkinter as ctk
from tkinter import messagebox
import tkinter as tk
import threading
import time
from typing import Optional, List

from core.drives import enumerate_drives, Drive, format_size
from core.wiper import Wiper, WipePattern, WipeProgress
from core.partition import create_partition, PartitionStyle, FileSystem
from ui.tooltip import Tooltip


class DriveCard(ctk.CTkFrame):
    """A card displaying drive information."""

    def __init__(self, parent, drive: Drive, on_select: callable, **kwargs):
        super().__init__(parent, **kwargs)
        self.drive = drive
        self.on_select = on_select
        self.selected = False

        self.configure(fg_color='#1a1a2e', corner_radius=8)

        # Make it look disabled if it's the system drive
        if drive.is_system:
            self.configure(fg_color='#2d1f1f')

        # Header row with drive name
        header = ctk.CTkFrame(self, fg_color='transparent')
        header.pack(fill='x', padx=15, pady=(15, 5))

        # Drive icon/type indicator
        icon = "💾" if not drive.is_removable else "🔌"
        if drive.is_system:
            icon = "🖥️"

        # Show drive letters prominently
        if drive.partitions:
            letters = " | ".join(drive.partitions)
            name_text = f"{icon} [{letters}] {drive.model}"
        else:
            name_text = f"{icon} [No Letter] {drive.model}"

        self.name_label = ctk.CTkLabel(
            header,
            text=name_text,
            font=ctk.CTkFont(size=14, weight="bold"),
            anchor='w'
        )
        self.name_label.pack(side='left')

        # System drive warning
        if drive.is_system:
            self.system_badge = ctk.CTkLabel(
                header,
                text="SYSTEM - PROTECTED",
                font=ctk.CTkFont(size=10, weight="bold"),
                fg_color='#8b0000',
                text_color='white',
                corner_radius=4,
                padx=8,
                pady=2
            )
            self.system_badge.pack(side='right')

        # Details
        details = ctk.CTkFrame(self, fg_color='transparent')
        details.pack(fill='x', padx=15, pady=(0, 15))

        # Size
        self.size_label = ctk.CTkLabel(
            details,
            text=f"Size: {drive.size_human}",
            font=ctk.CTkFont(size=12),
            text_color='gray',
            anchor='w'
        )
        self.size_label.pack(anchor='w')

        # Interface/Type
        type_text = f"Type: {drive.media_type} ({drive.interface})"
        self.type_label = ctk.CTkLabel(
            details,
            text=type_text,
            font=ctk.CTkFont(size=12),
            text_color='gray',
            anchor='w'
        )
        self.type_label.pack(anchor='w')

        # Partitions
        parts = drive.partitions if drive.partitions else ["No partitions"]
        self.parts_label = ctk.CTkLabel(
            details,
            text=f"Partitions: {', '.join(parts)}",
            font=ctk.CTkFont(size=12),
            text_color='gray',
            anchor='w'
        )
        self.parts_label.pack(anchor='w')

        # Serial (truncated)
        serial = drive.serial[:20] + "..." if len(drive.serial) > 20 else drive.serial
        self.serial_label = ctk.CTkLabel(
            details,
            text=f"Serial: {serial or 'N/A'}",
            font=ctk.CTkFont(size=11),
            text_color='#555',
            anchor='w'
        )
        self.serial_label.pack(anchor='w')

        # Physical path
        self.path_label = ctk.CTkLabel(
            details,
            text=f"Path: {drive.path}",
            font=ctk.CTkFont(size=11),
            text_color='#555',
            anchor='w'
        )
        self.path_label.pack(anchor='w')

        # Make clickable if not system drive
        if not drive.is_system:
            self.bind('<Button-1>', self._on_click)
            for child in self.winfo_children():
                child.bind('<Button-1>', self._on_click)
                for grandchild in child.winfo_children():
                    grandchild.bind('<Button-1>', self._on_click)
            self.configure(cursor='hand2')

    def _on_click(self, event=None):
        if not self.drive.is_system:
            self.on_select(self)

    def set_selected(self, selected: bool):
        self.selected = selected
        if selected:
            self.configure(fg_color='#1e3a5f', border_width=2, border_color='#00d4aa')
        else:
            self.configure(fg_color='#1a1a2e', border_width=0)


class ConfirmDialog(ctk.CTkToplevel):
    """Confirmation dialog that requires typing to confirm."""

    def __init__(self, parent, drive: Drive, wipe_pattern: WipePattern):
        super().__init__(parent)
        self.drive = drive
        self.confirmed = False

        self.title("⚠️ CONFIRM WIPE")
        self.geometry("500x450")
        self.resizable(False, False)

        # Make modal
        self.transient(parent)
        self.grab_set()

        # Center on parent
        self.update_idletasks()
        x = parent.winfo_x() + (parent.winfo_width() - 500) // 2
        y = parent.winfo_y() + (parent.winfo_height() - 400) // 2
        self.geometry(f"+{x}+{y}")

        # Warning header
        warning_frame = ctk.CTkFrame(self, fg_color='#8b0000')
        warning_frame.pack(fill='x', padx=20, pady=20)

        ctk.CTkLabel(
            warning_frame,
            text="⚠️ THIS ACTION IS IRREVERSIBLE ⚠️",
            font=ctk.CTkFont(size=16, weight="bold"),
            text_color='white'
        ).pack(pady=15)

        # Drive info
        info_frame = ctk.CTkFrame(self, fg_color='transparent')
        info_frame.pack(fill='x', padx=20, pady=10)

        ctk.CTkLabel(
            info_frame,
            text=f"You are about to completely destroy all data on:",
            font=ctk.CTkFont(size=12)
        ).pack(anchor='w')

        ctk.CTkLabel(
            info_frame,
            text=f"{drive.model}",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color='#ff6b6b'
        ).pack(anchor='w', pady=(5, 0))

        ctk.CTkLabel(
            info_frame,
            text=f"Size: {drive.size_human} | Path: {drive.path}",
            font=ctk.CTkFont(size=11),
            text_color='gray'
        ).pack(anchor='w')

        if drive.partitions:
            ctk.CTkLabel(
                info_frame,
                text=f"Partitions that will be destroyed: {', '.join(drive.partitions)}",
                font=ctk.CTkFont(size=11),
                text_color='#ff6b6b'
            ).pack(anchor='w', pady=(5, 0))

        # Confirmation input
        confirm_frame = ctk.CTkFrame(self, fg_color='transparent')
        confirm_frame.pack(fill='x', padx=20, pady=20)

        # Get first word of model for typing confirmation
        self.confirm_word = drive.model.split()[0].upper()

        ctk.CTkLabel(
            confirm_frame,
            text=f"Type '{self.confirm_word}' to confirm:",
            font=ctk.CTkFont(size=12)
        ).pack(anchor='w')

        self.confirm_entry = ctk.CTkEntry(
            confirm_frame,
            width=300,
            font=ctk.CTkFont(size=14)
        )
        self.confirm_entry.pack(anchor='w', pady=10)
        self.confirm_entry.bind('<KeyRelease>', self._check_input)
        self.confirm_entry.focus_set()

        # Buttons
        btn_frame = ctk.CTkFrame(self, fg_color='transparent')
        btn_frame.pack(fill='x', padx=20, pady=10)

        self.cancel_btn = ctk.CTkButton(
            btn_frame,
            text="Cancel",
            width=150,
            command=self._cancel
        )
        self.cancel_btn.pack(side='left')

        self.confirm_btn = ctk.CTkButton(
            btn_frame,
            text="WIPE DRIVE",
            width=150,
            fg_color='#8b0000',
            hover_color='#a52a2a',
            state='disabled',
            command=self._confirm
        )
        self.confirm_btn.pack(side='right')

    def _check_input(self, event=None):
        if self.confirm_entry.get().upper() == self.confirm_word:
            self.confirm_btn.configure(state='normal')
        else:
            self.confirm_btn.configure(state='disabled')

    def _cancel(self):
        self.confirmed = False
        self.destroy()

    def _confirm(self):
        self.confirmed = True
        self.destroy()


class ZeroSlateApp(ctk.CTk):
    """Main application window."""

    def __init__(self):
        super().__init__()

        self.title("ZeroSlate")
        self.geometry("700x800")
        self.minsize(600, 700)

        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.wiper = Wiper()
        self.selected_drive: Optional[Drive] = None
        self.drive_cards: List[DriveCard] = []
        self._thread: Optional[threading.Thread] = None
        self._preparing_timer: Optional[str] = None
        self._preparing_start: float = 0

        self._build_ui()
        self._refresh_drives()

    def _build_ui(self):
        """Build the UI components."""
        # Header
        header_frame = ctk.CTkFrame(self, fg_color="transparent")
        header_frame.pack(fill='x', padx=20, pady=(20, 10))

        ctk.CTkLabel(
            header_frame,
            text="ZeroSlate",
            font=ctk.CTkFont(size=28, weight="bold")
        ).pack(side='left')

        ctk.CTkLabel(
            header_frame,
            text="Forensic Drive Wiper",
            font=ctk.CTkFont(size=12),
            text_color='gray'
        ).pack(side='left', padx=(15, 0), pady=(8, 0))

        # Warning banner
        warning_frame = ctk.CTkFrame(self, fg_color='#3d2020')
        warning_frame.pack(fill='x', padx=20, pady=(0, 15))

        ctk.CTkLabel(
            warning_frame,
            text="⚠️ This tool permanently destroys data. Select carefully.",
            font=ctk.CTkFont(size=11),
            text_color='#ff9999'
        ).pack(pady=8)

        # Drive list section
        drives_label = ctk.CTkLabel(
            self,
            text="Select a drive to wipe:",
            font=ctk.CTkFont(size=14, weight="bold"),
            anchor='w'
        )
        drives_label.pack(fill='x', padx=20)

        self.refresh_btn = ctk.CTkButton(
            self,
            text="↻ Refresh",
            width=100,
            height=28,
            command=self._refresh_drives
        )
        self.refresh_btn.pack(anchor='e', padx=20, pady=(0, 10))

        # Scrollable drive list
        self.drives_frame = ctk.CTkScrollableFrame(self, height=300)
        self.drives_frame.pack(fill='both', expand=True, padx=20, pady=(0, 15))

        # Options section
        options_frame = ctk.CTkFrame(self)
        options_frame.pack(fill='x', padx=20, pady=(0, 15))

        ctk.CTkLabel(
            options_frame,
            text="Wipe Options",
            font=ctk.CTkFont(size=13, weight="bold")
        ).pack(anchor='w', padx=15, pady=(15, 10))

        # Pattern selection
        pattern_row = ctk.CTkFrame(options_frame, fg_color='transparent')
        pattern_row.pack(fill='x', padx=15, pady=5)

        ctk.CTkLabel(pattern_row, text="Pattern:", width=80, anchor='w').pack(side='left')

        self.pattern_var = ctk.StringVar(value="zeros")
        self.pattern_menu = ctk.CTkOptionMenu(
            pattern_row,
            values=["zeros", "ones", "random", "dod_3pass", "dod_7pass"],
            variable=self.pattern_var,
            width=200
        )
        self.pattern_menu.pack(side='left')

        pattern_info = ctk.CTkLabel(pattern_row, text="ⓘ", font=ctk.CTkFont(size=14), text_color='#00d4aa', cursor="hand2")
        pattern_info.pack(side='left', padx=10)
        Tooltip(pattern_info,
            "zeros: Writes 0x00 everywhere. Fast, good enough for most cases.\n\n"
            "ones: Writes 0xFF everywhere. Same as zeros, different bit pattern.\n\n"
            "random: Writes random data. Harder to recover but slower.\n\n"
            "dod_3pass: Department of Defense standard. 3 passes: zeros, ones, random. Very thorough.\n\n"
            "dod_7pass: DoD extended. 7 passes. Overkill for most, but forensically robust."
        )

        # Post-wipe partition option
        partition_row = ctk.CTkFrame(options_frame, fg_color='transparent')
        partition_row.pack(fill='x', padx=15, pady=5)

        self.partition_var = ctk.BooleanVar(value=True)
        self.partition_check = ctk.CTkCheckBox(
            partition_row,
            text="Create new partition after wipe",
            variable=self.partition_var,
            command=self._toggle_partition_options
        )
        self.partition_check.pack(side='left')

        # Partition options (nested)
        self.partition_options = ctk.CTkFrame(options_frame, fg_color='transparent')
        self.partition_options.pack(fill='x', padx=30, pady=5)

        fs_row = ctk.CTkFrame(self.partition_options, fg_color='transparent')
        fs_row.pack(fill='x', pady=2)

        ctk.CTkLabel(fs_row, text="File system:", width=80, anchor='w').pack(side='left')

        self.fs_var = ctk.StringVar(value="ntfs")
        self.fs_menu = ctk.CTkOptionMenu(
            fs_row,
            values=["ntfs", "fat32", "exfat"],
            variable=self.fs_var,
            width=120
        )
        self.fs_menu.pack(side='left')

        fs_info = ctk.CTkLabel(fs_row, text="ⓘ", font=ctk.CTkFont(size=14), text_color='#00d4aa', cursor="hand2")
        fs_info.pack(side='left', padx=10)
        Tooltip(fs_info,
            "NTFS: Windows standard. Supports large files, permissions, encryption. Best for Windows-only drives.\n\n"
            "exFAT: Works on Windows, Mac, and Linux. Good for USB drives you'll use everywhere. No file size limit.\n\n"
            "FAT32: Maximum compatibility (even old devices). But 4GB max file size, 32GB max drive size."
        )

        style_row = ctk.CTkFrame(self.partition_options, fg_color='transparent')
        style_row.pack(fill='x', pady=2)

        ctk.CTkLabel(style_row, text="Style:", width=80, anchor='w').pack(side='left')

        self.style_var = ctk.StringVar(value="gpt")
        self.style_menu = ctk.CTkOptionMenu(
            style_row,
            values=["gpt", "mbr"],
            variable=self.style_var,
            width=120
        )
        self.style_menu.pack(side='left')

        style_info = ctk.CTkLabel(style_row, text="ⓘ", font=ctk.CTkFont(size=14), text_color='#00d4aa', cursor="hand2")
        style_info.pack(side='left', padx=10)
        Tooltip(style_info,
            "GPT (recommended): Modern partition style. Supports drives >2TB, more partitions, more reliable.\n\n"
            "MBR: Old school. Use only if you need compatibility with ancient systems or BIOS-only computers."
        )

        label_row = ctk.CTkFrame(self.partition_options, fg_color='transparent')
        label_row.pack(fill='x', pady=2)

        ctk.CTkLabel(label_row, text="Label:", width=80, anchor='w').pack(side='left')

        self.label_entry = ctk.CTkEntry(label_row, width=120, placeholder_text="ZeroSlate")
        self.label_entry.pack(side='left')

        # Progress section (hidden initially)
        self.progress_frame = ctk.CTkFrame(self)

        self.progress_label = ctk.CTkLabel(
            self.progress_frame,
            text="Wiping...",
            font=ctk.CTkFont(size=12)
        )
        self.progress_label.pack(anchor='w', padx=15, pady=(15, 5))

        self.progress_bar = ctk.CTkProgressBar(self.progress_frame)
        self.progress_bar.pack(fill='x', padx=15, pady=5)
        self.progress_bar.set(0)

        self.progress_detail = ctk.CTkLabel(
            self.progress_frame,
            text="",
            font=ctk.CTkFont(size=11),
            text_color='gray'
        )
        self.progress_detail.pack(anchor='w', padx=15, pady=(0, 15))

        # Action buttons
        btn_frame = ctk.CTkFrame(self, fg_color="transparent")
        btn_frame.pack(fill='x', padx=20, pady=(0, 20))

        self.wipe_btn = ctk.CTkButton(
            btn_frame,
            text="WIPE SELECTED DRIVE",
            font=ctk.CTkFont(size=14, weight="bold"),
            height=50,
            fg_color='#8b0000',
            hover_color='#a52a2a',
            state='disabled',
            command=self._start_wipe
        )
        self.wipe_btn.pack(fill='x')

        # Selection info
        self.selection_label = ctk.CTkLabel(
            self,
            text="No drive selected",
            font=ctk.CTkFont(size=11),
            text_color='gray'
        )
        self.selection_label.pack(pady=(0, 10))

    def _refresh_drives(self):
        """Refresh the drive list."""
        # Clear existing
        for card in self.drive_cards:
            card.destroy()
        self.drive_cards.clear()
        self.selected_drive = None
        self._update_selection_ui()

        # Get drives
        drives = enumerate_drives()

        if not drives:
            ctk.CTkLabel(
                self.drives_frame,
                text="No drives found. Make sure you're running as administrator.",
                text_color='gray'
            ).pack(pady=20)
            return

        # Create cards
        for drive in drives:
            card = DriveCard(self.drives_frame, drive, self._on_drive_select)
            card.pack(fill='x', pady=5)
            self.drive_cards.append(card)

    def _on_drive_select(self, card: DriveCard):
        """Handle drive selection."""
        # Deselect all
        for c in self.drive_cards:
            c.set_selected(False)

        # Select this one
        card.set_selected(True)
        self.selected_drive = card.drive
        self._update_selection_ui()

    def _update_selection_ui(self):
        """Update UI based on selection."""
        if self.selected_drive:
            self.wipe_btn.configure(state='normal')
            self.selection_label.configure(
                text=f"Selected: {self.selected_drive.model} ({self.selected_drive.size_human})"
            )
        else:
            self.wipe_btn.configure(state='disabled')
            self.selection_label.configure(text="No drive selected")

    def _toggle_partition_options(self):
        """Show/hide partition options."""
        if self.partition_var.get():
            self.partition_options.pack(fill='x', padx=30, pady=5)
        else:
            self.partition_options.pack_forget()

    def _start_wipe(self):
        """Start the wipe process with confirmation."""
        if not self.selected_drive:
            return

        # Double check it's not the system drive
        if self.selected_drive.is_system:
            messagebox.showerror("Error", "Cannot wipe the system drive!")
            return

        # Get pattern
        pattern = WipePattern(self.pattern_var.get())

        # Show confirmation dialog
        dialog = ConfirmDialog(self, self.selected_drive, pattern)
        self.wait_window(dialog)

        if not dialog.confirmed:
            return

        # Disable UI
        self.wipe_btn.configure(state='disabled')
        self.refresh_btn.configure(state='disabled')

        # Show progress
        self.progress_frame.pack(fill='x', padx=20, pady=(0, 15), before=self.wipe_btn.master)
        self.progress_bar.set(0)
        self.progress_bar.configure(mode='indeterminate')
        self.progress_bar.start()
        self.progress_label.configure(text="Preparing drive (removing protected areas)...")

        # Estimate time based on drive size (conservative: assume ~20 MB/s + 20% buffer)
        size_mb = self.selected_drive.size / (1024 * 1024)
        est_seconds = (size_mb / 20) * 1.2  # 20 MB/s with 20% buffer
        est_mins = int(est_seconds // 60)
        est_secs = int(est_seconds % 60)
        self._estimated_time = f"{est_mins}:{est_secs:02d}"
        self.progress_detail.configure(text=f"Elapsed: 0:00  •  Estimated: ~{self._estimated_time}")

        # Start elapsed time ticker
        self._preparing_start = time.time()
        self._tick_preparing_time()

        # Start wipe thread
        self._thread = threading.Thread(
            target=self._do_wipe,
            args=(self.selected_drive, pattern),
            daemon=True
        )
        self._thread.start()

    def _tick_preparing_time(self):
        """Update elapsed time during the preparing phase."""
        # Only tick if we're still in indeterminate mode (preparing phase)
        if str(self.progress_bar.cget("mode")) == "indeterminate":
            elapsed = time.time() - self._preparing_start
            mins = int(elapsed // 60)
            secs = int(elapsed % 60)
            self.progress_detail.configure(text=f"Elapsed: {mins}:{secs:02d}  •  Estimated: ~{self._estimated_time}")
            # Schedule next tick
            self._preparing_timer = self.after(1000, self._tick_preparing_time)

    def _do_wipe(self, drive: Drive, pattern: WipePattern):
        """Perform the wipe in background."""
        def progress(p: WipeProgress):
            self.after(0, lambda: self._update_progress(p))

        success, message = self.wiper.wipe(drive, pattern, progress_callback=progress)

        # Handle post-wipe partition if requested
        if success and self.partition_var.get():
            self.after(0, lambda: self.progress_label.configure(text="Creating partition..."))

            fs = FileSystem(self.fs_var.get())
            style = PartitionStyle(self.style_var.get())
            label = self.label_entry.get() or "ZeroSlate"

            part_success, part_msg = create_partition(drive, style, fs, label)
            if not part_success:
                message += f"\n\nPartition creation failed: {part_msg}"

        self.after(0, lambda: self._wipe_complete(success, message))

    def _update_progress(self, p: WipeProgress):
        """Update progress display."""
        # Switch to determinate mode if needed (preparing phase done)
        if str(self.progress_bar.cget("mode")) == "indeterminate":
            self.progress_bar.stop()
            self.progress_bar.configure(mode='determinate')
            # Cancel the elapsed time ticker
            if self._preparing_timer:
                self.after_cancel(self._preparing_timer)
                self._preparing_timer = None

        self.progress_bar.set(p.percent / 100)
        self.progress_label.configure(text=f"Pass {p.current_pass}/{p.total_passes}: {p.pattern_name}")

        written = format_size(p.bytes_written)
        total = format_size(p.total_bytes)
        self.progress_detail.configure(text=f"{written} / {total} ({p.percent:.1f}%)")

    def _wipe_complete(self, success: bool, message: str):
        """Handle wipe completion."""
        self.progress_frame.pack_forget()

        # Re-enable UI
        self.wipe_btn.configure(state='normal')
        self.refresh_btn.configure(state='normal')

        # Refresh drive list
        self._refresh_drives()

        if success:
            messagebox.showinfo("Complete", f"Drive wiped successfully!\n\n{message}")
        else:
            messagebox.showerror("Failed", f"Wipe failed:\n\n{message}")


def run():
    """Run the application."""
    app = ZeroSlateApp()
    app.mainloop()
