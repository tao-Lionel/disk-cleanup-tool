import shutil
import logging
from typing import List, Tuple
from pathlib import Path
from .models import FileRecord

logger = logging.getLogger(__name__)

class Cleaner:
    def __init__(self, dry_run: bool = True):
        self.dry_run = dry_run

    def clean(self, records: List[FileRecord]) -> Tuple[int, int]:
        """
        Execute cleanup for given records.
        Returns: (deleted_count, freed_bytes)
        """
        deleted_count = 0
        freed_bytes = 0
        
        for record in records:
            try:
                if self._delete_item(record):
                    deleted_count += 1
                    freed_bytes += record.size
            except Exception as e:
                logger.error(f"Failed to delete {record.path}: {e}")
                
        return deleted_count, freed_bytes

    def _delete_item(self, record: FileRecord) -> bool:
        """
        Delete a single file or directory.
        Returns True if successful (or would be successful in dry run).
        """
        path = record.path
        
        if self.dry_run:
            logger.info(f"[DRY RUN] Would delete: {path} ({record.category})")
            return True
            
        try:
            if path.is_file() or path.is_symlink():
                path.unlink()
                logger.info(f"Deleted file: {path}")
            elif path.is_dir():
                shutil.rmtree(path)
                logger.info(f"Deleted directory: {path}")
            else:
                # Could be a special file or already gone
                if not path.exists():
                    logger.warning(f"File not found (already deleted?): {path}")
                    return False
                else:
                    logger.warning(f"Unknown file type: {path}")
                    return False
            return True
            
        except PermissionError:
            logger.warning(f"Permission denied deleting: {path}")
            return False
        except OSError as e:
            # Handle "File in use" scenario roughly
            logger.error(f"File in use or OS error: {path} - {e}")
            return False
