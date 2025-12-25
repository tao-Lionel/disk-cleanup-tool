import pytest
import os
from pathlib import Path
from pyfakefs.fake_filesystem_unittest import Patcher
from src.disk_cleanup.scanner import Scanner, UnsafeDirectoryError
from src.disk_cleanup.models import ScanConfig

@pytest.fixture
def fs_setup():
    with Patcher() as patcher:
        yield patcher.fs

def test_scan_basic(fs_setup):
    # Setup
    root = Path("/test_root")
    fs_setup.create_dir(root)
    fs_setup.create_file(root / "test.log", contents="log content")
    fs_setup.create_file(root / "keep.txt", contents="important content")
    fs_setup.create_file(root / "temp.tmp", contents="temp content")
    
    config = ScanConfig(root_path=root)
    scanner = Scanner(config)
    
    # Execute
    records, total_size = scanner.scan()
    
    # Assert
    assert len(records) == 2
    filenames = [r.path.name for r in records]
    assert "test.log" in filenames
    assert "temp.tmp" in filenames
    assert "keep.txt" not in filenames

def test_scan_symlink(fs_setup):
    # Setup
    root = Path("/test_root")
    target = Path("/target_dir")
    fs_setup.create_dir(root)
    fs_setup.create_dir(target)
    fs_setup.create_file(target / "junk.log", contents="junk")
    
    # Create symlink in root pointing to target
    link_path = root / "link_to_target"
    fs_setup.create_symlink(link_path, target)
    
    config = ScanConfig(root_path=root)
    scanner = Scanner(config)
    
    # Execute
    records, total_size = scanner.scan()
    
    # Assert: Should match NOTHING because we skip symlinks
    # (The symlink itself is skipped, and we don't traverse into it)
    assert len(records) == 0

def test_scan_exclude_dirs(fs_setup):
    root = Path("/test_root")
    fs_setup.create_dir(root)
    fs_setup.create_dir(root / ".git")
    fs_setup.create_file(root / ".git" / "ignore.log", contents="should ignore")
    fs_setup.create_file(root / "root.log", contents="should find")
    
    config = ScanConfig(root_path=root)
    scanner = Scanner(config)
    
    records, _ = scanner.scan()
    
    assert len(records) == 1
    assert records[0].path.name == "root.log"

def test_unsafe_directory_error(fs_setup):
    # Mock a system path
    if os.name == 'nt':
        unsafe = Path("C:\\Windows")
    else:
        unsafe = Path("/etc")
        
    fs_setup.create_dir(unsafe)
    
    config = ScanConfig(root_path=unsafe)
    scanner = Scanner(config)
    
    with pytest.raises(UnsafeDirectoryError):
        scanner.scan()

def test_junk_dir_match(fs_setup):
    root = Path("/test_root")
    fs_setup.create_dir(root)
    fs_setup.create_dir(root / "node_modules")
    fs_setup.create_file(root / "node_modules" / "pkg.json", contents="{}")
    
    config = ScanConfig(root_path=root)
    scanner = Scanner(config)
    
    records, _ = scanner.scan()
    
    # Should find 1 record for the directory "node_modules"
    assert len(records) == 1
    assert records[0].path.name == "node_modules"
    assert records[0].category == "JunkDir"
