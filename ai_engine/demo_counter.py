import cv2,mediapipe as mp
from ai_engine.counter import ExerciseCounter

counter = ExerciseCounter('squat')
cap = cv2.VideoCapture(r'D:\Project\Posefit-AI\test_videos\squat.mp4')
# cap = cv2.VideoCapture(0)
#  Khởi tạo công cụ vẽ và mô hình Pose của MediaPipe
mp_drawing = mp.solutions.drawing_utils
mp_pose = mp.solutions.pose


# Mở mô hình Pose (độ tin cậy phát hiện và theo dõi >= 50%)
with mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5) as pose:
    while cap.isOpened():
        ret, frame = cap.read()

        if not ret:
            break
        frame = cv2.flip(frame, 1)
        # Chuyển BGR -> RGB để đưa vào MediaPipe
        image_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        
        # Cho AI phân tích khung hình
        results = pose.process(image_rgb)

        # Bước 3: Kiểm tra xem có thấy người trong cam không rồi mới lấy tọa độ
        if results.pose_landmarks:
            landmarks = results.pose_landmarks.landmark
            # truyền landmarks vào bộ đếm
            counter.process(landmarks=landmarks)
            # Vẽ bộ xương
            mp_drawing.draw_landmarks(
                frame,
                results.pose_landmarks,
                mp_pose.POSE_CONNECTIONS
            )
            
        cv2.rectangle(frame, (0, 0), (360, 150),(0,0,0) , -1)

         # In 5 dòng thông tin
        cv2.putText(frame, f"EXERCISE: {counter.exercise_type}", (10, 28),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(frame, f"REPS: {counter.count}", (10, 56),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(frame, f"STAGE: {counter.stage or '-'}", (10, 84),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(frame, f"ANGLE: {int(counter.angle)}", (10, 112),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
        cv2.putText(frame, f"FEEDBACK: {counter.feedback}", (10, 140),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 0), 2, cv2.LINE_AA)
        
        # Hiện lên màn hình
        cv2.imshow('Workout Tracker', frame)
        key =  cv2.waitKey(10) & 0xFF 
        if key == ord('q'):
            break
        elif key == ord('r'):
            counter.reset()
        elif key == ord('1'):
            counter = ExerciseCounter('bicep_curl')
        elif key == ord('2'):
            counter = ExerciseCounter('squat')
        elif key == ord('3'):
            counter = ExerciseCounter('push_up')
cap.release()
cv2.destroyAllWindows()