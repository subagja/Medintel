"""Penjelasan penyakit (infografis) untuk detail Penyakit Prioritas.

Menggabungkan profil dasar (disease_profiles.DISEASE_PROFILES) dengan
gambaran umum, kelompok berisiko, komplikasi, dan penanganan. Ringkasan
referensi umum, bukan pengganti pedoman resmi Kemenkes/WHO. Bila
Disease.description diisi admin, teks itu menggantikan "gambaran".
"""
from apps.entities.disease_profiles import DISEASE_PROFILES

DISEASE_PROFILE_EXTRAS = {
    "antraks": {
        "gambaran": "Penyakit zoonosis akut pada hewan ternak (sapi, kambing, domba) yang dapat menular ke manusia; Indonesia memiliki sejumlah wilayah endemis antraks.",
        "risiko": "Peternak, penjagal, pedagang daging, dan warga yang mengonsumsi daging hewan sakit.",
        "komplikasi": "Sepsis, meningitis, dan kematian, terutama pada bentuk paru dan pencernaan.",
        "pengobatan": "Antibiotik (mis. ciprofloxacin, doksisiklin) sedini mungkin di fasilitas kesehatan.",
    },
    "campak-rubella": {
        "gambaran": "Penyakit virus yang sangat menular dan dapat dicegah dengan imunisasi; sering menimbulkan KLB pada anak dengan cakupan imunisasi rendah.",
        "risiko": "Anak belum/tidak lengkap imunisasi, anak kurang gizi, dan ibu hamil (rubella).",
        "komplikasi": "Pneumonia, diare, radang otak, kebutaan; rubella saat hamil dapat menyebabkan cacat bawaan.",
        "pengobatan": "Tidak ada obat spesifik; perawatan suportif dan vitamin A pada campak.",
    },
    "chikungunya": {
        "gambaran": "Penyakit virus tular nyamuk yang menyerupai DBD tetapi khas dengan nyeri sendi berat.",
        "risiko": "Warga di wilayah padat dengan banyak tempat perindukan nyamuk Aedes.",
        "komplikasi": "Nyeri sendi berkepanjangan hingga berbulan-bulan; jarang fatal.",
        "pengobatan": "Suportif: istirahat, cukup cairan, obat penurun demam dan nyeri.",
    },
    "covid-19": {
        "gambaran": "Penyakit saluran pernapasan akibat virus SARS-CoV-2 yang menimbulkan pandemi sejak 2020 dan kini dipantau sebagai penyakit endemis dengan varian baru.",
        "risiko": "Lansia, penderita penyakit kronis (diabetes, jantung, paru), dan orang dengan imun lemah.",
        "komplikasi": "Pneumonia berat, gagal napas, gangguan pembekuan darah, long COVID.",
        "pengobatan": "Isolasi dan perawatan suportif; antivirus untuk kelompok berisiko sesuai pedoman.",
    },
    "demam-berdarah-dengue": {
        "gambaran": "Infeksi virus dengue yang ditularkan nyamuk Aedes; endemis di Indonesia dengan lonjakan kasus saat musim hujan.",
        "risiko": "Anak-anak dan warga di wilayah padat dengan banyak genangan air.",
        "komplikasi": "Kebocoran plasma, perdarahan, dan Dengue Shock Syndrome yang dapat fatal.",
        "pengobatan": "Tidak ada antivirus; pemantauan ketat dan terapi cairan, terutama pada fase kritis hari ke-3 sampai ke-5.",
    },
    "diare-akut-kolera": {
        "gambaran": "Diare akut adalah buang air besar cair 3 kali atau lebih dalam sehari; kolera adalah diare berat yang dapat menimbulkan KLB, terutama pascabencana.",
        "risiko": "Balita, pengungsi, dan wilayah dengan air bersih serta sanitasi buruk.",
        "komplikasi": "Dehidrasi berat, syok, dan kematian bila tidak segera ditangani.",
        "pengobatan": "Rehidrasi oral (oralit) dan zinc; cairan infus dan antibiotik untuk kolera berat.",
    },
    "difteri": {
        "gambaran": "Infeksi bakteri penghasil racun yang menyerang saluran napas atas; dapat dicegah dengan imunisasi dan termasuk penyakit potensial KLB.",
        "risiko": "Anak dan dewasa dengan imunisasi DPT tidak lengkap.",
        "komplikasi": "Sumbatan jalan napas, kerusakan jantung (miokarditis), dan kerusakan saraf.",
        "pengobatan": "Anti Difteri Serum (ADS) dan antibiotik, dirawat di ruang isolasi.",
    },
    "ebola-marburg": {
        "gambaran": "Demam berdarah virus yang sangat mematikan, terutama terjadi di Afrika; diwaspadai karena risiko masuk lewat pelaku perjalanan.",
        "risiko": "Tenaga kesehatan, keluarga yang merawat pasien, dan pelaku pemakaman tradisional.",
        "komplikasi": "Perdarahan dan gagal organ multipel; angka kematian dapat mencapai 25 sampai 90 persen.",
        "pengobatan": "Perawatan suportif intensif; antibodi monoklonal untuk Ebola Zaire.",
    },
    "filariasis": {
        "gambaran": "Penyakit menahun akibat cacing filaria yang menyumbat saluran getah bening; Indonesia menjalankan program eliminasi filariasis.",
        "risiko": "Warga di daerah endemis dengan paparan gigitan nyamuk bertahun-tahun.",
        "komplikasi": "Kecacatan permanen (kaki gajah) dan stigma sosial.",
        "pengobatan": "Obat anti filaria (DEC dan albendazol) serta perawatan kebersihan anggota tubuh yang bengkak.",
    },
    "flu-burung": {
        "gambaran": "Infeksi virus influenza unggas pada manusia yang jarang tetapi berbahaya; dipantau karena berpotensi menjadi pandemi.",
        "risiko": "Peternak unggas, pedagang pasar unggas hidup, dan keluarga yang memelihara unggas.",
        "komplikasi": "Pneumonia berat dan gagal napas dengan angka kematian tinggi.",
        "pengobatan": "Antivirus oseltamivir sedini mungkin dan perawatan intensif.",
    },
    "hepatitis-b": {
        "gambaran": "Infeksi virus yang menyerang hati dan dapat menjadi kronis; banyak penderita tidak menyadari dirinya terinfeksi.",
        "risiko": "Bayi dari ibu positif, tenaga kesehatan, pengguna narkoba suntik, dan pasangan seksual penderita.",
        "komplikasi": "Hepatitis kronis, sirosis, dan kanker hati.",
        "pengobatan": "Antivirus jangka panjang untuk hepatitis B kronis sesuai indikasi.",
    },
    "hepatitis-c": {
        "gambaran": "Infeksi virus pada hati yang sering berlangsung diam-diam hingga kronis; kini dapat disembuhkan dengan obat antivirus.",
        "risiko": "Pengguna narkoba suntik, penerima transfusi lama, dan pasien cuci darah.",
        "komplikasi": "Sirosis dan kanker hati.",
        "pengobatan": "Direct-Acting Antivirals (DAA) selama sekitar 12 minggu dengan angka kesembuhan tinggi.",
    },
    "hiv-aids-ims": {
        "gambaran": "HIV melemahkan sistem kekebalan tubuh dan tanpa pengobatan berkembang menjadi AIDS; IMS adalah infeksi yang menular lewat hubungan seksual.",
        "risiko": "Perilaku seksual berisiko, pengguna narkoba suntik, dan bayi dari ibu HIV positif.",
        "komplikasi": "Infeksi oportunistik (TBC, pneumonia) dan kanker terkait AIDS; IMS dapat menyebabkan kemandulan.",
        "pengobatan": "ARV seumur hidup untuk HIV; antibiotik sesuai jenis IMS.",
    },
    "rotavirus": {
        "gambaran": "Penyebab utama diare berat pada bayi dan balita di seluruh dunia.",
        "risiko": "Bayi dan anak di bawah 5 tahun.",
        "komplikasi": "Dehidrasi berat yang dapat menyebabkan kematian.",
        "pengobatan": "Rehidrasi (oralit atau infus) dan zinc; tidak ada antivirus spesifik.",
    },
    "influenza-musiman": {
        "gambaran": "Infeksi saluran napas akut oleh virus influenza yang beredar setiap tahun.",
        "risiko": "Lansia, anak kecil, ibu hamil, dan penderita penyakit kronis.",
        "komplikasi": "Pneumonia, perburukan penyakit kronis, dan kematian pada kelompok rentan.",
        "pengobatan": "Istirahat dan cairan; antivirus (oseltamivir) untuk kelompok berisiko.",
    },
    "japanese-encephalitis": {
        "gambaran": "Radang otak akibat virus yang ditularkan nyamuk, terutama di daerah persawahan dan peternakan babi.",
        "risiko": "Anak-anak di daerah endemis seperti Bali, NTT, dan Kalimantan Barat.",
        "komplikasi": "Gangguan saraf permanen, kejang, dan kematian.",
        "pengobatan": "Tidak ada antivirus; perawatan suportif intensif.",
    },
    "kusta": {
        "gambaran": "Penyakit infeksi kronis pada kulit dan saraf tepi yang dapat disembuhkan; Indonesia termasuk negara dengan kasus baru tinggi.",
        "risiko": "Kontak serumah dengan penderita yang belum diobati dan warga di wilayah kantong kusta.",
        "komplikasi": "Kerusakan saraf serta kecacatan pada tangan, kaki, dan mata.",
        "pengobatan": "Multi Drug Therapy (MDT) selama 6 sampai 12 bulan, gratis di puskesmas.",
    },
    "leptospirosis": {
        "gambaran": "Penyakit zoonosis yang sering meningkat setelah banjir karena air tercemar urine tikus.",
        "risiko": "Korban dan petugas banjir, petani, pekerja selokan, dan peternak.",
        "komplikasi": "Gagal ginjal, perdarahan paru, dan kerusakan hati (penyakit Weil).",
        "pengobatan": "Antibiotik (doksisiklin, penisilin) sedini mungkin.",
    },
    "malaria": {
        "gambaran": "Penyakit parasit tular nyamuk yang masih endemis terutama di Indonesia bagian timur seperti Papua dan NTT.",
        "risiko": "Penduduk dan pendatang di daerah endemis, ibu hamil, dan balita.",
        "komplikasi": "Malaria berat: anemia berat, malaria serebral, dan gagal ginjal.",
        "pengobatan": "ACT (Artemisinin-based Combination Therapy) dan primakuin sesuai jenis parasit.",
    },
    "mpox": {
        "gambaran": "Penyakit virus yang menimbulkan ruam dan lesi kulit; WHO menetapkannya sebagai kedaruratan kesehatan global pada 2022 dan 2024.",
        "risiko": "Orang yang kontak erat dengan penderita, termasuk kontak seksual, serta tenaga kesehatan.",
        "komplikasi": "Infeksi kulit sekunder, pneumonia, infeksi mata; lebih berat pada orang dengan imun lemah.",
        "pengobatan": "Perawatan suportif dan perawatan lesi; antivirus tertentu untuk kasus berat.",
    },
    "virus-nipah": {
        "gambaran": "Penyakit zoonosis yang berbahaya dengan wabah berulang di Bangladesh, India, dan Malaysia.",
        "risiko": "Peternak babi, warga yang mengonsumsi nira mentah, dan perawat pasien.",
        "komplikasi": "Radang otak dan gagal napas; angka kematian 40 sampai 75 persen.",
        "pengobatan": "Belum ada obat atau vaksin; perawatan suportif intensif.",
    },
    "virus-zika": {
        "gambaran": "Infeksi virus tular nyamuk yang umumnya ringan tetapi berbahaya bagi janin.",
        "risiko": "Ibu hamil dan pasangannya di wilayah dengan nyamuk Aedes.",
        "komplikasi": "Mikrosefali dan cacat bawaan pada bayi, serta sindrom Guillain-Barre.",
        "pengobatan": "Suportif: istirahat, cairan, dan penurun demam.",
    },
    "pertusis": {
        "gambaran": "Infeksi bakteri pada saluran napas yang dikenal sebagai batuk 100 hari; dapat dicegah dengan imunisasi.",
        "risiko": "Bayi di bawah 6 bulan yang belum lengkap imunisasinya.",
        "komplikasi": "Pneumonia, kejang, dan henti napas pada bayi.",
        "pengobatan": "Antibiotik golongan makrolida (azitromisin).",
    },
    "polio-afp": {
        "gambaran": "Penyakit virus yang dapat menyebabkan lumpuh permanen; Indonesia sudah bebas polio liar tetapi masih menghadapi KLB polio tipe vaksin (cVDPV).",
        "risiko": "Anak dengan imunisasi polio tidak lengkap di wilayah dengan sanitasi buruk.",
        "komplikasi": "Kelumpuhan permanen dan kematian bila otot pernapasan terkena.",
        "pengobatan": "Tidak ada obat; fisioterapi dan perawatan suportif.",
    },
    "rabies": {
        "gambaran": "Infeksi susunan saraf pusat yang hampir selalu fatal setelah gejala muncul; masih endemis di banyak provinsi di Indonesia.",
        "risiko": "Korban gigitan anjing, kucing, atau kera, terutama anak-anak.",
        "komplikasi": "Kelumpuhan, koma, dan kematian setelah gejala muncul.",
        "pengobatan": "Tidak ada setelah gejala muncul; pencegahan pascapajanan (cuci luka, VAR, SAR) sangat efektif.",
    },
    "sars-mers": {
        "gambaran": "Penyakit pernapasan berat akibat coronavirus; SARS mewabah pada 2002-2003, sedangkan MERS ditemukan sejak 2012 di Timur Tengah.",
        "risiko": "Jemaah haji dan umrah, pekerja yang kontak dengan unta, serta tenaga kesehatan.",
        "komplikasi": "Pneumonia berat, gagal napas, dan gagal ginjal; angka kematian MERS sekitar 35 persen.",
        "pengobatan": "Perawatan suportif intensif.",
    },
    "schistosomiasis": {
        "gambaran": "Penyakit cacing darah yang di Indonesia hanya ditemukan di dataran tinggi Lindu, Napu, dan Bada di Sulawesi Tengah.",
        "risiko": "Petani dan warga yang beraktivitas di air atau sawah fokus keong.",
        "komplikasi": "Fibrosis hati, pembesaran limpa, dan hipertensi portal.",
        "pengobatan": "Praziquantel.",
    },
    "tuberkulosis": {
        "gambaran": "Penyakit menular akibat bakteri yang terutama menyerang paru; Indonesia termasuk negara dengan beban TBC tertinggi di dunia.",
        "risiko": "Kontak serumah penderita, ODHIV, penderita diabetes, perokok, warga binaan, dan orang dengan gizi buruk.",
        "komplikasi": "TBC resisten obat, kerusakan paru permanen, dan penyebaran ke organ lain.",
        "pengobatan": "Obat anti TBC minimal 6 bulan tanpa putus; TBC resisten obat memakai paduan khusus.",
    },
}

