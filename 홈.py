import re
import urllib.parse

import streamlit as st
import streamlit.components.v1 as components

from ui.admin import render_dashboard, render_manage, render_review
from ui.carousel import render_editorial_carousel
from ui.common import (
    SUPABASE_KEY,
    SUPABASE_URL,
    build_product_visual_html,
    clean_evidence_text,
    get_page_numbers,
    get_representative_rec,
    has_testimonial_support,
    handle_click_redirect,
    inject_styles,
    is_meaningful_point,
    load_public_catalog,
    log_event,
    recommendation_summary,
    render_footer,
    safe,
    score_product_search,
)
from ui.detail import render_product_detail

st.set_page_config(page_title="coco · 취향 편집숍", page_icon="c", layout="wide")

if str(st.query_params.get("health", "")).strip() == "1":
    st.markdown("OK")
    st.stop()

handle_click_redirect()
inject_styles()

CATEGORY_OPTIONS = ["전체", "IT·테크", "뷰티·패션", "푸드·리빙", "라이프·기타"]
SORT_OPTIONS = ["추천순", "내돈내산순", "중복추천순", "최신리뷰순"]

TRUSTED_CREATOR_KEYWORDS = ("잇섭", "itsub")
BEAUTY_FASHION_KEYWORDS = (
    "립틴트", "틴트", "립스틱", "립글로스", "립밤", "블러셔", "하이라이터", "쉐딩",
    "쿠션", "파운데이션", "컨실러", "프라이머", "파우더", "아이섀도우", "섀도우",
    "마스카라", "아이라이너", "아이브로우", "선크림", "선스틱", "선쿠션",
    "토너", "스킨", "로션", "에센스", "세럼", "앰플", "수분크림", "클렌징",
    "마스크팩", "향수", "핸드크림", "바디로션", "샴푸", "트리트먼트",
    "로퍼", "슬링백", "힐", "슈즈", "스니커즈", "자켓", "코트", "니트", "가방", "백팩",
)

FOOD_BEVERAGE_KEYWORDS = (
    "스파클링", "음료", "매실", "주스", "탄산", "커피", "원두", "캡슐커피", "드립백",
    "라떼", "에이드", "녹차", "홍차", "콤부차", "보리차", "허브티", "아이스티",
    "간식", "과자", "쿠키", "젤리", "초콜릿", "디저트", "라면", "소스", "밀키트",
    "식품", "단백질", "프로틴", "쉐이크", "유산균", "비타민", "오메가3", "영양제",
)

NEGATIVE_REVIEW_PATTERNS = (
    "안 팔", "팔리지 않", "인기가 없", "후회", "비추천", "비추",
    "사지 마", "사지마", "구매 비추", "구매하지 마", "추천하지 않", "추천 안",
    "비싸기만", "돈 아깝", "아깝다", "실망", "최악", "결함", "불량",
    "환불", "반품", "중고로 팔", "방출", "처분", "글쎄", "애매",
    "별로", "단점이 크", "아쉬움이 크", "비추천템",
)

POSITIVE_RECOMMEND_PATTERNS = (
    "강추", "인생템", "추천템", "필수템", "잘 샀", "잘산",
    "재구매", "정착", "만족", "극찬", "최고", "갓성비",
    "혜자", "꿀템", "대만족", "완벽", "압도적", "독보적",
    "추천합니다", "추천해요", "추천드려요", "꼭 사", "무조건",
)

HOLLOW_QUOTE_RE = re.compile(
    r"(템으로\s*(소개|추천|언급|선정)|"
    r"제품으로\s*(소개|추천|언급|선정)|"
    r"아이템으로\s*(소개|추천|언급|선정)|"
    r"(소개|추천|언급|리뷰|선정|사용)됨\.?$|"
    r"(소개|추천|언급|리뷰|선정)한\s*(제품|템|아이템)|"
    r"100%\s*내돈내산\s*템|"
    r"이벤트\s*대표\s*상품)"
)

