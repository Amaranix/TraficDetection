from pathlib import Path

import cv2
import yaml


def main():
    config_path = "configs/default.yaml"
    if not Path(config_path).exists():
        print(f"[ERREUR] Config introuvable : {config_path}")
        return

    with open(config_path) as f:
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

    # Redimensionner pour affichage si trop grand
    max_disp_w = 1280
    if w > max_disp_w:
        frame_disp = cv2.resize(frame, (max_disp_w, int(h * max_disp_w / w)))
    else:
        frame_disp = frame
    disp_h, disp_w = frame_disp.shape[:2]

    # Lignes de comptage (rouge), départ en vert et arrivée en bleu
    for line in config.get("lines", []):
        p1 = (int(line["start"][0] * disp_w), int(line["start"][1] * disp_h))
        p2 = (int(line["end"][0] * disp_w), int(line["end"][1] * disp_h))
        cv2.line(frame_disp, p1, p2, (0, 0, 255), 3)
        cv2.circle(frame_disp, p1, 8, (0, 255, 0), -1)
        cv2.circle(frame_disp, p2, 8, (255, 0, 0), -1)
        cv2.putText(frame_disp, line.get("name", ""), (p1[0], p1[1] - 12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

    # Rectangle de calibration au sol (jaune), numéroté dans l'ordre attendu
    ground = config.get("calibration", {}).get("ground_points")
    if ground:
        pts = [(int(x * disp_w), int(y * disp_h)) for x, y in ground]
        for i, pt in enumerate(pts):
            cv2.line(frame_disp, pt, pts[(i + 1) % 4], (0, 255, 255), 2)
            cv2.putText(frame_disp, str(i + 1), pt, cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2)

    output_img_path = "data/output/debug_line.jpg"
    cv2.imwrite(output_img_path, frame_disp)
    print(f"[OK] Image de debug enregistrée sous : {output_img_path}")

if __name__ == "__main__":
    main()
