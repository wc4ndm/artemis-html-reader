# Contributing / 贡献指南

Thank you for helping improve Artemis HTML Reader. Bug reports, compatibility
reports, documentation fixes and small reproducible improvements are welcome.

## Development

Use Python 3.11 or newer. From a clean checkout:

```console
python -m pip install -e .
python -m unittest discover -s tests -v
artemis-reader --help
```

- Open an issue for substantial changes before implementing them.
- Work on a separate branch and keep each pull request focused.
- Add a regression test for bug fixes; use the original synthetic AST fixtures
  in `tests/ast_factory.py` or small, newly written examples.
- Update English and Chinese documentation if the CLI or file formats change.
- Include the motivation, test commands and actual results in the PR.
- Review AI-assisted changes before submission; disclose relevant limitations.

## Input and content boundaries

Never commit proprietary scripts, game assets, local whitelists containing
private paths, generated readers, secrets, or personal data. Use synthetic
reproductions in issues and tests. Image review remains manual. Report security
issues privately following [SECURITY.md](SECURITY.md).

## 中文说明

欢迎提交可复现的 Bug、兼容性反馈、文档和测试改进。使用 Python 3.11+
运行上述测试。请创建独立分支，保持 PR 聚焦，并如实记录测试结果。
不要上传第三方游戏素材、私有路径、生成的阅读器或密钥；请使用原创
合成测试数据。安全漏洞请按 SECURITY.md 私下报告。