CJK_CHAR_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
st.markdown(
    """
<style>
/* coco 에디토리얼 헤더 */
.coco-masthead {
  display: flex !important;
  align-items: center !important;
  justify-content: space-between !important;
  flex-wrap: wrap !important;
  gap: 10px 18px !important;
  margin: 2px 0 15px !important;
  padding: 12px 16px !important;
  border: 1px solid #EAE7E0 !important;
  border-radius: 14px !important;
  background: #FFFFFF !important;
}
.coco-brand-lockup {
  display: flex !important;
  align-items: baseline !important;
  flex-wrap: wrap !important;
  gap: 5px 14px !important;
}
.coco-logo {
  color: #2D2426 !important;
  font-family: 'Playfair Display', Georgia, serif !important;
  font-size: 31px !important;
  font-weight: 600 !important;
  letter-spacing: -.055em !important;
  line-height: 1 !important;
}
.coco-tagline {
  color: #725D62 !important;
  font-size: 12px !important;
  font-weight: 500 !important;
  letter-spacing: -.015em !important;
}
.coco-stats {
  display: flex !important;
  align-items: center !important;
  flex-wrap: wrap !important;
  gap: 6px !important;
}
.coco-stat {
  display: inline-flex !important;
  align-items: center !important;
  min-height: 25px !important;
  padding: 0 9px !important;
  border: 1px solid #F3E4E8 !important;
  border-radius: 999px !important;
  background: #FFF0F4 !important;
  color: #A9536C !important;
  font-size: 10.5px !important;
  font-weight: 700 !important;
  white-space: nowrap !important;
}

/* 검색창 & 카테고리 칩 + 내돈내산 교차 필터 토글 바 */
div[data-testid="stTextInput"] {
  margin-bottom: -4px !important;
}
div[data-testid="stTextInput"] input {
  border-radius: 12px !important;
  min-height: 42px !important;
  font-size: 13.5px !important;
}
.st-key-chip_bar {
  margin: 4px 0 8px !important;
}
.st-key-chip_bar [data-testid="stHorizontalBlock"] {
  display: flex !important;
  flex-wrap: wrap !important;
  gap: 7px !important;
  align-items: center !important;
  width: 100% !important;
}
.st-key-chip_bar [data-testid="stColumn"],
.st-key-chip_bar [data-testid="column"] {
  flex: 0 0 auto !important;
  width: auto !important;
  min-width: 0 !important;
  max-width: none !important;
  padding: 0 !important;
}
.st-key-chip_bar .stButton > button {
  min-height: 35px !important;
  padding: 0 15px !important;
  border-radius: 999px !important;
  font-size: 13px !important;
  font-weight: 750 !important;
  letter-spacing: -0.02em !important;
  white-space: nowrap !important;
}
.st-key-chip_bar .stButton > button[kind="primary"] {
  background: #191F28 !important;
  border: 1px solid #191F28 !important;
  color: #FFFFFF !important;
}
.st-key-chip_bar .stButton > button[kind="secondary"] {
  background: #FFFFFF !important;
  border: 1px solid #E2E6EC !important;
  color: #4E5968 !important;
}
.st-key-chip_bar .stButton > button[kind="secondary"]:hover {
  border-color: #191F28 !important;
  color: #191F28 !important;
}

/* 우측 끝 독립 토글(🔥 내돈내산만) 전용 스타일 */
.st-key-chip_bar [data-testid="stColumn"]:last-child,
.st-key-chip_bar [data-testid="column"]:last-child {
  margin-left: 6px !important;
  padding-left: 11px !important;
  border-left: 1px solid #E2E6EC !important;
}
.st-key-chip_bar [data-testid="stColumn"]:last-child .stButton > button[kind="primary"],
.st-key-chip_bar [data-testid="column"]:last-child .stButton > button[kind="primary"] {
  background: #146C43 !important;
  border: 1px solid #146C43 !important;
  color: #FFFFFF !important;
  box-shadow: 0 3px 10px rgba(20, 108, 67, 0.22) !important;
}
.st-key-chip_bar [data-testid="stColumn"]:last-child .stButton > button[kind="secondary"],
.st-key-chip_bar [data-testid="column"]:last-child .stButton > button[kind="secondary"] {
  background: #F4FBF7 !important;
  border: 1px solid #B7DEC9 !important;
  color: #146C43 !important;
}
.st-key-chip_bar [data-testid="stColumn"]:last-child .stButton > button[kind="secondary"]:hover,
.st-key-chip_bar [data-testid="column"]:last-child .stButton > button[kind="secondary"]:hover {
  background: #E8F5EE !important;
  border-color: #146C43 !important;
}

/* 아카이브 헤더 + 정렬 탭 바 */
.st-key-archive_head_bar {
  margin: 12px 0 6px !important;
}
.st-key-archive_head_bar [data-testid="stHorizontalBlock"] {
  align-items: center !important;
}
.st-key-sort_bar [data-testid="stHorizontalBlock"] {
  display: flex !important;
  flex-wrap: wrap !important;
  justify-content: flex-end !important;
  gap: 5px !important;
}
.st-key-sort_bar [data-testid="stColumn"],
.st-key-sort_bar [data-testid="column"] {
  flex: 0 0 auto !important;
  width: auto !important;
  min-width: 0 !important;
  max-width: none !important;
  padding: 0 !important;
}
.st-key-sort_bar .stButton > button {
  min-height: 29px !important;
  padding: 0 10px !important;
  border-radius: 8px !important;
  font-size: 11.5px !important;
  font-weight: 750 !important;
  letter-spacing: -0.02em !important;
  white-space: nowrap !important;
}
.st-key-sort_bar .stButton > button[kind="primary"] {
  background: #191F28 !important;
  border: 1px solid #191F28 !important;
  color: #FFFFFF !important;
}
.st-key-sort_bar .stButton > button[kind="secondary"] {
  background: #F4F6F9 !important;
  border: 1px solid transparent !important;
  color: #6B7684 !important;
}
.st-key-sort_bar .stButton > button[kind="secondary"]:hover {
  background: #EAEFF5 !important;
  color: #191F28 !important;
}

/* 섹션 헤더 */
.curated-sec-head {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 10px;
  margin: 16px 2px 9px;
}
.curated-sec-title {
  font-size: 17px;
  font-weight: 900;
  color: #191F28;
  letter-spacing: -0.025em;
  line-height: 1.25;
}
.curated-sec-sub {
  font-size: 12px;
  font-weight: 600;
  color: #8B95A1;
}

/* 5열 × 2줄 TOP 10 그리드 & 4열 그리드 */
.top5-grid, .top10-grid {
  display: flex !important;
  flex-wrap: nowrap !important;
  overflow-x: auto !important;
  gap: 18px !important;
  scroll-snap-type: x mandatory !important;
  padding: 8px 4px 16px 4px !important;
  margin-bottom: 18px;
  overscroll-behavior-x: contain;
  scrollbar-width: thin;
  scrollbar-color: #CBD5E1 transparent;
}
.grid-4 {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 13px;
  margin-bottom: 16px;
}
.rail-card {
  flex: 0 0 275px;
  scroll-snap-align: start;
  scroll-snap-stop: always;
  background: #FFFFFF;
  border: 1px solid #E6E9EF;
  border-radius: 15px;
  padding: 10px 10px 12px;
  box-shadow: 0 5px 18px rgba(15, 23, 42, 0.055);
  transition: transform 0.22s ease, box-shadow 0.22s ease, border-color 0.22s ease;
  display: flex;
  flex-direction: column;
  min-width: 0;
}
.rail-card:hover {
  transform: translateY(-3px);
  border-color: #BFDBFE;
  box-shadow: 0 16px 32px rgba(15, 23, 42, 0.13);
}

/* 썸네일 스테이지: 원본 썸네일 자막 보존 */
.thumb-stage {
  position: relative;
  width: 100%;
  border-radius: 11px;
  overflow: hidden;
}
.thumb-stage .video-thumbnail-wrap,
.thumb-stage .product-placeholder {
  margin: 0 !important;
  border-radius: 11px !important;
}
.thumb-stage a[href*="youtu"],
.thumb-stage .thumb-play-badge,
.thumb-stage .video-play-chip {
  display: none !important;
}
.rank-flag {
  position: absolute;
  top: 7px;
  left: 7px;
  z-index: 3;
  min-width: 58px;
  height: 24px;
  padding: 0 6px;
  border-radius: 7px;
  background: rgba(25, 31, 40, 0.92);
  border: 1px solid rgba(255, 255, 255, 0.22);
  color: #FFFFFF;
  font-size: 11px;
  font-weight: 900;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.25);
  pointer-events: none;
}
.rank-flag.top1 {
  background: #D96B8A;
}
.visual-badges {
  position: absolute;
  top: 38px;
  left: 7px;
  z-index: 3;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 5px;
  pointer-events: none;
}
.visual-badge {
  padding: 4px 7px;
  border: 1px solid rgba(255, 255, 255, 0.55);
  border-radius: 7px;
  background: rgba(15, 23, 42, 0.82);
  color: #FFFFFF;
  font-size: 10px;
  font-weight: 800;
  line-height: 1.15;
  box-shadow: 0 2px 6px rgba(0, 0, 0, 0.18);
  backdrop-filter: blur(6px);
}
.visual-badge.clean { background: #D96B8A; }
.visual-badge.duplicate { background: rgba(15, 23, 42, 0.88); }

/* 카드 본문 타이포그래피 & 시선이 꽂히는 체크 포인트 칩 */
.store-card-link {
  display: flex;
  flex-direction: column;
  flex: 1;
  text-decoration: none !important;
  color: inherit !important;
  padding-top: 9px;
}
.store-meta-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin-bottom: 4px;
  min-height: 20px;
}
.store-brand-line {
  font-size: 11px;
  font-weight: 750;
  color: #8B95A1;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  min-width: 0;
}
.store-category-tag {
  display: inline-flex;
  align-items: center;
  padding: 3px 8px;
  border-radius: 999px;
  background: #EFF6FF;
  color: #B85673;
  font-size: 10.5px;
  font-weight: 800;
  white-space: nowrap;
}
.trust-pill {
  flex-shrink: 0;
  padding: 2px 7px;
  border-radius: 6px;
  font-size: 10.5px;
  font-weight: 800;
  letter-spacing: -0.02em;
  line-height: 1.3;
}
.trust-pill-self {
  background: #E8F5EE;
  color: #146C43;
}
.trust-pill-clean {
  background: #F1F4F8;
  color: #4E5968;
}
.trust-pill-prov {
  background: #FFF6DF;
  color: #8A5A00;
}
.store-title {
  font-size: 15px;
  font-weight: 900;
  color: #2D2426;
  line-height: 1.34;
  letter-spacing: -0.025em;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  min-height: 40px;
  margin-bottom: 8px;
}
.card-reason {
  overflow: hidden;
  color: #475569;
  font-size: 12px;
  font-weight: 650;
  line-height: 1.45;
  text-overflow: ellipsis;
  white-space: nowrap;
  margin: 0 0 10px;
}

/* 핵심 체크 포인트 칩 2단 스택 */
.hook-chips {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-bottom: 9px;
}
.hook-chip {
  display: flex;
  align-items: center;
  gap: 5px;
  background: #F4F7FB;
  border: 1px solid #E5ECF5;
  border-radius: 7px;
  padding: 4px 8px;
  font-size: 11.5px;
  font-weight: 700;
  color: #2B3442;
  line-height: 1.35;
  min-width: 0;
}
.hook-chip-icon {
  color: #D96B8A;
  font-weight: 900;
  flex-shrink: 0;
}
.hook-chip-txt {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  min-width: 0;
}
.hook-quote-pill {
  background: #F6F8FB;
  border: 1px solid #E6ECF5;
  border-radius: 8px;
  padding: 6px 9px;
  font-size: 11.5px;
  font-weight: 650;
  color: #333D4B;
  line-height: 1.42;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  word-break: keep-all;
}

.store-foot {
  margin-top: auto;
  padding-top: 7px;
  border-top: 1px solid #F1F3F6;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 11px;
  font-weight: 700;
  color: #6B7684;
}
.store-channel {
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  min-width: 0;
}
.store-cta {
  color: #D96B8A;
  font-weight: 800;
  white-space: nowrap;
  flex-shrink: 0;
}
/* 에디토리얼 상품 카드 */
.st-key-product_grid .product-card {
  height: 100% !important;
  padding: 0 !important;
  gap: 0 !important;
  border: 0 !important;
  border-radius: 0 !important;
  background: transparent !important;
  box-shadow: none !important;
}
.st-key-product_grid .product-card:hover {
  transform: none !important;
  border: 0 !important;
  box-shadow: none !important;
}
.st-key-product_grid .editorial-card {
  position: relative;
  display: flex;
  flex-direction: column;
  height: 100%;
  height: 366px;
  min-height: 366px;
  justify-content: space-between;
  padding: 10px 10px 15px;
  overflow: hidden;
  border: 1px solid #EAE7E0;
  border-radius: 14px;
  background: #FFFFFF;
  color: #191F28 !important;
  text-decoration: none !important;
  transition: transform .2s ease, border-color .2s ease, box-shadow .2s ease;
}
.st-key-product_grid .editorial-card:hover {
  transform: translateY(-3px);
  border-color: #D4D7DB;
  box-shadow: 0 12px 26px rgba(25, 31, 40, .09);
}
.st-key-product_grid .editorial-thumb {
  position: relative;
  width: 100%;
  aspect-ratio: 16 / 9;
  overflow: hidden;
  background: #F2F3F4;
}
.st-key-product_grid .editorial-thumb img,
.st-key-product_grid .editorial-thumb .video-thumbnail {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.st-key-product_grid .editorial-thumb .video-thumbnail-wrap {
  width: 100%;
  height: 100%;
  margin: 0;
}
.st-key-product_grid .editorial-thumb .product-placeholder {
  width: 100%;
  height: 100%;
}
.st-key-product_grid .editorial-badge {
  position: absolute;
  z-index: 2;
  top: 9px;
  left: 9px;
  min-height: 21px;
  padding: 2px 7px;
  border: 1px solid rgba(255, 255, 255, .62);
  border-radius: 999px;
  background: rgba(255, 255, 255, .82);
  color: #4B4140;
  font-size: 9px;
  font-weight: 700;
  line-height: 1.2;
  backdrop-filter: blur(6px);
  -webkit-backdrop-filter: blur(6px);
}
.st-key-product_grid .editorial-copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  padding: 13px 3px 0;
}
.st-key-product_grid .editorial-meta {
  margin: 0 0 7px;
  color: #8B95A1;
  font-size: 11px;
  font-weight: 500;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.st-key-product_grid .editorial-name {
  display: -webkit-box;
  height: 44px;
  min-height: 44px;
  flex: 0 0 44px;
  margin: 0;
  color: #191F28;
  font-size: 15px;
  font-weight: 700;
  line-height: 1.42;
  letter-spacing: -.035em;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  word-break: keep-all;
}
.st-key-product_grid .editorial-detail {
  display: -webkit-box;
  min-height: 55px;
  flex: 0 0 auto;
  margin: 9px 0 0;
  padding: 8px 10px;
  border-radius: 7px;
  background: #F6F4EF;
  color: #707780;
  font-size: 12px;
  font-weight: 500;
  line-height: 1.55;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  text-overflow: ellipsis;
  word-break: keep-all;
  box-sizing: border-box;
}

:root {
  --brand: #D96B8A !important;
  --brand-dark: #B85673 !important;
  --soft: #FFF0F4 !important;
  --ink: #2D2426 !important;
  --sub: #5F5052 !important;
  --muted: #8A777B !important;
  --line: #F3E4E8 !important;
  --canvas: #F8F7F4 !important;
}
html, body, .stApp {
  background: #F8F7F4 !important;
  color: #2D2426 !important;
}
.block-container {
  max-width: 1240px !important;
  padding-top: .75rem !important;
}
.st-key-chip_bar .stButton > button[kind="primary"],
.st-key-sort_bar .stButton > button[kind="primary"] {
  background: #FFF0F4 !important;
  border: 1px solid #F3E4E8 !important;
  color: #B85673 !important;
  box-shadow: none !important;
}
.st-key-chip_bar .stButton > button[kind="secondary"],
.st-key-sort_bar .stButton > button[kind="secondary"] {
  background: #FFFFFF !important;
  border: 1px solid #F3E4E8 !important;
  color: #725D62 !important;
}
.st-key-chip_bar .stButton > button:hover,
.st-key-sort_bar .stButton > button:hover {
  border-color: #D96B8A !important;
  color: #B85673 !important;
}
.st-key-chip_bar [data-testid="stColumn"]:last-child .stButton > button[kind="primary"],
.st-key-chip_bar [data-testid="column"]:last-child .stButton > button[kind="primary"] {
  background: #FFF0F4 !important;
  border-color: #F3E4E8 !important;
  color: #B85673 !important;
  box-shadow: none !important;
}
.st-key-chip_bar [data-testid="stColumn"]:last-child .stButton > button[kind="secondary"],
.st-key-chip_bar [data-testid="column"]:last-child .stButton > button[kind="secondary"] {
  background: #FFFFFF !important;
  border-color: #F3E4E8 !important;
  color: #725D62 !important;
}
.st-key-chip_bar [data-testid="stColumn"]:last-child .stButton > button::before,
.st-key-chip_bar [data-testid="column"]:last-child .stButton > button::before {
  border-color: #D96B8A !important;
}
.st-key-chip_bar [data-testid="stColumn"]:last-child .stButton > button[kind="primary"]::before,
.st-key-chip_bar [data-testid="column"]:last-child .stButton > button[kind="primary"]::before {
  background: #D96B8A !important;
  box-shadow: inset 0 0 0 2.8px #FFF0F4 !important;
}
.st-key-archive_head_bar .curated-sec-title {
  color: #2D2426 !important;
}
.st-key-archive_head_bar .curated-sec-title span {
  color: #D96B8A !important;
}
.st-key-product_grid .editorial-card {
  border-color: #EAE7E0 !important;
  border-radius: 14px !important;
  box-shadow: 0 5px 18px rgba(45, 36, 38, .045) !important;
}
.st-key-product_grid .editorial-card:hover {
  border-color: #D8D2C7 !important;
  box-shadow: 0 12px 26px rgba(45, 36, 38, .09) !important;
}
.st-key-product_grid .editorial-badge {
  border: 1px solid rgba(255, 255, 255, .62) !important;
  border-radius: 999px !important;
  background: rgba(255, 255, 255, .82) !important;
  color: #4B4140 !important;
  backdrop-filter: blur(6px) !important;
  -webkit-backdrop-filter: blur(6px) !important;
}
.st-key-product_grid .editorial-meta {
  color: #B85673 !important;
}
.st-key-product_grid .editorial-name {
  color: #2D2426 !important;
}
.st-key-product_grid .editorial-detail {
  padding: 8px 10px !important;
  border-radius: 7px !important;
  background: #F6F4EF !important;
  color: #725D62 !important;
  white-space: normal !important;
  display: -webkit-box !important;
  -webkit-line-clamp: 2 !important;
  -webkit-box-orient: vertical !important;
  min-height: 55px !important;
  overflow: hidden !important;
  text-overflow: ellipsis !important;
  line-height: 1.55 !important;
}
div[data-testid="stTextInput"] div[data-baseweb="input"],
div[data-testid="stSelectbox"] div[data-baseweb="select"] {
  border-color: #F3E4E8 !important;
}
div[data-testid="stTextInput"] div[data-baseweb="input"]:focus-within,
div[data-testid="stSelectbox"] div[data-baseweb="select"]:focus-within {
  border-color: #D96B8A !important;
  box-shadow: 0 0 0 3px rgba(217, 107, 138, .12) !important;
}

@media (max-width: 640px) {
  .coco-masthead {
    align-items: flex-start !important;
    gap: 8px !important;
    margin-bottom: 11px !important;
    padding: 10px 12px !important;
  }
  .coco-brand-lockup {
    align-items: baseline !important;
    gap: 3px 8px !important;
  }
  .coco-logo {
    font-size: 27px !important;
  }
  .coco-tagline {
    font-size: 10.5px !important;
  }
  .store-title {
    min-height: 0;
  }
  .st-key-sort_bar [data-testid="stHorizontalBlock"] {
    justify-content: flex-start !important;
  }
  .st-key-chip_bar [data-testid="stColumn"]:last-child,
  .st-key-chip_bar [data-testid="column"]:last-child {
    margin-left: 0 !important;
    padding-left: 0 !important;
    border-left: 0 !important;
  }
}
</style>
""",
    unsafe_allow_html=True,
)

