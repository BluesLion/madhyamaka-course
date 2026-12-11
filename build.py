#!/usr/bin/env python3
"""產生課程網站：python3 build.py

讀取 data/syllabus.json 與 src/lessons/NNN.html（每課的內文片段），
輸出 index.html 與 lessons/NNN.html。只用 Python 標準函式庫。

課文片段開頭要有一段 meta 註解，例如：
<!--meta
{"no": 1, "title": "……", "sub": "一句話副標，顯示在左欄課程卡片與課首", "questions": ["第一個提問", "第二個提問"]}
-->
questions 依提問順序排列，對應內文中的 <div class="qa q1">、q2、q3……，
每個問答區塊的標題寫成 <div class="qa-head">提問內容</div>。
問答區塊不會留在課文裡：build 時移到頁尾，變成點了才浮出的側邊解說面板。
課文裡要放一個入口連結：<a class="qlink q3" href="#q3">被問到的那個詞</a>
（左欄「課後提問」也會打開同一個面板）。

「名詞卡」一節的表格（名詞｜梵文｜意思｜之後再見）不會顯示成一節：build 時抽出來，
在課文中每個名詞第一次出現的地方自動加連結，點了浮出名詞解說。找不到的名詞會在 build 時列出，
這時在課文裡用 <span data-term="名詞">要變成連結的字</span> 手動指定入口。
"""
import html
from html.parser import HTMLParser
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src" / "lessons"
OUT = ROOT / "lessons"
SITE_TITLE = "佛典思想史每日課程"
REPO_URL = "https://github.com/BluesLion/madhyamaka-course"

META_RE = re.compile(r"<!--meta\s*(\{.*?\})\s*-->", re.S)
H2_RE = re.compile(r"<h2>(.*?)</h2>", re.S)
QA_RE = re.compile(r'<div class="qa (q\d+)">')
TAG_RE = re.compile(r"<[^>]+>")
CLOSE_SVG = ('<svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2" '
             'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M18 6 6 18M6 6l12 12"/></svg>')

# 在載入前套用使用者選的字級與深淺色，避免畫面閃爍
PREFS_SCRIPT = """<script>
(function(){try{var d=document.documentElement,t=localStorage.getItem('mc-theme'),s=localStorage.getItem('mc-size'),c=localStorage.getItem('mc-toc'),p=localStorage.getItem('mc-palette');
if(p)d.setAttribute('data-palette',p);if(t)d.setAttribute('data-theme',t);if(s)d.setAttribute('data-size',s);if(c==='hidden'||(!c&&innerWidth<1000))d.setAttribute('data-toc','hidden');}catch(e){}})();
</script>"""

