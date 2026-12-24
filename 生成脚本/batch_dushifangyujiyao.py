# -*- coding: utf-8 -*-
r"""《讀史方輿紀要》余下 25 册批量编译（按冊一试点版式，不动冊一）。

用法：
  python batch_dushifangyujiyao.py            # 断点续跑，4 进程并行
  python batch_dushifangyujiyao.py --force    # 强制重编全部 2..26
  python batch_dushifangyujiyao.py --jobs 6   # 指定并发数

流程：
  1) 主进程 parse() 一次，取得 130 卷清洗后的段落；
  2) worker 并行逐册生成 .tex → xelatex 两遍 → 目录页码回查 → 复制 PDF 到 成品/；
     每册目录分片存 生成脚本/toc_parts/册N.toc；
  3) 全部 26 册完成后按序合并目录分片 → 编译完整 總目（137 条）→ 复制 PDF。
"""
import argparse
import concurrent.futures
import pathlib
import re
import shutil
import sys
import time

import build_dushifangyujiyao as B

BASE = pathlib.Path(__file__).resolve().parent
ROOT = BASE.parent
OUT = ROOT / "源码"
DIST = ROOT / "成品"
PARTS = BASE / "toc_parts"
LOG = BASE / "批量编译日志.txt"
PARTS.mkdir(exist_ok=True)
DIST.mkdir(exist_ok=True)


def log(msg):
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), msg)
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def build_one(volume, part):
    t0 = time.time()
    display = "讀史方輿紀要　冊" + B.int2cn(volume)
    body, npara, nchar = B.body_lines(part)
    tex = B.head(display) + "\n" + "\n".join(body) + "\n\\end{document}\n"
    tex_path = OUT / ("讀史方輿紀要_冊%s.tex" % B.int2cn(volume))
    tex_path.write_text(tex, encoding="utf-8")
    job = "fsyj%d" % volume
    pages, lg = B.compile_tex(tex_path, job)
    over = lg.count("Overfull")
    missing = lg.count("Missing character")
    err = len(re.findall(r"^!", lg, re.M))

    # 目录页码回查：跳过封面 + 目录页
    import pymupdf
    pdf_path = OUT / (job + ".pdf")
    skip = 0
    with pymupdf.open(str(pdf_path)) as d:
        for p in d:
            t = "".join(p.get_text().split())
            if "目錄" in t or "目录" in t:
                skip = p.number + 1
                break
    toc_path = OUT / (job + ".toc")
    fixed = 0
    if toc_path.exists():
        fixed = B.fix_toc_pages(pdf_path, toc_path, skip_pages=skip)
        (PARTS / ("册%d.toc" % volume)).write_text(
            toc_path.read_text(encoding="utf-8"), encoding="utf-8")

    shutil.copyfile(pdf_path, DIST / ("讀史方輿紀要_冊%s.pdf" % B.int2cn(volume)))
    return {
        "volume": volume, "pages": pages, "over": over, "missing": missing,
        "err": err, "skip": skip, "fixed": fixed, "npara": npara,
        "nchar": nchar, "secs": round(time.time() - t0, 1),
    }


def build_mulu():
    t0 = time.time()
    chunks = []
    for v in range(1, B.TOTAL_BOOKS + 1):
        p = PARTS / ("册%d.toc" % v)
        if not p.exists():
            raise RuntimeError("缺少目录分片：" + str(p))
        chunks.append(p.read_text(encoding="utf-8").rstrip("\n"))
    toc_text = "\n".join(chunks) + "\n"
    (OUT / "mulu.toc").write_text(toc_text, encoding="utf-8")
    mulu = (B.head("讀史方輿紀要　總目")
            .replace("\n\\tableofcontents\n", "\n" + B.TOC_PREAMBLE_EXTRA + "\n\\tableofcontents\n")
            + "\n\\end{document}\n")
    mp = OUT / "讀史方輿紀要_總目.tex"
    mp.write_text(mulu, encoding="utf-8")
    p2, lg2 = B.compile_tex(mp, "fsyj_mulu")
    shutil.copyfile(OUT / "fsyj_mulu.pdf", DIST / "讀史方輿紀要_總目.pdf")
    return {
        "entries": len(toc_text.splitlines()), "pages": p2,
        "over": lg2.count("Overfull"), "err": len(re.findall(r"^!", lg2, re.M)),
        "secs": round(time.time() - t0, 1),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--only", type=str, default="", help="逗号分隔册号，如 2,3,4")
    args = ap.parse_args()

    # 冊一已试点完成，固化其目录分片
    p1 = PARTS / "册1.toc"
    if not p1.exists():
        p1.write_text((OUT / "fsyj1.toc").read_text(encoding="utf-8"), encoding="utf-8")

    front, vols, log_c, pua_stat = B.parse()
    B.write_logs(log_c, pua_stat)
    log("底本解析：卷首 %d 篇 + 正文 %d 卷" % (len(front), len(vols)))

    if args.only:
        targets = [int(x) for x in args.only.split(",") if x.strip()]
    else:
        targets = list(range(2, B.TOTAL_BOOKS + 1))

    todo = []
    for v in targets:
        part = list(front) if v == 1 else []
        lo = (v - 1) * B.VOL_PER_BOOK
        part += vols[lo:min(lo + B.VOL_PER_BOOK, len(vols))]
        pdf = DIST / ("讀史方輿紀要_冊%s.pdf" % B.int2cn(v))
        toc = PARTS / ("册%d.toc" % v)
        if not args.force and pdf.exists() and toc.exists():
            log("冊%s 已存在，跳过" % B.int2cn(v))
            continue
        todo.append((v, part))

    log("待编译 %d 册，并发 %d" % (len(todo), args.jobs))
    results = []
    with concurrent.futures.ProcessPoolExecutor(max_workers=args.jobs) as pool:
        futs = {pool.submit(build_one, v, part): v for v, part in todo}
        for fut in concurrent.futures.as_completed(futs):
            v = futs[fut]
            try:
                r = fut.result()
                results.append(r)
                log("完成 冊%s: %d 页 / %d 段 / %d 汉字 / Overfull %d / Missing %d / Error %d / 目录回查修正 %d / %.1fs"
                    % (B.int2cn(r["volume"]), r["pages"], r["npara"], r["nchar"],
                       r["over"], r["missing"], r["err"], r["fixed"], r["secs"]))
            except Exception as e:
                log("失败 冊%s: %r" % (B.int2cn(v), e))

    if len(results) != len(todo):
        log("有 %d 册失败，暂不合并总目" % (len(todo) - len(results)))
        return

    if all((PARTS / ("册%d.toc" % v)).exists() for v in range(1, B.TOTAL_BOOKS + 1)):
        r = build_mulu()
        log("完成 總目: %d 条 / %d 页 / Overfull %d / Error %d / %.1fs"
            % (r["entries"], r["pages"], r["over"], r["err"], r["secs"]))
        total_pages = sum(r["pages"] for r in results) + 334  # 334 = 冊一
        log("全数完成：26 册 + 總目，正文合计约 %d 页" % total_pages)
    else:
        log("目录分片未齐，暂不合并总目")


if __name__ == "__main__":
    main()
