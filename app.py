import streamlit as st
import cv2
import yaml
import numpy as np
from pathlib import Path
import uuid
import pandas as pd
import plotly.express as px
import supervision as sv

from src.config import Config
from src.detection.yolo_detector import YOLODetector
from src.tracking.byte_tracker import ByteTracker
from src.counting.line_counter import LineCounter
from src.visualization.annotator import Annotator
from src.io.exporter import Exporter
from src.db.database import DatabaseManager
from src.analysis.speed_calculator import SpeedCalculator

st.set_page_config(page_title="Omniroute Monitor", layout="wide")

# Onglets
tab1, tab2 = st.tabs(["Traitement Vidéo", "Statistiques & Rapports"])

# --- TAB 1 : Traitement ---
with tab1:
    st.title("Omniroute - Monitoring Professionnel")
    st.sidebar.header("Paramètres")
    config_path = "configs/default.yaml"
    with open(config_path, "r") as f:
        config_data = yaml.safe_load(f)

    conf_min = st.sidebar.slider("Seuil de détection", 0.1, 1.0, config_data['model']['confidence_threshold'])
    uploaded_file = st.sidebar.file_uploader("Charger une vidéo", type=["mp4"])
    run = st.sidebar.button("Lancer le traitement")

    # Stockage de session_id dans session_state pour relire les stats après
    if "current_session_id" not in st.session_state:
        st.session_state.current_session_id = None

    if run and uploaded_file:
        input_path = Path("data/input/temp.mp4")
        with open(input_path, "wb") as f:
            f.write(uploaded_file.getbuffer())

        cfg = Config.from_yaml(config_path)
        cfg.model.confidence_threshold = conf_min

        st.session_state.current_session_id = str(uuid.uuid4())
        db = DatabaseManager()

        # Initialisation pipeline
        detector = YOLODetector(
            model_path=cfg.model.path,
            confidence_threshold=cfg.model.confidence_threshold,
            iou_threshold=cfg.model.iou_threshold,
            device=cfg.model.device,
            classes=cfg.model.classes
        )
        tracker = ByteTracker(
            track_activation_threshold=cfg.tracker.track_activation_threshold,
            lost_track_buffer=cfg.tracker.lost_track_buffer,
            minimum_matching_threshold=cfg.tracker.minimum_matching_threshold,
            frame_rate=cfg.tracker.frame_rate
        )

        cap = cv2.VideoCapture(str(input_path))
        frame_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        fps = cap.get(cap.get(cv2.CAP_PROP_FPS) > 0 and cv2.CAP_PROP_FPS or 30) # fallback safety
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        # Définition de la zone ROI
        roi_points = np.array([[int(p[0] * frame_width), int(p[1] * frame_height)] for p in cfg.roi.points])
        polygon_zone = sv.PolygonZone(polygon=roi_points)

        counter = LineCounter(
            line_start=cfg.line.start,
            line_end=cfg.line.end,
            cooldown_frames=cfg.line.crossing_cooldown_frames,
            frame_width=frame_width,
            frame_height=frame_height
        )
        speed_calculator = SpeedCalculator(
            pixels_per_meter=cfg.calibration.pixels_per_meter,
            fps=fps if fps > 0 else 30.0
        )
        annotator = Annotator(
            frame_width=frame_width,
            frame_height=frame_height,
            line_p1=counter.p1,
            line_p2=counter.p2
        )
        exporter = Exporter(
            output_dir=cfg.video.output_path,
            video_name="demo_output",
            frame_width=frame_width,
            frame_height=frame_height,
            fps=fps if fps > 0 else 30.0
        )

        col_video, col_stats = st.columns([3, 1])
        stframe = col_video.empty()
        count_placeholder = col_stats.empty()
        progress_bar = st.progress(0)

        frame_idx = 0
        while cap.isOpened():
            ret, frame = cap.read()
            if not ret: break

            detections = detector.detect(frame)

            # Application du filtrage ROI via constructeur standard de sv.Detections
            roi_detections = []
            for det in detections:
                xyxy_arr = np.array([det.bbox])
                mask_arr = np.array([det.class_id])
                sv_det = sv.Detections(
                    xyxy=xyxy_arr,
                    confidence=np.array([det.confidence]),
                    class_id=mask_arr
                )
                if polygon_zone.trigger(sv_det).any():
                    roi_detections.append(det)

            tracks = tracker.update(roi_detections, frame_idx)
            speeds = speed_calculator.update(tracks, frame_idx)
            state = counter.update(tracks, frame_idx)

            annotated_frame = annotator.annotate(frame, tracks, state, speeds)
            # Dessiner la zone ROI
            annotated_frame = sv.draw_polygon(annotated_frame, roi_points, color=sv.Color.WHITE)

            exporter.write_frame(annotated_frame)
            exporter.write_events(state, speeds)

            for event in state.events:
                veh_speed = speeds.get(event.track_id, 0.0)
                db.insert_event(st.session_state.current_session_id, event, speed=veh_speed)

            if frame_idx % 10 == 0:
                frame_rgb = cv2.cvtColor(annotated_frame, cv2.COLOR_BGR2RGB)
                stframe.image(frame_rgb, use_column_width=True)
                count_placeholder.metric("Véhicules (IN/OUT)", f"{state.total_in()} / {state.total_out()}")

            progress_bar.progress(min((frame_idx + 1) / max(total_frames, 1), 1.0))
            frame_idx += 1

        cap.release()
        exporter.finalize(state)
        st.success("Traitement terminé.")

        output_video_path = Path(cfg.video.output_path) / "demo_output_annotated.mp4"
        if output_video_path.exists():
            with open(output_video_path, "rb") as f:
                st.download_button("Télécharger vidéo annotée", f, file_name="resultat.mp4", mime="video/mp4")
    else:
        st.info("Chargez une vidéo et cliquez sur 'Lancer le traitement'.")

# --- TAB 2 : Stats ---
with tab2:
    st.title("Statistiques & Rapports")
    if st.session_state.current_session_id:
        db = DatabaseManager()
        events = db.get_events(st.session_state.current_session_id)
        if events:
            df = pd.DataFrame(events)
            st.metric("Total événements", len(df))

            col1, col2 = st.columns(2)
            with col1:
                fig_class = px.histogram(df, x="class_name", title="Répartition par type")
                st.plotly_chart(fig_class)
            with col2:
                fig_speed = px.box(df, y="speed_kmh", title="Distribution des vitesses (km/h)")
                st.plotly_chart(fig_speed)
        else:
            st.warning("Aucune donnée disponible pour la session courante.")
    else:
        st.info("Lancez un traitement dans l'onglet 'Traitement Vidéo' pour voir les statistiques.")
