"""
Test Mode - WebSocket Broadcasting Without Gesture Detection
Use this to test the Android app connection without needing trained models.
Press number keys to simulate gestures.
"""
import cv2
import time
from websocket_broadcaster import start_websocket_server, broadcast_gesture

print("="*60)
print("  GESTURE AI - TEST MODE (WebSocket Only)")
print("="*60)
print()
print("Starting WebSocket server...")
start_websocket_server()
print()
print("✅ Server ready! Connect your Android emulator.")
print()
print("Keyboard Controls (simulate gestures):")
print("  1 - Play/Pause (open_palm)")
print("  2 - Next Track (swipe_right)")
print("  3 - Previous Track (swipe_left)")
print("  4 - Volume Up (thumbs_up)")
print("  5 - Volume Down (closed_fist)")
print("  q - Quit")
print()
print("="*60)

# Open webcam just for display
cap = cv2.VideoCapture(0)

gesture_map = {
    ord('1'): ('open_palm', 'play_pause'),
    ord('2'): ('swipe_right', 'next_track'),
    ord('3'): ('swipe_left', 'prev_track'),
    ord('4'): ('thumbs_up', 'volume_up'),
    ord('5'): ('closed_fist', 'volume_down'),
}

last_broadcast_time = 0
COOLDOWN = 1.0  # 1 second cooldown between broadcasts

while True:
    ret, frame = cap.read()
    if not ret:
        break
    
    frame = cv2.flip(frame, 1)
    
    # Display instructions on frame
    cv2.putText(frame, "TEST MODE - Press keys to simulate gestures", 
                (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
    cv2.putText(frame, "1=Play/Pause  2=Next  3=Prev  4=Vol+  5=Vol-  Q=Quit", 
                (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
    
    cv2.imshow("Test Mode - Webcam Feed", frame)
    
    key = cv2.waitKey(1) & 0xFF
    
    # Quit
    if key == ord('q'):
        break
    
    # Check for gesture simulation
    if key in gesture_map:
        current_time = time.time()
        if current_time - last_broadcast_time >= COOLDOWN:
            gesture, action = gesture_map[key]
            
            print(f"📤 Broadcasting: {gesture} → {action}")
            broadcast_gesture(gesture, confidence=1.0, context="media_player")
            
            last_broadcast_time = current_time
            
            # Visual feedback
            cv2.putText(frame, f"SENT: {action.upper()}", 
                       (10, 450), cv2.FONT_HERSHEY_SIMPLEX, 1.5, (0, 255, 0), 3)
            cv2.imshow("Test Mode - Webcam Feed", frame)
            cv2.waitKey(500)  # Show feedback for 500ms

cap.release()
cv2.destroyAllWindows()
print("\n✅ Test mode stopped.")
