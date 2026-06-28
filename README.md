# open-pdf-question-parser

`open-pdf-question-parser` 是一个面向本地 Windows 环境的 PDF 题库解析工具。当前实现由两部分组成：

- `src/` 下的 .NET 8 WPF 桌面应用
- `worker/` 下的 Python 3.12 PDF/OCR/导出工作器

项目当前主要用于扫描版医学题库 PDF 的页信息检测、页面分栏渲染、OCR 识别、题目结构化解析，以及 Word/Excel 导出。

## 项目功能

当前代码已经覆盖的能力如下：

- 选择本地 PDF 文件并检测基础信息
  - 页数
  - 文件大小
  - 是否存在文本层
  - PDF 类型（扫描版、文本版、混合版）
- 检测 OCR 运行设备
  - `auto`
  - `cpu`
  - `gpu`
- 将 PDF 页面渲染为图片，并按题干区 / 答案区分栏切图
- 对页面区域执行 OCR，生成标准化 OCR JSON
- 将 OCR 结果解析为结构化试题数据
  - 题干
  - 选项
  - 答案
  - 解析
  - 待人工复核标记
- 按页批量处理 PDF
  - 支持页码范围
  - 支持 OCR 缓存复用
  - 支持进度 JSONL 输出
- 导出结构化题目
  - Word (`.docx`)
  - Excel (`.xlsx`)

## 依赖环境

### 1. 操作系统

- Windows

原因：

- 桌面端是 WPF，目标框架为 `net8.0-windows`
- Python 虚拟环境默认按 Windows 路径约定查找 `.venv\\Scripts\\python.exe`

### 2. .NET 环境

- .NET SDK 8.x
- 支持 WPF 的 Windows 开发环境


### 3. Python 环境

- Python `3.12.x`
- 不支持 `3.13+`


### 4. Python 依赖包

工作器当前依赖：

- `pypdfium2==5.10.1`
- `Pillow==11.3.0`
- `numpy==2.3.5`
- `paddlepaddle==3.2.2`
- `paddleocr==3.7.0`
- `python-docx==1.2.0`
- `openpyxl==3.1.5`

开发测试依赖额外包含：

- `pytest==8.4.1`



### 5. OCR 相关说明

- 默认 OCR 引擎是 `paddle`
- 代码支持 `fake` 引擎，主要用于测试
- 设备模式支持自动选择 CPU / GPU

如果本机没有可用 GPU，项目会走 CPU 路径，但扫描版 PDF 的批量处理速度会明显下降。

## 项目结构

```text
open-pdf-question-parser/
├─ src/
│  ├─ MedicalQuestionParser.App/      # WPF 桌面应用
│  └─ MedicalQuestionParser.Core/     # 核心逻辑与 Python 工作器调用封装
├─ tests/
│  └─ MedicalQuestionParser.Core.Tests/  # .NET 单元测试
├─ worker/
│  ├─ medical_question_worker/        # Python CLI 与 OCR/解析/导出实现
│  └─ tests/                          # Python 测试
└─ MedicalQuestionParser.slnx
```

## 运行方式

### 桌面应用

先准备 Python 虚拟环境和依赖，再启动 WPF 应用。桌面应用会优先查找以下 Python：

- 环境变量 `MQP_PYTHON`
- 当前目录或上级目录中的 `.venv\Scripts\python.exe`
- 系统 `python`

典型流程：

```powershell
cd open-pdf-question-parser\worker
python -m venv ..\.venv
..\.venv\Scripts\python -m pip install -U pip
..\.venv\Scripts\python -m pip install -e .
..\.venv\Scripts\python -m pip install -r requirements-dev.txt
```

然后在仓库根目录执行：

```powershell
cd open-pdf-question-parser
dotnet build
```

### Python CLI

工作器暴露了这些命令：

- `inspect-pdf`
- `select-device`
- `render-page`
- `ocr-page`
- `parse-ocr`
- `process-pages`
- `export`

示例：

```powershell
cd open-pdf-question-parser\worker
..\.venv\Scripts\python -m medical_question_worker.cli inspect-pdf "D:\path\sample.pdf"
..\.venv\Scripts\python -m medical_question_worker.cli process-pages "D:\path\sample.pdf" --pages 1-20 --output "D:\path\artifacts\batch-1-20" --engine paddle --reuse-cache
```

## 测试

### .NET 测试

```powershell
cd open-pdf-question-parser
dotnet test
```

### Python 测试

```powershell
cd open-pdf-question-parser
.\.venv\Scripts\python -m pytest worker\tests
```

说明：

- 部分测试依赖本地样例 PDF 或渲染产物
- 如果样例文件不存在，这些测试会被 `skip`

## 当前边界

项目当前重点是“本地解析工具”，不是服务端系统


