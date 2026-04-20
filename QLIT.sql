USE QLIT;
GO

-- Xóa các bảng hiện tại theo thứ tự từ bảng con đến bảng cha (nếu có tồn tại)
IF OBJECT_ID('dbo.ThietBiHong', 'U') IS NOT NULL DROP TABLE dbo.ThietBiHong;
IF OBJECT_ID('dbo.PhanHoi', 'U') IS NOT NULL DROP TABLE dbo.PhanHoi;
IF OBJECT_ID('dbo.PhieuYeuCau', 'U') IS NOT NULL DROP TABLE dbo.PhieuYeuCau;
IF OBJECT_ID('dbo.NguoiDung', 'U') IS NOT NULL DROP TABLE dbo.NguoiDung;
GO

-- 1. Bảng Người dùng (Bổ sung Mã Nhân Viên và Số điện thoại)
CREATE TABLE NguoiDung (
    MaNguoiDung INT IDENTITY(1,1) PRIMARY KEY,
    MaNhanVien VARCHAR(20) UNIQUE NULL, 
    TenNguoiDung NVARCHAR(100) NOT NULL,
    SoDienThoai VARCHAR(20) NULL,
    TenDangNhap VARCHAR(50) UNIQUE NOT NULL, 
    MatKhau VARCHAR(255) NOT NULL,
    VaiTro TINYINT NOT NULL DEFAULT 1 
    -- 1 = Nhân viên IT, 2 = Quản trị viên cấp cao
);
GO

-- 2. Bảng Phiếu yêu cầu hỗ trợ (Giữ nguyên)
CREATE TABLE PhieuYeuCau (
    MaPhieu INT IDENTITY(1,1) PRIMARY KEY,
    TieuDe NVARCHAR(200) NOT NULL, NoiDung NVARCHAR(MAX) NOT NULL,
    LoaiThietBi TINYINT NOT NULL DEFAULT 4, DiaDiem NVARCHAR(200) NOT NULL, 
    SoDienThoai VARCHAR(20) NULL, HinhAnh NVARCHAR(MAX) NULL,     
    TrangThai TINYINT NOT NULL DEFAULT 0, 
    NgayTao DATETIME DEFAULT GETDATE(), NgayCapNhat DATETIME DEFAULT GETDATE(),
    NguoiXuLy_ID INT NULL, 
    CONSTRAINT FK_PhieuYeuCau_NguoiXuLy FOREIGN KEY (NguoiXuLy_ID) REFERENCES NguoiDung(MaNguoiDung)
);
GO

-- 3. Bảng Phản hồi (Giữ nguyên)
CREATE TABLE PhanHoi (
    MaPhanHoi INT IDENTITY(1,1) PRIMARY KEY, NoiDung NVARCHAR(MAX) NOT NULL,
    HinhAnh NVARCHAR(MAX) NULL, NgayTao DATETIME DEFAULT GETDATE(),
    Phieu_ID INT NOT NULL, NguoiTao_ID INT NULL, 
    CONSTRAINT FK_PhanHoi_Phieu FOREIGN KEY (Phieu_ID) REFERENCES PhieuYeuCau(MaPhieu),
    CONSTRAINT FK_PhanHoi_NguoiTao FOREIGN KEY (NguoiTao_ID) REFERENCES NguoiDung(MaNguoiDung)
);
GO

-- 4. Bảng Thiết Bị Hỏng (TÍNH NĂNG MỚI)
CREATE TABLE ThietBiHong (
    MaTBHong INT IDENTITY(1,1) PRIMARY KEY,
    TenThietBi NVARCHAR(200) NOT NULL,
    MaThietBi VARCHAR(50) NOT NULL,
    DiaDiem NVARCHAR(200) NOT NULL,
    TrangThai TINYINT DEFAULT 0, -- 0: Cần thay thế, 1: Đã thay thế
    NguoiBao_ID INT FOREIGN KEY REFERENCES NguoiDung(MaNguoiDung),
    NgayBao DATETIME DEFAULT GETDATE(),
    NguoiThay_ID INT NULL FOREIGN KEY REFERENCES NguoiDung(MaNguoiDung),
    NgayThay DATETIME NULL
);
GO

-- 5. Tạo sẵn 3 tài khoản với mật khẩu mặc định là 'admin123' đã được mã hóa Hash
INSERT INTO NguoiDung (MaNhanVien, TenNguoiDung, SoDienThoai, TenDangNhap, MatKhau, VaiTro)
VALUES 
(NULL, N'Quản trị viên Hệ thống', '0999999999', 'admin', 'scrypt:32768:8:1$Kk5B9M2rX4WvP7Q1$2b52b2f6b8df815b80a42a8b965f80b27b9c6d3a82f1b4a09c855a80d52b9f3e4c19a28b0051e50f58d044238e833441a136b35d506fa3d881775e532b910b42', 2),
('NV01', N'Nhân viên IT 1', '0911111111', 'admin1', 'scrypt:32768:8:1$Kk5B9M2rX4WvP7Q1$2b52b2f6b8df815b80a42a8b965f80b27b9c6d3a82f1b4a09c855a80d52b9f3e4c19a28b0051e50f58d044238e833441a136b35d506fa3d881775e532b910b42', 1),
('NV02', N'Nhân viên IT 2', '0922222222', 'admin2', 'scrypt:32768:8:1$Kk5B9M2rX4WvP7Q1$2b52b2f6b8df815b80a42a8b965f80b27b9c6d3a82f1b4a09c855a80d52b9f3e4c19a28b0051e50f58d044238e833441a136b35d506fa3d881775e532b910b42', 1);
GO