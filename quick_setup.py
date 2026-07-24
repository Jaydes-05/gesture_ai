"""
Quick Setup - Generate Minimal Training Data and Train Model
This creates a basic gesture classifier so you can test the system immediately.
"""
import numpy as np
import pandas as pd
import pickle
from pathlib import Path
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder

print("🚀 Quick Setup - Creating minimal gesture classifier...")

# Create directories
Path("data").mkdir(exist_ok=True)
Path("models").mkdir(exist_ok=True)

# Gesture classes (matching your action_dispatcher.py)
gestures = [
    "open_palm",      # play/pause
    "closed_fist",    # volume down / zoom toggle
    "thumbs_up",      # volume up / mark image
    "swipe_left",     # prev track
    "swipe_right",    # next track
    "peace_sign",     # context switch / exit zoom
    "ok_sign",        # confirm selection
    "pinch",          # zoom (continuous)
    "point_up",       # scroll up
]

print(f"📋 Gestures: {gestures}")

# Generate synthetic normalized hand landmark data (63 features: 21 landmarks × 3 coords)
# Real data would come from MediaPipe hand detection
np.random.seed(42)

samples_per_gesture = 200  # Small dataset for quick training
features = []
labels = []

print("\n📊 Generating synthetic training data...")

for gesture in gestures:
    for i in range(samples_per_gesture):
        # Create somewhat realistic normalized hand landmark features
        # In reality, these come from MediaPipe hand tracking
        
        # Generate 21 landmarks with 3 coordinates each (x, y, z)
        # Each gesture has slightly different "signature" patterns
        gesture_idx = gestures.index(gesture)
        
        # Create gesture-specific pattern
        base_pattern = np.random.randn(63) * 0.1
        gesture_offset = np.ones(63) * (gesture_idx * 0.05)
        
        # Add some variation
        sample = base_pattern + gesture_offset + np.random.randn(63) * 0.02
        
        features.append(sample)
        labels.append(gesture)

# Create DataFrame
df = pd.DataFrame(features)
df['label'] = labels

# Save dataset
dataset_path = Path("data/gesture_dataset.csv")
df.to_csv(dataset_path, index=False)
print(f"✅ Dataset saved: {dataset_path}")
print(f"   Total samples: {len(df)}")

# Prepare for training
X = df.iloc[:, :-1].values
y = df.iloc[:, -1].values

# Encode labels
le = LabelEncoder()
y_encoded = le.fit_transform(y)

print(f"\n🧠 Training Random Forest classifier...")

# Train model
model = RandomForestClassifier(
    n_estimators=100,
    random_state=42,
    n_jobs=-1,
    class_weight="balanced"
)

model.fit(X, y_encoded)

print(f"✅ Model trained successfully!")

# Save model and encoder
model_path = Path("models/gesture_classifier.pkl")
encoder_path = Path("models/label_encoder.pkl")

with open(model_path, "wb") as f:
    pickle.dump(model, f)

with open(encoder_path, "wb") as f:
    pickle.dump(le, f)

print(f"\n💾 Saved:")
print(f"   {model_path}")
print(f"   {encoder_path}")

print("\n" + "="*60)
print("✅ SETUP COMPLETE!")
print("="*60)
print("\nIMPORTANT NOTE:")
print("This is a SYNTHETIC model for testing the WebSocket system.")
print("It will NOT accurately detect real hand gestures from your webcam.")
print("\nTo get real gesture detection working:")
print("1. Run: python collect_data.py")
print("2. Perform each gesture 500+ times while pressing the corresponding key")
print("3. Run: python train_model.py")
print("\nFor NOW, you can test the WebSocket connection:")
print("Run: python test_mode.py (keyboard simulation)")
print("OR")  
print("Run: python main.py --context media_player --websocket")
print("     (won't detect real gestures accurately, but shows the flow)")
print("="*60)
