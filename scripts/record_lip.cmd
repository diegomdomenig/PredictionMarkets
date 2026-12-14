@echo off
REM Forward logger: Kalshi Liquidity Incentive Programs + order books of incentivised markets.
REM Scheduled as "PMLab LIP" every 30 min (via scripts\run_hidden.vbs). Output: data\structure\lip\. Log: data\record_lip.log
cd /d "%~dp0.."
set PYTHONIOENCODING=utf-8
echo ==== %DATE% %TIME% >> data\record_lip.log
.venv\Scripts\python.exe -I models\structure\lip_snapshot.py --rate 1 --max-books 400 >> data\record_lip.log 2>&1
