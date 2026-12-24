from datetime import date,datetime,timedelta
from flask import Blueprint, flash, redirect,render_template, request, session, url_for
from .auth import login_required
from .db import get_db_connection


main_bp = Blueprint('main',__name__)
@main_bp.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('main.dashboard'))
    return render_template('index.html')

@main_bp.route('/dashboard')
@login_required
def dashboard():
        cnx = get_db_connection()
        cursor = cnx.cursor(dictionary=True)
        try:
            sql = """
                SELECT
                COUNT(*) AS total_plans,
                COALESCE(SUM(status = 'completed'), 0) AS completed_plans
                FROM workout_plans
                WHERE user_id = %s"""
            cursor.execute(sql, (session['user_id'],))
            plan_stats = cursor.fetchone()
            total_plans = plan_stats['total_plans']
            completed_plans = int(plan_stats['completed_plans'])  # ép int cho gọn vì SUM trả về Decimal

            sql = """
                SELECT COUNT(*) AS total_ai_sp
                FROM exercises
                WHERE ai_supported = 1"""
            cursor.execute(sql)
            ai_stats = cursor.fetchone()
            total_ai_sp = ai_stats['total_ai_sp']
            sql = """
                SELECT *
                FROM workout_plans
                WHERE status = 'planned' AND user_id = %s AND plan_date >= CURDATE()
                ORDER BY plan_date ASC 
                LIMIT 3"""
            cursor.execute(sql,(session['user_id'],))
            upcoming_plans = cursor.fetchall()
            # Tổng số lượt (set) đã ghi nhận
            sql = """
                SELECT COUNT(*) AS total_logs
                FROM workout_logs
                WHERE user_id = %s
            """
            cursor.execute(sql, (session['user_id'],))
            total_logs = cursor.fetchone()['total_logs']

            #  3 dòng nhật ký gần nhất
            sql = """
                SELECT wl.log_id, wl.performed_at, wl.set_number, wl.actual_reps, e.exer_name
                FROM workout_logs wl
                JOIN exercises e ON wl.exercise_id = e.exercise_id
                WHERE wl.user_id = %s
                ORDER BY wl.performed_at DESC, wl.log_id DESC
                LIMIT 3
            """
            cursor.execute(sql, (session['user_id'],))
            recent_logs = cursor.fetchall()

            # Lấy ngày và tổng rep trong ngày của 7 ngày gần nhất
            sql = """
                SELECT DATE(performed_at) as log_day, sum(actual_reps) as total_rep
                FROM workout_logs
                WHERE user_id = %s AND performed_at >= CURDATE() - INTERVAL 6 DAY
                GROUP BY DATE(performed_at)"""

            cursor.execute(sql,(session['user_id'],))
            rows = cursor.fetchall()
            reps_by_date = {}
            for row in rows:  
                reps_by_date[row['log_day']] = int(row['total_rep'])

            chart_labels = []
            chart_reps = []
            for i in range(6,-1,-1):
                d = date.today() - timedelta(days = i)
                chart_labels.append(d.strftime('%d/%m'))
                chart_reps.append(reps_by_date.get(d,0))
            return  render_template('dashboard.html',
                                    total_plans = total_plans,
                                    completed_plans = completed_plans,
                                    total_ai_sp =total_ai_sp,
                                    upcoming_plans = upcoming_plans,
                                    total_logs=total_logs,
                                    recent_logs=recent_logs,
                                    chart_labels = chart_labels,
                                    chart_reps = chart_reps)
        except Exception as e:
            print('Lỗi database',e)
            flash('Lỗi hệ thống','danger')
            return render_template('dashboard.html',
                                    total_plans=0,
                                    completed_plans=0,
                                    total_ai_sp=0, 
                                    upcoming_plans=[],
                                    total_logs=0, 
                                    recent_logs=[],
                                    chart_labels = [],
                                    chart_reps = [])
        finally:
            cursor.close()
            cnx.close()

