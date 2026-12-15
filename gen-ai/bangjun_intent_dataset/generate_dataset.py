#!/usr/bin/env python3
"""Generator dataset intent sintetis Kedai Bangjun.

Pool "A" (frame kalimat + opener + suffix) dipakai untuk train & val.
Pool "B" (frame kalimat berbeda) dipakai untuk test, supaya skor test tidak
sekadar mengukur kemampuan menghafal template train.
Test hard ditulis terpisah (HARD) dan tidak memakai template.

Jalankan: python generate_dataset.py
Output  : data/{train,val,test,test_hard}.csv  (id,pesan,label,source)
          data/clean/*.csv                     (id,pesan,label)
"""
import csv
import random
import re
from collections import Counter
from pathlib import Path

SEED = 42
BASE = Path(__file__).resolve().parent
DATA = BASE / "data"
LABELS = ["tanya_menu", "tanya_toko", "ulasan", "pesan", "lainnya"]

TARGET = {
    "train": {"tanya_menu": 880, "tanya_toko": 800, "ulasan": 880, "pesan": 640, "lainnya": 800},
    "val": {"tanya_menu": 176, "tanya_toko": 160, "ulasan": 176, "pesan": 128, "lainnya": 160},
    "test": {k: 240 for k in LABELS},
}

# ----------------------------------------------------------------- slot values
MENU = ["katsu", "chicken katsu", "ayam katsu", "pokpok", "pok pok", "pok-pok", "ayam pokpok",
        "chicken pokpok", "nasi goreng kampung", "nasgor kampung", "nasi goreng sosis",
        "nasgor sosis", "nasi goreng gila", "nasgor gila", "nasi goreng belacan",
        "nasgor belacan", "nasi goreng katsu", "nasgor katsu", "nasi goreng katsu telur",
        "nasi goreng pokpok", "nasgor pokpok", "nasi goreng pokpok telur", "mie goreng katsu",
        "mie goreng pokpok", "mie goreng telur", "mie goreng nyemek", "mie nyemek", "nugget",
        "mix platter", "kentang goreng", "mie bangjades", "nasi goreng", "mie goreng",
        "nasi goreng telur orak arik"]
SAUCE = ["lada hitam", "barbeque", "bbq", "sambal matah", "keju", "padang", "mentai", "teriyaki",
         "gojuchang", "salted egg", "mayo", "kari"]
EXTRA = ["telur mata sapi", "telur dadar", "ekstra nasi", "ekstra saus", "nugget", "kentang goreng"]
DAYS = ["senin", "selasa", "rabu", "kamis", "jumat", "sabtu", "minggu"]
NUMS = ["1", "2", "3", "4", "5", "satu", "dua", "tiga"]
LM = ["unmul", "umkt", "jl pramuka", "big mall", "citra niaga", "gor segiri", "pasar segiri"]
EVENT = ["himpunan", "ulang tahun", "rapat", "arisan", "kumpul kelas", "buka puasa", "syukuran",
         "kepanitiaan"]
JAM = ["7 malam", "12 siang", "jam 5", "19.00", "jam 1 siang", "18.30", "setengah 8"]
BAHAN = ["bawang goreng", "sayur", "timun", "kecap", "sambal"]
KOTA = ["samarinda", "balikpapan", "jakarta", "bandung", "bontang"]
TOKOH = ["presiden indonesia", "gubernur kaltim", "rektor unmul", "pelatih timnas", "wali kota samarinda"]
TECH = ["machine learning", "blockchain", "inflasi", "fotosintesis", "kriptografi", "gravitasi"]
MK = ["statistika", "basis data", "algoritma", "kalkulus", "bahasa inggris", "struktur data"]
TIM = ["persib", "timnas", "borneo fc", "real madrid", "persija"]
HIB = ["film", "anime", "lagu", "novel", "drakor", "kosan"]
BARANG = ["bensin", "emas", "dolar", "tiket pesawat", "paket data"]
JADWAL = ["kuliah", "ujian", "kapal ke balikpapan", "bus damri", "wisuda"]
BHS = ["jawa", "inggris", "korea", "jepang", "banjar"]
SOFT = ["python", "windows", "vscode", "zoom", "word"]
RESEP = ["rendang", "bolu", "nasi kuning", "soto banjar", "pempek", "kue lapis"]
EXTRA_MENU = ["menu sayur", "minuman dingin", "dessert", "ayam geprek", "nasi uduk", "es teh", "kopi"]


