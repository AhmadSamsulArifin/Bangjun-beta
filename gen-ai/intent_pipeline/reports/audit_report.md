# Laporan Audit Data

## 1. Ukuran, skema, konsistensi clean vs raw
| split | n | kolom | clean==raw (id,pesan,label) |
|---|---|---|---|
| train | 4000 | id,pesan,label,source | True |
| val | 800 | id,pesan,label,source | True |
| test | 1200 | id,pesan,label,source | True |
| test_hard | 100 | id,pesan,label,source | True |

## 2. Kualitas dasar
- train: label tak dikenal={}, pesan kosong=0, id duplikat=0
- val: label tak dikenal={}, pesan kosong=0, id duplikat=0
- test: label tak dikenal={}, pesan kosong=0, id duplikat=0
- test_hard: label tak dikenal={}, pesan kosong=0, id duplikat=0

## 3. Distribusi label
| split | tanya_menu | tanya_toko | ulasan | pesan | lainnya |
|---|---|---|---|---|---|
| train | 880 | 800 | 880 | 640 | 800 |
| val | 176 | 160 | 176 | 128 | 160 |
| test | 240 | 240 | 240 | 240 | 240 |
| test_hard | 20 | 20 | 20 | 20 | 20 |

## 4. Kolom source
- train: {'template': 3960, 'llm': 40}
- val: {'template': 800}
- test: {'template': 1200}
- test_hard: {'llm': 100}

Source per label (train):
- tanya_menu: {'template': 872, 'llm': 8}
- tanya_toko: {'template': 792, 'llm': 8}
- ulasan: {'template': 872, 'llm': 8}
- pesan: {'template': 632, 'llm': 8}
- lainnya: {'template': 792, 'llm': 8}

## 5. Panjang pesan (jumlah kata)
| split | min | median | p95 | p99 | max |
|---|---|---|---|---|---|
| train | 1 | 6.0 | 12 | 15 | 19 |
| val | 2 | 6.0 | 13 | 15 | 19 |
| test | 1 | 7.0 | 12 | 15 | 20 |
| test_hard | 2 | 6.0 | 9 | 10 | 10 |

Median kata per label (train): tanya_menu=7.0, tanya_toko=5.0, ulasan=8.0, pesan=7.0, lainnya=5.0

## 6. Duplikat (setelah normalisasi kasar)
- dalam train: 4 baris duplikat (3996 unik dari 4000)
- dalam val: 0 baris duplikat (800 unik dari 800)
- dalam test: 0 baris duplikat (1200 unik dari 1200)
- dalam test_hard: 0 baris duplikat (100 unik dari 100)

Overlap lintas split (teks identik setelah normalisasi):
- train ∩ val: 1
- train ∩ test: 0
- train ∩ test_hard: 0
- val ∩ test: 0
- val ∩ test_hard: 0
- test ∩ test_hard: 0

Overlap dengan label berbeda: 0

Teks sama dengan label berbeda (seluruh split digabung):
- 0 teks

## 7. Near-duplicate ke train (Jaccard kata >= 0.8)
- val: 227/800 (28.4%)
  - 0.89 | mau kasih masukan porsinya sedikit ga sebanding harga  <->  mau kasih masukan porsinya sedikit ga sebanding harga nih
  - 0.86 | lewat mana kalo dari pasar segiri kah  <->  lewat mana kalo dari pasar segiri
  - 1.0 | kak ada minuman apa aja  <->  ada minuman apa aja kak
  - 0.8 | reservasi buat rame rame bisa kah  <->  reservasi buat rame rame bisa
- test: 1/1200 (0.1%)
  - 1.0 | sip sip  <->  sip
- test_hard: 1/100 (1.0%)
  - 1.0 | ada kartu member ga  <->  kartu member ada ga

## 8. Fitur permukaan yang perlu ditangani normalize()
| pola | train | val | test | test_hard |
|---|---|---|---|---|
| huruf berulang >=3 | 83 | 26 | 25 | 0 |
| URL | 0 | 0 | 0 | 0 |
| telepon | 0 | 0 | 0 | 0 |
| mention @ | 0 | 0 | 0 | 0 |
| emoji/non-BMP | 0 | 0 | 0 | 0 |
| ada huruf kapital | 647 | 103 | 162 | 0 |
| angka | 349 | 62 | 106 | 18 |
| tanda tanya | 995 | 184 | 313 | 8 |
| tanda seru | 151 | 22 | 47 | 0 |
| newline | 0 | 0 | 0 | 0 |
| non-ascii lain | 0 | 0 | 0 | 0 |

## 9. Kata di val/test/test_hard yang tidak ada di train (OOV)
- val: OOV token 124/5439 (2.3%), contoh: buta(2), nungu(2), 46(2), inii(2), okee(2), dog(2), masp(2), buuka(2), nddak(2), satuu(2), keai(2), ank(1), 21(1), hhee(1), nadk(1)
- test: OOV token 2018/8418 (24.0%), contoh: yaa(78), lah(70), nah(51), nanya(46), ditambah(41), numpang(36), feedback(34), sekadar(33), maaf(33), sana(26), sekalian(24), makanan(23), nongol(23), langganan(21), parkir(20)
- test_hard: OOV token 146/637 (22.9%), contoh: deket(4), katsunya(3), dikasih(2), ayamnya(2), bukanya(2), bingung(2), kan(2), masak(2), motor(2), isinya(2), mahal(2), owner(2), wa(1), dibawa(1), dada(1)

