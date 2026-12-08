"""使用 Streamlit 與 MediaPipe Tasks 偵測圖片中的人體骨架。"""

from pathlib import Path
import urllib.request

import mediapipe as mp
import numpy as np
import streamlit as st
from PIL import Image, ImageDraw


MODEL_URL = (
    "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
    "pose_landmarker_full/float16/1/pose_landmarker_full.task"
)
MODEL_PATH = Path.home() / ".cache" / "mediapipe" / "pose_landmarker_full.task"

# MediaPipe Pose 的 33 個關鍵點連線索引。
POSE_CONNECTIONS = (
    (0, 1), (1, 2), (2, 3), (3, 7),
    (0, 4), (4, 5), (5, 6), (6, 8),
    (9, 10),
    (11, 12), (11, 13), (13, 15), (15, 17), (15, 19), (15, 21), (17, 19),
    (12, 14), (14, 16), (16, 18), (16, 20), (16, 22), (18, 20),
    (11, 23), (12, 24), (23, 24),
    (23, 25), (25, 27), (27, 29), (29, 31), (27, 31),
    (24, 26), (26, 28), (28, 30), (30, 32), (28, 32),
)


def ensure_model_file() -> Path:
    """若本機尚無模型，便下載至使用者快取資料夾。"""
    if MODEL_PATH.is_file() and MODEL_PATH.stat().st_size > 0:
        return MODEL_PATH

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = MODEL_PATH.with_suffix(".task.download")
    try:
        urllib.request.urlretrieve(MODEL_URL, temporary_path)
        temporary_path.replace(MODEL_PATH)
    except Exception:
        if temporary_path.exists():
            temporary_path.unlink()
        raise
    return MODEL_PATH


@st.cache_resource
def create_pose_landmarker(model_path: str):
    """建立並快取 MediaPipe Tasks 的 PoseLandmarker。"""
    options = mp.tasks.vision.PoseLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=model_path),
        running_mode=mp.tasks.vision.RunningMode.IMAGE,
        num_poses=5,
    )
    return mp.tasks.vision.PoseLandmarker.create_from_options(options)


def draw_pose(image: Image.Image, pose_landmarks: list) -> Image.Image:
    """將一組姿勢關鍵點與連線畫在圖片副本上。"""
    annotated = image.copy()
    draw = ImageDraw.Draw(annotated)
    width, height = annotated.size
    line_width = max(2, min(width, height) // 180)
    radius = max(3, line_width + 1)
    visible = []

    for landmark in pose_landmarks:
        visibility = getattr(landmark, "visibility", 1.0)
        visible.append(visibility is None or visibility >= 0.5)

    def point(index: int) -> tuple[int, int]:
        landmark = pose_landmarks[index]
        x = round(landmark.x * width)
        y = round(landmark.y * height)
        return (
            max(0, min(width - 1, x)),
            max(0, min(height - 1, y)),
        )

    for start, end in POSE_CONNECTIONS:
        if start < len(visible) and end < len(visible) and visible[start] and visible[end]:
            draw.line((point(start), point(end)), fill=(0, 220, 255), width=line_width)

    for index, is_visible in enumerate(visible):
        if is_visible:
            x, y = point(index)
            draw.ellipse(
                (x - radius, y - radius, x + radius, y + radius),
                fill=(255, 80, 80),
                outline=(255, 255, 255),
                width=1,
            )

    return annotated


def main() -> None:
    st.set_page_config(page_title="人體骨架偵測", layout="wide")
    st.title("人體骨架偵測")
    st.write("載入一張圖片，使用 MediaPipe PoseLandmarker 偵測並顯示人體骨架。")

    uploaded_file = st.file_uploader(
        "載入圖片",
        type=("jpg", "jpeg", "png", "webp"),
        accept_multiple_files=False,
    )

    if uploaded_file is None:
        st.info("請按「載入圖片」並選擇一張圖片。")
        return

    try:
        original_image = Image.open(uploaded_file).convert("RGB")
    except Exception as error:
        st.error(f"無法讀取圖片：{error}")
        return

    annotated_image = original_image.copy()
    detection_error = None
    pose_count = 0

    try:
        with st.spinner("正在載入模型並偵測人體骨架…"):
            model_path = ensure_model_file()
            landmarker = create_pose_landmarker(str(model_path))
            mp_image = mp.Image(
                image_format=mp.ImageFormat.SRGB,
                data=np.asarray(original_image),
            )
            result = landmarker.detect(mp_image)

        pose_count = len(result.pose_landmarks)
        for pose_landmarks in result.pose_landmarks:
            annotated_image = draw_pose(annotated_image, pose_landmarks)
    except Exception as error:
        detection_error = str(error)

    st.subheader("圖片結果")
    left_column, right_column = st.columns(2)
    with left_column:
        st.markdown("**原始圖片**")
        st.image(original_image, use_container_width=True)
    with right_column:
        st.markdown("**人體骨架偵測結果**")
        st.image(annotated_image, use_container_width=True)

    if detection_error:
        st.error(f"人體骨架偵測失敗：{detection_error}")
    elif pose_count == 0:
        st.info("這張圖片中沒有偵測到人體。")
    else:
        st.success(f"偵測到 {pose_count} 個人體姿勢。")


if __name__ == "__main__":
    main()