def slots(rng):
    m, m2 = rng.sample(MENU, 2)
    s, s2 = rng.sample(SAUCE, 2)
    return dict(
        m=m, m2=m2, s=s, s2=s2, h=rng.choice(DAYS), n=rng.choice(NUMS), big=rng.choice([20, 25, 30, 40, 50, 60, 100]),
        jam=rng.choice(JAM), x=rng.choice(EXTRA), x2=rng.choice(EXTRA_MENU), lm=rng.choice(LM), event=rng.choice(EVENT),
        p=rng.choice([10, 15, 20, 25]), bahan=rng.choice(BAHAN), kota=rng.choice(KOTA), tokoh=rng.choice(TOKOH),
        tech=rng.choice(TECH), mk=rng.choice(MK), tim=rng.choice(TIM), hib=rng.choice(HIB), barang=rng.choice(BARANG),
        jadwal=rng.choice(JADWAL), bhs=rng.choice(BHS), soft=rng.choice(SOFT), resep=rng.choice(RESEP),
        a=rng.randint(11, 99), b=rng.randint(11, 99),
    )


# ---------------------------------------------------------------------- frames
FRAMES = {
    "tanya_menu": {
        "A": [
            "{m} itu apa sih", "{m} harganya berapa", "berapa harga {m}", "{m} pedas ndak", "bisa bungkus {m} ga",
            "{m} bisa pake saos {s} ga", "bisa minta {m} ga pedas", "isi {m} apa aja", "ada saos apa aja",
            "porsi {m} banyak ga", "saos {s} rasanya gimana", "bisa ganti saos {s} ga", "{m} sama {m2} bedanya apa",
            "ada menu yg harganya dibawah {p} ribu ga", "bisa tambah {x} di {m}", "menu paling laris apa",
            "ada minuman apa aja", "{x} harganya berapa", "ada nasi goreng apa aja", "{m} pake nasi ga",
            "{m} bisa dibungkus ga, nasinya dipisah", "rekomendasi menu yang ga pedes dong", "mau tanya {m} itu yang mana",
            "{m} saos {s} atau {s2} enakan mana", "saos kari itu pedas ga", "ada menu vegetarian ga",
            "ukuran {m} segede apa", "level pedas {m} berapa", "bisa request {m} tanpa {bahan}",
            "{m} ada isian apa aja", "bisa takeaway ga {m}",
        ],
        "B": [
            "kalo {m} tuh rasanya kayak gimana ya", "boleh tau harga {m}?", "{m} berapaan", "{m} porsinya cukup buat satu orang ga",
            "{m} dibungkus bisa ga", "kalau {m} dimasak ga pedas bisa nggak", "{x} nambah berapa", "saos {s} manis atau pedas",
            "yang paling enak di sini apa", "menu apa yg cocok buat yg ga suka pedes", "ada pilihan saos selain {s} ga",
            "bisa campur dua saos di {m}", "{m} ayamnya potongan gede atau kecil", "pengen yg murmer, ada apa aja",
            "buat makan sendirian enaknya {m} atau {m2}", "list menu sama harganya dong", "{m} itu kering atau berkuah",
            "bisa pake telur ga {m}", "{m} ready ga hari ini", "boleh minta sambalnya dipisah ga", "ini {m} dikasih nasi ga sekalian",
            "kalo mau yg gurih rekomendasinya apa", "{m} pake apa aja sih isinya", "ada porsi jumbo ga", "harga {m} udah sama nasi belum",
            "bisa nggak {m} dibawa pulang", "{m} itu apaan", "{s} sama {s2} bedanya apa", "kalau minta ekstra saos kena berapa",
            "ada yang sepuluh ribuan ga",
        ],
    },
    "tanya_toko": {
        "A": [
            "buka jam berapa", "tutup jam berapa", "hari {h} buka ga", "hari {h} buka sampe jam berapa", "sekarang buka ga",
            "lokasinya dimana", "alamatnya dimana ya", "patokannya apa", "minta link google maps nya", "ada parkiran ga",
            "ada wifi ga", "ada colokan ga", "ada toilet ga", "ada musholla ga", "tempatnya ber-AC ga", "libur hari apa",
            "jam operasional hari {h} gimana", "dari {lm} ke kedai jauh ga", "lewat mana kalo dari {lm}",
            "ada tempat duduk di luar ga", "bisa makan di tempat ga", "kedainya di jalan apa", "ada cabang lain ga",
            "ada meja yg luas buat rame-rame ga", "kedai bangjun dimana sih", "buka tiap hari ga", "{h} libur ga",
            "masih buka ga jam {jam}",
        ],
        "B": [
            "kedainya buka dari jam berapa sampe jam berapa kah", "udah tutup belum", "{h} tutupnya jam berapa", "share lokasi dong",
            "kirim pin lokasinya", "deket mana ya kedainya", "masuk gang apa", "ada patokan yg gampang dicari ga",
            "link maps nya ada ga", "parkir motor muat banyak ga", "parkir mobil bisa ga", "di sana ada wifi nya ga",
            "tempatnya nyaman buat ngerjain tugas ga", "kalo malam minggu buka sampe jam berapa", "{h} jam berapa bukanya",
            "ada kipas atau ac di dalam", "jam kerja kedai gimana", "dari {lm} berapa menit ke sana", "buka pas tanggal merah ga",
            "toiletnya ada", "tempat sholat ada ga", "kedai sebelah mana ya, di temindung", "alamat lengkapnya apa",
            "masih di belatuk kah kedainya", "lagi buka ga", "alamat kedai tolong", "buka jam {jam} bisa ga",
            "kalau dari {lm} naik apa ke sana", "tempat nongkrongnya luas ga",
        ],
    },
    "pesan": {
        "A": [
            "mau pesan {m}", "pesan {m} {n} ya", "order {m} {n} porsi", "mau pesen {m} sama {m2}", "gimana cara pesannya",
            "bisa reservasi meja ga", "mau booking meja buat {n} orang", "mau pesan {big} porsi buat acara {event}",
            "pesan lewat mana", "link pemesanannya mana", "bisa pre order {m} ga", "bisa pesan buat jam {jam} ga",
            "{m} satu ya", "aku mau {m} {n} sama {x}", "reservasi buat rame-rame bisa", "mau pesan nasi kotak buat {event}",
            "mau pesan {m} pake saos {s}", "boleh order dulu {m}, ntar diambil jam {jam}", "bisa pesan catering ga",
            "mau pesan banyak buat kegiatan {event}",
        ],
        "B": [
            "pesenin {m} dong", "saya order {m} {n}", "{n} {m} yaa", "mau beli {m} {n} porsi", "gimana ya caranya mesen dari hp",
            "booking tempat buat {n} orang jam {jam} bisa", "mau pesan buat acara {event}, jumlahnya {big} porsi",
            "kasih link buat order dong", "bisa dipesan dulu sebelum datang ga", "minta nomor wa buat reservasi",
            "mau pesan {m} dibungkus {n}", "aku pesan {m} sama {x} ya", "mau ambil pesanan {m} jam {jam}",
            "reservasi meja bisa lewat mana", "mau nempah makanan buat {event}", "bisa pesan {big} bungkus {m} buat besok ga",
            "order dong {m}", "ada nomor yg bisa dihubungi buat pesan banyak", "saya mau pesen", "mau pesan {m} {n} sama {m2} {n}",
        ],
    },
}

