"""Profil singkat penyakit surveilans untuk halaman Penyakit Prioritas.

Ringkasan referensi umum (bukan pengganti pedoman resmi Kemenkes/WHO).
Kunci memakai Disease.code. Bila Disease.description diisi admin, teks itu
dipakai sebagai ringkasan utama.
"""

DISEASE_PROFILES = {
    "antraks": {
        "penyebab": "Bakteri Bacillus anthracis (spora tahan lama di tanah).",
        "penularan": "Kontak dengan hewan ternak sakit/produk hewan, konsumsi daging terinfeksi, atau menghirup spora.",
        "gejala": "Bentuk kulit: borok hitam tidak nyeri; bentuk pencernaan: mual, muntah, diare berdarah; bentuk paru: sesak berat.",
        "inkubasi": "1–7 hari (bentuk kulit), dapat hingga 60 hari (bentuk paru).",
        "pencegahan": "Vaksinasi ternak, tidak menyembelih/mengonsumsi hewan sakit, penanganan bangkai sesuai prosedur.",
    },
    "campak-rubella": {
        "penyebab": "Virus campak (Morbillivirus) dan virus rubella.",
        "penularan": "Droplet dan udara dari penderita; sangat mudah menular.",
        "gejala": "Demam, ruam makulopapular, batuk, pilek, mata merah; rubella pada ibu hamil berisiko sindrom rubella kongenital.",
        "inkubasi": "7–21 hari (umumnya 10–14 hari).",
        "pencegahan": "Imunisasi MR rutin dan kampanye, isolasi kasus, penyelidikan epidemiologi.",
    },
    "chikungunya": {
        "penyebab": "Virus chikungunya (Alphavirus).",
        "penularan": "Gigitan nyamuk Aedes aegypti dan Aedes albopictus.",
        "gejala": "Demam mendadak dan nyeri sendi hebat, ruam, sakit kepala.",
        "inkubasi": "3–7 hari.",
        "pencegahan": "Pemberantasan sarang nyamuk (3M Plus), perlindungan dari gigitan nyamuk.",
    },
    "covid-19": {
        "penyebab": "Virus SARS-CoV-2.",
        "penularan": "Droplet dan aerosol dari saluran napas, terutama di ruang tertutup.",
        "gejala": "Demam, batuk, nyeri tenggorokan, hilang penciuman; dapat berat pada lansia dan komorbid.",
        "inkubasi": "2–14 hari (umumnya 3–5 hari untuk varian terbaru).",
        "pencegahan": "Vaksinasi, ventilasi baik, masker saat bergejala, isolasi kasus.",
    },
    "demam-berdarah-dengue": {
        "penyebab": "Virus dengue (4 serotipe, Flavivirus).",
        "penularan": "Gigitan nyamuk Aedes aegypti/albopictus yang terinfeksi.",
        "gejala": "Demam tinggi 2–7 hari, nyeri otot/sendi, bintik perdarahan; fase kritis berisiko syok.",
        "inkubasi": "4–10 hari.",
        "pencegahan": "PSN 3M Plus, Gerakan 1 Rumah 1 Jumantik, fogging fokus bila ada kasus.",
    },
    "diare-akut-kolera": {
        "penyebab": "Berbagai patogen; kolera oleh bakteri Vibrio cholerae.",
        "penularan": "Air dan makanan tercemar tinja (fekal-oral).",
        "gejala": "Diare cair; kolera dapat menyebabkan diare seperti air cucian beras dan dehidrasi berat cepat.",
        "inkubasi": "Kolera beberapa jam hingga 5 hari.",
        "pencegahan": "Air minum aman, sanitasi, cuci tangan pakai sabun, oralit/zinc, vaksin kolera oral saat KLB.",
    },
    "difteri": {
        "penyebab": "Bakteri Corynebacterium diphtheriae penghasil toksin.",
        "penularan": "Droplet dan kontak dekat dengan penderita/karier.",
        "gejala": "Demam, nyeri menelan, selaput putih keabuan di tenggorokan, leher membengkak (bullneck).",
        "inkubasi": "2–5 hari.",
        "pencegahan": "Imunisasi DPT lengkap dan booster, ORI saat KLB, profilaksis kontak erat.",
    },
    "ebola-marburg": {
        "penyebab": "Virus Ebola (Orthoebolavirus) dan Marburg (Filoviridae).",
        "penularan": "Kontak langsung dengan darah/cairan tubuh penderita atau jenazah, hewan reservoir (kelelawar buah).",
        "gejala": "Demam mendadak, lemah, nyeri otot, muntah, diare, dapat disertai perdarahan.",
        "inkubasi": "2–21 hari.",
        "pencegahan": "Deteksi dini pelaku perjalanan, pengendalian infeksi di fasilitas kesehatan, pemakaman aman, vaksin Ervebo (Zaire).",
    },
    "filariasis": {
        "penyebab": "Cacing filaria (Wuchereria bancrofti, Brugia malayi/timori).",
        "penularan": "Gigitan berbagai jenis nyamuk.",
        "gejala": "Sering tanpa gejala; kronis berupa pembengkakan tungkai (kaki gajah) atau skrotum.",
        "inkubasi": "Bulan hingga tahun.",
        "pencegahan": "Pemberian Obat Pencegahan Massal (POPM), pengendalian nyamuk.",
    },
    "flu-burung": {
        "penyebab": "Virus influenza A subtipe unggas (mis. H5N1).",
        "penularan": "Kontak dengan unggas sakit/mati atau lingkungan tercemar; penularan antarmanusia sangat terbatas.",
        "gejala": "Demam, batuk, sesak napas cepat memburuk menjadi pneumonia.",
        "inkubasi": "2–8 hari.",
        "pencegahan": "Biosekuriti peternakan, tidak menyentuh unggas mati, pelaporan kematian unggas mendadak.",
    },
    "hepatitis-b": {
        "penyebab": "Virus hepatitis B.",
        "penularan": "Darah, hubungan seksual, dan dari ibu ke bayi saat persalinan.",
        "gejala": "Sering tanpa gejala; dapat kuning, lemas, mual; kronis berisiko sirosis dan kanker hati.",
        "inkubasi": "30–180 hari.",
        "pencegahan": "Imunisasi HB0 dan lengkap, skrining ibu hamil, praktik injeksi aman.",
    },
    "hepatitis-c": {
        "penyebab": "Virus hepatitis C.",
        "penularan": "Kontak darah (jarum suntik bersama, transfusi tidak tersaring).",
        "gejala": "Sering tanpa gejala bertahun-tahun; kronis dapat menjadi sirosis.",
        "inkubasi": "2 minggu–6 bulan.",
        "pencegahan": "Skrining darah, alat suntik steril, pengobatan antivirus (DAA).",
    },
    "hiv-aids-ims": {
        "penyebab": "Virus HIV; IMS oleh berbagai bakteri/virus (sifilis, gonore, dll.).",
        "penularan": "Hubungan seksual, darah, dan dari ibu ke anak.",
        "gejala": "HIV awal mirip flu lalu tanpa gejala lama; AIDS ditandai infeksi oportunistik.",
        "inkubasi": "HIV ke AIDS umumnya bertahun-tahun tanpa pengobatan.",
        "pencegahan": "Tes dan pengobatan ARV dini, kondom, PPIA, layanan harm reduction.",
    },
    "rotavirus": {
        "penyebab": "Rotavirus.",
        "penularan": "Fekal-oral, sangat menular pada bayi dan anak.",
        "gejala": "Diare cair, muntah, demam; risiko dehidrasi pada anak.",
        "inkubasi": "Sekitar 2 hari.",
        "pencegahan": "Imunisasi rotavirus, cuci tangan, sanitasi.",
    },
    "influenza-musiman": {
        "penyebab": "Virus influenza A dan B musiman.",
        "penularan": "Droplet dan kontak permukaan tercemar.",
        "gejala": "Demam, batuk, nyeri otot, lemas; berat pada lansia, anak kecil, ibu hamil.",
        "inkubasi": "1–4 hari.",
        "pencegahan": "Vaksin influenza tahunan, etika batuk, cuci tangan.",
    },
    "japanese-encephalitis": {
        "penyebab": "Virus Japanese Encephalitis (Flavivirus).",
        "penularan": "Gigitan nyamuk Culex; babi dan burung air sebagai reservoir.",
        "gejala": "Kebanyakan ringan; sebagian demam tinggi, kejang, penurunan kesadaran (radang otak).",
        "inkubasi": "5–15 hari.",
        "pencegahan": "Imunisasi JE di daerah endemis, pengendalian nyamuk.",
    },
    "kusta": {
        "penyebab": "Bakteri Mycobacterium leprae.",
        "penularan": "Droplet saluran napas dari kontak erat dan lama dengan penderita belum diobati.",
        "gejala": "Bercak kulit mati rasa, penebalan saraf, risiko disabilitas.",
        "inkubasi": "Rata-rata 5 tahun (dapat hingga 20 tahun).",
        "pencegahan": "Penemuan dini, pengobatan MDT, profilaksis kontak (SDR-PEP).",
    },
    "leptospirosis": {
        "penyebab": "Bakteri Leptospira.",
        "penularan": "Air/tanah tercemar urine tikus atau hewan lain, terutama saat banjir.",
        "gejala": "Demam, nyeri betis, mata merah; berat dapat gagal ginjal dan perdarahan.",
        "inkubasi": "2–30 hari (umumnya 7–10 hari).",
        "pencegahan": "Alat pelindung saat kontak air banjir, pengendalian tikus, sanitasi.",
    },
    "malaria": {
        "penyebab": "Parasit Plasmodium (falciparum, vivax, dll.).",
        "penularan": "Gigitan nyamuk Anopheles betina.",
        "gejala": "Demam berulang, menggigil, berkeringat; falciparum dapat berat (malaria serebral).",
        "inkubasi": "7–30 hari.",
        "pencegahan": "Kelambu berinsektisida, penyemprotan rumah, diagnosis dan pengobatan ACT dini.",
    },
    "mpox": {
        "penyebab": "Virus Mpox (Orthopoxvirus), clade I dan II.",
        "penularan": "Kontak erat kulit ke kulit (termasuk seksual), lesi, cairan tubuh, benda tercemar.",
        "gejala": "Demam, pembesaran kelenjar getah bening, ruam/lesi yang berkembang menjadi lenting.",
        "inkubasi": "3–21 hari.",
        "pencegahan": "Isolasi kasus, pelacakan kontak, vaksinasi kelompok berisiko.",
    },
    "virus-nipah": {
        "penyebab": "Virus Nipah (Henipavirus); reservoir kelelawar buah.",
        "penularan": "Kontak dengan babi/kelelawar terinfeksi, nira/buah tercemar air liur kelelawar, antarmanusia lewat kontak erat.",
        "gejala": "Demam, sakit kepala, gangguan napas, radang otak; fatalitas tinggi.",
        "inkubasi": "4–14 hari.",
        "pencegahan": "Hindari konsumsi nira/buah tergigit kelelawar, biosekuriti peternakan babi, pengendalian infeksi.",
    },
    "virus-zika": {
        "penyebab": "Virus Zika (Flavivirus).",
        "penularan": "Gigitan nyamuk Aedes, hubungan seksual, dan ibu ke janin.",
        "gejala": "Umumnya ringan: ruam, demam ringan, mata merah; infeksi saat hamil berisiko mikrosefali.",
        "inkubasi": "3–14 hari.",
        "pencegahan": "Pengendalian nyamuk Aedes, perlindungan ibu hamil.",
    },
    "pertusis": {
        "penyebab": "Bakteri Bordetella pertussis.",
        "penularan": "Droplet saluran napas.",
        "gejala": "Batuk rejan berkepanjangan dengan bunyi 'whoop', berbahaya pada bayi.",
        "inkubasi": "7–10 hari.",
        "pencegahan": "Imunisasi DPT lengkap, vaksinasi ibu hamil, profilaksis kontak.",
    },
    "polio-afp": {
        "penyebab": "Virus polio (liar atau cVDPV); AFP adalah gejala lumpuh layuh akut yang dipantau.",
        "penularan": "Fekal-oral.",
        "gejala": "Sebagian kecil infeksi menimbulkan lumpuh layuh mendadak, terutama pada anak.",
        "inkubasi": "7–14 hari (3–35 hari).",
        "pencegahan": "Imunisasi polio (OPV/IPV) lengkap, surveilans AFP, sub-PIN saat KLB.",
    },
    "rabies": {
        "penyebab": "Virus rabies (Lyssavirus).",
        "penularan": "Gigitan/cakaran hewan penular rabies (anjing, kucing, kera).",
        "gejala": "Demam, kesemutan di bekas gigitan, takut air dan cahaya; hampir selalu fatal setelah gejala muncul.",
        "inkubasi": "Umumnya 2–3 bulan (1 minggu–1 tahun).",
        "pencegahan": "Vaksinasi hewan, cuci luka gigitan 15 menit, vaksin anti rabies dan SAR untuk korban gigitan.",
    },
    "sars-mers": {
        "penyebab": "Coronavirus SARS-CoV dan MERS-CoV.",
        "penularan": "Droplet dan kontak erat; MERS juga dari unta.",
        "gejala": "Demam, batuk, sesak napas, pneumonia.",
        "inkubasi": "2–14 hari.",
        "pencegahan": "Pemantauan jemaah haji/umrah dan pelaku perjalanan, pengendalian infeksi di rumah sakit.",
    },
    "schistosomiasis": {
        "penyebab": "Cacing Schistosoma japonicum (di Indonesia: Sulawesi Tengah).",
        "penularan": "Kontak kulit dengan air yang mengandung serkaria dari keong perantara.",
        "gejala": "Gatal kulit, demam, diare, pembesaran hati dan limpa pada infeksi kronis.",
        "inkubasi": "2–6 minggu.",
        "pencegahan": "Pengobatan massal praziquantel, pengendalian keong, sanitasi, menghindari air fokus keong.",
    },
    "tuberkulosis": {
        "penyebab": "Bakteri Mycobacterium tuberculosis.",
        "penularan": "Udara (droplet nuclei) dari penderita TBC paru aktif.",
        "gejala": "Batuk lebih dari 2 minggu, demam, keringat malam, berat badan turun.",
        "inkubasi": "Minggu hingga tahun (infeksi laten dapat aktif kemudian).",
        "pencegahan": "Penemuan dan pengobatan kasus sampai tuntas, investigasi kontak, Terapi Pencegahan TBC, BCG.",
    },
}

PROFILE_FIELDS = (
    ("penyebab", "Penyebab"),
    ("penularan", "Cara penularan"),
    ("gejala", "Gejala utama"),
    ("inkubasi", "Masa inkubasi"),
    ("pencegahan", "Pencegahan & pengendalian"),
)


def disease_profile(disease) -> list[tuple[str, str]]:
    profile = DISEASE_PROFILES.get(getattr(disease, "code", "") or "", {})
    return [(label, profile[key]) for key, label in PROFILE_FIELDS if profile.get(key)]
