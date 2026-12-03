# fridged backend

FastAPI + SQLAlchemy + SQLite. All business rules live here; the website and
the device only talk to this API.

## Requirements

- [uv](https://docs.astral.sh/uv/) for dependencies and virtual environments.
- Python 3.11 or newer. `uv` installs a suitable one if you don't have it.

## First-time setup

```bash
cd backend
uv sync                 # creates .venv and installs the exact locked versions
uv run alembic upgrade head   # creates fridged.db with the tables
```

## Running commands

`uv run <command>` uses the project's environment without activating anything,
which is what CI does too:

```bash
uv run pytest
uv run ruff check .
```

If you prefer an activated shell, `source .venv/bin/activate` also works and
then the `uv run` prefix can be dropped. The examples below use `uv run`.

## Run the API

```bash
uv run uvicorn app.main:app --reload
```

- Health check: http://localhost:8000/api/health
- Interactive docs: http://localhost:8000/docs
- Reach it from your phone on the home network: add `--host 0.0.0.0` and use the Mac's IP.
- Stop with Ctrl+C.

## Tests

```bash
uv run pytest                  # all tests
uv run pytest -x               # stop at the first failure
uv run pytest -k unknown       # only tests with "unknown" in the name
uv run pytest --tb=short       # shorter tracebacks
uv run pytest --cov            # with coverage, as CI runs it
```

Coverage settings live in `pyproject.toml`. The build fails below 95%, and
branch coverage is on, so both sides of every `if` need exercising. `--cov`
lists the lines that were never run.

## Lint and format

```bash
uv run ruff check . --fix
uv run ruff format .
```

Run both before every commit, or CI will fail on them.

## Database and migrations

```bash
uv run alembic revision --autogenerate -m "describe the change"   # then READ the new file
uv run alembic upgrade head        # apply all migrations
uv run alembic downgrade -1        # undo the last one
uv run alembic current             # which migration the database is on
uv run alembic history             # list of migrations
uv run alembic check               # do the migrations match the models?

sqlite3 fridged.db ".schema"                          # show the tables
sqlite3 fridged.db "SELECT * FROM products;"          # look at data
```

Changing a model does nothing to an existing database until a migration is
generated and applied. `alembic check` is what CI uses to catch a forgotten one.

Reset the development database (deletes all data):

```bash
rm -f fridged.db fridged.db-wal fridged.db-shm
uv run alembic upgrade head
```

## Dependencies

```bash
uv add <package>           # add a runtime dependency
uv add --dev <package>     # add a development-only dependency
uv lock --upgrade          # refresh the locked versions
uv sync                    # install whatever the lockfile says
```

`uv.lock` is committed and is the source of truth for versions. CI runs
`uv sync --locked`, which fails if the lockfile doesn't match `pyproject.toml`,
so commit both together whenever a dependency changes.

## Configuration

Environment variables (or a local `.env`, not committed):

| Variable               | Default                  |
| ---------------------- | ------------------------ |
| `FRIDGED_DATABASE_URL` | `sqlite:///./fridged.db` |
| `FRIDGED_TIMEZONE`     | `Europe/Stockholm`       |

Always run uvicorn, alembic and sqlite3 from `backend/`, since the default
database path is relative to the folder you start from.