INFOGRAPHIC_SECTIONS = (
    ("gambaran", "Apa itu penyakit ini?", "info", "blue"),
    ("penyebab", "Penyebab", "virus", "red"),
    ("penularan", "Cara penularan", "share", "orange"),
    ("gejala", "Gejala utama", "thermometer", "yellow"),
    ("inkubasi", "Masa inkubasi", "clock", "purple"),
    ("risiko", "Kelompok berisiko", "users", "pink"),
    ("komplikasi", "Komplikasi", "alert", "red"),
    ("pengobatan", "Penanganan", "medicine", "green"),
    ("pencegahan", "Pencegahan & pengendalian", "shield", "teal"),
)


def disease_infographic(disease) -> list[dict]:
    code = getattr(disease, "code", "") or ""
    data = {**DISEASE_PROFILES.get(code, {}), **DISEASE_PROFILE_EXTRAS.get(code, {})}
    description = (getattr(disease, "description", "") or "").strip()
    if description:
        data["gambaran"] = description
    return [
        {"key": key, "title": title, "icon": icon, "color": color, "text": data[key]}
        for key, title, icon, color in INFOGRAPHIC_SECTIONS
        if data.get(key)
    ]


# Ilustrasi orisinal (static/img/diseases/*.svg): sumber/vektor + gejala khas.
DISEASE_ILLUSTRATIONS = {
    "antraks": [("cow", "Sumber: ternak sakit"), ("person-rash", "Gejala: borok kulit")],
    "campak-rubella": [("virus", "Penyebab: virus"), ("person-rash", "Gejala: ruam")],
    "chikungunya": [("mosquito", "Vektor: nyamuk Aedes"), ("person-fever", "Gejala: demam & nyeri sendi")],
    "covid-19": [("virus", "Penyebab: SARS-CoV-2"), ("person-cough", "Gejala: batuk")],
    "demam-berdarah-dengue": [("mosquito", "Vektor: nyamuk Aedes"), ("person-fever", "Gejala: demam tinggi")],
    "diare-akut-kolera": [("water", "Sumber: air/makanan tercemar"), ("person-stomach", "Gejala: diare")],
    "difteri": [("bacteria", "Penyebab: bakteri"), ("person-cough", "Gejala: nyeri menelan")],
    "ebola-marburg": [("bat", "Reservoir: kelelawar buah"), ("person-fever", "Gejala: demam mendadak")],
    "filariasis": [("mosquito", "Vektor: nyamuk"), ("person-fever", "Gejala: demam & bengkak")],
    "flu-burung": [("bird", "Sumber: unggas sakit"), ("person-cough", "Gejala: batuk & sesak")],
    "hepatitis-b": [("blood", "Penularan: darah & cairan tubuh"), ("person-fever", "Gejala: lemas, kuning")],
    "hepatitis-c": [("blood", "Penularan: darah"), ("person-fever", "Gejala: sering tanpa gejala")],
    "hiv-aids-ims": [("blood", "Penularan: darah & seksual"), ("person-fever", "Gejala awal mirip flu")],
    "rotavirus": [("water", "Penularan: fekal-oral"), ("person-stomach", "Gejala: diare & muntah")],
    "influenza-musiman": [("virus", "Penyebab: virus influenza"), ("person-cough", "Gejala: batuk & demam")],
    "japanese-encephalitis": [("mosquito", "Vektor: nyamuk Culex"), ("person-fever", "Gejala: demam & kejang")],
    "kusta": [("bacteria", "Penyebab: bakteri"), ("person-rash", "Gejala: bercak mati rasa")],
    "leptospirosis": [("rat", "Sumber: urine tikus"), ("person-fever", "Gejala: demam & nyeri betis")],
    "malaria": [("mosquito", "Vektor: nyamuk Anopheles"), ("person-fever", "Gejala: demam menggigil")],
    "mpox": [("virus", "Penyebab: virus Mpox"), ("person-rash", "Gejala: lesi kulit")],
    "virus-nipah": [("bat", "Reservoir: kelelawar buah"), ("person-fever", "Gejala: demam & radang otak")],
    "virus-zika": [("mosquito", "Vektor: nyamuk Aedes"), ("person-rash", "Gejala: ruam ringan")],
    "pertusis": [("bacteria", "Penyebab: bakteri"), ("person-cough", "Gejala: batuk rejan")],
    "polio-afp": [("water", "Penularan: fekal-oral"), ("person-child", "Risiko: lumpuh layuh pada anak")],
    "rabies": [("dog", "Sumber: gigitan anjing"), ("person-fever", "Gejala: demam & takut air")],
    "sars-mers": [("virus", "Penyebab: coronavirus"), ("person-cough", "Gejala: batuk & sesak")],
    "schistosomiasis": [("snail", "Inang perantara: keong"), ("person-stomach", "Gejala: diare & perut membesar")],
    "tuberkulosis": [("bacteria", "Penyebab: bakteri TBC"), ("person-cough", "Gejala: batuk > 2 minggu")],
}


