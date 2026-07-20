import os
import time
import glob
import json
import requests
import traceback
import re
from flask import Flask, render_template, request, jsonify, send_from_directory
import yt_dlp

# ==============================================================================
# SWEEPER DOWNLOAD FILE
# ==============================================================================

def sapu_folder_downloads():
    """Menghapus file di folder downloads jika umurnya lebih dari 15 menit"""
    sekarang = time.time()
    # 15 menit = 15 * 60 detik = 900 detik
    batas_umur = 900 

    if os.path.exists(FOLDER_DOWNLOAD):
        for nama_file in os.listdir(FOLDER_DOWNLOAD):
            path_file = os.path.join(FOLDER_DOWNLOAD, nama_file)
            
            # Pastikan yang dicek adalah file, bukan subfolder
            if os.path.isfile(path_file):
                # Ambil waktu modifikasi terakhir file tersebut
                waktu_file = os.path.getmtime(path_file)
                
                # Jika umur file sudah melewati batas, hapus!
                if (sekarang - waktu_file) > batas_umur:
                    try:
                        os.remove(path_file)
                        print(f"[Auto Sweep] Berhasil menghapus file usang: {nama_file}")
                    except Exception as e:
                        print(f"[Auto Sweep] Gagal menghapus {nama_file}: {e}")

# ==============================================================================
# CONFIG & BOT TELEGRAM INTEGRATION
# ==============================================================================
TELEGRAM_TOKEN = ""
TELEGRAM_CHAT_ID = ""

def kirim_notifikasi_error(platform, fitur, url_video, pesan_error):
    """Fungsi otomatis mengirim pesan log eror ke Telegram Developer sesuai Platform"""
    if not TELEGRAM_TOKEN or not TELEGRAM_CHAT_ID:
        return 

    if platform.lower() == "youtube":
        header = "🔴 *YOUTUBE DOWNLOADER ERROR* 🔴"
    elif platform.lower() == "tiktok":
        header = "📱 *TIKTOK DOWNLOADER ERROR* 📱"
    elif platform.lower() == "instagram":
        header = "📸 *INSTAGRAM DOWNLOADER ERROR* 📸"
    else:
        header = "⚠️ *DOWNLOADER SYSTEM ERROR* ⚠️"

    teks_laporan = (
        f"{header}\n\n"
        f"🔹 *Aksi/Fitur:* {fitur}\n"
        f"🔗 *URL Media:* {url_video}\n"
        f"❌ *Pesan Eror:* \n`{pesan_error}`\n\n"
        f"⏰ *Status:* Terjadi gangguan pada sistem user."
    )
    
    endpoint = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": teks_laporan,
        "parse_mode": "Markdown"
    }
    
    try:
        requests.post(endpoint, data=payload, timeout=5)
    except Exception as e:
        print(f"Gagal mengirim laporan ke Telegram: {e}")

app = Flask(__name__)
FOLDER_DOWNLOAD = "downloads"

# Guard Regex Expression
YOUTUBE_REGEX = r'(https?://)?(www\.)?(youtube\.com|youtu\.be)/.+'
TIKTOK_REGEX = r'(https?://)?(v[m|t]\.tiktok\.com/|www\.tiktok\.com/.+)'
INSTAGRAM_REGEX = r'(https?://)?(www\.)?instagram\.com/(p|reel|tv|stories)/.+'

# ==============================================================================
# ROUTE PREVIEW DASAR
# ==============================================================================


OPSI_INTIP_DASAR = {
    'skip_download': True,
    'cookiefile': 'cookies.txt',
    'remote_components': ['ejs:github'], 
    'extract_flat': False,
}

OPSI_DASAR_YT = {
    'skip_download': True,
    'cookiefile': 'cookies.txt',  
    'extract_flat': False,
    'quiet': True,
    'no_warnings': True,
    
    # 🟢 PENYAMARAN NATIVE CLIENT (Tanpa perlu curl_cffi)
    'socket_timeout': 15,
    'http_headers': {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
        'Accept-Language': 'id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7',
        'Cache-Control': 'max-age=0',
    },
    'extractor_args': {
        'youtube': {
            # Memaksa yt-dlp menggunakan API resmi aplikasi Android & Web Youtube secara bersamaan
            'player_client': ['android', 'web'], 
            'skip': ['dash', 'hls'],
        }
    }
}

