import re

from flask import Blueprint, flash, redirect, render_template, session, url_for
import mysql
import mysql.connector
from app.auth import admin_required
from app.db import get_db_connection

admin_bp = Blueprint('admin',__name__,url_prefix='/admin')

@admin_bp.route('/')
@admin_required
def dashboard():
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        # 1. Lấy số lượng người dùng
        sql = """SELECT COUNT(*) as num_user FROM users WHERE role = 'user'"""
        cursor.execute(sql)
        num_user = cursor.fetchone()['num_user']

        # 2. Lấy tổng số bài tập
        sql = """SELECT COUNT(*) as num_exercise FROM exercises"""
        cursor.execute(sql)
        num_exercise = cursor.fetchone()['num_exercise']

        # 3. Lấy tất cả lịch tập
        sql = """SELECT COUNT(*) as num_plan FROM workout_plans"""
        cursor.execute(sql)
        num_plan = cursor.fetchone()['num_plan']

        # 4. Lấy tổng số lượt tập
        sql = """SELECT COUNT(*) as num_log FROM workout_logs"""
        cursor.execute(sql)
        num_log = cursor.fetchone()['num_log']

        # 5. Lấy danh sách người dùng
        sql = "SELECT user_id, username, first_name, last_name, role FROM users ORDER BY user_id ASC"
        cursor.execute(sql)
        users = cursor.fetchall()
        return render_template('admin_dashboard.html', 
                               num_user = num_user,
                               num_exercise = num_exercise, 
                               num_plan = num_plan,
                               num_log = num_log,
                               users = users )
    finally:
        cursor.close()
        cnx.close()


# Xóa người dùng
@admin_bp.route('/user/<int:user_id>/delete', methods = ['POST'])
@admin_required
def delete(user_id):
    if user_id == session['user_id']:
        flash('Không thể thực hiện','danger')
        return redirect(url_for('admin.dashboard'))
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        sql = "DELETE FROM users WHERE user_id = %s"
        cursor.execute(sql,(user_id,))
        cnx.commit()
        flash('Xóa người dùng thành công','success')
        return redirect(url_for('admin.dashboard'))
    except Exception as e:
        cnx.rollback()
        print('Lỗi database',e)
        flash('Lỗi hệ thống','danger')
        return redirect(url_for('admin.dashboard'))
    finally:
        cursor.close()
        cnx.close()


@admin_bp.route('/users/<int:user_id>/toggle_role', methods=['POST'])
@admin_required
def toggle_role(user_id):
    if user_id == session['user_id']:
        flash('Không thể thực hiện','danger')
        return redirect(url_for('admin.dashboard'))
    cnx = get_db_connection()
    cursor = cnx.cursor(dictionary=True)
    try:
        # 1. Lấy quyền hạn
        sql = "SELECT role FROM users WHERE user_id = %s"
        cursor.execute(sql,(user_id,))
        row = cursor.fetchone()
        if not row:
            flash('Người dùng ngày chưa được phần quyền','danger')
            return redirect(url_for('admin.dashboard'))
        role = row.get('role')

        # 2. Đổi quyền hạn
        sql = "UPDATE users SET role = %s WHERE user_id = %s"
        if role == 'user':
            cursor.execute(sql,('admin',user_id))
        else:
            cursor.execute(sql,('user',user_id))

        cnx.commit()
        flash('Đổi quyền thành công','success')
        return redirect(url_for('admin.dashboard'))
    except Exception as e:
        cnx.rollback()
        print('Lỗi database',e)
        flash('Lỗi hệ thống','danger')
        return redirect(url_for('admin.dashboard'))
    finally:
        cursor.close()
        cnx.close()

