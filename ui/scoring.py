import html
import json
import re
from collections import Counter

from collector.recommendation_quality import (
    is_bad_recommendation,
    is_simple_outfit_or_purchase_fact,
)

AUTO_APPROVE_MIN_SCORE = 80
TRUSTED_CREATOR_KEYWORDS = ("잇섭", "itsub")

CATEGORIES = ["IT·전자", "뷰티", "패션", "생활·살림", "주방", "여행", "자동차", "운동·건강", "육아", "반려동물", "기타"]
IMAGE_SOURCES = ["", "brand_official", "affiliate", "manual", "youtube_thumbnail"]
IMAGE_SOURCE_LABELS = {
    "": "출처 미선택",
    "brand_official": "브랜드 공식",
    "affiliate": "제휴사 제공",
    "manual": "직접 확인",
    "youtube_thumbnail": "유튜브 썸네일",
}
CATEGORY_VISUALS = {
    "IT·전자": ("IT", "#EEF3FA", "#335C99"),
    "뷰티": ("BEAUTY", "#FBF1EC", "#9E532B"),
    "패션": ("FASHION", "#F3EFFB", "#5E439C"),
    "생활·살림": ("LIVING", "#EDF6F1", "#266B4E"),
    "주방": ("KITCHEN", "#FAF4E6", "#8C5B0E"),
    "여행": ("TRAVEL", "#EBF5F7", "#20626E"),
    "자동차": ("AUTO", "#EFF1F4", "#475261"),
    "운동·건강": ("HEALTH", "#FAEEEE", "#963333"),
    "육아": ("KIDS", "#FAF2EA", "#99531D"),
    "반려동물": ("PET", "#F2F5EA", "#566624"),
    "기타": ("PICK", "#F1F3F6", "#525E6C"),
}
INVALID_POINT_PATTERNS = (
    "원문에", "명시됨", "후기는 없음", "후기 없음", "언급 없음",
    "정보가 없음", "확인되지 않", "알 수 없", "단점 없음", "장점 없음",
    "해당 없음", "내용 없음", "특이사항 없음",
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
GENERIC_BRAND_KEYS = {
    "대기업", "중소기업", "가성비", "추천템", "인기템", "꿀템", "필수템",
    "기타", "미상", "알수없음", "무명", "브랜드", "제품", "상품",
}
HOLLOW_COPY_REGEX = re.compile(
    r"(에\s*사용된|에서\s*소개된|에서\s*추천한|에서\s*언급된|에서\s*리뷰한|으로\s*구매한|직접\s*구매\s*제품|추천\s*제품|소개\s*제품|언급\s*제품|리뷰\s*제품|협찬\s*제품|제공\s*제품)$"
)
SEARCH_SYNONYMS = {
    "태블릿": ["pad", "탭", "아이패드", "갤럭시탭", "tablet"],
    "노트북": ["laptop", "맥북", "macbook", "그램", "갤럭시북"],
    "이어폰": ["버즈", "에어팟", "earbuds", "earphone"],
    "헤드폰": ["헤드셋", "headphone", "headset"],
    "청소기": ["다이슨", "dyson", "로봇청소기", "물걸레"],
    "키보드": ["keyboard"],
    "마우스": ["mouse"],
    "보조배터리": ["파워뱅크", "powerbank", "맥세이프"],
    "패딩": ["다운", "푸퍼", "파카", "점퍼", "down", "puffer", "parka"],
    "가방": ["백", "숄더백", "토트백", "크로스백", "핸드백", "에코백", "백팩", "bag"],
    "신발": ["스니커즈", "운동화", "로퍼", "부츠", "구두", "슬리퍼", "샌들", "shoes", "sneakers"],
}

ITEM_GROUPS = (
    ("음향기기", ("헤드폰", "헤드셋", "이어폰", "버즈", "에어팟", "스피커", "사운드바", "앰프", "dac", "이어팁", "headphone", "headset", "earbuds", "earphone", "speaker")),
    ("태블릿", ("태블릿", "아이패드", "갤럭시탭", "울트라패드", "미니패드", "패드", "ipad", "tablet", "pad")),
    ("노트북·PC", ("노트북", "맥북", "그램", "갤럭시북", "미니pc", "데스크탑", "laptop", "macbook")),
    ("모니터", ("모니터", "디스플레이", "포터블모니터", "monitor", "display")),
    ("키보드·마우스", ("키보드", "마우스", "트랙패드", "장패드", "keyboard", "mouse")),
    ("충전·배터리", ("보조배터리", "충전기", "멀티탭", "맥세이프", "파워뱅크", "케이블", "어댑터", "charger", "powerbank")),
    ("스마트워치", ("스마트워치", "애플워치", "갤럭시워치", "미밴드", "워치", "watch")),
    ("카메라·촬영장비", ("카메라", "짐벌", "액션캠", "삼각대", "마이크", "조명", "오즈모", "고프로", "웹캠", "camera", "gimbal")),
    ("아이·브로우 메이크업", ("아이라이터", "아이라이너", "아이섀도우", "섀도우", "팔레트", "마스카라", "아이브로우", "브로우", "애교살", "글리터", "속눈썹", "뷰러", "eyeliner", "shadow", "mascara", "brow")),
    ("립·치크 메이크업", ("립", "틴트", "립스틱", "립밤", "립글로스", "립오일", "립펜슬", "푸딩팟", "블러셔", "치크", "하이라이터", "쉐딩", "셰딩", "컨투어", "tint", "lip", "blush", "cheek", "highlighter")),
    ("베이스 메이크업", ("쿠션", "파운데이션", "컨실러", "파우더", "팩트", "프라이머", "비비크림", "톤업크림", "cushion", "foundation", "concealer", "powder")),
    ("스킨·선케어", ("선크림", "선스틱", "썬크림", "선쿠션", "토너", "스킨", "세럼", "앰플", "에센스", "로션", "수분크림", "크림", "클렌징", "폼클렌징", "클렌징오일", "클렌징밤", "마스크팩", "필링", "패드", "sunscreen", "toner", "serum", "cream", "cleansing")),
    ("헤어·바디·향수", ("샴푸", "트리트먼트", "헤어에센스", "헤어오일", "헤어팩", "드라이기", "고데기", "바디워시", "바디로션", "핸드크림", "향수", "퍼퓸", "미스트", "shampoo", "perfume")),
    ("청소·생활가전", ("청소기", "로봇청소기", "공기청정기", "가습기", "제습기", "선풍기", "서큘레이터", "온풍기", "다리미", "스팀다리미", "면도기", "전동칫솔", "다이슨")),
    ("수납·생활용품", ("수납", "정리함", "행거", "바구니", "빨래", "건조대", "세제", "섬유유연제", "탈취제", "디퓨저", "캔들", "베개", "이불", "매트리스", "타월", "수건")),
    ("주방가전·용품", ("커피머신", "에스프레소", "에어프라이어", "블렌더", "믹서기", "전기포트", "토스터", "텀블러", "보온병", "프라이팬", "냄비", "밀폐용기", "식기", "수저", "칼", "도마")),
    ("가방·파우치", ("가방", "백팩", "숄더백", "토트백", "크로스백", "에코백", "핸드백", "파우치", "카드지갑", "지갑", "캐리어", "bag", "backpack", "pouch", "wallet")),
    ("신발", ("신발", "스니커즈", "운동화", "러닝화", "런닝화", "로퍼", "구두", "부츠", "슬리퍼", "샌들", "뮬", "슈즈", "shoes", "sneakers")),
    ("아우터", ("패딩", "다운", "자켓", "재킷", "코트", "점퍼", "바람막이", "가디건", "후리스", "플리스", "베스트", "조끼", "jacket", "coat")),
    ("상의·하의", ("티셔츠", "셔츠", "블라우스", "맨투맨", "후드", "니트", "스웨터", "바지", "팬츠", "데님", "청바지", "슬랙스", "스커트", "원피스")),
    ("패션잡화", ("모자", "볼캡", "비니", "안경", "선글라스", "벨트", "머플러", "스카프", "양말", "시계", "목걸이", "반지", "귀걸이")),
    ("영양제·건강식품", ("유산균", "비타민", "오메가3", "마그네슘", "루테인", "콜라겐", "단백질", "프로틴", "효소", "홍삼", "영양제", "보조제")),
    ("운동·홈트용품", ("덤벨", "아령", "요가매트", "폼롤러", "밴드", "마사지건", "마사지기", "러닝", "등산", "골프", "테니스")),
    ("차량용품", ("블랙박스", "차량용", "세차", "방향제", "거치대", "하이패스", "와이퍼", "코일매트")),
    ("여행·캠핑", ("텐트", "캠핑", "체어", "랜턴", "침낭", "목베개", "압축파우치")),
    ("육아·유아용품", ("기저귀", "물티슈", "젖병", "유모차", "카시트", "아기띠", "분유", "이유식", "장난감", "유아")),
    ("반려동물용품", ("사료", "간식", "배변패드", "모래", "캣타워", "하네스", "리드줄", "강아지", "고양이")),
)

EXTRA_MALLS = ("naver", "oliveyoung", "musinsa", "29cm", "zigzag", "ably")
MALL_META = {
    "naver": {
        "label": "네이버쇼핑",
        "short": "네이버쇼핑",
        "css": "shop-btn-naver",
        "badge_css": "mall-pill-naver",
        "benefit": "네이버페이 포인트 적립 · 스마트스토어/백화점 가격비교",
    },
    "coupang": {
        "label": "쿠팡 검색",
        "short": "쿠팡",
        "css": "shop-btn-coupang",
        "badge_css": "mall-pill-coupang",
        "benefit": "로켓배송 · 와우회원 무료배송 및 빠른 반품",
    },
    "oliveyoung": {
        "label": "올리브영",
        "short": "올리브영",
        "css": "shop-btn-oliveyoung",
        "badge_css": "mall-pill-oliveyoung",
        "benefit": "오늘드림 당일배송 · 올리브영 공식 멤버십 혜택",
    },
    "musinsa": {
        "label": "무신사",
        "short": "무신사",
        "css": "shop-btn-musinsa",
        "badge_css": "mall-pill-musinsa",
        "benefit": "무신사 전 상품 무료배송 · 회원 등급 할인",
    },
    "29cm": {
        "label": "29CM",
        "short": "29CM",
        "css": "shop-btn-29cm",
        "badge_css": "mall-pill-29cm",
        "benefit": "감도 깊은 셀렉트샵 · 쿠폰 및 적립금 혜택",
    },
    "zigzag": {
        "label": "지그재그",
        "short": "지그재그",
        "css": "shop-btn-zigzag",
        "badge_css": "mall-pill-zigzag",
        "benefit": "직진배송 빠른도착 · 스토어 통합 결제",
    },
    "ably": {
        "label": "에이블리",
        "short": "에이블리",
        "css": "shop-btn-ably",
        "badge_css": "mall-pill-ably",
        "benefit": "전 상품 무료배송 · 앱 전용 할인 쿠폰",
    },
}
AFFILIATE_DISCLOSURE = (
    "coco는 쿠팡 파트너스, 네이버 쇼핑 커넥트, 올리브영 쇼핑 큐레이터 등 "
    "제휴 마케팅 활동의 일환으로, 링크를 통한 구매 시 일정액의 수수료를 제공받을 수 있습니다."
)


def safe(value):
    return html.escape(str(value or ""), quote=True)


def norm_key(value):
    return re.sub(r"[^0-9a-z가-힣]+", "", str(value or "").lower())


def clean_evidence_text(value):
    text = re.sub(r"https?://\S+", "", str(value or ""))
    text = re.sub(r"\s+", " ", text).strip(" ·,-/")
    return text


def format_korean_count(value):
    try:
        n = int(value or 0)
    except (TypeError, ValueError):
        return ""
    if n <= 0:
        return ""
    if n >= 10000:
        man = n / 10000
        return f"{man:.1f}만".rstrip("0").rstrip(".")
    if n >= 1000:
        cheon = n / 1000
        return f"{cheon:.1f}천".rstrip("0").rstrip(".")
    return f"{n:,}"


def count_by(rows, key):
    return Counter(str(row.get(key) or "unknown") for row in rows)


def is_meaningful_point(text):
    cleaned = re.sub(r"\s+", " ", str(text or "").strip()).strip(" .·,-")
    if len(cleaned) < 3:
        return False
    if any(pattern in cleaned for pattern in INVALID_POINT_PATTERNS):
        return False
    if HOLLOW_COPY_REGEX.search(cleaned):
        return False
    return True


def has_testimonial_support(product):
    for recommendation in product.get("recommendations") or []:
        if is_bad_recommendation(
            reason=recommendation.get("reason"),
            evidence=recommendation.get("evidence"),
            pros=recommendation.get("pros"),
        ):
            continue
        pros = recommendation.get("pros") or []
        if any(
            is_meaningful_point(point)
            and len(str(point).strip()) >= 6
            and not is_simple_outfit_or_purchase_fact(point)
            for point in pros
        ):
            return True

        for value in (recommendation.get("reason"), recommendation.get("evidence")):
            text = clean_evidence_text(value)
            if (
                len(text) >= 18
                and is_meaningful_point(text)
                and not is_simple_outfit_or_purchase_fact(text)
                and not HOLLOW_COPY_REGEX.search(text)
                and not any(
                    phrase in text
                    for phrase in ("추천합니다", "추천해요", "적합합니다", "적합해요", "추천드려요")
                )
            ):
                return True
    return False


def has_valid_brand_and_model(product):
    brand = str(product.get("brand") or "").strip()
    model = str(product.get("model") or "").strip()
    b_key = norm_key(brand)
    m_key = norm_key(model)
    if len(b_key) < 1 or len(m_key) < 2:
        return False
    if b_key in GENERIC_BRAND_KEYS or m_key in GENERIC_BRAND_KEYS:
        return False
    if b_key == m_key:
        return False
    return True


def is_auto_approvable_product(product, recommendations=None):
    """식별 점수 80점 이상 + 브랜드/모델명 완비 + 유효 리뷰 근거 보유 여부 판별."""
    try:
        score = float(product.get("identity_score") or product.get("identification_score") or 0)
    except (TypeError, ValueError):
        score = 0
    if score < AUTO_APPROVE_MIN_SCORE:
        return False
    if not has_valid_brand_and_model(product):
        return False
    recs = recommendations if recommendations is not None else (product.get("recommendations") or [])
    if recs:
        summary = recommendation_summary(recs)
        if not (summary["pros"] or summary["cons"] or summary["reasons"]):
            return False
    return True


def passes_quality_gate(product):
    """홈 카탈로그 노출을 위한 기본 자격 필터 (과락 기준)."""
    recs = product.get("recommendations") or []
    if not recs:
        return False
    if not product.get("_has_quality_copy"):
        return False
    if not has_valid_brand_and_model(product):
        return False

    channel_count = int(product.get("_channel_count") or 0)
    raw_score = product.get("identity_score")
    if raw_score is None:
        raw_score = product.get("identification_score")
    if raw_score is not None and str(raw_score).strip() != "":
        try:
            id_score = float(raw_score)
            if id_score < AUTO_APPROVE_MIN_SCORE and channel_count < 2:
                return False
        except (TypeError, ValueError):
            pass
    return True


def _has_trusted_creator(product):
    for r in product.get("recommendations") or []:
        ch_name = str((r.get("channel") or {}).get("channel_name") or "").lower()
        if any(k in ch_name for k in TRUSTED_CREATOR_KEYWORDS):
            return True
    return False


def evaluate_review_sentiment(product):
    """혹평·비추천·단점 과다 상품을 걸러내고 진성 추천 표현을 가산점화."""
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

    # 1. 혹평·비추천 문맥 강하게 감점
    if neg_review_cnt > 0:
        sentiment_delta -= (neg_review_cnt * 45) + (neg_keyword_hits * 15)

    # 2. 단점이 장점보다 많은 호불호·결함 이슈 제품 감점
    if cons_cnt > pros_cnt:
        sentiment_delta -= (cons_cnt - pros_cnt) * 18
    if pros_cnt == 0 and cons_cnt >= 1:
        sentiment_delta -= 40

    # 3. 긍정 추천 표현 및 장점 우위 가산점
    sentiment_delta += min(pos_keyword_hits * 8, 28)
    if pros_cnt >= 3 and pros_cnt > cons_cnt and neg_review_cnt == 0:
        sentiment_delta += 12

    is_positive_ok = (neg_review_cnt == 0) and (pros_cnt >= cons_cnt) and (pros_cnt >= 1 or pos_keyword_hits >= 1)
    return sentiment_delta, is_positive_ok


def is_positively_recommended(product):
    _, is_positive_ok = evaluate_review_sentiment(product)
    return is_positive_ok


def compute_curation_score(product):
    """내돈내산 최우선 · 혹평/유료광고 감점 · 진성 추천템 우대 큐레이션 점수."""
    recs = product.get("recommendations") or []
    channel_count = int(product.get("_channel_count") or 0)
    rec_count = len(recs)
    summary = product.get("_summary") or {}
    purchase_counts = summary.get("purchase_counts") or Counter()

    buy_cnt = int(purchase_counts.get("직접 구매", 0))
    prov_cnt = int(purchase_counts.get("제품 제공", 0))
    ad_cnt = int(purchase_counts.get("유료 광고", 0))

    # 1. 기본 교차 검증 점수
    score = (channel_count * 24) + (rec_count * 6)

    # 2. 구매 투명도 가중치 (내돈내산 최우선, 내돈내산 없는 유료광고 강하게 감점)
    score += buy_cnt * 28
    score += prov_cnt * 4
    score -= ad_cnt * 25

    if buy_cnt >= 1 and ad_cnt == 0:
        score += 20
    elif buy_cnt == 0 and ad_cnt >= 1:
        score -= 35

    # 대표 신뢰 크리에이터(잇섭 등) 무광고 리뷰 가산점
    if ad_cnt == 0 and _has_trusted_creator(product):
        score += 18

    # 3. 리뷰 깊이 및 원문 근거 보너스
    if any(is_single_product_video(product, r) for r in recs):
        score += 8

    pros_cnt = len(summary.get("all_pros") or [])
    cons_cnt = len(summary.get("all_cons") or [])
    if pros_cnt >= 1 and cons_cnt >= 1:
        score += 6
    elif (pros_cnt + cons_cnt) >= 2:
        score += 3

    if any(len(clean_evidence_text(r.get("evidence"))) >= 15 for r in recs):
        score += 5

    # 4. 리뷰 긍·부정 감성 및 장단점 균형 반영
    sentiment_delta, _ = evaluate_review_sentiment(product)
    score += sentiment_delta

    return score


def detect_item_group(product):
    """상품명·모델명·검색 키워드에서 세부 품목군(예: 음향기기, 아이·브로우 메이크업 등) 추출."""
    text = " ".join([
        str(product.get("canonical_name") or ""),
        str(product.get("model") or ""),
        str(product.get("search_keyword") or ""),
    ]).lower()
    compact = norm_key(text)
    for group_name, keywords in ITEM_GROUPS:
        for kw in keywords:
            if kw in text or kw in compact:
                return group_name
    return ""


def _extract_product_tokens(product):
    """브랜드명을 제외한 상품 핵심 단어 및 2~3음절 품목 어미 추출."""
    brand_norm = norm_key(product.get("brand"))
    raw = " ".join([
        str(product.get("canonical_name") or ""),
        str(product.get("search_keyword") or ""),
    ]).lower()
    tokens = set()
    suffixes = set()
    for word in re.findall(r"[0-9a-z가-힣]{2,}", raw):
        w_norm = norm_key(word)
        if not w_norm or w_norm == brand_norm or w_norm.isdigit():
            continue
        tokens.add(w_norm)
        if re.fullmatch(r"[가-힣]{3,}", w_norm):
            suffixes.add(w_norm[-2:])
            if len(w_norm) >= 4:
                suffixes.add(w_norm[-3:])
    return tokens, suffixes


def get_related_products(product, all_products, limit=3):
    """1순위 세부 품목군 -> 2순위 동일 카테고리 내 핵심 단어/어미 유사 상품 -> 3순위 동일 카테고리 인기 상품."""
    pid = str(product.get("product_id") or "")
    category = product.get("category") or "기타"
    target_group = detect_item_group(product)
    target_tokens, target_suffixes = _extract_product_tokens(product)

    same_group = []
    keyword_similar = []
    same_category = []

    for item in all_products:
        if str(item.get("product_id") or "") == pid:
            continue
        item_cat = item.get("category") or "기타"
        item_group = detect_item_group(item)

        if target_group and item_group == target_group:
            same_group.append(item)
            continue

        if item_cat == category:
            item_tokens, item_suffixes = _extract_product_tokens(item)
            overlap_score = (len(target_tokens & item_tokens) * 3) + len(target_suffixes & item_suffixes)
            if overlap_score > 0:
                keyword_similar.append((overlap_score, item))
            else:
                same_category.append(item)

    keyword_similar.sort(key=lambda pair: pair[0], reverse=True)
    similar_items = [pair[1] for pair in keyword_similar]

    combined = (same_group + similar_items + same_category)[:limit]
    if target_group and same_group:
        heading_label = target_group
    elif similar_items:
        heading_label = f"{category} 관련"
    else:
        heading_label = category
    return combined, heading_label


def score_product_search(product, query):
    tokens = [t.strip().lower() for t in str(query or "").split() if t.strip()]
    if not tokens:
        return 1

    primary_text = " ".join([
        str(product.get("canonical_name") or ""),
        str(product.get("brand") or ""),
        str(product.get("model") or ""),
        str(product.get("search_keyword") or ""),
    ]).lower()

    meta_text = " ".join([
        str(product.get("category") or ""),
        " ".join(
            str((r.get("channel") or {}).get("channel_name") or "")
            for r in (product.get("recommendations") or [])
        ),
        " ".join(
            str((r.get("video") or {}).get("title") or "")
            for r in (product.get("recommendations") or [])
        ),
    ]).lower()

    review_parts = []
    for r in (product.get("recommendations") or []):
        reason = str(r.get("reason") or "").strip()
        if is_meaningful_point(reason):
            review_parts.append(reason)
        for p in (r.get("pros") or []):
            if is_meaningful_point(p):
                review_parts.append(str(p))
        for c in (r.get("cons") or []):
            if is_meaningful_point(c):
                review_parts.append(str(c))
    review_text = " ".join(review_parts).lower()

    total_score = 0
    for token in tokens:
        synonyms = SEARCH_SYNONYMS.get(token, [])
        if token in primary_text:
            total_score += 10
        elif any(syn in primary_text for syn in synonyms):
            total_score += 6
        elif token in meta_text:
            total_score += 4
        elif token in review_text or any(syn in review_text for syn in synonyms):
            total_score += 2
        else:
            return 0
    return total_score


def parse_extra_partner_links(product):
    raw = str(product.get("affiliate_note") or "").strip()
    links = {mall: "" for mall in EXTRA_MALLS}
    memo = ""
    if not raw:
        return links, memo
    if raw.startswith("{"):
        try:
            data = json.loads(raw)
            if isinstance(data, dict):
                for mall in EXTRA_MALLS:
                    url = str(data.get(mall) or "").strip()
                    if url.startswith(("https://", "http://")):
                        links[mall] = url
                memo = str(data.get("memo") or "").strip()
                return links, memo
        except Exception:
            pass
    memo = raw
    return links, memo


def serialize_extra_partner_links(links, memo=""):
    clean_links = {
        mall: str(links.get(mall) or "").strip()
        for mall in EXTRA_MALLS
        if str(links.get(mall) or "").strip().startswith(("https://", "http://"))
    }
    clean_memo = str(memo or "").strip()
    if not clean_links:
        return clean_memo or None
    payload = dict(clean_links)
    if clean_memo:
        payload["memo"] = clean_memo
    return json.dumps(payload, ensure_ascii=False)


def has_partner_deal(product):
    if product.get("affiliate_verified") and str(product.get("coupang_url") or "").startswith("https://link.coupang.com/"):
        return True
    extra_links, _ = parse_extra_partner_links(product)
    return any(bool(url) for url in extra_links.values())


def detect_product_malls(product, include_all_default=False):
    extra_links, _ = parse_extra_partner_links(product)
    has_coupang_partner = bool(
        product.get("affiliate_verified")
        and str(product.get("coupang_url") or "").startswith("https://link.coupang.com/")
    )
    has_naver_partner = bool(extra_links.get("naver"))
    category = str(product.get("category") or "").strip()

    buttons = [
        {
            "mall": "naver",
            "label": "네이버 최저가" if has_naver_partner else "네이버쇼핑",
            "css": "shop-btn-naver",
            "is_partner": has_naver_partner,
        }
    ]

    if include_all_default or category != "패션" or has_coupang_partner:
        buttons.append(
            {
                "mall": "coupang",
                "label": "쿠팡 최저가" if has_coupang_partner else "쿠팡 검색",
                "css": "shop-btn-coupang",
                "is_partner": has_coupang_partner,
            }
        )

    if extra_links.get("oliveyoung") or (include_all_default and category == "뷰티"):
        buttons.append(
            {
                "mall": "oliveyoung",
                "label": MALL_META["oliveyoung"]["label"],
                "css": MALL_META["oliveyoung"]["css"],
                "is_partner": bool(extra_links.get("oliveyoung")),
            }
        )

    fashion_malls = ("musinsa", "29cm", "zigzag", "ably")
    registered_fashion = [m for m in fashion_malls if extra_links.get(m)]
    if registered_fashion:
        for mall_key in registered_fashion:
            buttons.append(
                {
                    "mall": mall_key,
                    "label": MALL_META[mall_key]["label"],
                    "css": MALL_META[mall_key]["css"],
                    "is_partner": True,
                }
            )
    elif include_all_default and category == "패션":
        buttons.append(
            {
                "mall": "musinsa",
                "label": MALL_META["musinsa"]["label"],
                "css": MALL_META["musinsa"]["css"],
                "is_partner": False,
            }
        )

    return buttons


def get_page_numbers(current_page, total_pages):
    if total_pages <= 5:
        return list(range(1, total_pages + 1))
    if current_page <= 3:
        return [1, 2, 3, 4, total_pages]
    if current_page >= total_pages - 2:
        return [1, total_pages - 3, total_pages - 2, total_pages - 1, total_pages]
    return [1, current_page - 1, current_page, current_page + 1, total_pages]


def is_single_product_video(product, rec):
    title_norm = norm_key((rec.get("video") or {}).get("title"))
    if not title_norm:
        return False
    brand_norm = norm_key(product.get("brand"))
    model_norm = norm_key(product.get("model"))
    return bool(
        (len(brand_norm) >= 2 and brand_norm in title_norm)
        or (len(model_norm) >= 2 and model_norm in title_norm)
    )


def sort_recommendations(product, recommendations):
    return sorted(
        recommendations or [],
        key=lambda rec: (
            1 if is_single_product_video(product, rec) else 0,
            int((rec.get("video") or {}).get("view_count") or 0),
            float(rec.get("confidence") or 0),
            str((rec.get("video") or {}).get("published_at") or ""),
        ),
        reverse=True,
    )


def get_representative_rec(product, exclude_video_ids=None):
    ranked = sort_recommendations(product, product.get("recommendations") or [])
    valid = [rec for rec in ranked if rec.get("video_id")]
    if not valid:
        return None
    if exclude_video_ids:
        distinct = [rec for rec in valid if str(rec.get("video_id")) not in exclude_video_ids]
        if distinct:
            return distinct[0]
    return valid[0]


def recommendation_summary(recommendations):
    purchase_counts = Counter()
    pros = Counter()
    cons = Counter()
    seen_pros = {}
    seen_cons = {}
    reasons = []
    seen_reasons = set()

    for rec in recommendations:
        purchase_counts[str(rec.get("purchase_type") or "확인되지 않음").strip()] += 1
        reason_text = re.sub(r"\s+", " ", str(rec.get("reason") or "").strip()).strip(" .")
        if is_meaningful_point(reason_text):
            r_key = norm_key(reason_text)
            if r_key and r_key not in seen_reasons:
                seen_reasons.add(r_key)
                reasons.append(reason_text)

        for value in rec.get("pros") or []:
            text = re.sub(r"\s+", " ", str(value).strip()).strip(" .")
            if is_meaningful_point(text):
                p_key = norm_key(text)
                if p_key:
                    canonical = seen_pros.setdefault(p_key, text)
                    pros[canonical] += 1

        for value in rec.get("cons") or []:
            text = re.sub(r"\s+", " ", str(value).strip()).strip(" .")
            if is_meaningful_point(text):
                c_key = norm_key(text)
                if c_key:
                    canonical = seen_cons.setdefault(c_key, text)
                    cons[canonical] += 1

    return {
        "purchase_counts": purchase_counts,
        "pros": [text for text, _ in pros.most_common(3)],
        "cons": [text for text, _ in cons.most_common(3)],
        "all_pros": pros.most_common(12),
        "all_cons": cons.most_common(12),
        "reasons": reasons[:6],
    }
