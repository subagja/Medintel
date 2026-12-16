from django import forms
from django.db.models import Case, IntegerField, Value, When
from django.utils import timezone

from apps.entities.models import (
    ArticleDisease,
    ArticleLocation,
    Disease,
    DiseaseCandidate,
)
from apps.locations.models import Location

from .models import (
    ALLOWED_INFORMATION_CREDIBILITY,
    ALLOWED_SOURCE_RELIABILITY,
    ArticleValidationAssessment,
    IntelligenceRecommendation,
    cap_admiralty,
)


class ArticleValidationAssessmentForm(forms.ModelForm):
    class Meta:
        model = ArticleValidationAssessment
        fields = [
            "validation_status",
            "source_reliability",
            "information_credibility",
            "relevance_notes",
            "assessment_notes",
        ]
        widgets = {
            "validation_status": forms.Select(
                attrs={
                    "class": "form-select",
                }
            ),
            "source_reliability": forms.Select(
                attrs={
                    "class": "form-select",
                    "id": "id_source_reliability",
                }
            ),
            "information_credibility": forms.Select(
                attrs={
                    "class": "form-select",
                    "id": "id_information_credibility",
                }
            ),
            "relevance_notes": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": (
                        "Tuliskan hasil pemeriksaan relevansi artikel."
                    ),
                }
            ),
            "assessment_notes": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                    "placeholder": (
                        "Tuliskan dasar pemberian nilai A–F dan 1–6."
                    ),
                }
            ),
        }
        labels = {
            "validation_status": "Status validasi",
            "source_reliability": "Reliabilitas sumber",
            "information_credibility": "Kredibilitas informasi",
            "relevance_notes": "Catatan validasi",
            "assessment_notes": "Catatan analis",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Artikel open source dinilai paling tinggi C3.
        self.fields["source_reliability"].choices = [
            choice
            for choice in self.fields["source_reliability"].choices
            if choice[0] in ALLOWED_SOURCE_RELIABILITY
        ]
        self.fields["information_credibility"].choices = [
            choice
            for choice in self.fields["information_credibility"].choices
            if choice[0] in ALLOWED_INFORMATION_CREDIBILITY
            or str(choice[0]) in {str(v) for v in ALLOWED_INFORMATION_CREDIBILITY}
        ]
        if self.instance and self.instance.pk and not self.is_bound:
            capped = cap_admiralty(
                self.instance.source_reliability,
                self.instance.information_credibility,
            )
            self.initial["source_reliability"] = capped[0]
            self.initial["information_credibility"] = capped[1]

    def clean(self):
        cleaned_data = super().clean()

        validation_status = cleaned_data.get("validation_status")
        relevance_notes = cleaned_data.get("relevance_notes", "").strip()
        assessment_notes = cleaned_data.get("assessment_notes", "").strip()
        source_reliability = cleaned_data.get("source_reliability")
        information_credibility = cleaned_data.get(
            "information_credibility"
        )

        if (
            validation_status
            == ArticleValidationAssessment.ValidationStatus.REJECTED
            and not relevance_notes
        ):
            self.add_error(
                "relevance_notes",
                "Alasan penolakan wajib diisi.",
            )

        requires_assessment_notes = (
            source_reliability
            in {
                ArticleValidationAssessment.SourceReliability.D,
                ArticleValidationAssessment.SourceReliability.E,
            }
            or information_credibility in {4, 5}
        )

        if requires_assessment_notes and not assessment_notes:
            self.add_error(
                "assessment_notes",
                (
                    "Catatan analis wajib diisi untuk nilai "
                    "reliabilitas D/E atau kredibilitas 4/5."
                ),
            )

        return cleaned_data


class ArticleValidationStatusForm(forms.ModelForm):
    """Form khusus tab Validasi agar field tab lain tidak menghambat submit."""

    class Meta:
        model = ArticleValidationAssessment
        fields = [
            "validation_status",
            "relevance_notes",
        ]
        widgets = {
            "validation_status": forms.Select(
                attrs={"class": "form-select"}
            ),
            "relevance_notes": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": (
                        "Tuliskan hasil pemeriksaan relevansi artikel."
                    ),
                }
            ),
        }
        labels = {
            "validation_status": "Status validasi",
            "relevance_notes": "Catatan validasi",
        }

    information_type = forms.ChoiceField(
        label="Kategori informasi",
        required=False,
        choices=[
            ("", "Pilih kategori"),
            ("case_event", "Kejadian penyakit"),
            ("risk_indicator", "Faktor risiko"),
            ("prevention_response", "Pencegahan / respons"),
        ],
        widget=forms.Select(attrs={"class": "form-select"}),
        help_text=(
            "Kategori dikonfirmasi bersama status Tervalidasi; tidak perlu "
            "membuka halaman Ekstraksi."
        ),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Kategori hanya ditampilkan bila belum dikonfirmasi.
        self.category_confirmed = True
        article = getattr(self.instance, "article", None) if self.instance.pk else None
        if article is None:
            try:
                article = self.instance.article
            except Exception:  # noqa: BLE001
                article = None
        if article is None:
            return
        from apps.assessments.services.ai_information_type import suggestion_for
        from apps.assessments.services.information_type_review import (
            confirmed_information_type,
        )

        confirmed = confirmed_information_type(article)
        self.category_confirmed = bool(confirmed)
        if confirmed:
            self.initial.setdefault("information_type", confirmed)
        else:
            suggestion = suggestion_for(article)
            if suggestion and suggestion.get("category") in dict(
                self.fields["information_type"].choices
            ):
                self.initial.setdefault("information_type", suggestion["category"])

    def clean(self):
        cleaned_data = super().clean()
        if (
            cleaned_data.get("validation_status")
            == ArticleValidationAssessment.ValidationStatus.REJECTED
            and not cleaned_data.get("relevance_notes", "").strip()
        ):
            self.add_error(
                "relevance_notes",
                "Alasan penolakan wajib diisi.",
            )
        return cleaned_data


class DiseaseCandidateForm(forms.ModelForm):
    class Meta:
        model = DiseaseCandidate
        fields = [
            "proposed_name",
            "canonical_name",
            "agent_type",
            "justification",
        ]
        labels = {
            "proposed_name": "Nama penyakit yang benar",
            "canonical_name": "Nama baku / internasional",
            "agent_type": "Jenis agen",
            "justification": "Dasar pengajuan",
        }
        widgets = {
            "proposed_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Contoh: Coccidioidomycosis",
                    "autocomplete": "off",
                }
            ),
            "canonical_name": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "placeholder": "Opsional jika sama dengan nama di atas",
                    "autocomplete": "off",
                }
            ),
            "agent_type": forms.Select(attrs={"class": "form-select"}),
            "justification": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Tuliskan bukti singkat dari artikel.",
                }
            ),
        }

    def clean_proposed_name(self):
        name = self.cleaned_data["proposed_name"].strip()
        if Disease.objects.filter(name__iexact=name, is_active=True).exists():
            raise forms.ValidationError(
                "Penyakit ini sudah tersedia. Pilih dari daftar penyakit utama."
            )
        return name


