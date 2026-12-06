from datetime import date,datetime
from flask import Blueprint, flash, redirect,render_template, request, session, url_for
from matplotlib.backend_bases import cursors
from matplotlib.font_manager import weight_dict
from numpy import bmat
from .auth import login_required
from .db import get_db_connection


main_bp = Blueprint('main',__name__)

@main_bp.route('/')
def index():
    return render_template('index.html')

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
        