# ==============================================================================
# ROUTE NAVIGASI HALAMAN (WEB PAGES)
# ==============================================================================

#YOUTUBE#--------------------------------------------------------------------------
@app.route('/')
def home():
    # Diarahkan ke dalam sub-folder youtube/
    return render_template('youtube/youtube.html') 

@app.route('/legal')
def legal():
    # Route baru untuk halaman kebijakan privasi, disclaimer, & tentang kami
    return render_template('youtube/youtubelegal.html')

#TIKTOK#----------------------------------------------------------------------------
@app.route('/tiktok')
def tiktok_page():
    # Mengikuti pola yang sama, arahkan ke folder tiktok nanti
    return render_template('tiktok/tiktok.html')

#INSTAGRAM#-------------------------------------------------------------------------
@app.route('/instagram')
def instagram_page():
    # Mengikuti pola yang sama, arahkan ke folder instagram nanti
    return render_template('instagram/instagram.html')


# ==============================================================================
# ROUTE INTIP/PREVIEW FRONTEND (API INSPECTOR)
# ==============================================================================

# --- API CHECKER YOUTUBE ---
@app.route('/periksa_video', methods=['POST'])
def periksa_youtube():
    if 'sapu_folder_downloads' in globals():
        sapu_folder_downloads()

    if request.is_json:
        data = request.json or {}
        url = data.get('url_video', '').strip()
    else:
        url = request.form.get('url_video', '').strip()

    if not url:
        return jsonify({"status": "gagal", "pesan": "Link tidak boleh kosong!"}), 400

    
    # JALUR 1: KHUSUS POSTINGAN KOMUNITAS (SCRAPER + YT-DLP BYPASS)
    
    if "youtube.com/post/" in url or "youtu.be/post/" in url or "youtube.com/community/" in url:
        try:
            # Ambil URL murni tanpa parameter tracking query string (?si=... atau &feature=...)
            url_bersih = url.split('?')[0].split('&')[0]

            # Kerangka dasar balikan untuk Frontend JavaScript
            paket_preview = {
                "status": "sukses",
                "judul": "YouTube Community Post (Gambar)",
                "durasi": "Postingan Komunitas",
                "thumbnail": "https://www.youtube.com/s/desktop/99661a2a/img/favicon_144x144.png",
                "tipe": "photo",
                "pilihan_download": [],
                "slides": []
            }

            # --- SUB-STRATEGI A: GUNAKAN YT-DLP DENGAN COOKIES DASAR ---
            try:
                opsi_komunitas = dict(OPSI_DASAR_YT) 
                opsi_komunitas.update({
                    'extract_flat': False,
                    'skip_download': True,
                    'quiet': True,
                    'no_warnings': True,
                })
                
                with yt_dlp.YoutubeDL(opsi_komunitas) as ydl:
                    # Ambil data langsung dari url_bersih bawaan youtube.com/post/ID_POST
                    info_dict = ydl.extract_info(url_bersih, download=False)
                    
                    if info_dict:
                        deskripsi = info_dict.get('description', info_dict.get('title', 'YouTube Community Post'))
                        paket_preview["judul"] = (deskripsi[:60] + "...") if len(deskripsi) > 60 else deskripsi
                        
                        entries = info_dict.get('entries', [])
                        thumbnails = info_dict.get('thumbnails', [])
                        
                        if entries:
                            for idx, entry in enumerate(entries):
                                t_url = entry.get('url') or (entry.get('thumbnails')[-1]['url'] if entry.get('thumbnails') else None)
                                if t_url:
                                    paket_preview["slides"].append({
                                        "indeks": idx + 1,
                                        "url_preview": t_url,
                                        "value_download": f"yt_slide_{idx}"
                                    })
                        elif thumbnails:
                            # Ambil resolusi terbaik dari thumbnail post
                            best_thumb = thumbnails[-1]['url']
                            paket_preview["slides"].append({
                                "indeks": 1,
                                "url_preview": best_thumb,
                                "value_download": "yt_slide_0"
                            })
            except Exception as e_ydl:
                print(f"[yt-dlp Community Engine Warning]: {e_ydl}")

            # --- SUB-STRATEGI B: FALLBACK REGEX (Jika yt-dlp mendadak kosong) ---
            if not paket_preview["slides"]:
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
                    'Accept-Language': 'id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7'
                }
                respon_html = requests.get(url_bersih, headers=headers, timeout=12)
                if respon_html.status_code == 200:
                    html_text = respon_html.text
                    link_gambar = re.findall(r'https://yt3\.ggpht\.com/[a-zA-Z0-9_=-]+(?:=[a-zA-Z0-9_-]+)?', html_text)
                    urls_bersih = []
                    for lk in link_gambar:
                        lk_base = lk.split("=")[0] + "=s0" if "=" in lk else lk + "=s0"
                        if "AChZ3" in lk_base or "photo.jpg" in lk_base:
                            continue
                        if lk_base not in urls_bersih:
                            urls_bersih.append(lk_base)

                    for idx, link in enumerate(urls_bersih[:6]):
                        paket_preview["slides"].append({
                            "indeks": idx + 1,
                            "url_preview": link,
                            "value_download": f"yt_slide_{idx}"
                        })

            if not paket_preview["slides"]:
                return jsonify({"status": "gagal", "pesan": "Tidak dapat menemukan slide gambar di post ini."}), 404

            # Bersihkan parameter resolusi gambar biar HD (=s0)
            for slide in paket_preview["slides"]:
                if "=s" in slide["url_preview"] and not "=s0" in slide["url_preview"]:
                    slide["url_preview"] = re.sub(r'=s\d+', '=s0', slide["url_preview"])

            return jsonify(paket_preview)

        except Exception as e:
            print(f"[Scraper Komunitas Error]: {e}")
            return jsonify({"status": "gagal", "pesan": f"Gagal mengekstrak: {str(e)}"}), 500
        
    
    # JALUR 2: REGULER UNTUK VIDEO YOUTUBE BIASA (MENGGUNAKAN YT-DLP)
    
    try:
        with yt_dlp.YoutubeDL(OPSI_INTIP_DASAR) as mesin:
            info = mesin.extract_info(url, download=False)
            if not info:
                return jsonify({"status": "gagal", "pesan": "Gagal mengekstrak informasi video."}), 404

            total_detik = info.get('duration', 0)
            durasi_str = f"{total_detik // 60:02d}:{total_detik % 60:02d} Menit"

            paket_preview = {
                "status": "sukses",
                "judul": info.get('title', 'Tanpa Judul'),
                "durasi": durasi_str,
                "thumbnail": info.get('thumbnail', ''),
                "tipe": "video",
                "pilihan_download": [],
                "slides": []
            }

            formats = info.get('formats', [])
            resolusi_vps = {f.get('height') for f in formats if f.get('vcodec') != 'none' and f.get('height')}
            
            for target_res in [1080, 720, 480, 360, 240, 144]:
                if target_res in resolusi_vps:
                    paket_preview["pilihan_download"].append({
                        "tipe": "video", 
                        "label": f"Video {target_res}p (.mp4)", 
                        "value": f"{target_res}p"
                    })
                    
            paket_preview["pilihan_download"].append({"tipe": "audio", "label": "Audio MP3 (192kbps)", "value": "audio_only"})
            paket_preview["pilihan_download"].append({"tipe": "direct_image", "label": "Unduh Gambar Thumbnail", "value": "thumbnail"})
            return jsonify(paket_preview)
            
    except Exception as e:
        return jsonify({"status": "gagal", "pesan": f"Gagal membaca tautan YouTube: {str(e)}"}), 500
    