class DiseaseCandidateReviewForm(forms.Form):
    disease_candidate_id = forms.UUIDField(widget=forms.HiddenInput())
    candidate_review_notes = forms.CharField(
        label="Catatan keputusan",
        strip=True,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": "Jelaskan dasar persetujuan atau penolakan.",
            }
        ),
    )


class NewCountryLocationForm(forms.Form):
    location_level = forms.ChoiceField(
        label="Jenis lokasi",
        choices=(
            (Location.AdministrativeLevel.COUNTRY, "Negara"),
            (Location.AdministrativeLevel.PROVINCE, "Provinsi / negara bagian"),
            (Location.AdministrativeLevel.CITY, "Kota"),
            (Location.AdministrativeLevel.REGENCY, "Kabupaten / wilayah setara"),
        ),
        initial=Location.AdministrativeLevel.COUNTRY,
        required=False,
        widget=forms.Select(
            attrs={
                "class": "form-select",
                "data-new-location-level": "true",
            }
        ),
    )
    location_name = forms.CharField(
        label="Nama lokasi",
        max_length=200,
        required=False,
        strip=True,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Contoh: Israel atau California",
                "autocomplete": "off",
            }
        ),
    )
    country_name = forms.CharField(
        label="Negara induk",
        max_length=200,
        required=False,
        strip=True,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Contoh: United States",
                "autocomplete": "country-name",
                "data-parent-country-name": "true",
            }
        ),
    )
    country_code = forms.CharField(
        label="Kode negara ISO (2 huruf)",
        min_length=2,
        max_length=2,
        strip=True,
        widget=forms.TextInput(
            attrs={
                "class": "form-control text-uppercase",
                "placeholder": "Contoh: IL",
                "autocomplete": "off",
                "inputmode": "text",
                "maxlength": "2",
            }
        ),
    )
    country_notes = forms.CharField(
        label="Dasar penetapan lokasi",
        required=True,
        strip=True,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": (
                    "Contoh: Artikel menyebut kejadian dan angka kasus "
                    "secara tegas terjadi di Israel."
                ),
            }
        ),
        error_messages={
            "required": "Dasar penetapan lokasi wajib diisi.",
        },
    )

    def clean_country_code(self):
        code = self.cleaned_data["country_code"].strip().upper()
        if not code.isalpha() or len(code) != 2:
            raise forms.ValidationError(
                "Gunakan kode negara ISO yang terdiri dari 2 huruf."
            )
        return code

    def clean(self):
        cleaned_data = super().clean()
        # Pada POST dari UI/payload versi lama field opsional yang tidak
        # dikirim dibersihkan menjadi string kosong, sehingga argumen default
        # pada dict.get() tidak pernah dipakai. Perlakukan nilai kosong sebagai
        # level negara agar country_name tetap kompatibel sebagai nama lokasi.
        level = (
            cleaned_data.get("location_level")
            or Location.AdministrativeLevel.COUNTRY
        )
        cleaned_data["location_level"] = level
        location_name = (cleaned_data.get("location_name") or "").strip()
        country_name = (cleaned_data.get("country_name") or "").strip()

        # Kompatibilitas payload versi lama: field country_name sebelumnya
        # sekaligus dipakai sebagai nama lokasi negara.
        if level == Location.AdministrativeLevel.COUNTRY:
            location_name = location_name or country_name
            country_name = location_name
        elif not country_name:
            self.add_error(
                "country_name",
                "Negara induk wajib diisi untuk wilayah di bawah negara.",
            )

        if not location_name:
            self.add_error("location_name", "Nama lokasi wajib diisi.")

        cleaned_data["location_name"] = location_name
        cleaned_data["country_name"] = country_name
        return cleaned_data


