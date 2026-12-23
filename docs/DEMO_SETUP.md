# Automatic local demo data setup

`prepare_demo.py` replaces manual copying of the demonstration files. It installs only:

- `data/raw/`
- `outputs/`
- `reports/`
- `database/stockwise.db`

The ZIP is not stored in this GitHub repository. Download the original
`StockWise_Semester_A_Full_Package.zip` shared in the project conversation.
Leave it as a ZIP; do not extract or copy folders manually.

## Windows / VS Code

From the cloned StockWise directory, update the code:

```powershell
git pull --ff-only
```

With the project's `.venv` already created:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements_demo.txt
.\.venv\Scripts\python.exe prepare_demo.py --start
```

For a new checkout without a virtual environment, first run `python -m venv .venv`.
The script searches the project, its parent directory, the working directory,
Downloads, and Desktop for the original package. Browser-renamed copies such as
`StockWise_Semester_A_Full_Package (1).zip` are supported. If needed, it opens a
file picker. For custom download locations, an explicit path also works:

```powershell
.\.venv\Scripts\python.exe prepare_demo.py --package "C:\Downloads\StockWise_Semester_A_Full_Package.zip" --start
```

After successful setup, open `http://127.0.0.1:8765`. Use `Ctrl+C` to stop the server.
For later launches, `python run_dashboard.py` in the same virtual environment is
sufficient. The original ZIP is only needed for installation, not ordinary launches.

## What the script protects

The complete ZIP is verified against this SHA-256 fingerprint before extraction:

```text
29c7221bc3bce7f4ca19da5177e9c147b96f6d45a514ee2dead6b234dad637ef
```

The installer uses the Python standard library. It does not download anything,
install dependencies, train models, edit source code, or upload files to GitHub.
Only the four approved locations are copied. Academic documents, source code,
SQL schema files, trained-model files, and the old web interface are not copied.
The Hebrew academic submission remains unchanged.

All files are staged and validated before installation. Identical existing files
are left untouched. If any destination file differs, the script stops before
copying any file. Do not delete local work just to bypass this protection; use a
separate checkout for the archived demo. Stop the dashboard before installing.

The installed data and outputs remain excluded from Git by the existing
`.gitignore`. Historical outputs may contain Hebrew text; the source dataset is
kept unchanged. Regenerate outputs with the current pipeline when English-only
output messages are needed. The original experiment results are not recalculated
or relabeled by this installer.

## Checks performed

The original package was installed in an isolated environment: 68 files were
copied and every installed SHA-256 matched the corresponding package member.
A second installation preserved all 68 identical files. SQLite `PRAGMA quick_check`
returned `ok`; the `sales` table contained 233,760 rows. Ten installer tests passed,
covering conflict handling, checksum rejection, path safety, source-file exclusion,
and binary preservation. This validates the installer here, not the team's Windows
machines and not a new forecasting experiment.

Run only the installer tests without a dataset or third-party dependencies:

```powershell
python -m unittest discover -s tests -p test_demo_setup.py -v
```

The full project test suite still requires the original dataset and generated
outputs as documented in the main README.
