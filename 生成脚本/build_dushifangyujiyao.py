# -*- coding: utf-8 -*-
r"""《讀史方輿紀要》竖排雕版 26 册 + 独立总目 生成器（2026-12-24）。

定稿版式（与《戰國策》《淮南子》《莊子》《列子》《韓非子》《荀子》《墨子》《管子》同套）：
  · 主干 zhvt-5ju-2lie：每段只写一行 \hspace*{2em}…\\，折列全交 class；末段 \par 收尾。
  · 宫墙红 #9A2E2E 版框 + class 原生 title 框钤印（鱼尾上方）+ 书口 18pt/16pt \hfil 居中。
  · 底本：C:/git/core-books/地理/读史方舆纪要-清-顾祖禹.txt
    （UTF-8，130 卷 278.8 万汉字，简体，含 589 种 PUA 11,080 处与较多 OCR 乱码）。
  · 缺字处理：高频可确证 PUA 建考订映射表（41 种），其余 PUA / OCR 乱码 → □；
    部件组合字去括号保留部件连写；〔…〕取补文；[…] 编码占位 → □。
    所有改动逐条记入 生成脚本/缺字清单.txt 与 考订映射表.txt。
  · 简繁 opencc s2t（保护说义「云」不转「雲」，地名/名物「云」转「雲」）；
    正文现代标点 → 圆圈句读（保留《》【】○◇，以存原书引书与分条层次）。
  · 分册：卷首（叙/总叙/凡例/序）并入冊一；其余每册 5 卷，共 26 册。
"""
import collections
import pathlib
import re
import shutil
import subprocess
import sys

import opencc

BASE = pathlib.Path(__file__).resolve().parent
ROOT = BASE.parent
OUT = ROOT / "源码"
SRC = pathlib.Path("C:/git/core-books/地理/读史方舆纪要-清-顾祖禹.txt")
SEAL = ROOT / "模板" / "yshs.png"
FONT_PATH = "C:/Users/Administrator/Desktop/LaTex/fonts/"
MAIN_FONT_PATH = "C:/Users/Administrator/texmf/fonts/opentype/public/GenRyuMin2TW/"
XIELATEX = "xelatex"

CN = "一二三四五六七八九十"
BOX = "□"
VOL_PER_BOOK = 5
TOTAL_VOLS = 130
TOTAL_BOOKS = (TOTAL_VOLS + VOL_PER_BOOK - 1) // VOL_PER_BOOK  # 26

# ────────────────────── 高频 PUA 考订映射（繁体终形，均强语境确证） ──────────────────────
PUA_MAP = {
    "\ue3d7": "祐",   # 朱祐、天祐元年 / 三年（848）
    "\ue438": "穀",   # 館穀、穀熟縣、穀城（377）
    "\ue2d7": "甃",   # 始甃以磚石、甃甓完固（263）
    "\ue29e": "巂",   # 越巂郡（248）
    "\ue180": "獞",   # 犭獞、蠻獞（239）
    "\ue467": "阨",   # 險易阨塞、關梁阻阨、九邊阨口（227）
    "\ue1ca": "洺",   # 洺州、洺水（186）
    "\ue2e9": "牂",   # 牂牁郡（185）
    "\ue2e8": "牁",   # 牂牁（145）
    "\ue3a3": "浚",   # 北直浚縣、浚縣界（165）
    "\ue24c": "汧",   # 汧水出弦蒲藪、汧州（152）
    "\ue383": "珪",   # 魏拓跋珪（144）
    "\ue24e": "鄜",   # 鄜州中部縣（138）
    "\ue245": "僰",   # 僰道、南兼僰爨（100）
    "\ue251": "汧",   # 襄公徙居汧、汧城（98）
    "\ue437": "婁",   # 婁門、婁關、婁城鄉（84）
    "\ue37b": "弇",   # 耿弇（79）
    "\ue422": "勣",   # 徐世勣、李世勣（74）
    "\ue303": "峙",   # 繁峙縣（68）
    "\ue16c": "瑄",   # 朱瑄、陳敬瑄（66）
    "\ue3a7": "玠",   # 吳玠（65）
    "\ue2bf": "玠",   # 吳玠、毛玠（58）
    "\ue257": "漢",   # 漢水、邊帶漢沔（56）
    "\ue424": "幹",   # 蕭幹、留幹嶺、樓世幹（56）
    "\ue255": "滻",   # 霸滻二水（56）
    "\ue421": "璟",   # 唐休璟、南唐主璟（53）
    "\ue1ce": "詧",   # 岳陽王蕭詧（52）
    "\ue3af": "郃",   # 郃陽、郃城（52）
    "\ue143": "澂",   # 澂江府（51）
    "\ue37a": "濠",   # 台濠（51）
    "\ue48f": "愛",   # 愛州，漢九真郡地（49）
    "\ue483": "枌",   # 禱豐枌榆社（46）
    "\ue27d": "淄",   # 淄水、臨淄（45）
    "\ue410": "轘",   # 轘轅、轘轅山（45）
    "\ue428": "酇",   # 酇縣有馬頭郡（45）
    "\ue3f6": "顒",   # 河間王顒、邢顒（44）
    "\ue29a": "嶢",   # 嶢關，藍田縣東南（43）
    "\ue24d": "鄠",   # 鄠縣東有豐城（42）
    "\ue35f": "靺",   # 室韋、靺鞨（39）
    "\ue361": "鞨",   # 靺鞨（39）
    "\ue406": "嚈",   # 嚈噠（38）
}

