"""Disk partitioning for ZeroSlate."""

import subprocess
from enum import Enum
from typing import Optional

from core.drives import Drive

# Hide console windows
SUBPROCESS_FLAGS = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0


class PartitionStyle(Enum):
    """Partition table styles."""
    MBR = "mbr"
    GPT = "gpt"


class FileSystem(Enum):
    """File system types."""
    NTFS = "ntfs"
    FAT32 = "fat32"
    EXFAT = "exfat"


def create_partition(drive: Drive,
                     style: PartitionStyle = PartitionStyle.GPT,
                     filesystem: FileSystem = FileSystem.NTFS,
                     label: str = "ZeroSlate",
                     quick_format: bool = True) -> tuple[bool, str]:
    """
    Create a fresh partition on a wiped drive.

    Returns (success, message).
    """
    # Build diskpart script
    format_type = "quick" if quick_format else ""

    # FAT32 has a 32GB limit, warn if drive is larger
    if filesystem == FileSystem.FAT32 and drive.size > 32 * 1024 * 1024 * 1024:
        return False, "FAT32 only supports drives up to 32GB. Use exFAT or NTFS instead."

    # Just clean (fast) - the wiper already did the thorough zeroing
    script = f'''
select disk {drive.index}
clean
convert {style.value}
create partition primary
select partition 1
format fs={filesystem.value} label="{label}" {format_type}
assign
'''

    try:
        result = subprocess.run(
            ['diskpart'],
            input=script,
            capture_output=True,
            text=True,
            timeout=300,  # 5 min timeout for format
            creationflags=SUBPROCESS_FLAGS
        )

        if result.returncode != 0:
            return False, f"Diskpart failed: {result.stderr or result.stdout}"

        # Check for success in output
        output = result.stdout.lower()
        if "successfully" in output or "diskpart succeeded" in output.replace(" ", ""):
            return True, f"Created {filesystem.value.upper()} partition with label '{label}'"
        elif "error" in output:
            return False, f"Diskpart error: {result.stdout}"
        else:
            # Probably succeeded
            return True, f"Created {filesystem.value.upper()} partition with label '{label}'"

    except subprocess.TimeoutExpired:
        return False, "Partition creation timed out"
    except Exception as e:
        return False, f"Partition failed: {str(e)}"


def clean_disk(drive: Drive) -> tuple[bool, str]:
    """
    Just clean the disk (remove all partitions) without creating new ones.

    Returns (success, message).
    """
    script = f'''
select disk {drive.index}
clean
'''

    try:
        result = subprocess.run(
            ['diskpart'],
            input=script,
            capture_output=True,
            text=True,
            timeout=60,
            creationflags=SUBPROCESS_FLAGS
        )

        if "succeeded" in result.stdout.lower() or "clean" in result.stdout.lower():
            return True, "Disk cleaned"
        else:
            return False, f"Clean failed: {result.stdout}"

    except Exception as e:
        return False, f"Clean failed: {str(e)}"
