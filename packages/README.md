# packages

The shared libraries and the app layer, kept apart from the entry points in `apps/`. Python packages are members
of the uv workspace defined in the root `pyproject.toml`. Layers import only to the
right: `apps -> portfolio -> utilities-kit`. utilities-kit is not here: it is the shared
[utilities-kit](https://github.com/theYockaman/utilities-kit) (`utilities_kit`), installed from the wheel in
[vendor/](../vendor/README.md).

## Folder contents

- [portfolio/](portfolio/README.md) - The app layer: `core/` (config, paths, database, lifecycle, jobs, CLI) and
  `features/` (one folder per domain, found by convention).

## Rules

- `portfolio` is the only package that knows what the app is.
- Each package has its own `pyproject.toml`, `README.md`, `src/` and `tests/`.
- A helper free of app concepts that every app could use belongs in utilities-kit: add it there (with tests), then
  update the vendored wheel. Until then keep it in `portfolio/core/`.