# 「云」说义保护：仅在下列名物/地名语境恢复为「雲」
YUN_CLOUD_AFTER = (
    "南中州县陽龍夢氣表巖溪霄霧安漢峰洞嶺內臺城岡谷水海門寺宮觀樓橋棧"
    "騎旗車師物霓霞煙影色勢路程逵衢階閣榭廊窗軒亭蓋際居頂岫澤杜和兩雨"
    "雪霜露風日星天垓極端杪外間底頭/"
)
YUN_CLOUD_BEFORE = "白密縉青蒼黃瑞祥浮屯積連凌攀乘駕騰飛景卿慶彩紫玄素紅丹翠碧煙風霄漢"
HOLD = "\x02"

# ────────────────────── 导言模板 ──────────────────────
PREAMBLE = r"""\documentclass{zhvt-classic}
\usepackage{xcolor}
\usepackage{graphicx}
\definecolor{gongqianghong}{HTML}{9A2E2E}
\ExplSyntaxOn
\color_set:nnn { gongqianghong } { HTML } { 9A2E2E }
\ExplSyntaxOff
\zhvtset{
  grid color       = gongqianghong,
  main font        = GenRyuMin2TW-SB,
  main font path   = @MAIN_FONTPATH@,
  jiazhu font      = GenRyuMin2TW-M,
  jiazhu font path = @MAIN_FONTPATH@,
  shukou page number chars = 5,
  shukou title chars = 4,
}

\newCJKfontfamily{\qijifont}[Path=@FONTPATH@, Extension=.ttf, RawFeature={vertical:+vert:+vhal}]{qiji-combo}

\title{讀史方輿紀要}[@DISPLAY@][1.6]
\author{清·顧祖禹　撰}
\maker{闲叟漫记·重製}

\ExplSyntaxOn
\AtBeginDocument{
  \dim_set:Nn \l__zhvt_shukou_chapter_title_start_dim
    { \l__zhvt_shukou_title_height_dim + \l__zhvt_font_size_dim * 2 }
  \dim_set:Nn \l__zhvt_shukou_page_number_start_dim
    { \l__zhvt_shukou_chapter_title_start_dim + \l__zhvt_shukou_chapter_title_height_dim }
}
\NewDocumentCommand { \smartclear } { } {
  \int_compare:nNnTF { \value{thisframe} } = { 2 }
    { \newpage\newpage }
    { \clearpage }
}
% 卷题命令：#1=书口短题，#2=卷端完整题，#3=目录短题（不折列）
\NewDocumentCommand { \juan } { mmm } {
  \smartclear
  \tl_set:Nn \l__zhvt_chapter_title_tl { #1 }
  \tl_set:Nn \l_tmpa_tl { #2 }
  \tl_set:Nx \l_tmpb_tl { \zhnum { page } }
  \tl_put_left:Nn \l_tmpb_tl { \hspace { 1em } }
  \tl_put_left:Nn \l_tmpb_tl { #3 }
  \tl_put_left:Nn \l_tmpb_tl { \par \hspace { 2em } \fontsize{27.2pt}{14.4mm}\selectfont }
  \addtocontents { toc } { \l_tmpb_tl }
  \skip_horizontal:n { \l__zhvt_font_size_dim * 4 }
  \l_tmpa_tl
  \par
  \thispagestyle { empty }
}
\ExplSyntaxOff

\begin{document}
\xeCJKDeclareCharClass{CJK}{"25A1,"25CB,"25C7,"25CE}

\ExplSyntaxOn
\cs_set_protected:Npn \__zhvt_set_shukou_content: {
  \setstaticcontents * { title } {
    \vbox_to_ht:nn { \l__zhvt_baseline_skip_dim } {
      \vskip 14.2pt
      \hbox_to_wd:nn { \l__zhvt_shukou_title_height_dim } {
        \hfil
        \rotatebox [ origin = c ] { 90 } {
          \includegraphics [ width = 7mm , height = 33.8mm ] { yshs.png }
        }
        \hfil
      }
    }
  }
  \setdynamiccontents * { chapter }
  { \color{gongqianghong} \vbox { \vskip 8.2pt \hbox to \l__zhvt_shukou_chapter_title_height_dim
      { \hfil \fontsize{18pt}{18pt}\selectfont \l__zhvt_title_str \quad \l__zhvt_chapter_title_tl \hfil } } }
  \setdynamiccontents * { page~number }
  { \color{gongqianghong} \vbox { \vskip 9.2pt \hbox to \l__zhvt_shukou_page_number_height_dim
      { \hfil \fontsize{16pt}{16pt}\selectfont \zhnum { page } \hfil } } }
}
\__zhvt_set_shukou_content:
\ExplSyntaxOff

\maketitle
\tableofcontents
"""

