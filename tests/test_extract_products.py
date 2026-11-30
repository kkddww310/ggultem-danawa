import sys
import unittest
from unittest.mock import patch

from collector import extract_products


class ExtractProductsTests(unittest.TestCase):
    def test_fetch_target_videos_reads_only_limited_queued_rows(self):
        with patch.object(extract_products, "sb_get", return_value=[{"video_id": "video-1"}]) as get:
            rows = extract_products.fetch_target_videos(5)

        self.assertEqual(rows, [{"video_id": "video-1"}])
        get.assert_called_once_with(
            "videos",
            {
                "select": "*",
                "analysis_status": "eq.queued",
                "order": "created_at.desc",
                "limit": "5",
            },
        )

    @patch.object(extract_products, "call_openrouter_extract")
    @patch.object(extract_products, "sb_patch")
    def test_disclosure_skips_before_openrouter(self, patch_video, call_model):
        result = extract_products.process_video(
            {
                "video_id": "video-1",
                "title": "제품을 제공받아 사용해 본 리뷰",
                "description": "상세 후기",
                "transcript": "편리합니다.",
            },
            {},
            {},
            {},
        )

        self.assertEqual(result, ("skipped_sponsored", 0))
        call_model.assert_not_called()
        self.assertEqual(patch_video.call_args.args[1]["analysis_status"], "skipped_sponsored")

    @patch.object(extract_products, "call_openrouter_extract", return_value={
        "is_sponsored": True,
        "products": [],
        "video_product_score": 90,
    })
    @patch.object(extract_products, "sb_patch")
    def test_model_classification_skips_sponsored_video(self, patch_video, _call_model):
        result = extract_products.process_video(
            {
                "video_id": "video-2",
                "title": "제품 리뷰",
                "description": "영상 설명",
                "transcript": "사용 후기",
            },
            {},
            {},
            {},
        )

        self.assertEqual(result, ("skipped_sponsored", 0))
        self.assertEqual(patch_video.call_args.args[1]["analysis_status"], "skipped_sponsored")

    @patch.object(extract_products, "sb_patch")
    @patch.object(extract_products, "sb_post", return_value=[{"recommendation_id": "rec-1"}])
    @patch.object(extract_products, "find_or_create_product", return_value=("product-1", True))
    @patch.object(extract_products, "call_openrouter_extract", return_value={
        "is_sponsored": False,
        "products": [
            {
                "brand": "예시브랜드",
                "model": "Model 100",
                "canonical_name": "예시브랜드 Model 100",
                "category": "IT·전자",
                "purchase_type": "직접 구매",
                "reason": "장시간 사무 작업에 적합합니다.",
                "pros": ["첫 번째 장점입니다.", "두 번째 장점입니다.", "세 번째 장점입니다."],
                "cons": ["가격이 다소 높습니다."],
                "evidence": "매일 사용해 보니 클릭감이 편안했습니다.",
                "confidence": 0.95,
            }
        ],
    })
    def test_saves_recommendation_with_two_pros_and_purchase_type(
        self, _call_model, _find_product, post_recommendation, _patch_video
    ):
        result = extract_products.process_video(
            {
                "video_id": "video-3",
                "channel_id": "channel-1",
                "title": "내돈내산 제품 리뷰",
                "description": "직접 구매한 제품입니다.",
                "transcript": "실제 사용 후기입니다.",
            },
            {},
            {},
            {},
        )

        payload = post_recommendation.call_args.args[1][0]
        self.assertEqual(result, ("analyzed", 1))
        self.assertEqual(payload["video_id"], "video-3")
        self.assertEqual(payload["channel_id"], "channel-1")
        self.assertEqual(payload["purchase_type"], "직접 구매")
        self.assertEqual(len(payload["pros"]), 2)

    @patch.object(extract_products, "fetch_target_videos", return_value=[])
    def test_limit_argument_is_passed_to_queue_fetch(self, fetch_videos):
        with (
            patch.object(extract_products, "SUPABASE_URL", "https://example.supabase.co"),
            patch.object(extract_products, "SUPABASE_KEY", "test-key"),
            patch.object(extract_products, "OPENROUTER_API_KEY", "test-key"),
            patch.object(sys, "argv", ["extract_products", "--limit", "5"]),
        ):
            extract_products.main()

        fetch_videos.assert_called_once_with(5)


if __name__ == "__main__":
    unittest.main()
