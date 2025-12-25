# Python Disk Cleanup Tool

一个安全、高效的命令行磁盘清理工具，用于扫描和清理指定目录下的垃圾文件（日志、临时文件、缓存等）。

## 🚀 特性

* **🛡️ 安全第一**：默认开启“空跑模式”（Dry Run），不会误删文件。
* **🚫 智能保护**：自动识别并拒绝扫描系统敏感目录（如 Windows `C:\Windows`, Linux `/etc`）。
* **🔗 符号链接过滤**：自动跳过符号链接，防止死循环或误删源文件。
* **✨ 交互式 UI**：使用 `Rich` 库提供漂亮的进度条和结果表格。
* **⚙️ 灵活配置**：支持自定义排除目录和最小文件大小过滤。

## 📦 安装

### 前置要求

* Python 3.10+

### 安装步骤

1. 克隆仓库：

    ```bash
    git clone <repository_url>
    cd disk-cleanup-tool
    ```

2. 安装依赖：

    ```bash
    pip install -r requirements.txt
    ```

## 💻 使用指南

### 基本用法

在项目根目录下运行：

```bash
python src/disk_cleanup/main.py scan [目录路径]
```

> **注意**：如果不指定目录路径，默认扫描当前目录。

### 常用选项

* `--dry-run` (默认): 仅扫描并列出将要删除的文件，**不执行删除**。
* `--execute`: 允许执行删除操作（工具仍会再次请求确认）。
* `--exclude`: 排除特定文件夹（逗号分隔）。
  * 默认已排除: `.git`, `.idea`, `venv`, `__pycache__`
* `--min-size`: 设置最小文件大小过滤 (MB)。

### 示例

1. **扫描当前目录（安全模式）**：

    ```bash
    python src/disk_cleanup/main.py scan
    ```

2. **扫描指定目录**：

    ```bash
    python src/disk_cleanup/main.py scan ./projects
    ```

3. **排除 `node_modules` 和 `dist` 目录**：

    ```bash
    python src/disk_cleanup/main.py scan --exclude "node_modules,dist"
    ```

4. **扫描并准备清理（需二次确认）**：

    ```bash
    python src/disk_cleanup/main.py scan --execute
    ```

## 🛠️ 开发与测试

本项目使用 `pytest` 和 `pyfakefs` 进行安全测试（在内存虚拟文件系统中测试，不触及真实磁盘）。

**运行测试：**

```bash
python -m pytest tests/
```

## 📁 目录结构

* `src/disk_cleanup/`: 源代码
  * `scanner.py`: 扫描核心逻辑（多线程、规则匹配）
  * `cleaner.py`: 清理逻辑（Dry Run 实现）
  * `models.py`: 数据模型定义
  * `cli.py`: Typer 命令行接口实现
* `tests/`: 单元测试

## ⚠️ 免责声明

尽管本工具包含多重安全检查（敏感目录保护、Dry Run 机制），但在执行真实删除操作前，请务必仔细检查扫描结果列表。开发者不对因使用本工具导致的数据丢失负责。
