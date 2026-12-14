# Artemis HTML Reader

Artemis HTML Reader 是一个通用 Python 工具，用于把 Artemis AST 文件集合转换为可离线打开的自包含 HTML 阅读器。它可以盘点源文件、按照配置组织卷与章节、使用经人工审核的图片白名单，并生成机器可读的验证报告。

> **仓库范围：**本仓库只包含通用工具、配置示例和文档，不应收录游戏脚本、游戏资源或生成的阅读器。用户必须提供合法取得的文件，并确保自己有权转换和使用这些文件。

![合成阅读器演示](docs/images/synthetic-reader.png)

*截图仅使用测试夹具中的原创合成 AST 与图片。*

## 功能

- **AST 盘点：**扫描 AST 目录并输出 JSON 清单，便于检查和规划。
- **可配置阅读顺序：**通过 TOML 定义卷以及各卷内有序章节。
- **离线输出：**构建单个自包含 `reader.html`，无需 Web 服务器即可在本地阅读。
- **明确的图片审核：**用 JSON 白名单记录人工批准的资源及其 AST 出现位置。
- **可重复验证：**根据 AST、配置和可选白名单检查生成的阅读器，并输出 JSON 报告。

## 范围与内容约定

本项目保持内容无关，不提供、不下载也不征集游戏脚本、提取的游戏资源或生成的阅读器。请将本地源材料和构建产物放在 `game_data/`、`output/`、`reader_build/` 等已被 Git 忽略的位置。

**HCG／图片过滤采用人工白名单审核，不是自动检测。**工具不会替你识别成人图片或其他敏感内容。审核者必须检查候选材料并决定是否允许收录；白名单只记录这些决定，不是分类器或安全保证，也不能替代法律与内容审核。

## 环境要求与安装

- Python 3.11 或更高版本
- `pip`

在仓库根目录以可编辑模式安装：

```console
python -m pip install -e .
```

本包采用 `src` 布局，没有必需的第三方运行时依赖。PNG、JPEG 和 WebP 图片可以直接内嵌；如需缩放或转换格式，请在构建前自行处理。

## 快速开始

1. 将**合法取得**的 AST 文件放入本地目录，例如 `game_data/ast/`。该目录已被 Git 忽略。
2. 将[示例配置](examples/game.example.toml)复制为 `game.toml`，修改标题、语言、卷和章节文件名。
3. 盘点源文件：

   ```console
   artemis-reader inventory --ast-dir game_data/ast --out inventory.json
   ```

4. 构建阅读器；如需使用已审核的图片条目，添加 `--whitelist whitelist.json`：

   ```console
   artemis-reader build --ast-dir game_data/ast --config game.toml --out reader.html
   ```

   使用白名单时：

   ```console
   artemis-reader build --ast-dir game_data/ast --config game.toml --whitelist whitelist.json --out reader.html
   ```

5. 验证生成的 HTML，并检查 `qa.json`：

   ```console
   artemis-reader verify --ast-dir game_data/ast --config game.toml --whitelist whitelist.json --html reader.html --report qa.json
   ```

   如果构建时没有使用白名单，验证时同样省略 `--whitelist`。

验证完成后，用浏览器打开 `reader.html`。生成的阅读器属于本地构建产物，不得提交到仓库。

## 配置

配置使用 TOML。卷按照声明顺序排列，章节按照列表顺序排列：

```toml
title = "Synthetic Reader"
language = "zh"

[[volumes]]
title = "Volume 1"
chapters = ["01_prologue.ast", "02_branch.ast"]

[[volumes]]
title = "Volume 2"
chapters = ["03_epilogue.ast"]
```

`language` 用于设置 HTML 的 `lang` 属性；目前界面标签仍为简体中文。正文可以是解析器支持的任意 UTF-8 文本。

章节名指向 `--ast-dir` 下的 AST 文件。请从 [examples/game.example.toml](examples/game.example.toml) 开始编写配置，不要在示例目录存放真实游戏的配置或内容。

## 图片白名单

