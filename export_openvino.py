import os
from ultralytics import YOLO
import openvino as ov
from pathlib import Path

# Chemin du modèle
model_path = Path("models/yolov8m.pt")
output_dir = model_path.parent / "yolov8m_openvino_model"

print(f"Chargement du modèle depuis {model_path}...")
model = YOLO(str(model_path))

# Export en format ONNX d'abord (étape intermédiaire nécessaire pour OpenVINO)
print("Exportation vers ONNX...")
onnx_path = model.export(format="onnx", opset=12)

# Conversion manuelle ONNX vers OpenVINO avec la nouvelle API
print(f"Conversion de {onnx_path} vers OpenVINO...")
ov_model = ov.convert_model(onnx_path)

# Sauvegarde du modèle OpenVINO
print(f"Sauvegarde du modèle dans {output_dir}...")
ov.save_model(ov_model, output_dir / "yolov8m.xml")

print("Exportation réussie !")
