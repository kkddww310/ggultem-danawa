import unittest

from ui.scoring import has_testimonial_support, score_product_search


class TestimonialBadgeTests(unittest.TestCase):
    def test_badge_uses_specific_benefits_or_usage_evidence(self):
        self.assertTrue(
            has_testimonial_support(
                {
                    "recommendations": [
                        {"reason": "부드러운 발림으로 건조한 피부도 들뜨지 않아요"},
                    ],
                }
            )
        )
        self.assertTrue(
            has_testimonial_support(
                {
                    "recommendations": [
                        {
                            "evidence": "가격은 절반인데 고가 모델의 흔들림 보정이 그대로라 놀랐어요",
                        },
                    ],
                }
            )
        )

    def test_badge_does_not_treat_simple_facts_as_testimony(self):
        self.assertFalse(
            has_testimonial_support(
                {
                    "recommendations": [
                        {"reason": "LOOK5 상의로 소개"},
                        {"reason": "직접 구매한 라이너"},
                    ],
                }
            )
        )

    def test_search_matches_recommendation_video_title(self):
        product = {
            "recommendations": [
                {"video": {"title": "가성비 무선 이어폰 한 달 사용기"}},
            ],
        }

        self.assertGreater(score_product_search(product, "한 달 사용기"), 0)


if __name__ == "__main__":
    unittest.main()
