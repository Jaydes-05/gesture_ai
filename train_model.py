import pandas as pd
import numpy as np
from pathlib import Path
import pickle

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

# ====== CONFIG ======
DATA_PATH = Path("data/gesture_dataset.csv")
MODEL_PATH = Path("models/gesture_classifier.pkl")
ENCODER_PATH = Path("models/label_encoder.pkl")

# Optional: set to True if you want faster training
USE_SAMPLING = False
SAMPLE_SIZE = 6000  # change if needed

# ====== LOAD DATA ======
print("📂 Loading dataset...")
df = pd.read_csv(DATA_PATH)

print(f"Total samples: {len(df)}")

# ====== OPTIONAL SAMPLING ======
if USE_SAMPLING and len(df) > SAMPLE_SIZE:
    df = df.sample(n=SAMPLE_SIZE, random_state=42)
    print(f"Using sampled data: {len(df)}")

# ====== SPLIT FEATURES & LABELS ======
X = df.iloc[:, :-1].values   # 63 features
y = df.iloc[:, -1].values    # labels

# ====== ENCODE LABELS ======
le = LabelEncoder()
y_encoded = le.fit_transform(y)

print("\n🎯 Classes:", list(le.classes_))

# ====== TRAIN-TEST SPLIT ======
X_train, X_test, y_train, y_test = train_test_split(
    X, y_encoded,
    test_size=0.2,
    random_state=42,
    stratify=y_encoded  # keeps class balance
)

# ====== MODEL ======
print("\n🧠 Training model...")

model = RandomForestClassifier(
    n_estimators=200,          # more trees = better accuracy
    class_weight="balanced",   # handles swipe_left having fewer samples
    random_state=42,
    n_jobs=-1,
    min_samples_leaf=2,        # reduces overfitting
    max_features="sqrt"
)

model.fit(X_train, y_train)

# ====== EVALUATION ======
print("\n📊 Evaluating model...")

y_pred = model.predict(X_test)

accuracy = accuracy_score(y_test, y_pred)
print(f"\n✅ Accuracy: {accuracy:.4f}")

print("\n📋 Classification Report:")
print(classification_report(y_test, y_pred, target_names=le.classes_))

# ====== CONFUSION MATRIX ======
cm = confusion_matrix(y_test, y_pred)
print("\n📌 Confusion Matrix:")
print(cm)

# ====== SAVE MODEL ======
MODEL_PATH.parent.mkdir(exist_ok=True)

with open(MODEL_PATH, "wb") as f:
    pickle.dump(model, f)

with open(ENCODER_PATH, "wb") as f:
    pickle.dump(le, f)

print("\n💾 Model and encoder saved successfully!")
print(f"📁 Model: {MODEL_PATH}")
print(f"📁 Encoder: {ENCODER_PATH}")