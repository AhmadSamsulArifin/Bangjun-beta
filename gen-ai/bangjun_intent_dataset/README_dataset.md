# Dataset Intent Sintetis Kedai Bangjun

Dibuat oleh `generate_dataset.py` (seed 42, bisa diulang). **Semua data dibuat tim/alat, bukan pesan pelanggan asli.** Cantumkan ini di README utama.

## File
| File | Isi | Ukuran |
|---|---|---|
| `data/train.csv` | Train (pool template A + 40 tulisan tangan) | 4.000 |
| `data/val.csv` | Validasi (pool template A, tidak ada baris yang sama dengan train) | 800 |
| `data/test.csv` | Test in-distribution (pool template B, frame kalimat berbeda dari train) | 1.200 (240/kelas) |
| `data/test_hard.csv` | Test sulit: multi-intent, singkatan, typo, hard negative | 100 (target 250) |
| `data/clean/*.csv` | Versi `id,pesan,label` untuk tim Data Science | sama |
| `knowledge_base/` | `menu.csv`, `saos.csv`, `info_kedai.json`, `faq.csv` untuk RAG | |

Kolom `source`: `template` (generator) atau `llm` (ditulis AI). Isi `manual` untuk yang ditulis anggota tim.

## Aturan label
| Label | Isi |
|---|---|
| `tanya_menu` | Deskripsi, rasa, **harga menu**, isi, porsi, saos, takeaway, kustom (mis. tidak pedas), ketersediaan menu |
| `tanya_toko` | Jam buka, buka sekarang atau tidak, lokasi, alamat, patokan, link maps, fasilitas fisik (parkir, wifi, colokan, toilet, musholla, AC, tempat duduk) |
| `ulasan` | Pujian, keluhan, saran, kritik. Keluhan bernada marah soal pesanan (lama, salah, dingin) masuk sini |
| `pesan` | Mau memesan menu, reservasi meja, pesanan jumlah banyak, tanya cara/link memesan |
| `lainnya` | Di luar semua di atas: topik lain, sapaan/basa-basi, dan hal dekat kedai tapi di luar cakupan (pesanan/harga GrabFood, diskon/promo, lowongan, kerja sama) |

Multi-intent: label ditentukan bagian yang meminta jawaban atau tindakan ("katsunya enak, bisa takeaway ga?" = `tanya_menu`).

## Belum diputuskan (tidak dimasukkan ke dataset)
Metode pembayaran, antar/delivery, dan komplain bernada pertanyaan. Putuskan labelnya lalu tambahkan ke test_hard.

## Yang perlu ditinjau manusia
1. Deskripsi menu & saos masih **draft** (kolom `status_deskripsi`); ganti `draft` jadi `final` setelah dicek owner.
2. Placeholder di `info_kedai.json` (patokan, link maps, link pemesanan, fasilitas) dan `faq.csv`.
3. Gaya bahasa Kaltim (kada, handak, pian, ae, pang, banar) adalah perkiraan AI. Validasi 100-200 baris.
4. test_hard baru 100 baris dan semuanya ditulis AI. Tambahkan minimal 150 baris tulisan tim (`source=manual`).