if not SUPABASE_URL or not SUPABASE_KEY:
    st.error("Streamlit Secrets에 SUPABASE_URL과 SUPABASE_SERVICE_ROLE_KEY를 등록하세요.")
    st.stop()

qp_cat = str(st.query_params.get("cat", "")).strip()
qp_self = str(st.query_params.get("self", "")).strip() == "1"
qp_q = str(st.query_params.get("q", "")).strip()
qp_sort = str(st.query_params.get("sort", "")).strip()
qp_p = str(st.query_params.get("p", "")).strip()

if "_state_hydrated" not in st.session_state:
    st.session_state.page = "home"
    st.session_state.detail_pid = ""
    st.session_state.selected_chip = qp_cat if qp_cat in CATEGORY_OPTIONS else "전체"
    st.session_state.only_self_buy = qp_self
    st.session_state.search_kw_input = qp_q
    st.session_state.sort_mode = qp_sort if qp_sort in SORT_OPTIONS else "추천순"
    st.session_state.catalog_page = int(qp_p) if qp_p.isdigit() and int(qp_p) >= 1 else 1
    st.session_state._state_hydrated = True

view_param = str(st.query_params.get("view", "")).strip()
pid_param = str(st.query_params.get("pid", "")).strip()
if view_param == "detail" and pid_param:
    st.session_state.page = "home"
    st.session_state.detail_pid = pid_param
    if qp_cat in CATEGORY_OPTIONS:
        st.session_state.selected_chip = qp_cat
    if "self" in st.query_params:
        st.session_state.only_self_buy = qp_self
    if qp_q:
        st.session_state.search_kw_input = qp_q
    if qp_sort in SORT_OPTIONS:
        st.session_state.sort_mode = qp_sort
    if qp_p.isdigit() and int(qp_p) >= 1:
        st.session_state.catalog_page = int(qp_p)

