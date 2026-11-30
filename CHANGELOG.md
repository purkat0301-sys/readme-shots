# Changelog

Dates are Asia/Shanghai.

## [0.2.0] - 2026-11-30
- `check --diff`: for each screenshot whose output changed, prints a unified diff of the visible text (picture in the repo vs. what the command prints now). Both sides are read back from SVGs drawn by the same renderer, so only real output changes show; colour-only changes are named as such.
- `action.yml`: a composite GitHub Action that installs readme-shots into your Python and runs `check` (with `--diff` by default). This repo's CI runs it on its own screenshots and on a deliberately stale example.
- `.pre-commit-hooks.yaml` with a `readme-shots-check` hook (checked locally with `pre-commit try-repo`).
- The README's "drifted" screenshot now shows `check --diff`. All screenshots were rebuilt for 0.2.0.

## [0.1.0] - 2026-11-29
- `run`, `render`, `build` and `check` commands.
- ANSI colour, bold, dim, italic, underline; wrapping; truncation note; dark and light themes.
- `check` tells a changed command output from a changed renderer.