CONTROLS_SCRIPT = """<script>
(function(){
  var d=document.documentElement;
  function save(k,v){try{localStorage.setItem(k,v);}catch(e){}}
  function isDark(){var t=d.getAttribute('data-theme');if(t)return t==='dark';return window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches;}
  var sizeBtns=document.querySelectorAll('[data-set-size]');
  function markSize(){var cur=d.getAttribute('data-size')||'m';sizeBtns.forEach(function(b){b.setAttribute('aria-pressed',b.getAttribute('data-set-size')===cur);});}
  sizeBtns.forEach(function(b){b.addEventListener('click',function(){var v=b.getAttribute('data-set-size');if(v==='m'){d.removeAttribute('data-size');}else{d.setAttribute('data-size',v);}save('mc-size',v==='m'?'':v);markSize();});});
  markSize();
  var pals=[['plain','素白'],['paper','米紙'],['sepia','茶色']];
  var palBtn=document.querySelector('[data-cycle-palette]');
  function curPal(){var v=d.getAttribute('data-palette')||'plain';for(var i=0;i<pals.length;i++)if(pals[i][0]===v)return i;return 0;}
  function markPal(){if(palBtn){var i=curPal();palBtn.textContent=pals[i][1];palBtn.title='目前配色：'+pals[i][1]+'，按一下換下一種';}}
  if(palBtn)palBtn.addEventListener('click',function(){var n=pals[(curPal()+1)%pals.length][0];d.setAttribute('data-palette',n);save('mc-palette',n);if(isDark()){d.setAttribute('data-theme','light');save('mc-theme','light');markTheme();}markPal();});
  markPal();
  var themeBtn=document.querySelector('[data-toggle-theme]');
  function markTheme(){if(themeBtn)themeBtn.textContent=isDark()?'淺色':'深色';}
  if(themeBtn)themeBtn.addEventListener('click',function(){var v=isDark()?'light':'dark';d.setAttribute('data-theme',v);save('mc-theme',v);markTheme();});
  markTheme();
  var toc=document.querySelector('.course-nav'),tab=document.querySelector('.toc-tab');
  if(toc&&tab){
    var markToc=function(){var hidden=d.getAttribute('data-toc')==='hidden';tab.setAttribute('aria-expanded',!hidden);tab.setAttribute('aria-label',hidden?'展開目錄':'收起目錄');};
    var setToc=function(hide,remember){if(hide){d.setAttribute('data-toc','hidden');}else{d.removeAttribute('data-toc');}if(remember)save('mc-toc',hide?'hidden':'shown');markToc();};
    tab.addEventListener('click',function(){setToc(d.getAttribute('data-toc')!=='hidden',true);});
    toc.querySelectorAll('.nav-sections a, .nav-qs a').forEach(function(a){a.addEventListener('click',function(){if(innerWidth<1000)setToc(true,false);});});
    markToc();
  }
  var bar=document.querySelector('.readbar');
  if(bar){var upd=function(){var h=document.documentElement.scrollHeight-innerHeight;bar.style.transform='scaleX('+(h>0?Math.min(1,scrollY/h):0)+')';};addEventListener('scroll',upd,{passive:true});upd();}
  var links=[].slice.call(document.querySelectorAll('.course-nav .nav-sections a[href^="#"]'));
  if(links.length&&'IntersectionObserver' in window){
    var map={};links.forEach(function(a){map[a.getAttribute('href').slice(1)]=a;});
    var io=new IntersectionObserver(function(es){es.forEach(function(e){if(e.isIntersecting){links.forEach(function(a){a.classList.remove('active');});var a=map[e.target.id];if(a)a.classList.add('active');}});},{rootMargin:'-20% 0px -70% 0px'});
    Object.keys(map).forEach(function(id){var el=document.getElementById(id);if(el)io.observe(el);});
  }
  var layer=document.querySelector('.qa-layer');
  if(layer){
    var cur=null,depth=0,trigger=null;
    var show=function(id){var el=document.getElementById(id);if(!el||!el.classList.contains('qa-pop'))return false;if(cur&&cur!==el)cur.classList.remove('open');cur=el;el.classList.add('open');d.classList.add('qa-open');var b=el.querySelector('.qa-pop-body');if(b)b.scrollTop=0;el.focus({preventScroll:true});return true;};
    var hideNow=function(){if(!cur)return;cur.classList.remove('open');cur=null;d.classList.remove('qa-open');if(trigger){trigger.focus({preventScroll:true});trigger=null;}};
    var close=function(){if(depth>0){var n=depth;depth=0;history.go(-n);}else{history.replaceState(null,'',location.pathname+location.search);hideNow();}};
    document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a');if(!a)return;var h=a.getAttribute('href')||'';
      if(/^#[qt]\\d+$/.test(h)){if(!cur)trigger=a;if(show(h.slice(1))){e.preventDefault();history.pushState({qa:h.slice(1)},'',h);depth++;}}
      else if(a.classList.contains('qa-close')||a.classList.contains('qa-backdrop')){e.preventDefault();close();}});
    document.addEventListener('keydown',function(e){if(e.key==='Escape'&&cur)close();});
    addEventListener('popstate',function(){var m=location.hash.match(/^#([qt]\\d+)$/);if(m){show(m[1]);depth=Math.max(0,depth-1);}else{depth=0;hideNow();}});
    var m0=location.hash.match(/^#([qt]\\d+)$/);if(m0)show(m0[1]);
  }
})();
</script>"""

