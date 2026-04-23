"""Disk wiping engine for ZeroSlate."""

import os
import ctypes
import subprocess
from typing import Callable, Optional, List
from enum import Enum
from dataclasses import dataclass

from core.drives import Drive

# Hide console windows
SUBPROCESS_FLAGS = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0

# Windows API constants
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3
INVALID_HANDLE_VALUE = -1
FSCTL_LOCK_VOLUME = 0x00090018
FSCTL_UNLOCK_VOLUME = 0x0009001C
FSCTL_DISMOUNT_VOLUME = 0x00090020

# Chunk size for writing (1MB)
CHUNK_SIZE = 1024 * 1024


class WipePattern(Enum):
    """Wipe patterns available."""
    ZEROS = "zeros"           # All zeros (0x00)
    ONES = "ones"             # All ones (0xFF)
    RANDOM = "random"         # Random data
    DOD_3PASS = "dod_3pass"   # DoD 5220.22-M (3 pass)
    DOD_7PASS = "dod_7pass"   # DoD 5220.22-M ECE (7 pass)


@dataclass
class WipeProgress:
    """Progress information during wipe."""
    current_pass: int
    total_passes: int
    bytes_written: int
    total_bytes: int
    pattern_name: str

    @property
    def percent(self) -> float:
        if self.total_bytes == 0:
            return 0
        # Account for multiple passes
        pass_progress = self.bytes_written / self.total_bytes
        overall = ((self.current_pass - 1) + pass_progress) / self.total_passes
        return overall * 100


class Wiper:
    """Handles secure disk wiping."""

    def __init__(self):
        self.cancelled = False
        self._handle = None

    def cancel(self):
        """Cancel the current wipe operation."""
        self.cancelled = True

    def _get_pass_patterns(self, pattern: WipePattern) -> List[tuple]:
        """Get the byte patterns for each pass."""
        if pattern == WipePattern.ZEROS:
            return [("Zeros", b'\x00')]
        elif pattern == WipePattern.ONES:
            return [("Ones", b'\xFF')]
        elif pattern == WipePattern.RANDOM:
            return [("Random", None)]  # None = generate random
        elif pattern == WipePattern.DOD_3PASS:
            return [
                ("Pass 1: Zeros", b'\x00'),
                ("Pass 2: Ones", b'\xFF'),
                ("Pass 3: Random", None),
            ]
        elif pattern == WipePattern.DOD_7PASS:
            return [
                ("Pass 1: Zeros", b'\x00'),
                ("Pass 2: Ones", b'\xFF'),
                ("Pass 3: Random", None),
                ("Pass 4: Zeros", b'\x00'),
                ("Pass 5: Ones", b'\xFF'),
                ("Pass 6: Random", None),
                ("Pass 7: Random", None),
            ]
        return [("Zeros", b'\x00')]

    def _make_chunk(self, pattern_byte: Optional[bytes], size: int) -> bytes:
        """Create a chunk of data with the given pattern."""
        if pattern_byte is None:
            # Random data
            return os.urandom(size)
        else:
            return pattern_byte * size

    def _dismount_volumes(self, drive: Drive) -> bool:
        """Dismount all volumes on the drive so we can write to it."""
        try:
            # Use diskpart to clean the disk - this removes all partitions
            # including protected/hidden ones like fake CD drives
            # 'clean all' writes zeros to every sector, nuking protected areas
            script = f'''
select disk {drive.index}
clean all
'''
            result = subprocess.run(
                ['diskpart'],
                input=script,
                capture_output=True,
                text=True,
                timeout=600,  # clean all can take a while
                creationflags=SUBPROCESS_FLAGS
            )
            return True
        except Exception as e:
            print(f"Warning: Could not clean disk: {e}")
            return False

    def _online_disk(self, drive: Drive) -> bool:
        """Bring the disk back online after wiping."""
        try:
            script = f'''
select disk {drive.index}
online disk
'''
            subprocess.run(
                ['diskpart'],
                input=script,
                capture_output=True,
                text=True,
                timeout=30,
                creationflags=SUBPROCESS_FLAGS
            )
            return True
        except:
            return False

    def wipe(self, drive: Drive, pattern: WipePattern = WipePattern.ZEROS,
             progress_callback: Optional[Callable[[WipeProgress], None]] = None) -> tuple[bool, str]:
        """
        Wipe a drive with the specified pattern.

        Returns (success, message).
        """
        self.cancelled = False

        # Safety check - refuse to wipe system drive
        if drive.is_system:
            return False, "REFUSED: Cannot wipe system drive"

        passes = self._get_pass_patterns(pattern)
        total_passes = len(passes)

        # Dismount/offline the disk first
        self._dismount_volumes(drive)

        try:
            # Open physical drive for writing
            # Using ctypes for direct Windows API access
            kernel32 = ctypes.windll.kernel32

            handle = kernel32.CreateFileW(
                drive.path,
                GENERIC_READ | GENERIC_WRITE,
                FILE_SHARE_READ | FILE_SHARE_WRITE,
                None,
                OPEN_EXISTING,
                0,
                None
            )

            if handle == INVALID_HANDLE_VALUE:
                error = ctypes.get_last_error()
                return False, f"Failed to open drive: Error {error}"

            self._handle = handle

            try:
                # Wipe with each pass
                for pass_num, (pass_name, pattern_byte) in enumerate(passes, 1):
                    if self.cancelled:
                        return False, "Cancelled by user"

                    # Seek to beginning of drive
                    kernel32.SetFilePointer(handle, 0, None, 0)

                    bytes_written = 0
                    total_bytes = drive.size

                    while bytes_written < total_bytes:
                        if self.cancelled:
                            return False, "Cancelled by user"

                        # Calculate chunk size (might be smaller at end)
                        remaining = total_bytes - bytes_written
                        chunk_size = min(CHUNK_SIZE, remaining)

                        # Create data chunk
                        data = self._make_chunk(pattern_byte, chunk_size)

                        # Write chunk
                        written = ctypes.c_ulong(0)
                        success = kernel32.WriteFile(
                            handle,
                            data,
                            len(data),
                            ctypes.byref(written),
                            None
                        )

                        if not success or written.value == 0:
                            # Might have hit end of disk
                            break

                        bytes_written += written.value

                        # Report progress
                        if progress_callback:
                            progress = WipeProgress(
                                current_pass=pass_num,
                                total_passes=total_passes,
                                bytes_written=bytes_written,
                                total_bytes=total_bytes,
                                pattern_name=pass_name
                            )
                            progress_callback(progress)

                    # Flush to ensure writes are committed
                    kernel32.FlushFileBuffers(handle)

            finally:
                kernel32.CloseHandle(handle)
                self._handle = None

        except Exception as e:
            return False, f"Wipe failed: {str(e)}"

        finally:
            # Bring disk back online
            self._online_disk(drive)

        return True, f"Successfully wiped with {total_passes} pass(es)"
