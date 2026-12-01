import contextlib
import io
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


if __name__ == "__main__":
    unittest.main()