OPEN = {
    "A": ["bang", "kak", "min", "permisi", "halo kak", "misi bang", "bg", "kak admin", "halo", "bang jun"],
    "B": ["maaf kak", "hai bang", "pagi kak", "siang bang", "numpang tanya bang", "assalamualaikum", "mau nanya dong",
          "kak,", "admin,", "selamat malam,"],
}
SUFF = {
    "A": ["ya", "kak", "dong", "nih", "ae", "kah", "bang", "deh", "tuh"],
    "B": ["yaa", "pang", "lah", "sih", "min", "makasih", "ya kak", "bang jun", "nah"],
}
PRE = {  # prefix pujian/sapaan untuk pesan multi-intent (label = bagian yang meminta jawaban)
    "A": ["kemarin makan di sini enak banget,", "tadi udah mampir, makasih ya,", "udah sering beli di sini,",
          "halo bang,", "btw,", "oh iya,", "enak banget kemarin,"],
    "B": ["kemarin mampir sama temen, rasanya mantap,", "pelayanannya oke kemarin,", "langganan di sini nih,",
          "terima kasih bang kemarin,", "hai kak,", "eh btw,", "sekalian nanya,"],
}

ULAS = {
    "A": {
        "pos": ["{m} nya enak banget", "enak banget {m} nya", "porsinya pas banget", "pelayanannya ramah", "tempatnya nyaman",
                "saos {s} nya mantap", "harganya murah buat mahasiswa", "kenyang banget dan murah", "makasih bang, makanannya enak",
                "rasanya konsisten tiap beli", "cepet banget masaknya", "{m} favorit saya di sini", "recommended deh buat anak kos"],
        "neg": ["makanannya dingin pas sampe", "pesanan saya salah", "nunggu lama banget", "{m} nya kurang matang", "nasinya keras",
                "porsinya sedikit ga sebanding harga", "rasanya hambar", "kemasinan banget", "pelayanannya kurang ramah",
                "pesanan ga datang datang", "tempatnya kurang bersih", "saosnya pelit banget", "kecewa banget sama {m} nya",
                "{m} nya kebanyakan minyak", "udah nunggu 30 menit ga ada kabar", "mejanya kotor"],
        "sar": ["sebaiknya tambah menu {x2}", "tolong tambah parkiran", "saran aja, buka lebih malam", "mending harganya diturunin dikit",
                "buka cabang di dekat kampus dong", "tambahin level pedas ya", "tolong tambahin meja", "tambah pilihan minuman dong",
                "saran buat bang jun, bikin menu {x2}"],
        "wrap": ["{c}", "{c}", "{c}", "kritik dikit: {c}", "saran: {c}", "mau kasih masukan, {c}", "kemarin makan di sini, {c}", "bang, {c}"],
    },
    "B": {
        "pos": ["asli {m} nya juara", "puas banget makan {m}", "porsinya royal", "abangnya baik banget", "suasananya adem",
                "saos {s} nya pas di lidah", "murah meriah buat kantong mahasiswa", "makasih, perut kenyang hati senang",
                "rasanya ga pernah mengecewakan", "masaknya cepat banget", "pokoknya {m} wajib coba", "bakal balik lagi ke sini",
                "mantap jiwa {m} nya"],
        "neg": ["makanannya udah dingin waktu dateng", "pesenan saya ketuker", "lama banget keluarnya", "{m} nya masih mentah",
                "nasinya terlalu lembek", "porsi segini kemahalan", "rasanya aneh ga enak", "keasinan parah", "pelayannya jutek",
                "pesanan ga nongol nongol", "lantai dan meja kurang bersih", "saosnya sedikit banget", "nyesel beli {m}",
                "{m} nya terlalu berminyak", "udah setengah jam belum diantar juga", "ada rambut di makanan saya"],
        "sar": ["mungkin bisa ditambah menu {x2}", "tolong lebarin tempat parkirnya", "usul, jam buka dipanjangin", "harganya bisa lebih murah ga, usul aja",
                "bikin cabang di sekitar kampus dong", "pilihan pedasnya ditambah ya", "kursinya kurang, tolong ditambah",
                "minuman pilihan ditambah dong", "masukan buat bang jun, tambah menu {x2}"],
        "wrap": ["{c}", "{c}", "{c}", "feedback: {c}", "masukan: {c}", "sekadar info, {c}", "tadi siang makan di sini, {c}", "kak, {c}"],
    },
}
LAIN = {
    "A": {
        "off": ["cuaca di {kota} hari ini gimana", "siapa {tokoh} sekarang", "cara bikin {resep} gimana", "{tech} itu apa sih",
                "tolong bantu kerjain tugas {mk}", "skor {tim} semalam berapa", "rekomendasi {hib} bagus dong", "harga {barang} hari ini berapa",
                "jadwal {jadwal} kapan", "{a} x {b} berapa", "terjemahin ke bahasa {bhs} dong", "ada info {hib} murah ga"],
        "greet": ["halo", "p", "pagi", "assalamualaikum", "permisi", "makasih ya", "terima kasih bang", "oke siap", "oke deh", "sip",
                  "hehe", "ok", "tes", "hai kak", "selamat siang", "salam kenal", "iya kak"],
        "near": ["pesanan grabfood saya sampai mana", "harga di grabfood kok beda", "driver grab belum datang", "ada diskon ga",
                 "ada promo buat mahasiswa ga", "ada voucher ga", "buka lowongan kerja ga", "mau melamar kerja", "bisa kerja sama endorse ga",
                 "mau jadi supplier ayam", "bisa ngutang dulu ga", "kartu member ada ga", "mau kirim proposal sponsor", "ada promo {p} ribu dapet 2 ga"],
    },
    "B": {
        "off": ["lagi hujan ga di {kota}", "{tokoh} namanya siapa", "resep {resep} dong", "jelasin {tech} dong", "bantuin skripsi {mk} bisa ga",
                "hasil pertandingan {tim} gimana", "ceritain lelucon dong", "kamu dibuat siapa", "ngerti bahasa {bhs} ga",
                "cara install {soft} gimana", "{a} + {b} hasilnya berapa", "kapan {jadwal} dimulai"],
        "greet": ["hai", "hallo", "selamat pagi", "siang kak", "malam", "oke makasih banyak", "sip sip", "terima kasih infonya", "wkwkwk",
                  "iya bang", "udah dulu ya", "bye", "thanks", "halo min", "baik kak", "assalamualaikum kak"],
        "near": ["status pesanan di grabfood gimana", "kok harga di aplikasi grab lebih mahal", "ada potongan harga ga", "ada program diskon mahasiswa",
                 "bisa kasih promo ga", "lagi nyari kerja sampingan, ada slot ga", "ada lowongan jadi kasir", "mau ajak kolab konten",
                 "mau jadi reseller", "ada kasbon ga", "ada kartu langganan ga", "mau ajukan kerja sama sponsor acara", "ada paket promo buat kampus ga"],
    },
}