TOC_PREAMBLE_EXTRA = r"""
\RenewDocumentCommand \tableofcontents { } {
  \clearpage
  目錄
  \input{mulu.toc}
  \clearpage
}
"""


def head(display):
    return (PREAMBLE.replace("@FONTPATH@", FONT_PATH)
                    .replace("@MAIN_FONTPATH@", MAIN_FONT_PATH)
                    .replace("@DISPLAY@", display))


def int2cn(n):
    r"""整数 1..999 → 汉字数字，与 class \zhnum 一致。"""
    d = "零一二三四五六七八九"
    s = ""
    if n >= 100:
        a, n = divmod(n, 100)
        s += (d[a] if a > 1 else "") + "百"
        if n == 0:
            return s
        if n < 10:
            s += "零"
    if n >= 10:
        a, n = divmod(n, 10)
        s += (d[a] if a > 1 else "") + "十"
    if n:
        s += d[n]
    return s


def cn2int(s):
    """汉字数字 → 整数。"""
    s = s.replace("零", "").replace("〇", "")
    d = {c: i for i, c in enumerate(CN, 1)}
    total = 0
    if "百" in s:
        a, b = s.split("百", 1)
        total += (d.get(a, 1) if a else 1) * 100
        s = b
    if "十" in s:
        a, b = s.split("十", 1)
        total += (d.get(a, 1) if a else 1) * 10
        s = b
    if s:
        total += d.get(s, 0)
    return total


# ────────────────────── 清洗与简繁 ──────────────────────
KEEP_SYMBOLS = set("，。、：；？！《》【】○◇·□（）“”‘’")


def is_pua(c):
    return "\ue000" <= c <= "\uf8ff"


def is_han(c):
    return "\u4e00" <= c <= "\u9fff" or 0x3400 <= ord(c) <= 0x4DBF or ord(c) > 0x20000


