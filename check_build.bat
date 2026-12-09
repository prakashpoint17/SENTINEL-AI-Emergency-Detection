@echo off
cd E:\projects\emergency_detector_cctv
npm.cmd run build > build_output.txt 2>&1
echo.
echo=== BUILD OUTPUT ===
type build_output.txt
timeout /t 5 >nul