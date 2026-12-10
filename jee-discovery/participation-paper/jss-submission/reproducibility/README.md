# Reproducing the frozen participation measurements

This package includes the original analysis and aggregate tables from [workspace-05 e76dd0e](https://github.com/djbu3/workspace-05/commit/e76dd0ee435a29843e80582bbb4b74410fb3211b). The directory layout preserves the programs' relative imports and dependencies on earlier frozen aggregate files. All scripts operate locally. The manuscript package adds new formatting, figure exports and verification of existing numbers. The scientific computations and their outputs were frozen before that work.

## Public check

From the directory containing this README, use Python 3.11 or later. No participant archive, credentials or network request is needed.

```sh
python3 -B jee-discovery/participation-paper/scripts/verify_release.py
```

This checks the frozen aggregate snapshot, cross-tool totals, both placement and account rank partitions, and consistency with the earlier phase tables. Exact counts are for the archive. A reviewer with only this public package can verify arithmetic and inspect definitions but cannot independently enumerate participant activity.

## Optional authorized reproduction

The prior research release records a successful clean reproduction. For an authorized verifier wishing to repeat it, the tested stack was CPython 3.14.4 and the versions in [requirements.txt](jee-discovery/participation-paper/requirements.txt). Install them in a separate environment, then pass the path to the approved original source checkout (revision f6ab796bd1b7ad52af4c3799f86696fec7cf503d).

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r jee-discovery/participation-paper/requirements.txt
.venv/bin/python -B jee-discovery/participation-paper/scripts/verify_release.py --source /path/to/authorized/workspace-02 --rerun
```

The verifier checks the byte count and SHA-256 digest of each of six Parquet inputs against the original transfer manifest. It creates a temporary directory, runs the Python role and collection analyses and the separate SQL inventory check, then compares all 15 regenerated aggregate tables after normalizing line endings. It never writes new records to the archive. A missing file or source digest mismatch should be investigated before interpreting a reproduction. No public data access route is established here.

## Files and measures

[roles_boundaries.py](jee-discovery/participation-paper/scripts/roles_boundaries.py) compares placement-relative roles and repository scopes. [collection.py](jee-discovery/participation-paper/scripts/collection.py) counts placement–actions, time-based sessions, distinct PRs, threshold classifications and ranks. [locate_omissions.py](jee-discovery/participation-paper/scripts/locate_omissions.py) checks for matching structured artifacts and event records in the focal inventory. Read the [aggregate CSVs](jee-discovery/participation-paper/tables/) alongside the main article. The copied render script supplies the original plotting functions. To build the current manuscript, editable documents and public artwork use the production scripts in the full JSS submission package.