# ------------------------------------------------------------- noise / style
ABBR = {"yang": "yg", "tidak": "gak", "nggak": "ga", "berapa": "brp", "sama": "sm", "dengan": "dgn", "bisa": "bs", "banget": "bgt",
        "kalau": "kalo", "sudah": "udah", "belum": "blm", "tapi": "tp", "gimana": "gmn", "untuk": "buat", "kenapa": "knp",
        "pesan": "psn", "pakai": "pake", "sampai": "sampe", "lebih": "lbh", "kamu": "km", "saya": "sy", "aku": "aq", "makasih": "mksh"}
DIALEK = {"ga": ["ndak", "kada"], "nggak": ["ndak", "kada"], "gak": ["ndak", "kada"], "tidak": ["ndak"], "juga": ["jua"],
          "banget": ["banar"], "mau": ["handak"], "kamu": ["pian"], "aja": ["ae"], "sih": ["pang"]}


def typo(w, rng):
    if len(w) < 4:
        return w
    i = rng.randrange(1, len(w) - 1)
    k = rng.random()
    if k < 0.4:
        return w[:i] + w[i + 1:]
    if k < 0.7:
        return w[:i] + w[i + 1] + w[i] + w[i + 2:]
    return w[:i] + w[i] + w[i:]


def style(t, pool, intent, rng):
    toks = t.split()
    if rng.random() < 0.30:
        toks = [rng.choice(DIALEK[w]) if w in DIALEK and rng.random() < 0.7 else w for w in toks]
    if rng.random() < 0.45:
        toks = [ABBR[w] if w in ABBR and rng.random() < 0.6 else w for w in toks]
    if rng.random() < 0.15:
        i = rng.randrange(len(toks))
        toks[i] = typo(toks[i], rng)
    if rng.random() < 0.08:
        i = rng.randrange(len(toks))
        if len(toks[i]) >= 3 and toks[i][-1] in "aiueo":
            toks[i] += toks[i][-1] * rng.randint(1, 2)
    t = " ".join(toks)
    if intent != "lainnya" and rng.random() < 0.35:
        t = rng.choice(OPEN[pool]) + " " + t
    if rng.random() < 0.40:
        t = t + " " + rng.choice(SUFF[pool])
    r = rng.random()
    if intent == "ulasan":
        t += "." if r < 0.15 else "!" if r < 0.25 else ""
    else:
        t += "?" if r < 0.28 else "??" if r < 0.31 else "!" if r < 0.33 else ""
    if rng.random() < 0.15:
        t = t.capitalize()
    return t


