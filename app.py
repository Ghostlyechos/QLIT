import os
from flask import Flask, jsonify, request, render_template, session, g, redirect, url_for
from werkzeug.utils import secure_filename
from werkzeug.security import check_password_hash, generate_password_hash
import pyodbc
from flask_socketio import SocketIO, emit, join_room
from dotenv import load_dotenv

# Nạp các biến môi trường từ file .env
load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'neu_it_helpdesk_secret_key')

# Khởi tạo SocketIO
socketio = SocketIO(app, cors_allowed_origins="*")

# Lấy chuỗi kết nối Database từ file .env
connection_string = os.getenv('DB_CONNECTION_STRING')

app.config['UPLOAD_FOLDER'] = 'static/uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Danh sách định dạng file ảnh an toàn
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


# Quản lý kết nối Database bằng đối tượng `g` của Flask
def get_db():
    if 'db' not in g:
        g.db = pyodbc.connect(connection_string)
    return g.db


@app.teardown_appcontext
def close_db(error):
    db = g.pop('db', None)
    if db is not None:
        db.close()


# ==============================================================================
# 1. CÁC ĐỊNH TUYẾN RENDER GIAO DIỆN HTML (MULTI-PAGE)
# ==============================================================================

@app.route('/')
def home():
    return render_template('index.html')


@app.route('/tra-cuu')
def tra_cuu_page():
    return render_template('tra_cuu.html')


@app.route('/login')
def login_page():
    if 'user_id' in session:
        return redirect(url_for('admin_page'))
    return render_template('login.html')


@app.route('/admin')
def admin_page():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    return render_template('admin.html', vai_tro=session.get('vai_tro'))


@app.route('/admin/thiet-bi')
def thiet_bi_page():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    return render_template('thiet_bi.html', vai_tro=session.get('vai_tro'))


@app.route('/admin/nhan-vien')
def nhan_vien_page():
    if 'user_id' not in session:
        return redirect(url_for('login_page'))
    if session.get('vai_tro') != 2:
        return "Bạn không có quyền truy cập trang này", 403
    return render_template('nhan_vien.html', vai_tro=session.get('vai_tro'))


# ==============================================================================
# 2. CÁC API XÁC THỰC (LOGIN / LOGOUT)
# ==============================================================================

@app.route('/api/login', methods=['POST'])
def dang_nhap():
    data = request.get_json()
    cursor = get_db().cursor()
    cursor.execute("SELECT MaNguoiDung, VaiTro, MatKhau, TenNguoiDung FROM NguoiDung WHERE TenDangNhap = ?",
                   (data.get('username'),))
    user = cursor.fetchone()

    if user and check_password_hash(user[2], data.get('password')):
        session['user_id'] = user[0]
        session['vai_tro'] = user[1]
        session['ten'] = user[3]
        return jsonify({"trang_thai": "Thành công", "vai_tro": user[1]})

    return jsonify({"trang_thai": "Lỗi", "chi_tiet_loi": "Sai tài khoản hoặc mật khẩu"}), 401


@app.route('/api/logout', methods=['POST'])
def dang_xuat():
    session.clear()
    return jsonify({"trang_thai": "Thành công"})


# ==============================================================================
# 3. CÁC API QUẢN LÝ PHIẾU BÁO LỖI VÀ CHAT
# ==============================================================================