def _title_suggestion(article, relations, entity_of):
    """Entitas yang namanya/mention-nya muncul di judul; tie-break keyakinan.

    Hanya mengisi nilai awal form sebagai saran. Analis tetap memeriksa dan
    menekan Simpan; tidak ada data yang ditulis otomatis.
    """
    title = (article.title or "").casefold()
    if not title:
        return None
    in_title = []
    for relation in relations:
        entity = entity_of(relation)
        names = {
            (getattr(entity, "name", "") or "").casefold(),
            (getattr(relation, "mention_text", "") or "").casefold(),
        }
        if any(name and name in title for name in names):
            in_title.append(relation)
    if not in_title:
        return None
    in_title.sort(key=lambda relation: -(relation.confidence_score or 0))
    return entity_of(in_title[0])


class PrimaryArticleDiseaseForm(forms.Form):
    primary_disease = forms.ModelChoiceField(
        queryset=Disease.objects.none(),
        label="Penyakit utama",
        empty_label="Pilih penyakit utama",
        widget=forms.Select(
            attrs={
                "class": "form-select",
                "id": "id_primary_disease",
            }
        ),
    )

    disease_correction_notes = forms.CharField(
        label="Dasar penetapan penyakit",
        required=True,
        strip=True,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": "Tuliskan alasan pemilihan penyakit utama.",
            }
        ),
        error_messages={
            "required": "Dasar penetapan penyakit wajib diisi.",
        },
    )

    def __init__(self, *args, article, **kwargs):
        super().__init__(*args, **kwargs)

        candidate_ids = list(
            ArticleDisease.objects.filter(
                article=article,
            ).values_list(
                "disease_id",
                flat=True,
            )
        )

        self.candidate_ids = set(candidate_ids)

        queryset = (
            Disease.objects.filter(is_active=True)
            .annotate(
                article_candidate_order=Case(
                    When(
                        pk__in=candidate_ids,
                        then=Value(0),
                    ),
                    default=Value(1),
                    output_field=IntegerField(),
                ),
            )
            .order_by(
                "article_candidate_order",
                "name",
            )
        )

        disease_field = self.fields["primary_disease"]
        disease_field.queryset = queryset
        disease_field.label_from_instance = (
            self._disease_label
        )

        current_primary_ids = list(
            ArticleDisease.objects.filter(
                article=article,
                is_primary=True,
            ).values_list(
                "disease_id",
                flat=True,
            )
        )

        if len(current_primary_ids) == 1:
            self.initial.setdefault(
                "primary_disease",
                current_primary_ids[0],
            )
            # Alasan lama ditampilkan kembali setelah redirect/refresh.
            # Jangan mengisi form bound (POST) dari data DB secara paksa.
            saved = ArticleDisease.objects.filter(
                article=article,
                is_primary=True,
                disease_id=current_primary_ids[0],
            ).first()
            if saved and saved.validation_notes and not self.is_bound:
                self.initial.setdefault(
                    "disease_correction_notes", saved.validation_notes,
                )
        elif len(candidate_ids) == 1:
            self.initial.setdefault(
                "primary_disease",
                candidate_ids[0],
            )
            self.suggestion_reason = "satu-satunya penyakit yang terdeteksi"
        else:
            suggested = _title_suggestion(
                article,
                ArticleDisease.objects.filter(article=article)
                .exclude(validation_status="rejected")
                .select_related("disease"),
                lambda relation: relation.disease,
            )
            if suggested is not None:
                self.initial.setdefault("primary_disease", suggested.pk)
                self.suggestion_reason = "disebut di judul artikel"
        if getattr(self, "suggestion_reason", "") and not self.is_bound:
            self.initial.setdefault(
                "disease_correction_notes",
                f"Saran sistem: {self.suggestion_reason}. Diperiksa analis.",
            )

    def _disease_label(self, disease: Disease) -> str:
        prefix = (
            "Terdeteksi — "
            if disease.pk in self.candidate_ids
            else ""
        )

        return f"{prefix}{disease}"