should_scroll_top = bool(st.session_state.pop("scroll_to_top", False))
if should_scroll_top:
    st.session_state.scroll_nonce = int(st.session_state.get("scroll_nonce", 0)) + 1
scroll_nonce = int(st.session_state.get("scroll_nonce", 0))

scroll_js = (
    f"""
    /* scroll_nonce: {scroll_nonce} */
    const scrollAllTop = () => {{
      window.parent.scrollTo({{top: 0, behavior: 'smooth'}});
      if (doc.documentElement) doc.documentElement.scrollTop = 0;
      if (doc.body) doc.body.scrollTop = 0;
      ['section.main', '[data-testid="stAppViewContainer"]', '[data-testid="stMain"]'].forEach(sel => {{
        const el = doc.querySelector(sel);
        if (el) el.scrollTo({{top: 0, behavior: 'smooth'}});
      }});
    }};
    scrollAllTop();
    setTimeout(scrollAllTop, 60);
    setTimeout(scrollAllTop, 200);
    """
    if should_scroll_top
    else ""
)
components.html(
    "<script>"
    "(function(){"
    "  const doc = window.parent.document;"
    "  if (!doc.getElementById('edition-hide-chrome')) {"
    "    const st = doc.createElement('style');"
    "    st.id = 'edition-hide-chrome';"
    "    st.textContent = '"
    "      header, [data-testid=\"stHeader\"], [data-testid=\"stAppHeader\"], [data-testid=\"stDecoration\"], [data-testid=\"stToolbar\"] { display:none!important; height:0!important; border:0!important; box-shadow:none!important; }"
    "      .stApp, [data-testid=\"stAppViewContainer\"], [data-testid=\"stMain\"], section.main, [data-testid=\"stMainBlockContainer\"] { box-shadow:none!important; border-top:0!important; outline:0!important; }"
    "      [data-testid=\"stMain\"]::before, [data-testid=\"stMain\"]::after, section.main::before, section.main::after { display:none!important; content:none!important; box-shadow:none!important; border:0!important; }"
    "    ';"
    "    doc.head.appendChild(st);"
    "  }"
    "  const enhancePage = () => {"
    "    doc.querySelectorAll('header, [data-testid=\"stHeader\"], [data-testid=\"stAppHeader\"], [data-testid=\"stDecoration\"]').forEach(el => {"
    "      if (el.style.display !== 'none') {"
    "        el.style.setProperty('display', 'none', 'important');"
    "        el.style.setProperty('border', 'none', 'important');"
    "        el.style.setProperty('box-shadow', 'none', 'important');"
    "      }"
    "    });"
    "  };"
    "  enhancePage();"
    "  if (!window.parent.__editionChromeObserver) {"
    "    window.parent.__editionChromeObserver = new MutationObserver(enhancePage);"
    "    window.parent.__editionChromeObserver.observe(doc.body, { childList: true, subtree: true });"
    "  }"
    f"  {scroll_js}"
    "})();"
    "</script>",
    height=0,
)