@app.route('/api/phieu-yeu-cau', methods=['POST'])
def tao_phieu_yeu_cau():
    try:
        tieu_de = request.form.get('TieuDe')
        noi_dung = request.form.get('NoiDung')
        loai_thiet_bi = request.form.get('LoaiThietBi', 4)
        dia_diem = request.form.get('DiaDiem')
        so_dien_thoai = request.form.get('SoDienThoai', '')
        hinh_anh_path = None

        if 'HinhAnh' in request.files:
            file = request.files['HinhAnh']
            if file.filename != '' and allowed_file(file.filename):
                filename = secure_filename(file.filename)
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                file.save(filepath)
                hinh_anh_path = filepath
            elif file.filename != '' and not allowed_file(file.filename):
                return jsonify({"trang_thai": "Lỗi", "chi_tiet_loi": "Định dạng file ảnh không hợp lệ!"}), 400

        conn = get_db()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO PhieuYeuCau (TieuDe, NoiDung, LoaiThietBi, DiaDiem, SoDienThoai, HinhAnh) VALUES (?, ?, ?, ?, ?, ?)",
            (tieu_de, noi_dung, loai_thiet_bi, dia_diem, so_dien_thoai, hinh_anh_path))
        cursor.execute("SELECT @@IDENTITY")
        ma_phieu = int(cursor.fetchone()[0])
        conn.commit()

        return jsonify({"trang_thai": "Thành công", "ma_phieu": ma_phieu}), 201
    except Exception as e:
        return jsonify({"trang_thai": "Lỗi", "chi_tiet_loi": str(e)}), 400


@app.route('/api/phieu-yeu-cau', methods=['GET'])
def lay_danh_sach_phieu():
    try:
        cursor = get_db().cursor()
        cursor.execute(
            "SELECT MaPhieu, TieuDe, NoiDung, LoaiThietBi, DiaDiem, SoDienThoai, HinhAnh, TrangThai, NgayTao, NgayCapNhat FROM PhieuYeuCau ORDER BY NgayTao DESC")

        danh_sach = [{
            "MaPhieu": r[0], "TieuDe": r[1], "NoiDung": r[2], "DiaDiem": r[4],
            "SoDienThoai": r[5], "HinhAnh": r[6], "TrangThai": r[7],
            "NgayTao": r[8].strftime('%H:%M %d/%m/%Y') if r[8] else "Chưa xác định",
            "NgayCapNhat": r[9].strftime('%H:%M %d/%m/%Y') if r[9] else ""
        } for r in cursor.fetchall()]

        return jsonify({"trang_thai": "Thành công", "du_lieu": danh_sach})
    except Exception as e:
        return jsonify({"trang_thai": "Lỗi"}), 400


@app.route('/api/phieu-yeu-cau/<int:ma_phieu>', methods=['PUT'])
def cap_nhat_phieu(ma_phieu):
    if 'user_id' not in session: return jsonify({"trang_thai": "Lỗi"}), 401
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE PhieuYeuCau SET TrangThai = ?, NguoiXuLy_ID = ?, NgayCapNhat = GETDATE() WHERE MaPhieu = ?",
                   (request.json.get('TrangThai'), session['user_id'], ma_phieu))
    conn.commit()
    return jsonify({"trang_thai": "Thành công"})


@app.route('/api/chat/<int:ma_phieu>', methods=['GET'])
def tai_tin_nhan(ma_phieu):
    sdt_nhap = request.args.get('sdt', '')
    cursor = get_db().cursor()

    cursor.execute("SELECT SoDienThoai, TieuDe, TrangThai, NgayCapNhat FROM PhieuYeuCau WHERE MaPhieu = ?", (ma_phieu,))
    row = cursor.fetchone()

    if not row: return jsonify({"trang_thai": "Lỗi", "chi_tiet_loi": "Không tìm thấy mã phiếu này"}), 404

    sdt_db, tieu_de, trang_thai, ngay_cap_nhat = row

    if 'user_id' not in session:
        if sdt_db != sdt_nhap or sdt_nhap == '':
            return jsonify({"trang_thai": "Lỗi", "chi_tiet_loi": "Sai mã phiếu hoặc Số điện thoại"}), 401

    cursor.execute("SELECT NoiDung, NgayTao, NguoiTao_ID, HinhAnh FROM PhanHoi WHERE Phieu_ID = ? ORDER BY NgayTao ASC",
                   (ma_phieu,))
    tin_nhan = [{"NoiDung": r[0], "NgayTao": r[1].strftime('%H:%M %d/%m'), "LaAdmin": r[2] is not None, "HinhAnh": r[3]}
                for r in cursor.fetchall()]

    thong_tin_phieu = {"TieuDe": tieu_de, "TrangThai": trang_thai,
                       "NgayCapNhat": ngay_cap_nhat.strftime('%H:%M %d/%m/%Y') if ngay_cap_nhat else ""}

    return jsonify({"trang_thai": "Thành công", "du_lieu": tin_nhan, "thong_tin": thong_tin_phieu})