# --- API CHECKER TIKTOK ---
@app.route('/periksa_video_tiktok', methods=['POST'])
def periksa_tiktok():
    url = request.form.get('url_video', '').strip()
    if not re.match(TIKTOK_REGEX, url):
        return jsonify({"status": "gagal", "pesan": "Harap masukkan link TikTok yang valid."}), 400

    try:
        with yt_dlp.YoutubeDL(OPSI_INTIP_DASAR) as mesin:
            info = mesin.extract_info(url, download=False)
            entries = info.get('entries', [])
            
            paket_preview = {
                "status": "sukses",
                "judul": info.get('title', 'TikTok Post'),
                "thumbnail": info.get('thumbnail', ''),
                "tipe": "photo" if entries else "video",
                "slides": []
            }

            if entries: # Jika berupa tipe slide foto/carousel
                for idx, item in enumerate(entries):
                    paket_preview["slides"].append({
                        "indeks": idx + 1,
                        "url_preview": item.get('url') or item.get('thumbnail'),
                        "value_download": f"tt_slide_{idx}"
                    })
            return jsonify(paket_preview)
    except Exception as e:
        detail_error = traceback.format_exc()
        kirim_notifikasi_error("TikTok", "Periksa TikTok", detail_error, url)
        return jsonify({"status": "gagal", "pesan": str(e)}), 500


