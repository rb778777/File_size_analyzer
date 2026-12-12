"""F-Analyzer Core Scanning Engine — multi-threaded directory scanner using QThread.

This module provides the ScanWorker class which performs a two-phase directory scan:
  Phase 1: Pre-count all entries for accurate progress percentage calculation.
  Phase 2: Full recursive scan collecting FileEntry objects and computing sizes.

The worker emits Qt signals for real-time progress updates, completion, and errors.
"""

import os
import time
import uuid
from datetime import datetime
from collections import defaultdict

from PyQt6.QtCore import QThread, pyqtSignal

from scanner import FileEntry, FolderInfo, ScanResult


class ScanWorker(QThread):
    """Background worker thread that scans a directory tree and emits results.

    Signals:
        progress_updated(int, str): Emitted periodically with (percentage 0-100, current_path).
        scan_completed(object):     Emitted once with the completed ScanResult.
        scan_error(str):            Emitted if a fatal error occurs during scanning.
    """

    # ── Qt signals ──────────────────────────────────────────────────────────
    progress_updated = pyqtSignal(int, str)   # (percentage, current_path)
    scan_completed = pyqtSignal(object)       # ScanResult
    scan_error = pyqtSignal(str)              # error message

    # ── Constructor ─────────────────────────────────────────────────────────
    def __init__(self, root_path: str, parent=None):
        """Initialise the scan worker.

        Args:
            root_path: Absolute path of the directory to scan.
            parent:    Optional QObject parent.
        """
        super().__init__(parent)
        self.root_path = os.path.abspath(root_path)

    # ── Phase 1: Pre-count ──────────────────────────────────────────────────
    def _pre_count(self, path: str) -> int:
        """Quickly count every entry under *path* for progress denominator.

        Uses os.scandir() recursively. Inaccessible directories are silently
        skipped (PermissionError / OSError).  Symlinks are NOT followed.

        Returns:
            Total number of filesystem entries found.
        """
        count = 0
        try:
            with os.scandir(path) as scanner:
                for entry in scanner:
                    count += 1
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            count += self._pre_count(entry.path)
                    except (PermissionError, OSError):
                        # Inaccessible subdirectory — skip it
                        continue
        except (PermissionError, OSError):
            pass
        return count

    # ── Phase 2: Full recursive scan ────────────────────────────────────────
    def _scan_directory(self, path: str, file_entries: list, counter: dict,
                        total_entries: int, dir_sizes: dict) -> int:
        """Recursively scan *path*, collecting FileEntry objects and sizes.

        Args:
            path:          Directory to scan.
            file_entries:  Accumulator list — only *file* entries are appended.
            counter:       Mutable dict with keys 'files', 'dirs', 'processed'
                           used for progress tracking.
            total_entries: Total entry count from Phase 1 (progress denominator).
            dir_sizes:     Dict mapping directory path → cumulative byte size of
                           all files underneath it (updated in-place).

        Returns:
            Cumulative size (bytes) of all files found under *path*.
        """
        cumulative_size = 0

        try:
            with os.scandir(path) as scanner:
                for entry in scanner:
                    try:
                        # ── Stat the entry (no symlink follow) ──────────
                        stat_info = entry.stat(follow_symlinks=False)
                        is_directory = entry.is_dir(follow_symlinks=False)

                        if is_directory:
                            counter['dirs'] += 1

                            # Recurse into subdirectory
                            sub_size = self._scan_directory(
                                entry.path, file_entries, counter,
                                total_entries, dir_sizes,
                            )
                            cumulative_size += sub_size
                            dir_sizes[entry.path] = sub_size
                        else:
                            # Regular file (or symlink to file, etc.)
                            file_size = stat_info.st_size
                            ext = os.path.splitext(entry.name)[1].lower()

                            fe = FileEntry(
                                path=entry.path,
                                name=entry.name,
                                size=file_size,
                                is_dir=False,
                                extension=ext,
                                parent_dir=path,
                            )
                            file_entries.append(fe)
                            counter['files'] += 1
                            cumulative_size += file_size

                        # ── Progress update (every ~500 entries) ────────
                        counter['processed'] += 1
                        if counter['processed'] % 500 == 0 and total_entries > 0:
                            pct = int(counter['processed'] / total_entries * 100)
                            pct = min(pct, 99)  # reserve 100 for completion
                            self.progress_updated.emit(pct, entry.path)

                    except (PermissionError, OSError):
                        # Individual entry inaccessible — skip and continue
                        counter['processed'] += 1
                        continue
        except (PermissionError, OSError):
            # Entire directory inaccessible
            pass

        return cumulative_size

    # ── Build top-level FolderInfo objects ───────────────────────────────────
    @staticmethod
    def _build_folder_infos(root_path: str, file_entries: list,
                            dir_sizes: dict) -> list:
        """Compute FolderInfo summaries for each immediate child directory of root.

        Args:
            root_path:    The scanned root directory.
            file_entries: All collected FileEntry objects (files only).
            dir_sizes:    Mapping of directory path → total byte size beneath it.

        Returns:
            List of FolderInfo dataclass instances.
        """
        # Identify immediate child directories of root_path
        child_dirs = {}
        try:
            with os.scandir(root_path) as scanner:
                for entry in scanner:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            child_dirs[entry.path] = entry.name
                    except (PermissionError, OSError):
                        continue
        except (PermissionError, OSError):
            pass

        # For each child dir, aggregate file_count and dir_count from entries
        folder_file_counts = defaultdict(int)
        folder_dir_counts = defaultdict(int)

        for fe in file_entries:
            for child_path in child_dirs:
                # Check if this file is under this child directory
                # Use os.path separator–safe prefix check
                child_prefix = child_path + os.sep
                if fe.path.startswith(child_prefix) or fe.path == child_path:
                    folder_file_counts[child_path] += 1
                    break  # A file belongs to exactly one top-level child

        # Count sub-directories belonging to each child dir
        for dir_path in dir_sizes:
            if dir_path in child_dirs:
                # The child dir itself is not counted as a sub-dir of itself
                continue
            for child_path in child_dirs:
                child_prefix = child_path + os.sep
                if dir_path.startswith(child_prefix):
                    folder_dir_counts[child_path] += 1
                    break

        folder_infos = []
        for child_path, child_name in child_dirs.items():
            total_size = dir_sizes.get(child_path, 0)
            fi = FolderInfo(
                path=child_path,
                name=child_name,
                total_size=total_size,
                file_count=folder_file_counts.get(child_path, 0),
                dir_count=folder_dir_counts.get(child_path, 0),
            )
            folder_infos.append(fi)

        return folder_infos

    # ── QThread entry point ─────────────────────────────────────────────────
    def run(self):
        """Execute the two-phase scan (called automatically by QThread.start())."""
        try:
            start_time = time.time()

            # ── Phase 1 — pre-count for progress bar ────────────────────
            self.progress_updated.emit(0, "Counting entries…")
            total_entries = self._pre_count(self.root_path)
            if total_entries == 0:
                # Empty or fully inaccessible directory
                total_entries = 1  # Avoid division by zero

            # ── Phase 2 — full recursive scan ───────────────────────────
            file_entries: list = []
            counter = {'files': 0, 'dirs': 0, 'processed': 0}
            dir_sizes: dict = {}

            total_size = self._scan_directory(
                self.root_path, file_entries, counter,
                total_entries, dir_sizes,
            )

            # ── Build top-level folder summaries ────────────────────────
            folder_infos = self._build_folder_infos(
                self.root_path, file_entries, dir_sizes,
            )

            # ── Assemble ScanResult ─────────────────────────────────────
            scan_duration = time.time() - start_time

            result = ScanResult(
                scan_id=str(uuid.uuid4()),
                root_path=self.root_path,
                total_size=total_size,
                total_files=counter['files'],
                total_dirs=counter['dirs'],
                entries=file_entries,        # files only (is_dir=False)
                folders=folder_infos,
                scan_duration=scan_duration,
                timestamp=datetime.now().isoformat(),
            )

            self.progress_updated.emit(100, "Scan complete")
            self.scan_completed.emit(result)

        except Exception as exc:
            self.scan_error.emit(f"Scan failed: {exc}")
