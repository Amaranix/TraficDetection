import cv2
import sys
import yaml
from pathlib import Path

def main():
    config_path = "configs/default.yaml"
    if not Path(config_path).exists():
        print(f"[ERREUR] Config introuvable : {config_path}")
        return

    with open(config_path, "r") as f:
        config = yaml.safe_load(f)

    video_path = config["video"]["input_path"]
    if not Path(video_path).exists():
        print(f"[ERREUR] Vidéo introuvable : {video_path}")
        return

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"[ERREUR] Impossible d'ouvrir la vidéo : {video_path}")
        return

    ret, frame = cap.read()
    cap.release()

    if not ret:
        print("[ERREUR] Impossible de lire la première frame.")
        return

    h, w = frame.shape[:2]
    print(f"[OK] Résolution de la vidéo : {w}x{h}")

    # Dessiner la ligne actuelle (si configurée)
    line_cfg = config.get("line", {})
    start_norm = line_cfg.get("start", [0.1, 0.5])
    end_norm = line_cfg.get("end", [0.9, 0.5])

    p1 = (int(start_norm[0] * w), int(start_norm[1] * h))
    p2 = (int(end_norm[0] * w), int(end_norm[1] * h))

    # Redimensionner pour affichage si trop grand
    max_disp_w = 1280
    if w > max_disp_w:
        scale = max_disp_w / w
        disp_w = max_disp_w
        disp_h = int(h * scale)
        frame_disp = cv2.resize(frame, (disp_w, disp_h))
        p1_disp = (int(p1[0] * scale), int(p1[1] * scale))
        p2_disp = (int(p2[0] * scale), int(p2[1] * scale))
    else:
        frame_disp = frame
        p1_disp = p1
        p2_disp = p2

    # Dessiner la ligne en rouge/vert
    cv2.line(frame_disp, p1_disp, p2_disp, (0, 0, 255), 3)
    cv2.circle(frame_disp, p1_disp, 8, (0, 255, 0), -1)
    cv2.circle(frame_disp, p2_disp, 8, (255, 0, 0), -1)

    cv2.putText(frame_disp, "Ligne actuelle (Rouge). Vert=Start, Bleu=End", (20, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

    output_img_path = "data/output/debug_line.jpg"
    cv2.imwrite(output_img_path, frame_disp)
    print(f"[OK] Image de debug enregistrée sous : {output_img_path}")

if __name__ == "__main__":
    main()
