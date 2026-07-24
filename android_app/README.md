# Gesture Media Player - Android Automotive App

## 📱 Overview

This is the Android Automotive OS app component of the Gesture AI system. It displays a car-style media player UI in a WebView and receives real-time gesture control commands via WebSocket.

## 🏗️ Project Structure

```
android_app/
├── app/
│   ├── src/
│   │   └── main/
│   │       ├── java/com/gestureai/mediaplayer/
│   │       │   └── MainActivity.kt          # Main Activity with WebView
│   │       ├── assets/
│   │       │   └── media_player.html        # WebView UI (HTML/CSS/JS)
│   │       ├── res/
│   │       │   ├── values/
│   │       │   │   └── strings.xml          # App strings
│   │       │   └── xml/
│   │       │       └── network_security_config.xml  # Cleartext traffic config
│   │       └── AndroidManifest.xml          # App manifest with permissions
│   ├── build.gradle                         # App-level Gradle config
│   └── proguard-rules.pro                   # ProGuard rules
├── build.gradle                             # Project-level Gradle
├── settings.gradle                          # Gradle settings
├── gradle.properties                        # Gradle properties
└── local.properties                         # Local SDK path

```

## 🎨 UI Design

### Layout
- **Resolution**: 1920x1080 landscape (1080p)
- **Orientation**: Landscape only (fixed)
- **Style**: Automotive dashboard theme with dark gradient background

### Components

1. **Left Panel**:
   - Album art (500x500px with animated emoji)
   - Track title (56px bold)
   - Artist name (36px)

2. **Right Panel**:
   - Time display (current/total)
   - Progress bar (animated)
   - Control buttons (prev/play-pause/next)
   - Volume control with visual bar
   - Status information

3. **Overlays**:
   - Connection status (top-right)
   - System time (top-left)
   - Gesture toast notifications (center, appears on gesture)

### Touch Targets
- All buttons: **110x110px minimum** (AAOS guidelines)
- Play/pause: **140x140px** (primary action)
- Touch-friendly spacing: **40-60px gaps**

## 🔌 WebSocket Communication

### Connection Details
- **URL**: `ws://10.0.2.2:8000/ws`
- **Protocol**: WebSocket (WSS)
- **Format**: JSON messages

### Message Structure

```json
{
  "action": "next_track",
  "gesture": "swipe_right",
  "confidence": 0.95,
  "context": "media_player",
  "timestamp": 1234567890.123
}
```

### Supported Actions

| Action | Effect |
|--------|--------|
| `play_pause` | Toggle play/pause state |
| `next_track` | Skip to next track |
| `prev_track` | Go to previous track |
| `volume_up` | Increase volume by 10% |
| `volume_down` | Decrease volume by 10% |
| `shuffle` | Shuffle to random track |
| `repeat` | Toggle repeat mode |

### Auto-Reconnection

The app implements automatic reconnection:
- **Retry interval**: 3 seconds
- **Heartbeat**: Ping every 30 seconds
- **Connection status**: Visual indicator (green/red)

## 🔧 Configuration

### Android Manifest

```xml
<!-- Android Automotive OS Support -->
<uses-feature android:name="android.hardware.type.automotive" android:required="false"/>

<!-- Permissions -->
<uses-permission android:name="android.permission.INTERNET" />
<uses-permission android:name="android.permission.ACCESS_NETWORK_STATE" />

<!-- Cleartext traffic (for local WebSocket) -->
<application android:usesCleartextTraffic="true" />
```

### Network Security

Cleartext traffic is enabled for local development via `network_security_config.xml`:

```xml
<domain-config cleartextTrafficPermitted="true">
    <domain includeSubdomains="true">10.0.2.2</domain>
    <domain includeSubdomains="true">localhost</domain>
</domain-config>
```

### WebView Settings

```kotlin
webView.settings.apply {
    javaScriptEnabled = true              // Required for WebSocket
    domStorageEnabled = true              // For localStorage
    mediaPlaybackRequiresUserGesture = false  // Allow auto-play
}
```

## 🚀 Building & Running

### Using Android Studio

1. Open project in Android Studio
2. Sync Gradle files
3. Select **Automotive emulator** as target
4. Click **Run** (▶️)

### Using Gradle (Command Line)

```bash
# Build debug APK
cd android_app
gradlew assembleDebug

# Install on running emulator
gradlew installDebug

# Build and install in one command
gradlew installDebug
```

### APK Location

After building, find the APK at:
```
app/build/outputs/apk/debug/app-debug.apk
```

## 🧪 Testing

### Local Testing (No Backend)

1. Edit `media_player.html` line 287
2. Change WebSocket URL to a test server or mock responses

### With Backend

1. Start Python backend: `python main.py --context media_player --websocket`
2. Launch app in emulator
3. Verify "Connected" status
4. Perform gestures

### Debug Logging

View logs in Android Studio Logcat:
- Filter: `package:mine`
- Look for: `WebSocket connected!`, `WebSocket message received:`

## 📦 Dependencies

```gradle
// Core Android
androidx.core:core-ktx:1.12.0
androidx.appcompat:appcompat:1.6.1

// WebSocket client
com.squareup.okhttp3:okhttp:4.12.0

// JSON parsing
com.google.code.gson:gson:2.10.1
```

## 🎯 Features

### Implemented
✅ Full-screen immersive WebView  
✅ WebSocket connection with auto-reconnect  
✅ Real-time gesture event handling  
✅ Media player UI with animations  
✅ Volume control with visual feedback  
✅ Track navigation (next/prev)  
✅ Play/pause functionality  
✅ Connection status indicator  
✅ Gesture toast notifications  
✅ System time display  
✅ Landscape-only mode  

### Potential Extensions
- 🔄 Persistent volume/playback state
- 🎵 Integration with Android MediaSession
- 📻 Real audio playback (Spotify/YouTube Music)
- 🗣️ Voice command integration
- 🌙 Day/night theme switching
- ⚙️ Settings screen for WebSocket server config

## 🐛 Known Issues & Solutions

### Issue: WebSocket won't connect

**Solution**: 
- Verify Python backend is running
- Check port 8000 is not blocked
- Ensure using Android **emulator** (not physical device)

### Issue: UI shows but no gesture response

**Solution**:
- Check Logcat for WebSocket errors
- Verify JSON message format
- Test with `test_websocket.py` script

### Issue: App crashes on launch

**Solution**:
- Clean and rebuild project
- Verify all dependencies downloaded
- Check Logcat for stack trace

## 📝 Customization

### Change WebSocket URL

Edit `media_player.html` line 287:
```javascript
const wsUrl = 'ws://YOUR_IP:YOUR_PORT/ws';
```

### Modify UI Colors

Edit CSS in `media_player.html`:
```css
background: linear-gradient(135deg, #YOUR_COLOR1 0%, #YOUR_COLOR2 100%);
```

### Add New Gesture Actions

In `media_player.html`, add to `handleGestureAction()`:
```javascript
case 'your_new_action':
    // Your custom logic
    break;
```

## 📄 License

Part of the Gesture AI hackathon demo project.

## 🤝 Contributing

This is a hackathon demo. For production use:
1. Add proper error handling
2. Implement secure WebSocket (WSS)
3. Add authentication
4. Persist state across app restarts
5. Integrate with Android MediaSession API

---

**Built for Android Automotive OS 🚗 | Controlled by Hand Gestures ✋**
