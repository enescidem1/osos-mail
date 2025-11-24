"""
Günlük CSV Dosyalarını Mail Gönderme Script

Bu script belirtilen klasörlerden bugüne ait CSV dosyalarını bulup
mail ile gönderir. Dosya boyutu 25MB'ı aşarsa otomatik olarak
birden fazla mail gönderir.

Kullanım:
    python send_daily_csv_mail.py
"""

import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.base import MIMEBase
from email import encoders
from pathlib import Path
from datetime import datetime, timedelta
import glob

# ====== MAİL BİLGİLERİ - BURAYA KENDİ BİLGİLERİNİZİ GİRİN ======
SENDER_EMAIL = "your_email@gmail.com"  # Gönderen mail adresi
APP_PASSWORD = "abcd efgh ijkl mnop"  # 16 haneli Application Password
RECEIVER_EMAIL = "receiver@example.com"  # Alıcı mail adresi
# ============================================================

# Proje ayarları
BASE_PATH = "/Users/enes/Documents/small_platform_wattica/initial/osos-api"
FOLDERS = ["coruh", "sedas", "teias", "toroslar"]

# Mail boyut sınırı (byte cinsinden - 25MB)
MAX_EMAIL_SIZE = 25 * 1024 * 1024  # 25 MB

def get_todays_csv_files(base_path, folders):
    """
    Bugün oluşturulan CSV dosyalarını bulur.
    Dosya adına bakmadan sadece oluşturulma tarihine bakar.
    """
    today = datetime.now()
    today_start = today.replace(hour=0, minute=0, second=0, microsecond=0)
    
    all_files = {}
    
    for folder in folders:
        folder_path = os.path.join(base_path, folder)
        
        if not os.path.exists(folder_path):
            print(f"⚠️  Klasör bulunamadı: {folder_path}")
            all_files[folder] = []
            continue
        
        # Klasördeki tüm CSV dosyalarını al
        csv_files = glob.glob(os.path.join(folder_path, "*.csv"))
        
        # Sadece bugün oluşturulan dosyaları filtrele
        todays_files = []
        for file_path in csv_files:
            filename = os.path.basename(file_path)
            file_mtime = os.path.getmtime(file_path)
            file_date = datetime.fromtimestamp(file_mtime)
            
            # Dosya bugün oluşturuldu mu? (bugünün 00:00'ından sonra mı?)
            if file_date >= today_start:
                file_size = os.path.getsize(file_path)
                todays_files.append({
                    'path': file_path,
                    'name': filename,
                    'size': file_size,
                    'date': file_date
                })
        
        all_files[folder] = sorted(todays_files, key=lambda x: x['name'])
        print(f"✓ {folder}: {len(todays_files)} adet dosya bulundu")
    
    return all_files

def format_size(size_bytes):
    """Byte'ı okunabilir formata çevirir"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} TB"

def split_files_by_size(files_by_folder, max_size):
    """
    Dosyaları boyut sınırına göre batch'lere böler.
    Her batch maksimum max_size kadar olacak şekilde.
    """
    batches = []
    current_batch = []
    current_size = 0
    
    # Tüm klasörlerden dosyaları tek listeye topla
    all_files = []
    for folder, files in files_by_folder.items():
        for file_info in files:
            file_info['folder'] = folder
            all_files.append(file_info)
    
    # Dosyaları boyuta göre batch'lere böl
    for file_info in all_files:
        file_size = file_info['size']
        
        # Tek dosya bile sınırdan büyükse uyarı ver ama yine de gönder
        if file_size > max_size:
            print(f"⚠️  UYARI: {file_info['name']} dosyası boyut sınırını aşıyor ({format_size(file_size)})")
            # Bu dosyayı tek başına bir batch olarak ekle
            if current_batch:
                batches.append(current_batch)
                current_batch = []
                current_size = 0
            batches.append([file_info])
            continue
        
        # Bu dosya eklenince sınır aşılacak mı?
        if current_size + file_size > max_size and current_batch:
            # Mevcut batch'i kaydet ve yenisine başla
            batches.append(current_batch)
            current_batch = [file_info]
            current_size = file_size
        else:
            # Mevcut batch'e ekle
            current_batch.append(file_info)
            current_size += file_size
    
    # Son batch'i ekle
    if current_batch:
        batches.append(current_batch)
    
    return batches

def send_email_batch(batch, batch_num, total_batches, folder_stats):
    """Bir batch dosyayı mail olarak gönderir"""
    try:
        # Mail oluştur
        msg = MIMEMultipart()
        msg['From'] = SENDER_EMAIL
        msg['To'] = RECEIVER_EMAIL
        
        # Subject
        if total_batches > 1:
            msg['Subject'] = f"Günlük CSV Raporları - {datetime.now().strftime('%d/%m/%Y')} (Bölüm {batch_num}/{total_batches})"
        else:
            msg['Subject'] = f"Günlük CSV Raporları - {datetime.now().strftime('%d/%m/%Y')}"
        
        # Mail içeriği
        total_size = sum(f['size'] for f in batch)
        
        body = f"""Merhaba,

