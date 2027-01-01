from ultralytics import YOLO
from pathlib import Path

MODEL_PATH = Path(
    "runs/detect/runs/vehicle_detection/"
    "traffix_vehicle_model/weights/best.pt"
)

TEST_FOLDER = Path("vehicle_dataset_roboflow_clean/test/images")

print("Loading TRAFFIX custom vehicle detection model...")

model = YOLO(str(MODEL_PATH))

print("Testing vehicle detection...")

results = model.predict(
    source=str(TEST_FOLDER),
    imgsz=416,
    conf=0.25,
    save=True
)

print("\nTesting completed successfully!")

print("Detected images:", len(results))
print("Results saved inside the runs/detect folder.")