admin_query = str(st.query_params.get("admin", "")).strip() == "1"
if admin_query and not st.session_state.get("show_admin_bar"):
    st.session_state.show_admin_bar = True

is_home_landing = (
    st.session_state.page == "home"
    and not str(st.session_state.get("detail_pid") or "").strip()
)
if not is_home_landing:
    st.markdown(
        '<div class="coco-masthead">'
        '<div class="coco-brand-lockup">'
        '<span class="coco-logo">coco</span>'
        '<span class="coco-tagline">광고 없이 진짜만 고른 취향 편집숍</span>'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )

if st.session_state.get("show_admin_bar") or st.session_state.page != "home":
    nav = st.columns(4)
    for column, key, label in zip(nav, ["home", "dashboard", "review", "manage"], ["coco 홈", "운영 통계", "상품 검수", "상품 관리"]):
        if column.button(label, type="primary" if st.session_state.page == key else "secondary", use_container_width=True):
            st.query_params.clear()
            st.session_state.detail_pid = ""
            st.session_state.selected_chip = "전체"
            st.session_state.only_self_buy = False
            st.session_state.search_kw_input = ""
            st.session_state.sort_mode = "추천순"
            st.session_state.catalog_page = 1
            st.session_state.page = key
            st.rerun()


def map_display_category(product):
    raw_cat = str(product.get("category") or "기타").strip()
    name_text = f"{product.get('canonical_name') or ''} {product.get('search_keyword') or ''}".lower()

    if raw_cat in ("뷰티", "패션") or any(kw in name_text for kw in BEAUTY_FASHION_KEYWORDS):
        return "뷰티·패션"
    if any(kw in name_text for kw in FOOD_BEVERAGE_KEYWORDS):
        return "푸드·리빙"
    if raw_cat == "IT·전자":
        return "IT·테크"
    if raw_cat in ("주방", "생활·살림", "식품·음료"):
        return "푸드·리빙"
    return "라이프·기타"


def has_trusted_creator(product):
    for r in product.get("recommendations") or []:
        ch_name = str((r.get("channel") or {}).get("channel_name") or "").lower()
        if any(k in ch_name for k in TRUSTED_CREATOR_KEYWORDS):
            return True
    return False


def evaluate_review_sentiment(product):
    recs = product.get("recommendations") or []
    summary = product.get("_summary") or {}
    pros_cnt = len(summary.get("all_pros") or [])
    cons_cnt = len(summary.get("all_cons") or [])

    neg_review_cnt = 0
    neg_keyword_hits = 0
    pos_keyword_hits = 0

    for r in recs:
        ev = clean_evidence_text(r.get("evidence"))
        reason = str(r.get("reason") or "").strip()
        joined = f"{ev} {reason}"
        neg_matches = sum(1 for pat in NEGATIVE_REVIEW_PATTERNS if pat in joined)
        if neg_matches > 0:
            neg_review_cnt += 1
            neg_keyword_hits += neg_matches
        pos_matches = sum(1 for pat in POSITIVE_RECOMMEND_PATTERNS if pat in joined)
        pos_keyword_hits += pos_matches

    for p_text, _ in (summary.get("all_pros") or []):
        if any(pat in str(p_text) for pat in POSITIVE_RECOMMEND_PATTERNS):
            pos_keyword_hits += 1

    sentiment_delta = 0
    if neg_review_cnt > 0:
        sentiment_delta -= (neg_review_cnt * 45) + (neg_keyword_hits * 15)
    if cons_cnt > pros_cnt:
        sentiment_delta -= (cons_cnt - pros_cnt) * 18
    if pros_cnt == 0 and cons_cnt >= 1:
        sentiment_delta -= 40

    sentiment_delta += min(pos_keyword_hits * 8, 28)
    if pros_cnt >= 3 and pros_cnt > cons_cnt and neg_review_cnt == 0:
        sentiment_delta += 12

    is_positive_ok = (neg_review_cnt == 0) and (pros_cnt >= cons_cnt) and (pros_cnt >= 1 or pos_keyword_hits >= 1)
    return sentiment_delta, is_positive_ok


def is_positively_recommended(product):
    _, is_positive_ok = evaluate_review_sentiment(product)
    return is_positive_ok


def get_effective_rank_score(product):
    base_score = float(product.get("_quality_score") or 0)
    sentiment_delta, is_pos = evaluate_review_sentiment(product)
    ad_cnt = int((product.get("_summary") or {}).get("purchase_counts", {}).get("유료 광고", 0))
    bonus = 8.0 if (ad_cnt == 0 and has_trusted_creator(product) and is_pos) else 0.0
    return base_score + sentiment_delta + bonus


