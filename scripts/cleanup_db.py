import json, os, re, sys, urllib.parse, urllib.request

SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
if not SUPABASE_URL or not SUPABASE_KEY:
    print("오류: SUPABASE_URL과 SUPABASE_SERVICE_ROLE_KEY를 먼저 입력하세요.")
    sys.exit(1)

HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
}
VALID_CATEGORIES = {"IT·전자", "뷰티", "패션", "생활·살림", "주방", "여행", "자동차", "운동·건강", "육아", "반려동물", "기타"}
BEAUTY_KW = ("립틴트", "틴트", "립스틱", "립밤", "블러셔", "하이라이터", "쉐딩", "쿠션", "파운데이션", "컨실러", "파우더", "아이섀도우", "섀도우", "마스카라", "아이라이너", "아이브로우", "선크림", "토너", "세럼", "앰플", "수분크림", "클렌징", "마스크팩", "향수", "핸드크림", "샴푸")
FASHION_KW = ("로퍼", "슬링백", "스니커즈", "운동화", "자켓", "코트", "니트", "패딩", "가방", "백팩")
LIVING_KW = ("스파클링", "음료", "매실", "주스", "커피", "원두", "캡슐커피", "콤부차", "간식", "과자", "라면", "소스", "밀키트", "수납", "정리함", "세제", "이불", "베개")
KITCHEN_KW = ("프라이팬", "냄비", "텀블러", "에어프라이어", "커피머신", "블렌더", "밀폐용기", "도마")
HEALTH_KW = ("유산균", "비타민", "오메가3", "마그네슘", "단백질", "프로틴", "영양제", "폼롤러", "요가매트")

CJK_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
INVALID_PATTERNS = ("원문에", "명시됨", "후기는 없음", "후기 없음", "언급 없음", "정보가 없음", "확인되지 않", "알 수 없", "단점 없음", "장점 없음", "해당 없음", "내용 없음", "특이사항 없음")
HOLLOW_RE = re.compile(r"(템으로\s*(소개|추천|언급|선정)|제품으로\s*(소개|추천|언급|선정)|아이템으로\s*(소개|추천|언급|선정)|(소개|추천|언급|리뷰|선정|사용)됨\.?$|(소개|추천|언급|리뷰|선정)한\s*(제품|템|아이템)|100%\s*내돈내산\s*템)")
NEGATIVE_PATTERNS = ("안 팔", "팔리지 않", "인기가 없", "후회", "비추천", "비추", "사지 마", "사지마", "구매 비추", "구매하지 마", "추천하지 않", "추천 안", "비싸기만", "돈 아깝", "아깝다", "실망", "최악", "결함", "불량", "환불", "반품", "중고로 팔", "방출", "처분", "비추천템")

def fetch_all(table):
    rows, start, step = [], 0, 1000
    while True:
        req = urllib.request.Request(f"{SUPABASE_URL}/rest/v1/{table}?select=*", headers={**HEADERS, "Range": f"{start}-{start + step - 1}"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            batch = json.loads(resp.read().decode("utf-8"))
        if not batch: break
        rows.extend(batch)
        if len(batch) < step: break
        start += step
    return rows

def patch_row(table, pk_col, pk_val, payload):
    url = f"{SUPABASE_URL}/rest/v1/{table}?{pk_col}=eq.{urllib.parse.quote(str(pk_val), safe='')}"
    req = urllib.request.Request(url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"), method="PATCH", headers={**HEADERS, "Prefer": "return=minimal"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        resp.read()

def is_clean(text):
    t = re.sub(r"\s+", " ", str(text or "").strip())
    return len(t) >= 3 and not CJK_RE.search(t) and not any(p in t for p in INVALID_PATTERNS) and not HOLLOW_RE.search(t)

def norm_cat(prod):
    raw = str(prod.get("category") or "기타").strip()
    text = f"{prod.get('canonical_name') or ''} {prod.get('search_keyword') or ''}".lower()
    if any(k in text for k in BEAUTY_KW): return "뷰티"
    if any(k in text for k in FASHION_KW): return "패션"
    if any(k in text for k in KITCHEN_KW): return "주방"
    if any(k in text for k in HEALTH_KW): return "운동·건강"
    if any(k in text for k in LIVING_KW): return "생활·살림"
    return raw if raw in VALID_CATEGORIES else "기타"

products, recs = fetch_all("products"), fetch_all("recommendations")
recs_by_pid = {}
for r in recs:
    recs_by_pid.setdefault(str(r.get("product_id") or ""), []).append(r)

rec_updates = []
for r in recs:
    pk_col = "id" if "id" in r else ("recommendation_id" if "recommendation_id" in r else None)
    if not pk_col: continue
    patch = {}
    if str(r.get("reason") or "").strip() and not is_clean(r.get("reason")): patch["reason"] = None
    if isinstance(r.get("pros"), list):
        cp = [p for p in r["pros"] if is_clean(p)]
        if len(cp) != len(r["pros"]): patch["pros"] = cp
    if isinstance(r.get("cons"), list):
        cc = [c for c in r["cons"] if is_clean(c)]
        if len(cc) != len(r["cons"]): patch["cons"] = cc
    if patch: rec_updates.append((pk_col, r[pk_col], patch))

prod_updates, cat_cnt, hide_cnt = [], 0, 0
for p in products:
    pid = str(p.get("product_id") or "")
    if not pid: continue
    patch = {}
    nc = norm_cat(p)
    if str(p.get("category") or "") != nc:
        patch["category"] = nc
        cat_cnt += 1
    t_pros = sum(len([x for x in (r.get("pros") or []) if is_clean(x)]) for r in recs_by_pid.get(pid, []))
    t_cons = sum(len([x for x in (r.get("cons") or []) if is_clean(x)]) for r in recs_by_pid.get(pid, []))
    has_neg = any(any(neg in f"{r.get('evidence') or ''} {r.get('reason') or ''}" for neg in NEGATIVE_PATTERNS) for r in recs_by_pid.get(pid, []))
    if str(p.get("status") or "") == "approved" and (has_neg or t_cons > t_pros or (t_pros == 0 and t_cons >= 1)):
        patch["status"] = "rejected"
        hide_cnt += 1
    if patch: prod_updates.append(("product_id", pid, patch))

print(f"전체 상품: {len(products)}개 / 추천글: {len(recs)}개")
print(f"- 카테고리 재정렬: {cat_cnt}개 / 비노출 전환: {hide_cnt}개 / 문구 정제: {len(rec_updates)}개")
if "--apply" not in sys.argv:
    print("실제 반영 명령어: python scripts/cleanup_db.py --apply")
else:
    for pk_col, pk_val, patch in rec_updates: patch_row("recommendations", pk_col, pk_val, patch)
    for pk_col, pk_val, patch in prod_updates: patch_row("products", pk_col, pk_val, patch)
    print("[DB 일괄 정제 완료]")
