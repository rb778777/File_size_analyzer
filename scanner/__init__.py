"""F-Analyzer Scanner Package - Data models for scan results."""
from dataclasses import dataclass, asdict
from typing import List


@dataclass
class FileEntry:
    """Represents a single file or directory entry found during scanning."""
    path: str          # Full absolute path
    name: str          # File or folder name
    size: int          # Size in bytes (bit-level precision)
    is_dir: bool       # True if this entry is a directory
    extension: str     # Lowercase extension with dot (e.g., '.mp4'), '' for dirs/no ext
    parent_dir: str    # Parent directory path

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> 'FileEntry':
        return cls(**data)


@dataclass
class FolderInfo:
    """Summary information for a top-level folder within scanned directory."""
    path: str
    name: str
    total_size: int
    file_count: int
    dir_count: int

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict) -> 'FolderInfo':
        return cls(**data)


@dataclass
class ScanResult:
    """Complete result of a directory scan operation."""
    scan_id: str
    root_path: str
    total_size: int
    total_files: int
    total_dirs: int
    entries: List[FileEntry]
    folders: List[FolderInfo]
    scan_duration: float
    timestamp: str

    def to_dict(self) -> dict:
        return {
            'scan_id': self.scan_id,
            'root_path': self.root_path,
            'total_size': self.total_size,
            'total_files': self.total_files,
            'total_dirs': self.total_dirs,
            'entries': [e.to_dict() for e in self.entries],
            'folders': [f.to_dict() for f in self.folders],
            'scan_duration': self.scan_duration,
            'timestamp': self.timestamp,
        }

    @classmethod
    def from_dict(cls, data: dict) -> 'ScanResult':
        return cls(
            scan_id=data['scan_id'],
            root_path=data['root_path'],
            total_size=data['total_size'],
            total_files=data['total_files'],
            total_dirs=data['total_dirs'],
            entries=[FileEntry.from_dict(e) for e in data.get('entries', [])],
            folders=[FolderInfo.from_dict(f) for f in data.get('folders', [])],
            scan_duration=data['scan_duration'],
            timestamp=data['timestamp'],
        )
