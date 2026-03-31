# Omni Tagger

一个多功能的媒体打标 CLI 工具，使用自定义深度学习模型（例如 DeepDanbooru）为图片、动画和视频自动添加标签，并与 Hydrus 媒体服务器无缝集成。

## 功能特性

- **多格式支持**：支持图片和视频（通过抽帧）打标。
- **模型无关**：兼容任何 ONNX 格式的模型；预配置支持 DeepDanbooru。
- **Hydrus 集成**：从 Hydrus 实例中按哈希拉取媒体文件，并将预测的标签推送回去。
- **剪贴板就绪**：直接从剪贴板读取 SHA‑256 哈希值，快速操作。
- **批量处理**：一次运行中为多个文件打标，并显示进度条。
- **自动命名空间分配**：可选地为标签添加基于分类的命名空间前缀（例如 `character:`、`rating:`）。
- **分级检测**：支持输出分级分数（safe、questionable、explicit 等）的模型。
- **可扩展的注册表**：将自定义模型放入 `models/` 目录，并配置 `metainfo.yaml` 即可添加。

## 安装

### 前置要求

- Python ≥ 3.11
- CUDA 12.1（可选，用于 GPU 加速）
- 运行中的 Hydrus 实例（如需使用 Hydrus 集成功能）

### 使用 uv（推荐）

本项目使用 [uv](https://github.com/astral-sh/uv) 进行依赖管理和打包。

1. 克隆仓库：
   ```bash
   git clone https://github.com/your‑username/omni‑tagger.git
   cd omni‑tagger
   ```

2. 以可编辑模式安装包：
   ```bash
   uv pip install -e .
   ```

   这将安装 `pyproject.toml` 中列出的所有依赖，包括 CUDA 可用时的 GPU 版 PyTorch 和 ONNX Runtime。

### 使用 pip

如果习惯使用 pip，也可以从本地目录安装：

```bash
pip install -e .
```

## 使用方法

安装后，可使用 CLI 命令 `hydrus`。

### 1. 配置 Hydrus

在项目根目录（或用户配置目录）创建 `.env` 文件，填入以下变量：

```env
HYDRUS_API_KEY=your_access_key_here
HYDRUS_ENDPOINT=http://localhost:45869
HYDRUS_TAG_SERVICE=my tags
```

也可以直接设置对应的环境变量。

### 2. 注册模型

Omni Tagger 会在 `models/` 目录（首次运行时自动创建）中寻找模型。每个模型必须是一个子目录，包含：

- `metainfo.yaml` – 模型元数据（见下方示例）
- ONNX 模型文件
- 标签列表文件（CSV 或 TXT）

示例 `metainfo.yaml`：

```yaml
name: "deepdanbooru"
checkpoint_path: "model.onnx"
tag_path: "tags.csv"
is_rating: false
num_rating: 0
height: 512
width: 512
```

将模型文件夹放在 `models/` 下（例如 `models/deepdanbooru/`）。工具启动时会自动构建注册表。

### 3. 从 Hydrus 打标

主要命令是 `hydrus eval`。该命令从剪贴板（或命令行参数）读取 SHA‑256 哈希值，并为对应的媒体文件打标。

```bash
# 复制一些哈希值到剪贴板，然后运行：
hydrus eval --threshold 0.35 --enable-auto-namespace
```

选项说明：
- `--threshold` – 接受标签的置信度阈值（默认：0.35）
- `--enable-auto-namespace` – 自动根据标签分类添加命名空间前缀
- `--rating-only` – 仅输出分级标签，跳过普通标签

也可以直接将哈希值作为参数传入：

```bash
hydrus eval abc123def... xyz789...
```

### 4. 列出已注册的模型

```bash
hydrus print_model
```

显示当前注册的所有模型的详细信息。

### 5. 独立使用打标引擎（不依赖 Hydrus）

你也可以通过编程方式使用打标引擎。从 `omni_tagger.modules.tagger` 导入 `TaggerModel`，并参考源代码中的示例。

## 配置文件

- **Hydrus 配置**：位于 `~/.config/omni‑tagger/hydrus.yaml`（或通过环境变量）。数据结构请参考 `src/omni_tagger/config/hydrus.py`。
- **日志**：写入 `logs/image‑renamer.log`（每周滚动）。

## 模型注册表详情

注册表通过扫描 `models/` 目录下包含 `metainfo.yaml` 的子目录构建。YAML 文件至少需要定义：

- `checkpoint_path` – 模型目录内 ONNX 文件的相对路径
- `tag_path` – 标签列表文件的相对路径（CSV 或 TXT）
- `is_rating` – 布尔值，指示模型是否输出分级分数
- `num_rating` – 分级类别数量（当 `is_rating` 为 true 时）
- `height` / `width` – 模型期望的输入尺寸

## 开发

### 项目结构

```
src/omni_tagger/
├── __main__.py          # CLI 入口点（Typer 应用）
├── modules/
│   ├── tagger/          # 核心打标逻辑（TaggerModel、ONNX 包装器）
│   └── hydrus/          # Hydrus API 客户端
├── config/              # 配置加载器
└── utils/               # 工具函数
```

### 运行测试

目前尚未设置正式的测试套件，欢迎贡献。

### 代码风格

项目使用 `black` 进行格式化，`ruff` 进行代码检查。提交前请运行：

```bash
black .
ruff check --fix .
```

## 贡献

1. Fork 本仓库。
2. 创建功能分支。
3. 实现更改并添加适当的测试。
4. 确保代码通过格式化和代码检查。
5. 提交 Pull Request，并清晰描述变更内容。

## 许可证

MIT – 详见 `LICENSE` 文件（如果存在）。

## 致谢

- [DeepDanbooru](https://github.com/KichangKim/DeepDanbooru) 提供预训练的打标模型。
- [Hydrus Network](https://hydrusnetwork.github.io/hydrus/) 提供优秀的媒体服务器 API。
- [Typer](https://typer.tiangolo.com/) 提供优雅的 CLI 框架。
- [ONNX Runtime](https://onnxruntime.ai/) 提供高效的模型推理。