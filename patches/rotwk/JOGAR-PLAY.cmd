@echo off
setlocal DisableDelayedExpansion
if not exist "%~dp0..\lotrbfme2ep1.exe" (
  echo Copy this entire mod folder into the RotWK game folder.
  echo Copie esta pasta inteira para dentro da pasta do jogo RotWK.
  pause
  exit /b 1
)
if not exist "%~dp0FixedPlots-EXPERIMENTAL-v16.big" (
  echo Missing BIG file / Arquivo BIG ausente. Extract the entire ZIP.
  pause
  exit /b 1
)
pushd "%~dp0.."
if errorlevel 1 exit /b 1
start "" ".\lotrbfme2ep1.exe" -mod "%~dp0FixedPlots-EXPERIMENTAL-v16.big"
set "launchResult=%errorlevel%"
popd
exit /b %launchResult%
