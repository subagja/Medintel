from types import SimpleNamespace

from django.contrib.staticfiles import finders
from django.test import SimpleTestCase

from apps.entities.disease_infographic import (
    DISEASE_PHOTO_CREDITS,
    disease_photo,
)


class DiseasePhotoTests(SimpleTestCase):
    def test_every_credited_photo_file_exists(self):
        for code in DISEASE_PHOTO_CREDITS:
            with self.subTest(code=code):
                self.assertTrue(finders.find(f"img/diseases/photos/{code}.jpg"))

    def test_photo_carries_attribution(self):
        photo = disease_photo(SimpleNamespace(code="covid-19"))
        self.assertEqual(photo["file"], "img/diseases/photos/covid-19.jpg")
        self.assertEqual(photo["license"], "CC BY 2.0")
        self.assertTrue(photo["source_url"].startswith("https://commons.wikimedia.org/wiki/File:"))

    def test_unknown_disease_has_no_photo(self):
        self.assertIsNone(disease_photo(SimpleNamespace(code="tidak-ada")))