## 10. Sampel kasus batas untuk dicek manual

**harga/promo/diskon** — 210 baris, label: {'lainnya': 129, 'ulasan': 76, 'tanya_menu': 5}
- [train/lainnya] ada voucher ga nih?
- [train/lainnya] ada promo buat mahasiswa ga tuh
- [train/ulasan] bg kritik dikit: pelayanannya kurang ramah, kenyang bgt dan murah!
- [train/lainnya] ada diskon ndak
- [train/ulasan] kak kemarin makan di sini, tambahin level pedas ya, harganya murah buat mahasiswa tuh
- [train/lainnya] ada promo buat mahasiswa ga kah?

**grab/gofood/delivery** — 65 baris, label: {'lainnya': 61, 'ulasan': 4}
- [train/lainnya] harga di grabfood kok bedda
- [train/lainnya] pesanan grabfood sy sampe mana?
- [train/lainnya] pesanan grabfood sy sampai mana bang
- [train/lainnya] harga di grabfood kok beda
- [train/lainnya] pesanan grabfood saya sampe mana
- [train/lainnya] driver grab belum datang dong

**pembayaran** — 1 baris, label: {'ulasan': 1}
- [test_hard/ulasan] harganya naik kah? kok bayarnya jadi lebih mahal

**marah/keluhan pesanan** — 274 baris, label: {'ulasan': 166, 'lainnya': 41, 'tanya_toko': 48, 'tanya_menu': 8, 'pesan': 11}
- [train/ulasan] bang bang, nunggu lama bgt terus rasanya hambar dong
- [train/ulasan] kritik dikit: pesanan sy salah, saran buat bang jun, bikin menu kopi
- [train/ulasan] bg bang, nunggu lama banget, tapi tambahin level pedas ya
- [train/ulasan] bg porsinya sedikit ndak sebanding harga, pesanan sy salah.
- [train/lainnya] selamat siang?
- [train/tanya_toko] bg alamatnya dimana ya kah

**multi-intent (koma + ?)** — 171 baris, label: {'tanya_toko': 57, 'pesan': 59, 'tanya_menu': 55}
- [train/tanya_toko] btw, ada tempat duduk di luar ga kak?
- [train/pesan] kemarin makan di sini enak banget, mau psn nasi kotak buat kumpul kelas?
- [train/pesan] halo tadi udah mampir, makasih ya, pesan lewat mana?
- [train/tanya_toko] oh iya, ada meja yg luas buat rame-rame ga ae?
- [train/tanya_toko] kemarin makan di sini enak banget, alamatnya dimana ya dong?
- [train/pesan] btw, order pok-pok dua porsi?

**reservasi/jumlah banyak** — 314 baris, label: {'pesan': 194, 'ulasan': 88, 'tanya_toko': 32}
- [train/pesan] mau bookig meja buat 3 orang
- [train/ulasan] min rasanya hambar, tapi tolong tambahin meja nih
- [train/pesan] mau psn 100 porsi buat acara himpunan
- [train/tanya_toko] oh iya, ada meja yg luas buat rame-rame ga
- [train/tanya_toko] oh iya, ada meja yg luas buat rame-rame ga ae?
- [train/tanya_toko] ada meja yg las buat rame-rame ga nih

## 11. Sampel acak test_hard per label
- [tanya_menu/llm] pokpok bisa dibungkus ga, mau dibawa ke kos
- [tanya_menu/llm] ayamnya pake dada atau paha
- [tanya_menu/llm] harga katsu 15 itu udah sama nasi?
- [tanya_menu/llm] enakan saos apa sih buat pokpok, bingung
- [tanya_menu/llm] bang bisa minta katsunya potong kecil2 ga
- [tanya_toko/llm] buka jam berapa senin
- [tanya_toko/llm] jumat bukanya jam berapa, mau sekalian abis jumatan
- [tanya_toko/llm] tolong share loc nya
- [tanya_toko/llm] ada colokan buat ngecas laptop ga, mau ngerjain skripsi
- [tanya_toko/llm] wifi nya kenceng ga
- [ulasan/llm] tadi dikasih saos yg salah, minta mentai dikasih barbeque
- [ulasan/llm] saran aja bang, tambahin menu minuman dingin
- [ulasan/llm] kok lama banget sih pesanan ga dtg2
- [ulasan/llm] porsinya makin dikit ya sekarang
- [ulasan/llm] pokpoknya keras bgt kyk kelamaan digoreng
- [pesan/llm] mie bangjades 2 ya bang
- [pesan/llm] reservasi mejanya lewat wa aja kah
- [pesan/llm] saya pesan satu mix platter
- [pesan/llm] mau pesan tapi bingung caranya
- [pesan/llm] aku mau nasi goreng sosis 1 sama telur dadar
- [lainnya/llm] bantu kerjain tugas struktur data dong
- [lainnya/llm] cuaca di samarinda lagi hujan terus ya
- [lainnya/llm] ada kos kosan kosong deket sini
- [lainnya/llm] bang jun lagi di mana sekarang
- [lainnya/llm] mau kerja sama endorse instagram