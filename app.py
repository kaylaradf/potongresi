import os
import tempfile
import time
import uuid
import glob
from flask import Flask, request, send_file, render_template, jsonify, send_from_directory
from pdf2image import convert_from_path
from PIL import Image, ImageOps
from docx import Document
from docx.shared import Cm, Inches
from io import BytesIO
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import LEGAL
from reportlab.lib.units import cm

app = Flask(__name__)

import platform

# --- KONFIGURASI POPPLER ---
# Windows: Gunakan binary lokal di folder 'bin'
# Linux (Server): Gunakan system PATH (None)
if platform.system() == 'Windows':
    POPPLER_PATH = os.path.join(os.getcwd(), 'bin')
    if not os.path.exists(POPPLER_PATH):
        print(f"⚠️ PERINGATAN: Folder bin Poppler tidak ditemukan di: {POPPLER_PATH}")
else:
    POPPLER_PATH = None # Di Linux, install via apt-get install poppler-utils

# Folder untuk menyimpan hasil generate sementara
OUTPUT_FOLDER = os.path.join(os.getcwd(), 'output')
if not os.path.exists(OUTPUT_FOLDER):
    os.makedirs(OUTPUT_FOLDER)

# Umur file maksimal sebelum dihapus (misal: 1 jam = 3600 detik)
MAX_FILE_AGE = 3600 

def cleanup_old_files():
    """Menghapus file lama di folder output dan temp untuk menjaga kebersihan server"""
    now = time.time()
    
    # Bersihkan folder output
    for f in glob.glob(os.path.join(OUTPUT_FOLDER, '*')):
        if os.path.isfile(f) and os.stat(f).st_mtime < now - MAX_FILE_AGE:
            try:
                os.remove(f)
            except Exception as e:
                print(f"Gagal menghapus {f}: {e}")

    # Bersihkan temp system (opsional, hati-hati di production shared)
    # Disini kita hanya fokus membersihkan file yang kita generate di folder output

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/get-sample-image', methods=['POST'])
def get_sample_image():
    # Jalankan cleanup setiap kali ada user baru mulai
    cleanup_old_files()

    if 'file' not in request.files:
        return "No file uploaded", 400
    
    file = request.files['file']
    if file.filename == '':
        return "No file selected", 400

    try:
        # Simpan PDF sementara dengan nama unik UUID agar tidak bentrok antar user
        unique_filename = f"{uuid.uuid4()}.pdf"
        temp_pdf_path = os.path.join(OUTPUT_FOLDER, unique_filename)
        file.save(temp_pdf_path)

        images = convert_from_path(temp_pdf_path, first_page=1, last_page=1, dpi=300, poppler_path=POPPLER_PATH)
        
        if not images:
             return "Gagal memproses halaman pertama PDF", 500
             
        sample_img = images[0]
        img_byte_arr = BytesIO()
        sample_img.save(img_byte_arr, format='JPEG')
        img_byte_arr.seek(0)
        
        response = send_file(img_byte_arr, mimetype='image/jpeg', as_attachment=False)
        
        # Kirim nama file saja (karena sudah pasti di folder OUTPUT_FOLDER)
        response.headers['X-Pdf-Name'] = unique_filename
        response.headers['Access-Control-Expose-Headers'] = 'X-Pdf-Name'
        
        return response

    except Exception as e:
        return f"Error: {str(e)}", 500

