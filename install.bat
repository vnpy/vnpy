@ECHO OFF
SETLOCAL
SET "python=%~1"
SET "pypi_index=%~2"
IF NOT DEFINED python SET "python=python"
IF NOT DEFINED pypi_index SET "pypi_index=https://pypi.vnpy.com"
@ECHO ON

:: Upgrade pip & wheel
"%python%" -m pip install --upgrade pip wheel --index-url "%pypi_index%"
IF ERRORLEVEL 1 EXIT /B 1

:: Install VeighNa
"%python%" -m pip install --only-binary=ta-lib ".[gui]" --index-url "%pypi_index%"