def build_detail_href(pid, chip="전체", only_self=False, kw="", sort_mode="추천순", page=1):
    params = [("view", "detail"), ("pid", str(pid or "").strip())]
    if chip and chip != "전체":
        params.append(("cat", chip))
    if only_self:
        params.append(("self", "1"))
    if kw:
        params.append(("q", kw))
    if sort_mode and sort_mode != "추천순":
        params.append(("sort", sort_mode))
    if page and page > 1:
        params.append(("p", str(page)))
    return "/?" + urllib.parse.urlencode(params)


def sync_home_query_params(chip, only_self, kw, sort_mode, page):
    desired = {}
    if chip and chip != "전체":
        desired["cat"] = chip
    if only_self:
        desired["self"] = "1"
    if kw:
        desired["q"] = kw
    if sort_mode and sort_mode != "추천순":
        desired["sort"] = sort_mode
    if page and page > 1:
        desired["p"] = str(page)

    current = {
        k: str(st.query_params.get(k, ""))
        for k in ("cat", "self", "q", "sort", "p")
        if str(st.query_params.get(k, ""))
    }
    if current != desired:
        for k in ("view", "pid", "cat", "self", "q", "sort", "p"):
            if k in st.query_params:
                del st.query_params[k]
        for k, v in desired.items():
            st.query_params[k] = v


def is_authentic_quote(text):
    cleaned = re.sub(r"\s+", " ", str(text or "").strip())
    if not is_meaningful_point(cleaned):
        return False
    if CJK_CHAR_RE.search(cleaned):
        return False
    if HOLLOW_QUOTE_RE.search(cleaned):
        return False
    return True


def get_primary_video_id(product):
    rep = get_representative_rec(product)
    return str((rep or {}).get("video_id") or "")


def get_primary_visual_key(product):
    video_id = get_primary_video_id(product)
    if video_id:
        return f"video:{video_id}"
    if product.get("image_verified"):
        image_url = str(product.get("image_url") or "").strip()
        if image_url:
            return f"image:{image_url}"
    return ""


def get_latest_published_at(product):
    dates = [
        str((r.get("video") or {}).get("published_at") or "")
        for r in (product.get("recommendations") or [])
    ]
    return max(dates) if dates else ""


def arrange_diverse_visuals(items, window=6):
    remaining = list(items)
    result = []
    recent_visuals = []
    while remaining:
        picked_idx = 0
        for idx, prod in enumerate(remaining):
            visual_key = get_primary_visual_key(prod)
            if not visual_key or visual_key not in recent_visuals:
                picked_idx = idx
                break
        chosen = remaining.pop(picked_idx)
        result.append(chosen)
        visual_key = get_primary_visual_key(chosen)
        if visual_key:
            recent_visuals.append(visual_key)
            if len(recent_visuals) > window:
                recent_visuals.pop(0)
    return result


def pick_diverse_top_items(candidates, limit=10):
    selected = []
    selected_pids = set()
    used_vids = set()
    used_channels = set()

    for product in candidates:
        pid = str(product.get("product_id") or "")
        rep = get_representative_rec(product, exclude_video_ids=used_vids)
        vid = str((rep or {}).get("video_id") or "")
        ch_key = str((rep or {}).get("channel_id") or ((rep or {}).get("channel") or {}).get("channel_name") or "")
        if vid and vid not in used_vids and (not ch_key or ch_key not in used_channels):
            selected.append(product)
            selected_pids.add(pid)
            used_vids.add(vid)
            if ch_key:
                used_channels.add(ch_key)
            if len(selected) >= limit:
                return selected

    for product in candidates:
        pid = str(product.get("product_id") or "")
        if pid in selected_pids:
            continue
        rep = get_representative_rec(product, exclude_video_ids=used_vids)
        vid = str((rep or {}).get("video_id") or "")
        if vid and vid not in used_vids:
            selected.append(product)
            selected_pids.add(pid)
            used_vids.add(vid)
            if len(selected) >= limit:
                return selected

    for product in candidates:
        pid = str(product.get("product_id") or "")
        if pid not in selected_pids:
            selected.append(product)
            selected_pids.add(pid)
            if len(selected) >= limit:
                break
    return selected


def build_store_card_inner_html(product, nav_state, used_video_ids=None, badge_text=""):
    recs = product["recommendations"]
    raw_pid = str(product.get("product_id") or "").strip()
    detail_href = safe(
        build_detail_href(
            raw_pid,
            chip=nav_state["chip"],
            only_self=nav_state["only_self"],
            kw=nav_state["kw"],
            sort_mode=nav_state["sort"],
            page=nav_state["page"],
        )
    )
    representative = get_representative_rec(product, exclude_video_ids=used_video_ids)
    if used_video_ids is not None and representative and representative.get("video_id"):
        used_video_ids.add(str(representative["video_id"]))

    channel_count = product.get("_channel_count") or len({r.get("channel_id") for r in recs if r.get("channel_id")})
    rep_channel = ((representative or {}).get("channel") or {}).get("channel_name") or (
        ((recs[0].get("channel") or {}).get("channel_name") if recs else "") or "유튜버 추천"
    )
    summary = product.get("_summary") or recommendation_summary(recs)
    reason_candidates = (summary.get("reasons") or []) + (summary.get("pros") or [])
    short_reason = next(
        (str(text).strip() for text in reason_candidates if is_authentic_quote(text)),
        "",
    )
    disp_cat = map_display_category(product)
    meta = product.get("brand") or disp_cat
    detail_text = short_reason or rep_channel
    testimony_badge = "찐템 간증" if has_testimonial_support(product) else "단순 소개"
    badge_label = f"{badge_text} · {testimony_badge}" if badge_text else testimony_badge
    badge_html = f'<span class="editorial-badge">{safe(badge_label)}</span>'
    visual_html = build_product_visual_html(
        product,
        representative=representative,
        is_detail=False,
        show_video_badge=False,
    )
    return (
        f'<a class="editorial-card" href="{detail_href}" target="_top" '
        f'aria-label="{safe(product.get("canonical_name"))} 상세 보기">'
        f'<div class="editorial-thumb">{badge_html}{visual_html}</div>'
        '<div class="editorial-copy">'
        f'<p class="editorial-meta">{safe(meta)}</p>'
        f'<h3 class="editorial-name">{safe(product.get("canonical_name"))}</h3>'
        f'<p class="editorial-detail">{safe(detail_text)}</p>'
        '</div>'
        '</a>'
    )


def render_product_card(product, nav_state, used_video_ids=None):
    inner = build_store_card_inner_html(product, nav_state=nav_state, used_video_ids=used_video_ids)
    st.markdown(f'<div class="product-card">{inner}</div>', unsafe_allow_html=True)