@app.route('/process-generate', methods=['POST'])
def process_generate():
    """
    Generate file Word dan PDF, lalu kembalikan JSON berisi link download.
    Tidak langsung return file.
    """
    try:
        data = request.get_json()
        pdf_filename = data.get('pdf_filename')
        crop_data = data.get('crop_data')

        if not pdf_filename:
            return jsonify({'error': "File PDF tidak ditemukan."}), 400
        
        pdf_path = os.path.join(OUTPUT_FOLDER, pdf_filename)
        if not os.path.exists(pdf_path):
            return jsonify({'error': "File PDF expired atau hilang. Silakan upload ulang."}), 404

        # --- PERSIAPAN ---
        # Konversi PDF ke Gambar
        images = convert_from_path(pdf_path, dpi=300, poppler_path=POPPLER_PATH)
        
        # Koordinat Crop
        x, y, w, h = crop_data['x'], crop_data['y'], crop_data['width'], crop_data['height']
        crop_box = (x, y, x + w, y + h)
        border_thickness = 3

        processed_images = []

        # Proses cropping semua gambar dulu
        for img in images:
            cropped = img.crop(crop_box)
            bordered = ImageOps.expand(cropped, border=border_thickness, fill='black')
            processed_images.append(bordered)

        # --- GENERATE WORD (DOCX) ---
        doc_filename = f"RESI_{uuid.uuid4().hex[:8]}.docx"
        doc_path = os.path.join(OUTPUT_FOLDER, doc_filename)
        
        doc = Document()
        section = doc.sections[0]
        section.page_width = Inches(8.5)
        section.page_height = Inches(14)
        section.left_margin = Cm(1)
        section.right_margin = Cm(1)
        section.top_margin = Cm(1)
        section.bottom_margin = Cm(1)
        
        p = doc.add_paragraph()
        for img in processed_images:
            # Save ke buffer sementara untuk dimasukkan ke Docx
            img_buffer = BytesIO()
            img.save(img_buffer, format='PNG')
            img_buffer.seek(0)
            run = p.add_run()
            run.add_picture(img_buffer, width=Cm(9.7))
            run.add_text(" ")
        
        doc.save(doc_path)

        # --- GENERATE PDF (ReportLab) ---
        pdf_out_filename = f"RESI_{uuid.uuid4().hex[:8]}.pdf"
        pdf_out_path = os.path.join(OUTPUT_FOLDER, pdf_out_filename)
        
        c = canvas.Canvas(pdf_out_path, pagesize=LEGAL)
        page_width, page_height = LEGAL # dalam points
        
        # Konfigurasi Layout PDF (Mirip Word)
        margin_left = 1 * cm
        margin_top = 1 * cm
        
        # Lebar gambar target (9.7cm) dalam points
        target_img_width = 9.7 * cm 
        
        # Posisi awal
        current_x = margin_left
        current_y = page_height - margin_top 
        
        row_height = 0 # Melacak tinggi gambar dalam baris saat ini

        for img in processed_images:
            # Hitung aspek rasio untuk height
            orig_w, orig_h = img.size
            aspect = orig_h / orig_w
            target_img_height = target_img_width * aspect
            
            # Update row_height jika gambar ini lebih tinggi
            if target_img_height > row_height:
                row_height = target_img_height

            # Cek apakah muat ke samping?
            if current_x + target_img_width > page_width - margin_left:
                # Ganti Baris
                current_x = margin_left
                current_y -= (row_height + 0.5 * cm) # Turun ke bawah + spasi
                row_height = target_img_height # Reset row height untuk baris baru

            # Cek apakah muat ke bawah? (Pindah Halaman)
            if current_y - target_img_height < margin_top:
                c.showPage() # Halaman baru
                current_x = margin_left
                current_y = page_height - margin_top
                row_height = target_img_height

            # Gambar di PDF (ReportLab koordinat Y dimulai dari bawah)
            # Jadi kita menggambar di (current_x, current_y - height)
            
            # Kita perlu save gambar PIL ke file sementara agar reportlab bisa membacanya
            # Atau gunakan ImageReader dari reportlab.lib.utils
            from reportlab.lib.utils import ImageReader
            img_reader = ImageReader(img)
            
            draw_y = current_y - target_img_height
            c.drawImage(img_reader, current_x, draw_y, width=target_img_width, height=target_img_height)
            
            # Geser X untuk gambar berikutnya
            current_x += target_img_width + (0.1 * cm) # spasi 1mm agar muat 2 kolom pas

        c.save()

        # Hapus source PDF agar hemat space
        if os.path.exists(pdf_path):
            os.unlink(pdf_path)

        return jsonify({
            'success': True,
            'docx_url': f"/download/{doc_filename}",
            'pdf_url': f"/download/{pdf_out_filename}"
        })

    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@app.route('/download/<filename>')
def download_file(filename):
    """Serve file dari folder OUTPUT"""
    # Jika PDF, tampilkan di browser (inline). Jika Word, download (attachment).
    as_attachment = not filename.lower().endswith('.pdf')
    return send_from_directory(OUTPUT_FOLDER, filename, as_attachment=as_attachment)

if __name__ == '__main__':
    # Pastikan production server nanti memanggil app ini
    app.run(debug=True, port=5000)
