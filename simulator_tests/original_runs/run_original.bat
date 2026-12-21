@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

set JAR=atosim-original.jar

if not exist results mkdir results

set /a ROW=0

for /f "skip=1 tokens=1 delims=," %%I in (..\configs\baseline.csv) do (
    echo Running configuration %%I

    java -Xmx8g -Xss4m -jar %JAR% ..\configs\baseline.csv ..\testmodels_original ..\configs\configuration.json --output-dir results --row-index !ROW! > results\result_run_%%I.log 2>&1

    set /a ROW+=1
)

echo Done.