# --- API CHECKER INSTAGRAM ---
@app.route('/periksa_video_instagram', methods=['POST'])
def periksa_instagram():
    url = request.form.get('url_video', '').strip()
    if not re.match(INSTAGRAM_REGEX, url):
        return jsonify({"status": "gagal", "pesan": "Harap masukkan link Instagram yang valid."}), 400

    try:
        with yt_dlp.YoutubeDL(OPSI_INTIP_DASAR) as mesin:
            info = mesin.extract_info(url, download=False)
            entries = info.get('entries', [])
            
            # Deteksi single photo post vs video
            formats = info.get('formats', [])
            has_video = any(f.get('vcodec') != 'none' for f in formats)
            tipe_konten = "video" if (has_video and not entries) else "photo"

            paket_preview = {
                "status": "sukses",
                "judul": info.get('title', 'Instagram Post'),
                "thumbnail": info.get('thumbnail', ''),
                "tipe": tipe_konten,
                "slides": []
            }

            if entries: # Multi-slide (Carousel)
                for idx, item in enumerate(entries):
                    paket_preview["slides"].append({
                        "indeks": idx + 1,
                        "url_preview": item.get('thumbnail') or item.get('url'),
                        "value_download": f"ig_slide_{idx}"
                    })
            elif tipe_konten == "photo" and info.get('thumbnail'): # Single photo post
                paket_preview["slides"].append({
                    "indeks": 1, "url_preview": info.get('thumbnail'), "value_download": "ig_slide_0"
                })

            return jsonify(paket_preview)
    except Exception as e:
        detail_error = traceback.format_exc()
        kirim_notifikasi_error("Instagram", "Periksa Instagram", detail_error, url)
        return jsonify({"status": "gagal", "pesan": str(e)}), 500


# ==============================================================================
# 3. ROUTE EKSEKUSI DOWNLOAD (PROSES ENGINE), untuk standar mesin ada dibawah.
# ==============================================================================

@app.route('/proses_download', methods=['POST'])
@app.route('/proses_download_instagram', methods=['POST'])
def proses_download():
    url = request.form.get('url_video')
    pilihan = request.form.get('pilihan_kualitas')

    if not url or not pilihan:
        return jsonify({"status": "gagal", "pesan": "Parameter unduhan tidak lengkap!"}), 400

    bersihkan_file_lama(FOLDER_DOWNLOAD, batas_waktu_menit=10)

    # Opsi default dasar download yt-dlp
    opsi_mesin = {
        'cookiefile': 'cookies.txt',
        'remote_components': ['ejs:github'],
        'outtmpl': f'{FOLDER_DOWNLOAD}/%(title)s.%(ext)s',
    }

