# AGENTS.md

### Configuration

- No constants in Python files: put all domain values and magic numbers — URLs, column names, paths, EPSG codes, thresholds, plot styling, output settings — in a dedicated thematic config
- Organize large configs into capitalized top-level sections (e.g. `MODEL:`, `WFS:`, `PATHS:`); capitalize sections consistently even in small configs.
- Load YAML through a single typed loader using dataclasses and `yaml.safe_load`. Do not add a config library dependency; loading `.env` files with python-dotenv is the allowed exception.
- Keep purely structural Python values in code: module loggers, type aliases, the `if __name__ == "__main__":` guard, and control-flow literals such as `0`, `1`, `True`.

### Structure

- Organize code into cleanly structured classes/dataclasses rather than loose module-level functions.
- Put extra helper functions in `<topic>_utils.py` next to the topic they support.

### Logging

- Log through the standard library `logging` module, never `print`.
- Give every module a module-level logger as `logging.getLogger(__name__)`; keep it in code rather than in config.
- Configure handlers, level and format once at the application entry point, reading the values from the thematic config.
- Write short, human-friendly messages of one line: say what happened and what it means for the person running the app, not internal identifiers.
- Log expected failures at warning and unexpected ones with `logger.exception` so the traceback stays attached; never log the same event twice.

### Project packaging

- Manage the repository with `uv`: declare all project metadata and dependencies in `pyproject.toml`, commit `uv.lock`, and build the environment with `uv sync`.
- Keep the repository an installable Python package using the `src/<package>/` layout with an `__init__.py` in the package root.
- Add runtime dependencies with `uv add` and development dependencies with `uv add --dev`; never hand-edit dependency constraints in `pyproject.toml`.
- Run every Python command through `uv run`, e.g. `uv run pytest` or `uv run python -m <package>`; never rely on a globally installed interpreter or packages.
- Declare command-line entry points in `pyproject.toml` under `[project.scripts]` rather than shipping ad-hoc scripts.

### README

- Keep `README.md` short and human-friendly: open with what the project offers, then explain how to set it up and how to run it.
- Start setup with installing `uv` itself, then `uv sync`, then the command that runs the project; assume a reader who has never seen the codebase.
- Write in plain language and avoid jargon; the reader should understand the point of the project before any implementation details.
- When the project grows, move detailed aspects into thematic documents such as `docs/<topic>.md` and link them from `README.md`, keeping `README.md` a short overview.

### Version control

- Do not use git worktrees; make changes in the repository checkout directly.

### Docstrings and inline comments

- Every module, class, function and method (including private helpers) has a docstring of exactly one line, in the imperative mood.
- No multi-line `Args:`/`Returns:`/`Attributes:` blocks
- No inline comments, even short ones - important information which is not present in docstring should be present in the README.md or other docs it links.

### Typing

- Annotate every function signature and return type, including `-> None`.
- No bare `dict`, `list`, `tuple` or `Any` annotations; parameterize them (e.g. `dict[str, int]`).
- Prefer `X | None` over `Optional[X]`.

### Verification

- Add or update tests for new or changed logic.
- Run `uv run pytest` before reporting work as done.
- Do not add lint/type-check tooling configuration unless explicitly asked.

## Agent skills

### Issue tracker

Issues and specs live as markdown files under `.scratch/<feature>/`. See `docs/agents/issue-tracker.md`.

### Triage labels

The five canonical triage roles use their default names. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root. See `docs/agents/domain.md`.