def norm(t):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", t.lower())).strip()


def make(intent, pool, rng):
    S = slots(rng)
    if intent == "ulasan":
        U = ULAS[pool]
        kind = rng.choices(["pos", "neg", "sar"], [0.30, 0.45, 0.25])[0]
        c = rng.choice(U[kind]).format(**S)
        if rng.random() < 0.35:
            c2 = rng.choice(U[rng.choice(["pos", "neg", "sar"])]).format(**S)
            if c2 != c:
                c = c + rng.choice([", ", ", tapi ", " terus "]) + c2
        return rng.choice(U["wrap"]).format(c=c)
    if intent == "lainnya":
        L = LAIN[pool]
        kind = rng.choices(["off", "greet", "near"], [0.40, 0.25, 0.35])[0]
        if kind == "greet":
            g = rng.choice(L["greet"])
            return g + (" " + rng.choice(L["greet"]) if rng.random() < 0.25 else "")
        return rng.choice(L[kind]).format(**S)
    t = rng.choice(FRAMES[intent][pool]).format(**S)
    if rng.random() < 0.10:
        t = rng.choice(PRE[pool]) + " " + t
    return t


def gen(intent, pool, n, rng, seen):
    out, tries = [], 0
    while len(out) < n and tries < n * 400:
        tries += 1
        t = style(make(intent, pool, rng), pool, intent, rng)
        k = norm(t)
        if not k or k in seen:
            continue
        seen.add(k)
        out.append(t)
    if len(out) < n:
        print(f"[WARN] {intent}/{pool}: hanya {len(out)} dari {n} unik")
    return out