# ==============================================================================
# PLATFORM 1: YOUTUBE (VIDEO RESOLUSI ASLI, AUDIO, THUMBNAIL, POST GAMBAR)
# ==============================================================================
    try:
        if pilihan == 'audio_only':
            # Memperbarui nama file khusus audio agar tidak menimpa video kualitas lain
            opsi_mesin.update({
                'outtmpl': os.path.join(FOLDER_DOWNLOAD, f'%(title)s_%(id)s_{pilihan}.%(ext)s'),
                'format': 'bestaudio/best',
                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': '192',
                }],
            })
            ekstensi_akhir = 'mp3'

        elif pilihan == 'thumbnail':
            with yt_dlp.YoutubeDL(OPSI_INTIP_DASAR) as mesin:
                info = mesin.extract_info(url, download=False)
                thumb_url = info.get('thumbnail')
                res = requests.get(thumb_url, timeout=10)
                nama_file = f"thumbnail_{int(time.time())}.jpg"
                with open(os.path.join(FOLDER_DOWNLOAD, nama_file), 'wb') as f:
                    f.write(res.content)
            return jsonify({"status": "sukses", "nama_file": nama_file})

        elif 'p' in pilihan:
            # Mengambil karakter angka saja (misal '144p' -> '144') dengan cara yang aman
            tinggi_res = ''.join([char for char in pilihan if char.isdigit()])
            
            if tinggi_res:
                opsi_mesin.update({
                    # Nama file dibuat dinamis mengikuti resolusi pilihan user
                    'outtmpl': os.path.join(FOLDER_DOWNLOAD, f'%(title)s_%(id)s_{pilihan}.%(ext)s'),
                    
                    # Mengunci kombinasi video rendah + audio terbaik
                    'format': f'bestvideo[height<={tinggi_res}]+bestaudio/bestvideo[height<={tinggi_res}]+bestaudio/best',
                    'merge_output_format': 'mp4',
                    
                    # Memaksa FFmpeg merombak codec audio opus menjadi AAC standar MP4 Windows
                    'postprocessor_args': {
                        'merger': ['-c:v', 'copy', '-c:a', 'aac']
                    }
                })
                ekstensi_akhir = 'mp4'
            else:
                opsi_mesin.update({
                    'outtmpl': os.path.join(FOLDER_DOWNLOAD, f'%(title)s_%(id)s_{pilihan}.%(ext)s'),
                    'format': 'best'
                })
                ekstensi_akhir = 'mp4'

        # MENGUNDUH VIA BYPASS URL DARI FRONT-END
        elif 'yt_slide_' in pilihan:
            indeks_target = int(pilihan.split('_')[-1])
            
            # 1. Ambil langsung URL Gambar yang dikirim dari Javascript Frontend
            target_img_url = request.form.get('url_gambar_langsung', '').strip()
            
            # 2. FALLBACK: Jika JavaScript belum mengirimkan url_gambar_langsung, gunakan scraping sebagai cadangan
            if not target_img_url:
                url_bersih = url.split('?')[0].split('&')[0]
                if "/post/" in url_bersih:
                    url_bersih = url_bersih.replace("/post/", "/community/")
                    
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                    'Accept-Language': 'id-ID,id;q=0.9,en-US;q=0.8,en;q=0.7'
                }
                
                respon_html = requests.get(url_bersih, headers=headers, timeout=15)
                if respon_html.status_code == 200:
                    html_text = respon_html.text
                    cocok = re.search(r'var ytInitialData\s*=\s*({.+?});', html_text)
                    if not cocok:
                        cocok = re.search(r'window\["ytInitialData"\]\s*=\s*({.+?});', html_text)
                        
                    if cocok:
                        json_data = json.loads(cocok.group(1))
                        try:
                            contents = json_data['contents']['twoColumnBrowseResultsRenderer']['tabs'][0]['tabRenderer']['content']['sectionListRenderer']['contents'][0]['itemSectionRenderer']['contents'][0]['backstagePostThreadRenderer']['post']['backstagePostRenderer']
                            if 'backstageAttachment' in contents:
                                attachment = contents['backstageAttachment']
                                if 'postMultiImageRenderer' in attachment:
                                    images = attachment['postMultiImageRenderer']['images']
                                    if indeks_target < len(images):
                                        target_img_url = images[indeks_target]['backstageImageRenderer']['image']['thumbnails'][-1]['url']
                                elif 'backstageImageRenderer' in attachment and indeks_target == 0:
                                    target_img_url = attachment['backstageImageRenderer']['image']['thumbnails'][-1]['url']
                        except KeyError:
                            pass
                            
                    if not target_img_url:
                        link_gambar = re.findall(r'https://yt3\.ggpht\.com/[a-zA-Z0-9_=-]+', html_text)
                        link_unik = list(set([lk for lk in link_gambar if "=s" in lk or "=w" in lk]))[:4]
                        if indeks_target < len(link_unik):
                            target_img_url = link_unik[indeks_target]

            # Jika sesudah bypass dan fallback tetap kosong murni, baru return eror
            if not target_img_url:
                return jsonify({"status": "gagal", "pesan": "Tautan gambar gagal diekstrak dari parameter maupun scraping."}), 404
                
            # Bersihkan karakter encoding jika ada (seperti &amp; menjadi &)
            if "&amp;" in target_img_url:
                target_img_url = target_img_url.replace("&amp;", "&")

            # Paksa ambil resolusi asli gambar (Ubah parameter ukuran gambar =sX menjadi =s0)
            if "=s" in target_img_url and not "=s0" in target_img_url:
                target_img_url = re.sub(r'=s\d+', '=s0', target_img_url)

            # Eksekusi unduh biner langsung dari CDN Google/YouTube (Super Cepat)
            res_gambar = requests.get(target_img_url, timeout=15, headers={'User-Agent': 'Mozilla/5.0'})
            if res_gambar.status_code != 200:
                return jsonify({"status": "gagal", "pesan": "Gagal mengunduh biner gambar dari server CDN YouTube."}), 400
                
            # Berikan nama file unik .jpg dan simpan
            nama_file_slide = f"youtube_slide_{indeks_target + 1}_{int(time.time())}.jpg"
            jalur_simpan = os.path.join(FOLDER_DOWNLOAD, nama_file_slide)
            
            with open(jalur_simpan, 'wb') as f:
                f.write(res_gambar.content)
                
            return jsonify({"status": "sukses", "nama_file": nama_file_slide})
        
