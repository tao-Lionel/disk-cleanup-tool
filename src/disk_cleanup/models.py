from dataclasses import dataclass, field
from pathlib import Path
from typing import List

@dataclass
class FileRecord:
    """
    用于存储单个文件信息的轻量级对象。
    """
    path: Path
    size: int
    category: str  # e.g., "Log", "Cache", "Temp", "LargeFile"
    last_modified: float

@dataclass
class ScanConfig:
    """
    扫描配置类。
    """
    root_path: Path
    min_size_mb: int = 10         # 仅扫描大于此大小的文件（可选）
    delete_older_than_days: int = 30
    exclude_dirs: List[str] = field(default_factory=lambda: [".git", ".idea", "venv", "__pycache__"])
