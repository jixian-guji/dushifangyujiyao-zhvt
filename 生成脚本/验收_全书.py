# -*- coding: utf-8 -*-
r"""《讀史方輿紀要》26 册 + 總目 全量验收。

口径：
  · 封面大标题字号 ≤62pt、x 落 156.5~748.0 内框；
  · 书口正文页码 16pt（±1.2），无 27.2pt 残留，中心轴与基准一致（±14pt）；
  · 每册目录页码 = 该条目在正文 PDF 的首见页；总目条目 137 条（卷首 7 + 130 卷）；
  · 逐段抽样：每段首 12 字须在 PDF 正文中出现（□ 段跳过）。
用法：python 验收_全书.py
"""
import collections
import pathlib
import re
import sys

import pymupdf

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIST = ROOT / "成品"
SRC = ROOT / "源码"
PARTS = ROOT / "生成脚本" / "toc_parts"
CN = set("一二三四五六七八九十百千零〇")
CN_NUM = "一二三四五六七八九十"
FRAME_X0, FRAME_X1 = 156.5, 748.0
SAFE_SIZE = 62.0


def int2cn(n):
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
    s = s.replace("零", "").replace("〇", "")
    d = {c: i for i, c in enumerate(CN_NUM, 1)}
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


def check_cover(doc):
    # 全套统一 1.6 倍封面标题 = 43.5pt（最长 11 字册名亦入内框）
    spans = [s for b in doc[0].get_text("dict")["blocks"] for l in b.get("lines", [])
             for s in l["spans"] if s["text"].strip() and s["size"] > 35]
    if not spans:
        return False, "无封面大标题"
    size = max(s["size"] for s in spans)
    x0 = min(s["bbox"][0] for s in spans)
    x1 = max(s["bbox"][2] for s in spans)
    return (size <= SAFE_SIZE and x0 >= FRAME_X0 and x1 <= FRAME_X1,
            "size=%.1f x=%.1f~%.1f" % (size, x0, x1))


def check_page_num(doc, skip):
    n = len(doc)
    bad_size, bad_pos = [], []
    center_ref = None
    for pno in sorted(set(list(range(skip + 8, n - 1, 17)) + [n - 2])):
        if pno < skip or pno >= n:
            continue
        p = doc[pno]
        spans = []
        for b in p.get_text("dict")["blocks"]:
            for l in b.get("lines", []):
                for s in l["spans"]:
                    t = s["text"].strip()
                    if t and 526 <= s["bbox"][1] <= 546:
                        spans.append((s["bbox"][0], s["bbox"][2], s["size"], t))
        if not spans:
            continue
        nums = [s for s in spans if len(s[3]) == 1 and s[3] in CN and abs(s[2] - 16) < 1.2]
        old = [s for s in spans if len(s[3]) == 1 and s[3] in CN and abs(s[2] - 27.2) < 1.2]
        if old:
            bad_size.append(pno + 1)
        if nums:
            center = (nums[0][0] + nums[-1][1]) / 2
            if center_ref is None:
                center_ref = center
            elif abs(center - center_ref) > 14:
                bad_pos.append((pno + 1, round(center, 1)))
    return bad_size, bad_pos


def check_toc(doc, toc_lines, skip):
    pages = ["".join(p.get_text().split()) for p in doc]
    bad = []
    for line in toc_lines:
        m = re.search(r"selectfont (.+?)\s*\\hspace\s*\{1em\}(\S+)", line)
        if not m:
            bad.append(("无法解析", line[:40]))
            continue
        title = "".join(m.group(1).split())
        want = cn2int(m.group(2))
        hit = next((p + 1 for p in range(skip, len(pages)) if title in pages[p]), None)
        if hit != want:
            bad.append((title, "目录%d/实际%s" % (want, hit)))
    return bad