HEAD = """<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
{prefs}
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=LXGW+WenKai+TC:wght@400;700&family=Noto+Sans+TC:wght@400;600&family=Noto+Serif+TC:wght@600;700&display=swap">
<link rel="stylesheet" href="{base}assets/style.css?v={css_ver}">
</head>
<body>
<div class="readbar" aria-hidden="true"></div>
<header class="topbar"><div class="topbar-inner">
  <a class="brand" href="{base}index.html"><span class="brand-long">{site}</span><span class="brand-short">課程首頁</span></a>
  <div class="controls" role="group" aria-label="閱讀設定">
    <button type="button" data-set-size="s" aria-label="小字">小</button>
    <button type="button" data-set-size="m" aria-label="中字">中</button>
    <button type="button" data-set-size="l" aria-label="大字">大</button>
    <button type="button" data-cycle-palette aria-label="切換配色">素白</button>
    <button type="button" data-toggle-theme>深色</button>
  </div>
</div></header>
"""

FOOT = """
<footer class="site-footer">
  <p>經文引自 <a href="https://cbetaonline.dila.edu.tw/" target="_blank" rel="noopener">CBETA 線上閱讀</a>（中華電子佛典協會），巴利經典引自 <a href="https://suttacentral.net/" target="_blank" rel="noopener">SuttaCentral</a>。
  原始碼在 <a href="{repo}" target="_blank" rel="noopener">GitHub</a>。</p>
</footer>
{controls}
</body>
</html>
"""



TABLE_RE = re.compile(r'<div class="table-wrap">\s*<table>(.*?)</table>\s*</div>', re.S)
ROW_RE = re.compile(r"<tr>(.*?)</tr>", re.S)
TD_RE = re.compile(r"<td>(.*?)</td>", re.S)
CHEVRONS = ('<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2" '
            'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="m11 17-5-5 5-5"/><path d="m18 17-5-5 5-5"/></svg>')


def esc(s):
    return html.escape(s, quote=True)


def plain(s):
    return html.unescape(TAG_RE.sub("", s)).strip()


def load_syllabus():
    data = json.loads((ROOT / "data" / "syllabus.json").read_text(encoding="utf-8"))
    index = {}
    for unit in data["units"]:
        lessons = unit["lessons"]
        for pos, (no, title) in enumerate(lessons, 1):
            index[no] = {"title": title, "unit": unit, "pos": pos, "total": len(lessons)}
    return data, index


def load_lessons():
    lessons = {}
    for path in sorted(SRC.glob("*.html")):
        raw = path.read_text(encoding="utf-8")
        m = META_RE.search(raw)
        if not m:
            raise SystemExit(f"{path.name} 缺少 <!--meta {{...}} --> 區塊")
        meta = json.loads(m.group(1))
        meta["body"] = META_RE.sub("", raw, count=1).strip()
        lessons[int(meta["no"])] = meta
    return lessons


def css_ver():
    import hashlib
    return hashlib.md5((ROOT / "assets" / "style.css").read_bytes()).hexdigest()[:8]


def lesson_href(no, base=""):
    return f"{base}lessons/{no:03d}.html"


def add_anchors(body):
    """替章節與問答加上 id，並回傳目錄所需的資料。"""
    sections = []

    def h2(m):
        n = len(sections) + 1
        inner = m.group(1)
        label = plain(re.sub(r'<span class="time">.*?</span>', "", inner))
        sections.append((f"s{n}", label))
        return f'<h2 id="s{n}">{inner}</h2>'

    body = H2_RE.sub(h2, body)
    return body, sections


