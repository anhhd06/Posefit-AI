import mysql
import mysql.connector
from werkzeug.exceptions import HTTPException
from app.auth import login_required,admin_required
from .db import get_db_connection
from flask import Blueprint,render_template, request, flash, redirect, session, url_for,abort
MUSCLE_GROUP_VI = {
    "Legs": "Chân / Đùi",
    "Arms": "Tay",
    "Chest": "Ngực",
    "Back": "Lưng",
    "Shoulders": "Vai",
    "Core": "Bụng / Core",
    }

exercises_bp = Blueprint('exercises',__name__,url_prefix="/exercises")

# danh sách bài tập
@exercises_bp.route("/")
def exercises():
    # 1. Đọc các tham số
    q = request.args.get('q','').strip()
    environment = request.args.get('environment','').strip()
    difficulty = request.args.get('difficulty','').strip()
    ai_only = request.args.get('ai_only','').strip()

    # 2. Lấy câu vấn an toàn
    sql = "SELECT * FROM exercises Where 1=1"
    params = []

    if q:
        sql += " AND exer_name LIKE %s"
        params.append(f"%{q}%")
    if environment:
        sql+= " AND FIND_IN_SET(%s,environment) > 0"
        params.append(environment)
    if difficulty:
        sql += " AND difficulty = %s"
        params.append(difficulty)
    if ai_only:
        sql += " AND ai_supported = True"
    # 3. Truy vấn
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        cursor.execute(sql,tuple(params))
        exercises_list = cursor.fetchall()
    except Exception as e:
        print('Lỗi db : ',e)
        flash("Lỗi hệ thống","danger")
        return redirect(url_for('main.index'))
    finally:
        cursor.close()
        cnx.close()

    # 4. Trả về html

    return render_template('exercises.html',
                           exercises = exercises_list,
                           q=q,environment=environment,difficulty = difficulty, 
                           ai_only=ai_only,muscle_map = MUSCLE_GROUP_VI)

# Xem chi tiết bài tập
@exercises_bp.route('/<int:exercise_id>')
def detail(exercise_id):
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        sql = "SELECT * FROM exercises WHERE exercise_id = %s"
        cursor.execute(sql,(exercise_id,))
        exercise = cursor.fetchone()
    except Exception as e:
        print("Lỗi data base : ",e)
        flash('Lỗi hệ thống','danger')
        return redirect(url_for('exercises.exercises'))
    finally:
        cursor.close()
        cnx.close()
    if exercises is None:
        abort(404) 
    return render_template('exercise_detail.html',exercise = exercise,muscle_group = MUSCLE_GROUP_VI)

# Thêm bài tập
@exercises_bp.route('/add',methods = ["GET","POST"])
@admin_required
def add():
    if request.method == "GET":
        return render_template('exercise_add.html',muscle_group=MUSCLE_GROUP_VI)
    else:
        exer_name = request.form.get('exer_name','').strip()

        valid_envs = {"home", "gym", "outdoor"}
        env_list = [e for e in request.form.getlist('environment') if e in valid_envs]
        environment = ",".join(env_list) or None

        muscle_group = request.form.get('muscle_group','').strip()
        difficulty = request.form.get('difficulty','beginner').strip()
        description = request.form.get('description','').strip()
        ai_supported = int(request.form.get('ai_supported',0))
        if not exer_name:
            flash("Vui lòng nhập tên","danger")
            return redirect(url_for('exercises.exercises'))
        cnx = get_db_connection()
        cursor = cnx.cursor(dictionary=True)
        try:
            sql = """
                INSERT INTO exercises(exer_name, environment, muscle_group, description, difficulty, ai_supported)
                VALUES(%s,%s,%s,%s,%s,%s)"""
            cursor.execute(sql,(exer_name,environment,muscle_group,description,difficulty,ai_supported))
            cnx.commit()
        except Exception as e:
            cnx.rollback()
            print('Lỗi database',e)
            flash('Lỗi hệ thống','danger')
            return redirect(url_for('exercises.exercises'))
        finally:
            cursor.close()
            cnx.close()
        flash('Thêm thành công','success')
        return redirect(url_for('exercises.exercises'))

#Sửa bài tập
@exercises_bp.route('/<int:exercise_id>/edit', methods = ["GET","POST"])
@admin_required
def edit(exercise_id):
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        # check chung xem tồn tại exer_id không
        sql = "SELECT * FROM exercises WHERE exercise_id = %s"
        cursor.execute(sql,(exercise_id,))
        exercise = cursor.fetchone()
        if not exercise:
            abort(404)

        # 1 Nhánh GET
        if request.method == "GET":
            return render_template('exercise_edit.html',exercise = exercise,muscle_group = MUSCLE_GROUP_VI)
        else:
            exer_name = request.form.get('exer_name','').strip()
            
            valid_envs = {"home", "gym", "outdoor"}
            env_list = [e for e in request.form.getlist('environment') if e in valid_envs]
            environment = ",".join(env_list) or None

            muscle_group = request.form.get('muscle_group','').strip()
            difficulty = request.form.get('difficulty','beginner').strip()
            description = request.form.get('description','').strip()
            ai_supported = int(request.form.get('ai_supported',0))
            if not exer_name:
                flash("Không được để tên trống","danger")
                return redirect(url_for('exercises.edit', exercise_id=exercise_id))

            sql = """
                UPDATE exercises
                SET exer_name = %s,
                    environment = %s,
                    muscle_group = %s,
                    description = %s,
                    difficulty = %s,
                    ai_supported = %s
                WHERE exercise_id = %s"""
            cursor.execute(sql,(exer_name,environment,muscle_group,description,difficulty,ai_supported,exercise_id))
            cnx.commit()
            flash('Sửa thành công','success')
            return redirect(url_for('exercises.exercises'))

    except HTTPException:
        raise  # cho abort(404) đi qua bình thường
    except Exception as e:
        cnx.rollback()
        print('Lỗi database',e)
        flash('Lỗi hệ thống','danger')
        return redirect(url_for('exercises.exercises'))
    finally:
        cursor.close()
        cnx.close()
        
@exercises_bp.route('/<int:exercise_id>/delete', methods = ["POST"])
@admin_required
def delete(exercise_id):
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        sql = "DELETE FROM exercises WHERE exercise_id = %s"
        cursor.execute(sql,(exercise_id,))
        if cursor.rowcount == 0:
            abort(404)
        cnx.commit()
    except mysql.connector.Error as err:
        cnx.rollback()
        if err.errno == 1451:
            flash('Không thể xóa bài tập vì đang có trong lịch tập hoặc nhật ký','danger')
        else:
            flash(f"Có lỗi cơ sở dữ liệu xảy ra: {err.msg}", "danger")

    finally:
        cursor.close()
        cnx.close()
    flash('Xóa bài tập thành công','success')
    return redirect(url_for('exercises.exercises'))

