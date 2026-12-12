# Ringkasan prepare_data

- train: duplikat dalam split dibuang = 219
- val: duplikat dalam split dibuang = 10
- test: duplikat dalam split dibuang = 34
- test_hard: duplikat dalam split dibuang = 0
- train: bocor ke split lain dibuang = 60
- val: bocor ke split lain dibuang = 1
- test: bocor ke split lain dibuang = 0
- test_hard: bocor ke split lain dibuang = 0
- train: baris yang kena guard (kosong/hanya emoji) = 0
- val: baris yang kena guard (kosong/hanya emoji) = 0
- test: baris yang kena guard (kosong/hanya emoji) = 0
- test_hard: baris yang kena guard (kosong/hanya emoji) = 0

## Dampak normalisasi
- train: 2428/3721 baris berubah
- val: 556/789 baris berubah
- test: 791/1166 baris berubah
- test_hard: 54/100 baris berubah
- OOV val (setelah norm): 87/5377 = 1.6%; teratas: buta(2), nungu(2), 46(2), masp(2), keai(2), sedikit!(1), harga!(1), ank(1), 21(1), hhee(1), nadk(1), algoritma?(1)
- OOV test (setelah norm): 1910/8203 = 23.3%; teratas: lah(48), nanya(46), ditambah(40), numpang(36), nah(36), feedback(34), sekadar(33), maaf(33), sekalian(23), makanan(23), nongol(23), langganan(21)
- OOV test_hard (setelah norm): 137/642 = 21.3%; teratas: katsunya(3), dikasih(2), ayamnya(2), bukanya(2), bingung(2), kan?(2), kecil(2), masak(2), motor(2), isinya(2), mahal(2), owner(2)

## Distribusi label akhir
| split | tanya_menu | tanya_toko | ulasan | pesan | lainnya | total |
|---|---|---|---|---|---|---|
| train | 844 | 722 | 857 | 600 | 698 | 3721 |
| val | 174 | 158 | 176 | 125 | 156 | 789 |
| test | 235 | 234 | 239 | 234 | 224 | 1166 |
| test_hard | 20 | 20 | 20 | 20 | 20 | 100 |

## Contoh baris yang berubah (train)
- `btw, ada tempat duduk di luar ga kak?` → `btw ada tempat duduk di luar ga kak?`
- `kak admin udah sering beli di sin,i minta link google maps nya` → `kak admin udah sering beli di sin i minta link google maps nya`
- `Halo tempatnya ber-ac ga` → `halo tempatnya ber ac ga`
- `Chicken pokpok saos mentai atau sambal matah enakan mana kak` → `chicken pokpok saos mentai atau sambal matah enakan mana kak`
- `skor borneo fc semalam brp kak` → `skor borneo fc semalam berapa kak`
- `mau kasih masukan, enak banget mie goreng telur nya` → `mau kasih masukan enak banget mie goreng telur nya`
- `halo bang, ada minuman apa ae bang` → `halo bang ada minuman apa ae bang`
- `bang tadi udah mampir, makasih ya, ada nasi goreng apa aja dong` → `bang tadi udah mampir makasih ya ada nasi goreng apa aja dong`
- `Min nasi goreng sosis saos mentai atau keju enakan mana?` → `min nasi goreng sosis saos mentai atau keju enakan mana?`
- `masih buka ga jam setengah 8??` → `masih buka ga jam setengah 8?`
- `Mau kirim proposal sponsor kah?` → `mau kirim proposal sponsor kah?`
- `Ada wifi kada kah` → `ada wifi ga kah`
- `kemarin makan di sini, saosnya pelit bgt!` → `kemarin makan di sini saosnya pelit banget!`
- `bang jun nasgor kampug pedas ndak` → `bangjun nasi goreng kampug pedas ga`
- `bang bang, nunggu lama bgt terus rasanya hambar dong` → `bang bang nunggu lama banget terus rasanya hambar dong`
- `kak admin tempatnya ber-AC ndak` → `kak admin tempatnya ber ac ga`
- `Sip hehee` → `sip hehee`
- `kritik dikit: pesanan sy salah, saran buat bang jun, bikin menu kopi` → `kritik sedikit pesanan saya salah saran buat bangjun bikin menu kopi`
- `bg bang, nunggu lama banget, tapi tambahin level pedas ya` → `bang bang nunggu lama banget tapi tambahin level pedas ya`
- `mau bookig meja buat 3 orang` → `mau reservasi meja buat 3 orang`
- `halo bs tambah telur mata sapi di nasi goreng pokpok` → `halo bisa tambah telur mata sapi di nasi goreng pokpok`
- `bang nasi goreng katsu bisa pake saos barbeque ndak?` → `bang nasi goreng katsu bisa pakai saos barbeque ga?`
- `bang jun nugget pake nasi ga` → `bangjun nugget pakai nasi ga`
- `kemarin makan di sini enak banget, mau psn nasi kotak buat kumpul kelas?` → `kemarin makan di sini enak banget mau pesan nasi kotak buat kumpul kelas?`
- `bang mie goreng telur pedas ndak?` → `bang mie goreng telur pedas ga?`