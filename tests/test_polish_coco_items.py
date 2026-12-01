import contextlib
import io
import os
import unittest
from unittest.mock import Mock, patch

from scripts import polish_coco_items


class PolishCocoItemsTests(unittest.TestCase):
    def test_generic_noun_items_without_identity_are_flagged(self):
        examples = ("프라이팬", "수세미", "간절기 시즌 의류")
        for name in examples:
            with self.subTest(name=name):
                self.assertTrue(
                    polish_coco_items.is_low_quality_generic_product(
                        {"canonical_name": name, "brand": "", "model": ""}
                    )
                )

    def test_specific_brand_or_model_prevents_deletion(self):
        self.assertFalse(
            polish_coco_items.is_low_quality_generic_product(
                {"canonical_name": "프라이팬", "brand": "쿠쿠", "model": ""}
            )
        )
        self.assertFalse(
            polish_coco_items.is_low_quality_generic_product(
                {"canonical_name": "수세미", "brand": "", "model": "클린업 300"}
            )
        )

    def test_copy_polish_filter_targets_hollow_or_report_style_text(self):
        self.assertTrue(polish_coco_items.needs_copy_polish({"reason": ""}))
        self.assertTrue(
            polish_coco_items.needs_copy_polish(
                {"reason": "영상에서 소개된 제품"}
            )
        )
        self.assertTrue(
            polish_coco_items.needs_copy_polish(
                {"reason": "사용감이 부드럽고 편리함"}
            )
        )
        self.assertFalse(
            polish_coco_items.needs_copy_polish(
                {"reason": "부드러운 발림과 자연스러운 마무리로 외출 준비를 간편하게 돕는 쿠션"}
            )
        )

    def test_rewrite_validation_rejects_copied_and_shopping_style_copy(self):
        recommendation = {"reason": "부드러운 발림과 자연스러운 마무리로 외출 준비를 간편하게 돕는 쿠션"}
        with self.assertRaises(RuntimeError):
            polish_coco_items.validate_rewritten_reason(
                recommendation["reason"],
                recommendation,
            )
        with self.assertRaises(RuntimeError):
            polish_coco_items.validate_rewritten_reason(
                "가벼운 무게로 출근길에 편하게 사용하기 좋은 가방을 추천합니다",
                recommendation,
            )

    def test_bad_recommendation_filter_catches_disclosures_and_fact_only_copy(self):
        for phrase in (
            "무상제공 상품",
            "노출 의무가 있는 협찬",
            "유료광고 포함",
            "추천 이유 명시되지 않음",
            "추천 이유 없음",
            "비추천",
            "추천하지 않는 제품",
            "비추",
            "더 저렴한 대안",
            "직접 명시되어 있어 확정 가능",
            "제목과 설명에 브랜드가 나옵니다",
        ):
            with self.subTest(phrase=phrase):
                self.assertTrue(
                    polish_coco_items.is_bad_recommendation(
                        reason=phrase,
                        pros=[],
                    )
                )

        self.assertTrue(
            polish_coco_items.is_bad_recommendation(
                reason="LOOK5 상의로 소개",
                pros=[],
            )
        )
        self.assertTrue(
            polish_coco_items.is_bad_recommendation(
                reason="직접 구매한 라이너",
                pros=[],
            )
        )
        self.assertFalse(
            polish_coco_items.is_bad_recommendation(
                reason="직접 구매한 라이너, 피부에 밀착돼 번들거림을 잡아줍니다",
                pros=["번들거림을 잡아주는 보송한 마무리"],
            )
        )

    @patch.object(polish_coco_items.requests, "post")
    def test_openrouter_request_validates_length_and_timeout(self, post):
        post.return_value.ok = True
        post.return_value.json.return_value = {
            "choices": [{
                "message": {
                    "content": (
                        '{"reason":"부드러운 발림과 자연스러운 마무리로 외출 준비를 간편하게 돕는 쿠션"}'
                    )
                }
            }],
        }

        result = polish_coco_items.request_rewrite(
            "test-key",
            {"canonical_name": "브랜드 데일리 쿠션", "brand": "브랜드"},
            {"reason": "쿠션 사용감이 좋음", "pros": ["자연스러운 마무리"], "evidence": "원문 근거"},
        )

        self.assertEqual(len(result), 37)
        self.assertEqual(post.call_args.kwargs["timeout"], polish_coco_items.HTTP_TIMEOUT)
        self.assertEqual(
            post.call_args.kwargs["headers"]["Authorization"],
            "Bearer test-key",
        )

    @patch.object(polish_coco_items.requests, "post")
    def test_gemini_rotates_models_before_openrouter_fallback(self, post):
        openrouter_response = Mock(ok=True)
        openrouter_response.json.return_value = {
            "choices": [{
                "message": {
                    "content": (
                        '{"reason":"부드러운 발림과 자연스러운 마무리로 외출 준비를 간편하게 돕는 쿠션"}'
                    )
                }
            }],
        }
        rate_limited = Mock(ok=False, status_code=429, text="rate limited")
        post.side_effect = [rate_limited] * 8 + [openrouter_response]

        with patch.dict(
            os.environ,
            {"GEMINI_API_KEY": "gemini-test-key", "OPENROUTER_API_KEY": "openrouter-test-key"},
        ), patch("time.sleep"):
            result = polish_coco_items.request_rewrite(
                "openrouter-test-key",
                {"canonical_name": "브랜드 데일리 쿠션"},
                {"reason": "쿠션 사용감이 좋음", "pros": ["자연스러운 마무리"]},
            )

        self.assertEqual(len(result), 37)
        self.assertEqual(post.call_count, 9)
        requested_models = [
            post.call_args_list[index].args[0]
            for index in range(8)
        ]
        self.assertIn("gemini-flash-lite-latest", requested_models[0])
        self.assertIn("gemini-3-flash-preview", requested_models[1])
        self.assertEqual(post.call_args_list[-1].args[0], polish_coco_items.OPENROUTER_URL)

    @patch.object(polish_coco_items.requests, "delete")
    def test_delete_product_removes_recommendations_before_product(self, delete):
        delete.side_effect = [
            Mock(ok=True, text='[{"recommendation_id":"rec-1"}]', json=lambda: [{"recommendation_id": "rec-1"}]),
            Mock(ok=True, text='[{"product_id":"product-1"}]', json=lambda: [{"product_id": "product-1"}]),
        ]

        deleted_recommendations = polish_coco_items.delete_product(
            "https://example.supabase.co",
            "test-key",
            "product-1",
        )

        self.assertEqual(deleted_recommendations, 1)
        self.assertIn("/recommendations", delete.call_args_list[0].args[0])
        self.assertIn("/products", delete.call_args_list[1].args[0])

    @patch.object(polish_coco_items, "patch_row")
    @patch.object(polish_coco_items, "delete_product")
    @patch.object(polish_coco_items, "rewrite_reason", return_value="매력적인 제품 추천 문구로 새롭게 다듬어 구매 장면이 떠오르는 한 줄 카피입니다")
    @patch.object(polish_coco_items, "fetch_all_rows")
    @patch.object(
        polish_coco_items,
        "load_settings",
        return_value={
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_SERVICE_ROLE_KEY": "test-key",
            "OPENROUTER_API_KEY": "openrouter-test-key",
        },
    )
    def test_dry_run_never_deletes_or_updates(
        self,
        _settings,
        fetch_all,
        _rewrite,
        delete_product,
        patch_row,
    ):
        fetch_all.side_effect = [
            [
                {"product_id": "generic", "canonical_name": "프라이팬"},
                {"product_id": "specific", "canonical_name": "브랜드 파우더", "brand": "브랜드"},
            ],
            [{
                "recommendation_id": "rec-1",
                "product_id": "specific",
                "reason": "사용감이 좋음",
            }],
        ]
        with contextlib.redirect_stdout(io.StringIO()):
            polish_coco_items.main(["--limit", "1"])

        delete_product.assert_not_called()
        patch_row.assert_not_called()

    @patch.object(polish_coco_items, "patch_row")
    @patch.object(polish_coco_items, "delete_product", return_value=2)
    @patch.object(
        polish_coco_items,
        "rewrite_reason",
        return_value="부드러운 발림과 자연스러운 마무리로 외출 준비를 간편하게 돕는 쿠션",
    )
    @patch.object(polish_coco_items, "fetch_all_rows")
    @patch.object(
        polish_coco_items,
        "load_settings",
        return_value={
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_SERVICE_ROLE_KEY": "test-key",
            "OPENROUTER_API_KEY": "openrouter-test-key",
        },
    )
    def test_apply_deletes_generic_items_and_updates_copy(
        self,
        _settings,
        fetch_all,
        _rewrite,
        delete_product,
        patch_row,
    ):
        fetch_all.side_effect = [
            [
                {"product_id": "generic", "canonical_name": "프라이팬"},
                {"product_id": "specific", "canonical_name": "브랜드 쿠션", "brand": "브랜드"},
            ],
            [{
                "recommendation_id": "rec-1",
                "product_id": "specific",
                "reason": "사용감이 좋음",
            }],
        ]
        with contextlib.redirect_stdout(io.StringIO()):
            polish_coco_items.main(["--apply", "--limit", "1"])

        delete_product.assert_called_once_with(
            "https://example.supabase.co",
            "test-key",
            "generic",
        )
        patch_row.assert_called_once_with(
            "https://example.supabase.co",
            "test-key",
            "recommendations",
            "recommendation_id",
            "rec-1",
            {"reason": "부드러운 발림과 자연스러운 마무리로 외출 준비를 간편하게 돕는 쿠션"},
        )

    @patch.object(polish_coco_items, "patch_row")
    @patch.object(polish_coco_items, "delete_recommendation")
    @patch.object(polish_coco_items, "delete_product")
    @patch.object(polish_coco_items, "rewrite_reason")
    @patch.object(polish_coco_items, "fetch_all_rows")
    @patch.object(
        polish_coco_items,
        "load_settings",
        return_value={
            "SUPABASE_URL": "https://example.supabase.co",
            "SUPABASE_SERVICE_ROLE_KEY": "test-key",
            "OPENROUTER_API_KEY": "openrouter-test-key",
        },
    )
    def test_apply_deletes_bad_recommendations_and_products_with_no_surviving_reasons(
        self,
        _settings,
        fetch_all,
        _rewrite,
        delete_product,
        delete_recommendation,
        patch_row,
    ):
        fetch_all.side_effect = [
            [
                {"product_id": "all-bad", "canonical_name": "브랜드 제품", "brand": "브랜드"},
                {"product_id": "mixed", "canonical_name": "브랜드 제품 2", "brand": "브랜드"},
            ],
            [
                {
                    "recommendation_id": "rec-all-bad",
                    "product_id": "all-bad",
                    "reason": "협찬으로 제공받았습니다",
                },
                {
                    "recommendation_id": "rec-bad",
                    "product_id": "mixed",
                    "reason": "직접 구매한 라이너",
                },
                {
                    "recommendation_id": "rec-good",
                    "product_id": "mixed",
                    "reason": "가벼운 무게와 넉넉한 수납으로 출근길이 한결 편해지는 가방",
                    "pros": ["가벼운 무게와 넉넉한 수납"],
                },
            ],
        ]
        with contextlib.redirect_stdout(io.StringIO()):
            polish_coco_items.main(["--apply", "--limit", "10"])

        delete_product.assert_called_once_with(
            "https://example.supabase.co",
            "test-key",
            "all-bad",
        )
        delete_recommendation.assert_called_once_with(
            "https://example.supabase.co",
            "test-key",
            "rec-bad",
        )
        patch_row.assert_not_called()


if __name__ == "__main__":
    unittest.main()
