"""CPU/GPU data sorting utilities for F-Analyzer."""
import numpy as np
from typing import List


def detect_cuda() -> bool:
    """Check if CUDA is available via CuPy."""
    try:
        import cupy as cp
        cp.cuda.runtime.getDeviceCount()
        return True
    except Exception:
        return False


def sort_entries(entries: list, key: str = 'size', reverse: bool = True, use_gpu: bool = False) -> list:
    """
    Sort a list of FileEntry objects by the given key.
    
    Args:
        entries: List of FileEntry objects
        key: Attribute name to sort by ('size', 'name', 'extension', 'path')
        reverse: If True, sort descending (largest first)
        use_gpu: If True, attempt GPU sorting via CuPy
    
    Returns:
        Sorted list of FileEntry objects
    """
    if not entries:
        return entries
    
    if key == 'size' and use_gpu and detect_cuda():
        return _sort_by_size_gpu(entries, reverse)
    elif key == 'size':
        return _sort_by_size_cpu(entries, reverse)
    else:
        return sorted(entries, key=lambda e: getattr(e, key, '').lower() if isinstance(getattr(e, key, ''), str) else getattr(e, key, 0), reverse=reverse)


def _sort_by_size_cpu(entries: list, reverse: bool) -> list:
    """Sort entries by size using NumPy for large arrays."""
    if len(entries) < 10000:
        return sorted(entries, key=lambda e: e.size, reverse=reverse)
    sizes = np.array([e.size for e in entries], dtype=np.int64)
    indices = np.argsort(sizes)
    if reverse:
        indices = indices[::-1]
    return [entries[i] for i in indices]


def _sort_by_size_gpu(entries: list, reverse: bool) -> list:
    """Sort entries by size using CuPy on GPU."""
    try:
        import cupy as cp
        sizes = cp.array([e.size for e in entries], dtype=cp.int64)
        indices = cp.argsort(sizes)
        if reverse:
            indices = indices[::-1]
        indices_cpu = cp.asnumpy(indices)
        return [entries[i] for i in indices_cpu]
    except Exception:
        return _sort_by_size_cpu(entries, reverse)