def clean_text(s, log, where, pua_stat=None):
    """缺字/OCR 乱码/校勘括号保守清洗，所有改动汇总记入 log。"""
    orig = s

    def ctx(tok):
        i = orig.find(tok)
        if i < 0:
            return orig[:90]
        a, b = max(0, i - 18), min(len(orig), i + len(tok) + 22)
        return ("…" if a else "") + orig[a:b] + ("…" if b < len(orig) else "")

    # 1) 〔…〕 校勘补字 → 取内文
    def m_sq(m):
        log[("〔〕取补文", m.group(1))] += 1
        return m.group(1)
    s = re.sub(r"〔([^〕]{0,20})〕", m_sq, s)

    # 2) {…} <…> 部件组合字 → 去括号留部件连写
    def m_part(m):
        inner = (m.group(1) if m.group(1) is not None else m.group(2)).strip()
        log[("部件组合去括号", m.group())] += 1
        return inner if inner else BOX
    s = re.sub(r"\{([^{}]{0,16})\}|<([^<>]{0,16})>", m_part, s)

    # 3) [..] 编码占位或乱码（[1111]/[A102]/[A212] 等）→ □
    def m_brk(m):
        log[("方括号占位→□", m.group())] += 1
        return BOX
    s = re.sub(r"\[[^\]]{0,20}\]", m_brk, s)

    # 4) 高频 PUA 考订映射
    hit = [c for c in s if c in PUA_MAP]
    if hit:
        for c in set(hit):
            log[("PUA考订→" + PUA_MAP[c], "U+%04X" % ord(c))] += hit.count(c)
        s = "".join(PUA_MAP.get(c, c) for c in s)

    # 5) 其余 PUA → □
    rest = [c for c in s if is_pua(c)]
    if rest:
        log[("其余PUA→□", "%d种/%d处" % (len(set(rest)), len(rest)))] += 1
        if pua_stat is not None:
            for c in rest:
                if c not in pua_stat:
                    i = orig.find(c)
                    a, b = max(0, i - 14), min(len(orig), i + 15)
                    pua_stat[c] = [0, ("…" if a else "") + orig[a:b] + ("…" if b < len(orig) else "")]
                pua_stat[c][0] += 1
        s = "".join(BOX if is_pua(c) else c for c in s)

    # 6) OCR 乱码（假名/希腊/西里尔/制表符/字母/数字/异形括号等）→ □
    bad = [c for c in s if not is_han(c) and c not in KEEP_SYMBOLS and not c.isspace()]
    if bad:
        log[("OCR乱码→□", "%d种/%d处" % (len(set(bad)), len(bad)))] += 1
        s = "".join(BOX if (not is_han(c) and c not in KEEP_SYMBOLS and not c.isspace()) else c
                    for c in s)

    # 7) 重文号 々 → 重复前字
    while "々" in s:
        s2 = re.sub(r"(.)々", lambda m: m.group(1) * 2, s)
        if s2 == s:
            s = s.replace("々", BOX)
            break
        s = s2

    return s


CC = opencc.OpenCC("s2t")


def to_fan(s):
    """转繁体；说义「云」保持「云」，地名/名物「云」转「雲」。"""
    s = s.replace("云", HOLD)
    s = CC.convert(s)
    out = []
    for i, c in enumerate(s):
        if c == HOLD:
            nxt = s[i + 1] if i + 1 < len(s) else ""
            prv = s[i - 1] if i else ""
            if nxt in YUN_CLOUD_AFTER or prv in YUN_CLOUD_BEFORE:
                out.append("雲")
            else:
                out.append("云")
        else:
            out.append(c)
    return "".join(out)


def to_judu(s):
    """现代标点 → 传统圆圈句读；保留《》【】○◇以存引书与分条层次。"""
    for ch in "“”‘’（）()…—":
        s = s.replace(ch, "")
    s = s.replace("：", "。").replace("！", "。").replace("？", "。")
    s = s.replace("；", "、").replace("，", "、")
    s = s.replace(":", "。").replace("!", "。").replace("?", "。")
    s = s.replace(",", "、").replace(".", "。")
    return s


def han_count(s):
    return sum(1 for c in s if "\u4e00" <= c <= "\u9fff")


