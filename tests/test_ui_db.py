import unittest
from unittest.mock import patch

from ui.db import _attach_recommendations


class PublicCatalogQualityTests(unittest.TestCase):
    @patch("ui.db.fetch_by_ids", side_effect=[[], []])
    def test_bad_recommendations_are_excluded_from_public_catalog(self, _fetch_by_ids):
        products = [
            {
                "product_id": "product-1",
                "canonical_name": "예시브랜드 무선 이어폰",
                "brand": "예시브랜드",
                "model": "Model 100",
                "identity_score": 90,
            }
        ]
        recommendations = [
            {
                "recommendation_id": "bad",
                "product_id": "product-1",
                "reason": "무상제공 상품입니다",
                "pros": [],
            },
            {
                "recommendation_id": "good",
                "product_id": "product-1",
                "reason": "가벼운 무게와 안정적인 연결로 출퇴근이 편해집니다",
                "pros": ["가벼운 무게"],
            },
        ]

        catalog = _attach_recommendations(products, recommendations)

        self.assertEqual(
            [rec["recommendation_id"] for rec in catalog[0]["recommendations"]],
            ["good"],
        )


if __name__ == "__main__":
    unittest.main()
