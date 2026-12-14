# Runs the Python test suite inside WSL, where Home Assistant can be installed.
# Usage: .\tools\run-tests.ps1 [pytest args]
$ErrorActionPreference = "Stop"
$pytestArgs = $args -join " "
wsl -e bash -lc "cd /mnt/d/git_local/ha-wortuhr && export UV_PROJECT_ENVIRONMENT=.venv-linux && uv run pytest $pytestArgs"
exit $LASTEXITCODE
