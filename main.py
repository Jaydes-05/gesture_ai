import cv2
import argparse
import threading

import medical_viewer as mv
import action_dispatcher
from gesture_engine import predict_gesture
from action_dispatcher import dispatch, set_context


# ====== ARGUMENTS ======
def parse_args():
    parser = argparse.ArgumentParser(description="Gesture AI System")

    parser.add_argument(
        "--context",
        type=str,
        default="medical_viewer",
        choices=["presentation", "media_player", "browser", "default", "medical_viewer"],
        help="Set interaction context",
    )

    parser.add_argument(
        "--camera",
        type=int,
        default=0,
        help="Camera index",
    )

    parser.add_argument(
        "--dashboard",
        action="store_true",
        help="Start the optional web dashboard",
    )

    parser.add_argument(
        "--port",
        type=int,
        default=5000,
        help="Dashboard port (default: 5000)",
    )

    parser.add_argument(
        "--scans",
        type=str,
        default="scans",
        help="Path to directory containing scan images",
    )

    parser.add_argument(
        "--websocket",
        action="store_true",
        help="Start WebSocket server for Android app (default: disabled)",
    )

    return parser.parse_args()


# ====== MAIN FUNCTION ======
def main():
    args = parse_args()

    # Load scan images (non-fatal if directory is empty or missing)
    try:
        mv.viewer.load_images(args.scans)
        print(f"✅ Loaded {len(mv.viewer.scan_series)} scan image(s) from '{args.scans}'")
        # Show first image immediately
        mv.viewer.show_image()
    except (FileNotFoundError, ValueError) as exc:
        print(f"⚠️  Scan images not loaded: {exc}")

    # Set context
    set_context(args.context)

    # Optional WebSocket server for Android app
    if args.websocket:
        try:
            from websocket_broadcaster import start_websocket_server
            start_websocket_server()
            print("🌐 WebSocket server ready for Android emulator at ws://10.0.2.2:8000/ws")
        except Exception as exc:
            print(f"⚠️  WebSocket server could not start: {exc}")

    # Optional dashboard
    if args.dashboard:
        try:
            from dashboard.server import create_app
            import time as _time
            app = create_app()

            def _run_dashboard():
                app.run(host="0.0.0.0", port=args.port,
                        use_reloader=False, threaded=True, debug=False)

            dash_thread = threading.Thread(target=_run_dashboard, daemon=True)
            dash_thread.start()
            _time.sleep(1.5)
            print(f"📊 Dashboard running at http://localhost:{args.port}")
        except Exception as exc:
            print(f"⚠️  Dashboard could not start: {exc}")

    # Open camera
    cap = cv2.VideoCapture(args.camera)

    if not cap.isOpened():
        print("❌ Error: Cannot access camera")
        return

    print("🚀 Gesture AI running...")
    print("Press 'q' to exit")

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        # Mirror view
        frame = cv2.flip(frame, 1)

        # Predict gesture — returns (frame, label, confidence, extra_state)
        result = predict_gesture(frame)
        if len(result) == 4:
            frame, label, confidence, extra_state = result
        else:
            frame, label, confidence = result
            extra_state = {}

        # Always push camera frame to dashboard (covers all early-return paths)
        try:
            from dashboard.server import set_camera_frame, set_scan_frame, update_dashboard
            import gesture_engine as _ge
            set_camera_frame(frame)
            # Push current scan frame every loop so dashboard always shows latest
            if mv.viewer.scan_series:
                import cv2 as _cv2
                scan_img = _cv2.imread(mv.viewer.scan_series[mv.viewer.current_index])
                if scan_img is not None:
                    scan_img = mv.viewer.apply_brightness(scan_img)
                    set_scan_frame(scan_img)
            update_dashboard(
                gesture=label,
                action=action_dispatcher.last_action_name,
                scan_index=mv.viewer.current_index,
                context=action_dispatcher.current_context,
                confidence=int(confidence * 100),
                zoom_scale=_ge.current_zoom_scale,
                brightness=mv.viewer.brightness_offset,
                is_paused=_ge.is_paused,
                total_scans=len(mv.viewer.scan_series),
                patient_id=mv.viewer.patient_id,
                hold_progress=extra_state.get("hold_progress", 0),
                hold_target=extra_state.get("hold_target", ""),
                gesture_pending=extra_state.get("gesture_pending", False),
            )
        except Exception:
            pass

        # Determine if gesture came from motion detection
        from gesture_engine import DYNAMIC_GESTURES as _DG
        is_dynamic = label in _DG

        # Dispatch action
        dispatch(label, is_dynamic=is_dynamic)

        # Slideshow timer tick
        mv.viewer.update()

        cv2.imshow("Gesture AI System", frame)

        # Exit
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break

    cap.release()
    cv2.destroyAllWindows()


# ====== RUN ======
if __name__ == "__main__":
    main()
