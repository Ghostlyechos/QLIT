import os
from flask import Flask, jsonify, request, render_template, session
from werkzeug.utils import secure_filename
import pyodbc
from flask_socketio import SocketIO, emit, join_room

app = Flask(__name__)
app.secret_key = 'neu_it_helpdesk_secret_key'

# Khởi tạo SocketIO
socketio = SocketIO(app, cors_allowed_origins="*")

connection_string = (
    r"Driver={ODBC Driver 17 for SQL Server};"
    r"Server=DESKTOP-QDT69GJ\SQLEXPRESS;"
    r"Database=QLIT;"
    r"Trusted_Connection=yes;"
)

app.config['UPLOAD_FOLDER'] = 'static/uploads'
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


def get_db_connection():
    return pyodbc.connect(connection_string)


@app.route('/api/login', methods=['POST'])
def dang_nhap():
    data = request.get_json()
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT MaNguoiDung, VaiTro FROM NguoiDung WHERE TenDangNhap = ? AND MatKhau = ?",
                   (data.get('username'), data.get('password')))
    user = cursor.fetchone()
    conn.close()
    if user:
        session['user_id'] = user[0]
        return jsonify({"trang_thai": "Thành công"})
    return jsonify({"trang_thai": "Lỗi"}), 401


@app.route('/api/phieu-yeu-cau', methods=['POST'])
def tao_phieu_yeu_cau():
    try:
        tieu_de = request.form.get('TieuDe')
        noi_dung = request.form.get('NoiDung')
        loai_thiet_bi = request.form.get('LoaiThietBi', 4)
        dia_diem = request.form.get('DiaDiem')
        so_dien_thoai = request.form.get('SoDienThoai', '')
        hinh_anh_path = None

        if 'HinhAnh' in request.files and request.files['HinhAnh'].filename != '':
            file = request.files['HinhAnh']
            filename = secure_filename(file.filename)
            filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(filepath)
            hinh_anh_path = filepath

        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO PhieuYeuCau (TieuDe, NoiDung, LoaiThietBi, DiaDiem, SoDienThoai, HinhAnh) VALUES (?, ?, ?, ?, ?, ?)",
            (tieu_de, noi_dung, loai_thiet_bi, dia_diem, so_dien_thoai, hinh_anh_path))
        cursor.execute("SELECT @@IDENTITY")
        ma_phieu = int(cursor.fetchone()[0])
        conn.commit()
        conn.close()
        return jsonify({"trang_thai": "Thành công", "ma_phieu": ma_phieu}), 201
    except Exception as e:
        return jsonify({"trang_thai": "Lỗi", "chi_tiet_loi": str(e)}), 400


@app.route('/api/phieu-yeu-cau', methods=['GET'])
def lay_danh_sach_phieu():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        # Bổ sung NgayCapNhat vào SELECT
        cursor.execute(
            "SELECT MaPhieu, TieuDe, NoiDung, LoaiThietBi, DiaDiem, SoDienThoai, HinhAnh, TrangThai, NgayTao, NgayCapNhat FROM PhieuYeuCau ORDER BY NgayTao DESC")

        danh_sach = [{
            "MaPhieu": r[0],
            "TieuDe": r[1],
            "NoiDung": r[2],
            "DiaDiem": r[4],
            "SoDienThoai": r[5],
            "HinhAnh": r[6],
            "TrangThai": r[7],
            "NgayTao": r[8].strftime('%H:%M %d/%m/%Y') if r[8] else "Chưa xác định",
            "NgayCapNhat": r[9].strftime('%H:%M %d/%m/%Y') if r[9] else ""  # Thêm trường này
        } for r in cursor.fetchall()]

        conn.close()
        return jsonify({"trang_thai": "Thành công", "du_lieu": danh_sach})
    except Exception as e:
        return jsonify({"trang_thai": "Lỗi"}), 400


@app.route('/api/phieu-yeu-cau/<int:ma_phieu>', methods=['PUT'])
def cap_nhat_phieu(ma_phieu):
    if 'user_id' not in session: return jsonify({"trang_thai": "Lỗi"}), 401
    conn = get_db_connection()
    cursor = conn.cursor()
    # Đã bổ sung lệnh cập nhật lại thời gian hiện tại vào cơ sở dữ liệu
    cursor.execute("UPDATE PhieuYeuCau SET TrangThai = ?, NguoiXuLy_ID = ?, NgayCapNhat = GETDATE() WHERE MaPhieu = ?",
                   (request.json.get('TrangThai'), session['user_id'], ma_phieu))
    conn.commit()
    conn.close()
    return jsonify({"trang_thai": "Thành công"})