class PrimaryArticleLocationForm(forms.Form):
    primary_location = forms.ModelChoiceField(
        queryset=Location.objects.none(),
        label="Lokasi kejadian utama",
        empty_label="Pilih lokasi utama",
        widget=forms.Select(
            attrs={
                "class": "form-select",
                "id": "id_primary_location",
                "data-location-autocomplete-select": "true",
            }
        ),
        help_text=(
            "Lokasi yang terdeteksi pada artikel ditampilkan paling "
            "atas. Lokasi lain tetap disimpan sebagai konteks."
        ),
    )

    correction_notes = forms.CharField(
        label="Dasar koreksi lokasi",
        required=True,
        strip=True,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": (
                    "Contoh: Angka kasus pada artikel secara tegas "
                    "merujuk Kabupaten Tangerang."
                ),
            }
        ),
        error_messages={
            "required": "Dasar koreksi lokasi wajib diisi.",
        },
    )

    def __init__(self, *args, article, **kwargs):
        super().__init__(*args, **kwargs)

        candidate_ids = list(
            ArticleLocation.objects.filter(
                article=article,
            ).values_list(
                "location_id",
                flat=True,
            )
        )

        self.candidate_ids = set(candidate_ids)

        queryset = (
            Location.objects.filter(
                is_active=True,
                administrative_level__in=[
                    Location.AdministrativeLevel.COUNTRY,
                    Location.AdministrativeLevel.PROVINCE,
                    Location.AdministrativeLevel.REGENCY,
                    Location.AdministrativeLevel.CITY,
                ],
            )
            .select_related("parent")
            .annotate(
                article_candidate_order=Case(
                    When(
                        pk__in=candidate_ids,
                        then=Value(0),
                    ),
                    default=Value(1),
                    output_field=IntegerField(),
                ),
                country_order=Case(
                    When(country_code="ID", then=Value(0)),
                    default=Value(1),
                    output_field=IntegerField(),
                ),
                administrative_order=Case(
                    When(
                        administrative_level__in=[
                            Location.AdministrativeLevel.REGENCY,
                            Location.AdministrativeLevel.CITY,
                        ],
                        then=Value(0),
                    ),
                    When(
                        administrative_level=(
                            Location.AdministrativeLevel.PROVINCE
                        ),
                        then=Value(1),
                    ),
                    default=Value(2),
                    output_field=IntegerField(),
                ),
            )
            .order_by(
                "article_candidate_order",
                "country_order",
                "country_code",
                "administrative_order",
                "parent__name",
                "name",
            )
        )

        location_field = self.fields["primary_location"]
        location_field.queryset = queryset
        location_field.label_from_instance = (
            self._location_label
        )

        current_primary_ids = list(
            ArticleLocation.objects.filter(
                article=article,
                is_primary=True,
            ).values_list(
                "location_id",
                flat=True,
            )
        )

        if len(current_primary_ids) == 1:
            self.initial.setdefault(
                "primary_location",
                current_primary_ids[0],
            )
            saved = ArticleLocation.objects.filter(
                article=article,
                is_primary=True,
                location_id=current_primary_ids[0],
            ).first()
            if saved and saved.validation_notes and not self.is_bound:
                self.initial.setdefault(
                    "correction_notes", saved.validation_notes,
                )
        elif len(candidate_ids) == 1:
            self.initial.setdefault(
                "primary_location",
                candidate_ids[0],
            )
            self.suggestion_reason = "satu-satunya lokasi yang terdeteksi"
        else:
            suggested = _title_suggestion(
                article,
                ArticleLocation.objects.filter(article=article)
                .exclude(validation_status="rejected")
                .select_related("location"),
                lambda relation: relation.location,
            )
            if suggested is not None:
                self.initial.setdefault("primary_location", suggested.pk)
                self.suggestion_reason = "disebut di judul artikel"
        if getattr(self, "suggestion_reason", "") and not self.is_bound:
            self.initial.setdefault(
                "correction_notes",
                f"Saran sistem: {self.suggestion_reason}. Diperiksa analis.",
            )

    def _location_label(self, location: Location) -> str:
        prefix = (
            "Terdeteksi — "
            if location.pk in self.candidate_ids
            else ""
        )

        country_suffix = (
            ""
            if location.country_code == "ID"
            else f" [{location.country_code}]"
        )
        return f"{prefix}{location}{country_suffix}"


