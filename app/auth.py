from flask import Blueprint,render_template, request, flash, redirect, session, url_for
from werkzeug.security import generate_password_hash,check_password_hash
from .db import get_db_connection
from functools import wraps

auth_bp = Blueprint('auth',__name__)

# Route register đăng ký    
@auth_bp.route('/register', methods = ["GET", "POST"])
def register():
    if request.method == "GET":
        return render_template('register.html')
    else:
        # 1.Lấy thông tin người dùng
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        first_name = request.form.get('first_name', '').strip()
        last_name = request.form.get('last_name', '').strip()

        # 2. Kiểm tra thông tin
        if not username or not password or not first_name or not last_name:
                flash("Vui lòng nhập đầy đủ thông tin","danger")
                return redirect(url_for('auth.register'))
        
        if len(username) < 3:
            flash("Tên đăng nhập phải có ít nhất 3 ký tự", "danger")
            return redirect(url_for('auth.register'))
        if len(password) < 6:
            flash("Mật khẩu phải có ít nhất 6 ký tự", "danger")
            return redirect(url_for('auth.register'))
        
        if password != confirm_password:
                flash("Mật khẩu xác nhận không chính xác","danger")
                return redirect(url_for('auth.register'))

        # 3. Mã hóa mật khẩu
        password_hash = generate_password_hash(password)

        # 4 Kết nối database xem username đã tồn tại chưa, nếu chưa thì thêm
        cnx = get_db_connection()
        cursor = cnx.cursor(dictionary=True)

        try:
            cursor.execute("SELECT user_id FROM users Where username = %s",(username,))
            if cursor.fetchone():
                 flash("Tên đăng nhập đã tồn tại","danger")
                 return redirect(url_for('auth.register'))

            sql = """ 
                INSERT INTO users(username,password_hash,first_name,last_name)
                VALUES(%s,%s,%s,%s)
            """
            cursor.execute(sql,(username,password_hash,first_name,last_name))
            cnx.commit()
            flash("Đăng ký thành công","success")
            return redirect(url_for('auth.login'))
        except Exception as e:
            cnx.rollback()  # hoàn tác nếu INSERT lỗi giữa chừng
            print("Lỗi DB:", e)  # in ra terminal để bạn vẫn xem được lỗi
            flash("Có lỗi hệ thống, vui lòng thử lại!", "danger")
            return redirect(url_for('auth.register'))
        finally:
            cursor.close()
            cnx.close()
    
# Route login đăng nhập
@auth_bp.route('/login',methods = ["GET","POST"])
def login():
    if request.method == 'GET':
        return render_template('login.html')
    else:
        # 1. Lấy thông tin đăng nhập
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        if not username or not password:
            flash("Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu", "danger")
            return redirect(url_for('auth.login'))
        # 2.Kiểm tra thông tin, kết nối database
        cnx = get_db_connection()
        cursor = cnx.cursor(dictionary=True)
        try:
            cursor.execute("SELECT * FROM users WHERE username = %s",(username,))
            user = cursor.fetchone()
            if not user:
                flash("Tên đăng nhập hoặc mật khẩu chưa chính xác","danger")
                return redirect(url_for('auth.login'))
            isval = check_password_hash(user['password_hash'],password)
            if not isval:
                flash("Tên đăng nhập hoặc mật khẩu chưa chính xác","danger")
                return redirect(url_for('auth.login'))
            session.clear()
            session['user_id'] = user['user_id']
            session['username'] = user['username']
            session['role'] = user['role']
            flash("Đăng nhập thành công","success")
            return redirect(url_for('main.index'))
        except Exception as e:
            print("Lỗi DB:", e)  # in ra terminal để bạn vẫn xem được lỗi
            flash("Có lỗi hệ thống, vui lòng thử lại!", "danger")
            return redirect(url_for('auth.login'))
        finally:
            cursor.close()
            cnx.close()

# route đăng xuất
@auth_bp.route('/logout')
def logout():
     session.clear()
     flash('Đăng xuất thành công','success')    
     return redirect(url_for('main.index'))

# Hàm để tránh truy cập vào mục cần đăng nhập
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Vui lòng đăng nhập để thực hiện!", "warning")
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash("Vui lòng đăng nhập để thực hiện!", "warning")
            return redirect(url_for('auth.login'))
        if session.get('role') != 'admin':
            flash('Bạn không có quyền truy cập trang này','danger')
            return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function