# ==============================================================================
# PLATFORM 2: TIKTOK (TANPA WATERMARK, DENGAN WATERMARK, MP3 AUDIO)
# ==============================================================================
        elif 'tiktok' in url or 'tiktok' in pilihan:
            
            # Pilihan 1: Audio Only (MP3)
            if pilihan == 'tiktok_mp3':
                opsi_mesin.update({
                    'outtmpl': os.path.join(FOLDER_DOWNLOAD, f'tiktok_audio_%(id)s_{int(time.time())}.%(ext)s'),
                    'format': 'bestaudio/best',
                    'postprocessors': [{
                        'key': 'FFmpegExtractAudio',
                        'preferredcodec': 'mp3',
                        'preferredquality': '192',
                    }],
                })
                ekstensi_akhir = 'mp3'
            
            # Pilihan 2: Dengan Watermark (Mengambil format asli bawaan feed/aplikasi)
            elif pilihan == 'tiktok_watermark':
                opsi_mesin.update({
                    'outtmpl': os.path.join(FOLDER_DOWNLOAD, f'tiktok_wm_%(id)s_{int(time.time())}.%(ext)s'),
                    # 'download_with_watermark' memaksa yt-dlp mengambil video original beserta watermark-nya
                    'format': 'download_with_watermark/bestvideo+bestaudio/best',
                    'merge_output_format': 'mp4',
                    'postprocessor_args': {
                        'merger': ['-c:v', 'copy', '-c:a', 'aac']
                    }
                })
                ekstensi_akhir = 'mp4'
                
            # Pilihan 3: Tanpa Watermark (Default / Pilihan 'tiktok_video')
            else:
                opsi_mesin.update({
                    'outtmpl': os.path.join(FOLDER_DOWNLOAD, f'tiktok_nowm_%(id)s_{int(time.time())}.%(ext)s'),
                    # Mengambil direktori stream bersih tanpa logo watermark TikTok
                    'format': 'bestvideo+bestaudio/best',
                    'merge_output_format': 'mp4',
                    'postprocessor_args': {
                        'merger': ['-c:v', 'copy', '-c:a', 'aac']
                    }
                })
                ekstensi_akhir = 'mp4'