def disease_illustrations(disease) -> list[dict]:
    code = getattr(disease, "code", "") or ""
    return [
        {"file": f"img/diseases/{name}.svg", "caption": caption}
        for name, caption in DISEASE_ILLUSTRATIONS.get(code, [])
    ]


def _split_points(text: str) -> list[str]:
    """Pecah kalimat referensi menjadi butir (pemisah ';' lalu ',' tingkat atas)."""
    import re

    text = (text or "").strip().rstrip(".")
    if not text:
        return []
    points = []
    for part in re.split(r";\s*", text):
        commas = [item.strip() for item in re.split(r",\s*(?![^()]*\))", part) if item.strip()]
        if 2 <= len(commas) <= 6 and all(len(item) <= 70 for item in commas):
            points.extend(commas)
        elif part.strip():
            points.append(part.strip())
    cleaned = []
    for point in points:
        point = re.sub(r"^(dan|serta|atau)\s+", "", point, flags=re.IGNORECASE)
        if point:
            cleaned.append(point[:1].upper() + point[1:])
    return cleaned


def disease_explainer(disease) -> dict:
    """Data penjelasan penyakit untuk layout editorial (tanpa kartu)."""
    code = getattr(disease, "code", "") or ""
    data = {**DISEASE_PROFILES.get(code, {}), **DISEASE_PROFILE_EXTRAS.get(code, {})}
    description = (getattr(disease, "description", "") or "").strip()
    if description:
        data["gambaran"] = description
    if not data:
        return {}
    source = (DISEASE_ILLUSTRATIONS.get(code) or [("", "")])[0]
    symptom = (DISEASE_ILLUSTRATIONS.get(code) or [("", ""), ("", "")])[-1]
    return {
        "gambaran": data.get("gambaran", ""),
        "penyebab": data.get("penyebab", ""),
        "inkubasi": data.get("inkubasi", ""),
        "penularan": data.get("penularan", ""),
        "risiko": data.get("risiko", ""),
        "gejala": _split_points(data.get("gejala", "")),
        "komplikasi": _split_points(data.get("komplikasi", "")),
        "pengobatan": data.get("pengobatan", ""),
        "pencegahan": _split_points(data.get("pencegahan", "")),
        "source_icon": f"img/diseases/{source[0]}.svg" if source[0] else "",
        "source_label": source[1],
        "symptom_icon": f"img/diseases/{symptom[0]}.svg" if symptom[0] else "",
        "symptom_label": symptom[1],
    }