def extract_qa(body, questions):
    """把課文中的問答區塊抽出來，改成浮出面板；回傳（去掉問答的課文, 面板 HTML）。"""
    spans = _TopLevel(body).spans
    pops, keep, last = {}, [], 0
    for s, e in spans:
        el = body[s:e]
        m = QA_RE.match(el)
        if not m:
            continue
        qid = m.group(1)
        keep.append(body[last:s])
        last = e
        inner = el[m.end():el.rfind("</div>")]
        hm = re.search(r'<div class="qa-head">(.*?)</div>', inner, re.S)
        head = hm.group(1).strip() if hm else esc(questions[int(qid[1:]) - 1])
        if hm:
            inner = inner[:hm.start()] + inner[hm.end():]
        pops[qid] = (
            f'<aside class="qa qa-pop {qid}" id="{qid}" role="dialog" aria-modal="true" aria-labelledby="{qid}-t" tabindex="-1">'
            f'<div class="qa-pop-head"><h2 id="{qid}-t">{head}</h2>'
            f'<a class="qa-close" href="#" aria-label="關閉解說">{CLOSE_SVG}</a></div>'
            f'<div class="qa-pop-body">{inner.strip()}</div></aside>')
    keep.append(body[last:])
    if not pops:
        return body, ""
    layer = ['<div class="qa-layer"><a class="qa-backdrop" href="#" tabindex="-1" aria-hidden="true"></a>']
    layer += [pops[k] for k in sorted(pops, key=lambda k: int(k[1:]))]
    layer.append("</div>")
    body = re.sub(r"\n{3,}", "\n\n", "".join(keep))
    return body, "\n".join(layer)


CN_NUM = "一二三四五六七八九十"


def extract_terms(body):
    """把「名詞卡」一節拿掉，回傳（課文, 名詞清單）。名詞改由課文中的連結打開浮出面板。
    之後的章節重新編號（四 → 三）。"""
    m = re.search(r'<h2>[^<]*名詞卡.*?</h2>(.*?)(?=<h2>|\Z)', body, re.S)
    if not m:
        return body, []
    tm = TABLE_RE.search(m.group(1))
    terms = []
    if tm:
        for row in ROW_RE.findall(tm.group(1)):
            cells = TD_RE.findall(row)
            if len(cells) != 4:
                continue
            name, skt, meaning, later = (c.strip() for c in cells)
            terms.append({"name": name, "skt": skt, "def": meaning, "later": later})
    body = body[:m.start()] + body[m.end():]
    n = iter(range(len(CN_NUM)))
    body = re.sub(r"<h2>[一二三四五六七八九十]、", lambda _: f"<h2>{CN_NUM[next(n)]}、", body)
    return body, terms


def term_keys(name):
    """名詞在課文中可能的寫法：全名、括號外與括號內的寫法、以「、」分開的各項。"""
    name = plain(name).strip()
    keys = [name]
    outer = re.sub(r"（.*?）", "", name).strip()
    inner = re.findall(r"（(.*?)）", name)
    for k in [outer] + [x for i in inner for x in re.split(r"[、，]", i)]:
        if k and k not in keys:
            keys.append(k)
    for k in list(keys):
        if "、" in k:
            ps = k.split("、")
            if len(ps) == 2:
                keys += [ps[0] + j + ps[1] for j in "與和"]
            keys += [p for p in ps if len(p) > 1 and p not in keys]
    return keys


TOKEN_RE = re.compile(r"(<[^>]+>)")
BLOCKED_TAGS = {"a", "h1", "h2", "h3", "script", "style"}


