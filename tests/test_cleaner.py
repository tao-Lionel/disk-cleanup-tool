import pytest
from pathlib import Path
from pyfakefs.fake_filesystem_unittest import Patcher
from src.disk_cleanup.cleaner import Cleaner
from src.disk_cleanup.models import FileRecord

@pytest.fixture
def fs_setup():
    with Patcher() as patcher:
        yield patcher.fs

def test_cleaner_dry_run(fs_setup):
    # Setup
    path = Path("/test_file.tmp")
    fs_setup.create_file(path, contents="junk")
    record = FileRecord(path=path, size=4, category="Temp", last_modified=0)
    
    cleaner = Cleaner(dry_run=True)
    
    # Execute
    count, freed = cleaner.clean([record])
    
    # Assert
    assert count == 1
    assert freed == 4
    assert path.exists()  # File should STILL exist in dry run

def test_cleaner_real_delete(fs_setup):
    # Setup
    path = Path("/test_file.tmp")
    fs_setup.create_file(path, contents="junk")
    record = FileRecord(path=path, size=4, category="Temp", last_modified=0)
    
    cleaner = Cleaner(dry_run=False)
    
    # Execute
    count, freed = cleaner.clean([record])
    
    # Assert
    assert count == 1
    assert freed == 4
    assert not path.exists()  # File should be GONE

def test_cleaner_directory_delete(fs_setup):
    # Setup
    dir_path = Path("/junk_dir")
    fs_setup.create_dir(dir_path)
    fs_setup.create_file(dir_path / "content", contents="stuff")
    record = FileRecord(path=dir_path, size=100, category="JunkDir", last_modified=0)
    
    cleaner = Cleaner(dry_run=False)
    
    # Execute
    count, freed = cleaner.clean([record])
    
    # Assert
    assert not dir_path.exists()
