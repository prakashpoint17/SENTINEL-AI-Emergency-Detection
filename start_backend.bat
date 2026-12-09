@echo off
cd E:\projects\emergency_detector_cctv\backend
call .venv\Scripts\activate
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000