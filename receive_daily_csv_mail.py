"""
Mail'den Gelen CSV Dosyalarını İndirme ve Klasörleme Script

Bu script mail kutusundan bugüne ait "Günlük CSV Raporları" maillerini bulup
eklerdeki CSV dosyalarını indirip klasörlere ayırır.

Kullanım:
    python receive_daily_csv_mail.py
"""

import os
import imaplib
import email
from email.header import decode_header
from datetime import datetime
import re

# ====== MAİL BİLGİLERİ - BURAYA KENDİ BİLGİLERİNİZİ GİRİN ======
RECEIVER_EMAIL = "your_email@gmail.com"  # Mail alan adres
APP_PASSWORD = "abcd efgh ijkl mnop"  # 16 haneli Application Password
# ============================================================

# Proje ayarları
BASE_PATH = "/Users/enes/Documents/small_platform_wattica/initial/osos-api"
FOLDERS = {
    "coruh": "CORUH",      # CORUH ile başlayan dosyalar
    "sedas": "Sakarya",    # Sakarya ile başlayan dosyalar
    "toroslar": "toroslar", # toroslar ile başlayan dosyalar
    "teias": None          # Hiçbiri ile başlamayanlar
}

def decode_subject(subject):
    """Mail konusunu decode eder"""
    try:
        decoded_parts = decode_header(subject)
        decoded_subject = ""
        for part, encoding in decoded_parts:
            if isinstance(part, bytes):
                decoded_subject += part.decode(encoding or 'utf-8', errors='ignore')
            else:
                decoded_subject += part
        return decoded_subject
    except:
        return subject

def get_folder_for_file(filename):
    """
    Dosya adına göre hangi klasöre gideceğini belirler
    CORUH -> coruh
    Sakarya -> sedas
    toroslar -> toroslar
    Diğerleri -> teias
    """
    filename_lower = filename.lower()
    
    if filename.startswith("CORUH") or filename_lower.startswith("coruh"):
        return "coruh"
    elif filename.startswith("Sakarya") or filename_lower.startswith("sakarya"):
        return "sedas"
    elif filename.startswith("toroslar") or filename_lower.startswith("toroslar"):
        return "toroslar"
    else:
        return "teias"

def ensure_folder_exists(folder_path):
    """Klasörü oluşturur (yoksa)"""
    if not os.path.exists(folder_path):
        os.makedirs(folder_path)
        print(f"📁 Klasör oluşturuldu: {folder_path}")

def format_size(size_bytes):
    """Byte'ı okunabilir formata çevirir"""
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} TB"

