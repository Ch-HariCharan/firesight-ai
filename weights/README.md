# Weights Directory for FireSight-AI

This directory stores YOLO model weights used by FireSight-AI.

## 1. Base Model (`yolo11n.pt`)
- **Default file:** `weights/yolo11n.pt`
- Automatically loaded by `FireSight-AI`.
- Detects `person` (Class ID 0) with high speed and low latency on CPU and GPU.

---

## 2. Custom Fire & Smoke Model (`fire_smoke_yolo11.pt`)
- **Target filename:** `weights/fire_smoke_yolo11.pt`
- When placed in this directory, `FireSight-AI` automatically detects and uses it to identify **Fire** and **Smoke** using deep learning.

### How to get or train a custom model:
1. **Using Roboflow Datasets:**
   - Search for **"Fire and Smoke detection"** on Roboflow Universe (thousands of labeled datasets are freely available).
   - Export dataset in **YOLOv8 / YOLO11 format**.
2. **Train using Ultralytics YOLO11:**
   ```bash
   yolo detect train data=fire_dataset.yaml model=yolo11n.pt epochs=50 imgsz=640
   ```
3. Copy the resulting `best.pt` file to this folder:
   ```bash
   copy runs/detect/train/weights/best.pt weights/fire_smoke_yolo11.pt
   ```

---

## 3. Demo Fallback Mode (No Weights Needed for Guide Demos!)
If you do not have `weights/fire_smoke_yolo11.pt`, `FireSight-AI` will seamlessly activate the **Demo Flame Heuristic Fallback**:
- Flick a lighter or hold a flame in front of the webcam.
- It will instantly highlight the flame, label it as `Fire: ~90%`, and trigger the alert system.
