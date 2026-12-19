"""Shared YOLO object detector. Model is cached after first load."""
import os
from functools import lru_cache
from ultralytics import YOLO

# Stable small pretrained COCO model. First use may download the weights.
MODEL_PATH = os.environ.get("VISIONTRACK_MODEL", "yolo11n.pt")

@lru_cache(maxsize=1)
def get_model():
    return YOLO(MODEL_PATH)

def detect_frame(frame, conf=0.35):
    """Return detections as pixel boxes [x1,y1,x2,y2], label and confidence."""
    result = get_model().predict(source=frame, conf=conf, verbose=False)[0]
    detections = []
    if result.boxes is not None:
        for box in result.boxes:
            xyxy = [round(float(v), 1) for v in box.xyxy[0].cpu().tolist()]
            cls_id = int(box.cls[0].item())
            score = float(box.conf[0].item())
            detections.append({
                "box": xyxy,
                "label": result.names.get(cls_id, str(cls_id)),
                "confidence": round(score, 3),
            })
    return detections
