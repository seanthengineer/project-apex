# Python production dependencies

The production target is CPython 3.13 on x86-64 Linux. Use
`production-linux-py313.txt` with pip hash checking and binary wheels only.
The lock contains the FastF1 research runtime, the Trackside extra and setuptools
for the editable checkout installation. The deployment process is described in
[the Azure runbook](../deploy/azure/README.md).

On 18 December 2026 the lock resolved 51 distributions. The existing audited
scientific versions, including FastF1 3.9.2, NumPy 2.5.4, pandas 2.3.3 and
SciPy 1.18.1 (a transitive dependency), were retained. The owner approved
changing the filelock constraint to `>=4.6.2,<5`. The local Windows 3.13
resolver selected the same 51 versions and the lock's hashes also cover its
tested wheels. Linux is the deployment target.

Regenerate deliberately with uv 0.13.13 (or a reviewed newer resolver).
The existing output preserves current pins by default. Review any changed
versions or hashes, repeat the vulnerability audit, and run the complete
regression suite before updating the release.

```sh
uv pip compile pyproject.toml requirements/production-build.in \
  --extra trackside --python-version 3.13 \
  --python-platform x86_64-unknown-linux-gnu --only-binary :all: \
  --generate-hashes --no-annotate --no-header \
  --output-file requirements/production-linux-py313.txt
```

## Security verification

The previous audit reported 40 filelock advisories for version 3.32.7. The
[GitHub Advisory Database](https://api.github.com/advisories?ecosystem=pip&affects=filelock&per_page=100)
returned 51 filelock records on 18 December 2026. Each of the 40 earlier
findings matched a record whose affected-version range includes 3.32.7.
None of the 51 recorded ranges contains 4.6.2. The
[verification table](filelock-advisories-2026-12-18.csv) retains each record's
identifier, range and patched version for reproduction. A version match does
not establish exploitability for every application or lock type.

Selected authoritative records include the
[native Unix lock file issue](https://github.com/tox-dev/filelock/security/advisories/GHSA-69hj-f68j-2879),
the [SQLite lock database issue](https://github.com/tox-dev/filelock/security/advisories/GHSA-v4x8-3wr5-3wq8)
and the [strict soft-lock issue](https://github.com/tox-dev/filelock/security/advisories/GHSA-gqj6-5294-r46r).
Published fixes span releases through 4.3.0. The
[4.6.2 release](https://github.com/tox-dev/filelock/releases/tag/4.6.2) includes
subsequent lock-lifecycle fixes and
[PyPI metadata](https://pypi.org/project/filelock/4.6.2/) confirms Python 3.13
compatibility. The private state-directory guard remains in place.

An isolated pip-audit invocation checked all 51 locked distributions against the
PyPI advisory service and reported zero known vulnerabilities (exit status 0).
Repeat the audit at release time, since advisory records can change.

```sh
uv tool run --isolated --from pip-audit pip-audit --disable-pip --no-deps \
  -r requirements/production-linux-py313.txt
```

The Python CI job installs this runtime lock first and maintains its version
constraints when installing the development tools. The development packages
themselves and the Python interpreter patch version are outside this
production lock. Production installation does not require the development extra.
