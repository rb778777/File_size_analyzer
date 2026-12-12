"""Cross-platform utility functions."""
import os
import sys
import platform
import subprocess


def get_platform() -> str:
    """Return the current platform as a simple string."""
    system = platform.system().lower()
    return 'windows' if system == 'windows' else 'linux'


def open_in_explorer(path: str):
    """Open a file or folder location in the native OS file manager.
    
    On Windows: Opens explorer.exe, selecting the file if it's a file.
    On Linux: Opens xdg-open on the containing directory.
    """
    if not os.path.exists(path):
        return
    
    if get_platform() == 'windows':
        path = os.path.normpath(path)
        if os.path.isfile(path):
            subprocess.Popen(['explorer', '/select,', path])
        else:
            subprocess.Popen(['explorer', path])
    else:
        target = os.path.dirname(path) if os.path.isfile(path) else path
        subprocess.Popen(['xdg-open', target])
