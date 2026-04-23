"""ZeroSlate - Forensic Drive Wiper."""

import sys
import ctypes
from pathlib import Path


def is_admin() -> bool:
    """Check if running as administrator."""
    try:
        return ctypes.windll.shell32.IsUserAnAdmin()
    except:
        return False


def run_as_admin():
    """Relaunch the script with admin privileges."""
    script = sys.argv[0]
    params = ' '.join(sys.argv[1:])

    # Use ShellExecute with 'runas' to trigger UAC
    ctypes.windll.shell32.ShellExecuteW(
        None,           # hwnd
        "runas",        # operation - request elevation
        sys.executable, # executable
        f'"{script}" {params}',  # parameters
        None,           # directory
        1               # show window
    )


if __name__ == "__main__":
    if not is_admin():
        # Not admin - request elevation and exit this instance
        run_as_admin()
        sys.exit(0)

    # We're admin - run the app
    sys.path.insert(0, str(Path(__file__).parent))
    from ui.app import run
    run()
