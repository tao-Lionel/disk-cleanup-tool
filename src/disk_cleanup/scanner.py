import os
import sys
import fnmatch
from pathlib import Path
from typing import List, Set, Tuple, Optional, Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging

from .models import ScanConfig, FileRecord
from .exceptions import UnsafeDirectoryError

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class Scanner:
    # Default junk file patterns
    JUNK_PATTERNS = {"*.log", "*.tmp", "*.bak", "Thumbs.db", ".DS_Store"}
    
    # Default junk directory patterns (in addition to config.exclude_dirs)
    # config.exclude_dirs are dirs we DON'T scan.
    # Junk dirs are dirs we might want to clean? 
    # Spec says: "DirMatch: node_modules/, target/ (Java), __pycache__/"
    # Usually these are dirs we want to IDENTIFY as junk, or EXCLUDE from scanning?
    # Spec says: "Rule matching: ... DirMatch ...". 
    # If it matches DirMatch, do we delete the whole dir? 
    # Section 4.1 says "Return List[FileRecord]". FileRecord is for single file.
    # But Cleaner section says "Folders: shutil.rmtree()".
    # So we probably need to identify folders to delete.
    # However, FileRecord structure has 'path', 'size', 'category'.
    # For now, let's treat matched directories as "files" (records) or recurse into them?
    # If "node_modules" is matched, we probably want to report the whole dir as one record or many files.
    # To keep it simple and safe: 
    # If a directory matches EXCLUDE_DIRS (like .git), we SKIP it.
    # If a directory matches JUNK_DIRS (like node_modules), we might want to record it.
    # But spec "DirMatch" is under "Rule matching".
    # Let's assume for now we look for individual files matching patterns, 
    # AND potentially directories matching patterns to be removed entirely.
    # But FileRecord is "Single file info".
    # Let's focus on file patterns for now, and handle directory recursion logic.
    # If a directory matches "node_modules", we probably shouldn't traverse inside it looking for .log files, 
    # but rather mark the whole folder as "Junk"?
    # For this implementation, I will stick to:
    # 1. Traverse directories (skipping exclude_dirs).
    # 2. Identify junk files based on JUNK_PATTERNS.
    # 3. For DirMatch (node_modules etc), if we encounter them, maybe we should just count them?
    # The spec is slightly ambiguous on "DirMatch" action. 
    # "Rule matching: ... DirMatch: node_modules/ ... -> Return List[FileRecord]"
    # I will treat specific directories as "files" to be deleted if they match.
    
    JUNK_DIRS = {"node_modules", "target", "__pycache__"}

    def __init__(self, config: ScanConfig):
        self.config = config
        self.unsafe_dirs = self._get_unsafe_dirs()

    def _get_unsafe_dirs(self) -> Set[Path]:
        """Identify system sensitive directories."""
        unsafe = set()
        if sys.platform == "win32":
            unsafe.add(Path("C:\\Windows"))
            unsafe.add(Path("C:\\Program Files"))
            unsafe.add(Path("C:\\Program Files (x86)"))
            # Root of drives can be unsafe to bulk delete, but scanning is ok? 
            # Spec says: "if root_path belongs to system sensitive directory ... throw UnsafeDirectoryError"
        else:
            unsafe.add(Path("/"))
            unsafe.add(Path("/etc"))
            unsafe.add(Path("/usr"))
            unsafe.add(Path("/bin"))
            unsafe.add(Path("/sbin"))
            unsafe.add(Path("/sys"))
            unsafe.add(Path("/proc"))
            unsafe.add(Path("/dev"))
        return unsafe

    def check_safety(self):
        """Verify root_path is safe to scan."""
        root = self.config.root_path.resolve()
        
        # Check existence
        if not root.exists():
            raise FileNotFoundError(f"Path not found: {root}")

        # Check if root is a parent of or same as unsafe dirs (prevent scanning C:\Windows)
        # Actually, if root IS C:\Windows, that's bad.
        # If root is C:\, that might be bad too.
        for unsafe in self.unsafe_dirs:
            # Check if root is same as unsafe
            if root == unsafe:
                raise UnsafeDirectoryError(f"Scanning sensitive directory is not allowed: {root}")
            # Check if root is parent of unsafe? No, scanning / is bad because it includes /etc.
            # Check if unsafe is parent of root? No, scanning /etc/myapp is maybe ok?
            # Spec says: "If root_path belongs to system sensitive directory".
            # Let's check if root IS one of them or their parent (scanning C:\ is dangerous).
            # If root contains unsafe (like C:\), it scans C:\Windows.
            # So if root is a parent of an unsafe dir, we might hit unsafe dirs.
            # But usually we just forbid the exact system roots.
            # On Windows, C:\Windows is bad. C:\Users\Name is good.
            pass
            
        # Specific check: direct match or within unsafe
        # On Windows, we really want to avoid C:\Windows.
        if sys.platform == "win32":
            if str(root).lower().startswith(r"c:\windows"):
                 raise UnsafeDirectoryError(f"Scanning Windows directory is not allowed: {root}")

    def scan(self, on_progress: Optional[Callable[[str], None]] = None) -> Tuple[List[FileRecord], int]:
        """
        Main scan entry point.
        Returns: (List[FileRecord], total_size_bytes)
        """
        self.check_safety()
        
        results: List[FileRecord] = []
        total_size = 0
        
        # Using ThreadPoolExecutor for concurrency
        # We can submit directory tasks.
        # For simplicity in this version, let's use a queue or just simple recursion first to ensure correctness,
        # then add ThreadPool if needed. 
        # Actually spec requires ThreadPoolExecutor.
        # Let's use it to parallelize scanning of subdirectories of the root.
        
        with ThreadPoolExecutor() as executor:
            # We will submit the root directory
            # future = executor.submit(self._scan_dir, self.config.root_path)
            # Wait for result (which might return list of records)
            # But recursive submission is tricky with ThreadPool.
            # Better pattern: Collect all subdirs of root, submit them.
            
            # Simplified approach for "Spec Coding":
            # Just scan recursively in one thread to be safe and correct first, 
            # OR use executor for top-level dirs.
            # Let's try to do it right:
            
            # Flattened approach: 
            # 1. List top level items.
            # 2. Files -> process.
            # 3. Dirs -> submit to executor.
            
            futures = []
            
            if on_progress:
                on_progress(str(self.config.root_path))

            # Process root dir explicitly first to get initial futures
            root_records, root_size, subdirs = self._process_one_dir(self.config.root_path)
            results.extend(root_records)
            total_size += root_size
            
            for subdir in subdirs:
                futures.append(executor.submit(self._scan_recursive, subdir, on_progress))
                
            for f in as_completed(futures):
                try:
                    sub_records, sub_size = f.result()
                    results.extend(sub_records)
                    total_size += sub_size
                except Exception as e:
                    logger.error(f"Error during scan: {e}")
                    
        return results, total_size

    def _scan_recursive(self, path: Path, on_progress: Optional[Callable[[str], None]] = None) -> Tuple[List[FileRecord], int]:
        """Recursive scan function running in thread."""
        records = []
        size = 0
        
        # Iterative traversal to avoid recursion limit and easier control?
        # Or simple os.walk?
        # Spec suggests os.scandir or path.iterdir.
        # Let's use a stack for iterative traversal within the thread.
        stack = [path]
        
        while stack:
            current_path = stack.pop()
            
            if on_progress:
                on_progress(str(current_path))

            # Check for Symlink loops or simple skip
            if current_path.is_symlink():
                continue
                
            try:
                # Scan current dir
                curr_records, curr_size, subdirs = self._process_one_dir(current_path)
                records.extend(curr_records)
                size += curr_size
                stack.extend(subdirs)
            except PermissionError:
                logger.warning(f"Permission denied: {current_path}")
                continue
            except Exception as e:
                logger.error(f"Error scanning {current_path}: {e}")
                continue
                
        return records, size

    def _process_one_dir(self, path: Path) -> Tuple[List[FileRecord], int, List[Path]]:
        """
        Process a single directory.
        Returns: (records, size, subdirectories_to_visit)
        """
        records = []
        total_size = 0
        subdirs = []
        
        try:
            # scandir is faster than Path.iterdir
            with os.scandir(path) as it:
                for entry in it:
                    # Skip symlinks immediately
                    if entry.is_symlink():
                        continue
                        
                    entry_path = Path(entry.path)
                    
                    if entry.is_dir():
                        # Check excludes
                        if entry.name in self.config.exclude_dirs:
                            continue
                        
                        # Check junk dirs (e.g. node_modules)
                        # If matched, do we verify it as a junk FILE record (to be deleted as a unit)?
                        # Or do we scan inside?
                        # Usually disk cleaners treat node_modules as a thing to delete.
                        if entry.name in self.JUNK_DIRS:
                            # It's a junk dir. Calculate size? 
                            # Calculating size of node_modules can be slow.
                            # For now, let's just record it.
                            # But wait, if we delete it, we delete contents.
                            # Let's add it as a record and NOT traverse into it.
                            # We need its size though.
                            dir_size = self._get_dir_size(entry_path)
                            records.append(FileRecord(
                                path=entry_path,
                                size=dir_size,
                                category="JunkDir",
                                last_modified=entry.stat().st_mtime
                            ))
                            total_size += dir_size
                            continue # Do not traverse into junk dir
                        
                        subdirs.append(entry_path)
                        
                    elif entry.is_file():
                        # Check patterns
                        if self._is_junk_file(entry.name):
                            stat = entry.stat()
                            file_size = stat.st_size
                            
                            # Check min size constraint if needed (though usually junk is junk regardless of size)
                            # Config has min_size_mb, but that might be for "Large Files" scan, not "Junk".
                            # Spec: "min_size_mb: int = 10 # 仅扫描大于此大小的文件（可选）"
                            # If min_size_mb is set, maybe it only applies to generic files? 
                            # Let's assume patterns override min_size? 
                            # Or maybe strictly follow config.
                            # Usually log files are small. If we ignore small logs, we fail to clean.
                            # Let's interpret min_size_mb as specific filter for "Large Files" category maybe?
                            # Spec 4.1 doesn't clarify. 
                            # Let's assume for "Junk" (PatternMatch), we ignore min_size.
                            
                            records.append(FileRecord(
                                path=entry_path,
                                size=file_size,
                                category=self._get_category(entry.name),
                                last_modified=stat.st_mtime
                            ))
                            total_size += file_size
                            
        except PermissionError:
            logger.warning(f"Permission denied: {path}")
        except OSError as e:
            logger.error(f"OS Error scanning {path}: {e}")
            
        return records, total_size, subdirs

    def _is_junk_file(self, filename: str) -> bool:
        for pattern in self.JUNK_PATTERNS:
            if fnmatch.fnmatch(filename, pattern):
                return True
        return False
        
    def _get_category(self, filename: str) -> str:
        if filename.endswith(".log"): return "Log"
        if filename.endswith(".tmp"): return "Temp"
        return "Junk"

    def _get_dir_size(self, path: Path) -> int:
        """Calculate directory size (simplified, no recursion for speed if huge?)"""
        # We need actual size for reporting.
        total = 0
        try:
            # Use walk for size calculation
            for root, dirs, files in os.walk(path):
                for f in files:
                    fp = os.path.join(root, f)
                    if not os.path.islink(fp):
                        total += os.path.getsize(fp)
        except Exception:
            pass
        return total
