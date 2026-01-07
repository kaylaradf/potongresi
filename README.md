# ResiCutter Pro 🚀

**ResiCutter Pro** adalah aplikasi web berbasis Python (Flask) untuk memotong resi pengiriman (shipping label) secara massal dari satu file PDF. Cukup tentukan area potong pada satu halaman, dan aplikasi akan memproses seluruh halaman secara otomatis, lalu menyusunnya ke dalam layout siap cetak kertas **Legal (8.5 x 14 in)**.

## ✨ Fitur Utama
- **Bulk Processing:** Potong ratusan resi dalam hitungan detik.
- **Side-by-Side Layout:** Menyusun 2 resi dalam satu baris untuk menghemat kertas.
- **Dual Output:** Hasil tersedia dalam format **Word (.docx)** dan **PDF Preview**.
- **Visual Cropping:** Antarmuka interaktif menggunakan `Cropper.js`.
- **Auto Cleanup:** Menghapus file sementara secara otomatis setiap jam untuk menjaga storage server.
- **Resource Optimized:** Konfigurasi khusus untuk server dengan RAM terbatas.

---

## 🛠️ Persiapan Lokal (Windows)
Jika Anda ingin menjalankan aplikasi ini di lokal Windows:
1. Pastikan folder `bin/` berisi binary Poppler (tersedia di repository ini).
2. Install dependencies:
   ```bash
   pip install flask pdf2image Pillow python-docx reportlab gunicorn
   ```
3. Jalankan aplikasi:
   ```bash
   python app.py
   ```
4. Akses di `http://localhost:5000`.

---

## 🚀 Panduan Deployment (Debian Server)

Aplikasi ini dioptimalkan untuk berjalan di belakang **Nginx** sebagai reverse proxy dan **Cloudflare Tunnel** untuk akses internet tanpa IP Publik.

### 1. Install Dependencies Sistem
```bash
sudo apt update
sudo apt install python3-pip python3-venv poppler-utils nginx -y
```

### 2. Setup Direktori
```bash
mkdir -p /var/www/html/potongresi
cd /var/www/html/potongresi
# Upload file ke direktori ini
```

### 3. Virtual Environment & Python Packages
```bash
python3 -m venv venv
source venv/bin/activate
pip install flask pdf2image Pillow python-docx reportlab gunicorn
mkdir output
```

### 4. Konfigurasi Service (Low Memory Mode)
Aplikasi ini diatur untuk penggunaan jarang (low traffic) agar hemat RAM (hanya ~100MB).

Buat file service: `nano /etc/systemd/system/potongresi.service`

```ini
[Unit]
Description=Gunicorn instance to serve PotongResi
After=network.target

[Service]
User=root
Group=root
WorkingDirectory=/var/www/html/potongresi
Environment="PATH=/var/www/html/potongresi/venv/bin:/usr/local/bin:/usr/bin:/bin"
ExecStart=/var/www/html/potongresi/venv/bin/gunicorn --workers 1 --threads 2 --worker-class gthread --max-requests 10 --bind 127.0.0.1:8001 --timeout 300 app:app

[Install]
WantedBy=multi-user.target
```

Aktifkan service:
```bash
systemctl daemon-reload
systemctl start potongresi
systemctl enable potongresi
```

### 5. Konfigurasi Nginx (Port 8000)
Edit: `nano /etc/nginx/sites-available/potongresi`

```nginx
server {
    listen 8000;
    server_name localhost;
    client_max_body_size 50M;

    location / {
        proxy_pass http://127.0.0.1:8001;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
```
Aktifkan dan restart:
```bash
ln -s /etc/nginx/sites-available/potongresi /etc/nginx/sites-enabled/
nginx -t
systemctl restart nginx
```

### 6. Cloudflare Zero Trust (Tunnel)
Arahkan **Public Hostname** di Dashboard Cloudflare Zero Trust Anda ke:
- **Service Type:** `HTTP`
- **URL:** `localhost:8000`

---

## 🗑️ Uninstaller
Untuk menghapus seluruh komponen aplikasi secara bersih, silakan baca file `uninstaller.md`.

## 📜 Lisensi
Dibuat untuk keperluan internal dan komunitas penjual online. Silakan digunakan secara bijak.
