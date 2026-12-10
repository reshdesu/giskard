# Runs inside the giskard-win11 VM over SSH (build-vm.sh does this after Windows setup).
# Installs Python 3.12 + Git, clones giskard, installs it in a venv and runs the tests.
# Safe to run again: it updates the clone and re-runs the tests.
$ErrorActionPreference = 'Stop'
$repo = if ($env:GISKARD_REPO) { $env:GISKARD_REPO } else { 'https://github.com/reshdesu/giskard.git' }
$branch = if ($env:GISKARD_BRANCH) { $env:GISKARD_BRANCH } else { 'main' }
$dir = "$env:USERPROFILE\giskard"
foreach ($id in 'Python.Python.3.12', 'Git.Git') {
  winget list --id $id -e --source winget --accept-source-agreements | Out-Null
  if ($LASTEXITCODE -ne 0) {
    winget install --id $id -e --source winget --silent --accept-source-agreements --accept-package-agreements
    if ($LASTEXITCODE -ne 0) { throw "winget install $id failed ($LASTEXITCODE)" }
  }
}
# winget does not refresh PATH in this session
$env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
if (Test-Path "$dir\.git") { git -C $dir fetch -q origin $branch; git -C $dir checkout -q -B $branch FETCH_HEAD }
else { git clone -q -b $branch $repo $dir }
if (-not (Test-Path "$dir\.venv")) { py -3.12 -m venv "$dir\.venv" }
& "$dir\.venv\Scripts\python.exe" -m pip install -q --upgrade pip
& "$dir\.venv\Scripts\python.exe" -m pip install -q -e "$dir[windows,ui,dev]"
Push-Location $dir
& "$dir\.venv\Scripts\python.exe" -m pytest -q 2>&1 | Tee-Object C:\giskard-tests.txt
$code = $LASTEXITCODE
Pop-Location
"pytest exit $code" | Tee-Object C:\giskard-tests.txt -Append
exit $code
