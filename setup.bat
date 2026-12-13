@echo off
rem No `chcp` here on purpose: changing the console code page makes cmd lose its
rem place in this file, so every `goto :label` after it fails with "cannot find the
rem batch label". All messages below are ASCII, so the code page never matters.
setlocal EnableExtensions DisableDelayedExpansion
title CIS341 Project 2 - setup
cd /d "%~dp0"

echo ============================================================
echo  CIS341 Group 06 - Searchable Photo Gallery : setup
echo  Folder: %CD%
echo ============================================================
echo.

if not exist "pyproject.toml" goto :wrong_folder

rem ------------------------------------------------------------------
rem 1. Find a Python 3.12 interpreter.
rem    `py` ships with python.org installs only; a machine whose Python
rem    came from the Microsoft Store has `python` but no `py`. Try both,
rem    and stop with a readable reason instead of failing three lines later
rem    on a .venv\Scripts\python.exe that was never created.
rem ------------------------------------------------------------------
set "PY="
set "PYVER="

py -3.12 -V >nul 2>&1
if not errorlevel 1 (
    set "PY=py -3.12"
    for /f "tokens=2" %%v in ('py -3.12 -V 2^>^&1') do set "PYVER=%%v"
    goto :have_python
)

python -V >nul 2>&1
if errorlevel 1 goto :no_python
for /f "tokens=2" %%v in ('python -V 2^>^&1') do set "PYVER=%%v"
echo %PYVER% | findstr /b /c:"3.12." >nul
if errorlevel 1 goto :wrong_python
set "PY=python"

:have_python
echo [ OK ] Interpreter: %PY%  (Python %PYVER%)
echo.

rem ------------------------------------------------------------------
rem 2. Create .venv, or reuse the one that is already there.
rem    pyproject.toml pins requires-python = ">=3.12,<3.13", so a venv built
rem    from any other interpreter is rejected at the pip step. Rebuilding is
rem    offered, never done silently: deleting a folder is the user's call.
rem ------------------------------------------------------------------
if not exist ".venv\Scripts\python.exe" goto :make_venv

".venv\Scripts\python.exe" -c "import sys; sys.exit(0 if sys.version_info[:2]==(3,12) else 1)" >nul 2>&1
if errorlevel 1 goto :ask_rebuild
echo [SKIP] .venv already holds Python 3.12.
goto :install

:make_venv
echo [1/4] Creating .venv ...
%PY% -m venv .venv
if errorlevel 1 goto :fail_venv
if not exist ".venv\Scripts\python.exe" goto :fail_venv

:install
rem The pip step below is silent for minutes on a slow link. This banner is
rem ASCII only and drawn with '#', so it survives any console code page.
echo.
echo ##############################################################
echo #                                                            #
echo # !!!!  DO NOT CLOSE THIS WINDOW WHILE STEP 2 RUNS  !!!!     #
echo #                                                            #
echo # pip downloads about 300 MB and prints nothing while it     #
echo # works. The line "Installing collected packages" can sit    #
echo # there for several minutes - that is pip unpacking torch,   #
echo # not a crash, and not a finished install.                   #
echo #                                                            #
echo # The window title switches to "Installing dependencies"     #
echo # so the taskbar shows the step is still running. It goes    #
echo # back to "CIS341 Project 2 - setup" when pip ends.          #
echo #                                                            #
echo # Nothing is wrong. Wait for the next line: [3/4]            #
echo #                                                            #
echo ##############################################################
echo.
echo [2/4] Installing dependencies (about 300 MB on the first run) ...
title Installing dependencies - this can take several minutes
".venv\Scripts\python.exe" -m pip install -e .
title CIS341 Project 2 - setup
if errorlevel 1 goto :fail_pip

echo [3/4] Unpacking the 50 sample photos and the 8 video clips ...
".venv\Scripts\python.exe" tools\unpack_sample.py
if errorlevel 1 goto :fail_unpack
".venv\Scripts\python.exe" tools\unpack_videos.py
if errorlevel 1 goto :fail_unpack_video

