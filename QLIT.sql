USE QLIT;
GO

-- Xóa các bảng hiện tại theo thứ tự từ bảng con đến bảng cha (nếu có tồn tại)
IF OBJECT_ID('dbo.PhanHoi', 'U') IS NOT NULL DROP TABLE dbo.PhanHoi;
IF OBJECT_ID('dbo.PhieuYeuCau', 'U') IS NOT NULL DROP TABLE dbo.PhieuYeuCau;
IF OBJECT_ID('dbo.NguoiDung', 'U') IS NOT NULL DROP TABLE dbo.NguoiDung;
GO

-- 1. Tạo bảng Người dùng (Giờ đây CHỈ dành cho Quản trị viên / Nhân viên IT)
CREATE TABLE NguoiDung (
    MaNguoiDung INT IDENTITY(1,1) PRIMARY KEY,
    TenNguoiDung NVARCHAR(100) NOT NULL,
    TenDangNhap VARCHAR(50) UNIQUE NOT NULL, -- Dùng làm tài khoản đăng nhập thay vì Email
    MatKhau VARCHAR(255) NOT NULL,
    VaiTro TINYINT NOT NULL DEFAULT 1 
    -- Quy ước VaiTro: 1 = Nhân viên IT tiếp nhận, 2 = Quản trị viên cấp cao (có quyền tạo tài khoản khác)
);
GO

-- 2. Tạo bảng Phiếu yêu cầu hỗ trợ (Dành cho người báo lỗi không cần đăng nhập)
CREATE TABLE PhieuYeuCau (
    MaPhieu INT IDENTITY(1,1) PRIMARY KEY,
    TieuDe NVARCHAR(200) NOT NULL,
    NoiDung NVARCHAR(MAX) NOT NULL,
    LoaiThietBi TINYINT NOT NULL DEFAULT 4, 
    -- Quy ước LoaiThietBi: 1 = Máy tính, 2 = Mạng, 3 = Điện, 4 = Khác
    DiaDiem NVARCHAR(200) NOT NULL, -- Nơi xảy ra sự cố (VD: Phòng 302 - Tòa A1)
    SoDienThoai VARCHAR(20) NULL,   -- Để IT liên hệ lại hỗ trợ nếu cần
    HinhAnh NVARCHAR(MAX) NULL,     -- Lưu đường dẫn file ảnh chụp sự cố
    TrangThai TINYINT NOT NULL DEFAULT 0, 
    -- Quy ước TrangThai: 0 = Chờ xử lý, 1 = Đang thực hiện, 2 = Đã hoàn thành
    NgayTao DATETIME DEFAULT GETDATE(),
    NgayCapNhat DATETIME DEFAULT GETDATE(),
    NguoiXuLy_ID INT NULL, -- Lưu trữ ID của nhân viên IT nào nhận xử lý phiếu này
    
    -- Khóa ngoại liên kết tới người xử lý (nhân viên IT)
    CONSTRAINT FK_PhieuYeuCau_NguoiXuLy FOREIGN KEY (NguoiXuLy_ID) 
        REFERENCES NguoiDung(MaNguoiDung)
);
GO

-- 3. Tạo bảng Phản hồi (Lưu vết quá trình xử lý, ghi chú của bộ phận IT)
CREATE TABLE PhanHoi (
    MaPhanHoi INT IDENTITY(1,1) PRIMARY KEY,
    NoiDung NVARCHAR(MAX) NOT NULL,
    NgayTao DATETIME DEFAULT GETDATE(),
    Phieu_ID INT NOT NULL,
    NguoiTao_ID INT NULL, -- Ai bình luận? (Là nhân viên IT)
    
    -- Khóa ngoại liên kết tới bảng PhieuYeuCau và NguoiDung
    CONSTRAINT FK_PhanHoi_Phieu FOREIGN KEY (Phieu_ID) 
        REFERENCES PhieuYeuCau(MaPhieu),
    CONSTRAINT FK_PhanHoi_NguoiTao FOREIGN KEY (NguoiTao_ID) 
        REFERENCES NguoiDung(MaNguoiDung)
);
GO

-- 4. Thêm sẵn một tài khoản Quản trị viên hệ thống mặc định
INSERT INTO NguoiDung (TenNguoiDung, TenDangNhap, MatKhau, VaiTro)
VALUES (N'Quản trị viên', 'admin', 'admin123', 2);
GO

ALTER TABLE PhanHoi ADD HinhAnh NVARCHAR(MAX) NULL;
GO