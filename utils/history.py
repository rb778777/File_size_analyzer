"""Scan history persistence — save and load past scan results."""
import json
import os
from typing import List, Optional
from scanner import ScanResult

# History directory — sits alongside the main script
DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data')
HISTORY_DIR = os.path.join(DATA_DIR, 'scan_history')


def _ensure_dirs():
    """Create data directories if they don't exist."""
    os.makedirs(HISTORY_DIR, exist_ok=True)


def save_scan(result: ScanResult):
    """Save a scan result to a JSON file."""
    _ensure_dirs()
    filepath = os.path.join(HISTORY_DIR, f"{result.scan_id}.json")
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(result.to_dict(), f, ensure_ascii=False)


def load_history() -> List[dict]:
    """Load summary info for all saved scans (without full entry lists for speed).
    
    Returns a list of dicts with: scan_id, root_path, total_size, total_files, 
    total_dirs, scan_duration, timestamp.
    """
    _ensure_dirs()
    summaries = []
    for filename in os.listdir(HISTORY_DIR):
        if not filename.endswith('.json'):
            continue
        filepath = os.path.join(HISTORY_DIR, filename)
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            summaries.append({
                'scan_id': data['scan_id'],
                'root_path': data['root_path'],
                'total_size': data['total_size'],
                'total_files': data['total_files'],
                'total_dirs': data['total_dirs'],
                'scan_duration': data['scan_duration'],
                'timestamp': data['timestamp'],
            })
        except (json.JSONDecodeError, KeyError):
            continue
    # Sort by timestamp descending (most recent first)
    summaries.sort(key=lambda s: s.get('timestamp', ''), reverse=True)
    return summaries


def load_scan(scan_id: str) -> Optional[ScanResult]:
    """Load a full scan result by its ID."""
    filepath = os.path.join(HISTORY_DIR, f"{scan_id}.json")
    if not os.path.exists(filepath):
        return None
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return ScanResult.from_dict(data)
    except (json.JSONDecodeError, KeyError):
        return None


def delete_scan(scan_id: str) -> bool:
    """Delete a saved scan by its ID."""
    filepath = os.path.join(HISTORY_DIR, f"{scan_id}.json")
    if os.path.exists(filepath):
        os.remove(filepath)
        return True
    return False
