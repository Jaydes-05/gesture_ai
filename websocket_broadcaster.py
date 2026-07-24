"""
WebSocket Broadcaster for Gesture Events
Runs a FastAPI WebSocket server that broadcasts gesture actions to connected clients.
"""
import asyncio
import json
import threading
from typing import Set
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
import uvicorn


# ====== FASTAPI APP ======
app = FastAPI(title="Gesture AI WebSocket Server")

# CORS middleware for web clients
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ====== CONNECTION MANAGER ======
class ConnectionManager:
    def __init__(self):
        self.active_connections: Set[WebSocket] = set()
        self.lock = threading.Lock()

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        with self.lock:
            self.active_connections.add(websocket)
        print(f"✅ WebSocket client connected. Total clients: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        with self.lock:
            self.active_connections.discard(websocket)
        print(f"❌ WebSocket client disconnected. Total clients: {len(self.active_connections)}")

    async def broadcast(self, message: dict):
        """Broadcast a message to all connected clients."""
        with self.lock:
            connections = list(self.active_connections)
        
        if not connections:
            return

        disconnected = []
        for connection in connections:
            try:
                await connection.send_json(message)
            except Exception as e:
                print(f"⚠️  Error sending to client: {e}")
                disconnected.append(connection)
        
        # Clean up disconnected clients
        for conn in disconnected:
            self.disconnect(conn)


manager = ConnectionManager()


# ====== WEBSOCKET ENDPOINT ======
@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await manager.connect(websocket)
    try:
        # Keep connection alive and listen for ping/pong
        while True:
            data = await websocket.receive_text()
            # Echo back for heartbeat/testing
            if data == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        manager.disconnect(websocket)
    except Exception as e:
        print(f"⚠️  WebSocket error: {e}")
        manager.disconnect(websocket)


# ====== HEALTH CHECK ======
@app.get("/")
async def root():
    return {
        "status": "online",
        "service": "Gesture AI WebSocket Server",
        "connected_clients": len(manager.active_connections)
    }


# ====== GESTURE EVENT MAPPER ======
# Maps your internal gesture labels to standardized action names for the Android app
GESTURE_TO_ACTION = {
    # Media control gestures
    "swipe_right": "next_track",
    "swipe_left": "prev_track",
    "open_palm": "play_pause",
    "thumbs_up": "volume_up",
    "closed_fist": "volume_down",
    
    # Additional gestures (you can extend this)
    "peace_sign": "shuffle",
    "ok_sign": "repeat",
}


# ====== BROADCAST FUNCTION (Called from gesture detection loop) ======
def broadcast_gesture(gesture: str, confidence: float = 0.0, context: str = ""):
    """
    Called from the main gesture detection loop to broadcast events.
    This is thread-safe and non-blocking.
    """
    # Map gesture to action
    action = GESTURE_TO_ACTION.get(gesture)
    
    if not action:
        return  # Gesture not mapped to media control action
    
    # Create message
    message = {
        "action": action,
        "gesture": gesture,
        "confidence": confidence,
        "context": context,
        "timestamp": asyncio.get_event_loop().time() if asyncio._get_running_loop() else 0
    }
    
    # Schedule broadcast in event loop
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            asyncio.create_task(manager.broadcast(message))
        else:
            # If no loop running, schedule in the server's loop
            asyncio.run_coroutine_threadsafe(manager.broadcast(message), server_loop)
    except Exception as e:
        print(f"⚠️  Failed to broadcast gesture: {e}")


# ====== SERVER THREAD ======
server_loop = None
server_thread = None


def run_server():
    """Run the FastAPI server in a background thread."""
    global server_loop
    
    # Create new event loop for this thread
    server_loop = asyncio.new_event_loop()
    asyncio.set_event_loop(server_loop)
    
    config = uvicorn.Config(
        app,
        host="0.0.0.0",
        port=8000,
        log_level="info",
        loop="asyncio"
    )
    server = uvicorn.Server(config)
    
    print("🚀 Starting WebSocket server on ws://0.0.0.0:8000/ws")
    print("   Android emulator can connect via ws://10.0.2.2:8000/ws")
    
    server_loop.run_until_complete(server.serve())


def start_websocket_server():
    """Start the WebSocket server in a background thread."""
    global server_thread
    
    if server_thread and server_thread.is_alive():
        print("⚠️  WebSocket server already running")
        return
    
    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()
    
    # Give server time to start
    import time
    time.sleep(2)
    
    print("✅ WebSocket server started successfully")


# ====== TESTING ======
if __name__ == "__main__":
    # Direct run for testing
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