# ------------------------------------------- tulisan tangan (source = llm)
SEED_TRAIN = {
    "tanya_menu": ["katsu yang saos kari ada ga kak", "nasi goreng sosis pedas ga ya", "bang nugget 10 ribu isi berapa",
                   "mau tanya mie goreng nyemek itu kayak gimana", "ekstra saos berapa harganya", "pokpok saos salted egg enak ga",
                   "bisa ga nasi goreng belacan dikurangin pedasnya", "ada telur mata sapi ga buat tambahan"],
    "tanya_toko": ["kedainya buka hari minggu ga", "jam berapa tutup hari ini kak", "lokasinya di temindung ya?", "parkiran luas ga",
                   "bisa minta shareloc", "kedai buka sampe malam ga", "alamat lengkapnya dimana kah", "ada tempat duduk indoor?"],
    "ulasan": ["katsu mentai nya juara bang", "pesanan lama banget, udah 40 menit", "tolong tambah pilihan minuman ya", "nasinya agak keras tadi",
               "pelayanannya cepat dan ramah", "porsinya kurang banyak buat harga segitu", "kritik: area makan agak panas", "mantap, harga mahasiswa banget"],
    "pesan": ["mau pesan nasi goreng gila 1", "bisa reservasi buat 8 orang", "pesan katsu keju 2 porsi ya", "order pokpok barbeque satu",
              "mau pesan banyak buat acara kelas", "booking meja sabtu malam bisa", "gimana cara pesan lewat web", "tolong pesenin mix platter 1"],
    "lainnya": ["halo", "makasih ya bang", "cuaca lagi panas banget ya", "ada lowongan kerja ga", "pesanan grabfood saya mana",
                "kamu bot ya", "siapa rektor unmul sekarang", "ada diskon ga"],
}
HARD = {
    "tanya_menu": ["katsunya enak banget kemarin, bisa takeaway ga?", "kk pokpok sma katsu lbh bnyk yg mn porsinya", "nasgor gila tuh gila nya di apanya wkwk",
                   "yg ga pedes ada ga bang, adekku ga bisa pedes", "mie bangjades isinya apa ya penasaran", "saos mentai nya manis ga? takut eneg",
                   "bisa ga nasi goreng kampungnya ga pake telur", "mix platter itu isinya apa aja kah", "harga katsu 15 itu udah sama nasi?",
                   "ada yg 10 ribuan ga", "kentang goreng nya porsi gede ga", "gojuchang tuh rasa apa sih?", "nasi goreng belacan baunya nyengat ga kah",
                   "bang bisa minta katsunya potong kecil2 ga", "es teh ada ga", "pokpok bisa dibungkus ga, mau dibawa ke kos",
                   "ayamnya pake dada atau paha", "bisa campur saos keju sama mentai ga di katsu", "nasi goreng telur nya telur apa",
                   "enakan saos apa sih buat pokpok, bingung"],
    "tanya_toko": ["min kedainya buka ga skrg? udh jam 9 mlm", "minggu bukanya sampe tengah malam kah", "deket unmul ga bang kedainya",
                   "alamatnya yg di belatuk 3 itu kan? masuknya dari mana", "ada colokan buat ngecas laptop ga, mau ngerjain skripsi",
                   "jumat bukanya jam berapa, mau sekalian abis jumatan", "bisa nongkrong lama ga disana", "gmn kesananya kalo dari jl pramuka",
                   "wifi nya kenceng ga", "kamis tutup jam brp", "ada tempat parkir motor ga, bawa motor soalnya", "tolong share loc nya",
                   "tempatnya indoor atau outdoor", "hari rabu buka lebih pagi kan?", "kedai bangjun yg deket kampus bukan sih",
                   "ada kursi roda akses ga", "bang buka pas hari raya ga", "dimana sih lokasinya, di maps ga ketemu",
                   "ada musholla deket situ ga", "buka jam berapa senin"],
    "ulasan": ["katsunya enak tp nasinya kebanyakan, kurangin dikit lah", "kmrn pesen nasgor gila rasanya aneh, ga enak bgt", "makasih bang, kenyang banget kemarin",
               "kok lama banget sih pesanan ga dtg2", "saran aja bang, tambahin menu minuman dingin", "porsinya makin dikit ya sekarang",
               "pelayanannya bagus, abangnya ramah", "sambal matahnya kurang pedes menurutku", "tolong dong yg masak jangan sambil main hp",
               "worth it banget buat harga segitu", "pokpoknya keras bgt kyk kelamaan digoreng", "tempatnya panas, tolong tambah kipas",
               "harganya naik kah? kok bayarnya jadi lebih mahal", "mantap bang, bakal balik lagi", "tadi dikasih saos yg salah, minta mentai dikasih barbeque",
               "kritik dikit ya, mejanya lengket", "ayamnya kurang matang kayaknya tadi", "kenapa sih selalu habis nasinya tiap malam, kecewa",
               "buka cabang di kampus lain dong, pasti laku", "enak sih tapi kemahalan buat mahasiswa"],
    "pesan": ["mau pesan katsu 2 sama es teh 2 bisa", "bang saya booking meja jam 7 malam buat 6 orang", "bisa pesan 40 porsi nasi goreng buat acara himpunan",
              "pesen nasgor gila 1 ga pedas ya", "katsu keju 1, pokpok mentai 1 yaa", "pre order buat besok siang bisa ga", "gimana cara pesan lewat qr",
              "reservasi mejanya lewat wa aja kah", "saya pesan satu mix platter", "tolong dibungkus pokpok 3 porsi atas nama rizky",
              "bisa pesan buat 30 orang jam 12 hari sabtu", "mie bangjades 2 ya bang", "mau jemput pesanan 15 menit lagi, katsu mentai 1",
              "bisa ga dibooking satu ruangan buat ulang tahun", "ordernya lewat mana kalo ga di tempat", "aku mau nasi goreng sosis 1 sama telur dadar",
              "mau borong kentang goreng 20 porsi", "pesan dulu ya bang, 4 katsu", "nomor owner nya berapa, mau pesan banyak", "mau pesan tapi bingung caranya"],
    "lainnya": ["pesanan grabfood saya kok belum nyampe", "ada diskon mahasiswa ga bang", "buka lowongan part time ga", "makasih bang", "oke thx",
                "tau tempat fotokopi dekat sini ga", "cuaca di samarinda lagi hujan terus ya", "saya wartawan kampus, bisa wawancara owner",
                "bantu kerjain tugas struktur data dong", "kamu ini bot atau orang", "bang jun lagi di mana sekarang", "harga katsu di grabfood kok lebih mahal",
                "ada promo gofood ga", "mau kerja sama endorse instagram", "ada kos kosan kosong deket sini", "siapa yang menang semalam",
                "bisa utang dulu ga bang, tanggal tua", "cara masak katsu yg renyah gimana", "oke siap, nanti saya kabarin", "ada kartu member ga"],
}