def render_curated_section(title, subtitle, items, nav_state, badge_mode):
    used_vids = set()
    cards_html = []
    for idx, product in enumerate(items, start=1):
        if badge_mode == "rank":
            badge_text = f"{idx:02d}"
        elif badge_mode == "duplicate":
            badge_text = f'{int(product.get("_channel_count") or 0)}명 추천'
        else:
            badge_text = "광고 0%"
        cards_html.append(
            '<article class="slide">'
            + build_store_card_inner_html(
                product,
                nav_state=nav_state,
                used_video_ids=used_vids,
                badge_text=badge_text,
            )
            + '</article>'
        )
    render_editorial_carousel(title, subtitle, "".join(cards_html))


def render_home():
    products = load_public_catalog()
    st.markdown(
        '<div class="coco-masthead">'
        '<div class="coco-brand-lockup">'
        '<span class="coco-logo">coco</span>'
        '<span class="coco-tagline">광고 없이 진짜만 고른 취향 편집숍</span>'
        '</div>'
        '<div class="coco-stats">'
        f'<span class="coco-stat">검증템 {len(products):,}</span>'
        '<span class="coco-stat">광고 0%</span>'
        '</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    if "search_kw_input" not in st.session_state:
        st.session_state.search_kw_input = ""

    keyword = st.text_input(
        "검색",
        key="search_kw_input",
        placeholder="궁금한 상품명, 브랜드, 유튜버를 검색해 보세요",
        label_visibility="collapsed",
    )

    current_chip = st.session_state.get("selected_chip", "전체")
    if current_chip not in CATEGORY_OPTIONS:
        current_chip = "전체"
        st.session_state.selected_chip = "전체"

    only_self = bool(st.session_state.get("only_self_buy", False))

    with st.container(key="chip_bar"):
        chip_cols = st.columns(len(CATEGORY_OPTIONS) + 1)
        for col, chip_label in zip(chip_cols[:-1], CATEGORY_OPTIONS):
            is_selected = current_chip == chip_label
            if col.button(
                chip_label,
                key=f"chip_{chip_label}",
                type="primary" if is_selected else "secondary",
            ):
                if not is_selected:
                    st.session_state.selected_chip = chip_label
                    st.session_state.catalog_page = 1
                    st.rerun()

        self_btn_label = "✓ 🔥 내돈내산만" if only_self else "🔥 내돈내산만"
        if chip_cols[-1].button(
            self_btn_label,
            key="toggle_only_self_buy",
            type="primary" if only_self else "secondary",
        ):
            st.session_state.only_self_buy = not only_self
            st.session_state.catalog_page = 1
            st.rerun()

    current_sort = st.session_state.get("sort_mode", "추천순")
    if current_sort not in SORT_OPTIONS:
        current_sort = "추천순"
        st.session_state.sort_mode = "추천순"

    clean_kw = keyword.strip()
    filter_sig = (clean_kw, current_chip, only_self, current_sort)
    if "last_filter_sig" not in st.session_state:
        st.session_state.last_filter_sig = filter_sig
    elif st.session_state.last_filter_sig != filter_sig:
        st.session_state.last_filter_sig = filter_sig
        st.session_state.catalog_page = 1

    if len(clean_kw) >= 2 and clean_kw != st.session_state.get("last_logged_keyword"):
        st.session_state.last_logged_keyword = clean_kw
        log_event("search", search_query=clean_kw)

    is_default_landing = (not clean_kw) and (current_chip == "전체") and (not only_self) and (current_sort == "추천순")
    is_filtered_landing = (not clean_kw) and (not is_default_landing) and (current_sort == "추천순")
    top_ids = set()

    scored_items = []
    for product in products:
        if current_chip != "전체" and map_display_category(product) != current_chip:
            continue
        if only_self and not product.get("_has_self_buy"):
            continue

        match_score = score_product_search(product, clean_kw)
        if clean_kw and match_score <= 0:
            continue
        scored_items.append((match_score, product))

    if current_sort == "내돈내산순":
        scored_items.sort(
            key=lambda item: (
                item[0] if clean_kw else 0,
                1 if is_positively_recommended(item[1]) else 0,
                int((item[1].get("_summary") or {}).get("purchase_counts", {}).get("직접 구매", 0)),
                -int((item[1].get("_summary") or {}).get("purchase_counts", {}).get("유료 광고", 0)),
                get_effective_rank_score(item[1]),
            ),
            reverse=True,
        )
    elif current_sort == "중복추천순":
        scored_items.sort(
            key=lambda item: (
                item[0] if clean_kw else 0,
                int(item[1].get("_channel_count") or 0),
                len(item[1].get("recommendations") or []),
                get_effective_rank_score(item[1]),
            ),
            reverse=True,
        )
    elif current_sort == "최신리뷰순":
        scored_items.sort(
            key=lambda item: (
                item[0] if clean_kw else 0,
                get_latest_published_at(item[1]),
                get_effective_rank_score(item[1]),
            ),
            reverse=True,
        )
    else:
        scored_items.sort(
            key=lambda item: (
                item[0] if clean_kw else 0,
                get_effective_rank_score(item[1]),
                int(item[1].get("_channel_count") or 0),
                len(item[1]["recommendations"]),
            ),
            reverse=True,
        )

    top_self_buy = []
    multi_verified = []
    cat_top10 = []

    if is_default_landing:
        self_buy_pool = sorted(
            [
                p for p in products
                if p.get("_has_self_buy")
                and int((p.get("_summary") or {}).get("purchase_counts", {}).get("유료 광고", 0)) == 0
                and is_positively_recommended(p)
            ],
            key=lambda p: (get_effective_rank_score(p), int(p.get("_channel_count") or 0)),
            reverse=True,
        )
        top_self_buy = pick_diverse_top_items(self_buy_pool, limit=10)
        top_ids = {str(p.get("product_id")) for p in top_self_buy}

        multi_verified_pool = sorted(
            [
                p for p in products
                if str(p.get("product_id")) not in top_ids
                and int(p.get("_channel_count") or 0) >= 2
                and int((p.get("_summary") or {}).get("purchase_counts", {}).get("유료 광고", 0)) == 0
                and is_positively_recommended(p)
            ],
            key=lambda p: (int(p.get("_channel_count") or 0), get_effective_rank_score(p)),
            reverse=True,
        )
        multi_verified = pick_diverse_top_items(multi_verified_pool, limit=10)
        top_ids.update(str(p.get("product_id")) for p in multi_verified)
        clean_recommendations_pool = sorted(
            [
                p for p in products
                if str(p.get("product_id")) not in top_ids
                and int((p.get("_summary") or {}).get("purchase_counts", {}).get("유료 광고", 0)) == 0
                and int(p.get("_channel_count") or 0) < 2
                and is_positively_recommended(p)
            ],
            key=lambda p: (get_effective_rank_score(p), int(p.get("_channel_count") or 0)),
            reverse=True,
        )
        clean_recommendations = clean_recommendations_pool[:10]
        top_ids.update(str(p.get("product_id")) for p in clean_recommendations)

    elif is_filtered_landing:
        cat_candidates = [item[1] for item in scored_items]
        if len(cat_candidates) >= 12:
            prioritized_cat = sorted(
                cat_candidates,
                key=lambda p: (
                    1 if is_positively_recommended(p) else 0,
                    1 if (p.get("_has_self_buy") and int((p.get("_summary") or {}).get("purchase_counts", {}).get("유료 광고", 0)) == 0) else 0,
                    1 if (has_trusted_creator(p) and int((p.get("_summary") or {}).get("purchase_counts", {}).get("유료 광고", 0)) == 0) else 0,
                    1 if int((p.get("_summary") or {}).get("purchase_counts", {}).get("유료 광고", 0)) == 0 else 0,
                    int(p.get("_channel_count") or 0),
                    get_effective_rank_score(p),
                ),
                reverse=True,
            )
            cat_top10 = pick_diverse_top_items(prioritized_cat, limit=10)
            top_ids = {str(p.get("product_id")) for p in cat_top10}

    raw_shown = [
        item[1] for item in scored_items
        if str(item[1].get("product_id")) not in top_ids
    ]
    shown = raw_shown
    if current_sort == "추천순":
        shown = arrange_diverse_visuals(shown, window=6)

    page_size = 24
    pages = max(1, (len(shown) + page_size - 1) // page_size)
    page = min(max(int(st.session_state.get("catalog_page", 1)), 1), pages)
    st.session_state.catalog_page = page

    sync_home_query_params(current_chip, only_self, clean_kw, current_sort, page)
    nav_state = {"chip": current_chip, "only_self": only_self, "kw": clean_kw, "sort": current_sort, "page": page}

    if is_default_landing:
        render_curated_section(
            "실시간 내돈내산 TOP 10",
            "직접 구매해 추천한 상품을 검증 점수순으로 모았어요",
            top_self_buy,
            nav_state=nav_state,
            badge_mode="rank",
        )
        render_curated_section(
            "광고 0% 순수 추천템",
            "유료 광고 표시 없이 실제 사용 경험을 바탕으로 추천된 아이템",
            clean_recommendations,
            nav_state=nav_state,
            badge_mode="clean",
        )
        render_curated_section(
            "유튜버 중복 추천템",
            "서로 다른 채널에서 반복 선택된 상품",
            multi_verified,
            nav_state=nav_state,
            badge_mode="duplicate",
        )
    elif is_filtered_landing and cat_top10:
        if current_chip == "전체" and only_self:
            cat_title = "🔥 실시간 내돈내산 베스트 TOP 10"
            cat_sub = "유튜버가 직접 사서 써보고 추천한 핵심 1~10위"
        elif only_self:
            cat_title = f"🔥 {current_chip} 내돈내산 베스트 TOP 10"
            cat_sub = f"{current_chip} 분야에서 직접 구매해 추천한 1~10위"
        else:
            cat_title = f"🏆 {current_chip} 실시간 베스트 TOP 10"
            cat_sub = f"{current_chip} 분야에서 실사용 검증 점수가 가장 높은 1~10위"
        render_curated_section(
            cat_title,
            cat_sub,
            cat_top10,
            nav_state=nav_state,
            badge_mode="rank",
        )

    scope_label = (
        "내돈내산"
        if (current_chip == "전체" and only_self)
        else (f"{current_chip} · 내돈내산" if only_self else current_chip)
    )
    if is_default_landing:
        grid_title = "더 많은 검증 아이템"
    elif is_filtered_landing and cat_top10:
        grid_title = f"더 많은 {scope_label} 아이템"
    else:
        grid_title = f"{scope_label} 추천 아이템"

    with st.container(key="archive_head_bar"):
        h_left, h_right = st.columns([1.4, 1.6])
        h_left.markdown(
            f'<div class="curated-sec-title" style="margin:2px 0;">{safe(grid_title)} <span style="color:#D96B8A">{len(shown):,}</span></div>',
            unsafe_allow_html=True,
        )
        with h_right:
            with st.container(key="sort_bar"):
                s_cols = st.columns(len(SORT_OPTIONS))
                for s_col, s_label in zip(s_cols, SORT_OPTIONS):
                    is_s_curr = current_sort == s_label
                    if s_col.button(
                        s_label,
                        key=f"sort_{s_label}",
                        type="primary" if is_s_curr else "secondary",
                    ):
                        if not is_s_curr:
                            st.session_state.sort_mode = s_label
                            st.session_state.catalog_page = 1
                            st.rerun()

    page_products = shown[(page - 1) * page_size:page * page_size]

    used_video_ids = set()
    with st.container(key="product_grid"):
        for start in range(0, len(page_products), 4):
            cols = st.columns(4, gap="medium")
            for col, product in zip(cols, page_products[start:start + 4]):
                with col:
                    render_product_card(product, nav_state=nav_state, used_video_ids=used_video_ids)

    if pages > 1:
        page_nums = get_page_numbers(page, pages)
        with st.container(key="pagination_bar"):
            st.caption(
                f"{(page - 1) * page_size + 1:,}–{min(page * page_size, len(shown)):,} / "
                f"{len(shown):,}개 · 24개씩"
            )
            p_cols = st.columns(len(page_nums) + 2)
            if p_cols[0].button("‹", key="page_prev", disabled=page <= 1, use_container_width=True):
                st.session_state.catalog_page = page - 1
                st.session_state.scroll_to_top = True
                st.rerun()
            for idx, num in enumerate(page_nums, start=1):
                is_curr = num == page
                if p_cols[idx].button(
                    str(num),
                    key=f"page_num_{num}",
                    type="primary" if is_curr else "secondary",
                    use_container_width=True,
                ):
                    if not is_curr:
                        st.session_state.catalog_page = num
                        st.session_state.scroll_to_top = True
                        st.rerun()
            if p_cols[-1].button("›", key="page_next", disabled=page >= pages, use_container_width=True):
                st.session_state.catalog_page = page + 1
                st.session_state.scroll_to_top = True
                st.rerun()

    render_footer()

    _, admin_col = st.columns([5, 1])
    with admin_col:
        toggle_label = "관리자 닫기" if st.session_state.get("show_admin_bar") else "관리자"
        if st.button(toggle_label, key="toggle_admin_footer", use_container_width=True):
            st.session_state.show_admin_bar = not st.session_state.get("show_admin_bar", False)
            st.rerun()


try:
    active_detail_pid = str(st.session_state.get("detail_pid") or "").strip()
    if st.session_state.page == "home" and active_detail_pid:
        render_product_detail(active_detail_pid)
    elif st.session_state.page == "home":
        render_home()
    elif st.session_state.page == "dashboard":
        render_dashboard()
    elif st.session_state.page == "review":
        render_review()
    else:
        render_manage()
except Exception as exc:
    st.error(str(exc))
