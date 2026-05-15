# Repository Guidelines

## Project Structure & Module Organization

This repository contains a local-only Apple Photos export utility.

- `amazon_gallery_export.py` is the main Python CLI and contains the AppleScript snippets used to control Photos.
- `README.md` documents normal setup and usage.
- `AMAZON_GALLERY_EXPORT_PLAN.md` records the project plan and v1 behavior.
- `.venv/` is the project-local Python environment and is ignored by git.
- `.context/` is local agent/session metadata and should not be committed.

There is no formal test directory yet. Add tests under `tests/` if behavior grows beyond manual CLI verification.

## Build, Test, and Development Commands

Use the project-local virtual environment:

```sh
./.venv/bin/python --version
```

Check Python syntax:

```sh
./.venv/bin/python -m py_compile amazon_gallery_export.py
```

Inspect the Apple Photos album without exporting:

```sh
./.venv/bin/python amazon_gallery_export.py --dry-run
```

Create the staging album or populate it when needed:

```sh
./.venv/bin/python amazon_gallery_export.py --create-album
./.venv/bin/python amazon_gallery_export.py --populate-all
```

Run the exporter:

```sh
./.venv/bin/python amazon_gallery_export.py
```

## Coding Style & Naming Conventions

Use Python 3 standard-library code unless a dependency is clearly justified. Keep all Python work inside `.venv`; do not rely on global site packages. Follow PEP 8 conventions: 4-space indentation, `snake_case` functions/variables, `PascalCase` dataclasses, and descriptive constants for AppleScript blocks. Keep AppleScript snippets small and isolated in named constants.

## Testing Guidelines

At minimum, run `py_compile` after changes. For Photos behavior, prefer `--dry-run` before any mutating command. If adding tests, use `unittest` or `pytest` under `tests/`, with files named `test_*.py`. Mock `subprocess.run` for AppleScript calls rather than requiring Photos in automated tests.

## Commit & Pull Request Guidelines

The current history uses short imperative commit messages, e.g. `Add Apple Photos gallery exporter`. Continue that style.

Pull requests should include:

- A short summary of behavior changed.
- Manual verification commands run.
- Notes on any Photos, Automation, or filesystem permission implications.
- Screenshots only if UI documentation changes.

## Security & Configuration Tips

Do not commit exported photos, manifests containing private filenames, `.context/`, `.venv/`, or local Photos library data. The tool should never write inside `~/Pictures/Photos Library.photoslibrary`; use Photos automation and local staging folders only.