@app.route('/api/chat/<int:ma_phieu>', methods=['POST'])
def gui_tin_nhan(ma_phieu):
    noi_dung = request.form.get('NoiDung', '')
    sdt_nhap = request.form.get('sdt', '')

    conn = get_db()
    cursor = conn.cursor()

    if 'user_id' in session:
        nguoi_tao_id, la_admin = session['user_id'], True
    else:
        cursor.execute("SELECT SoDienThoai FROM PhieuYeuCau WHERE MaPhieu = ?", (ma_phieu,))
        row = cursor.fetchone()
        if not row or row[0] != sdt_nhap or sdt_nhap == '':
            return jsonify({"trang_thai": "Lỗi"}), 401
        nguoi_tao_id, la_admin = None, False

    hinh_anh_path = None
    if 'HinhAnhChat' in request.files:
        file = request.files['HinhAnhChat']
        if file.filename != '' and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            hinh_anh_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(hinh_anh_path)

    cursor.execute("INSERT INTO PhanHoi (NoiDung, Phieu_ID, NguoiTao_ID, HinhAnh) VALUES (?, ?, ?, ?)",
                   (noi_dung, ma_phieu, nguoi_tao_id, hinh_anh_path))

    cursor.execute("SELECT NgayTao FROM PhanHoi WHERE MaPhanHoi = @@IDENTITY")
    ngay_tao = cursor.fetchone()[0].strftime('%H:%M %d/%m')
    conn.commit()

    socketio.emit('tin_nhan_moi', {
        'NoiDung': noi_dung, 'HinhAnh': hinh_anh_path, 'NgayTao': ngay_tao, 'LaAdmin': la_admin
    }, to=str(ma_phieu))

    return jsonify({"trang_thai": "Thành công"})


# ==============================================================================
# 4. CÁC API QUẢN LÝ NHÂN SỰ VÀ THIẾT BỊ
# ==============================================================================

@app.route('/api/admin/nhan-vien', methods=['GET'])
def lay_nhan_vien():
    if session.get('vai_tro') != 2: return jsonify({"trang_thai": "Lỗi", "chi_tiet_loi": "Không có quyền"}), 403
    cursor = get_db().cursor()
    cursor.execute(
        "SELECT MaNguoiDung, MaNhanVien, TenNguoiDung, SoDienThoai, TenDangNhap FROM NguoiDung WHERE VaiTro = 1")
    du_lieu = [{"MaNguoiDung": r[0], "MaNhanVien": r[1] or '', "TenNguoiDung": r[2], "SoDienThoai": r[3] or '',
                "TenDangNhap": r[4]} for r in cursor.fetchall()]
    return jsonify({"trang_thai": "Thành công", "du_lieu": du_lieu})


@app.route('/api/admin/nhan-vien', methods=['POST'])
def them_nhan_vien():
    if session.get('vai_tro') != 2: return jsonify({"trang_thai": "Lỗi"}), 403
    data = request.json
    mk_hash = generate_password_hash(data['MatKhau'])
    conn = get_db()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "INSERT INTO NguoiDung (MaNhanVien, TenNguoiDung, SoDienThoai, TenDangNhap, MatKhau, VaiTro) VALUES (?, ?, ?, ?, ?, 1)",
            (data.get('MaNhanVien'), data.get('TenNguoiDung'), data.get('SoDienThoai'), data.get('TenDangNhap'),
             mk_hash))
        conn.commit()
        return jsonify({"trang_thai": "Thành công"})
    except Exception as e:
        return jsonify({"trang_thai": "Lỗi", "chi_tiet_loi": "Tên đăng nhập hoặc Mã NV đã tồn tại!"}), 400


