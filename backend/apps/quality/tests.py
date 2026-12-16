from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.utils import timezone

from apps.accounts.permissions import Roles
from apps.articles.models import Article
from apps.assessments.models import ArticleValidationAssessment
from apps.collection.models import CollectionJob, CollectionJobItem
from apps.entities.models import (
    ArticleDisease,
    ArticleFact,
    ArticleLocation,
    Disease,
    ValidationStatus,
)
from apps.locations.models import Location
from apps.signals.models import Signal, SignalHistory
from apps.sources.models import Source

from .criteria import UAT_TASKS, criteria_for
from .models import EvaluationRecord
from .services import build_quality_report, completion_blockers


User = get_user_model()


class QualityEvaluationTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        self.analyst = self._user("quality-analyst", Roles.ANALYST)
        self.reviewer = self._user("quality-reviewer", Roles.REVIEWER)
        self.viewer = self._user("quality-viewer", Roles.VIEWER)
        self.source = Source.objects.create(
            name="Media Mutu",
            code="media-mutu",
            domain="mutu.example.com",
            base_url="https://mutu.example.com",
            source_type=Source.SourceType.NATIONAL_MEDIA,
            is_verified=True,
        )
        self.disease = Disease.objects.create(name="DBD Mutu", code="dbd-mutu")
        self.location = Location.objects.create(
            name="Kota Mutu",
            administrative_level=Location.AdministrativeLevel.CITY,
            country_code="ID",
        )

    def _user(self, username, role):
        user = User.objects.create_user(username=username, password="test-password-123")
        group, _ = Group.objects.get_or_create(name=role)
        user.groups.add(group)
        return user

    def _article(self, sequence):
        article = Article.objects.create(
            source=self.source,
            original_url=f"https://mutu.example.com/article-{sequence}",
            normalized_url=f"https://mutu.example.com/article-{sequence}",
            title=f"Artikel mutu {sequence}",
            content_text="Pelaporan kasus DBD di Kota Mutu.",
            content_hash=f"{sequence:064x}",
            processing_status=Article.ProcessingStatus.PROCESSED,
        )
        now = timezone.now()
        Article.objects.filter(pk=article.pk).update(
            published_at=now - timedelta(hours=5),
            crawled_at=now - timedelta(hours=2),
        )
        article.refresh_from_db()
        return article

    def _signal(self, sequence, status=Signal.Status.NEEDS_REVIEW):
        return Signal.objects.create(
            code=f"SIG-Q-{sequence:04d}",
            title=f"Indikasi mutu {sequence}",
            summary="Indikasi untuk pengujian pusat mutu.",
            primary_disease=self.disease,
            primary_location=self.location,
            status=status,
        )

    def _query(self):
        return f"?date_from={self.today}&date_to={self.today}"

    def test_metrics_use_analyst_review_outcomes_and_signal_decisions(self):
        article_one = self._article(1)
        article_two = self._article(2)
        article_three = self._article(3)
        now = timezone.now()
        for article, status in (
            (article_one, ValidationStatus.VALIDATED),
            (article_two, ValidationStatus.CORRECTED),
            (article_three, ValidationStatus.REJECTED),
        ):
            ArticleDisease.objects.create(
                article=article,
                disease=self.disease,
                validation_status=status,
                validated_by=self.analyst,
                validated_at=now,
            )
        ArticleLocation.objects.create(
            article=article_one,
            location=self.location,
            validation_status=ValidationStatus.VALIDATED,
            validated_by=self.analyst,
            validated_at=now,
        )
        ArticleFact.objects.create(
            article=article_one,
            disease=self.disease,
            location=self.location,
            validation_status=ValidationStatus.CORRECTED,
            validated_by=self.analyst,
            validated_at=now,
        )
        accepted = self._signal(1)
        rejected = self._signal(2)
        SignalHistory.objects.create(
            signal=accepted,
            from_status=Signal.Status.UNDER_REVIEW,
            to_status=Signal.Status.VALIDATED,
            changed_by=self.reviewer,
        )
        SignalHistory.objects.create(
            signal=rejected,
            from_status=Signal.Status.UNDER_REVIEW,
            to_status=Signal.Status.REJECTED,
            changed_by=self.reviewer,
        )

        report = build_quality_report(self.today, self.today)
        metrics = report["metric_map"]
        self.assertEqual(metrics["disease_exact_rate"]["value"], 33.3)
        self.assertEqual(metrics["disease_correction_rate"]["value"], 33.3)
        self.assertEqual(metrics["location_exact_rate"]["value"], 100.0)
        self.assertEqual(metrics["fact_correction_rate"]["value"], 100.0)
        self.assertEqual(metrics["signal_validity_rate"]["value"], 50.0)

    def test_collection_funnel_and_publication_latency_are_computed(self):
        article = self._article(11)
        job = CollectionJob.objects.create(
            source=self.source,
            job_type=CollectionJob.JobType.CRAWLER,
            status=CollectionJob.Status.COMPLETED,
        )
        CollectionJobItem.objects.create(
            collection_job=job,
            article=article,
            original_url=article.original_url,
            normalized_url=article.normalized_url,
            status=CollectionJobItem.Status.CREATED,
        )
        CollectionJobItem.objects.create(
            collection_job=job,
            original_url="https://mutu.example.com/duplicate",
            status=CollectionJobItem.Status.DUPLICATE,
        )
        ArticleValidationAssessment.objects.create(
            article=article,
            validation_status=ArticleValidationAssessment.ValidationStatus.VALIDATED,
            source_reliability=ArticleValidationAssessment.SourceReliability.B,
            information_credibility=2,
            evaluated_by=self.analyst,
        )
        report = build_quality_report(self.today, self.today)
        metrics = report["metric_map"]
        self.assertEqual(metrics["collection_candidates"]["value"], 2)
        self.assertEqual(metrics["collection_yield_rate"]["value"], 50.0)
        self.assertEqual(metrics["collection_duplicate_rate"]["value"], 50.0)
        self.assertEqual(metrics["publication_to_collection_hours"]["value"], 3.0)
        self.assertEqual(metrics["article_validity_rate"]["value"], 100.0)

    def test_uat_requires_all_scores_tasks_and_findings_before_completion(self):
        evaluation = EvaluationRecord.objects.create(
            code=f"UAT-{self.today.year}-0001",
            evaluation_type=EvaluationRecord.EvaluationType.UAT,
            evaluator_name="Pengguna Uji",
            evaluator_role="Analis",
            evaluation_date=self.today,
            scores={},
            task_results={},
            created_by=self.analyst,
        )
        blockers = completion_blockers(evaluation)
        self.assertEqual(len(blockers), 3)


class TechnicalPerformancePageTests(TestCase):
    def setUp(self):
        from django.contrib.auth import get_user_model
        from django.contrib.auth.models import Group

        user = get_user_model().objects.create_user("viewer_kt", password="x")
        user.groups.add(Group.objects.get_or_create(name="Viewer")[0])
        self.client.force_login(user)

    def test_page_and_csv(self):
        from django.urls import reverse

        url = reverse("dashboard:technical-performance")
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Kinerja Teknis")
        csv_response = self.client.get(url + "?format=csv")
        self.assertEqual(csv_response.status_code, 200)
        self.assertIn("text/csv", csv_response["Content-Type"])
