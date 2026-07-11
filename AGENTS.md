# AGENTS.md

## Cursor Cloud specific instructions

### Repo layout / product
- This is a minimal Python project. The `main` branch currently contains only `README.md`; the actual program (`calculator.py`) lives on the `codex/-python` branch. If you need the app code, check out or merge that branch.
- The product is a single-file interactive console calculator (`calculator.py`, `calculate()` + `main()`), using only the Python 3 standard library. Prompts/messages are in Russian.

### Runtime
- Python 3 (3.12.x preinstalled). No package manager, lockfile, or third-party dependencies. `python` is not on PATH; use `python3`.

### Run / test / lint / build
- Run (interactive): `python3 calculator.py`.
- Run non-interactively (feed stdin), e.g. compute `6 * 7`: `printf '6\n*\n7\n' | python3 calculator.py`. Input order is: first number, operator, second number.
- No automated test suite or linter is configured. Byte-compile as a quick sanity check: `python3 -m py_compile calculator.py`. Optional ad-hoc lint: `python3 -m pyflakes calculator.py`.
- No build step (interpreted single file).
