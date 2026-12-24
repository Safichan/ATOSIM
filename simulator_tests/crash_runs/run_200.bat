@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

set JAR=atosim-crash-v1.jar
if not exist main_results mkdir main_results

set /a ROW=0

for /f "skip=1 tokens=1 delims=," %%I in (..\configs\main_run_configs.csv) do (
    echo Running configuration %%I

    java -Xmx8g -Xss4m -jar "%JAR%" ..\configs\main_run_configs.csv ..\models ..\configs\configuration.json --output-dir main_results --row-index !ROW! > main_results\run_%%I.log 2>&1

    set /a ROW+=1
)

echo Done.