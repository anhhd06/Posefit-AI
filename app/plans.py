from mysql.connector import Error, IntegrityError
from datetime import date
from werkzeug.exceptions import HTTPException
from flask import Blueprint, flash, redirect, render_template, request, session, url_for,abort
from app.auth import login_required
from app.db import get_db_connection

plans_bp = Blueprint('plans',__name__,url_prefix = '/plans')

@plans_bp.route('/')
@login_required
def list_plans():
    # lấy trạng thái bài tập
    status = request.args.get('status','').strip()
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        params = [session['user_id']]
        if not status:
            sql = """
                SELECT * FROM workout_plans
                WHERE user_id = %s
                ORDER BY plan_date DESC,plan_id DESC"""
               
        else:
            sql = """
                SELECT * FROM workout_plans
                WHERE user_id = %s and status = %s
                ORDER BY plan_date DESC,plan_id DESC"""
            params.append(status)
        cursor.execute(sql,tuple(params))
        plans = cursor.fetchall()
        return render_template('plans.html',plans = plans)
    
    except Exception as e:
        print('Lỗi database: ',e)
        flash('Lỗi hệ thống , vui lòng thử lại','danger')
        return redirect(url_for('main.index'))
    finally:
        cursor.close()
        cnx.close()

# Tạo lịch tập mới
@plans_bp.route('/create', methods = ['GET','POST'])
@login_required
def create():
    if request.method == "GET":
        return render_template('plan_create.html',today = date.today().isoformat())
    else:
        plan_name = request.form.get('plan_name','').strip()
        plan_date = request.form.get('plan_date','').strip()
        if not plan_name or not plan_date:
            flash('Vui lòng điền đủ thông tin','danger')
            return redirect(url_for('plans.create'))
        cnx = get_db_connection()
        cursor = cnx.cursor(dictionary=True)
        try:
            sql = """
                INSERT INTO workout_plans(plan_name,plan_date,user_id)
                VALUES (%s,%s,%s)"""
            cursor.execute(sql,(plan_name,plan_date,session['user_id']))
            cnx.commit()
            flash('Thêm buổi tập thành công','success')
            new_plan_id = cursor.lastrowid
            return redirect(url_for('plans.plan_detail',plan_id = new_plan_id))
        except Exception as e:
            cnx.rollback()
            print('Lỗi database',e)
            flash('Lỗi hệ thống','danger')
            return redirect(url_for('plans.create'))
        finally:
            cursor.close()
            cnx.close()
        flash('Thêm buổi tập thành công','success')
        return redirect(url_for('plans.list_plans'))

# Xem chi tiết lịch tập
@plans_bp.route('/<int:plan_id>')
@login_required
def plan_detail(plan_id):
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        # 1. Truy vấn plan
        sql = """
            SELECT * FROM workout_plans
            WHERE plan_id = %s AND user_id = %s"""
        cursor.execute(sql,(plan_id,session['user_id']))
        plan = cursor.fetchone()
        if not plan:
            abort(404)
        # 2. Truy vấn các item
        sql = """
            SELECT wpi.*, e.exer_name, e.muscle_group
            FROM workout_plan_items wpi
            JOIN exercises e ON wpi.exercise_id = e.exercise_id
            WHERE wpi.plan_id = %s"""
        cursor.execute(sql,(plan_id,))
        items = cursor.fetchall()

        # 3. Truy vấn tất cả bài tập
        sql = """
            SELECT exercise_id,exer_name, muscle_group
            FROM exercises
            ORDER BY exer_name"""
        cursor.execute(sql,())
        exercises = cursor.fetchall()
        return render_template('plan_detail.html',plan = plan, items = items, all_exercises = exercises)
    except HTTPException:
        raise
    except Exception as e:
        print('Lỗi database',e)
        flash('Lỗi hệ thống','danger')
        return redirect(url_for('plans.list_plans'))
    finally:
        cursor.close()
        cnx.close()