def link_terms(html_text, terms, done, prefer_outside_sutra=True):
    """在課文文字中找每個名詞第一次出現的地方，包成 <a class="tlink" href="#tN">。
    不碰連結、標題、段標與出處；第一輪避開經文框，找不到再到經文裡找。"""
    # 課文裡可以手動指定入口：<span data-term="名詞">要變成連結的字</span>
    def explicit(m):
        for i, t in enumerate(terms, 1):
            if plain(t["name"]).strip() == m.group(1) and i not in done:
                done.add(i)
                return f'<a class="tlink" href="#t{i}">{m.group(2)}</a>'
        return m.group(2)
    html_text = re.sub(r'<span data-term="([^"]+)">(.*?)</span>', explicit, html_text)

    def pass_(allow_sutra):
        nonlocal html_text
        for i, t in enumerate(terms, 1):
            if i in done:
                continue
            parts = TOKEN_RE.split(html_text)
            stack = []  # (tag, kind)
            hit = None
            for pi, part in enumerate(parts):
                if part.startswith("<"):
                    tm = re.match(r"<(/?)([a-zA-Z0-9]+)([^>]*)>", part)
                    if not tm:
                        continue
                    close, tag, attrs = tm.group(1), tm.group(2).lower(), tm.group(3)
                    if tag in _TopLevel.VOID or part.endswith("/>"):
                        continue
                    if close:
                        for j in range(len(stack) - 1, -1, -1):
                            if stack[j][0] == tag:
                                del stack[j:]
                                break
                    else:
                        kind = ""
                        if tag in BLOCKED_TAGS or re.search(r'class="(seg|src|time|qa-head)"', attrs):
                            kind = "block"
                        elif 'class="sutra"' in attrs:
                            kind = "sutra"
                        stack.append((tag, kind))
                    continue
                kinds = {k for _, k in stack}
                if "block" in kinds or ("sutra" in kinds and not allow_sutra):
                    continue
                for key in t["keys"]:
                    if len(key) == 1:
                        k1 = re.escape(key)
                        # 單字名詞只在像名詞的位置才算：「苦」、苦、集、諸漏、表格裡單獨一格
                        if part.strip() == key:
                            mm = re.search(k1, part)
                        else:
                            mm = re.search(r"(?<=[「、（諸])" + k1 + r"|(?:(?<=^)|(?<=[\s，。：；「（、]))" + k1 + r"(?=[」、）])", part)
                    else:
                        mm = re.search(re.escape(key), part)
                    if mm:
                        hit = (pi, mm.start(), mm.end())
                        break
                if hit:
                    break
            if hit:
                pi, a, b = hit
                p = parts[pi]
                parts[pi] = p[:a] + f'<a class="tlink" href="#t{i}">{p[a:b]}</a>' + p[b:]
                html_text = "".join(parts)
                done.add(i)
    pass_(False)
    if not prefer_outside_sutra or len(done) < len(terms):
        pass_(True)
    return html_text


def term_layer(terms):
    out = []
    for i, t in enumerate(terms, 1):
        skt = "" if plain(t["skt"]) in ("", "—", "-") else f'<p class="term-skt">{t["skt"]}</p>'
        later = "" if plain(t["later"]) in ("", "—", "-") else f'<p class="term-next">之後再見：{t["later"]}</p>'
        out.append(
            f'<aside class="qa qa-pop term-pop" id="t{i}" role="dialog" aria-modal="true" aria-labelledby="t{i}-t" tabindex="-1">'
            f'<div class="qa-pop-head"><div class="term-pop-title"><h2 id="t{i}-t">{t["name"]}</h2>{skt}</div>'
            f'<a class="qa-close" href="#" aria-label="關閉解說">{CLOSE_SVG}</a></div>'
            f'<div class="qa-pop-body"><p class="term-def">{t["def"]}</p>{later}</div></aside>')
    return "\n".join(out)


EXT_A_RE = re.compile(r'<a (?![^>]*\btarget=)([^>]*\bhref="https?://[^"]*"[^>]*)>')


def external_new_tab(html_text):
    """課文與解說面板裡的外部連結（CBETA、SuttaCentral）一律開新分頁。"""
    return EXT_A_RE.sub(r'<a \1 target="_blank" rel="noopener">', html_text)


class _TopLevel(HTMLParser):
    """找出一段 HTML 裡最外層元素的起訖位置。"""
    VOID = {"br", "img", "hr", "meta", "link", "input", "wbr", "source", "col"}

    def __init__(self, text):
        super().__init__(convert_charrefs=False)
        self.text = text
        self.lines = [0]
        for ln in text.splitlines(keepends=True):
            self.lines.append(self.lines[-1] + len(ln))
        self.depth = 0
        self.spans = []
        self._start = None
        self.feed(text)
        self.close()

    def _off(self):
        line, col = self.getpos()
        return self.lines[line - 1] + col

    def handle_starttag(self, tag, attrs):
        if tag in self.VOID:
            if self.depth == 0:
                s = self._off()
                self.spans.append((s, s + len(self.get_starttag_text())))
            return
        if self.depth == 0:
            self._start = self._off()
        self.depth += 1

    def handle_endtag(self, tag):
        if tag in self.VOID:
            return
        self.depth -= 1
        if self.depth == 0 and self._start is not None:
            end = self.text.index(">", self._off()) + 1
            self.spans.append((self._start, end))
            self._start = None


