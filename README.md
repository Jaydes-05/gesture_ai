# Gesture AI — Touchless Medical Viewer

A fully gesture-controlled medical image viewer for sterile clinical environments. Doctors can navigate MRI/CT scans, control zoom, brightness, and slideshow using only hand gestures — no keyboard or mouse required.

## Features

- **11 gesture vocabulary** — swipes, fist, open palm, pinch, thumbs up, ok sign, peace sign, and more
- **Medical viewer context** — navigate scan series, zoom, mark images, auto-slideshow
- **Presentation & media player contexts** — control slides and media with gestures
- **Gesture-based context switching** — hold three_fingers or peace_sign to switch modes
- **Fail-safe** — hold fist 2s to pause, open palm to resume
- **Futuristic web dashboard** — live camera feed, gesture detection, action log at `http://localhost:5000`
- **97% model accuracy** — Random Forest classifier trained on 39k+ samples

## Gesture Mappings (Medical Viewer)

| Gesture | Action |
|---------|--------|
| Swipe right → | Next image |
| Swipe left ← | Previous image |
| Swipe up ↑ | Jump +5 images |
| Swipe down ↓ | Jump -5 images |
| Open palm 🖐 | Toggle slideshow |
| Closed fist ✊ | Toggle zoom |
| Pinch 🤏 | Fine zoom (continuous) |
| Thumbs up 👍 | Mark image |
| OK sign 👌 | Confirm selection |
| Peace sign ✌️ | Exit zoom mode |

## Setup

```bash
# Create virtual environment
python -m venv venv310
venv310\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

## Collect Gesture Data

```bash
python collect_data.py
```
Keys 1–6 (existing gestures) and 7–0, q (new gestures). Press Escape to quit.

## Train Model

```bash
python train_model.py
```

## Run

```bash
# Medical viewer (default)
python main.py --context medical_viewer --scans scans

# With web dashboard
python main.py --context medical_viewer --scans scans --dashboard

# Presentation mode
python main.py --context presentation

# Media player mode
python main.py --context media_player
```

Add your scan images (JPEG/PNG) to the `scans/` folder before running.

## Project Structure

```
gesture_ai/
├── main.py                  # Entry point
├── gesture_engine.py        # MediaPipe + ML classification + swipe detection
├── action_dispatcher.py     # Context-based gesture → action mapping
├── medical_viewer.py        # Medical image viewer module
├── collect_data.py          # Data collection tool
├── train_model.py           # Model training pipeline
├── import_external_data.py  # Import external gesture image datasets
├── dashboard/
│   ├── server.py            # Flask dashboard server
│   └── templates/
│       └── index.html       # Futuristic web UI
├── models/                  # Trained model files (not in repo — run train_model.py)
├── data/                    # Gesture dataset CSV (not in repo — run collect_data.py)
└── scans/                   # Place your scan images here
```

## Tech Stack

- **MediaPipe** — hand landmark detection
- **scikit-learn** — Random Forest gesture classifier
- **OpenCV** — camera feed and image display
- **Flask** — web dashboard
- **pyautogui** — system action dispatch
