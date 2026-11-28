@echo off
rem Start the kbengine server cluster with the default environment.
set "HERE=%~dp0"
if "%KBE_ROOT%"=="" set "KBE_ROOT=%HERE%kbe\"
if "%KBE_RES_PATH%"=="" set "KBE_RES_PATH=%KBE_ROOT%res\"
if "%KBE_HYBRID_PATH%"=="" set "KBE_HYBRID_PATH=%KBE_ROOT%bin\Hybrid\"
cd /d "%KBE_HYBRID_PATH%"
start "" /wait cmd /c "kbmachine.exe & sleep 1 & billingsystem.exe & sleep 1 & messagelog.exe & sleep 1 & dbmgr.exe & sleep 2 & baseappmgr.exe & sleep 1 & cellappmgr.exe & sleep 1 & baseapp.exe & sleep 1 & baseapp.exe & sleep 1 & baseapp.exe & sleep 1 & cellapp.exe & sleep 1 & cellapp.exe & sleep 1 & cellapp.exe & sleep 1 & loginapp.exe"