rem ------------------------------------------------------------------
rem 3. Prove it works. A silent success is never trusted here.
rem ------------------------------------------------------------------
echo [4/4] Self-check ...
echo.
".venv\Scripts\python.exe" -c "import sys; print('python ', sys.version.split()[0]); sys.exit(0 if sys.version_info[:2]==(3,12) else 1)"
if errorlevel 1 goto :fail_check

".venv\Scripts\python.exe" -c "import sys; from gallery.index import scan_gallery; n=len(scan_gallery()); print('photos ', n); sys.exit(0 if n==50 else 1)"
if errorlevel 1 goto :fail_check

".venv\Scripts\python.exe" -m pip check
if errorlevel 1 echo [WARN] pip check reported a conflict. The notebook may still run.

echo.
echo ============================================================
echo  Setup finished. Two steps are left, both inside VS Code:
echo    1. Open submission\CIS341_Group06_Project_Gallery.ipynb
echo    2. Click Select Kernel (top right) and pick
echo         Python 3.12 ('.venv': venv)
echo  The label must contain ".venv". Then run the cells in order.
echo ============================================================
pause
exit /b 0

:wrong_folder
echo [ERROR] pyproject.toml is missing, so this is not the project folder.
echo         Put setup.bat next to pyproject.toml and run it again.
echo.
echo   Setup stopped. Nothing was installed or changed.
pause
exit /b 1

:no_python
echo [ERROR] No Python found on this machine.
echo.
echo   Install Python 3.12 from:
echo     https://www.python.org/downloads/release/python-31210/
echo   Tick "Add python.exe to PATH" in the installer, close this window,
echo   then run setup.bat again.
echo.
echo   Setup stopped. Nothing was installed or changed.
pause
exit /b 1

:wrong_python
echo [ERROR] `python` on PATH is %PYVER%, but this project needs 3.12.
echo.
echo   Install Python 3.12 from:
echo     https://www.python.org/downloads/release/python-31210/
echo   It installs the `py` launcher too, so setup.bat can find it without
echo   touching the PATH `python` you already have.
echo.
echo   Setup stopped. Nothing was installed or changed.
pause
exit /b 1

:ask_rebuild
echo [WARN] .venv exists, but it does not hold Python 3.12:
".venv\Scripts\python.exe" -V
echo.
echo   The venv has to be rebuilt before the notebook can run.
echo   Only the .venv folder is affected; nothing else is touched.
echo.
set "REBUILD="
set /p "REBUILD=Delete .venv and rebuild it? [y/N] "
if /i "%REBUILD%"=="y" goto :rebuild
echo.
echo   Stopped. .venv was left alone. Delete it yourself and run setup.bat again:
echo       rmdir /s /q .venv
pause
exit /b 1

:rebuild
echo Removing .venv ...
rmdir /s /q .venv
if exist ".venv" goto :fail_rmdir
goto :make_venv

:fail_venv
echo.
echo [ERROR] Could not create .venv with %PY%.
echo         Delete the .venv folder if one exists, then run setup.bat again.
goto :fail

:fail_pip
echo.
echo [ERROR] "pip install -e ." failed. The lines above say why.
echo         A proxy or firewall blocking pypi.org is the usual cause.
goto :fail

:fail_unpack
echo.
echo [ERROR] tools\unpack_sample.py failed, so data\photos is incomplete.
goto :fail

:fail_unpack_video
echo.
echo [ERROR] tools\unpack_videos.py failed, so data\videos is incomplete.
echo         Copy data\videos\videos.zip back from the repository and run
echo         setup.bat again.
goto :fail

:fail_check
echo.
echo [ERROR] The self-check failed even though the install reported success.
goto :fail

:fail_rmdir
echo.
echo [ERROR] Could not delete .venv. Close any program using it, then try again.
goto :fail

:fail
echo.
echo   Setup stopped. Fix the error above and run setup.bat again.
pause
exit /b 1