import streamlit.components.v1 as components

from ui.scoring import safe


def render_editorial_carousel(title, subtitle, cards_html, empty_message="조건에 맞는 추천 상품을 준비하고 있어요."):
    cards = cards_html or f'<div class="carousel-empty">{safe(empty_message)}</div>'
    html = f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<style>
@import url('https://cdn.jsdelivr.net/gh/orioncactus/pretendard@v1.3.9/dist/web/static/pretendard.min.css');
*{{box-sizing:border-box}}
html,body{{margin:0;padding:0;background:transparent;color:#191F28;font-family:'Pretendard',-apple-system,BlinkMacSystemFont,'Apple SD Gothic Neo',sans-serif}}
.section{{padding:3px 1px 13px}}
.section-head{{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;margin:0 2px 13px}}
.heading{{min-width:0}}
.title{{margin:0;color:#191F28;font-size:21px;font-weight:800;letter-spacing:-.045em;line-height:1.25}}
.subtitle{{margin:5px 0 0;color:#8B95A1;font-size:12px;font-weight:500;line-height:1.45}}
.controls{{display:flex;flex:0 0 auto;gap:7px}}
.arrow{{display:inline-flex;align-items:center;justify-content:center;width:34px;height:34px;border:1px solid #E4E7EB;border-radius:50%;background:#fff;color:#191F28;font:inherit;font-size:18px;line-height:1;cursor:pointer;transition:background .18s,border-color .18s,opacity .18s}}
.arrow:hover:not(:disabled){{background:#F3F4F5;border-color:#C8CDD2}}
.arrow:disabled{{opacity:.35;cursor:default}}
.rail{{display:flex;gap:16px;overflow-x:auto;overscroll-behavior-x:contain;scroll-behavior:smooth;scroll-snap-type:x mandatory;-webkit-overflow-scrolling:touch;padding:3px 2px 16px;scrollbar-width:thin;scrollbar-color:#D7DADF transparent}}
.rail::-webkit-scrollbar{{height:5px}}
.rail::-webkit-scrollbar-thumb{{border-radius:8px;background:#D7DADF}}
.slide{{flex:0 0 268px;min-width:0;scroll-snap-align:start;scroll-snap-stop:always}}
.editorial-card{{position:relative;display:flex;flex-direction:column;height:100%;min-height:347px;padding:10px 10px 15px;overflow:hidden;border:1px solid #E9EAEC;border-radius:5px;background:#fff;color:inherit;text-decoration:none;transition:transform .2s ease,border-color .2s ease,box-shadow .2s ease}}
.editorial-card:hover{{transform:translateY(-3px);border-color:#D4D7DB;box-shadow:0 12px 26px rgba(25,31,40,.09)}}
.editorial-thumb{{position:relative;width:100%;aspect-ratio:16/9;overflow:hidden;background:#F2F3F4}}
.editorial-thumb img,.editorial-thumb .video-thumbnail{{display:block;width:100%;height:100%;object-fit:cover}}
.editorial-thumb .video-thumbnail-wrap{{display:block;width:100%;height:100%;margin:0}}
.editorial-thumb .product-placeholder{{display:flex;flex-direction:column;align-items:center;justify-content:center;width:100%;height:100%;gap:5px}}
.editorial-thumb .product-placeholder span{{font-size:13px;font-weight:800;letter-spacing:.14em}}
.editorial-thumb .product-placeholder small{{font-size:11px}}
.editorial-badge{{position:absolute;z-index:2;top:9px;left:9px;display:inline-flex;align-items:center;justify-content:center;min-height:23px;padding:0 8px;border-radius:2px;background:rgba(25,31,40,.9);color:#fff;font-size:10px;font-weight:700;letter-spacing:.01em}}
.editorial-copy{{display:flex;flex:1;flex-direction:column;padding:13px 3px 0}}
.editorial-meta{{margin:0 0 7px;color:#8B95A1;font-size:11px;font-weight:500;letter-spacing:.01em;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.editorial-name{{display:-webkit-box;min-height:44px;margin:0;color:#191F28;font-size:16px;font-weight:700;line-height:1.42;letter-spacing:-.035em;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;word-break:keep-all}}
.editorial-detail{{margin:9px 0 0;color:#707780;font-size:12px;font-weight:500;line-height:1.45;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}}
.carousel-empty{{display:flex;flex:0 0 100%;align-items:center;justify-content:center;min-height:140px;border:1px solid #E9EAEC;background:#fff;color:#8B95A1;font-size:13px}}
@media(max-width:640px){{
  .section-head{{align-items:center;margin-bottom:10px}}
  .title{{font-size:18px}}
  .subtitle{{max-width:245px;font-size:11px}}
  .arrow{{width:31px;height:31px}}
  .rail{{gap:12px;padding-bottom:13px}}
  .slide{{flex-basis:min(76vw,290px)}}
  .editorial-card{{min-height:325px}}
  .editorial-name{{font-size:15px}}
}}
</style>
</head>
<body>
<section class="section" aria-label="{safe(title)}">
  <div class="section-head">
    <div class="heading">
      <h2 class="title">{safe(title)}</h2>
      <p class="subtitle">{safe(subtitle)}</p>
    </div>
    <div class="controls" aria-label="상품 둘러보기">
      <button class="arrow" type="button" aria-label="이전 상품" data-direction="-1">&lsaquo;</button>
      <button class="arrow" type="button" aria-label="다음 상품" data-direction="1">&rsaquo;</button>
    </div>
  </div>
  <div class="rail" tabindex="0">{cards}</div>
</section>
<script>
const rail = document.querySelector('.rail');
const arrows = Array.from(document.querySelectorAll('.arrow'));
const updateArrows = () => {{
  const maxScroll = rail.scrollWidth - rail.clientWidth;
  arrows[0].disabled = rail.scrollLeft <= 2;
  arrows[1].disabled = rail.scrollLeft >= maxScroll - 2;
}};
arrows.forEach((button) => button.addEventListener('click', () => {{
  rail.scrollBy({{ left: Number(button.dataset.direction) * 860, behavior: 'smooth' }});
}}));
rail.addEventListener('scroll', updateArrows, {{ passive: true }});
window.addEventListener('resize', updateArrows);
updateArrows();
</script>
</body>
</html>"""
    components.html(html, height=460, scrolling=False)