SCORE_1_TO_5_CHOICES = [
    ("", "Pilih skor 1–5"),
    (1, "1 — Sangat rendah"),
    (2, "2 — Rendah"),
    (3, "3 — Sedang"),
    (4, "4 — Tinggi"),
    (5, "5 — Sangat tinggi"),
]

QUALITY_SCORE_CHOICES = [
    ("", "Pilih tingkat kualitas"),
    (0.20, "20% — Sangat rendah"),
    (0.40, "40% — Rendah"),
    (0.60, "60% — Sedang"),
    (0.80, "80% — Tinggi"),
    (1.00, "100% — Sangat tinggi"),
]


def _threat_choices(component):
    from .services.threat import THREAT_RUBRIC

    return [
        (value, f"{value} - {THREAT_RUBRIC[component][value]}")
        for value in (1, 2, 3)
    ]


class SignalThreatAssessmentForm(forms.Form):
    threat_disease_character = forms.TypedChoiceField(
        label="Karakter penyakit (35%)",
        choices=lambda: _threat_choices("disease_character"),
        coerce=int,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    threat_magnitude = forms.TypedChoiceField(
        label="Besaran kejadian (25%)",
        choices=lambda: _threat_choices("magnitude"),
        coerce=int,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    threat_development = forms.TypedChoiceField(
        label="Perkembangan kejadian (20%)",
        choices=lambda: _threat_choices("development"),
        coerce=int,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    threat_regional_context = forms.TypedChoiceField(
        label="Konteks wilayah (20%)",
        choices=lambda: _threat_choices("regional_context"),
        coerce=int,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    threat_direct_high = forms.BooleanField(
        label="Terapkan aturan langsung-tinggi (kasus pertama di Indonesia / perhatian kedaruratan internasional)",
        required=False,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )
    threat_direct_high_reason = forms.CharField(
        label="Alasan aturan langsung-tinggi",
        required=False,
        strip=True,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    information_completeness_score = forms.TypedChoiceField(
        label="Kelengkapan informasi",
        choices=QUALITY_SCORE_CHOICES,
        coerce=float,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    evidence_consistency_score = forms.TypedChoiceField(
        label="Konsistensi bukti",
        choices=QUALITY_SCORE_CHOICES,
        coerce=float,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    analytical_judgement = forms.CharField(
        label="Judgement analitis",
        strip=True,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": (
                    "Nilai arti indikasi, kecenderungan, dan alasan tingkat "
                    "perhatian yang dipilih."
                ),
            }
        ),
    )
    implications = forms.CharField(
        label="Implikasi",
        required=False,
        strip=True,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 3}
        ),
    )
    recommended_actions = forms.CharField(
        label="Rekomendasi tindakan",
        required=False,
        strip=True,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 3}
        ),
    )
    assumptions = forms.CharField(
        label="Asumsi",
        required=False,
        strip=True,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 2}
        ),
    )
    limitations = forms.CharField(
        label="Keterbatasan dan gap informasi",
        required=False,
        strip=True,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 2}
        ),
    )
    def clean(self):
        cleaned = super().clean()
        if cleaned.get("threat_direct_high") and not cleaned.get(
            "threat_direct_high_reason"
        ):
            self.add_error(
                "threat_direct_high_reason",
                "Tuliskan alasan penerapan aturan langsung-tinggi.",
            )
        return cleaned

    apply_recommendation_now = forms.BooleanField(
        label="Langsung terima rekomendasi prioritas & keyakinan",
        help_text=(
            "Memakai judgement analitis di atas sebagai dasar keputusan, "
            "sehingga tidak perlu konfirmasi terpisah. Kosongkan bila ingin "
            "meninjau hasil skor dulu."
        ),
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )


