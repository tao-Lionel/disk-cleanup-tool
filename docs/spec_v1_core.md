# Spec: Python Disk Cleaner (Core Logic)

## 1. 项目目标 (Project Goal)

构建一个命令行 (CLI) 工具，能够高效扫描指定目录，识别“垃圾文件”（临时文件、缓存、日志等），并提供交互式的清理功能。
**核心原则：安全第一 (Safety First)，默认开启“空跑模式” (Dry Run)。**

## 2. 技术栈 (Tech Stack)

* **Language:** Python 3.10+
* **Path Handling:** `pathlib.Path` (必须使用面向对象路径操作，严禁字符串拼接路径)
* **CLI Framework:** `Typer` (基于类型提示的 CLI 库) 或 `Click`
* **UI/Output:** `Rich` (用于漂亮的进度条、表格展示)
* **Concurrency:** `concurrent.futures.ThreadPoolExecutor` (用于加速 I/O 密集型扫描)
* **Testing:** `pytest` + `pyfakefs` (关键：使用内存虚拟文件系统进行测试，确保不误删真实文件)

## 3. 核心数据结构 (Data Structures)

### 3.1 `FileRecord` (Dataclass)

用于存储单个文件信息的轻量级对象。

```python
@dataclass
class FileRecord:
    path: Path
    size: int
    category: str  # e.g., "Log", "Cache", "Temp", "LargeFile"
    last_modified: float
```

### 3.2 ScanConfig (Configuration)

```python
@dataclass
class ScanConfig:
    root_path: Path
    min_size_mb: int = 10         # 仅扫描大于此大小的文件（可选）
    delete_older_than_days: int = 30
    exclude_dirs: List[str] = field(default_factory=lambda: [".git", ".idea", "venv", "__pycache__"])
```

## 4. 业务逻辑 (Business Logic)

### 4.1 智能扫描器 (Scanner)

* 输入: root_path, rules

* 流程:
  
 1. 验证 root_path 是否存在。

 2. 安全检查: 如果 root_path 属于系统敏感目录（如 Windows 的 C:\Windows, Linux 的 /, /etc），必须抛出 UnsafeDirectoryError 并终止。

 3. 遍历文件树（建议使用 os.scandir 或 path.iterdir() 配合线程池）。

 4. 符号链接过滤: 遇到 Symlink (path.is_symlink()) 必须跳过，防止死循环或误删源文件。

 5. 规则匹配:

* PatternMatch: *.log,*.tmp, *.bak, Thumbs.db, .DS_Store

* DirMatch: node_modules/, target/ (Java), **pycache**/

 1. 返回 List[FileRecord] 和总占用空间。

### 4.2 清理执行器 (Cleaner)

* Dry Run 机制:

  * 函数签名必须包含 dry_run: bool = True。

  * 如果 dry_run 为 True，仅打印 [DRY RUN] Would delete: /path/to/file，绝不调用 unlink()。

* 删除方式:

  * 普通文件: path.unlink()

  * 文件夹: shutil.rmtree() (需极度小心)

  * (可选高级功能): 使用 send2trash 库将文件移入回收站，而不是永久删除。

## 5. 异常处理 (Error Handling)

* PermissionError: 扫描时遇到无权限目录，记录 Warning 日志并跳过，不要崩溃。

* OSError: 文件正在被占用无法删除时，捕获异常并提示用户 "File in use: {filename}"。
  
## 6. 交互设计 (CLI UX)

1. 用户输入: cleaner scan ./projects

2. 显示: 正在扫描... (Rich Spinner)

3. 输出: 扫描结果表格 (类别 | 文件数 | 大小)

4. 提示: "Found 1.2GB of junk files. Proceed to delete? [y/N]" (默认选 No)

## 7. 测试策略 (Testing Strategy - Critical)

1. Unit Tests: 必须使用 pyfakefs 创建虚拟文件系统。

2. TestCase 1: 创建包含 Symlink 的目录，断言扫描器跳过了 Symlink。

3. TestCase 2: 模拟系统保护目录，断言扫描器抛出异常。

4. TestCase 3: 验证 dry_run=True 时，文件系统未发生任何变化。
