@echo off
rem Stop the kbengine server cluster.
taskkill /f /im baseapp.exe /im baseappmgr.exe /im billingsystem.exe /im bots.exe /im cellapp.exe /im cellappmgr.exe /im dbmgr.exe /im kbmachine.exe /im loginapp.exe /im messagelog.exe /im resourcemgr.exe 2>nul