# ────────────────────── 底本解析 ──────────────────────
FRONT_TITLES = {
    "叙 宁都魏禧": "卷首　魏禧敘",
    "叙 南昌彭士望": "卷首　彭士望敘",
    "总叙一": "卷首　總敘一",
    "总叙二": "卷首　總敘二",
    "总叙三": "卷首　總敘三",
    "凡例二十六则": "卷首　凡例二十六則",
    "历代州域形势纪要序": "卷首　歷代州域形勢紀要序",
}
FRONT_SHORT = {
    "叙 宁都魏禧": "魏禧敘",
    "叙 南昌彭士望": "彭士望敘",
    "总叙一": "總敘一",
    "总叙二": "總敘二",
    "总叙三": "總敘三",
    "凡例二十六则": "凡例",
    "历代州域形势纪要序": "形勢序",
}


def shukou_short(no, title):
    """书口短题：3 字左右，配合 6 字书名不溢出书口框。"""
    if title.startswith("分野"):
        return "分野"
    if title.startswith("历代州域形势"):
        return "形勢" + int2cn(no)
    if title.startswith("川渎"):
        return "川瀆" + int2cn(no - 123)
    m = re.match(r"^(北直|南直|山东|山西|河南|陕西|四川|湖广|江西|浙江|福建|广东|广西|云南|贵州)"
                 r"([一二三四五六七八九十]+)", title)
    if m:
        return to_fan(m.group(1) + m.group(2))
    return to_fan(title)[:4]


def toc_short(no, title):
    """目录短题：≤7 汉字，保证「卷次+短题+1em+页码」单列不折。"""
    if 1 <= no <= 9:
        return "歷代州域形勢" + int2cn(no)
    return shukou_short(no, title)


def parse():
    lines = open(SRC, encoding="utf-8").read().splitlines()
    log = collections.Counter()
    pua_stat = {}

    # 卷首（跳过书名、撰者、目次块和重复的「叙 」空题）
    front = []
    cur = None
    in_toc = False
    for i, raw in enumerate(lines[:613], 1):
        t = raw.strip().replace("\ufeff", "")
        if not t or t == "\u3000":
            continue
        if t in ("读史方舆纪要", "顾祖禹 撰", "叙 "):
            continue
        if t == "目次":
            in_toc = True
            continue
        if in_toc:
            if t == "历代州域形势纪要序":
                in_toc = False
            else:
                continue
        if t in FRONT_TITLES:
            cur = {"title": FRONT_TITLES[t], "short": FRONT_SHORT[t],
                   "full": to_fan(FRONT_TITLES[t]), "toc": to_fan(FRONT_TITLES[t]),
                   "paras": []}
            front.append(cur)
            continue
        if cur is not None:
            c = clean_text(t, log, cur["title"], pua_stat)
            c = to_judu(to_fan(c))
            if c:
                cur["paras"].append(c)

    # 130 卷：每卷有两次「读史方舆纪要」、两次「卷N」，随后「◎卷题」与正文
    vol_re = re.compile(r"^卷[一二三四五六七八九十百零〇]+$")
    marks = [(i, lines[i].strip().replace("\ufeff", ""))
             for i in range(613, len(lines)) if vol_re.match(lines[i].strip().replace("\ufeff", ""))]
    vols = []
    for k in range(0, len(marks), 2):
        ln, vname = marks[k]
        nxt = marks[k + 2][0] if k + 2 < len(marks) else len(lines)
        # 卷题行：紧跟第二个「卷N」之后，以 ◎ 开头
        title = ""
        start = ln + 1
        for j in range(ln + 1, min(nxt, ln + 12)):
            t = lines[j].strip().replace("\ufeff", "")
            if t.startswith("◎"):
                title = t.lstrip("◎").strip()
                start = j + 1
                break
        if not title:
            title = vname
        vno = k // 2 + 1
        short = shukou_short(vno, title)
        full = to_fan(vname + "　" + title)
        paras = []
        for j in range(start, nxt):
            t = lines[j].strip().replace("\ufeff", "")
            if not t or t in ("读史方舆纪要",) or vol_re.match(t):
                continue
            c = clean_text(t, log, full, pua_stat)
            c = to_judu(to_fan(c))
            if c:
                paras.append(c)
        vols.append({"no": vno, "name": vname, "short": short,
                     "full": full, "toc": to_fan(vname) + "　" + toc_short(vno, title),
                     "paras": paras})
    return front, vols, log, pua_stat