def pair_sutra(body):
    """「原文與解說」一節：每段經文（連續幾段算一組）和它後面的解說包成一列，寬螢幕時左右對照。
    「通盤來看」以後不屬於任何一段，維持原樣；課後提問卡片放在該列下面，不進右欄。"""
    m = re.search(r'(<h2 id="s\d+">[^<]*原文與解說.*?</h2>)(.*?)(?=<h2 |\Z)', body, re.S)
    if not m:
        return body
    section = m.group(2)
    cut = section.find("<h3>")
    head, tail = (section, "") if cut < 0 else (section[:cut], section[cut:])
    spans = _TopLevel(head).spans
    elems = [head[s:e] for s, e in spans]
    out, i = [], 0
    while i < len(elems) and not elems[i].startswith('<div class="sutra"'):
        out.append(elems[i]); i += 1
    while i < len(elems):
        src, exp = [], []
        while i < len(elems) and elems[i].startswith('<div class="sutra"'):
            src.append(elems[i]); i += 1
        while i < len(elems) and not elems[i].startswith('<div class="sutra"'):
            exp.append(elems[i]); i += 1
        # 課後提問卡片不放進右欄，獨立接在這一列下面
        k = next((j for j, e in enumerate(exp) if e.startswith('<div class="qa')), len(exp))
        exp, after = exp[:k], exp[k:]
        out.append('<div class="pair"><div class="pair-src">' + "\n".join(src) + '</div>'
                   '<div class="pair-exp">' + "\n".join(exp) + "</div></div>")
        out += after
    new = "\n\n".join(out) + ("\n\n" + tail if tail else "\n\n")
    return body[:m.start(2)] + "\n\n" + new + body[m.end(2):]


def course_nav(data, syl, done, lessons, active_no=None, sections=(), qs=(), base=""):
    """左欄：依單元列出課程卡片；目前這課的卡片底下展開本課段落與課後提問。"""
    active_unit = syl[active_no]["unit"]["no"] if active_no else None
    first_unit = data["units"][0]["no"]
    out = ['<aside class="course-nav" aria-label="課程目錄"><nav class="nav-panel">']
    for unit in data["units"]:
        first, last = unit["lessons"][0][0], unit["lessons"][-1][0]
        n_done = sum(1 for no, _ in unit["lessons"] if no in done)
        is_open = unit["no"] == active_unit or (active_no is None and unit["no"] == first_unit)
        out.append(f'<details class="nav-unit"{" open" if is_open else ""}>')
        count = f"{n_done}／{len(unit['lessons'])} 課" if n_done else f"第 {first}–{last} 課"
        out.append(f'<summary><span class="unit-badge">單元{esc(unit["no"])}</span>'
                   f'<span class="nav-unit-name">{esc(unit["name"])}</span><span class="nav-unit-count">{count}</span></summary>')
        out.append('<ol class="nav-lessons">')
        for no, title in unit["lessons"]:
            sub = lessons[no].get("sub", "") if no in lessons else ""
            sub_html = f'<span class="card-sub">{esc(sub)}</span>' if sub else ""
            if no == active_no:
                out.append(f'<li class="active"><a class="lesson-card" href="{base}lessons/{no:03d}.html" aria-current="page">'
                           f'<span class="card-title">{no}．{esc(title)}</span>{sub_html}</a>')
                out.append('<ul class="nav-sections">')
                out += [f'<li><a href="#{sid}">{esc(label)}</a></li>' for sid, label in sections]
                out.append("</ul>")
                if qs:
                    out.append('<p class="nav-qs-title">課後提問</p><ul class="nav-qs">')
                    out += [f'<li><a class="q{i}" href="#q{i}">{esc(q)}</a></li>' for i, q in enumerate(qs, 1)]
                    out.append("</ul>")
                out.append("</li>")
            elif no in done:
                out.append(f'<li><a class="lesson-card" href="{base}lessons/{no:03d}.html">'
                           f'<span class="card-title">{no}．{esc(title)}</span>{sub_html}</a></li>')
            else:
                out.append(f'<li><span class="lesson-card pending"><span class="card-title">{no}．{esc(title)}</span>'
                           f'<span class="card-sub">尚未上課</span></span></li>')
        out.append("</ol></details>")
    out.append(f'</nav><button type="button" class="toc-tab" aria-label="收起目錄" aria-expanded="true">{CHEVRONS}</button></aside>')
    return "".join(out)


