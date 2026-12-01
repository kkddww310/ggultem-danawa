import sys
import unittest
from unittest.mock import patch

from collector import extract_products


class ExtractProductsTests(unittest.TestCase):
    @patch.object(extract_products.requests, "post")
    @patch.object(extract_products, "OPENROUTER_API_KEY", "test-key")
    def test_openrouter_request_has_short_timeout(self, post):
        post.return_value.ok = True
        post.return_value.json.return_value = {
            "choices": [{"message": {"content": '{"products": []}'}}],
        }

        result = extract_products.call_openrouter_extract("제목", "설명", "")

        self.assertEqual(result, {"products": []})
        self.assertEqual(post.call_args.kwargs["timeout"], extract_products.HTTP_TIMEOUT)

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
                "title": "제품 사용 후기",
                "description": "이 제품을 사용해 보았습니다.",
            },
            {},
            {},
            {},
        )

        payload = post_recommendation.call_args.args[1][0]
        self.assertEqual(result, ("analyzed", 1))
        self.assertEqual(payload["video_id"], "video-3")
        self.assertEqual(payload["channel_id"], "channel-1")
        self.assertEqual(payload["purchase_type"], "확인되지 않음")
        self.assertEqual(len(payload["pros"]), 2)

    @patch.object(extract_products, "sb_patch")
    @patch.object(extract_products, "fetch_youtube_comments", return_value="- 댓글에서 브랜드와 상품명이 확인됩니다.")
    @patch.object(extract_products, "call_openrouter_extract", return_value={
        "is_sponsored": False,
        "products": [],
    })
    def test_short_description_enriches_model_input_with_comments(
        self, call_model, _fetch_comments, _patch_video
    ):
        extract_products.process_video(
            {
                "video_id": "video-4",
                "title": "상품 후기",
                "description": "짧은 설명",
            },
            {},
            {},
            {},
        )

        model_args = call_model.call_args.args
        self.assertEqual(len(model_args), 3)
        self.assertIn("댓글에서 브랜드와 상품명이 확인됩니다.", model_args[2])

    def test_generic_goods_are_rejected_even_when_store_is_known(self):
        self.assertFalse(extract_products.is_specific_product_name("수세미"))
        self.assertFalse(extract_products.is_specific_product_name("다용도 프라이팬"))
        self.assertFalse(
            extract_products.is_specific_product_name(
                extract_products.product_core_name("다이소 고무장갑", "다이소")
            )
        )

    def test_product_name_normalization_removes_hype_and_keeps_specific_name(self):
        name = extract_products.remove_promotional_modifiers(
            "커클랜드 역대급 인생템 엑스트라버진 올리브오일"
        )
        self.assertEqual(name, "커클랜드 엑스트라버진 올리브오일")
        self.assertTrue(extract_products.is_specific_product_name("엑스트라버진 올리브오일"))

    @patch.object(extract_products, "sb_post")
    def test_new_product_is_saved_with_normalized_brand_and_name(self, post_product):
        post_product.return_value = [{"product_id": "product-1"}]
        item = {
            "brand": "커클랜드",
            "model": "엑스트라버진 올리브오일",
            "canonical_name": "커클랜드 역대급 인생템 엑스트라버진 올리브오일",
            "category": "주방",
            "confidence": 0.95,
        }

        product_id, created = extract_products.find_or_create_product(item, {}, {})

        payload = post_product.call_args.args[1][0]
        self.assertEqual(product_id, "product-1")
        self.assertTrue(created)
        self.assertEqual(payload["canonical_name"], "커클랜드 엑스트라버진 올리브오일")
        self.assertEqual(payload["brand"], "커클랜드")
        self.assertEqual(payload["search_keyword"], payload["canonical_name"])

    @patch.object(extract_products, "sb_patch")
    @patch.object(extract_products, "call_openrouter_extract", return_value={
        "is_sponsored": False,
        "products": [
            {
                "brand": "다이소",
                "canonical_name": "다이소 수세미",
                "model": "수세미",
                "reason": "일상적으로 쓰기 편합니다.",
            }
        ],
    })
    def test_generic_store_item_finishes_as_no_product(self, _call_model, patch_video):
        result = extract_products.process_video(
            {
                "video_id": "video-generic",
                "title": "추천 아이템",
                "description": "상품 소개 영상입니다.",
            },
            {},
            {},
            {},
        )

        self.assertEqual(result, ("no_product", 0))
        self.assertEqual(patch_video.call_args.args[1]["analysis_status"], "no_product")

    @patch.object(extract_products, "sb_patch")
    @patch.object(extract_products, "find_or_create_product")
    @patch.object(extract_products, "call_openrouter_extract", return_value={
        "is_sponsored": False,
        "products": [
            {
                "brand": "예시브랜드",
                "canonical_name": "예시브랜드 라이너",
                "model": "라이너",
                "reason": "LOOK5 상의로 소개",
                "pros": [],
                "evidence": "",
            },
            {
                "brand": "예시브랜드",
                "canonical_name": "예시브랜드 쿠션",
                "model": "쿠션",
                "reason": "사용감이 좋습니다",
                "pros": [],
                "evidence": "제품은 무상제공을 받았습니다.",
            },
        ],
    })
    def test_bad_or_fact_only_recommendations_are_not_saved(
        self, _call_model, find_product, patch_video
    ):
        result = extract_products.process_video(
            {
                "video_id": "video-filtered",
                "title": "상품 리뷰",
                "description": "상품에 대한 리뷰 설명입니다.",
            },
            {},
            {},
            {},
        )

        self.assertEqual(result, ("no_product", 0))
        find_product.assert_not_called()
        self.assertEqual(patch_video.call_args.args[1]["analysis_status"], "no_product")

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