@main_bp.route('/profile', methods = ["GET","POST"] )
@login_required
def profile():
    user_id = session['user_id']
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        # Người dùng xem thông tin
        if request.method == "GET":
            # 1. Truy vấn người dùng
            sql = """
                SELECT user_id, username, first_name, last_name, birthday, sex, weight, height 
                FROM users WHERE user_id = %s
            """
            cursor.execute(sql,(user_id,))
            user = cursor.fetchone()
            if not user:
                flash("Người dùng không tồn tại","danger")
                return redirect(url_for('main.index'))
            
            # 2. Tính chỉ số BMI
            if user['weight'] == None or user['height'] == None:
                BMI = None
            else:
                BMI = round(float(user['weight']) / ((float(user['height']) / 100) ** 2), 1)

            # phân loại theo BMI
            if BMI == None:
                BMI_status = None
            elif BMI < 18.5:
                BMI_status = "Thiếu cân (gầy)"
            elif BMI < 23:
                BMI_status = "Bình thường"
            elif BMI < 25:
                BMI_status = "Thừa cân, tiền béo phì"
            else:
                BMI_status = "Béo phì"

            return render_template('profile.html',user = user,bmi = BMI,bmi_status = BMI_status)
        # Người dùng nhập thông tin
        else:
            birthday_str = request.form.get('birthday','').strip()
            height_str = request.form.get('height','').strip()
            weight_str = request.form.get('weight','').strip()
            sex = request.form.get('sex','').strip()

            fields = []   # lưu các phần "ten_cot = %s"
            values = []   # lưu giá trị tương ứng

            # 1. Nếu có nhập ngày sinh
            if birthday_str:
                try:
                    birthday = datetime.strptime(birthday_str, "%Y-%m-%d").date()
                except ValueError:
                    flash("Ngày sinh không đúng định dạng", "danger")
                    return redirect(url_for('main.profile'))

                if birthday >= date.today():
                    flash("Ngày sinh phải nhỏ hơn ngày hiện tại", "danger")
                    return redirect(url_for('main.profile'))

                fields.append("birthday = %s")
                values.append(birthday)

            # 2. Nếu có nhập chiều cao
            if height_str:
                try:
                    height = float(height_str)
                except ValueError:
                    flash("Chiều cao phải là số hợp lệ", "danger")
                    return redirect(url_for('main.profile'))

                if not (50 <= height <= 250):
                    flash("Chiều cao phải nằm trong khoảng 50-250 cm", "danger")
                    return redirect(url_for('main.profile'))

                fields.append("height = %s")
                values.append(height)

            # 3. Nếu có nhập cân nặng
            if weight_str:
                try:
                    weight = float(weight_str)
                except ValueError:
                    flash("Cân nặng phải là số hợp lệ", "danger")
                    return redirect(url_for('main.profile'))

                if not (20 <= weight <= 300):
                    flash("Cân nặng phải nằm trong khoảng 20–300 kg", "danger")
                    return redirect(url_for('main.profile'))

                fields.append("weight = %s")
                values.append(weight)

            # 4. Nếu có chọn giới tính
            if sex:
                valid_sex = {"Nam", "Nữ", "Khác"}  # chỉnh cho khớp DB của bạn
                if sex not in valid_sex:
                    flash("Giới tính không hợp lệ", "danger")
                    return redirect(url_for('main.profile'))

                fields.append("sex = %s")
                values.append(sex)

            # 5. Nếu người dùng bấm lưu mà không nhập gì cả
            if not fields:
                flash("Vui lòng nhập ít nhất một thông tin để cập nhật", "warning")
                return redirect(url_for('main.profile'))

            # 6. Ghép câu UPDATE động (tên cột cố định nên vẫn an toàn SQL Injection)
            sql = f"UPDATE users SET {', '.join(fields)} WHERE user_id = %s"
            values.append(user_id)

            cursor.execute(sql, tuple(values))
            cnx.commit()

            flash("Cập nhật hồ sơ thành công", "success")
            return redirect(url_for('main.profile'))
    except Exception as e:
        cnx.rollback()
        print("Lỗi database: ",e)
        flash("Có lỗi hệ thống, vui lòng thử lại","danger")
        return redirect(url_for('main.index'))
    finally:
        cursor.close()
        cnx.close()
        
