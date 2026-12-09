@echo off
rem SPDX-License-Identifier: GPL-3.0-or-later
rem Dual-boot VM test (tests/vm/phase2 --dual-boot): runs at every Windows
rem start. Reports on the first serial port that Windows started and
rem whether its disk check finds errors after Glassfort shrank C:, then
rem shuts down completely (hibernation is off).
mode COM1 BAUD=115200 PARITY=n DATA=8 STOP=1 >nul
echo GFWIN booted>COM1
chkdsk C: >C:\gftest-chkdsk.txt 2>&1
echo GFWIN chkdsk exit %errorlevel%>COM1
shutdown /s /f /t 0
