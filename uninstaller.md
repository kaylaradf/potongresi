# Panduan Uninstaller PotongResi (Debian)

Gunakan panduan ini untuk menghapus seluruh komponen proyek PotongResi dari server secara bersih. Jalankan perintah ini sebagai **root**.

### 1. Hentikan dan Hapus Service Systemd
Hentikan aplikasi agar tidak berjalan di background:
```bash
systemctl stop potongresi
systemctl disable potongresi
rm /etc/systemd/system/potongresi.service
systemctl daemon-reload
```

### 2. Hapus Konfigurasi Nginx
Hapus entry proxy untuk port 8000:
```bash
rm /etc/nginx/sites-enabled/potongresi
rm /etc/nginx/sites-available/potongresi
nginx -t
systemctl restart nginx
```

### 3. Hapus File Proyek
Hapus seluruh folder kode, virtual environment, dan file output:
```bash
rm -rf /var/www/html/potongresi
```

### 4. Hapus Dependencies Sistem (Opsional)
Jika server tidak lagi membutuhkan Poppler atau Python Venv:
```bash
# Hati-hati: Jangan jalankan jika digunakan aplikasi lain!
# apt remove poppler-utils python3-venv -y
# apt autoremove -y
```

### 5. Cloudflare Zero Trust
Jangan lupa masuk ke Dashboard Cloudflare Zero Trust dan hapus **Public Hostname** yang mengarah ke `localhost:8000` pada tunnel Anda.