{datetime.now().strftime('%d/%m/%Y %H:%M')} tarihli günlük CSV dosyaları ekte yer almaktadır.

"""
        
        if total_batches > 1:
            body += f"📦 Bu mailin bölümü: {batch_num}/{total_batches}\n\n"
        
        body += f"📊 Bu maildeki dosyalar:\n"
        body += f"   Toplam: {len(batch)} dosya ({format_size(total_size)})\n\n"
        
        # Klasör bazında istatistik
        folder_counts = {}
        for file_info in batch:
            folder = file_info['folder']
            folder_counts[folder] = folder_counts.get(folder, 0) + 1
        
        body += "📁 Klasör Dağılımı:\n"
        for folder in FOLDERS:
            count = folder_counts.get(folder, 0)
            if count > 0:
                body += f"   • {folder.upper()}: {count} dosya\n"
        
        body += f"\n📋 Dosyalar:\n"
        for idx, file_info in enumerate(batch, 1):
            body += f"   {idx}. [{file_info['folder']}] {file_info['name']} ({format_size(file_info['size'])})\n"
        
        body += "\n\nİyi çalışmalar."
        
        msg.attach(MIMEText(body, 'plain', 'utf-8'))
        
        # Dosyaları ekle
        for file_info in batch:
            with open(file_info['path'], 'rb') as file:
                part = MIMEBase('application', 'octet-stream')
                part.set_payload(file.read())
                encoders.encode_base64(part)
                part.add_header(
                    'Content-Disposition',
                    f'attachment; filename= {file_info["name"]}'
                )
                msg.attach(part)
        
        # Gmail SMTP sunucusuna bağlan ve gönder
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(SENDER_EMAIL, APP_PASSWORD.replace(" ", ""))
        text = msg.as_string()
        server.sendmail(SENDER_EMAIL, RECEIVER_EMAIL, text)
        server.quit()
        
        print(f"✓ Mail {batch_num}/{total_batches} başarıyla gönderildi!")
        return True
    
    except Exception as e:
        print(f"✗ Mail {batch_num}/{total_batches} gönderilirken hata: {e}")
        return False

def main():
    print("=" * 70)
    print("GÜNLÜK CSV DOSYALARI MAİL GÖNDERME SCRIPT")
    print("=" * 70)
    print(f"Tarih: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    print(f"Boyut Sınırı: {format_size(MAX_EMAIL_SIZE)} / mail")
    print("=" * 70)
    
    # Bugünün CSV dosyalarını bul
    print("\n📂 CSV dosyaları aranıyor...\n")
    files_by_folder = get_todays_csv_files(BASE_PATH, FOLDERS)
    
    # Toplam dosya sayısı ve boyutu
    total_files = sum(len(files) for files in files_by_folder.values())
    total_size = sum(f['size'] for files in files_by_folder.values() for f in files)
    
    print("\n" + "=" * 70)
    print("📊 ÖZET")
    print("=" * 70)
    print(f"Toplam Dosya: {total_files}")
    print(f"Toplam Boyut: {format_size(total_size)}")
    
    for folder in FOLDERS:
        count = len(files_by_folder.get(folder, []))
        folder_size = sum(f['size'] for f in files_by_folder.get(folder, []))
        print(f"  • {folder.upper()}: {count} dosya ({format_size(folder_size)})")
    
    if total_files == 0:
        print("\n⚠️  Bugüne ait CSV dosyası bulunamadı!")
        return
    
    # Dosyaları batch'lere böl
    print("\n📦 Dosyalar mail batch'lerine bölünüyor...")
    batches = split_files_by_size(files_by_folder, MAX_EMAIL_SIZE)
    
    print(f"✓ {len(batches)} adet mail gönderilecek")
    
    # Her batch için klasör istatistiği
    folder_stats = {folder: len(files) for folder, files in files_by_folder.items()}
    
    # Batch'leri gönder
    print("\n" + "=" * 70)
    print("📧 MAİLLER GÖNDERİLİYOR")
    print("=" * 70)
    
    success_count = 0
    for idx, batch in enumerate(batches, 1):
        batch_size = sum(f['size'] for f in batch)
        print(f"\n📬 Mail {idx}/{len(batches)} gönderiliyor... ({len(batch)} dosya, {format_size(batch_size)})")
        
        if send_email_batch(batch, idx, len(batches), folder_stats):
            success_count += 1
    
    # Sonuç
    print("\n" + "=" * 70)
    print("✅ TAMAMLANDI")
    print("=" * 70)
    print(f"Başarılı: {success_count}/{len(batches)} mail gönderildi")
    print(f"Toplam: {total_files} dosya gönderildi ({format_size(total_size)})")
    print("=" * 70)

if __name__ == "__main__":
    main()