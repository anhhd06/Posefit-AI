import mysql
from mysql.connector import Error, IntegrityError
from datetime import date
import mysql.connector
from werkzeug.exceptions import HTTPException
from flask import Blueprint, flash, redirect, render_template, request, session, url_for,abort
from app import exercises
from app.auth import login, login_required
from app.db import get_db_connection

logs_bp = Blueprint('logs',__name__,url_prefix='/logs')

@logs_bp.route('/add',methods = ['GET','POST'])
@login_required
def add():
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    user_id = session.get('user_id')
    try:
        if request.method == 'GET':
            sql = "SELECT exercise_id,exer_name FROM exercises ORDER BY exer_name"
            cursor.execute(sql)
            exercises = cursor.fetchall()

            item_id = request.args.get('item_id',type=int)

            selected_item = None
            if item_id is not None:
                sql = """
                    SELECT wpi.item_id, wpi.exercise_id, wpi.target_set, wpi.rep_per_set
                    FROM workout_plan_items wpi
                    JOIN workout_plans wp ON wpi.plan_id = wp.plan_id
                    WHERE wpi.item_id = %s AND wp.user_id = %s"""
                cursor.execute(sql,(item_id,user_id))
                selected_item = cursor.fetchone()
                if not selected_item:
                    abort(404)
            return render_template('log_add.html',exercises = exercises, selected_item = selected_item)
        else:
            exercise_id = request.form.get('exercise_id',type=int)
            item_id = request.form.get('item_id',type=int)
            set_number = request.form.get('set_number', type=int)
            actual_reps = request.form.get('actual_reps', type=int)

            #1. Kiểm tra điều kiện của dữ liệu
            if not exercise_id or actual_reps is None:
                flash('Vui lòng chọn bài tập và nhập số lần thực hiện','danger')
                return redirect(url_for('logs.add'))
            if actual_reps < 0:
                flash('Số lần thực hiện k được bé hơn không','danger')
                return redirect(url_for('logs.add'))
            if set_number is not None and set_number <= 0:
                flash('Số hiệp phải lớn hơn 0', 'warning')
                return redirect(url_for('logs.add'))
            
            # 3. Nếu có item_id, kiểm tra item đó có đúng thuộc user hiện tại không
            if item_id is not None:
                sql_check = """
                    SELECT wpi.item_id
                    FROM workout_plan_items wpi
                    JOIN workout_plans wp ON wpi.plan_id = wp.plan_id
                    WHERE wpi.item_id = %s AND wp.user_id = %s
                """
                cursor.execute(sql_check, (item_id, user_id))
                if not cursor.fetchone():
                    abort(404)

            # 4. Lưu vào workout_logs (performed_at tự lấy CURRENT_TIMESTAMP)
            sql = """
                INSERT INTO workout_logs (exercise_id, item_id, user_id,  set_number, actual_reps)
                VALUES (%s, %s, %s, %s, %s)
            """
            cursor.execute(sql, (exercise_id, item_id, user_id,  set_number, actual_reps))
            cnx.commit()

            flash('Đã ghi nhận nhật ký tập!', 'success')
            return redirect(url_for('logs.list_logs'))
    except HTTPException:
        raise
    except IntegrityError as e:
        cnx.rollback()
        print('Lỗi ràng buộc dữ liệu:', e)
        flash('Dữ liệu bài tập không hợp lệ!', 'danger')
        return redirect(url_for('logs.add'))
    except Error as e:
        cnx.rollback()
        print('Lỗi MySQL:', e)
        flash('Lỗi cơ sở dữ liệu, vui lòng thử lại!', 'danger')
        return redirect(url_for('logs.add'))
    except Exception as e:
        cnx.rollback()
        print('Lỗi database',e)
        flash('Lỗi hệ thống','danger')
        return redirect(url_for('logs.add'))
    finally:
        cursor.close()
        cnx.close()


@logs_bp.route('/')
@login_required
def list_logs():
    user_id = session.get('user_id')
    exercise_id = request.args.get('exercise_id',type=int)
    status = request.args.get('status','').strip()
    item_id = request.args.get('item_id',type=int)
    source = request.args.get('source', '').strip()
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        sql = """
            SELECT  wl.log_id, wl.exercise_id, wl.performed_at,
                    wl.set_number, wl.actual_reps,
                    e.exer_name, e.muscle_group,
                    wp.plan_id, wp.plan_name, wp.status
            FROM workout_logs wl
            JOIN exercises e ON wl.exercise_id = e.exercise_id
            LEFT JOIN workout_plan_items wpi ON wl.item_id = wpi.item_id
            LEFT JOIN workout_plans wp ON wp.plan_id = wpi.plan_id
            WHERE wl.user_id = %s"""
        params = [user_id]
        if exercise_id:
            sql += ' AND wl.exercise_id = %s'
            params.append(exercise_id)
        if status:
            sql += ' AND wp.status = %s'
            params.append(status)
        if item_id:
            sql += ' AND wpi.item_id = %s'
            params.append(item_id)
        if source == 'plan':
            sql += ' AND wl.item_id IS NOT NULL'
        elif source == 'free':
            sql += ' AND wl.item_id IS NULL'
        sql += " ORDER BY wl.performed_at DESC, wl.log_id DESC"
        cursor.execute(sql,tuple(params))
        logs = cursor.fetchall()
        total_set = len(logs)
        total_rep = sum(log['actual_reps'] for log in logs)
        sql = "SELECT * FROM exercises"
        cursor.execute(sql)
        exercises = cursor.fetchall()
        return render_template('logs.html',exercises = exercises, logs = logs, total_set = total_set,total_rep = total_rep)
    except Exception as e:
        print('Lỗi database',e)
        flash('Lỗi hệ thống','danger')
        return redirect(url_for('main.index'))
    finally:
        cursor.close()
        cnx.close()


@logs_bp.route('/<int:log_id>/delete',methods = ['POST'])
@login_required
def delete_log(log_id):
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        sql = """
            SELECT * FROM workout_logs
            WHERE log_id = %s AND user_id = %s"""
        cursor.execute(sql,(log_id,session['user_id']))
        log = cursor.fetchone()
        if not log:
            abort(404)
        sql = """
            DELETE FROM workout_logs
            WHERE log_id = %s"""
        cursor.execute(sql,(log_id,))   
        cnx.commit()
        flash('Xóa nhật ký thành công','success')
        return redirect(url_for('logs.list_logs'))
    except HTTPException:
        raise  # 1. Cho abort(404) trả về trang 404 bình thường
    except Error as e:
        if cnx:
            cnx.rollback()
        print("Lỗi MySQL (kết nối / SQL):", e)
        flash("Lỗi cơ sở dữ liệu, vui lòng thử lại!", "danger")
        return redirect(url_for('logs.list_logs'))
    except Exception as e:
        if cnx:
            cnx.rollback()
        print("Lỗi hệ thống:", e)
        flash("Có lỗi hệ thống, vui lòng thử lại!", "danger")
        return redirect(url_for('logs.list_logs'))
    finally:
        if cursor:
            cursor.close()
        if cnx:
            cnx.close()


