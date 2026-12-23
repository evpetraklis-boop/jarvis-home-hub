@echo off
cd /d C:\Jarvis_System
REM Optional: NAS-Freigabe einhaengen (bei Bedarf IP/Share anpassen)
REM net use Z: \\NAS-IP\Medien /persistent:no >nul 2>&1
python desktop_window.py
