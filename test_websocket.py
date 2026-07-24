"""
WebSocket Server Test Script
Run this to test the WebSocket server without running the full gesture detection system.
"""
import asyncio
import json
from websocket_broadcaster import app
import uvicorn


async def test_broadcast():
    """Simulate gesture broadcasts for testing."""
    from websocket_broadcaster import manager
    
    test_gestures = [
        {"action": "play_pause", "gesture": "open_palm", "confidence": 0.95},
        {"action": "next_track", "gesture": "swipe_right", "confidence": 0.92},
        {"action": "volume_up", "gesture": "thumbs_up", "confidence": 0.88},
    ]
    
    print("\n" + "="*50)
    print("WebSocket Test Mode")
    print("="*50)
    print("\nWaiting for Android app to connect...")
    print("Connect from emulator to: ws://10.0.2.2:8000/ws")
    print("\nPress Ctrl+C to stop\n")
    
    await asyncio.sleep(5)  # Wait for connection
    
    while True:
        for gesture in test_gestures:
            if len(manager.active_connections) > 0:
                print(f"📤 Broadcasting: {gesture['action']}")
                await manager.broadcast(gesture)
            else:
                print("⏳ No clients connected. Waiting...")
            
            await asyncio.sleep(3)  # Wait 3 seconds between test gestures


if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        # Test mode - broadcasts sample gestures
        print("Starting WebSocket server in TEST mode...")
        
        async def main():
            config = uvicorn.Config(app, host="0.0.0.0", port=8000, log_level="info")
            server = uvicorn.Server(config)
            
            # Run server and test broadcast concurrently
            await asyncio.gather(
                server.serve(),
                test_broadcast()
            )
        
        asyncio.run(main())
    else:
        # Normal mode - just run the server
        print("Starting WebSocket server in NORMAL mode...")
        print("Connect from emulator to: ws://10.0.2.2:8000/ws")
        print("\nUsage:")
        print("  python test_websocket.py          - Run server only")
        print("  python test_websocket.py test     - Run with test broadcasts")
        
        uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