# Foto asli berlisensi bebas (Wikimedia Commons; mayoritas domain publik CDC/NIAID).
# Disimpan di static/img/diseases/photos/<code>.jpg setelah diunduh.
def _credit(file_name: str, author: str, license_name: str, caption: str) -> dict:
    return {
        "caption": caption,
        "author": author,
        "license": license_name,
        "source_url": f"https://commons.wikimedia.org/wiki/File:{file_name}",
    }


PD = "Domain publik"

DISEASE_PHOTO_CREDITS = {
    "antraks": _credit("Neutrophil_with_anthrax_copy.jpg", "Volker Brinkmann", "CC BY 2.5", "Neutrofil menelan bakteri antraks"),
    "campak-rubella": _credit("Measles_rash_PHIL_4497_lores.jpg", "CDC", PD, "Ruam campak"),
    "chikungunya": _credit("Aedes_albopictus_2.jpg", "James Gathany, CDC", PD, "Nyamuk Aedes albopictus"),
    "covid-19": _credit("Novel_Coronavirus_SARS-CoV-2_(49597020648).jpg", "NIAID", "CC BY 2.0", "Virus SARS-CoV-2"),
    "demam-berdarah-dengue": _credit("Aedes_aegypti_CDC9177.tif", "James Gathany, CDC", PD, "Nyamuk Aedes aegypti"),
    "diare-akut-kolera": _credit("Vibrio_cholerae.jpg", "Dartmouth Electron Microscope Facility", PD, "Bakteri Vibrio cholerae"),
    "difteri": _credit("Corynebacterium_diphtheriae_Gram_stain.jpg", "CDC", PD, "Bakteri Corynebacterium diphtheriae"),
    "ebola-marburg": _credit("Ebola_virus_virion.jpg", "CDC/Cynthia Goldsmith", PD, "Virion virus Ebola"),
    "filariasis": _credit("Elephantiasis_of_the_legs_due_to_filariasis._Hachijo-Kojima_Island.jpg", "Sakaori (pemindai)", PD, "Elefantiasis akibat filariasis"),
    "flu-burung": _credit("H5N1_avian_influenza_virus_-_53844508209.jpg", "NIAID", "CC BY 2.0", "Virus influenza unggas H5N1"),
    "hepatitis-b": _credit("Hepatitis_B_virus_01.png", "CDC/Dr. Erskine Palmer", PD, "Virus hepatitis B"),
    "hepatitis-c": _credit("HCV_EM_picture_2.png", "Catanese, Kopp, Uryu dkk.", PD, "Virus hepatitis C"),
    "hiv-aids-ims": _credit("HIV-infected_T_cell_(6813384933).jpg", "NIAID", "CC BY 2.0", "Sel T yang terinfeksi HIV"),
    "rotavirus": _credit("Rotavirus_2.jpg", "Dr Graham Beards", "CC BY-SA 4.0", "Partikel rotavirus"),
    "influenza-musiman": _credit("Influenza_Virus.jpg", "NIAID", "CC BY 2.0", "Virus influenza"),
    "japanese-encephalitis": _credit("Culex_Tritaeniorhynchus_(14854579477).jpg", "Michael Wunderli", "CC BY 2.0", "Nyamuk Culex tritaeniorhynchus"),
    "kusta": _credit("M_leprae_ziehl_nielsen2.jpg", "CDC", PD, "Bakteri Mycobacterium leprae"),
    "leptospirosis": _credit("Leptospira_scanning_micrograph.jpg", "CDC/Rob Weyant", PD, "Bakteri Leptospira"),
    "malaria": _credit("Anopheles_stephensi.jpeg", "Jim Gathany, CDC", PD, "Nyamuk Anopheles"),
    "mpox": _credit("Monkeypox.jpg", "CDC", PD, "Lesi kulit mpox"),
    "virus-nipah": _credit("Large_flying_foxes_(Pteropus_vampyrus)_in_flight_from_Pulau_Kalong_Rinca.jpg", "Charles J. Sharp", "CC BY-SA 4.0", "Kalong (Pteropus), reservoir virus Nipah"),
    "virus-zika": _credit("Zika_EM_CDC_20541.png", "CDC/Cynthia Goldsmith", PD, "Virus Zika"),
    "pertusis": _credit("Bordetella_pertussis.jpg", "CDC", PD, "Bakteri Bordetella pertussis"),
    "polio-afp": _credit("Kenya_Polio_Vaccination_Launch_(9308090393).jpg", "USAID in Africa", PD, "Imunisasi polio"),
    "rabies": _credit("Dog_with_rabies.jpg", "CDC/Barbara Andrews", PD, "Anjing dengan rabies"),
    "sars-mers": _credit("MERS-CoV_electron_micrograph1.jpg", "Metcalfe, Goldsmith, Tamin (CDC)", PD, "Virus MERS-CoV"),
    "schistosomiasis": _credit("Schistosoma_mansoni_trematodes.jpg", "CDC", PD, "Cacing Schistosoma mansoni"),
    "tuberkulosis": _credit("TB_Culture.jpg", "CDC/Dr. George Kubica", PD, "Biakan Mycobacterium tuberculosis"),
}


def disease_photo(disease) -> dict | None:
    from django.contrib.staticfiles import finders

    code = getattr(disease, "code", "") or ""
    credit = DISEASE_PHOTO_CREDITS.get(code)
    path = f"img/diseases/photos/{code}.jpg"
    if not credit or not finders.find(path):
        return None
    return {"file": path, **credit}