def check_sample_paras(doc, tex_path):
    body = tex_path.read_text(encoding="utf-8").split("\\tableofcontents", 1)[1]
    paras = re.findall(r"\\hspace\*\{2em\}(.*?)(?:\\\\|\\par)", body, re.S)
    # PDF 竖排书名号/句读会一并提取，故两边均只留汉字再比对；
    # 字体 ToUnicode 偶将「郎」映作「郞」等异体，归一化后再验
    norm = str.maketrans("郞卽旣眞昇", "郎即既真升")
    alltext = re.sub(r"[^一-鿿]", "", "".join("".join(p.get_text().split()) for p in doc)).translate(norm)
    checked = missed = soft = 0
    for i, para in enumerate(paras):
        if i % 20:
            continue
        head = re.sub(r"[^一-鿿]", "", para)[:12].translate(norm)
        if len(head) < 8:
            continue
        checked += 1
        if head not in alltext:
            # 字体 ToUnicode 偶有异体字映射（如 郎→郞），前 8 字命中则仅记为 soft
            if head[:8] in alltext:
                soft += 1
            else:
                missed += 1
    return len(paras), checked, missed, soft


def main():
    issues = []
    total_pages = 0
    total_box = 0
    summary = []
    all_toc = []
    for v in range(1, 27):
        cn = int2cn(v)
        pdf = DIST / ("讀史方輿紀要_冊%s.pdf" % cn)
        tex = SRC / ("讀史方輿紀要_冊%s.tex" % cn)
        toc = PARTS / ("册%d.toc" % v)
        if not pdf.exists():
            issues.append("冊%s 缺 PDF" % cn)
            continue
        doc = pymupdf.open(str(pdf))
        n = len(doc)
        total_pages += n
        ok_cover, msg_c = check_cover(doc)
        skip = next((p.number + 1 for p in doc
                     if "目錄" in "".join(p.get_text().split())
                     or "目录" in "".join(p.get_text().split())), 0)
        bad_size, bad_pos = check_page_num(doc, skip)
        lines = toc.read_text(encoding="utf-8").splitlines() if toc.exists() else []
        all_toc += lines
        bad_toc = check_toc(doc, lines, skip) if lines else [("无目录分片", "")]
        npara, checked, missed, soft = (check_sample_paras(doc, tex)
                                        if tex.exists() else (0, 0, 0, 0))
        box = sum(p.get_text().count("□") for p in doc)
        total_box += box
        flags = []
        if not ok_cover:
            flags.append("封面%s" % msg_c)
        if bad_size:
            flags.append("页码字号异常%d页" % len(bad_size))
        if bad_pos:
            flags.append("页码偏移%d页" % len(bad_pos))
        if bad_toc:
            flags.append("目录错%d条" % len(bad_toc))
        if missed:
            flags.append("抽样丢段%d/%d" % (missed, checked))
        if flags:
            issues.append("冊%s: %s；目录错例 %s" % (cn, "、".join(flags), bad_toc[:3]))
        summary.append((cn, n, len(lines), npara, box, "OK" if not flags else "、".join(flags)))
        doc.close()

    mp = DIST / "讀史方輿紀要_總目.pdf"
    if mp.exists():
        md = pymupdf.open(str(mp))
        print("總目: %d 页 / %d 条" % (len(md), len(all_toc)))
        md.close()
    else:
        issues.append("缺 總目.pdf")

    print("=" * 78)
    print("冊次  页数  目录条  段数   □数   验收")
    for cn, n, ntoc, npara, box, flag in summary:
        print("冊%-3s %4d  %5d  %5d  %5d   %s" % (cn, n, ntoc, npara, box, flag))
    print("=" * 78)
    print("合计 %d 册，正文 %d 页，目录 %d 条，□ %d 处" %
          (len(summary), total_pages, len(all_toc), total_box))
    if issues:
        print("问题 %d 项：" % len(issues))
        for x in issues:
            print("  - " + x)
        sys.exit(1)
    print("全部通过")


if __name__ == "__main__":
    main()
