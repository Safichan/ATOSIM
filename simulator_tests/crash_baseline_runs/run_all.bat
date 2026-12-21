@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

set JAR=atosim-crash-v1.jar
if not exist results_baseline mkdir results_baseline

set /a ROW=0

for /f "skip=1 tokens=1 delims=," %%I in (..\configs\baseline.csv) do (
    echo Running configuration %%I
    java -Xmx8g -Xss4m -jar "%JAR%" ..\configs\baseline.csv ..\testmodels ..\configs\configuration.json --output-dir results_baseline --row-index !ROW! > results_baseline\run_%%I.log 2>&1
    set /a ROW+=1
)

echo Done.