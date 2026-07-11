# AGENTS.md

## Cursor Cloud specific instructions

### Overview
- The default `main` branch contains only `README.md`. The actual application — a single, dependency-free Python console calculator (`calculator.py`) — lives on the `origin/codex/-python` branch.
- There are no package managers, dependency manifests, services, databases, or build tooling. It is pure Python 3 standard library.

### Environment
- Python 3 is preinstalled (`python3 --version` → 3.12.x). No dependencies to install.

### Running the app
- The app is interactive (reads from stdin via `input()`), so pipe input to run it non-interactively.
- From the `codex/-python` branch: `printf '2\n+\n3\n' | python3 calculator.py` (first number, operator, second number). Supported operators: `+ - * /`.
- To run it without switching branches: `git show origin/codex/-python:calculator.py > /tmp/calculator.py` then pipe input to `python3 /tmp/calculator.py`.

### Lint / test / build
- There is no lint config or test suite. The closest check is a syntax compile: `python3 -m py_compile calculator.py`.