def body_lines(part):
    out = []
    npara = 0
    nchar = 0
    for v in part:
        out.append("\\juan{%s}{%s}{%s}" % (v["short"], v["full"], v["toc"]))
        nz = [x for x in v["paras"] if x]
        for k, para in enumerate(nz):
            out.append("\\hspace*{2em}%s%s" % (para, "\\\\" if k < len(nz) - 1 else "\\par"))
            npara += 1
            nchar += han_count(para)
    return out, npara, nchar


def compile_tex(tex_path, jobname):
    cwd = str(tex_path.parent)
    log = ""
    for _ in range(2):
        r = subprocess.run([XIELATEX, "-interaction=nonstopmode", "-jobname", jobname,
                            "-output-directory", cwd, str(tex_path)],
                           capture_output=True, cwd=cwd)
        log = r.stdout.decode("utf-8", "ignore") + r.stderr.decode("utf-8", "ignore")
    pdf = pathlib.Path(cwd) / (jobname + ".pdf")
    if pdf.exists():
        try:
            import pymupdf
            with pymupdf.open(str(pdf)) as d:
                pages = len(d)
        except Exception:
            pages = -1
    else:
        pages = -1
    return pages, log


def fix_toc_pages(pdf_path, toc_path, skip_pages):
    r"""用正文 PDF 回查每个条目的首见页，修正 \zhnum{page} 偏移。"""
    import pymupdf
    d = pymupdf.open(str(pdf_path))
    pages = ["".join(p.get_text().split()) for p in d]
    n = len(d)
    d.close()
    lines = toc_path.read_text(encoding="utf-8").splitlines()
    fixed = 0
    for i, line in enumerate(lines):
        m = re.search(r"selectfont (.+?)\s*\\hspace\s*\{1em\}(\S+)", line)
        if not m:
            continue
        title = "".join(m.group(1).split())
        old = cn2int(m.group(2))
        hit = None
        for p in range(skip_pages, n):
            if title in pages[p]:
                hit = p + 1
                break
        if hit and hit != old:
            lines[i] = line[:m.start(2)] + int2cn(hit) + line[m.end(2):]
            fixed += 1
    toc_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return fixed


