# SENTINEL AI — CCTV Simulation Server Implementation Plan

## Overview
Build a CCTV Simulation Server that converts local video files into continuous RTSP streams using FFmpeg and MediaMTX. The existing SENTINEL AI camera ingestion system will consume these streams exactly like real IP cameras.

The AI detection pipeline, incident creation, evidence generation, notifications, and WebSocket events must remain unchanged.

## 1. Inspect Existing Implementation

### RTSP Adapter
Locate and review:
- `backend/app/api/streaming.py` — RTSP/status/frame endpoints
- `backend/app/ingest/source.py` — Camera source handling
- `backend/app/ingest/supervisor.py` — Ingestion supervisor
- `backend/app/db/models.py` — Camera model with source_type, stream_url

### CameraWorker & IngestionSupervisor
Review how cameras are processed:
- Frame ring buffering
- Worker loop that polls `camera.status()`
- How `camera.is_enabled` controls processing
- Frame ring `ring.latest()` mechanism

### MediaMTX Configuration
Check if MediaMTX is already Dockerized or needs to be set up:
- `docker-compose.yml` if present
- Existing RTSP port configuration
- Stream publishing mechanism

### Sample Video Directory
Review existing videos:
- `data/samples/fire/`
- `data/samples/fall/`
- `data/samples/accident/`
- `data/samples/fight/`

### Frontend Camera Management
Review:
- `frontend/src/pages/CameraManagement.tsx`
- Camera registration form
- RTSP URL handling

### Authentication & RBAC
Ensure simulation management requires proper roles:
- Admin/Operator permissions for simulation creation/management

## 2. Simulation Server Implementation

### 2.1 Python Simulation Service
Create a new service module:

```python
# backend/app/simulation/server.py
import subprocess
import json
import os
import signal
import time
from datetime import datetime
from typing import Dict, Optional, List

class SimulationManager:
    """Manages simulated CCTV camera streams."""
    
    RTSP_PORT = 8554
    STREAM_BASE_PATH = "/sim"
    
    def __init__(self):
        self.processes: Dict[str, subprocess.Popen] = {}
        self.active_streams: Dict[str, dict] = {}
    
    def create_simulation(self, name: str, video_path: str, location: str = "",
                          floor: str = "", zone: str = "", fps: int = 10) -> dict:
        """Create a new simulated camera stream."""
        # Generate unique stream path
        stream_key = f"{name.lower().replace(' ', '-')}-{int(time.time())}"
        rtsp_url = f"rtsp://localhost:{self.RTSP_PORT}{self.STREAM_BASE_PATH}/{stream_key}"
        
        # Build FFmpeg command
        cmd = [
            "ffmpeg",
            "-re",  # Read from file at real-time rate
            "-stream_loop", "-1",  # Loop indefinitely
            "-i", video_path,
            "-an",  # No audio
            "-c:v", "libx264",
            "-preset", "ultrafast",
            "-tune", "zerolatency",
            "-pix_fmt", "yuv420p",
            "-f", "rtsp",
            "-rtsp_transport", "tcp",
            rtsp_url
        ]
        
        # Start FFmpeg process
        process = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        
        self.processes[stream_key] = process
        self.active_streams[stream_key] = {
            "name": name,
            "video_path": video_path,
            "rtsp_url": rtsp_url,
            "location": location,
            "floor": floor,
            "zone": zone,
            "fps": fps,
            "created_at": datetime.now().isoformat(),
            "status": "starting"
        }
        
        # Wait a moment and verify the stream is running
        time.sleep(2)
        if process.poll() is not None:
            # FFmpeg failed to start
            stderr_output = process.stderr.read().decode()
            self.active_streams[stream_key]["status"] = "failed"
            self.active_streams[stream_key]["error"] = stderr_output
            del self.processes[stream_key]
            raise RuntimeError(f"FFmpeg failed to start: {stderr_output}")
        
        self.active_streams[stream_key]["status"] = "running"
        return self.active_streams[stream_key]
    
    def stop_simulation(self, stream_key: str) -> bool:
        """Stop a simulation stream."""
        if stream_key in self.processes:
            process = self.processes[stream_key]
            process.terminate()
            try:
                process.wait(timeout=5)
                self.active_streams[stream_key]["status"] = "stopped"
                del self.processes[stream_key]
                del self.active_streams[stream_key]
                return True
            except subprocess.TimeoutExpired:
                process.kill()
                self.active_streams[stream_key]["status"] = "killed"
                del self.processes[stream_key]
                del self.active_streams[stream_key]
                return False
        return False
    
    def get_active_simulations(self) -> List[dict]:
        """Get all active simulations."""
        return list(self.active_streams.values())
    
    def get_simulation_status(self, stream_key: str) -> Optional[dict]:
        """Get status of a specific simulation."""
        return self.active_streams.get(stream_key)
```

### 2. Simulation API Endpoints
Add to existing backend API:

