# Artemis HTML Reader

Artemis HTML Reader is a generic Python toolkit for turning an Artemis AST collection into a self-contained HTML reader that can be opened offline. It inventories source files, assembles configured volumes and chapters, optionally uses a manually reviewed image whitelist, and produces a machine-readable verification report.

> **Repository scope:** this repository contains generic tooling, configuration examples, and documentation only. Game scripts, game assets, and generated readers do not belong in the repository. You must supply legally obtained files and ensure that you have the right to convert and use them.

![Synthetic reader demonstration](docs/images/synthetic-reader.png)

*The screenshot uses only the original synthetic AST and artwork from the test fixture.*

## Features

- **AST inventory:** scan an AST directory and write a JSON inventory for inspection and planning.
- **Configurable reading order:** define volumes and their ordered chapter lists in TOML.
- **Offline output:** build one self-contained `reader.html` for local reading without a web server.
- **Explicit image review:** use a JSON whitelist to record human-approved resources and their AST occurrences.
- **Repeatable QA:** verify a built reader against its AST, configuration, and optional whitelist, and write a JSON report.

## Scope and content policy

The project is intentionally content-agnostic. It does not ship, download, or solicit game scripts, extracted assets, or generated readers. Keep local source material and build products in ignored locations such as `game_data/`, `output/`, and `reader_build/`.

**HCG/image filtering is manual whitelist review, not automatic detection.** The toolkit does not identify adult imagery or other sensitive content for you. A reviewer must inspect candidate material and decide what may be included. A whitelist records those decisions; it is not a classifier, a safety guarantee, or a substitute for legal and editorial review.

## Requirements and installation

- Python 3.11 or newer
- `pip`

From the repository root, install the package in editable mode:

```console
python -m pip install -e .
```

The package uses a `src` layout and has no required runtime third-party dependencies. PNG, JPEG, and WebP images can be embedded directly; prepare any desired resizing or conversion before building.

## Quickstart

1. Place your **legally obtained** AST files in a local directory, for example `game_data/ast/`. This directory is ignored by Git.
2. Copy [the example configuration](examples/game.example.toml) to `game.toml` and adjust the title, language, volumes, and chapter filenames.
3. Inventory the source collection:

   ```console
   artemis-reader inventory --ast-dir game_data/ast --out inventory.json
   ```

4. Build the reader. Add `--whitelist whitelist.json` when using reviewed image entries:

   ```console
   artemis-reader build --ast-dir game_data/ast --config game.toml --out reader.html
   ```

   With a whitelist:

   ```console
   artemis-reader build --ast-dir game_data/ast --config game.toml --whitelist whitelist.json --out reader.html
   ```

5. Verify the generated HTML and inspect `qa.json`:

   ```console
   artemis-reader verify --ast-dir game_data/ast --config game.toml --whitelist whitelist.json --html reader.html --report qa.json
   ```

   If the build did not use a whitelist, omit `--whitelist` during verification as well.

Open `reader.html` in a browser after verification. The generated reader is a local build product and must not be committed.

## Configuration

Configuration is TOML. Volumes appear in declaration order, and chapters appear in the order listed:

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

`language` sets the HTML `lang` attribute; interface labels are currently Simplified Chinese. Reader content can be any UTF-8 text supported by the parser.

Chapter names identify AST files beneath `--ast-dir`. Start from [examples/game.example.toml](examples/game.example.toml) rather than storing a real game's configuration or content in the examples directory.

## Image whitelist

A whitelist records reviewed image entries. Each entry contains an `id`, the source `resource`, a local `path`, a `caption`, and one or more `occurrences` identifying the AST `file`, `block`, and `command_index`:

```json
{
  "images": [
    {
      "id": "event-scene",
      "resource": "event_scene",
      "ast_path": ":ev/demo/",
      "path": "media/event-scene.png",
      "caption": "Reviewed synthetic illustration",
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

The top-level object must contain an `images` array. `sha256` is the lowercase SHA-256 of the local image bytes; `block` is one-based and `command_index` is zero-based. `ast_path` is optional and, when present, is checked against the `bg` command.

The `path` value is relative to the directory containing `whitelist.json`, not to the shell's current working directory. Keep reviewed media beside the whitelist or in a subdirectory of that location. Occurrence filenames use the AST names referenced by the configuration.

Review every entry before including it. The whitelist format provides traceability for human decisions; it does not perform HCG detection, infer consent or age, assess copyright, or replace review of the generated reader.

## CLI contract

The command-line interface has three subcommands:

```text
artemis-reader inventory --ast-dir DIR --out inventory.json
artemis-reader build --ast-dir DIR --config game.toml [--whitelist whitelist.json] --out reader.html
artemis-reader verify --ast-dir DIR --config game.toml [--whitelist whitelist.json] --html reader.html --report qa.json
```

Square brackets mark an optional argument; do not type them literally.

- **`inventory`** scans `DIR` and writes `inventory.json`.
- **`build`** uses `game.toml` and, when supplied, `whitelist.json` to produce `reader.html`.
- **`verify`** checks `reader.html` against the selected inputs and writes `qa.json`.

## Architecture

The Python package uses a `src` layout, with importable code kept beneath `src/` and separated from tests and examples. Its processing model separates:

1. **Input and inventory** — discover AST inputs and record their structure.
2. **Configuration and review decisions** — read TOML volume/chapter ordering and optional whitelist entries.
3. **Reader assembly** — combine the selected AST content and reviewed resources into a self-contained HTML document.
4. **Verification** — inspect the generated reader and emit a JSON QA report.

The resulting data flow is:

```text
Legally obtained AST + game.toml + optional whitelist.json
                         |
                         v
                 self-contained reader.html
                         |
                         v
                       qa.json
```

`examples/` contains synthetic configuration only. Templates and examples remain trackable, while local game data and generated output are excluded by [.gitignore](.gitignore).

## Development tests

The test suite uses only original synthetic AST fixtures and standard-library `unittest`:

```console
python -m unittest discover -s tests -v
```

## Verification and responsible distribution

Run `verify` after every build and review `qa.json` before using or sharing the HTML. Verification is a technical consistency check; it is not a legal review, an accessibility certification, or automatic sensitive-content detection. Also open the reader offline and inspect its chapter order, links, images, and captions.

Only distribute a generated reader when you have the necessary rights to all included material. The MIT license for this toolkit does not grant rights to third-party games, scripts, images, or other assets.

## Security

See [SECURITY.md](SECURITY.md) for reporting guidance and local-file security considerations. Do not attach proprietary game material to public bug reports.

## License

Copyright (c) 2026 artemis-html-reader contributors. The project's original code and documentation are available under the [MIT License](LICENSE). Third-party source material and generated readers remain subject to their own rights and licenses.

[简体中文说明](README.zh-CN.md)

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for development and synthetic fixture guidance. Verification now also compares the complete HTML with a fresh render from the selected inputs; rebuild readers made by older versions or modified by hand before verification. Each image occurrence may be assigned to only one whitelist entry.