白名单用于记录已审核的图片条目。每个条目包含 `id`、源 `resource`、本地 `path`、`caption`，以及一个或多个 `occurrences`；出现位置通过 AST `file`、`block` 和 `command_index` 标识：

```json
{
  "images": [
    {
      "id": "event-scene",
      "resource": "event_scene",
      "ast_path": ":ev/demo/",
      "path": "media/event-scene.png",
      "caption": "经人工审核的合成插图",
      "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
      "occurrences": [
        {
          "file": "01_prologue.ast",
          "block": 1,
          "command_index": 0
        }
      ]
    }
  ]
}
```

顶层对象必须包含 `images` 数组。`sha256` 是本地图片字节的小写 SHA-256；`block` 从 1 开始，`command_index` 从 0 开始。`ast_path` 可选，提供时会与 `bg` 命令再次核对。

`path` 相对于 `whitelist.json` 所在目录解析，而不是相对于 shell 当前工作目录。请将审核后的媒体放在白名单旁边或其子目录中。`occurrences` 内的文件名使用配置所引用的 AST 名称。

收录前必须逐条审核。白名单格式只用于追溯人工决定，不会执行 HCG 检测，不会推断年龄或授权情况，不会判断版权，也不能替代对生成阅读器的检查。

## CLI 约定

命令行界面提供三个子命令：

```text
artemis-reader inventory --ast-dir DIR --out inventory.json
artemis-reader build --ast-dir DIR --config game.toml [--whitelist whitelist.json] --out reader.html
artemis-reader verify --ast-dir DIR --config game.toml [--whitelist whitelist.json] --html reader.html --report qa.json
```

方括号表示可选参数，实际输入时不要输入方括号。

- **`inventory`**：扫描 `DIR` 并写出 `inventory.json`。
- **`build`**：根据 `game.toml` 以及可选的 `whitelist.json` 生成 `reader.html`。
- **`verify`**：根据所选输入检查 `reader.html`，并写出 `qa.json`。

## 架构

Python 包采用 `src` 布局，可导入代码位于 `src/` 下，并与测试和示例分开。处理流程分为：

1. **输入与盘点**——发现 AST 输入并记录其结构。
2. **配置与审核决定**——读取 TOML 中的卷／章节顺序和可选白名单条目。
3. **阅读器组装**——将选定的 AST 内容与已审核资源整合为自包含 HTML 文档。
4. **验证**——检查生成的阅读器并输出 JSON QA 报告。

数据流如下：

```text
合法取得的 AST + game.toml + 可选 whitelist.json
                         |
                         v
                 自包含 reader.html
                         |
                         v
                       qa.json
```

`examples/` 仅包含合成配置。模板与示例仍可纳入版本控制，本地游戏数据和生成输出则由 [.gitignore](.gitignore) 排除。

## 开发测试

测试仅使用原创合成 AST 夹具和标准库 `unittest`：

```console
python -m unittest discover -s tests -v
```

## 验证与负责任的分发

每次构建后都要运行 `verify`，使用或分享 HTML 前检查 `qa.json`。验证属于技术一致性检查，不构成法律审查、无障碍认证或自动敏感内容检测。还应在离线环境中打开阅读器，人工检查章节顺序、链接、图片和说明文字。

只有在取得所有收录材料的必要权利后，才可分发生成的阅读器。本工具的 MIT 许可证不授予任何第三方游戏、脚本、图片或其他资源的权利。

## 安全

漏洞报告方式和本地文件安全注意事项见 [SECURITY.md](SECURITY.md)。请勿在公开问题报告中附加专有游戏材料。

## 许可证

Copyright (c) 2026 artemis-html-reader contributors。项目原创代码和文档依据 [MIT 许可证](LICENSE)提供。第三方源材料和生成的阅读器仍受其自身权利与许可证约束。

[English README](README.md)

## 参与贡献

开发流程与原创合成测试数据规范见 [CONTRIBUTING.md](CONTRIBUTING.md)。验证还会将完整 HTML 与依据当前输入重新生成的结果进行比较；旧版本或手动修改的阅读器请先重新构建。每个图片出现位置只能对应一条白名单记录。
