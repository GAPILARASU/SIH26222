@echo off
setlocal enabledelayedexpansion
title SIH 26007 - Multi-System Fleet Launcher
color 0A

echo ============================================================
echo       SIH 26007 - Smart Mining Fleet System Launcher
echo ============================================================
echo.

:: 1. Verify required source files exist in current directory
echo [1/5] Checking source files...
if not exist "control_room_V2V_synchronized.py" (
    echo [ERROR] Missing: control_room_V2V_synchronized.py
    goto ERROR_EXIT
)
if not exist "hud_display_synchronized.py" (
    echo [ERROR] Missing: hud_display_synchronized.py
    goto ERROR_EXIT
)
if not exist "live_camera_dehazing.m" (
    echo [ERROR] Missing: live_camera_dehazing.m
    goto ERROR_EXIT
)
set "HAS_HARDWARE_BRIDGE=1"
if not exist "esp32_link.py" set "HAS_HARDWARE_BRIDGE=0"
if not exist "hardware_bridge.py" set "HAS_HARDWARE_BRIDGE=0"
if "%HAS_HARDWARE_BRIDGE%"=="0" (
    echo [INFO] esp32_link.py / hardware_bridge.py not found - running simulation-only, no physical rig.
)
echo [OK] All source files found.
echo.

:: 2. Detect Python executable (python or py launcher)
echo [2/5] Detecting Python environment...
set "PYTHON_CMD="
where python >nul 2>&1
if %errorlevel% equ 0 (
    set "PYTHON_CMD=python"
) else (
    where py >nul 2>&1
    if %errorlevel% equ 0 (
        set "PYTHON_CMD=py"
    )
)

if "%PYTHON_CMD%"=="" (
    echo [ERROR] Neither 'python' nor 'py' launcher was found in your System PATH!
    echo Please install Python or check 'Add Python to environment variables' during installation.
    goto ERROR_EXIT
)
echo [OK] Using Python command: %PYTHON_CMD%
echo.

:: 3. Verify / Install Python Dependencies
echo [3/5] Verifying Python library dependencies...
%PYTHON_CMD% -c "import pygame, cv2, numpy, json" >nul 2>&1
if %errorlevel% neq 0 (
    echo [SETUP] Missing dependencies detected. Installing required packages...
    %PYTHON_CMD% -m pip install pygame opencv-python numpy
    if %errorlevel% neq 0 (
        echo [ERROR] Failed to install required Python packages via pip!
        goto ERROR_EXIT
    )
)
echo [OK] All Python dependencies are ready.
echo.

:: 4. Pre-create initial shared JSON state file
echo [4/5] Initializing shared state file...
if not exist "shared_vehicle_state.json" (
    echo {"timestamp": 0, "haul_vehicle": {"id": "HAUL-101", "speed_kmh": 0.0, "x": 1000.0, "y": 300.0}, "excavator": {"id": "NONE", "x": 0.0, "y": 0.0}, "distance_m": 999.0, "visibility_index": 100, "safety": {"status": "SAFE", "action": "CONTINUE", "ttc_s": 99.9, "stopping_distance_m": 0.0, "required_gap_m": 15.0, "safety_margin_m": 984.0}, "other_vehicles": [], "control": {"throttle": 0.0, "brake": false}, "sensor_source": "V2V CONTROL LINK"} > shared_vehicle_state.json
)
echo [OK] State file initialized.
echo.

:: 5. Launch MATLAB Server & Python Applications
echo [5/5] Launching applications...

where matlab >nul 2>&1
if %errorlevel% equ 0 (
    echo Launching MATLAB Dehazing Server...
    start "MATLAB Dehazing Server" matlab -nosplash -nodesktop -r "run('live_camera_dehazing.m');"
    echo Waiting 3 seconds for MATLAB TCP server to initialize...
    timeout /t 3 /nobreak >nul
) else (
    echo [WARNING] 'matlab' command not found in PATH. Skipping auto-launch.
    echo Please open MATLAB manually and run 'live_camera_dehazing.m'.
)

echo Launching Central Control Room Simulation...
start "Control Room Simulation" cmd /k %PYTHON_CMD% control_room_V2V_synchronized.py

echo Launching Driver HUD Display...
start "Driver HUD Display" cmd /k %PYTHON_CMD% hud_display_synchronized.py

if "%HAS_HARDWARE_BRIDGE%"=="1" (
    echo Launching Hardware Bridge - ESP32 ultrasonic + actuator link...
    echo   (If the ESP32 isn't powered/on WiFi yet, this will just retry quietly
    echo    in its own window and the HUD stays on "SIMULATED FEED" until it connects.)
    start "Hardware Bridge - ESP32 Link" cmd /k %PYTHON_CMD% hardware_bridge.py
)

echo.
echo ============================================================
echo  All components launched successfully!
echo ============================================================
pause
exit /b 0

:ERROR_EXIT
echo.
echo ============================================================
echo  LAUNCH FAILED! Review the error messages above.
echo ============================================================
pause
exit /b 1