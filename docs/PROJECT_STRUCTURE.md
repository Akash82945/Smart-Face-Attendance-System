# Project Structure

## Top-level layout

- `core/` - compatibility wrappers that forward to `src/services/`
- `web/` - legacy FastAPI app/templates/static (kept for compatibility)
- `src/` - professional source package
  - `src/ui/` - UI/web entrypoint aliases
  - `src/services/` - service-layer aliases
  - `src/cli/` - CLI entrypoint alias
- `data/` - users and generated attendance/model/dataset assets
- `scripts/` - operational scripts
  - `bootstrap_environment.bat`
  - `start_web_server.bat`
- `docs/` - project documentation
- `main.py` - optional CLI entry point
- `config.py` - project configuration constants

## Recommended workflow

1. Run `scripts/bootstrap_environment.bat` once.
2. Run `scripts/start_web_server.bat` for daily usage.
3. Keep generated data inside `data/`.
4. Keep UI files inside `web/templates` and `web/static`.
5. Prefer imports from `src/services` and `src/ui` in new code.
6. Use `src/ui/app.py` as the primary web app entrypoint.

## Notes

- Root-level `setup.bat` and `run_web.bat` are wrappers for compatibility.
