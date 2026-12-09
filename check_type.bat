@echo off
cd E:\projects\emergency_detector_cctv
npm.cmd run typecheck > typecheck_output.txt 2>&1
echo.
echo=== TYPECHECK OUTPUT ===
type typecheck_output.txt