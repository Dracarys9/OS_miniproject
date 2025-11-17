@echo off
REM run_memsim_windows.cmd - start memsim_service and visualizer on Windows
REM Requires Python 3 on PATH. Run from project folder.

echo Starting memsim service in background...
start "memsim service" cmd /c "python -u memsim_service.py"
timeout /t 1 /nobreak >nul
echo Sending demo commands via memsim_client.py
python memsim_client.py "alloc 2M"
python memsim_client.py "list"
echo Launching visualizer (you may need to run this in a separate window)
python memsim_visualizer.py --duration 60
echo Done. To stop the service, find the memsim service window and close it or kill the python process.