# Thêm bài tập cho lịch
@plans_bp.route('/<int:plan_id>/items/add',methods = ['POST'])
@login_required
def add_item(plan_id):
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        sql = "SELECT * FROM workout_plans WHERE plan_id = %s and user_id = %s"
        cursor.execute(sql,(plan_id,session['user_id']))
        plan = cursor.fetchone()
        if not plan:
            abort(404)
        exercise_id_raw = request.form.get('exercise_id', '').strip()
        target_set_raw = request.form.get('target_set', '').strip()
        rep_per_set_raw = request.form.get('rep_per_set', '').strip()
        if not exercise_id_raw or not target_set_raw or not rep_per_set_raw:
            flash('Vui vòng nhập đủ thông tin','warning')
            return redirect(url_for('plans.plan_detail',plan_id = plan_id))

        # Kiểm tra số nguyên
        try:
            exercise_id = int(exercise_id_raw)
            target_set = int(target_set_raw)
            rep_per_set = int(rep_per_set_raw)
        except ValueError:
            flash('Số hiệp và số lần phải là số nguyên hợp lệ', 'warning')
            return redirect(url_for('plans.plan_detail', plan_id=plan_id))
        # Kiểm tra lớn hơn 0
        if target_set <= 0 or rep_per_set <= 0:
            flash('Số hiệp và số lần phải lớn hơn 0','warning')
            return redirect(url_for('plans.plan_detail', plan_id=plan_id))

        # Thêm item vào database
        sql = """
            INSERT INTO workout_plan_items(plan_id,exercise_id,target_set,rep_per_set)
            VALUES (%s,%s,%s,%s)"""
        cursor.execute(sql,(plan_id,exercise_id,target_set,rep_per_set))
        cnx.commit()
        flash("Đã thêm bài tập vào kế hoạch","success")
        return redirect(url_for('plans.plan_detail',plan_id = plan_id))
    except HTTPException:
        raise
    except Exception as e:
        cnx.rollback()
        print('Lỗi database',e)
        flash('Lỗi hệ thống','danger')
        return redirect(url_for('plans.plan_detail', plan_id=plan_id))
    finally:
        cursor.close()
        cnx.close()

@plans_bp.route('/<int:plan_id>/items/<int:item_id>/delete',methods = ['POST'])
@login_required
def item_delete(item_id,plan_id):
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        sql = """
            SELECT * 
            FROM workout_plans
            WHERE plan_id = %s AND user_id = %s"""
        cursor.execute(sql,(plan_id,session['user_id']))
        plan = cursor.fetchone()
        if not plan:
            abort(404)
        sql = """
            DELETE FROM workout_plan_items WHERE item_id = %s AND plan_id = %s"""
        cursor.execute(sql,(item_id,plan_id))
        cnx.commit()
        flash('Đã xóa bài tập','success')
    except HTTPException:
        raise  # 1. Cho abort(404) trả về trang 404 bình thường
    except IntegrityError as e:
        if cnx:
            cnx.rollback()
        print("Lỗi ràng buộc dữ liệu:", e)
        flash("Không thể xóa vì dữ liệu đang được liên kết ở nơi khác!", "warning")
    except Error as e:
        if cnx:
            cnx.rollback()
        print("Lỗi MySQL (kết nối / SQL):", e)
        flash("Lỗi cơ sở dữ liệu, vui lòng thử lại!", "danger")
    except Exception as e:
        if cnx:
            cnx.rollback()
        print("Lỗi hệ thống:", e)
        flash("Có lỗi hệ thống, vui lòng thử lại!", "danger")
    finally:
        if cursor:
            cursor.close()
        if cnx:
            cnx.close()
    return redirect(url_for('plans.plan_detail', plan_id=plan_id))

@plans_bp.route('/<int:plan_id>/items/<int:item_id>/edit', methods=['POST'])
@login_required
def item_edit(plan_id, item_id):
    cnx = None
    cursor = None
    try:
        cnx = get_db_connection()
        cursor = cnx.cursor(dictionary=True)

        # 1. Kiểm tra plan thuộc user hiện tại
        sql = "SELECT plan_id FROM workout_plans WHERE plan_id = %s AND user_id = %s"
        cursor.execute(sql, (plan_id, session['user_id']))
        if not cursor.fetchone():
            abort(404)

        # 2. Lấy và kiểm tra số hiệp, số lần/hiệp
        target_set_raw = request.form.get('target_set', '').strip()
        rep_per_set_raw = request.form.get('rep_per_set', '').strip()
        try:
            target_set = int(target_set_raw)
            rep_per_set = int(rep_per_set_raw)
        except ValueError:
            flash('Số hiệp và số lần phải là số nguyên hợp lệ', 'warning')
            return redirect(url_for('plans.plan_detail', plan_id=plan_id))

        if target_set <= 0 or rep_per_set <= 0:
            flash('Số hiệp và số lần phải lớn hơn 0', 'warning')
            return redirect(url_for('plans.plan_detail', plan_id=plan_id))

        # 3. Cập nhật đúng item thuộc plan này
        sql = """
            UPDATE workout_plan_items
            SET target_set = %s, rep_per_set = %s
            WHERE item_id = %s AND plan_id = %s
        """
        cursor.execute(sql, (target_set, rep_per_set, item_id, plan_id))
        cnx.commit()
        flash('Đã cập nhật bài tập', 'success')

    except HTTPException:
        raise
    except Error as e:
        if cnx:
            cnx.rollback()
        print("Lỗi MySQL:", e)
        flash("Lỗi cơ sở dữ liệu, vui lòng thử lại!", "danger")
    except Exception as e:
        if cnx:
            cnx.rollback()
        print("Lỗi hệ thống:", e)
        flash("Có lỗi hệ thống, vui lòng thử lại!", "danger")
    finally:
        if cursor:
            cursor.close()
        if cnx:
            cnx.close()

    return redirect(url_for('plans.plan_detail', plan_id=plan_id))


