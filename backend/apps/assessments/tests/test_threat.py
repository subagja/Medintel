from django.test import SimpleTestCase

from apps.assessments.services.threat import (
    THREAT_CONFIDENCE_MATRIX,
    calculate_threat,
    follow_up_for,
    threat_level_for_score,
)


class ThreatScoreTests(SimpleTestCase):
    def test_weights_and_bounds(self):
        low = calculate_threat(disease_character=1, magnitude=1, development=1, regional_context=1)
        high = calculate_threat(disease_character=3, magnitude=3, development=3, regional_context=3)
        self.assertEqual(low.score, 1.0)
        self.assertEqual(high.score, 3.0)
        mixed = calculate_threat(disease_character=3, magnitude=2, development=1, regional_context=2)
        # 3*0.35 + 2*0.25 + 1*0.20 + 2*0.20 = 2.15
        self.assertEqual(mixed.score, 2.15)
        self.assertEqual(mixed.level, "medium")

    def test_level_thresholds(self):
        self.assertEqual(threat_level_for_score(1.69), "low")
        self.assertEqual(threat_level_for_score(1.70), "medium")
        self.assertEqual(threat_level_for_score(2.29), "medium")
        self.assertEqual(threat_level_for_score(2.30), "high")

    def test_direct_high_rule_overrides_score(self):
        result = calculate_threat(
            disease_character=3, magnitude=1, development=1, regional_context=1,
            direct_high=True, direct_high_reason="uji",
        )
        self.assertEqual(result.level, "high")
        self.assertLess(result.score, 2.30)

    def test_rejects_values_outside_1_to_3(self):
        with self.assertRaises(ValueError):
            calculate_threat(disease_character=4, magnitude=1, development=1, regional_context=1)

    def test_matrix_covers_all_combinations(self):
        for threat in ("low", "medium", "high"):
            for confidence in ("low", "medium", "high"):
                self.assertIn((threat, confidence), THREAT_CONFIDENCE_MATRIX)
        # Naskah Bab III Tabel 6.
        self.assertEqual(follow_up_for("high", "high"), "report")
        self.assertEqual(follow_up_for("high", "low"), "verify")
        self.assertEqual(follow_up_for("medium", "low"), "monitor")
        self.assertEqual(follow_up_for("low", "high"), "monitor")
        self.assertEqual(follow_up_for("low", "low"), "close")
        self.assertEqual(THREAT_CONFIDENCE_MATRIX[("medium", "low")][0], "Diverifikasi bila berulang")