class ApplyAssessmentRecommendationForm(forms.Form):
    follow_up_decision = forms.ChoiceField(
        label="Tindak lanjut yang Anda pilih",
        required=False,
        choices=[
            ("close", "Ditutup"),
            ("monitor", "Dipantau"),
            ("verify", "Perlu verifikasi (telusuri sumber tambahan/resmi)"),
            ("report", "Dilaporkan"),
        ],
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    decision_notes = forms.CharField(
        label="Dasar keputusan analis",
        strip=True,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 2,
                "placeholder": (
                    "Jelaskan alasan menerima rekomendasi prioritas dan "
                    "tingkat keyakinan."
                ),
            }
        ),
    )


class EarlyWarningIssueForm(forms.Form):
    title = forms.CharField(
        label="Judul peringatan",
        max_length=500,
        strip=True,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Judul ringkas peringatan dini internal",
            }
        ),
    )
    summary = forms.CharField(
        label="Ringkasan eksekutif",
        strip=True,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": (
                    "Ringkas kejadian, penyakit, lokasi, dan bukti utama."
                ),
            }
        ),
    )
    recommended_actions = forms.CharField(
        label="Rekomendasi tindakan",
        strip=True,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": (
                    "Tindakan verifikasi, pemantauan, atau koordinasi yang "
                    "perlu dilakukan."
                ),
            }
        ),
    )
    decision_notes = forms.CharField(
        label="Dasar penerbitan analis",
        strip=True,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": (
                    "Jelaskan alasan assessment layak diterbitkan sebagai "
                    "peringatan dini internal."
                ),
            }
        ),
    )


