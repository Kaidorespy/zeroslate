"""Drive enumeration and information for ZeroSlate."""

import subprocess
import json
import os
from dataclasses import dataclass
from typing import List, Optional

# Hide console windows for subprocess calls
SUBPROCESS_FLAGS = subprocess.CREATE_NO_WINDOW if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0


def format_size(size_bytes: int) -> str:
    """Format bytes as human readable size."""
    for unit in ['B', 'KB', 'MB', 'GB', 'TB']:
        if abs(size_bytes) < 1024:
            return f"{size_bytes:.1f} {unit}"
        size_bytes /= 1024
    return f"{size_bytes:.1f} PB"


@dataclass
class Drive:
    """Represents a physical drive."""
    index: int                    # Physical drive number (0, 1, 2...)
    model: str                    # Drive model name
    serial: str                   # Serial number
    size: int                     # Size in bytes
    size_human: str               # Human readable size
    media_type: str               # HDD, SSD, USB, etc.
    interface: str                # SATA, USB, NVMe, etc.
    partitions: List[str]         # Drive letters (C:, D:, etc.)
    is_system: bool               # True if this is the Windows system drive
    is_removable: bool            # True if removable (USB, etc.)
    path: str                     # Physical path (\\.\PhysicalDrive0)

    @property
    def display_name(self) -> str:
        """Human readable name for display."""
        parts = self.partitions if self.partitions else ["No partitions"]
        return f"{self.model} ({self.size_human}) [{', '.join(parts)}]"

    @property
    def safe_to_wipe(self) -> bool:
        """Returns False if this drive should not be wiped (system drive)."""
        return not self.is_system


def get_system_drive_letter() -> str:
    """Get the drive letter where Windows is installed."""
    return os.environ.get('SystemDrive', 'C:')


def enumerate_drives() -> List[Drive]:
    """Get list of all physical drives with details."""
    drives = []

    # PowerShell command to get physical disk info as JSON
    ps_command = '''
    Get-PhysicalDisk | ForEach-Object {
        $disk = $_
        $diskNumber = $disk.DeviceId

        # Get partitions and their drive letters
        $partitions = Get-Partition -DiskNumber $diskNumber -ErrorAction SilentlyContinue |
            Where-Object { $_.DriveLetter } |
            ForEach-Object { "$($_.DriveLetter):" }

        [PSCustomObject]@{
            Index = [int]$diskNumber
            Model = $disk.FriendlyName
            Serial = $disk.SerialNumber
            Size = $disk.Size
            MediaType = $disk.MediaType
            BusType = $disk.BusType
            Partitions = @($partitions)
        }
    } | ConvertTo-Json -Compress
    '''

    try:
        result = subprocess.run(
            ['powershell', '-Command', ps_command],
            capture_output=True, text=True, timeout=30,
            creationflags=SUBPROCESS_FLAGS
        )

        if result.returncode != 0:
            return []

        output = result.stdout.strip()
        if not output:
            return []

        # Parse JSON - handle single drive (object) vs multiple (array)
        data = json.loads(output)
        if isinstance(data, dict):
            data = [data]

        system_drive = get_system_drive_letter()

        for disk in data:
            partitions = disk.get('Partitions', [])
            if isinstance(partitions, str):
                partitions = [partitions] if partitions else []

            # Check if this contains the system drive
            is_system = system_drive in partitions

            # Determine if removable
            bus_type = disk.get('BusType', '')
            is_removable = bus_type.upper() in ['USB', 'SD', '1394']

            size = int(disk.get('Size', 0))

            drive = Drive(
                index=int(disk.get('Index', 0)),
                model=disk.get('Model', 'Unknown').strip(),
                serial=str(disk.get('Serial', '')).strip(),
                size=size,
                size_human=format_size(size),
                media_type=disk.get('MediaType', 'Unknown'),
                interface=bus_type,
                partitions=partitions,
                is_system=is_system,
                is_removable=is_removable,
                path=f"\\\\.\\PhysicalDrive{disk.get('Index', 0)}"
            )
            drives.append(drive)

    except Exception as e:
        print(f"Error enumerating drives: {e}")
        return []

    return drives


def get_drive_by_index(index: int) -> Optional[Drive]:
    """Get a specific drive by its index."""
    drives = enumerate_drives()
    for drive in drives:
        if drive.index == index:
            return drive
    return None
