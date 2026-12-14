@echo off
REM Forward logger: Trump social posts from Roll Call Factbase (settlement source of KXTRUTHSOCIAL / KXTRUTHSOCIALD).
REM Scheduled as "PMLab Truth" every 15 min (via scripts\run_hidden.vbs). Output: data\nowcast\truth\. Log: data\record_truth.log
cd /d "%~dp0.."
set PYTHONIOENCODING=utf-8
for /f %%d in ('powershell -NoProfile -Command "(Get-Date).AddDays(-2).ToString('yyyy-MM-dd')"') do set SINCE=%%d
echo ==== %DATE% %TIME% since %SINCE% >> data\record_truth.log
.venv\Scripts\python.exe -I models\nowcast\truth_pull.py --since %SINCE% >> data\record_truth.log 2>&1