# ==============================================================================
# PLATFORM 3: INSTAGRAM (REELS VIDEO, IMAGE SLIDE)
# ==============================================================================
        elif pilihan == 'ig_video':
            opsi_mesin.update({'format': 'best'})
            ekstensi_akhir = 'mp4'

        elif 'ig_slide_' in pilihan or ('slide_' in pilihan and "instagram" in url):
            indeks_target = int(pilihan.split('_')[-1])
            with yt_dlp.YoutubeDL(opsi_mesin) as mesin:
                info_video = mesin.extract_info(url, download=True)
                if 'entries' in info_video and info_video['entries']:
                    entry = info_video['entries'][indeks_target]
                    nama_file_lengkap = mesin.prepare_filename(entry)
                else:
                    nama_file_lengkap = mesin.prepare_filename(info_video)
                
                base, ext = os.path.splitext(nama_file_lengkap)
                if not ext: ext = '.jpg'
                return jsonify({"status": "sukses", "nama_file": os.path.basename(base + ext)})


# ==============================================================================
# JALUR GLOBAL CADANGAN (FALLBACK JIKA ATRIBUT TIDAK SPESIFIK)
# ==============================================================================
        else:
            opsi_mesin.update({'format': 'best'})
            ekstensi_akhir = 'mp4'

# ==============================================================================
# EKSEKUSI ENGINE DOWNLOADER UTAMA (UNTUK FORMAT STANDARD / VIDEO / MP3 REGULER)
# ==============================================================================
        if '_slide_' not in pilihan and pilihan != 'yt_thumb':
            with yt_dlp.YoutubeDL(opsi_mesin) as mesin:
                info_video = mesin.extract_info(url, download=True)
                nama_file_lengkap = mesin.prepare_filename(info_video)
                
                if pilihan == 'mp3_audio':
                    nama_file_lengkap = os.path.splitext(nama_file_lengkap)[0] + '.mp3'
                else:
                    nama_file_lengkap = os.path.splitext(nama_file_lengkap)[0] + f'.{ekstensi_akhir}'
            
            return jsonify({"status": "sukses", "nama_file": os.path.basename(nama_file_lengkap)})

    except Exception as e:
        detail_error = traceback.format_exc()
        platform_terdeteksi = "YouTube" if "youtube" in url else "TikTok" if "tiktok" in url else "Instagram"
        kirim_notifikasi_error(platform_terdeteksi, f"Download ({pilihan})", url, detail_error)
        return jsonify({"status": "gagal", "pesan": f"Gagal mengunduh berkas format: {str(e)}"}), 500
    
# ==============================================================================
# 4. SERVICE UTAMA & ROUTE PENGIRIMAN FILE
# ==============================================================================

def bersihkan_file_lama(folder_target, batas_waktu_menit=10):
    if not os.path.exists(folder_target):
        os.makedirs(folder_target)
        return
    waktu_sekarang = time.time()
    file_yang_ada = glob.glob(os.path.join(folder_target, '*'))
    for lokasi_file in file_yang_ada:
        if os.path.isfile(lokasi_file):
            if (waktu_sekarang - os.path.getctime(lokasi_file)) > (batas_waktu_menit * 60):
                try: os.remove(lokasi_file)
                except: pass

@app.route('/ambil_file/<path:nama_file>')
def ambil_file(nama_file):
    return send_from_directory(FOLDER_DOWNLOAD, nama_file, as_attachment=True)

if __name__ == '__main__':
    if not os.path.exists(FOLDER_DOWNLOAD):
        os.makedirs(FOLDER_DOWNLOAD)
    app.run(debug=True, port=5000)