def write(name, rows, rng):
    rng.shuffle(rows)
    DATA.mkdir(exist_ok=True)
    (DATA / "clean").mkdir(exist_ok=True)
    with open(DATA / f"{name}.csv", "w", newline="", encoding="utf-8") as f, \
            open(DATA / "clean" / f"{name}.csv", "w", newline="", encoding="utf-8") as g:
        w, wc = csv.writer(f, lineterminator="\n"), csv.writer(g, lineterminator="\n")
        w.writerow(["id", "pesan", "label", "source"])
        wc.writerow(["id", "pesan", "label"])
        for i, (t, lab, src) in enumerate(rows, 1):
            w.writerow([i, t, lab, src])
            wc.writerow([i, t, lab])
    c = Counter(r[1] for r in rows)
    print(f"{name:10s} total={len(rows):5d}  " + "  ".join(f"{k}={c[k]}" for k in LABELS))


def main():
    rng = random.Random(SEED)
    seen = set()
    splits = {"train": [], "val": [], "test": [], "test_hard": []}

    for lab, items in SEED_TRAIN.items():
        for t in items:
            seen.add(norm(t))
            splits["train"].append((t, lab, "llm"))
    for lab in LABELS:
        n_train = TARGET["train"][lab] - len(SEED_TRAIN[lab])
        splits["train"] += [(t, lab, "template") for t in gen(lab, "A", n_train, rng, seen)]
        splits["val"] += [(t, lab, "template") for t in gen(lab, "A", TARGET["val"][lab], rng, seen)]
        splits["test"] += [(t, lab, "template") for t in gen(lab, "B", TARGET["test"][lab], rng, seen)]
    for lab, items in HARD.items():
        for t in items:
            if norm(t) in seen:
                print("[WARN] hard duplikat:", t)
            splits["test_hard"].append((t, lab, "llm"))

    for name, rows in splits.items():
        write(name, rows, rng)


if __name__ == "__main__":
    main()
