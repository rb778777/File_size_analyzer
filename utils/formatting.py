"""Size formatting utilities with bit-level precision."""

def format_size(size_bytes: int) -> str:
    """Convert a size in bytes to a human-readable string using binary (1024) units.
    
    Uses strict 1024-based conversion:
    1 KB = 1024 B, 1 MB = 1024 KB, etc.
    
    Args:
        size_bytes: Size in bytes (must be non-negative integer)
    
    Returns:
        Human-readable size string, e.g., '1.23 GB'
    """
    if size_bytes < 0:
        size_bytes = 0
    
    units = ['B', 'KB', 'MB', 'GB', 'TB', 'PB']
    size = float(size_bytes)
    unit_index = 0
    
    while size >= 1024.0 and unit_index < len(units) - 1:
        size /= 1024.0
        unit_index += 1
    
    if unit_index == 0:
        return f"{int(size)} B"
    return f"{size:.2f} {units[unit_index]}"


def format_count(count: int) -> str:
    """Format a large count with comma separators."""
    return f"{count:,}"