```python
# backend/app/api/simulation.py
router = APIRouter(prefix="/simulation", tags=["simulation"])

@router.get("", response_model=List[SimulationOut])
def list_simulations(
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("admin:read")),
) -> List[SimulationOut]:
    """List all simulations."""
    manager = get_simulation_manager()
    return manager.get_active_simulations()

@router.post("", response_model=SimulationOut, status_code=status.HTTP_201_CREATED)
def create_simulation(
    sim_data: SimulationCreate,
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("admin:read")),
) -> SimulationOut:
    """Create a new simulation."""
    manager = get_simulation_manager()
    return manager.create_simulation(
        name=sim_data.name,
        video_path=sim_data.video_path,
        location=sim_data.location,
        floor=sim_data.floor,
        zone=sim_data.zone,
        fps=sim_data.fps,
    )

@router.post("/{stream_key}/start", response_model=SimulationOut)
def start_simulation(
    stream_key: str,
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("admin:read")),
) -> SimulationOut:
    """Start a simulation."""
    manager = get_simulation_manager()
    return manager.start_simulation(stream_key)

@router.post("/{stream_key}/stop", response_model=SimulationOut)
def stop_simulation(
    stream_key: str,
    db: Session = Depends(get_db),
    _user: User = Depends(require_capability("admin:read")),
) -> SimulationOut:
    """Stop a simulation."""
    manager = get_simulation_manager()
    return manager.stop_simulation(stream_key)
```

### 2.2 FastAPI Integration
Add to main.py:
```python
from app.api.simulation import router as simulation_router

# In the app factory:
app.include_router(simulation_router, prefix="/simulation", tags=["simulation"])
```

### 2.3 MediaMTX Configuration
Ensure MediaMTX is running:
```bash
# Start MediaMTX
docker run -d -p 8554:8554 -p 1935:1935 \
  -v ./mtx_data:/data \
  emzey/mediamtx:latest
```

Or install directly:
```bash
# Download and make executable
wget https://github.com/bluenviron/mediamtx/releases/download/v1.5.0/mediamtx-v1.5.0-linux-amd64.tar.gz
tar -xzf mediamtx-v1.5.0-linux-amd64.tar.gz
chmod +x mediamtx
sudo ./mediamtx -allowOrigin *

# Start in background
./mediamtx -allowOrigin > /tmp/mediamtx.log 2>&1 &
```

## 3. Frontend — Simulation Lab Page

### 3.1 Navigation Addition
Add to Rail.tsx:
```tsx
{ to: "/simulation/lab", label: "Simulation Lab", icon: MicroscopeOutlinedIcon, capability: "admin:read" }
```

### 3.2 Simulation Lab Page
Create `frontend/src/pages/SimulationLab.tsx` with:
- Video library browser
- Create simulation form
- Active simulation cards
- Stream status indicators
- Start/stop/restart actions
- RTSP URL display and copy
- Camera registration button
- Simulation history

### 3.3 Camera Registration from Simulation
Add optional workflow in CameraManagement.tsx:
- "Create simulated camera" button
- Pre-fills camera form with simulation data
- Uses existing camera registration service

## 4. Camera Integration

When creating a simulation, allow:
- Camera name
- Location
- Floor
- Zone
- Source video
- Target FPS
- Loop enabled

Provide option to create and register the simulated camera using existing camera registration service.

The generated RTSP URL should be stored using the existing encrypted camera credential mechanism.

Once registered, the normal IngestionSupervisor must connect to it.

## 5. Important: Fix API Connection First

Before testing simulated cameras, fix the existing backend connection:
- Is FastAPI running on port 8000?
- Does `http://localhost:8000/docs` open?
- Does the frontend API base URL point to `http://localhost:8000`?
- Are CORS settings allowing `http://localhost:5173`?
- Is the backend database connection healthy?

The simulation server is a separate service; it won't automatically resolve the API connection problem.

## 6. Testing Plan

Test scenarios:
- One simulated camera
- Four simultaneous cameras
- Loop playback
- Start/stop/restart
- FFmpeg process failure and recovery
- Invalid video file
- MediaMTX unavailable
- RTSP connection failure
- Camera registration
- Normal frame ingestion
- Actual detector execution
- Incident creation and evidence generation

Do not report detection success merely because a stream is running. Track stream health separately from detection success.

## 5. Important Constraints

- Preserve existing working functionality
- Reuse existing camera and ingestion services
- Never bypass the real AI pipeline
- Do not replace existing models
- Do not fabricate detection results
- Keep simulation features separate from physical camera management
- Never commit uploaded footage, credentials or large model files accidentally
- Add tests and run all existing tests

## 6. Getting Started Steps

1. **Fix backend API connection** (priority #1)
2. **Install MediaMTX** and ensure it's running on port 8554
3. **Install FFmpeg** and ensure it's in PATH
4. **Add simulation service** to backend
5. **Add Simulation Lab page** to frontend
6. **Test with one video file**
7. **Test with multiple simultaneous cameras**
8. **Test start/stop/restart cycles**
9. **Test with actual AI detection pipeline**
10. **Document the process**

## 6. Getting Help

If you encounter issues:
- Check FFmpeg installation: `ffmpeg -version`
- Check MediaMTX logs: `tail -f /tmp/mediamtx.log`
- Check simulation process: `ps aux | grep ffmpeg`
- Check RTSP connectivity: `ffmpeg -i rtsp://localhost:8554/sim/test`
- Review backend logs: `Get-Content .\backend\logs\*.log -Wait`

This plan preserves existing functionality while adding the simulation capability needed for testing and demonstration.