# Sửa API lấy tin nhắn để kéo thêm trường Hình ảnh
@app.route('/api/chat/<int:ma_phieu>', methods=['GET'])
def tai_tin_nhan(ma_phieu):
    sdt_nhap = request.args.get('sdt', '')
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Truy xuất thông tin cơ bản của phiếu để hiển thị tình trạng
    cursor.execute("SELECT SoDienThoai, TieuDe, TrangThai, NgayCapNhat FROM PhieuYeuCau WHERE MaPhieu = ?", (ma_phieu,))
    row = cursor.fetchone()

    if not row:
        conn.close()
        return jsonify({"trang_thai": "Lỗi", "chi_tiet_loi": "Không tìm thấy mã phiếu này"}), 404

    sdt_db, tieu_de, trang_thai, ngay_cap_nhat = row

    # 2. Kiểm tra quyền (Xác thực SĐT)
    if 'user_id' not in session:
        if sdt_db != sdt_nhap or sdt_nhap == '':
            conn.close()
            return jsonify({"trang_thai": "Lỗi", "chi_tiet_loi": "Sai mã phiếu hoặc Số điện thoại"}), 401

    # 3. Lấy lịch sử chat
    cursor.execute("SELECT NoiDung, NgayTao, NguoiTao_ID, HinhAnh FROM PhanHoi WHERE Phieu_ID = ? ORDER BY NgayTao ASC",
                   (ma_phieu,))
    tin_nhan = [{"NoiDung": r[0], "NgayTao": r[1].strftime('%H:%M %d/%m'), "LaAdmin": r[2] is not None, "HinhAnh": r[3]}
                for r in cursor.fetchall()]
    conn.close()

    # Đóng gói thêm thông tin phiếu để trả về
    thong_tin_phieu = {
        "TieuDe": tieu_de,
        "TrangThai": trang_thai,
        "NgayCapNhat": ngay_cap_nhat.strftime('%H:%M %d/%m/%Y') if ngay_cap_nhat else ""
    }

    return jsonify({"trang_thai": "Thành công", "du_lieu": tin_nhan, "thong_tin": thong_tin_phieu})


# -- THÊM TUYẾN ĐƯỜNG CHO TRANG TRA CỨU --
@app.route('/tra-cuu')
def tra_cuu_page():
    return render_template('tra_cuu.html')


# Sửa API gửi tin nhắn: Nhận Form Data (có ảnh) thay vì JSON, sau đó phát Socket
@app.route('/api/chat/<int:ma_phieu>', methods=['POST'])
def gui_tin_nhan(ma_phieu):
    noi_dung = request.form.get('NoiDung', '')
    sdt_nhap = request.form.get('sdt', '')
    nguoi_tao_id = None

    conn = get_db_connection()
    cursor = conn.cursor()

    if 'user_id' in session:
        nguoi_tao_id = session['user_id']
        la_admin = True
    else:
        cursor.execute("SELECT SoDienThoai FROM PhieuYeuCau WHERE MaPhieu = ?", (ma_phieu,))
        row = cursor.fetchone()
        if not row or row[0] != sdt_nhap or sdt_nhap == '':
            conn.close()
            return jsonify({"trang_thai": "Lỗi"}), 401
        la_admin = False

    hinh_anh_path = None
    if 'HinhAnhChat' in request.files and request.files['HinhAnhChat'].filename != '':
        file = request.files['HinhAnhChat']
        filename = secure_filename(file.filename)
        filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
        file.save(filepath)
        hinh_anh_path = filepath

    # Lưu vào Database
    cursor.execute("INSERT INTO PhanHoi (NoiDung, Phieu_ID, NguoiTao_ID, HinhAnh) VALUES (?, ?, ?, ?)",
                   (noi_dung, ma_phieu, nguoi_tao_id, hinh_anh_path))

    # Lấy lại mốc thời gian vừa lưu để phát tín hiệu
    cursor.execute("SELECT NgayTao FROM PhanHoi WHERE MaPhanHoi = @@IDENTITY")
    ngay_tao = cursor.fetchone()[0].strftime('%H:%M %d/%m')
    conn.commit()
    conn.close()

    # Phát tin nhắn qua WebSocket tới Kênh (Room) có tên là mã phiếu
    socketio.emit('tin_nhan_moi', {
        'NoiDung': noi_dung,
        'HinhAnh': hinh_anh_path,
        'NgayTao': ngay_tao,
        'LaAdmin': la_admin
    }, to=str(ma_phieu))

    return jsonify({"trang_thai": "Thành công"})


# Lắng nghe sự kiện người dùng kết nối vào phiên chat
@socketio.on('join')
def on_join(data):
    room = str(data['room'])
    join_room(room)


@app.route('/')
def home(): return render_template('index.html')


@app.route('/admin')
def admin_page(): return render_template('admin.html')


if __name__ == '__main__':
    # Thêm allow_unsafe_werkzeug=True để cho phép chạy SocketIO trên môi trường thử nghiệm
    socketio.run(app, debug=True, allow_unsafe_werkzeug=True)