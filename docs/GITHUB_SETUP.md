# Repository and team setup

The shared repository is `SalmaMahameed/StockWise`. The repository owner manages visibility and invitations. Keep the repository private unless the team and supervisor explicitly approve publication.

## Add teammates

The owner can invite teammates in the repository settings under collaborator access. Invite their GitHub usernames, not passwords or access tokens. Each teammate must accept the invitation before using the private repository.

## Local setup

```powershell
git clone https://github.com/SalmaMahameed/StockWise.git
cd StockWise
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Use the root README to prepare local data and run the pipeline. Store source data and generated results locally, separately from tracked files. The Hebrew academic documents are shared separately.

## Suggested branch names

Use names such as `feature/data-quality`, `feature/dashboard`, `fix/forecast-validation`, and `docs/setup`. Open a pull request before merging. These are team conventions, not remotely enforced settings.

Do not commit database credentials or personal identification numbers. Collaborators, branch protection, CI workflows, releases, and deployment are not configured automatically by this initial import.
