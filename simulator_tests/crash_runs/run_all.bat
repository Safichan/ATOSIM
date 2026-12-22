@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

set JAR=atosim-crash-v1.jar
if not exist results mkdir results
set MAX_CONFIGS=10

set /a ROW=0

for /f "skip=1 tokens=1 delims=," %%I in (..\configs\test_runs.csv) do (
    if !ROW! LSS %MAX_CONFIGS% (

        echo Running configuration %%I

        java -Xmx8g -Xss4m -jar "%JAR%" ..\configs\test_runs.csv ..\testmodels ..\configs\configuration.json --output-dir results --row-index !ROW! > results\run_%%I.log 2>&1

        set /a ROW+=1
    )
)

echo Done.