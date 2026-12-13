# IM-Track
Aplikasi web logistik internal In-Mart untuk Staf Pengadaan HO dan Admin Gudang:
stok riil dan nomor rak, permintaan barang dengan tiket otomatis, serta pelacakan status pesanan.

## Teknologi
Python 3.10+, Flask, SQLite

## Cara Menjalankan
```bash
python -m venv .venv
.venv\Scripts\activate        # Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
python app.py
```
Buka http://127.0.0.1:5050 di browser.

## Akun Demo (password: `password`)
| ID | Role |
|----|------|
| HO-0017 | Staf Pengadaan HO |
| ADM-0003 | Admin Gudang |

## Fitur
- **Staf HO:** login berbasis peran, katalog barang, keranjang dan form permintaan (validasi stok), tiket otomatis, pelacakan status 4 tahap, Pesanan Saya.
- **Admin Gudang:** dashboard pesanan masuk, detail pesanan dan update status, kelola stok dan nomor rak.

## Belum Diimplementasikan
Notifikasi email/WhatsApp, persetujuan SPV, dan audit trail perubahan stok.

## Alur Pengembangan (Git)
- `sprint-1-alur-inti`: implementasi alur utama, sudah di-merge ke `main` melalui Pull Request #1.