def render_lesson(no, meta, data, syl, done, lessons):
    info = syl[no]
    unit = info["unit"]
    title = meta.get("title") or info["title"]
    body, terms = extract_terms(meta["body"])
    body, sections = add_anchors(body)
    qs = meta.get("questions") or []
    body, qa_layer = extract_qa(body, qs)
    body = pair_sutra(body)
    if terms:
        for t in terms:
            t["keys"] = term_keys(t["name"])
        done = set()
        body = link_terms(body, terms, done)
        if qa_layer and len(done) < len(terms):
            qa_layer = link_terms(qa_layer, terms, done)
        missing = [plain(t["name"]) for i, t in enumerate(terms, 1) if i not in done]
        if missing:
            print(f"  第 {no} 課：課文中找不到這些名詞，沒有入口：{'、'.join(missing)}")
        layer_html = term_layer(terms)
        if qa_layer:
            qa_layer = qa_layer[:-len("</div>")] + layer_html + "</div>"
        else:
            qa_layer = ('<div class="qa-layer"><a class="qa-backdrop" href="#" tabindex="-1" aria-hidden="true"></a>'
                        + layer_html + "</div>")
    body = external_new_tab(body)
    qa_layer = external_new_tab(qa_layer)

    p = [HEAD.format(
        title=esc(f"第 {no} 課 {title}｜{SITE_TITLE}"),
        desc=esc(f"中觀課程第 {no} 課：{title}"),
        prefs=PREFS_SCRIPT, css_ver=css_ver(), base="../", site=esc(SITE_TITLE),
    )]
    p.append('<div class="layout">')
    p.append(course_nav(data, syl, done, lessons, no, sections, qs, base="../"))
    p.append('<main class="lesson-card-main"><article class="reading">')
    p.append('<header class="lesson-hero">')
    p.append(f'<p class="kicker"><span>單元{esc(unit["no"])}</span>{esc(unit["name"])}，本單元第 {info["pos"]}／{info["total"]} 課</p>')
    p.append(f'<h1>第 {no} 課　{esc(title)}</h1>')
    sub = meta.get("sub")
    line = (esc(sub) + "。") if sub else ""
    line += "約 15 分鐘"
    if qs:
        line += f"，{len(qs)} 則課後提問"
    p.append(f'<p class="meta">{line}</p>')
    p.append("</header>")
    p.append(body)

    prev_no, next_no = no - 1, no + 1
    if prev_no in done:
        prev = f'<a class="pg-btn" href="{prev_no:03d}.html" title="第 {prev_no} 課　{esc(syl[prev_no]["title"])}">← 上一課</a>'
    else:
        prev = '<span class="pg-btn disabled">← 上一課</span>'
    if next_no in done:
        nxt = f'<a class="pg-btn" href="{next_no:03d}.html" title="第 {next_no} 課　{esc(syl[next_no]["title"])}">下一課 →</a>'
    else:
        nxt = '<span class="pg-btn disabled" title="尚未上課">下一課 →</span>'
    p.append(f'<nav class="pager" aria-label="上一課與下一課">{prev}{nxt}</nav>')
    p.append("</article></main></div>")
    if qa_layer:
        p.append(qa_layer)
    p.append(FOOT.format(repo=REPO_URL, controls=CONTROLS_SCRIPT))
    return "\n".join(p)


