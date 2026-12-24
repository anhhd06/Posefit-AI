from http.client import HTTPException
import os,uuid
import cv2,mediapipe as mp
from flask import Blueprint,Response, flash,redirect,render_template,url_for,session, jsonify,request
from ai_engine.counter import ExerciseCounter
from ai_engine.video_analyzer import analyze_video
from werkzeug.utils import secure_filename
from app.auth import login_required
from app.db import get_db_connection


workout_bp = Blueprint('workout',__name__)
current_counter = None
exername = {
    "squat":      "Squat",
    "bicep_curl": "Bicep Curl",
    "push_up":     "Push-up",
}
def generate_frames(exercise_type):
    counter = ExerciseCounter(exercise_type=exercise_type)
    global current_counter
    current_counter = counter
    cap = cv2.VideoCapture(0)
    mp_drawing = mp.solutions.drawing_utils
    mp_pose = mp.solutions.pose
    try:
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
                _, buffer = cv2.imencode('.jpg', frame)
                frame_bytes = buffer.tobytes()  
                yield (b'--frame\r\n'
                        b'Content-Type: image/jpeg\r\n\r\n' + frame_bytes + b'\r\n')
    finally:
        cap.release()

@workout_bp.route('/video_feed/<exercise_type>')
def video_feed(exercise_type):
    return Response(
        generate_frames(exercise_type),
        mimetype='multipart/x-mixed-replace; boundary=frame'
    )

@workout_bp.route('/workout/<exercise_type>')
def workout_page(exercise_type):
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
    if exercise_type not in ExerciseCounter.EXERCISE_CONFIG:
        exercise_type = 'bicep_curl'
    return render_template('workout.html', exercise_type=exercise_type)

@workout_bp.route('/workout/status')
def workout_status():
    if current_counter is None:
        return jsonify({"count": 0, "stage": "-", "angle": 0, "feedback": "Ready"})
    return jsonify({
        "count": current_counter.count,
        "stage": current_counter.stage or "-",
        "angle": int(current_counter.angle),
        "feedback": current_counter.feedback,
        "exercise_type": current_counter.exercise_type
    })

@workout_bp.route('/workout/reset', methods=['POST'])
def workout_reset():
    if current_counter is not None:
        current_counter.reset()
    return jsonify({"status": "ok"})

@workout_bp.route('/workout/save', methods=['POST'])
@login_required
def save():
    if current_counter is None or current_counter.count == 0:
        flash('Chưa có kết quả','danger')
        return redirect(url_for('workout.workout_page',exercise_type = 'bicep_curl'))
    
    exer_name = exername[current_counter.exercise_type]
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        sql = "SELECT exercise_id FROM exercises WHERE exer_name = %s"
        cursor.execute(sql,(exer_name,))
        row = cursor.fetchone()
        exercise_id = row['exercise_id']
        sql = """
            INSERT INTO workout_logs(exercise_id,item_id,user_id,set_number,actual_reps)
            VALUES (%s,%s,%s,%s,%s)"""
        cursor.execute(sql,(exercise_id,None,session['user_id'],1,current_counter.count))
        cnx.commit()
        current_counter.reset()
        flash('Thêm lần tập thành công','success')
        return redirect(url_for('logs.list_logs'))
    except Exception as e:
        cnx.rollback()
        flash('Lỗi hệ thống','danger')
        return redirect(url_for('workout.workout_page',exercise_type = current_counter.exercise_type))
    finally:
        cursor.close()
        cnx.close()

UPLOAD_FOLDER = 'uploads'
ALLOWED_EXTENSIONS = {'mp4', 'mov', 'avi'}

@workout_bp.route('/workout/upload',methods = ['GET','POST'] )
@login_required
def workout_upload():
    if request.method == 'GET':
        return render_template('workout_upload.html',result = None)
    else:
        exercise_type = request.form.get('exercise_type','')
        if exercise_type not in ExerciseCounter.EXERCISE_CONFIG:
            flash('Bài tập không phù hợp','danger')
            return redirect(url_for('workout.workout_upload'))
        video = request.files.get('video')
        if not video or video.filename == '':
            flash('Lỗi video','danger')
            return redirect(url_for('workout.workout_upload'))
        if '.' not in video.filename or video.filename.rsplit('.',1)[1].lower() not in ALLOWED_EXTENSIONS:
            flash('Tên file k hợp lệ','danger')
            return redirect(url_for('workout.workout_upload'))
        os.makedirs(UPLOAD_FOLDER, exist_ok=True) # Tạo thư mục tạm /uploads
        filename = f"{uuid.uuid4().hex}_{secure_filename(video.filename)}"
        video_path = os.path.join(UPLOAD_FOLDER,filename)
        video.save(video_path) # Lưu file video vào /uploads
        try:
            result = analyze_video(video_path=video_path,exercise_type=exercise_type)
            return render_template('workout_upload.html',result = result)
        finally:
            if os.path.exists(video_path):
                os.remove(video_path)


@workout_bp.route('/workout/save_upload', methods = ['POST'])
@login_required
def save_upload():
    exercise_type = request.form.get('exercise_type')
    if exercise_type not in exername:
        flash('Tên bài tập k hợp lệ','danger')
        return redirect(url_for('workout.workout_upload'))
    reps = request.form.get('reps',type=int)
    if reps is None or reps <= 0:
        flash('Lượt tập k hợp lệ','danger')
        return redirect(url_for('workout.workout_upload'))
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        sql = """SELECT exercise_id FROM exercises WHERE exer_name = %s"""
        exer_name = exername[exercise_type]
        cursor.execute(sql,(exer_name,))
        exercise = cursor.fetchone()
        exercise_id = exercise['exercise_id']
        sql = """
            INSERT INTO workout_logs(exercise_id,item_id,user_id,set_number,actual_reps)
            VALUES (%s,%s,%s,%s,%s)
            """
        cursor.execute(sql,(exercise_id,None,session['user_id'],1,reps))
        cnx.commit()
        flash('Lưu lần tập thành công','success')
        return redirect(url_for('logs.list_logs'))
    except Exception as e:
        cnx.rollback()
        print('Lỗi database',e)
        flash('Lỗi hệ thống','danger')
        return redirect(url_for('workout.workout_upload'))
    finally:
        cursor.close()
        cnx.close()