def write_logs(log, pua_stat):
    # 1) 按码位逐条列出未映射 PUA（便于日后据善本回填）
    lines = ["《讀史方輿紀要》未映射 PUA 缺字清单（按出现频次降序）",
             "底本：C:/git/core-books/地理/读史方舆纪要-清-顾祖禹.txt",
             "共 %d 种 PUA、%d 处 → □；首见上下文供校勘定位。" %
             (len(pua_stat), sum(v[0] for v in pua_stat.values())),
             "=" * 72, ""]
    for i, (c, (n, ctx)) in enumerate(sorted(pua_stat.items(), key=lambda x: -x[1][0]), 1):
        lines.append("%3d. U+%04X × %-4d  首见：%s" % (i, ord(c), n, ctx))
    (BASE / "缺字清单.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 2) 各类清洗汇总
    lines = ["《讀史方輿紀要》底本清洗汇总",
             "口径：高频可确证 PUA 考订还原，其余 PUA 与 OCR 乱码 → □；部件组合字去括号留部件。",
             "=" * 72, ""]
    by_kind = collections.defaultdict(list)
    for (kind, tok), n in log.most_common():
        by_kind[kind].append((tok, n))
    for kind, items in by_kind.items():
        lines.append("【%s】共 %d 类 / %d 处" % (kind, len(items), sum(x[1] for x in items)))
        for tok, n in items[:40]:
            lines.append("   %-20s × %d" % (tok, n))
        if len(items) > 40:
            lines.append("   … 其余 %d 类" % (len(items) - 40))
        lines.append("")
    (BASE / "清洗汇总.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # 3) 高频 PUA 考订映射表
    mp = ["《讀史方輿紀要》高頻 PUA 考訂映射表（繁體終形，共 %d 碼位）" % len(PUA_MAP),
          "全部基于底本语境确证，不臆造；未列入映射的 PUA 一律 → □。",
          "=" * 72, ""]
    for k, v in sorted(PUA_MAP.items(), key=lambda x: -ord(x[0])):
        mp.append("  U+%04X → %s" % (ord(k), v))
    (BASE / "考订映射表.txt").write_text("\n".join(mp) + "\n", encoding="utf-8")


def main():
    args = sys.argv[1:]
    volume = None
    sample = None
    if len(args) >= 2 and args[0] == "--volume":
        volume = int(args[1])
    elif len(args) >= 2 and args[0] == "--sample":
        sample = int(args[1])
    front, vols, log, pua_stat = parse()
    write_logs(log, pua_stat)
    print("卷首 %d 篇 | 正文 %d 卷 | 清洗类别 %d" % (len(front), len(vols), len(log)))

    shutil.copyfile(SEAL, OUT / "yshs.png")

    if sample:
        small = [dict(vols[0])]
        small[0]["paras"] = small[0]["paras"][:sample]
        body, npara, nchar = body_lines(small)
        tex = head("讀史方輿紀要　樣張") + "\n" + "\n".join(body) + "\n\\end{document}\n"
        out = OUT / "样张.tex"
        out.write_text(tex, encoding="utf-8")
        pages, lg = compile_tex(out, "fsyj_sample")
        print("样张 → %d 段 %d 汉字，%d 页 (Overfull %d / Missing %d / Error %d)"
              % (npara, nchar, pages, lg.count("Overfull"), lg.count("Missing character"),
                 len(re.findall(r"^!", lg, re.M))))
        return

    if volume is None:
        print("用法：--volume 1..26（逐册编译）或 --sample N（试排 N 段）")
        return

    # 冊一 = 卷首 + 卷一~卷五；冊 k>1 = 卷 (5k-4)~(5k)
    part = list(front) if volume == 1 else []
    lo = (volume - 1) * VOL_PER_BOOK
    hi = min(lo + VOL_PER_BOOK, len(vols))
    part += vols[lo:hi]
    display = "讀史方輿紀要　冊" + int2cn(volume)
    body, npara, nchar = body_lines(part)
    tex = head(display) + "\n" + "\n".join(body) + "\n\\end{document}\n"
    tex_path = OUT / ("讀史方輿紀要_冊%s.tex" % int2cn(volume))
    tex_path.write_text(tex, encoding="utf-8")
    job = "fsyj%d" % volume
    pages, lg = compile_tex(tex_path, job)
    over = lg.count("Overfull")
    missing = lg.count("Missing character")
    err = len(re.findall(r"^!", lg, re.M))
    print("冊%s: %d 条目 %d 段 %d 汉字 → %d 页 (Overfull %d / Missing %d / Error %d)"
          % (int2cn(volume), len(part), npara, nchar, pages, over, missing, err))

    # 目录页码回查：跳过封面 + 目录页（由 PDF 前置文本含「目錄」的页数判断）
    import pymupdf
    d = pymupdf.open(str(OUT / (job + ".pdf")))
    skip = 0
    for p in d:
        t = "".join(p.get_text().split())
        if "目錄" in t or "目录" in t:
            skip = p.number + 1
            break
    d.close()
    toc_path = OUT / (job + ".toc")
    if toc_path.exists():
        fixed = fix_toc_pages(OUT / (job + ".pdf"), toc_path, skip_pages=skip)
        toc_text = toc_path.read_text(encoding="utf-8")
        print("目录回查：跳过 %d 页，修正 %d 处" % (skip, fixed))
        (OUT / "mulu.toc").write_text(toc_text, encoding="utf-8")
        mulu = (head("讀史方輿紀要　總目")
                .replace("\n\\tableofcontents\n", "\n" + TOC_PREAMBLE_EXTRA + "\n\\tableofcontents\n")
                + "\n\\end{document}\n")
        mp = OUT / "讀史方輿紀要_總目.tex"
        mp.write_text(mulu, encoding="utf-8")
        p2, lg2 = compile_tex(mp, "fsyj_mulu")
        print("總目: %d 条 → %d 页 (Overfull %d / Error %d)"
              % (len(toc_text.splitlines()),
                 p2, lg2.count("Overfull"), len(re.findall(r"^!", lg2, re.M))))


if __name__ == "__main__":
    main()
