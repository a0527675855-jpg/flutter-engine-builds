# flutter-engine-builds

Public build farm for Flutter engines with extra root certificates (`libflutter.so`).


- **Build**: Actions → *Build Flutter Engine (extra roots)* → inputs `engine_hash`, `android_cpu`.
- **Output**: a workflow artifact `engine-<cpu>-<engine_hash>` (kept 1 day). No public release.

## One build per engine

Each run starts with a `check` job (`tools/engine_dedup.py`):

- If the engine artifact already exists, the build is skipped and the callback runs right away.
- If another run is already building the same engine (`engine-<cpu>-<hash>`), this run does not build.
  Its `wait` job waits for that build, then runs this run's own callback (e.g. for another package).
- The callback runs even if the build failed: the requesting workflow then fails with a clear error
  (engine still missing), so it never stays on a "successful" run that stopped for the engine.
- If another active run already has the very same callback inputs, this run does nothing.

Re-running an old run replays its original commit. To pick up fixes from `main`, start the workflow
again with *Run workflow* instead of *Re-run*.

## CI

`.github/workflows/ci.yml` runs on every PR and on pushes to `main`: actionlint, Python unit tests
(`tests/`, including the security-context patch against both Dart source shapes) and the certificate check.
