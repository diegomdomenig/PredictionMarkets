@echo off
REM Daily data collection: Polymarket 1-min prices (decay after ~7 days) + new settled Kalshi markets.
REM Registered in Windows Task Scheduler as "PMLab Daily" (see README). Logs: data\daily_runner.log
cd /d "%~dp0.."
set PYTHONIOENCODING=utf-8
echo ==== %DATE% %TIME% start >> data\daily_runner.log
.venv\Scripts\python.exe -I scripts\polymarket_daily.py >> data\daily_runner.log 2>&1
.venv\Scripts\python.exe -I scripts\kalshi_backfill.py --rate 18 >> data\daily_runner.log 2>&1
.venv\Scripts\python.exe -I scripts\espn_schedule.py >> data\daily_runner.log 2>&1
.venv\Scripts\python.exe -I -c "import sys; sys.path.insert(0, '.'); from pmlab.games import build_game_table; build_game_table()" >> data\daily_runner.log 2>&1
.venv\Scripts\python.exe -I scripts\espn_plays.py >> data\daily_runner.log 2>&1
echo ==== %DATE% %TIME% end >> data\daily_runner.log
