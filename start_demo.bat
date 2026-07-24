@echo off
echo ============================================
echo   Gesture AI - Android Automotive Demo
echo ============================================
echo.
echo Starting Python Backend with WebSocket Server...
echo.
echo Instructions:
echo 1. This window will show gesture detection logs
echo 2. Open Android Studio and run the app
echo 3. Perform gestures in front of webcam
echo 4. Press Ctrl+C to stop
echo.
echo ============================================
echo.

python main.py --context media_player --websocket

pause
