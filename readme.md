# DAISY Audiobook Converter

Dự án chuyển đổi sách điện tử (EPUB) thành sách nói theo chuẩn DAISY sử dụng Google Cloud Text-to-Speech API.

## Điều kiện tiên quyết

- **Docker Engine**: Đảm bảo Docker Engine đã được cài đặt trên máy của bạn
  - [Hướng dẫn cài đặt Docker](https://docs.docker.com/engine/install/)
  - Kiểm tra cài đặt: `docker --version`

## Cài đặt uv

uv là công cụ quản lý package Python hiện đại và nhanh chóng.

### Linux/macOS
```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

### Windows (PowerShell)
```powershell
powershell -c "irm https://astral.sh/uv/install.ps1 | iex"
```

### Hoặc cài đặt qua pip
```bash
pip install uv
```

Kiểm tra cài đặt: `uv --version`

## Cấu hình Google Cloud Text-to-Speech API

### 1. Đăng ký và kích hoạt API
1. Truy cập [Google Cloud Console](https://console.cloud.google.com/)
2. Tạo project mới hoặc chọn project hiện có
3. Kích hoạt **Cloud Text-to-Speech API**
4. Tạo Service Account và tải xuống file JSON credentials

### 2. Cấu hình credentials
1. Copy file `.env.example` thành `.env`:
   ```bash
   cp .env.example .env
   ```

2. Cập nhật file `.env` với đường dẫn đến file credentials:
   ```env
   GOOGLE_APPLICATION_CREDENTIALS=path/to/your/credentials.json
   ```

## Khởi động Daisy Pipeline 2

Khởi động các dịch vụ cần thiết bằng Docker Compose:

```bash
docker compose up -d
```

## Chuẩn bị file sách EPUB

1. Tạo thư mục `epubs` (nếu chưa có):
   ```bash
   mkdir -p epubs
   ```

2. Copy tất cả file sách EPUB vào thư mục `epubs/`:
   ```bash
   cp /path/to/your/books/*.epub epubs/
   ```

## Cài đặt dependencies

Cài đặt các thư viện Python cần thiết:

```bash
uv sync
```

## Chạy chương trình

Thực hiện chuyển đổi sách thành audiobook:

```bash
python3 main.py
```

## Kết quả

Các file audiobook DAISY được tạo sẽ được lưu trong thư mục `result/`.

## Cấu trúc thư mục

```
project/
├── epubs/              # Thư mục chứa file EPUB đầu vào
├── books/              # Thư mục tạm chứa kết quả từ Daisy Pipeline 2 
├── result/             # Thư mục chứa kết quả audiobook
├── libary/             # Thư mục chứa các lớp cần thiết cho chương trình
├── .env.example        # File mẫu cấu hình môi trường
├── .env                # File cấu hình môi trường (tạo từ .env.example)
├── docker-compose.yml  # Cấu hình Docker Compose
├── pyproject.toml      # Cấu hình project Python
├── main.py             # File chính để chạy chương trình
└── README.md           # File hướng dẫn này
```
