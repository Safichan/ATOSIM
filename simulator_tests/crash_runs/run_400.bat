@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

REM Namen und Pfade
set JAR=atosim-crash-v1.jar
set CONFIG_DIR=..\configs
set MODEL_DIR=..\models_400
set OUTPUT_DIR=results_400
set CSV_FILE=run_configs_400.csv
set JSON_FILE=configuration.json

echo ==========================================
echo Starting ATOSIM Crash Simulation
echo ==========================================
echo.
echo Working directory:
echo %CD%
echo.
echo Input files:
echo Config CSV: %CD%\%CONFIG_DIR%\%CSV_FILE%
echo Models:     %CD%\%MODEL_DIR%
echo Configuration: %CD%\%CONFIG_DIR%\%JSON_FILE%
echo Output directory: %CD%\%OUTPUT_DIR%
echo ==========================================
echo.

if not exist "%OUTPUT_DIR%" mkdir "%OUTPUT_DIR%"

set /a ROW=0

for /f "skip=1 tokens=1 delims=," %%I in (%CONFIG_DIR%\%CSV_FILE%) do (
    echo Running configuration %%I

    java -Xmx8g -Xss4m -jar "%JAR%" "%CONFIG_DIR%\%CSV_FILE%" "%MODEL_DIR%" "%CONFIG_DIR%\%JSON_FILE%" --output-dir "%OUTPUT_DIR%" --row-index !ROW! > "%OUTPUT_DIR%\run_%%I.log" 2>&1

    set /a ROW+=1
)

echo Done.