@plans_bp.route('/<int:plan_id>/toggle-status', methods=['POST'])
@login_required
def toggle_status(plan_id):
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        sql = "SELECT * FROM workout_plans WHERE plan_id = %s AND user_id = %s"
        cursor.execute(sql,(plan_id,session['user_id']))
        plan = cursor.fetchone()
        if not plan:
            abort(404)
        status = plan['status']
        if status == 'planned':
            status = 'completed'
        else:
            status = 'planned'
        sql = """
            UPDATE workout_plans
            SET status = %s
            WHERE plan_id = %s AND user_id = %s"""
        cursor.execute(sql,(status,plan_id,session['user_id']))
        cnx.commit()
        flash('Đổi trạng thái thành công','success')
        return redirect(url_for('plans.plan_detail', plan_id=plan_id))
    except HTTPException:
        raise
    except Exception as e:
        cnx.rollback()
        print('Lỗi database',e)
        flash('Lỗi hệ thống','danger')
        return redirect(url_for('plans.plan_detail',plan_id = plan_id))
    finally:
        cursor.close()
        cnx.close()

@plans_bp.route('/<int:plan_id>/edit',methods = ['GET','POST'])
@login_required
def edit_plan(plan_id):
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        sql = "SELECT * FROM workout_plans WHERE plan_id = %s AND user_id = %s"
        cursor.execute(sql,(plan_id,session['user_id']))
        plan = cursor.fetchone()
        if not plan:
            abort(404)
        if request.method == 'GET':
                return render_template('plan_edit.html',plan = plan)
        else:
            plan_name = request.form.get('plan_name','').strip()
            plan_date = request.form.get('plan_date','').strip()
            sql = """
                UPDATE workout_plans
                SET plan_name = %s, plan_date = %s
                WHERE plan_id = %s"""
            cursor.execute(sql,(plan_name,plan_date,plan_id))
            cnx.commit()
            flash('Đổi trạng thái thành công','success')
            return redirect(url_for('plans.plan_detail', plan_id=plan_id))
    except HTTPException:
        raise
    except Exception as e:
        cnx.rollback()
        print('Lỗi database',e)
        flash('Lỗi hệ thống','danger')
        return redirect(url_for('plans.plan_detail',plan_id = plan_id))
    finally:
        cursor.close()
        cnx.close()

@plans_bp.route('/<int:plan_id>/delete',methods = ['POST'])
@login_required
def delete_plan(plan_id):
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        sql = "SELECT * FROM workout_plans WHERE plan_id = %s AND user_id = %s"
        cursor.execute(sql,(plan_id,session['user_id']))
        plan = cursor.fetchone()
        if not plan:
            abort(404)
        sql = "DELETE FROM workout_plans WHERE plan_id = %s AND user_id = %s"
        cursor.execute(sql,(plan_id,session['user_id']))
        cnx.commit()
        flash('Đã xóa kế hoạch!', 'success')
    except HTTPException:
            raise  # 1. Cho abort(404) trả về trang 404 bình thường
    except IntegrityError as e:
        if cnx:
            cnx.rollback()
        print("Lỗi ràng buộc dữ liệu:", e)
        flash("Không thể xóa vì dữ liệu đang được liên kết ở nơi khác!", "warning")
    except Error as e:
        if cnx:
            cnx.rollback()
        print("Lỗi MySQL (kết nối / SQL):", e)
        flash("Lỗi cơ sở dữ liệu, vui lòng thử lại!", "danger")
    except Exception as e:
        if cnx:
            cnx.rollback()
        print("Lỗi hệ thống:", e)
        flash("Có lỗi hệ thống, vui lòng thử lại!", "danger")
    finally:
        if cursor:
            cursor.close()
        if cnx:
            cnx.close()
    return redirect(url_for('plans.list_plans'))