def render_index(data, syl, done, lessons):
    total = len(syl)
    n_done = len(done)
    latest = max(done) if done else None
    first = min(done) if done else None

    p = [HEAD.format(
        title=esc(f"{SITE_TITLE}：以中觀為主軸"),
        desc=esc("從阿含、般若經到龍樹《中論》，以中觀為主軸按歷史順序讀懂佛典，每天 15 分鐘。"),
        prefs=PREFS_SCRIPT, css_ver=css_ver(), base="", site=esc(SITE_TITLE),
    )]
    p.append('<section class="hero"><div class="hero-inner">')
    p.append('<p class="hero-badge">以中觀為主軸，按歷史順序讀</p>')
    p.append(f"<h1>{esc(SITE_TITLE)}</h1>")
    p.append('<p class="hero-lead">每天一課、約 15 分鐘。先讀中觀要回應的阿含與部派，再讀般若經、龍樹與<a href="https://cbetaonline.dila.edu.tw/zh/T25n1509_p0057a03" target="_blank" rel="noopener">《大智度論》</a>，'
             '然後順著歷史，看中觀如何被漢傳三論、唯識、如來藏、密教、天台、華嚴、禪與藏傳各宗接續或回應。</p>')
    stats = [(len(data["units"]), "個單元"), (total, "堂課"), (n_done, "堂已上線"), (15, "分鐘一堂")]
    p.append('<div class="stats">' + "".join(f'<div class="stat"><strong>{n}</strong><span>{esc(lbl)}</span></div>' for n, lbl in stats) + "</div>")
    p.append('<p class="hero-hint">建議讀法：一天讀一課；讀的時候有問題就提出來，解答會加進那一課，點課文中的連結就能打開。</p>')
    p.append("</div></section>")

    p.append('<div class="layout">')
    p.append(course_nav(data, syl, done, lessons, None, base=""))
    p.append('<main class="lesson-card-main"><article class="reading home-card">')
    p.append('<header class="lesson-hero"><p class="kicker"><span>開始之前</span>課程說明</p><h1>每一課怎麼讀</h1>'
             '<p class="meta">每課三節，約 15 分鐘</p></header>')
    p.append('<ol class="howto-steps">'
             "<li><strong>脈絡</strong>：時代、作者、這段文字在回應什麼問題。</li>"
             "<li><strong>原文與解說</strong>：楷書、淡色底的區塊是經文，附 CBETA 連結，會在新分頁打開該行；寬螢幕上經文在左、白話解說在右。最後的「通盤來看」整理整部經的意思。</li>"
             "<li><strong>回扣與預告</strong>：連回學過的課，預告下一課，並留下幾個可以想想的問題。</li>"
             "</ol>")
    p.append('<p>課文裡底下有點線的詞可以點：灰色點線是名詞解說（中文、梵文、意思，以及之後在哪一課再出現），'
             '帶彩色小圓點的是讀課時的提問。點了解說會從旁邊浮出，課文停在原處；左欄目前這一課的底下也列出所有提問。</p>')
    if first:
        p.append('<div class="home-actions">'
                 f'<a class="pg-btn primary" href="{lesson_href(first)}">從第 {first} 課開始</a>'
                 + (f'<a class="pg-btn" href="{lesson_href(latest)}">最新一課：第 {latest} 課</a>' if latest != first else "")
                 + "</div>")
    p.append("</article></main></div>")
    p.append(FOOT.format(repo=REPO_URL, controls=CONTROLS_SCRIPT))
    return "\n".join(p)


def main():
    data, syl = load_syllabus()
    lessons = load_lessons()
    done = set(lessons)
    unknown = done - set(syl)
    if unknown:
        raise SystemExit(f"課綱裡沒有這些課號：{sorted(unknown)}")
    OUT.mkdir(exist_ok=True)
    for no, meta in sorted(lessons.items()):
        (OUT / f"{no:03d}.html").write_text(render_lesson(no, meta, data, syl, done, lessons), encoding="utf-8")
    (ROOT / "index.html").write_text(render_index(data, syl, done, lessons), encoding="utf-8")
    print(f"已產生 index.html 與 {len(done)} 課")


if __name__ == "__main__":
    main()
