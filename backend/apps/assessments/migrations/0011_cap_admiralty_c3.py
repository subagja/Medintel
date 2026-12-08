from django.db import migrations


def cap_existing_assessments(apps, schema_editor):
    """Artikel open source dibatasi maksimal C3: A/B -> C, 1/2 -> 3."""
    Assessment = apps.get_model("assessments", "ArticleValidationAssessment")
    Assessment.objects.filter(source_reliability__in=["A", "B"]).update(
        source_reliability="C"
    )
    Assessment.objects.filter(information_credibility__in=[1, 2]).update(
        information_credibility=3
    )


class Migration(migrations.Migration):
    dependencies = [
        ("assessments", "0010_integratedarticleprocessingjob"),
    ]

    operations = [
        migrations.RunPython(
            cap_existing_assessments,
            migrations.RunPython.noop,
        ),
    ]
