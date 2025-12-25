class DiskCleanupError(Exception):
    """Base exception for disk cleanup tool."""
    pass

class UnsafeDirectoryError(DiskCleanupError):
    """Raised when attempting to scan/clean a sensitive system directory."""
    pass
