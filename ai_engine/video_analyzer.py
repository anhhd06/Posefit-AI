import cv2,mediapipe as mp
from ai_engine.counter import ExerciseCounter
WARNING_FEEDBACKS = {"Go lower", "Keep back straight", "Curl higher"}
def analyze_video(video_path, exercise_type):
    counter = ExerciseCounter(exercise_type=exercise_type)
    cap = cv2.VideoCapture(video_path)
    feedback_warnings = set()
    #  Khởi tạo công cụ vẽ và mô hình Pose của MediaPipe
    mp_pose = mp.solutions.pose
    total_frames = 0
    detected_frames = 0
    try:
        with mp_pose.Pose(min_detection_confidence=0.5, min_tracking_confidence=0.5) as pose:
            while cap.isOpened():
                ret, frame = cap.read()
                if not ret:
                    break
                total_frames += 1
                # Chuyển BGR -> RGB để đưa vào MediaPipe
                image_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                
                # Cho AI phân tích khung hình
                results = pose.process(image_rgb)

                # Bước 3: Kiểm tra xem có thấy người trong cam không rồi mới lấy tọa độ
                if results.pose_landmarks:
                    detected_frames += 1
                    landmarks = results.pose_landmarks.landmark
                    # truyền landmarks vào bộ đếm
                    counter.process(landmarks=landmarks)
                    if counter.feedback in WARNING_FEEDBACKS:
                        feedback_warnings.add(counter.feedback)
                        
            return {
                "exercise_type": exercise_type,
                "reps": counter.count,
                "warnings" : list(feedback_warnings),
                "total_frames": total_frames,
                "detected_frames": detected_frames
            }
    finally:
        cap.release()

if __name__ == "__main__":
    print(analyze_video(r'D:\Project\Posefit-AI\test_videos\squat.mp4', "squat"))