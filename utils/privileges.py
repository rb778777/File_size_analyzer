"""Administrative privilege detection and elevation."""
import sys
import os
import platform


def is_admin() -> bool:
    """Check if the current process has administrative privileges."""
    if platform.system() == 'Windows':
        try:
            import ctypes
            return ctypes.windll.shell32.IsUserAnAdmin() != 0
        except Exception:
            return False
    else:
        return os.geteuid() == 0


def elevate():
    """Re-launch the current script with elevated (admin) privileges.
    
    On Windows: Triggers UAC dialog via ShellExecuteW with 'runas' verb.
    On Linux: Re-executes with sudo.
    
    The current (non-elevated) process exits after launching the elevated one.
    """
    if platform.system() == 'Windows':
        import ctypes
        script = os.path.abspath(sys.argv[0])
        params = f'"{script}"'
        if len(sys.argv) > 1:
            params += ' ' + ' '.join(f'"{a}"' for a in sys.argv[1:])
        
        result = ctypes.windll.shell32.ShellExecuteW(
            None,           # hwnd
            "runas",        # Operation — triggers UAC
            sys.executable, # Program (python.exe)
            params,         # Arguments
            None,           # Working directory
            1               # SW_SHOWNORMAL
        )
        if result <= 32:
            raise RuntimeError("Elevation failed or was denied by user.")
        sys.exit(0)  # Exit non-elevated process; the elevated one takes over
    else:
        args = ['sudo', sys.executable] + sys.argv
        os.execvp('sudo', args)