class EarlyWarningCloseForm(forms.Form):
    closure_notes = forms.CharField(
        label="Dasar penutupan",
        strip=True,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": (
                    "Jelaskan bukti atau perkembangan yang mendasari "
                    "penutupan peringatan."
                ),
            }
        ),
    )
    close_signal = forms.BooleanField(
        label="Tutup juga indikasi dan assessment terkait",
        help_text=(
            "Pilih bila kejadian sudah selesai atau peringatan ini hanya uji "
            "coba. Assessment tidak lagi dihitung aktif dan level ancaman "
            "dashboard ikut diperbarui."
        ),
        required=False,
        initial=True,
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )


class IntelligenceRecommendationDraftForm(forms.Form):
    title = forms.CharField(
        label="Judul rekomendasi",
        max_length=500,
        strip=True,
        widget=forms.TextInput(attrs={"class": "form-control"}),
    )
    situation_summary = forms.CharField(
        label="Ringkasan situasi",
        strip=True,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 4}
        ),
    )
    objective = forms.CharField(
        label="Tujuan yang ingin dicapai",
        strip=True,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 3}
        ),
    )
    recommended_action = forms.CharField(
        label="Tindakan yang direkomendasikan",
        strip=True,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": (
                    "Tuliskan tindakan spesifik, dapat dilaksanakan, dan "
                    "dapat ditelusuri."
                ),
            }
        ),
    )
    action_category = forms.ChoiceField(
        label="Kategori tindakan",
        choices=IntelligenceRecommendation.ActionCategory.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    urgency = forms.ChoiceField(
        label="Urgensi",
        choices=IntelligenceRecommendation.Urgency.choices,
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    target_unit = forms.CharField(
        label="Sasaran/unit yang dituju",
        max_length=500,
        strip=True,
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": (
                    "Contoh: Dinas Kesehatan Kabupaten Tangerang"
                ),
            }
        ),
    )
    due_date = forms.DateField(
        label="Tenggat tindak lanjut",
        required=False,
        widget=forms.DateInput(
            attrs={"class": "form-control", "type": "date"}
        ),
    )
    success_indicators = forms.CharField(
        label="Indikator keberhasilan",
        strip=True,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 3}
        ),
    )
    assumptions = forms.CharField(
        label="Asumsi",
        required=False,
        strip=True,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 2}
        ),
    )
    information_gaps = forms.CharField(
        label="Gap informasi",
        required=False,
        strip=True,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 2}
        ),
    )

    def clean_due_date(self):
        due_date = self.cleaned_data.get("due_date")
        if due_date and due_date < timezone.localdate():
            raise forms.ValidationError(
                "Tenggat rekomendasi tidak boleh berada di masa lalu."
            )
        return due_date


class IntelligenceRecommendationDecisionForm(forms.Form):
    decision_notes = forms.CharField(
        label="Dasar penetapan analis",
        strip=True,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": (
                    "Jelaskan mengapa rekomendasi layak ditetapkan sebagai "
                    "dukungan keputusan."
                ),
            }
        ),
    )


class IntelligenceRecommendationProgressForm(forms.Form):
    progress_notes = forms.CharField(
        label="Catatan dimulainya tindak lanjut",
        strip=True,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 2}
        ),
    )


class IntelligenceRecommendationCompleteForm(forms.Form):
    completion_notes = forms.CharField(
        label="Hasil tindak lanjut",
        strip=True,
        widget=forms.Textarea(
            attrs={
                "class": "form-control",
                "rows": 3,
                "placeholder": (
                    "Catat hasil, bukti, atau respons yang diperoleh."
                ),
            }
        ),
    )


class IntelligenceRecommendationCancelForm(forms.Form):
    cancellation_reason = forms.CharField(
        label="Alasan pembatalan",
        strip=True,
        widget=forms.Textarea(
            attrs={"class": "form-control", "rows": 3}
        ),
    )
