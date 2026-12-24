# -*- coding: utf-8 -*-
r"""统一全套封面标题倍数为 1.6（11 字长册名也入内框），仅重制 27 个封面页并替换 PDF 首页。

正文 7515 页不动；同步改写 源码/*.tex 中 \title 第三参数，保证源码与成品一致。
"""
import concurrent.futures
import pathlib
import shutil
import subprocess
import time

import build_dushifangyujiyao as B
import pymupdf

BASE = pathlib.Path(__file__).resolve().parent
ROOT = BASE.parent
OUT = ROOT / "源码"
DIST = ROOT / "成品"
COV = OUT / "covers"
COV.mkdir(exist_ok=True)
shutil.copyfile(ROOT / "模板" / "yshs.png", COV / "yshs.png")


def one(item):
    name, display, pdf_name = item
    t0 = time.time()
    tex = B.head(display).split("\\maketitle")[0] + "\\maketitle\n\\end{document}\n"
    tp = COV / (name + ".tex")
    tp.write_text(tex, encoding="utf-8")
    job = "cov_" + name
    for _ in range(1):
        r = subprocess.run([B.XIELATEX, "-interaction=nonstopmode", "-jobname", job,
                            "-output-directory", str(COV), str(tp)],
                           capture_output=True, cwd=str(COV))
    cp = COV / (job + ".pdf")
    if not cp.exists():
        return (name, "FAIL 封面未生成: " + r.stdout.decode("utf-8", "ignore")[-400:])

    # 替换成品 PDF 首页，保留元数据
    full = DIST / pdf_name
    doc = pymupdf.open(str(full))
    meta = doc.metadata
    toc = doc.get_toc()
    cover = pymupdf.open(str(cp))
    doc.delete_page(0)
    doc.insert_pdf(cover, start_at=0)
    doc.set_metadata(meta)
    if toc:
        doc.set_toc(toc)
    tmp = full.with_suffix(".pdf.tmp")
    doc.save(str(tmp), garbage=4, deflate=True)
    doc.close()
    cover.close()
    shutil.move(str(tmp), str(full))

    # 同步源码标题倍数
    src = OUT / (pdf_name[:-4] + ".tex")
    if src.exists():
        s = src.read_text(encoding="utf-8")
        s2 = s.replace("][2.0]", "][1.6]", 1)
        if s2 != s:
            src.write_text(s2, encoding="utf-8")
    return (name, "OK %.1fs" % (time.time() - t0))


def main():
    items = []
    for v in range(1, 27):
        cn = B.int2cn(v)
        items.append(("v%02d" % v, "讀史方輿紀要　冊" + cn, "讀史方輿紀要_冊%s.pdf" % cn))
    items.append(("mulu", "讀史方輿紀要　總目", "讀史方輿紀要_總目.pdf"))
    with concurrent.futures.ProcessPoolExecutor(max_workers=8) as pool:
        for name, status in pool.map(one, items):
            print(name, status, flush=True)


if __name__ == "__main__":
    main()