def download_csv_attachments():
    """Mail'den CSV dosyalarını indirir ve klasörlere ayırır"""
    
    print("=" * 70)
    print("MAİL'DEN CSV DOSYALARI İNDİRME VE KLASÖRLEME SCRIPT")
    print("=" * 70)
    print(f"Tarih: {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    print(f"Hedef Klasör: {BASE_PATH}")
    print("=" * 70)
    
    # Bugünün tarihini al (mail konusunda aranacak format)
    today_str = datetime.now().strftime('%d/%m/%Y')
    search_subject = f"Günlük CSV Raporları - {today_str}"
    
    print(f"\n🔍 Aranan mail konusu: '{search_subject}'")
    
    try:
        # Gmail IMAP'a bağlan
        print("\n📧 Gmail'e bağlanılıyor...")
        mail = imaplib.IMAP4_SSL("imap.gmail.com")
        mail.login(RECEIVER_EMAIL, APP_PASSWORD.replace(" ", ""))
        print("✓ Gmail'e başarıyla bağlanıldı!")
        
        # INBOX'ı seç
        mail.select("inbox")
        
        # Bugünün tarihli mailleri ara
        print(f"\n🔎 Bugünün mailleri aranıyor...")
        
        # Bugünün tarihinde mail ara (IMAP format: DD-Mon-YYYY)
        today_imap = datetime.now().strftime('%d-%b-%Y')
        
        # Tarih ve konu bazlı arama
        status, messages = mail.search(None, f'(SINCE {today_imap})')
        
        if status != "OK":
            print("✗ Mail araması başarısız!")
            return
        
        mail_ids = messages[0].split()
        
        if not mail_ids:
            print(f"⚠️  Bugüne ait mail bulunamadı!")
            return
        
        print(f"✓ {len(mail_ids)} adet mail bulundu, kontrol ediliyor...")
        
        # İstatistikler
        stats = {
            "toplam_mail": 0,
            "uygun_mail": 0,
            "toplam_dosya": 0,
            "klasor_dagilimlari": {folder: 0 for folder in FOLDERS.keys()}
        }
        
        # Her maili kontrol et
        for mail_id in mail_ids:
            status, msg_data = mail.fetch(mail_id, "(RFC822)")
            
            if status != "OK":
                continue
            
            stats["toplam_mail"] += 1
            
            # Mail'i parse et
            for response_part in msg_data:
                if isinstance(response_part, tuple):
                    msg = email.message_from_bytes(response_part[1])
                    
                    # Konuyu decode et
                    subject = decode_subject(msg["Subject"])
                    
                    # Bu mail bugünün CSV rapor maili mi?
                    if not (subject.startswith("Günlük CSV Raporları") and today_str in subject):
                        continue
                    
                    stats["uygun_mail"] += 1
                    print(f"\n📬 Mail bulundu: {subject}")
                    
                    # Ekleri işle
                    if msg.is_multipart():
                        for part in msg.walk():
                            content_disposition = str(part.get("Content-Disposition"))
                            
                            # Sadece CSV ekleri al
                            if "attachment" in content_disposition:
                                filename = part.get_filename()
                                
                                if filename and filename.endswith('.csv'):
                                    # Dosya adını decode et
                                    if decode_header(filename)[0][1]:
                                        filename = decode_header(filename)[0][0].decode(
                                            decode_header(filename)[0][1]
                                        )
                                    
                                    # Hangi klasöre gideceğini belirle
                                    target_folder = get_folder_for_file(filename)
                                    folder_path = os.path.join(BASE_PATH, target_folder)
                                    
                                    # Klasörü oluştur (yoksa)
                                    ensure_folder_exists(folder_path)
                                    
                                    # Dosyayı kaydet
                                    filepath = os.path.join(folder_path, filename)
                                    
                                    # Dosya içeriğini al
                                    file_data = part.get_payload(decode=True)
                                    
                                    with open(filepath, 'wb') as f:
                                        f.write(file_data)
                                    
                                    file_size = len(file_data)
                                    stats["toplam_dosya"] += 1
                                    stats["klasor_dagilimlari"][target_folder] += 1
                                    
                                    print(f"   ✓ [{target_folder.upper()}] {filename} ({format_size(file_size)})")
        
        # Bağlantıyı kapat
        mail.close()
        mail.logout()
        
        # Sonuçları göster
        print("\n" + "=" * 70)
        print("✅ TAMAMLANDI")
        print("=" * 70)
        print(f"Kontrol Edilen Mail: {stats['toplam_mail']}")
        print(f"İşlenen Mail: {stats['uygun_mail']}")
        print(f"İndirilen Dosya: {stats['toplam_dosya']}")
        print("\n📊 Klasör Dağılımı:")
        for folder, count in stats["klasor_dagilimlari"].items():
            if count > 0:
                print(f"   • {folder.upper()}: {count} dosya")
        print("=" * 70)
        
        if stats["toplam_dosya"] == 0:
            print("\n⚠️  Bugüne ait 'Günlük CSV Raporları' maili bulunamadı!")
    
    except imaplib.IMAP4.error as e:
        print(f"\n✗ IMAP Hatası: {e}")
        print("   Not: Gmail App Password'ünüzü kontrol edin!")
    except Exception as e:
        print(f"\n✗ Hata: {e}")
        import traceback
        traceback.print_exc()

def main():
    """Ana fonksiyon"""
    
    # Mail bilgilerini kontrol et
    if RECEIVER_EMAIL == "your_email@gmail.com" or APP_PASSWORD == "abcd efgh ijkl mnop":
        print("=" * 70)
        print("⚠️  UYARI: Lütfen script'in başındaki mail bilgilerini güncelleyin!")
        print("=" * 70)
        print("\nGüncellemeniz gerekenler:")
        print("1. RECEIVER_EMAIL: Mail alan adres")
        print("2. APP_PASSWORD: Gmail App Password (16 haneli)")
        print("\nGmail App Password oluşturmak için:")
        print("   https://myaccount.google.com/apppasswords")
        print("=" * 70)
        return
    
    download_csv_attachments()

if __name__ == "__main__":
    main()