@app.route('/api/admin/nhan-vien/<int:id>/lich-su', methods=['GET'])
def lich_su_nhan_vien(id):
    if session.get('vai_tro') != 2: return jsonify({"trang_thai": "Lỗi"}), 403
    cursor = get_db().cursor()
    cursor.execute(
        "SELECT MaPhieu, TieuDe, DiaDiem, NgayCapNhat FROM PhieuYeuCau WHERE NguoiXuLy_ID = ? AND TrangThai = 2 ORDER BY NgayCapNhat DESC",
        (id,))
    du_lieu = [{"MaPhieu": r[0], "TieuDe": r[1], "DiaDiem": r[2], "NgayCapNhat": r[3].strftime('%H:%M %d/%m/%Y')} for r
               in cursor.fetchall()]
    return jsonify({"trang_thai": "Thành công", "du_lieu": du_lieu})


@app.route('/api/admin/thong-bao', methods=['POST'])
def gui_thong_bao():
    if session.get('vai_tro') != 2: return jsonify({"trang_thai": "Lỗi"}), 403
    noi_dung = request.json.get('NoiDung')
    socketio.emit('thong_bao_he_thong', {'message': noi_dung, 'nguoi_gui': session.get('ten')})
    return jsonify({"trang_thai": "Thành công"})


@app.route('/api/thiet-bi-hong', methods=['GET'])
def lay_thiet_bi():
    if 'user_id' not in session: return jsonify({"trang_thai": "Lỗi"}), 401
    cursor = get_db().cursor()
    cursor.execute("""
        SELECT T.MaTBHong, T.TenThietBi, T.MaThietBi, T.DiaDiem, T.TrangThai, T.NgayBao, N.TenNguoiDung 
        FROM ThietBiHong T JOIN NguoiDung N ON T.NguoiBao_ID = N.MaNguoiDung 
        ORDER BY T.TrangThai ASC, T.NgayBao DESC
    """)
    du_lieu = [{"MaTBHong": r[0], "TenThietBi": r[1], "MaThietBi": r[2], "DiaDiem": r[3], "TrangThai": r[4],
                "NgayBao": r[5].strftime('%H:%M %d/%m/%Y'), "NguoiBao": r[6]} for r in cursor.fetchall()]
    return jsonify({"trang_thai": "Thành công", "du_lieu": du_lieu})


@app.route('/api/thiet-bi-hong', methods=['POST'])
def bao_thiet_bi():
    if 'user_id' not in session: return jsonify({"trang_thai": "Lỗi"}), 401
    data = request.json
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("INSERT INTO ThietBiHong (TenThietBi, MaThietBi, DiaDiem, NguoiBao_ID) VALUES (?, ?, ?, ?)",
                   (data['TenThietBi'], data['MaThietBi'], data['DiaDiem'], session['user_id']))
    conn.commit()
    return jsonify({"trang_thai": "Thành công"})


@app.route('/api/thiet-bi-hong/<int:id>', methods=['PUT'])
def cap_nhat_thiet_bi(id):
    if 'user_id' not in session: return jsonify({"trang_thai": "Lỗi"}), 401
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE ThietBiHong SET TrangThai = 1, NguoiThay_ID = ?, NgayThay = GETDATE() WHERE MaTBHong = ?",
                   (session['user_id'], id))
    conn.commit()
    return jsonify({"trang_thai": "Thành công"})


# Lắng nghe sự kiện người dùng kết nối vào phiên chat
@socketio.on('join')
def on_join(data):
    join_room(str(data['room']))


if __name__ == '__main__':
    socketio.run(app, debug=True, allow_unsafe_werkzeug=True)