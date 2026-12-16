import cv2
import mediapipe as mp
from utils import calculate_angle


# Bước 1: Khởi tạo công cụ vẽ và mô hình Pose của MediaPipe
mp_drawing = mp.solutions.drawing_utils
mp_pose = mp.solutions.pose
cap = cv2.VideoCapture(0)

# Mở mô hình Pose (độ tin cậy phát hiện và theo dõi >= 50%)
with mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5) as pose:
    while cap.isOpened():
        ret, frame = cap.read()
        frame = cv2.flip(frame, 1)
        if not ret:
            break

        # Chuyển BGR -> RGB để đưa vào MediaPipe
        image_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Bước 2: Cho AI phân tích khung hình
        results = pose.process(image_rgb)

        # Bước 3: Kiểm tra xem có thấy người trong cam không rồi mới lấy tọa độ
        if results.pose_landmarks:
            landmarks = results.pose_landmarks.landmark
            
            # Lấy tọa độ (x, y) theo số thứ tự khớp lna
            vai = [landmarks[12].x,landmarks[12].y]
            khuyu = [landmarks[14].x,landmarks[14].y]
            co = [landmarks[16].x,landmarks[16].y]
            # Hoặc viết bằng tên có sẵn cho dễ đọc (kết quả y hệt)
            # hip = [landmarks[mp_pose.PoseLandmark.LEFT_HIP.value].x, ...]

            # Tính góc tại khuỷu tay (khuyu là điểm đỉnh ở giữa)
            angle = calculate_angle(vai, khuyu, co)

            # Vẽ bộ xương
            mp_drawing.draw_landmarks(
                frame,
                results.pose_landmarks,
                mp_pose.POSE_CONNECTIONS
            )

            # In góc bám ngay tại khớp khuỷu tay
            h, w, _ = frame.shape
            khuyu_px = (int(khuyu[0] * w), int(khuyu[1] * h))
            cv2.putText(
                frame,
                f"{int(angle)}",
                khuyu_px,
                cv2.FONT_HERSHEY_SIMPLEX,
                0.9,
                (0, 255, 0),
                2,
                cv2.LINE_AA
            )

            # (Tùy chọn) In thêm cố định ở góc trên-trái cho dễ đọc
            cv2.putText(
                frame,
                f"Elbow: {int(angle)}",
                (30, 60),
                cv2.FONT_HERSHEY_SIMPLEX,
                1.2,
                (0, 255, 0),
                2,
                cv2.LINE_AA
            )
        # Hiện lên màn hình
        cv2.imshow('Workout Tracker', frame)
        if cv2.waitKey(10) & 0xFF == ord('q'):
            break

cap.release()
cv2.destroyAllWindows()
