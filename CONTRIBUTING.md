# Contributing to StockWise

## Working agreement

Use English for source comments, technical documentation, issues, pull requests, and commit messages. Keep academic submission documents in Hebrew and outside this repository. Preserve original dataset column names and source contents.

The repository owner adds teammates separately. This guide does not grant permissions, invite collaborators, or enable branch protection.

Create an issue describing the task, owner, and acceptance criteria. Work on a separate branch and request a teammate's review before merging into `main`.

```powershell
git switch main
git pull --ff-only
git switch -c feature/inventory-alerts
# Make the change and run relevant checks.
git status
git add src/stockwise/webdata.py
git commit -m "Improve inventory alerts"
git push -u origin feature/inventory-alerts
```

Open a pull request after pushing. Add only intended files. Do not force-push shared history.

## Before requesting review

- Explain the change and link its issue.
- Run relevant tests and state which checks were not run. Full tests need local data and generated outputs.
- Preserve chronological validation and the forecast-origin information boundary.
- Do not commit credentials, personal identifiers, submission documents, raw datasets, databases, or large generated artifacts.
- Distinguish measured results, inherited experiment results, and planned work.
- Document new assumptions and any compatibility changes to file formats.

`.gitignore` does not remove already committed material and does not block manual browser uploads. Review files before sharing them.
