"""Konteks intelijen per penyakit: pola musim, pemicu lingkungan, kata kunci
pemantauan OSINT, dan aturan eskalasi (EWS) yang disarankan.

Ini panduan kerja analis (referensi umum), bukan pengaturan sistem yang
mengikat. Kata kunci digabung dengan nama/alias penyakit di Disease Master.
"""

CATEGORY_LABELS = {
    "potensial_klb": "Potensial KLB",
    "tular_vektor": "Tular Vektor",
    "zoonosis": "Zoonosis",
    "emerging_reemerging": "Emerging/Re-emerging",
    "menular_langsung": "Menular Langsung",
}

DISEASE_CONTEXT = {
    "antraks": {
        "puncak": "Musim kemarau & menjelang Iduladha",
        "pemicu": ["Penyembelihan hewan sakit", "Tanah bekas kubur hewan", "Lalu lintas ternak"],
        "kata_kunci": ["antraks", "sapi mati mendadak", "kambing mati", "borok hitam", "daging ternak sakit"],
        "ews": "Eskalasi bila ada kematian ternak mendadak disertai kasus kulit/pencernaan pada manusia di wilayah yang sama.",
    },
    "campak-rubella": {
        "puncak": "Akhir musim hujan hingga awal kemarau",
        "pemicu": ["Cakupan imunisasi MR rendah", "Kepadatan hunian", "Gizi buruk"],
        "kata_kunci": ["campak", "rubella", "ruam merah anak", "KLB campak", "imunisasi MR"],
        "ews": "Eskalasi jika ≥ 5 kasus suspek campak dalam 4 minggu di satu kecamatan atau ada kematian anak.",
    },
    "chikungunya": {
        "puncak": "Musim hujan (Nov–Apr)",
        "pemicu": ["Curah hujan tinggi", "Genangan air", "Kepadatan hunian"],
        "kata_kunci": ["chikungunya", "flu tulang", "nyeri sendi massal", "demam nyeri sendi"],
        "ews": "Eskalasi jika ≥ 2 laporan media lokal berbeda tentang kasus berkelompok dalam 7 hari.",
    },
    "covid-19": {
        "puncak": "Mengikuti munculnya varian baru",
        "pemicu": ["Varian baru", "Mobilitas & libur panjang", "Penurunan vaksinasi booster"],
        "kata_kunci": ["COVID-19", "varian baru", "kasus covid naik", "positivity rate", "isolasi mandiri"],
        "ews": "Eskalasi jika pemberitaan varian baru disertai kenaikan kasus/rawat inap dalam 7 hari.",
    },
    "demam-berdarah-dengue": {
        "puncak": "Nov–Apr",
        "pemicu": ["Curah hujan tinggi", "Banjir/genangan air", "Kepadatan hunian"],
        "kata_kunci": ["DBD", "demam berdarah", "trombosit turun", "fogging massal", "RS penuh"],
        "ews": "Eskalasi jika ≥ 2 laporan media lokal berbeda terkait lonjakan kasus/kematian dalam 7 hari.",
    },
    "diare-akut-kolera": {
        "puncak": "Pascabanjir & musim kemarau panjang",
        "pemicu": ["Banjir/bencana", "Air bersih terbatas", "Pengungsian"],
        "kata_kunci": ["diare massal", "kolera", "muntaber", "keracunan air", "KLB diare"],
        "ews": "Eskalasi jika ada diare berkelompok di pengungsian atau satu sumber air, atau kematian akibat dehidrasi.",
    },
    "difteri": {
        "puncak": "Sepanjang tahun",
        "pemicu": ["Imunisasi DPT tidak lengkap", "Kepadatan hunian", "Mobilitas penduduk"],
        "kata_kunci": ["difteri", "selaput putih tenggorokan", "ORI difteri", "KLB difteri"],
        "ews": "Satu kasus konfirmasi difteri sudah cukup untuk eskalasi (status KLB).",
    },
    "ebola-marburg": {
        "puncak": "Mengikuti wabah di negara terjangkit",
        "pemicu": ["Wabah di Afrika", "Pelaku perjalanan internasional", "Kontak jenazah"],
        "kata_kunci": ["Ebola", "Marburg", "demam berdarah virus", "Kongo", "Uganda"],
        "ews": "Eskalasi segera bila ada pelaku perjalanan bergejala dari negara terjangkit.",
    },
    "filariasis": {
        "puncak": "Sepanjang tahun",
        "pemicu": ["Daerah endemis", "Rawa & persawahan", "Cakupan POPM rendah"],
        "kata_kunci": ["filariasis", "kaki gajah", "POPM filariasis", "kasus kronis filariasis"],
        "ews": "Eskalasi jika survei menunjukkan microfilaria rate ≥ 1% di wilayah eliminasi.",
    },
    "flu-burung": {
        "puncak": "Musim hujan & perpindahan unggas",
        "pemicu": ["Kematian unggas mendadak", "Pasar unggas hidup", "Migrasi burung liar"],
        "kata_kunci": ["flu burung", "H5N1", "unggas mati mendadak", "ayam mati massal"],
        "ews": "Eskalasi bila ada kematian unggas massal disertai ILI/pneumonia pada peternak atau keluarganya.",
    },
    "hepatitis-b": {
        "puncak": "Sepanjang tahun",
        "pemicu": ["Persalinan tanpa skrining", "Praktik injeksi tidak aman", "Perilaku seksual berisiko"],
        "kata_kunci": ["hepatitis B", "HBsAg reaktif", "penyakit kuning", "skrining ibu hamil"],
        "ews": "Eskalasi jika ada klaster hepatitis akut terkait satu fasilitas kesehatan.",
    },
    "hepatitis-c": {
        "puncak": "Sepanjang tahun",
        "pemicu": ["Jarum suntik bersama", "Cuci darah", "Transfusi tidak tersaring"],
        "kata_kunci": ["hepatitis C", "anti-HCV", "hemodialisa hepatitis"],
        "ews": "Eskalasi jika ada klaster infeksi baru terkait unit hemodialisis atau fasilitas kesehatan.",
    },
    "hiv-aids-ims": {
        "puncak": "Sepanjang tahun",
        "pemicu": ["Perilaku seksual berisiko", "Narkoba suntik", "Akses layanan rendah"],
        "kata_kunci": ["HIV", "AIDS", "ODHIV", "sifilis", "IMS", "kasus HIV baru"],
        "ews": "Eskalasi jika pemberitaan kenaikan kasus baru tajam pada kelompok remaja/ibu hamil di satu wilayah.",
    },
    "rotavirus": {
        "puncak": "Musim kemarau",
        "pemicu": ["Sanitasi buruk", "Penitipan anak", "Cakupan imunisasi rendah"],
        "kata_kunci": ["rotavirus", "diare balita", "dehidrasi anak", "muntah diare anak"],
        "ews": "Eskalasi jika ada diare balita berkelompok di satu PAUD/penitipan atau desa.",
    },
    "influenza-musiman": {
        "puncak": "Musim hujan (Des–Mar)",
        "pemicu": ["Pergantian musim", "Kerumunan", "Musim haji/umrah"],
        "kata_kunci": ["influenza", "flu", "ILI", "ISPA meningkat", "sekolah diliburkan flu"],
        "ews": "Eskalasi jika ada kenaikan ILI/ISPA tajam atau klaster rawat inap dalam 7 hari.",
    },
    "japanese-encephalitis": {
        "puncak": "Musim hujan & tanam padi",
        "pemicu": ["Persawahan", "Peternakan babi", "Genangan air"],
        "kata_kunci": ["Japanese Encephalitis", "radang otak", "ensefalitis anak", "kejang demam massal"],
        "ews": "Eskalasi jika ada ≥ 2 kasus ensefalitis anak dalam 2 minggu di wilayah yang sama.",
    },
    "kusta": {
        "puncak": "Sepanjang tahun",
        "pemicu": ["Kontak serumah", "Kepadatan hunian", "Stigma menghambat deteksi"],
        "kata_kunci": ["kusta", "lepra", "bercak mati rasa", "kasus kusta baru"],
        "ews": "Eskalasi jika ada kasus kusta pada anak (tanda penularan aktif) di satu wilayah.",
    },
    "leptospirosis": {
        "puncak": "Musim hujan & pascabanjir",
        "pemicu": ["Banjir", "Populasi tikus tinggi", "Sawah & selokan"],
        "kata_kunci": ["leptospirosis", "kencing tikus", "demam pascabanjir", "nyeri betis"],
        "ews": "Eskalasi jika ada ≥ 2 kasus/kematian leptospirosis dalam 2 minggu setelah banjir.",
    },
    "malaria": {
        "puncak": "Musim hujan & pancaroba",
        "pemicu": ["Daerah endemis", "Tambak/lagun terbengkalai", "Mobilitas pekerja hutan/tambang"],
        "kata_kunci": ["malaria", "Plasmodium", "demam menggigil", "KLB malaria"],
        "ews": "Eskalasi jika ada kasus lokal di wilayah yang sudah eliminasi malaria.",
    },
    "mpox": {
        "puncak": "Mengikuti penularan global",
        "pemicu": ["Kontak seksual berisiko", "Pelaku perjalanan", "Klade baru"],
        "kata_kunci": ["mpox", "monkeypox", "cacar monyet", "lesi kulit"],
        "ews": "Eskalasi segera bila ada kasus suspek/konfirmasi baru, terutama klade Ib.",
    },
    "virus-nipah": {
        "puncak": "Musim nira & buah (Des–Apr di Asia Selatan)",
        "pemicu": ["Kelelawar buah", "Nira mentah", "Peternakan babi"],
        "kata_kunci": ["Nipah", "virus Nipah", "kelelawar buah", "radang otak"],
        "ews": "Eskalasi segera bila ada kasus ensefalitis dengan riwayat kontak kelelawar/babi atau dari negara terjangkit.",
    },
    "virus-zika": {
        "puncak": "Musim hujan",
        "pemicu": ["Nyamuk Aedes", "Ibu hamil di wilayah transmisi", "Pelaku perjalanan"],
        "kata_kunci": ["Zika", "mikrosefali", "ruam ibu hamil"],
        "ews": "Eskalasi jika ada laporan mikrosefali berkelompok atau kasus konfirmasi lokal.",
    },
    "pertusis": {
        "puncak": "Sepanjang tahun",
        "pemicu": ["Imunisasi DPT tidak lengkap", "Bayi < 6 bulan", "Kepadatan hunian"],
        "kata_kunci": ["pertusis", "batuk rejan", "batuk 100 hari", "batuk bayi"],
        "ews": "Eskalasi jika ada ≥ 2 kasus berkaitan atau kematian bayi.",
    },
    "polio-afp": {
        "puncak": "Sepanjang tahun",
        "pemicu": ["Cakupan imunisasi polio rendah", "Sanitasi buruk", "Mobilitas lintas wilayah"],
        "kata_kunci": ["polio", "lumpuh layuh", "AFP", "cVDPV", "Sub PIN polio"],
        "ews": "Satu kasus polio (termasuk cVDPV) sudah cukup untuk eskalasi.",
    },
    "rabies": {
        "puncak": "Sepanjang tahun",
        "pemicu": ["Anjing liar tanpa vaksin", "Lalu lintas HPR", "Cakupan vaksinasi hewan rendah"],
        "kata_kunci": ["rabies", "gigitan anjing", "GHPR", "anjing gila", "VAR habis"],
        "ews": "Eskalasi jika ada kematian manusia akibat rabies atau lonjakan gigitan di wilayah bebas rabies.",
    },
    "sars-mers": {
        "puncak": "Musim haji & umrah",
        "pemicu": ["Perjalanan ke Timur Tengah", "Kontak unta", "Rumah sakit"],
        "kata_kunci": ["MERS", "MERS-CoV", "jemaah haji sakit", "pneumonia pulang umrah"],
        "ews": "Eskalasi segera bila ada jemaah bergejala pneumonia dalam 14 hari setelah kepulangan.",
    },
    "schistosomiasis": {
        "puncak": "Sepanjang tahun",
        "pemicu": ["Fokus keong", "Sawah & irigasi", "Kontak air"],
        "kata_kunci": ["schistosomiasis", "demam keong", "Lindu", "Napu", "Bada"],
        "ews": "Eskalasi jika prevalensi pada manusia/keong meningkat di dataran tinggi endemis.",
    },
    "tuberkulosis": {
        "puncak": "Sepanjang tahun",
        "pemicu": ["Kepadatan hunian", "Ventilasi buruk", "Putus berobat"],
        "kata_kunci": ["TBC", "tuberkulosis", "TB RO", "batuk lama", "investigasi kontak"],
        "ews": "Eskalasi jika ada klaster TBC di lembaga tertutup (lapas, pesantren, asrama) atau TB RO baru.",
    },
}


def disease_context(disease) -> dict:
    code = getattr(disease, "code", "") or ""
    data = dict(DISEASE_CONTEXT.get(code, {}))
    keywords = list(data.get("kata_kunci", []))
    seen = {item.casefold() for item in keywords}
    try:
        aliases = disease.aliases.filter(is_active=True).values_list("alias", flat=True)
    except Exception:  # noqa: BLE001
        aliases = []
    for alias in [disease.name, *aliases]:
        if alias and alias.casefold() not in seen and len(keywords) < 8:
            keywords.append(alias)
            seen.add(alias.casefold())
    data["kata_kunci"] = keywords
    data["kategori"] = CATEGORY_LABELS.get(getattr(disease, "category", ""), "")
    return data
