# Contributing to Hyperglass

Hyperglass is maintained by the community. Contributions must preserve deployment compatibility for the Python package, CLI and configuration interfaces.

## Before opening a pull request

- Read the relevant documentation and tests before changing behaviour.
- Explain the user-visible problem and the approach taken to solve it.
- Add or update tests for behaviour that can be tested automatically.
- Update the documentation when configuration, installation, or user-visible behaviour changes.
- Remove credentials, tokens, private keys, and private network details from examples and issue reports.
- Report security vulnerabilities privately as described in [SECURITY.md](SECURITY.md), not in a public issue or pull request.

## Pull request scope

Small, focused pull requests are easier to review, revert and bisect.

- Keep each pull request to one concern. Open separate pull requests for unrelated fixes, features, or toolchain changes.
- Put generated fixtures and other generated files in their own commit, separate from the change that needs them.
- Release pull requests change only the version and the changelog. Merge runtime changes in their own pull requests first.
- Tag a release on the release pull request's merge commit on `main`, after the `main` run for that commit has published its `sha-<commit>` image. The tag run promotes that image instead of building a new one. It fails for a commit that `main` did not publish, or when the tag differs from the version that commit declares (`uv run python version.py <version>` sets it). The Python version is written only in `hyperglass/constants.py`: `pyproject.toml` reads it from there and `uv.lock` does not record it. `version.py` writes it there, writes the SemVer form to both `package.json` files and the release pins, and regenerates the UI test fixture, which embeds the version, so run it with the project's development dependencies installed. Tag within seven days of the merge: a weekly job deletes `sha-<commit>` images older than seven days, except the newest of them, and a deleted image cannot be promoted.
- Title pull requests as conventional commits, such as `fix(api): ...` or `feat(ui): ...`. The title sets the pull request's type label (`feat` gets `feature`, `fix` gets `bug`; see the `autolabeler` rules in `.github/release-drafter.yml`), and the changed paths add area labels (`.github/labeler.yml`). Labels are only added, never removed, so a label set by hand stays.
- Each merge into `main` updates one draft release, named "Unreleased", with the pull requests merged since the last published release, grouped by type. Don't publish or edit that draft by hand, and don't keep any other draft release that isn't a pre-release: Release Drafter updates the first one it finds. Pushing the `v*` tag creates the release, with the tag's CHANGELOG section first, the pull requests up to the tagged commit below, the Python distributions attached, and marked as a pre-release for `-rc`, `-alpha` and `-beta` tags, then deletes the draft.
- When you carry work over from another pull request, keep the original author on those commits or add a `Co-authored-by:` trailer.
- Every pull request to `main` needs an approving review from someone other than its author.

## Development standards

- Format Python and order its imports with Ruff. Ruff also adds the `# Standard Library`, `# Third Party`, `# Project` and `# Local` heading above each import section. CI runs `ruff format --check .` and `ruff check .`, which includes import order and headings, and fails on any difference.
- Keep Ruff and the frontend lint, formatting, type, and test checks clean.
- Keep text visible to administrators and users configurable unless there is a clear reason not to.
- Keep the UI usable on desktop and mobile and preserve accessible labels and controls.
- Include IPv6 handling when adding or changing network device support.
- Keep device queries non-blocking and avoid introducing work on the event loop that can wait on a network device.
- Keep public documentation factual and include the exact commands needed to reproduce an installation or bug.

## Local checks

Python dependencies are locked in `uv.lock`. Install them, including the development group and the UI extra, with [uv](https://docs.astral.sh/uv/):

```shell
uv sync --extra ui
```

After changing dependencies in `pyproject.toml`, run `uv lock` and commit `uv.lock` with the change; CI installs with `--locked` and fails if the two disagree.

The backend tests use an isolated in-memory Redis fixture, `fakeredis[lua]`, from the development group:

```shell
uv run pytest hyperglass --ignore hyperglass/plugins/external
```

Ruff formats the Python code and orders its imports. Fix both, then run the same checks as CI:

```shell
uv run ruff format .
uv run ruff check --select I --fix .
uv run ruff format --check .
uv run ruff check .
```

`uv run task format` and `uv run task sort` run the first two over `hyperglass/` only.

The UI checks run from `hyperglass/ui`:

```shell
pnpm install --frozen-lockfile
pnpm run format:check
pnpm run lint
pnpm run typecheck
pnpm run test
```

The UI tests read `hyperglass/ui/__tests__/fixtures/config.json`, generated from the configuration in `.tests/ui-fixture/`. After a change to the UI parameters, their defaults or the frontend `Config` type, regenerate it from the repository root and commit the result. CI fails when the committed file is out of date.

```shell
python .tests/ui-fixture/generate.py
```

The UI's types for `hyperglass.json` and for query responses are generated from the backend models: `hyperglass/ui/types/schema.json` holds their JSON schema, and `hyperglass/ui/types/generated.ts` the types generated from it. Do not edit either file by hand. After a change to the UI parameters, a query response or the structured output models, regenerate both from the repository root, with the UI dependencies installed, and commit the result. The backend tests fail when the schema is out of date, and the UI tests fail when the types do not match the schema.

```shell
python .tests/ui-types/generate.py
```

The internal Python package and CLI remain named `hyperglass`. Do not rename imports, environment variables, configuration paths, service names, or CLI commands as part of a documentation or public-brand change unless the change explicitly includes a migration plan.
