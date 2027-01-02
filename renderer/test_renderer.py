# -*- coding: utf-8 -*-
"""
渲染器回归与攻击面测试 v1.0（零第三方依赖，Python 3.8+ 标准库）
用法:
  python test_renderer.py                    # 攻击面＋结构自检（无需基线样张）
  python test_renderer.py <基线1.html> [基线2.html …]   # 另跑等价比对回归
数据发现顺序：../examples/、./examples/、脚本上级目录、当前目录（找含 "mechanisms" 的 JSON）
基线缺省时自动尝试 ../samples/*.html。
退出码：0 全过；1 有失败项。
"""
import json, re, subprocess, sys, copy, tempfile, pathlib, os

ROOT = pathlib.Path(__file__).resolve().parent
RENDER = ROOT / "render.py"
SKEL = ROOT / "skeleton.html"

def utf8_child_env():
    """子进程输出固定 UTF-8，避免外部 GBK 输出环境影响父进程按 UTF-8 解码。"""
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    return env

def run_render(data, return_raw=False):
    with tempfile.TemporaryDirectory() as td:
        jp = pathlib.Path(td) / "in.json"
        hp = pathlib.Path(td) / "out.html"
        jp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([sys.executable, str(RENDER), str(jp), str(SKEL), str(hp)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=utf8_child_env())
        raw = hp.read_bytes() if hp.exists() else b""
        html = raw.decode("utf-8") if raw else ""
        return (r, html, raw) if return_raw else (r, html)

def looks_like_report(p):
    if "schema" in p.name.lower():
        return False
    try:
        head = p.read_text(encoding="utf-8", errors="ignore")[:200000]
    except OSError:
        return False
    return '"meta"' in head and '"mechanisms"' in head

def find_examples():
    cands = [ROOT.parent / "examples", ROOT / "examples", ROOT.parent, pathlib.Path.cwd()]
    for c in cands:
        if not c.is_dir():
            continue
        files = [f for f in sorted(c.glob("*.json")) if looks_like_report(f)]
        if files:
            # 返回全部实例（不截断前 2 个）：否则往 samples/ 增样张会导致
            # len(baselines) != len(files)，等价比对回归被静默跳过。
            return files
    return []

def find_baselines(argv):
    if argv:
        return [pathlib.Path(a) for a in argv]
    for c in [ROOT.parent / "samples", ROOT / "samples"]:
        if c.is_dir():
            files = sorted(c.glob("*.html"))
            if files:
                return files
    return []

RESULTS = []
def check(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    # 双臂验证工程复验缺陷 B：✓/✗ 在 GBK 输出环境不可编码，会让套件首项即崩。
    # 使用 ASCII 标记，保证 Windows 控制台、CI 与日志重定向环境均可完整运行。
    print(f"  {'PASS' if ok else 'FAIL'} {name}" + (f" — {detail}" if detail and not ok else ""))

def gbk_output_smoke():
    """缺陷 B 回归：在 GBK 输出环境调用 check()，不得因状态标记编码而崩溃。"""
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "gbk"
    code = (
        "import importlib.util, pathlib, sys;"
        "p = pathlib.Path(sys.argv[1]);"
        "spec = importlib.util.spec_from_file_location('renderer_suite', p);"
        "m = importlib.util.module_from_spec(spec);"
        "spec.loader.exec_module(m);"
        "m.check('GBK 输出子进程冒烟', True);"
        "raise SystemExit(0 if m.RESULTS[-1][1] else 1)"
    )
    r = subprocess.run([sys.executable, "-c", code, str(pathlib.Path(__file__).resolve())],
                       env=env, capture_output=True)
    detail = (r.stderr or b"")[-160:].decode("utf-8", "replace")
    check("B1 测试输出兼容 GBK（缺陷 B 回归）", r.returncode == 0, detail)

def load_example():
    files = find_examples()
    if not files:
        raise SystemExit("未找到数据实例 JSON（examples/ 或上级目录）")
    return files, json.loads(files[0].read_text(encoding="utf-8"))

def chrome_narrow(chrome, html, attr, width=375, height=812):
    """在 headless Chrome 中以真实 width px 视口排版 html，返回探针写到 <body data-attr> 的结果。
    headless=new 的窗口最小 500px（--window-size=375 实际得到 500 宽视口），故改用 srcdoc iframe 固定视口宽；
    同时回报 iframe 内 documentElement.clientWidth，调用方据此确认视口确为 width。"""
    import html as _h
    host = ('<html><body style="margin:0"><iframe id="f" style="width:%dpx;height:%dpx;border:0" srcdoc="%s"></iframe>'
            '<script>var f=document.getElementById("f");(function poll(){try{var d=f.contentDocument,'
            'v=d&&d.body&&d.body.getAttribute("data-%s");if(v){document.body.setAttribute("data-out",v+"|w="+d.documentElement.clientWidth);return;}}'
            'catch(e){document.body.setAttribute("data-out","ERR "+e);return;}setTimeout(poll,50);})();</script></body></html>'
            % (width, height, _h.escape(html, quote=True), attr))
    with tempfile.TemporaryDirectory() as td:
        hp = pathlib.Path(td) / "host.html"; hp.write_text(host, encoding="utf-8")
        rc = subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--hide-scrollbars",
                             "--window-size=800,900", "--virtual-time-budget=5000", "--dump-dom", hp.as_uri()],
                            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=90)
    mm = re.search(r'<body[^>]*data-out="([^"]*)"', rc.stdout or "")
    if not mm:
        return "未取到测量结果"
    v, _, w = _h.unescape(mm.group(1)).rpartition("|w=")
    return v if w == str(width) else f"视口宽 {w}≠{width}：{v}"

def main():
    import argparse
    ap = argparse.ArgumentParser(
        description="enterprise-research-skill 渲染器与工具链回归套件（Python 3.8+ 纯标准库）"
    )
    ap.add_argument("baselines", nargs="*", help="可选：用于等价比对的基线 HTML 文件路径（缺省自动发现 samples/*.html）")
    args = ap.parse_args()
    print("== 输出环境兼容 ==")
    gbk_output_smoke()

    print("\n== 攻击面与健壮性 ==")
    files, base_data = load_example()

    t = copy.deepcopy(base_data); t["overview"]["financial"]["blocks"][0]["type"] = "note"
    r, _ = run_render(t)
    check("H2 未知块类型(note) 干净拒绝", r.returncode != 0 and "未知块类型" in (r.stderr or ""), (r.stderr or "")[-120:])

    def find_chart(t):
        for b in t["overview"]["financial"]["blocks"]:
            if b.get("type") == "chart_bar":
                return b
        return None

    def add_chart(t, cats, series, caption="图9｜攻击面测试"):
        t["overview"]["financial"]["blocks"].append(
            {"type": "chart_bar", "caption": caption, "categories": cats, "series": series})

    t = copy.deepcopy(base_data)
    cb = find_chart(t)
    if cb is None:
        add_chart(t, ["2023", "2024"], [{"name": "净利", "values": [-1.5, -2.5]}])
    else:
        for s in cb["series"]:
            s["values"] = [-abs(v) for v in s["values"]]
    r, html = run_render(t)
    check("H1 负值图表正常渲染", r.returncode == 0 and 'height="-' not in html,
          "崩溃或仍有负高度" if r.returncode == 0 else (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data)
    t["overview"]["lead"] = "x<script>alert(1)</script>"
    r, html = run_render(t)
    check("H3 <script> 注入被转义", r.returncode == 0 and "<script>alert(1)</script>" not in html and "&lt;script&gt;" in html)

    t = copy.deepcopy(base_data)
    t["sources"]["items"][0]["url"] = "javascript:alert(1)"
    r, html = run_render(t)
    check("H3 javascript: URL 降级为文本", r.returncode == 0 and 'href="javascript:' not in html)

    t = copy.deepcopy(base_data); del t["meta"]["company_name"]
    r, _ = run_render(t)
    check("M1 缺 meta 干净拒绝", r.returncode != 0 and "meta.company_name" in (r.stderr or ""), (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data)
    cb = find_chart(t)
    if cb is None:
        add_chart(t, ["2024", "2025"], [{"name": "营收", "values": [1.0, 1.0]}])
        t["overview"]["financial"]["blocks"][-1]["series"][0]["values"] = [1.0]
    else:
        cb["series"][0]["values"] = cb["series"][0]["values"][:-1]
    r, _ = run_render(t)
    check("M2 序列长度不一致拒绝", r.returncode != 0 and "长度" in (r.stderr or ""), (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data)
    cb = find_chart(t)
    if cb is None:
        add_chart(t, [], [{"name": "营收", "values": [1.0]}])
    else:
        cb["categories"] = []
    r, _ = run_render(t)
    check("M2 categories 为空拒绝", r.returncode != 0 and "categories" in (r.stderr or ""), (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data)
    cb = find_chart(t)
    if cb is None:
        add_chart(t, ["2024", "2025"], [{"name": "营收", "values": ["abc", "abc"]}])
    else:
        cb["series"][0]["values"] = ["abc"] * len(cb["categories"])
    r, _ = run_render(t)
    check("M2 values 非数值拒绝", r.returncode != 0 and "数值" in (r.stderr or ""), (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data); t.get("sources", {}).pop("legend", None)
    r, _ = run_render(t)
    check("H4 缺 sources.legend 不崩", r.returncode == 0, (r.stderr or "")[-120:])

    def rich_probe(t, payload):
        # overview.lead 走 esc() 纯转义通道；白名单通道是 rich()——
        # 取 4.0 方向 points[].text_html（经 rich 处理）做探针
        t["directions"]["items"][0]["points"][0]["text_html"] = payload
        return t

    t = rich_probe(copy.deepcopy(base_data), "正常<b>加粗</b>直通")
    r, html = run_render(t)
    check("白名单 <b> 直通（正例）", r.returncode == 0 and "<b>加粗</b>" in html)

    t = rich_probe(copy.deepcopy(base_data), 'x<a href="javascript:alert(1)">链</a>')
    r, html = run_render(t)
    check("H3 _html 内危险 href 剥离", r.returncode == 0 and 'href="javascript:' not in html and "<a>链</a>" in html)

    t = copy.deepcopy(base_data); t["meta"]["company_short"] = "词元无限"
    r, html = run_render(t)
    m = re.search(r'logo-badge[^>]*style="font-size:(\d+)px', html)
    ok = r.returncode == 0 and m and int(m.group(1)) < 20
    check("Logo 徽章 4 字短名自适应缩字号", ok, f"font-size={m.group(1) if m else '无 style'}")

    # ---- 二次实测修复项（N1/N2/N8） ----
    t = copy.deepcopy(base_data)
    t["directions"]["items"][0]["basis_sources"] = ["E1"]
    t["directions"]["items"][0]["points"][0]["sources"] = ["E2"]
    t["signals"]["dynamic"][0]["date"] = "2025-07"
    r, html = run_render(t)
    ok = (r.returncode == 0 and html.count('class="src"') >= 2
          and "2025-07｜" in html)
    check("N1 directions 挂来源＋N8 dynamic date 渲染", ok, (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data)
    # 扩展项 label 须在任意基准实例中唯一（部分示例已含 注册资本/统一社会信用代码 扩展项）
    t["overview"]["basic_info"].append({"label": "参保人数", "value_html": "120 人", "sources": ["E1"]})
    r, html = run_render(t)
    check("N2 basic_info 追加尽调扩展项", r.returncode == 0 and "参保人数" in html, (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data)
    t["overview"]["basic_info"] = t["overview"]["basic_info"][1:]
    r, _ = run_render(t)
    check("N2 核心 8 项缺项仍拒绝", r.returncode != 0 and "basic_info" in (r.stderr or ""), (r.stderr or "")[-120:])

    # ---- 第三轮审计修复项（F13/F1/F2/F3/F8，2026-10-22，契约/测试/代码同源交付）----
    t = copy.deepcopy(base_data)
    for b in t["overview"]["financial"]["blocks"]:
        if b.get("type") == "table":
            b["caption"] = re.sub(r"^表(\d+)｜", r"图\1｜", b["caption"])
            break
    else:
        t["overview"]["financial"]["blocks"].append({"type": "table", "caption": "图9｜测试", "header": ["项目", "数值"], "rows": [["a", "b"]]})
    r, _ = run_render(t)
    check("F13 table 命名行 图N｜ 干净拒绝（契约对齐渲染器）", r.returncode != 0 and "命名行" in (r.stderr or ""), (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data)
    # 扩展项 label 须在任意基准实例中唯一（部分示例已含 注册资本/统一社会信用代码 扩展项）
    t["overview"]["basic_info"].append({"label": "股东／实控人", "value_html": "公开披露未显示实控人变更", "sources": ["E1"]})
    t["overview"]["basic_info"].append({"label": "变更记录", "value_html": "2026-03 注册资本变更一次", "sources": ["E1"]})
    r, html = run_render(t)
    check("F1 basic_info 核心 8 项后可追加多条尽调扩展项", r.returncode == 0 and "股东／实控人" in html, (r.stderr or "")[-120:])

    f3_cases = []
    t0 = copy.deepcopy(base_data); t0.pop("signals")
    f3_cases.append(("signals 缺失", t0))
    t0 = copy.deepcopy(base_data); t0["overview"].pop("basic_info")
    f3_cases.append(("basic_info 缺失", t0))
    t0 = copy.deepcopy(base_data); t0["sources"].pop("homology_note")
    f3_cases.append(("sources.homology_note 缺失", t0))
    t0 = copy.deepcopy(base_data); t0["signals"].pop("dynamic_title")
    f3_cases.append(("signals.dynamic_title 缺失", t0))
    t0 = copy.deepcopy(base_data)
    t0["overview"]["financial"]["blocks"].append({"type": "text", "blocks": [{"text_html": "段落", "sources": ["E1"]}]})
    f3_cases.append(("text 块缺 caption", t0))
    t0 = copy.deepcopy(base_data)
    t0["overview"]["financial"]["blocks"].append({"type": "timeline", "caption": "图9｜测试", "nodes": [{"value": "v", "date": "2026-01", "sources": ["E1"]}]})
    f3_cases.append(("timeline 节点缺 who", t0))
    t0 = copy.deepcopy(base_data)
    for b in t0["overview"]["financial"]["blocks"]:
        if b.get("type") == "chart_bar" and b.get("series"):
            b["series"][0].pop("name")
            break
    else:
        t0["overview"]["financial"]["blocks"].append({"type": "chart_bar", "caption": "图9｜测试", "categories": ["2024"], "series": [{"values": [1]}]})
    f3_cases.append(("chart 序列缺 name", t0))
    for name, t in f3_cases:
        r, _ = run_render(t)
        err = r.stderr or ""
        ok = r.returncode != 0 and "校验失败" in err and "Traceback" not in err
        check("F3 结构缺失干净拒绝：%s" % name, ok, err[-160:])

    t = copy.deepcopy(base_data)
    injected = False
    for b in t["overview"]["financial"]["blocks"]:
        if b.get("type") == "chart_bar" and b.get("series"):
            b["series"][0]["name"] = 'x" onmouseover="alert(1)'
            injected = True
            break
    if not injected:
        t["overview"]["financial"]["blocks"].append({"type": "chart_bar", "caption": "图9｜测试", "categories": ["2024"], "series": [{"name": 'x" onmouseover="alert(1)', "values": [1]}]})
    r, html = run_render(t)
    check("F2 属性位双引号转义（aria-label/data-t 注入防护）",
          r.returncode == 0 and 'onmouseover="alert(1)"' not in html and "&quot;" in html,
          (r.stderr or "")[-120:] if r.returncode != 0 else "属性突破未转义")

    t = rich_probe(copy.deepcopy(base_data), "x<a href='https://example.com/a'>链</a>")
    r, html = run_render(t)
    check("F8 _html 单引号 href 兼容", r.returncode == 0 and '<a href="https://example.com/a" target="_blank">链</a>' in html)

    # ---- 红队 M1（D-88 批准）：A4 属性/文本/JS 三语境注入 · A3 白名单变形 · A5 scheme 变体 ----
    INJ = 'x" onmouseover="PWNED(1)'
    a4_cases = []
    t0 = copy.deepcopy(base_data); t0["meta"]["company_name"] = INJ + "</title><script>PWNED(1)</script>"
    a4_cases.append(("meta.company_name（标题/正文/JS 三语境）", t0, ["<script>PWNED(1)</script>", ' onmouseover="PWNED(1)"']))
    t0 = copy.deepcopy(base_data); t0["meta"]["company_short"] = INJ
    a4_cases.append(("meta.company_short（徽章/JS 文件名词境）", t0, [' onmouseover="PWNED(1)"']))
    t0 = copy.deepcopy(base_data); t0["meta"]["search_hint"] = INJ
    a4_cases.append(("meta.search_hint（placeholder 属性语境）", t0, [' onmouseover="PWNED(1)"']))
    t0 = copy.deepcopy(base_data); t0["signals"]["key"][0]["nav"] = INJ
    a4_cases.append(("signals.key[0].nav（data-t 属性语境）", t0, [' onmouseover="PWNED(1)"']))
    t0 = copy.deepcopy(base_data); t0["mechanisms"]["items"][0]["nav"] = INJ
    a4_cases.append(("mechanisms.items[0].nav（data-t 属性语境）", t0, [' onmouseover="PWNED(1)"']))
    t0 = copy.deepcopy(base_data); t0["sources"]["items"][0]["entity"] = INJ
    a4_cases.append(("sources.items[0].entity（表格单元格）", t0, [' onmouseover="PWNED(1)"']))
    t0 = copy.deepcopy(base_data); t0["directions"]["items"][0]["title"] = INJ
    a4_cases.append(("directions.items[0].title", t0, [' onmouseover="PWNED(1)"']))
    a4_bad = []
    for name, t, raw_tokens in a4_cases:
        r, html = run_render(t)
        if r.returncode != 0 or any(tok in html for tok in raw_tokens):
            a4_bad.append(name)
    check("A4 注入八字段扫描（属性/文本/JS 三语境）", not a4_bad, "；".join(a4_bad)[:160])

    t = copy.deepcopy(base_data); t["meta"]["company_short"] = 'x";PWNED(1);//'
    r, html = run_render(t)
    check("A4 JS 字符串语境转义（下载文件名/MD 导出头）",
          r.returncode == 0 and 'x\\";PWNED(1);//' in html)

    t = copy.deepcopy(base_data); t["meta"]["anchor_date"] = '2026-01-01";PWNED(1);//'
    r, html = run_render(t)
    check("A4 anchor_date JS 串转义",
          r.returncode == 0 and '2026-01-01\\";PWNED(1);//' in html)

    a3_cases = [
        ("大写标签", "正常<B>加粗</B>直通", "<b>加粗</b>"),
        ("href 多空格", 'x<a  href="https://example.com">链</a>', '<a href="https://example.com" target="_blank">链</a>'),
        ("未知标签转义", "x<img src=x onerror=PWNED(1)>尾", "&lt;img"),
        ("危险 href 剥离", 'x<a href="javascript:PWNED(1)">链</a>', "<a>链</a>"),
        ("白名单嵌套", 'x<a href="https://example.com"><b>粗</b></a>', '<a href="https://example.com" target="_blank"><b>粗</b></a>'),
    ]
    for name, payload, expect in a3_cases:
        t = rich_probe(copy.deepcopy(base_data), payload)
        r, html = run_render(t)
        check("A3 白名单变形：%s" % name, r.returncode == 0 and expect in html)

    t = copy.deepcopy(base_data)
    t["sources"]["items"][0]["url"] = "HTTPS://EXAMPLE.COM/A"
    r, html = run_render(t)
    check("A5 scheme 大小写兼容（HTTPS 大写不降级）", r.returncode == 0 and 'href="HTTPS://EXAMPLE.COM/A"' in html)

    t = copy.deepcopy(base_data)
    t["sources"]["items"][0]["url"] = 'https://example.com/"onmouseover="PWNED(1)'
    r, html = run_render(t)
    check("A5 URL 内嵌引号不突破属性", r.returncode == 0 and 'onmouseover="PWNED(1)"' not in html)

    # ---- 红队 M2（计划 v0.1 已批准）：A1 输入变异 · A6 结构破坏 · A7 图表边界 ----
    t = copy.deepcopy(base_data)
    cb = find_chart(t)
    if cb is None:
        add_chart(t, ["2024"], [{"name": "n", "values": [1]}])
        cb = t["overview"]["financial"]["blocks"][-1]
    cb["series"][0]["values"] = [float("nan")] * len(cb["categories"])
    r, _ = run_render(t)
    check("A7 NaN 数值干净拒绝", r.returncode != 0 and "数值" in (r.stderr or "") and "Traceback" not in (r.stderr or ""), (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data)
    cb = find_chart(t)
    if cb is None:
        add_chart(t, ["2024"], [{"name": "n", "values": [1]}])
        cb = t["overview"]["financial"]["blocks"][-1]
    cb["series"][0]["values"] = [float("inf")] * len(cb["categories"])
    r, _ = run_render(t)
    check("A7 Inf 数值干净拒绝", r.returncode != 0 and "数值" in (r.stderr or ""), (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data)
    add_chart(t, ["2022", "2023", "2024"], [{"name": "零值序列", "values": [0, 0, 0]}])
    r, html = run_render(t)
    check("A7 全零序列正常渲染", r.returncode == 0, (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data)
    add_chart(t, ["2022", "2023"], [{"name": "微小值", "values": [0.001, 0.002]}, {"name": "巨大值", "values": [1e9, 2e9]}])
    r, html = run_render(t)
    check("A7 跨数量级混合序列", r.returncode == 0 and 'height="-' not in html, (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data)
    add_chart(t, ["2024"], [{"name": "s%d" % i, "values": [i]} for i in range(20)])
    r, html = run_render(t)
    check("A7 20 序列不崩", r.returncode == 0, (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data)
    add_chart(t, ['<img src=x onerror=PWNED(1)>', "2025"], [{"name": "n", "values": [1, 2]}])
    r, html = run_render(t)
    check("A7 categories 含 HTML 被转义", r.returncode == 0 and "<img src=x" not in html and "&lt;img" in html)

    t = copy.deepcopy(base_data); t["meta"] = ["not", "a", "dict"]
    r, _ = run_render(t)
    check("A6 meta 类型置换干净拒绝", r.returncode != 0 and "校验失败" in (r.stderr or "") and "Traceback" not in (r.stderr or ""), (r.stderr or "")[-120:])

    a6_swap = []
    t0 = copy.deepcopy(base_data); t0["overview"]["basic_info"] = {"label": "x"}
    a6_swap.append(("basic_info 对象置换", t0))
    t0 = copy.deepcopy(base_data); t0["signals"]["key"] = "sig1"
    a6_swap.append(("signals.key 字符串置换", t0))
    t0 = copy.deepcopy(base_data); t0["signals"]["key"][0]["sections"] = {"label": "事实依据", "text_html": "x", "sources": ["E1"]}
    a6_swap.append(("sections 对象置换", t0))
    t0 = copy.deepcopy(base_data); t0["mechanisms"]["items"][0]["rows"] = {"th": "业务任务", "td_html": "x", "sources": ["E1"]}
    a6_swap.append(("mech rows 对象置换", t0))
    t0 = copy.deepcopy(base_data); t0["directions"]["items"][0]["points"] = {"label": "说明", "text_html": "x"}
    a6_swap.append(("points 对象置换", t0))
    t0 = copy.deepcopy(base_data); t0["overview"]["financial"]["blocks"][0] = "table"
    a6_swap.append(("财务块标量置换", t0))
    for name, t in a6_swap:
        r, _ = run_render(t)
        err = r.stderr or ""
        ok = r.returncode != 0 and "校验失败" in err and "Traceback" not in err
        check("A6 结构破坏干净拒绝：%s" % name, ok, err[-120:])

    t = copy.deepcopy(base_data)
    t["signals"]["key"][0]["sections"][0]["sources"] = t["signals"]["key"][0]["sections"][0]["sources"] + ["E01"]
    r, _ = run_render(t)
    check("A1 编号变形 E01≠E1 干净拒绝", r.returncode != 0 and "E01" in (r.stderr or ""), (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data)
    t["sources"]["items"].append(dict(t["sources"]["items"][0]))
    t["signals"]["dynamic"].append({"id": "dup-test", "text_html": "x", "sources": [t["sources"]["items"][-1]["id"]]})
    r, _ = run_render(t)
    check("A1 重复来源编号干净拒绝", r.returncode != 0 and "重复编号" in (r.stderr or ""), (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data)
    t["signals"]["dynamic"] += [{"id": "d%d" % i, "text_html": "动态%d" % i, "sources": ["E1"]} for i in range(2000)]
    import time
    t_start = time.time()
    r, _ = run_render(t)
    check("A1 规模冒烟（2000 动态项，性能护栏 10s）", r.returncode == 0 and time.time() - t_start < 10, "耗时 %.1fs" % (time.time() - t_start))

    print("\n== FZ 模糊测试首轮回归（M3 fuzz 发现，红队计划 §六同源交付） ==")
    fz_cases = []
    t0 = copy.deepcopy(base_data); t0["overview"]["financial"]["blocks"][0]["type"] = ["table"]
    fz_cases.append(("财务块 type 数组置换", t0))
    t0 = copy.deepcopy(base_data); t0["overview"]["financial"]["blocks"][0]["type"] = {"t": 1}
    fz_cases.append(("财务块 type 对象置换", t0))
    t0 = copy.deepcopy(base_data); t0["mechanisms"]["items"][0]["rows"][0]["sources"] = [["E1"]]
    fz_cases.append(("引用源编号嵌套数组置换", t0))
    t0 = copy.deepcopy(base_data); t0["overview"]["business"]["moat"][0]["sources"] = {"e": "E1"}
    fz_cases.append(("引用源编号对象置换", t0))
    t0 = copy.deepcopy(base_data); t0["signals"]["dynamic"] = 3.14
    fz_cases.append(("signals.dynamic 数值置换", t0))
    t0 = copy.deepcopy(base_data); t0["signals"]["key"] = {"id": "sig1"}
    fz_cases.append(("signals.key 对象置换", t0))
    t0 = copy.deepcopy(base_data); t0["mechanisms"]["items"] = 42
    fz_cases.append(("mechanisms.items 数值置换", t0))
    t0 = copy.deepcopy(base_data); t0["directions"]["items"] = True
    fz_cases.append(("directions.items 布尔置换", t0))
    t0 = copy.deepcopy(base_data); t0["overview"]["business"]["outline_items"] = 1.5
    fz_cases.append(("business.outline_items 数值置换", t0))
    # FZ2：第二轮/三轮 fuzz 发现（79→23→0 过程中转化），同一断言标准。
    # 块类型相关用例统一用锦浪基座（含 table/chart_bar 全类型）；缺锦浪时退化为 base_data
    _jinlang = next((f for f in files if "锦浪" in f.name), None)
    fz_base = json.loads(_jinlang.read_text(encoding="utf-8")) if _jinlang else base_data
    def find_block(t, btype):
        for b in t["overview"]["financial"]["blocks"]:
            if b["type"] == btype:
                return b
        return None
    t0 = copy.deepcopy(base_data); t0["directions"]["items"][1]["state"] = {"s": 1}
    fz_cases.append(("directions.state 对象置换（校验 in 判重 unhashable）", t0))
    t0 = copy.deepcopy(base_data); t0["directions"]["items"][1]["state"] = "s9"
    fz_cases.append(("directions.state 非法枚举值", t0))
    t0 = copy.deepcopy(base_data); t0["sources"]["items"][5]["url_display"] = 42
    fz_cases.append(("sources.url_display 数值置换", t0))
    t0 = copy.deepcopy(base_data); t0["sources"]["items"][5]["url"] = True
    fz_cases.append(("sources.url 布尔置换", t0))
    t0 = copy.deepcopy(base_data); t0["sources"]["legend"] = 7
    fz_cases.append(("sources.legend 数值置换", t0))
    t0 = copy.deepcopy(base_data)
    t0["sources"]["items"][0].pop("url2_display", None)  # 基线可能已带双链接，先摘除再测缺配
    t0["sources"]["items"][0]["url2"] = "https://e.example/x"
    fz_cases.append(("sources.url2 缺 url2_display", t0))
    t0 = copy.deepcopy(fz_base)
    _tb = find_block(t0, "table")
    if _tb and isinstance(_tb.get("rows"), list) and len(_tb["rows"]) > 1:
        _tb["rows"][1] = 5
        fz_cases.append(("table.rows 元素标量置换", t0))
    # chart_bar 用例不依赖基座自带图块：缺块时注入合法块，保证任意基座下计数稳定
    def _with_chart(t):
        if find_block(t, "chart_bar") is None:
            t["overview"]["financial"]["blocks"].append(
                {"type": "chart_bar", "caption": "图9｜注入基座",
                 "unit": "%", "categories": ["a", "b"],
                 "series": [{"name": "s1", "color": "blue", "values": [1.0, 2.0]}]})
        return t
    t0 = _with_chart(copy.deepcopy(fz_base))
    find_block(t0, "chart_bar")["series"][0]["name"] = ["n"]
    fz_cases.append(("chart_bar series.name 数组置换", t0))
    t0 = _with_chart(copy.deepcopy(fz_base))
    find_block(t0, "chart_bar")["series"][0]["color"] = "pwned"
    fz_cases.append(("chart_bar series.color 非法值", t0))
    t0 = copy.deepcopy(fz_base)
    _tb2 = find_block(t0, "table")
    if _tb2 is not None:
        _tb2["caption"] = True
        fz_cases.append(("财务块 caption 布尔置换", t0))
    t0 = copy.deepcopy(base_data); t0["overview"]["basic_info"][6]["label"] = {"x": 1}
    fz_cases.append(("basic_info.label 对象置换（set 判重 unhashable）", t0))
    t0 = copy.deepcopy(base_data)
    _kn = {"text": "已确认项", "sources": ["E1"]}
    for _ in range(10):
        _kn = [_kn]
    t0["mechanisms"]["items"][0]["confirmed"] = _kn
    fz_cases.append(("机制档位 confirmed 深度嵌套数组（seed777 P3 孤儿来源）", t0))
    t0 = copy.deepcopy(base_data); t0["signals"]["key"][1]["id"] = 'sig2" onmouseover="x'
    fz_cases.append(("导航 id 含引号（属性位脏污）", t0))
    t0 = copy.deepcopy(fz_base)
    _note_host_found = False
    for b in t0["overview"]["financial"]["blocks"]:
        if b["type"] == "table" and b.get("note"):
            del b["note"]
            b["note_sources"] = ["E1"]
            _note_host_found = True
            break
    if _note_host_found:
        fz_cases.append(("table 有 note_sources 但缺 note（P3 产物层闭环破坏）", t0))
    for name, t in fz_cases:
        r, _ = run_render(t)
        err = r.stderr or ""
        ok = r.returncode != 0 and "校验失败" in err and "Traceback" not in err
        check("FZ 类型破坏干净拒绝：%s" % name, ok, err[-160:])

    # ---- 红队 M4（计划 v0.1 已批准）：A2 编码 Unicode · A8 令牌撞模板 ----
    uni = "“弯引”｜ＡＢＣ‮尾​隐😀𠀀e\u0301"
    t = copy.deepcopy(base_data); t["overview"]["lead"] = uni
    r, html = run_render(t)
    check("A2 Unicode 全量探针直通（弯引号/全角/BIDI/零宽/emoji/CJK-Ext-B/组合符）",
          r.returncode == 0 and uni in html, (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data); t["signals"]["key"][0]["nav"] = "sig\u200b1"
    r, html = run_render(t)
    # 判定锁定（计划 v0.1 A2，P1）：导航显示名为中文文案通道（esc/esc_attr），
    # 零宽/BIDI 字符不致崩不注入（id 通道才收窄字符集），原样留产物即合规
    check("A2 导航含零宽字符不崩不注入（P1 行为锁定）", r.returncode == 0 and "sig\u200b1" in html, (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data); t["meta"]["company_short"] = "超长" * 100
    r, html = run_render(t)
    m = re.search(r'logo-badge[^>]*style="font-size:(\d+)px', html)
    check("A2 超长 company_short 不崩且缩字号收底下限", r.returncode == 0 and m and int(m.group(1)) == 9, (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data)
    add_chart(t, ["😀年", "𠀀年"], [{"name": "序列😀", "values": [1, 2]}], caption="图8｜Unicode 测试")
    r, html = run_render(t)
    check("A2 emoji/CJK-Ext-B 入图（SVG 文本转义直通）", r.returncode == 0 and "😀年" in html and "序列😀" in html, (r.stderr or "")[-120:])

    tokens = "{{BODY}} {{COMPANY_NAME}} {{SHORT}} {{SIDENAV}} {{ANCHOR_DATE}} {{SEARCH_HINT}} {{SAMPLE_VERSION}}"
    t = rich_probe(copy.deepcopy(base_data), tokens)
    r, html = run_render(t)
    tok_missing = [tok for tok in tokens.split() if tok not in html]
    check("A8 数据令牌字面量留产物（七令牌全扫描）", r.returncode == 0 and not tok_missing,
          "被吞：%s" % "、".join(tok_missing))

    t = copy.deepcopy(base_data); t["meta"]["company_name"] = "甲{{SHORT}}乙"
    r, html = run_render(t)
    check("A8 meta 撞令牌不交叉替换（company_name 含 {{SHORT}}）",
          r.returncode == 0 and "甲{{SHORT}}乙" in html, (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data); t["meta"]["anchor_date"] = "2026-01-01{{COMPANY_NAME}}"
    r, html = run_render(t)
    check("A8 meta 撞令牌不交叉替换（anchor_date 含 {{COMPANY_NAME}}）",
          r.returncode == 0 and "2026-01-01{{COMPANY_NAME}}" in html, (r.stderr or "")[-120:])

    t = copy.deepcopy(base_data); t["meta"]["company_short"] = "{{BODY}}"
    r, html = run_render(t)
    check("A8 短名撞 {{BODY}} 不串入正文/文件名", r.returncode == 0 and "企业研究_{{BODY}}_" in html, (r.stderr or "")[-120:])

    # ---- 第四轮外部审计新发现（G 系列，2026-10-23，验证为真，同源交付）----
    g_cases = []
    t0 = copy.deepcopy(base_data); t0["overview"]["business"]["heading"] = 3.14
    g_cases.append(("heading 数值置换", t0))
    t0 = copy.deepcopy(base_data); t0["overview"]["business"]["heading"] = "不是对象"
    g_cases.append(("heading 字符串置换", t0))
    t0 = copy.deepcopy(base_data); t0["overview"]["business"]["heading"] = ["a"]
    g_cases.append(("heading 数组置换", t0))
    for name, t in g_cases:
        r, _ = run_render(t)
        err = r.stderr or ""
        ok = r.returncode != 0 and "校验失败" in err and "Traceback" not in err
        check("G8 heading 类型破坏干净拒绝：%s" % name, ok, err[-160:])

    t = copy.deepcopy(base_data); t["meta"]["company_short"] = "词\x00G5TOK0\x00元"
    r, _ = run_render(t)
    check("G1 数据含 sentinel 字面量干净拒绝（防徽章污染）",
          r.returncode != 0 and "校验失败" in (r.stderr or "") and "Traceback" not in (r.stderr or ""), (r.stderr or "")[-120:])

    # G3：骨架文案改版致 precise 锚点失配——必须干净报错，不得静默退化为 HTML 语境替换
    mod_skel = SKEL.read_text(encoding="utf-8").replace("企业研究_{{SHORT}}_", "改版文案_{{SHORT}}_")
    with tempfile.TemporaryDirectory() as td:
        sp = pathlib.Path(td) / "skel.html"
        jp = pathlib.Path(td) / "in.json"
        hp = pathlib.Path(td) / "out.html"
        sp.write_text(mod_skel, encoding="utf-8")
        t = copy.deepcopy(base_data); t["meta"]["company_short"] = 'x";PWNED(1);//'
        jp.write_text(json.dumps(t, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([sys.executable, str(RENDER), str(jp), str(sp), str(hp)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=utf8_child_env())
        err = r.stderr or ""
        check("G3 骨架锚点缺失 fail-fast（skew 干净报错，不出半成品）",
              r.returncode != 0 and "骨架" in err and "Traceback" not in err and not hp.exists(), err[-160:])

    print("\n== 契约加固回归（v3 评审补丁） ==")
    def _chart(t):
        for b in t["overview"]["financial"]["blocks"]:
            if b.get("type") == "chart_bar":
                return b
        b = {"type": "chart_bar", "caption": "图9｜注入基座", "unit": "%", "categories": ["a"],
             "series": [{"name": "s1", "color": "blue", "values": [1.0]}]}
        t["overview"]["financial"]["blocks"].append(b)
        return b
    t = copy.deepcopy(base_data); t["mechanisms"]["items"][0]["evidence"] = "相关信号：S1 [E99]"
    r, _ = run_render(t)
    check("R1 纯文本 [E#] 引用干净拒绝", r.returncode != 0 and "纯文本引用" in (r.stderr or "") and "Traceback" not in (r.stderr or ""), (r.stderr or "")[-160:])
    t = copy.deepcopy(base_data); t["directions"]["items"][0]["points"][0]["text_html"] += "（E1、E2）"
    r, _ = run_render(t)
    check("R1 全角括号（E#、E#）引用干净拒绝", r.returncode != 0 and "纯文本引用" in (r.stderr or ""), (r.stderr or "")[-160:])
    t = copy.deepcopy(base_data); _chart(t)["series"] = []
    r, _ = run_render(t)
    check("R2 chart_bar 空 series 干净拒绝（此前 ValueError 裸崩）", r.returncode != 0 and "series 为空" in (r.stderr or "") and "Traceback" not in (r.stderr or ""), (r.stderr or "")[-160:])
    for nc, ns in ((5, 2), (8, 1), (4, 4)):
        t = copy.deepcopy(base_data); b = _chart(t)
        b["categories"] = [f"20{18 + i}" for i in range(nc)]
        b["series"] = [{"name": f"s{j}", "color": ["blue", "green", "orange", "gray"][j], "values": [10.0 + i + j for i in range(nc)]} for j in range(ns)]
        r, h = run_render(t)
        m = re.search(r'<svg width="(\d+)" height="\d+" viewBox="0 0 (\d+) \d+"[^>]*>(.*?)</svg>', h, re.S)
        ok = r.returncode == 0 and m is not None
        if ok:
            W = int(m.group(2))
            xs = [float(x) + float(w) for x, w in re.findall(r'<rect x="([\d.]+)" y="[^"]+" width="([\d.]+)" height="(?!10")', m.group(3))]
            ok = bool(xs) and max(xs) <= W and all(c in h for c in b["categories"])
        check(f"R3 {nc} 类目×{ns} 序列柱图不越界（viewBox 内）", ok, (r.stderr or "")[-120:])
    t = copy.deepcopy(base_data); b = _chart(t)
    b["categories"] = ["a", "b"]; b["series"] = [{"name": "门店", "color": "blue", "values": [1793, 536]}]
    r, h = run_render(t)
    m = re.search(r'<svg width="\d+"[^>]*>(.*?)</svg>', h, re.S)
    ys = [int(y) for y in re.findall(r'<text x="[\d.]+" y="(\d+)" font-size="12" fill="#(?!1f2733)', m.group(1))] if m else []
    check("R7 整数序列不补 .00（计数类数据）", r.returncode == 0 and ">1793<" in h and ">1793.00<" not in h, "")
    check("R7 最高柱数值标签不压图例行（基线 y ≥ 32）", bool(ys) and min(ys) >= 32, str(ys))
    # R8：柱图几何无重叠矩阵。文本包围盒用渲染器自身的保守字宽估计（render._tw，经 Chrome getBBox 标定
    # 只偏大），纵向取 [基线-0.95em, 基线+0.3em]；断言 数值标签×图例／标签／柱／类目、图例×图例 互不相交，且全部落在 viewBox 内
    sys.path.insert(0, str(ROOT)); import render as _R
    def _boxes(svg):
        L, V, B, C = [], [], [], []
        for m in re.finditer(r'<(rect|text) ([^>]*)>([^<]*)', svg):
            a = dict(re.findall(r'([\w-]+)="([^"]*)"', m.group(2)))
            if m.group(1) == "rect":
                bx = (float(a["x"]), float(a["y"]), float(a["width"]), float(a["height"]))
                (L if a["width"] == "10" and a["height"] == "10" else B).append(bx)
                continue
            fs = float(a["font-size"]); w = _R._tw(html_unescape(m.group(3)), fs)
            x = float(a["x"]) - (w / 2 if a.get("text-anchor") == "middle" else 0)
            bx = (x, float(a["y"]) - 0.95 * fs, w, 1.25 * fs)
            (C if fs == 12.5 else L if a["fill"] == "#1f2733" else V).append(bx)
        return L, V, B, C
    def _ov(p, q):
        return p[0] < q[0] + q[2] - 0.5 and q[0] < p[0] + p[2] - 0.5 and p[1] < q[1] + q[3] - 0.5 and q[1] < p[1] + p[3] - 0.5
    from html import unescape as html_unescape
    bad8, n8 = [], 0
    vsets = {"near": lambda i, j: 99.0 + (i + j) % 3 * 0.45, "long": lambda i, j: 12345.67 - i * 7.1 - j,
             "int": lambda i, j: 1695 + 98 * ((i + j) % 2), "neg": lambda i, j: (-1) ** (i + j) * (987.65 + 10 * i)}
    longnames = ["名创优品品牌中国内地收入（亿元）", "名创优品品牌海外市场收入（亿元）", "TOP TOY 品牌收入（亿元）", "其他收入"]
    for ns in (1, 2, 3, 4):
        for nc in (1, 3, 5, 8):
            for vk, vf in vsets.items():
                for long_ in (False, True):
                    t = copy.deepcopy(base_data); b = _chart(t)
                    b["categories"] = (["亚洲（除中国）", "北美", "拉美", "欧洲", "其他", "2024", "2025", "2026H1"])[:nc]
                    b["series"] = [{"name": (longnames[j] if long_ else f"s{j}"), "color": ["blue", "green", "orange", "gray"][j],
                                    "values": [(int(vf(i, j)) if vk == "int" else round(vf(i, j), 2)) for i in range(nc)]} for j in range(ns)]
                    html = _R.chart_svg(9, b); n8 += 1
                    mv = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', html); Wv, Hv = float(mv.group(1)), float(mv.group(2))
                    L, V, B, C = _boxes(html)
                    errs = []
                    for i, v in enumerate(V):
                        if any(_ov(v, x) for x in L): errs.append("标签×图例")
                        if any(_ov(v, x) for x in V[i + 1:]): errs.append("标签×标签")
                        if any(_ov(v, x) for x in B): errs.append("标签×柱")
                        if any(_ov(v, x) for x in C): errs.append("标签×类目")
                    if any(_ov(p, q) for i, p in enumerate(L) for q in L[i + 1:] if not (p[2] == 10 or q[2] == 10)): errs.append("图例×图例")
                    if any(x[0] < -0.5 or x[1] < -0.5 or x[0] + x[2] > Wv + 0.5 or x[1] + x[3] > Hv + 0.5 for x in L + V + B + C): errs.append("越界")
                    if errs: bad8.append(f"{ns}序列×{nc}类目/{vk}/{'长名' if long_ else '短名'}:{sorted(set(errs))}")
    check(f"R8 柱图几何无重叠矩阵（{n8} 例：1–4 序列×1/3/5/8 类目×近最大值/长标签/整数/正负混合×长短图例名）", not bad8, "; ".join(bad8[:3]))
    # R9：窄屏（手机 375px）表格不撑破卡片。静态契约始终检查；装有 Chrome/Chromium 时再做真实排版几何断言
    # （与 N10 需 node 同理，缺浏览器则只跑静态部分）。用例：长行首标签＋6 列数值表、8 列来源表。
    skel_css = SKEL.read_text(encoding="utf-8")
    static_ok = all(re.search(pat, skel_css) for pat in (
        r"table\.t\{display:block; overflow-x:auto", r"table\.t>tbody\{display:table; width:100%",
        r"@media\(max-width:640px\)\{[^}]*\}[^@]*table\.t th\{white-space:normal;\}"))
    t = copy.deepcopy(base_data)
    t["overview"]["financial"]["blocks"].append({"type": "table", "caption": "表9｜窄屏回归", "caption_sources": ["E1"],
        "header": ["指标", "2023H1", "2024H1", "2025H1", "2026H1", "同比"],
        "rows": [["经调整净利润（剔除汇兑影响，非 IFRS）", "12,345.67", "23,456.78", "34,567.89", "45,678.90", "+1234.5%"]]})
    r, html9 = run_render(t)
    import shutil as _sh
    chrome = next((_sh.which(c) for c in ("google-chrome", "chromium", "chromium-browser", "chrome") if _sh.which(c)), None)
    geo, gdetail = None, ""
    if r.returncode == 0 and chrome:
        probe = """<script>window.addEventListener('load',function(){var bad=[];
document.querySelectorAll('section.page').forEach(function(sec){var r=sec.getBoundingClientRect(),cs=getComputedStyle(sec);
var inR=r.right-parseFloat(cs.paddingRight)-parseFloat(cs.borderRightWidth);
sec.querySelectorAll('table,svg,p,li,h3,h4,.mech,.signal,.dir').forEach(function(el){if(el.closest('svg')&&el.tagName.toLowerCase()!=='svg')return;
var e=(el.closest('.chart-scroll')||el).getBoundingClientRect();if(e.width&&e.right>inR+0.5)bad.push(sec.id+':'+el.tagName+'+'+Math.round(e.right-inR));});});
if(document.documentElement.scrollWidth>document.documentElement.clientWidth+1)bad.push('page scrollWidth '+document.documentElement.scrollWidth);
document.body.setAttribute('data-r9',bad.length?bad.join(','):'OK');});</script></body>"""
        try:
            res = chrome_narrow(chrome, html9.replace("</body>", probe, 1), "r9")
            geo = res == "OK"; gdetail = res
        except Exception as ex:
            geo, gdetail = False, repr(ex)[:120]
    label = "R9 窄屏 375px 表格/图表/卡片不越出白色卡片（静态 CSS 契约" + ("＋Chrome 实测几何）" if chrome else "；未找到 Chrome，几何部分跳过）")
    check(label, r.returncode == 0 and static_ok and geo is not False, f"static={static_ok} geo={gdetail}")
    # R10：窄屏（375px）柱图最小字号 ≥11px 且滚动壳不越出卡片。静态部分：骨架 CSS 规则＋渲染产物带
    # chart-scroll 壳与正确的 --chart-minw（=ceil(画布宽×11/最小字号)）；装有 Chrome 时再实测每个 <text> 的渲染字号。
    t = copy.deepcopy(base_data)
    t["overview"]["financial"]["blocks"].append({"type": "chart_bar", "caption": "图9｜窄屏宽画布回归", "caption_sources": ["E1"],
        "categories": ["2019", "2020", "2021", "2022", "2023", "2024", "2025", "2026H1"],
        "series": [{"name": f"序列{j}（亿元）", "color": ["blue", "green", "orange", "gray"][j],
                    "values": [round(1234.56 + 97.3 * i - 11 * j, 2) for i in range(8)]} for j in range(4)]})
    r, html10 = run_render(t)
    st_css = all(re.search(pat, skel_css) for pat in (
        r"\.chart-scroll\{overflow-x:auto", r"@media\(max-width:920px\)\{\s*\.chart-scroll>svg\{min-width:var\(--chart-minw"))
    st_out = r.returncode == 0 and bool(re.search(r'<div class="chart-scroll"><svg ', html10))
    for mo in re.finditer(r'<div class="chart-scroll">(<svg [^>]*viewBox="0 0 (\d+) \d+"[^>]*--chart-minw:(\d+)px;[^>]*>.*?</svg>)</div>', html10, re.S):
        fsm = min(float(x) for x in re.findall(r'font-size="([\d.]+)"', mo.group(1)))
        st_out = st_out and int(mo.group(3)) * fsm >= int(mo.group(2)) * 11 - 1e-6
    st_out = st_out and html10.count("<svg width") == html10.count('<div class="chart-scroll"><svg width')
    geo10, g10 = None, ""
    if r.returncode == 0 and chrome:
        probe10 = """<script>window.addEventListener('load',function(){var bad=[];
document.querySelectorAll('svg[role=img]').forEach(function(sv,k){var vb=sv.viewBox.baseVal,sc=sv.getBoundingClientRect().width/vb.width;
sv.querySelectorAll('text').forEach(function(tx){var f=parseFloat(tx.getAttribute('font-size'))*sc;if(f<10.99)bad.push('图'+k+' 字号'+f.toFixed(2));});
var box=sv.parentElement, sec=sv.closest('section.page');
if(!box.classList.contains('chart-scroll')){bad.push('图'+k+' 无滚动壳');box=sv;}
var sr=sec.getBoundingClientRect(),cs=getComputedStyle(sec),inR=sr.right-parseFloat(cs.paddingRight)-parseFloat(cs.borderRightWidth);
if(box.getBoundingClientRect().right>inR+0.5)bad.push('图'+k+' 越出卡片');});
if(!document.querySelector('svg[role=img]'))bad.push('无图');
document.body.setAttribute('data-r10',bad.length?bad.slice(0,6).join(','):'OK');});</script></body>"""
        try:
            res = chrome_narrow(chrome, html10.replace("</body>", probe10, 1), "r10")
            geo10 = res == "OK"; g10 = res
        except Exception as ex:
            geo10, g10 = False, repr(ex)[:120]
    check("R10 窄屏 375px 柱图每个文字渲染 ≥11px、滚动壳不越出卡片（静态 CSS/产物契约"
          + ("＋Chrome 实测）" if chrome else "；未找到 Chrome，实测部分跳过）"),
          st_css and st_out and geo10 is not False, f"css={st_css} out={st_out} geo={g10}")
    # R18：全文导出按钮不得压住任何文字（作者手机 App 内预览实测：fixed 浮层在 375px 压住「基本信息」表，
    # 桌面 1280px 也在约 1/4 的滚动位置压住正文）。静态部分：骨架无 position:fixed 导出浮层、按钮位于边栏内；
    # 装有 Chrome 时在 375 与 1280 两个视口逐个滚动位置（步长 150px）实测按钮矩形与所有可见文字节点矩形不相交。
    sk = SKEL.read_text(encoding="utf-8")
    st18 = ("export-fixed" not in sk and re.search(r'<aside class="sidebar">(?:(?!</aside>).)*id="export-all"', sk, re.S) is not None
            and sk.count('id="export-all"') == 1)
    r, html18 = run_render(base_data)
    geo18, g18 = None, []
    if r.returncode == 0 and chrome:
        # 无头 --dump-dom 下 srcdoc iframe 的 window.scrollTo 不生效（实测 scrollY 恒 0），故按图层换算滚动：
        # 固定层（自身或祖先 position:fixed）矩形不随滚动变化，文档流矩形随滚动上移 y；逐个 y（步长 150px）比较。
        probe18 = """<script>window.addEventListener('load',function(){var b0=document.getElementById('export-all'),bad=[],seen={};
if(!b0){document.body.setAttribute('data-r18','无按钮');return;}
function fx(el){for(var e=el;e&&e.nodeType===1;e=e.parentElement){if(getComputedStyle(e).position==='fixed')return true;}return false;}
var bb=b0.getBoundingClientRect(),bF=fx(b0),H=document.documentElement.scrollHeight,VH=innerHeight,rects=[];
var w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT),t;
while((t=w.nextNode())){if(!t.textContent.trim())continue;var pe=t.parentElement;if(!pe||b0.contains(pe)||pe.closest('script,style'))continue;
var tF=fx(pe),rg=document.createRange();rg.selectNodeContents(t);var q=rg.getClientRects();
for(var i=0;i<q.length;i++){if(q[i].width)rects.push([q[i],tF,t.textContent.trim().slice(0,8)]);}}
var n=0;for(var y=0;y<=Math.max(0,H-VH);y+=150){n++;var b={left:bb.left,right:bb.right,top:bb.top-(bF?0:y),bottom:bb.bottom-(bF?0:y)};
if(b.bottom<0||b.top>VH)continue;
for(var k=0;k<rects.length;k++){var c=rects[k][0],d=rects[k][1]?0:y;
if(c.left<b.right-1&&c.right>b.left+1&&c.top-d<b.bottom-1&&c.bottom-d>b.top+1){if(!seen[rects[k][2]]){seen[rects[k][2]]=1;bad.push(y+':'+rects[k][2]);}}}}
document.body.setAttribute('data-r18',bad.length?('压字 '+bad.length+' 处 '+bad.slice(0,3).join(',')):'OK n='+n);});</script></body>"""
        geo18 = True
        for wd, ht in ((375, 812), (1280, 900)):
            try:
                res = chrome_narrow(chrome, html18.replace("</body>", probe18, 1), "r18", width=wd, height=ht)
            except Exception as ex:
                res = repr(ex)[:120]
            g18.append(f"{wd}:{res}")
            geo18 = geo18 and res.startswith("OK n=") and res != "OK n=0"
    check("R18 全文导出按钮在 375/1280 任何滚动位置都不压文字（静态：无 fixed 浮层、按钮在边栏内"
          + ("＋Chrome 逐滚动位置实测）" if chrome else "；未找到 Chrome，实测部分跳过）"),
          r.returncode == 0 and st18 and geo18 is not False, f"static={st18} geo={' '.join(g18)}")
    # R20（v2.5.2 Option B）：冻结骨架完整性锁——公开仓移除不可独立运行的 make_skeleton.py，
    # 以 LF 归一化 SHA-256、6 令牌精确集合及 4 处语境敏感替换锚点锁定 skeleton.html。
    import ast as _ast, hashlib as _hashlib
    _skel_lf = SKEL.read_bytes().replace(b"\r\n", b"\n")
    _skel_sha = _hashlib.sha256(_skel_lf).hexdigest()
    _EXP_SKEL_SHA = "6dcbb0e55740432accbba3666f607560fe04172ba9cd0d9790595557d1e153a1"
    sk20 = _skel_lf.decode("utf-8")
    _toks20 = set(re.findall(r"\{\{[A-Z_]+\}\}", sk20))
    _exp_toks20 = {"{{COMPANY_NAME}}", "{{SHORT}}", "{{ANCHOR_DATE}}", "{{SEARCH_HINT}}", "{{SIDENAV}}", "{{BODY}}"}
    _anchors20 = (
        ('<div class="logo-badge">{{SHORT}}</div>', 1),
        ('企业研究_{{SHORT}}_', 2),
        ('企业研究报告：{{COMPANY_NAME}}', 1),
        ('锚点日期 {{ANCHOR_DATE}}；', 1),
        ('<title>企业研究报告 · {{COMPANY_NAME}}</title>', 1),
    )
    _no_ms = not (ROOT / "make_skeleton.py").exists()
    ok20 = (_no_ms and _skel_sha == _EXP_SKEL_SHA and _toks20 == _exp_toks20
            and all(sk20.count(a) == n for a, n in _anchors20))
    why = "" if ok20 else f"no_ms={_no_ms} sha={_skel_sha[:16]} toks={sorted(_toks20)}"
    check("R20 冻结骨架完整性锁（LF SHA-256＋6 令牌集合＋5 处精确锚点＋无私有生成脚本）", ok20, why)
    # R21：点引用 [En] 跳到页尾来源表后能回到原处（手机上一次跳转常达 1.6 万像素，此前浏览器"返回"直接离开页面）。
    # 静态契约：跳转前入栈并 pushState、popstate 只认本次引用条目、来源编号格可点回。实测见 v6 报告（Playwright 375px：
    # 3148→19532→返回 3148）；--dump-dom 的 srcdoc iframe 不执行滚动，故套件内只做静态部分。
    sk21 = SKEL.read_text(encoding="utf-8")
    st21 = all(x in sk21 for x in ('history.pushState({esrSrc:srcBack.length}', 'window.addEventListener("popstate"',
                                   'k!==srcBack.length-1', '#src-table td.eid', 'srcBack.push(window.pageYOffset)'))
    r21, h21 = run_render(base_data)
    check("R21 引用跳转可返回原处（pushState＋popstate＋来源编号格回跳，静态契约）",
          r21.returncode == 0 and st21 and 'history.pushState' in h21, f"static={st21}")
    # R22：两阶段框架回归锁（2026-11-04，冷启动误判"skill 只做渲染"的根因修复）。
    # 入口文档（SKILL.md frontmatter/标题/清单/Boundaries、skill.yml）不得出现自我否定措辞，
    # 必须正向声明研究＋渲染两阶段并指向冻结规范；README 与 SKILL.md 同步检查。
    _sk = (ROOT.parent / "SKILL.md").read_text(encoding="utf-8")
    _ym = (ROOT.parent / "skill.yml").read_text(encoding="utf-8")
    _rd = (ROOT.parent / "README.md").read_text(encoding="utf-8")
    _rdzh = (ROOT.parent / "README.zh-CN.md").read_text(encoding="utf-8")
    _deny_pats = ("performs no research", "performs **no research**",
                  "report generation stage only", "user's own research workflow",
                  "upstream of this skill", "reference material only", "不做研究",
                  '本 skill 覆盖"报告生成段"', '仅覆盖"报告生成段"', "使用者自己的研究工作流")
    _deny = [f"{lbl}:{p}" for lbl, doc in (("SKILL.md", _sk), ("README", _rd), ("README.zh", _rdzh))
             for p in _deny_pats if p in doc]
    _pos = all(p in _sk for p in ("## Two-stage workflow", "research-discipline-spec.md",
                                  "Research-stage checklist (mandatory)", "Two-stage scope")) \
        and "stage: research-and-report-generation" in _ym \
        and "both stages" in _rd \
        and "两个阶段" in _rdzh
    check("R22 两阶段框架：入口文档无自我否定措辞、正向声明研究＋渲染并指向冻结规范",
          not _deny and _pos, f"deny={_deny} pos={_pos}")
    _yv = re.search(r"(?m)^version:\s*([0-9]+\.[0-9]+\.[0-9]+)\s*$", _ym)
    _rv = re.search(r"Current version:\s*v([0-9]+\.[0-9]+\.[0-9]+)", _rd)
    _rzhv = re.search(r"当前版本：v([0-9]+\.[0-9]+\.[0-9]+)", _rdzh)
    check("R22b 发布版本一致：skill.yml＝README.md＝README.zh-CN.md 当前版本",
          _yv is not None and _rv is not None and _rzhv is not None
          and _yv.group(1) == _rv.group(1) == _rzhv.group(1),
          f"skill={_yv.group(1) if _yv else None} en={_rv.group(1) if _rv else None} zh={_rzhv.group(1) if _rzhv else None}")
    # R27（v2.3.10 补丁轮）：计数一致性——SKILL.md「Contract pitfalls」标题数字必须与
    # 实际条目数一致（v2.3.10 加坑位 6 时标题漏改 five->six，现场反馈后修复，固化为回归）。
    _pm = re.search(r"## Contract pitfalls \(the (\w+) that cause rework\)", _sk)
    _words = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8}
    _sec = _sk[_sk.find("## Contract pitfalls"):] if _pm else ""
    _sec = _sec[:_sec.find("\n## ")] if _sec else ""
    _items = len(re.findall(r"^\d+\. \*\*", _sec, re.M))
    _declared = _words.get(_pm.group(1)) if _pm else None
    check("R27 计数一致：pitfalls 标题数字=实际条目数（v2.3.10 five/six 漏改回归锁）",
          _declared is not None and _declared == _items, f"declared={_declared} items={_items}")
    # R23：缺口保真校验脚本回归（规范 v0.4 §7.3 机器格式／§8 保真钩，2026-11-04）。
    # 作用域按批准方案限定：契约只在财务节有 missing 块，其余缺口承载=basic_info 标注行
    # 或报告内声明，脚本不得强求契约表达不了的承载。
    _gap_script = ROOT / "gap_fidelity_check.py"

    def _run_gap(gaps, report, extra=()):
        with tempfile.TemporaryDirectory() as td:
            gp = pathlib.Path(td) / "g.json"; rp = pathlib.Path(td) / "r.json"
            gp.write_text(json.dumps(gaps, ensure_ascii=False), encoding="utf-8")
            rp.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
            return subprocess.run([sys.executable, str(_gap_script), str(gp), str(rp), *extra],
                                  capture_output=True, text=True, encoding="utf-8", errors="replace")

    _gr = copy.deepcopy(base_data)
    _gr["overview"]["financial"]["blocks"] = _gr["overview"]["financial"]["blocks"][:1] + [
        {"type": "missing", "note": "分部收入按区域拆分未公开披露"}]
    _gr["overview"]["basic_info"][7] = {
        "label": "组织结构",
        "value_html": "未公开披露（公开渠道检索未见，2026-11-04 经官网与招聘平台直查）",
        "sources": []}
    _ok_gaps = [
        {"id": "G1", "item": "分部收入拆分", "reason": "未公开披露", "impact": "区域增长判断收窄",
         "carrier": "financial.blocks[1]"},
        {"id": "G2", "item": "组织结构", "reason": "公开渠道检索未见，2026-11-04 经官网与招聘平台直查",
         "impact": "治理结构判断收窄", "carrier": "basic_info:组织结构"},
    ]
    _r = _run_gap(_ok_gaps, _gr)
    check("R23 保真脚本：合法承载（missing 块＋basic_info 标记行）通过",
          _r.returncode == 0 and "0 error" in (_r.stdout or ""), (_r.stdout or "")[-160:])
    _r = _run_gap([_ok_gaps[1]], _gr)
    check("R23 保真脚本：未认领 missing 块警告但不失败",
          _r.returncode == 0 and "WARN" in (_r.stdout or ""), (_r.stdout or "")[-160:])
    _rs = _run_gap([_ok_gaps[1]], _gr, ("--strict",))
    check("R23 保真脚本：--strict 下未认领 missing 块升级为失败", _rs.returncode != 0,
          (_rs.stdout or "")[-160:])
    _bad_gaps = [
        {"id": "G1", "item": "x", "reason": "未公开披露", "impact": "y", "carrier": "financial.blocks[99]"},
        {"id": "G2", "item": "x", "reason": "未公开披露", "impact": "y", "carrier": "basic_info:公司全称"},
        {"id": "G3", "item": "x", "reason": "曾缺", "impact": "y", "status": "resolved"},
        {"id": "G4", "item": "x", "reason": "未公开披露", "impact": "y", "carrier": "text:不存在的声明文字"},
    ]
    _r = _run_gap(_bad_gaps, _gr)
    check("R23 保真脚本：越界 carrier／无未公开标记／resolved 无证据／text 子串缺失均失败",
          _r.returncode != 0 and (_r.stdout or "").count("FAIL") >= 4, (_r.stdout or "")[-160:])
    # R26（v2.3.10）：① 证据强度——tier=second 且 identity=已核实事实 → validate 警告；
    # ② text carrier 质量收紧——子串 <15 字或全文多次出现 → 警告（合法长且唯一的子串不报警）。
    _t = copy.deepcopy(base_data)
    _t["sources"]["items"][0]["tier"] = "second"
    _t["sources"]["items"][0]["identity"] = "已核实事实"
    with tempfile.TemporaryDirectory() as td:
        jp = pathlib.Path(td) / "t.json"; jp.write_text(json.dumps(_t, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([sys.executable, str(RENDER), "--check-only", str(jp)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
    err = r.stderr or ""
    check("R26a 证据强度：tier=second＋已核实事实 → 警告且仅警告（exit 0）",
          r.returncode == 0 and "tier=second" in err and "已核实事实" in err, err[-160:])
    _t["sources"]["items"][0]["identity"] = "来源说法"
    _t["sources"]["items"][0]["tier"] = "first"
    with tempfile.TemporaryDirectory() as td:
        jp = pathlib.Path(td) / "t.json"; jp.write_text(json.dumps(_t, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([sys.executable, str(RENDER), "--check-only", str(jp)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
    check("R26b 证据强度：tier=first 或非已核实事实 → 无证据强度警告",
          r.returncode == 0 and "tier=second" not in (r.stderr or ""), (r.stderr or "")[-160:])
    _gshort = _ok_gaps + [{"id": "G3", "item": "x", "reason": "未公开披露", "impact": "y",
                           "carrier": "text:未公开披露"}]  # 短（5 字）且全文多处出现
    _r = _run_gap(_gshort, _gr)
    check("R26c text carrier：子串 <15 字 → 警告（--strict 升级为失败）",
          _r.returncode == 0 and "shorter than 15" in (_r.stdout or ""), (_r.stdout or "")[-200:])
    _gd = copy.deepcopy(_gr)
    _gd["overview"]["basic_info"][7]["value_html"] += "；专利明细待补充核验口径说明文字"
    _gd["overview"]["financial"]["blocks"][1]["note"] += "\n专利明细待补充核验口径说明文字"
    _gdup = _ok_gaps + [{"id": "G3", "item": "x", "reason": "未公开披露", "impact": "y",
                         "carrier": "text:专利明细待补充核验口径说明文字"}]  # ≥15 字但出现 2 次
    _r = _run_gap(_gdup, _gd)
    check("R26d text carrier：子串全文多次出现 → 警告（读者无法唯一定位）",
          _r.returncode == 0 and "appears" in (_r.stdout or ""), (_r.stdout or "")[-200:])
    _ge = copy.deepcopy(_gr)
    _LONG_UNIQUE = "唯一性验证用超长承载子串示例甲乙丙丁戊己庚辛壬癸"
    _ge["overview"]["basic_info"][7]["value_html"] += "；" + _LONG_UNIQUE
    _gok = _ok_gaps + [{"id": "G3", "item": "x", "reason": "未公开披露", "impact": "y",
                        "carrier": "text:" + _LONG_UNIQUE}]  # 长且唯一
    _r = _run_gap(_gok, _ge)
    so = _r.stdout or ""
    check("R26e text carrier：长且唯一的子串通过、不触发新警告",
          _r.returncode == 0 and "shorter than 15" not in so and "appears" not in so, so[-200:])
    # R24：§10 采集维度表覆盖检查（规范 v0.4，2026-11-04）——schema 必填父节点（≤2 级）
    # 须逐字出现在 §10.1 表内、叶字段（≥3 级段的末段）须逐一出列；防维度表自身漂移。
    # 表内花括号枚举（`meta.{company_name, …}`）与型别标签（`table {caption, …}`）先展开再比对。
    _spec = (ROOT.parent / "research-discipline-spec.md").read_text(encoding="utf-8")
    _schema = json.loads((ROOT.parent / "data-contract" / "report-data.schema.json")
                         .read_text(encoding="utf-8"))
    _m10 = re.search(r"^## 10\..*?(?=^## )", _spec, re.S | re.M)
    _ch10 = _m10.group(0) if _m10 else ""

    def _req_paths(node, prefix=""):
        out = []
        if not isinstance(node, dict):
            return out
        props = node.get("properties", {})
        for name in node.get("required", []):
            p = f"{prefix}.{name}" if prefix else name
            out.append(p)
            out += _req_paths(props.get(name, {}), p)
        for br in node.get("allOf", []):
            for name in br.get("then", {}).get("required", []):
                p = f"{prefix}.{name}" if prefix else name
                if p not in out:
                    out.append(p)
        return out

    def _expand_token(tok):
        tok = tok.strip().rstrip("?")
        m = re.search(r"\{([^{}]*)\}", tok)
        if not m:
            return [re.sub(r"\[[^\]]*\]", "", tok).strip()]
        head = tok[:m.start()]
        # 型别标签（table/chart_bar 等，无点的裸前缀）丢弃；路径前缀保留
        if "." not in head:
            head = ""
        out = []
        for part in m.group(1).split(","):
            out += _expand_token(head + part.strip() + tok[m.end():])
        return out

    _covered = set()
    for _t in re.findall(r"`([^`]+)`", _ch10):
        _covered.update(_expand_token(_t))

    def _is_covered(p):
        return p in _covered or any(c.startswith(p + ".") or c.startswith(p + "[") for c in _covered)

    _need = _req_paths(_schema)
    _miss_parent = [p for p in _need if len(p.split(".")) <= 2 and not _is_covered(p)]
    _miss_leaf = [p for p in _need
                  if len(p.split(".")) >= 3 and p.split(".")[-1] not in _covered
                  and not any(p.split(".")[-1] in c.split(".") for c in _covered)]
    check("R24 §10 维度表覆盖 schema 必填父节点（%d 条路径逐字出现）" % len(_need),
          not _miss_parent, "missing parent: " + ",".join(_miss_parent[:8]))
    check("R24 §10 维度表逐一出列全部叶字段", not _miss_leaf,
          "missing leaf: " + ",".join(_miss_leaf[:8]))
    t = copy.deepcopy(base_data); t["sources"]["items"][0]["url"] = "not a url"
    with tempfile.TemporaryDirectory() as td:
        jp = pathlib.Path(td) / "in.json"; hp = pathlib.Path(td) / "out.html"
        jp.write_text(json.dumps(t, ensure_ascii=False), encoding="utf-8")
        r1 = subprocess.run([sys.executable, str(RENDER), str(jp), str(SKEL), str(hp)], capture_output=True, text=True, encoding="utf-8", errors="replace", env=utf8_child_env())
        r2 = subprocess.run([sys.executable, str(RENDER), str(jp), str(SKEL), str(hp), "--strict"], capture_output=True, text=True, encoding="utf-8", errors="replace", env=utf8_child_env())
    check("R4 非 http(s) URL 默认警告、--strict 阻断", r1.returncode == 0 and "校验警告" in (r1.stderr or "") and r2.returncode != 0 and "Traceback" not in (r2.stderr or ""), (r2.stderr or "")[-160:])
    # R19：年度列与中期/累计列混排告警（默认警告、--strict 阻断）；单列的"最新报告期"表与"2024（重述）"类年度列不误报
    def _warn19(blocks, tag):
        # 只看本用例追加块的告警（示例自带的表2/表3 本身就混排，会另行告警，见 v5 报告）
        t = copy.deepcopy(base_data); t["overview"]["financial"]["blocks"] += blocks
        with tempfile.TemporaryDirectory() as td:
            jp = pathlib.Path(td) / "in.json"; hp = pathlib.Path(td) / "o.html"
            jp.write_text(json.dumps(t, ensure_ascii=False), encoding="utf-8")
            a = subprocess.run([sys.executable, str(RENDER), str(jp), str(SKEL), str(hp)], capture_output=True, text=True, encoding="utf-8", errors="replace", env=utf8_child_env())
            b = subprocess.run([sys.executable, str(RENDER), str(jp), str(SKEL), str(hp), "--strict"], capture_output=True, text=True, encoding="utf-8", errors="replace", env=utf8_child_env())
        hit = a.returncode == 0 and any("混排" in ln and tag in ln for ln in (a.stderr or "").splitlines())
        return hit, b.returncode != 0 and "Traceback" not in (b.stderr or "")
    T = lambda cap, hd: {"type": "table", "caption": cap, "caption_sources": ["E1"], "header": hd, "rows": [["x"] + ["1"] * (len(hd) - 1)]}
    C = lambda cap, cats: {"type": "chart_bar", "caption": cap, "caption_sources": ["E1"], "categories": cats,
                           "series": [{"name": "营收", "values": [1.0] * len(cats)}]}
    w_tab, s_tab = _warn19([T("表9｜混排", ["分部", "2024", "2025", "2026H1（半年）"])], "表9｜混排")
    w_cht, s_cht = _warn19([C("图9｜混排", ["2023", "2024", "2025", "2026 前三季度"])], "图9｜混排")
    tr = {"type": "table", "caption": "表7｜行混排", "caption_sources": ["E1"], "header": ["期间", "营收", "同比"],
          "rows": [["2024", "1", "1"], ["2025", "1", "1"], ["2026 前三季度", "1", "1"]]}
    w_row, s_row = _warn19([tr], "表7｜行混排")
    w_tab, w_cht = w_tab and w_row, w_cht and s_row
    w_ok = any(_warn19([T("表8｜年度", ["指标", "2023", "2024（重述）", "2025", "2025 同比"]),
                        T("表9｜最新报告期", ["指标", "2025 前三季度", "2026 前三季度", "同比"]),
                        C("图9｜单季", ["25Q3", "25Q4", "26Q1"])], tag)[0] for tag in ("表8｜", "表9｜", "图9｜"))
    check("R19 年度列与中期/累计列混排：表（列/行）/图均告警、--strict 阻断；单列最新报告期表与重述年度列不误报",
          w_tab and s_tab and w_cht and s_cht and not w_ok, f"tab={w_tab}/{s_tab} chart={w_cht}/{s_cht} false_pos={w_ok}")
    # P0-1（v2.3.8）：chain label_bold 双重冒号修复——归一化剥尾冒号＋空 label 防孤独冒号
    def _chain_html(labels):
        t = copy.deepcopy(base_data)
        # 追加而非替换：原 chain 项携带 E# 引用，替换会使来源悬空、validate 失败
        t["overview"]["business"]["chain"] += [
            {"label": lab, "label_bold": bold, "text_html": "段", "sources": []}
            for lab, bold in labels]
        _, h = run_render(t)
        return h
    _h1 = _chain_html([("核心业务：", True)])
    _h2 = _chain_html([("核心业务", True)])
    _h3 = _chain_html([("核心业务:", True)])
    _h4 = _chain_html([("", True)])
    check("P0-1 label_bold 自带全角/半角/无冒号均恰好一个全角冒号、空 label 无孤独「：」",
          _h1.count("<b>核心业务：</b>") == 1 and "：：" not in _h1
          and _h2.count("<b>核心业务：</b>") == 1
          and _h3.count("<b>核心业务：</b>") == 1
          and "<b>：</b>" not in _h4 and "：：" not in _h4,
          f"全角={_h1.count('<b>核心业务：</b>')} 无={_h2.count('<b>核心业务：</b>')} 半角={_h3.count('<b>核心业务：</b>')} 空含孤独冒号={'<b>：</b>' in _h4}")

    # L1（v0.12 补丁）：纯冒号 label 归一后为空——不得输出孤独 <b>：</b>
    _h5 = _chain_html([("：", True)])
    _h6 = _chain_html([("::", True)])
    check("P0-1 补丁：纯冒号 label（：／::）归一后不出孤独「：」",
          "<b>：</b>" not in _h5 and "<b>：</b>" not in _h6
          and "：：" not in _h5 and "：：" not in _h6,
          f"全角冒号含孤独={'<b>：</b>' in _h5} 半角冒号含孤独={'<b>：</b>' in _h6}")
    # P0-2（v2.3.8）：gap 门禁机械耦合 —— 组合矩阵、确定性、WARN 语义
    # 夹具须本身 render-valid（R23 的 _gr 截过块会孤儿来源）——用 base_data 追加 missing 块
    _gate_rep = copy.deepcopy(base_data)
    _gate_rep["overview"]["financial"]["blocks"].append(
        {"type": "missing", "note": "分部收入按区域拆分未公开披露"})
    _gate_gaps = [{"id": "G1", "item": "分部收入拆分", "reason": "未公开披露",
                   "impact": "区域增长判断收窄",
                   "carrier": "financial.blocks[%d]" % (len(_gate_rep["overview"]["financial"]["blocks"]) - 1)}]
    def _gap_gate(td, gaps, extra, report=None):
        jp = pathlib.Path(td) / "in.json"; rp = pathlib.Path(td) / "r.html"; gp = pathlib.Path(td) / "g.json"
        jp.write_text(json.dumps(report or _gate_rep, ensure_ascii=False), encoding="utf-8")
        gp.write_text(json.dumps(gaps, ensure_ascii=False), encoding="utf-8")
        args = [str(jp), str(SKEL), str(rp)] + [x.replace("{G}", str(gp)) for x in extra]
        return subprocess.run([sys.executable, str(RENDER), *args], capture_output=True,
                              text=True, encoding="utf-8", errors="replace", env=utf8_child_env()), rp
    with tempfile.TemporaryDirectory() as td:
        r, rp = _gap_gate(td, _gate_gaps, ["--gap-list", "{G}"])
        check("P0-2 --gap-list 合法数据一步通过并出文件",
              r.returncode == 0 and rp.exists(), (r.stderr or "")[-160:])
    with tempfile.TemporaryDirectory() as td:
        r, rp = _gap_gate(td, _bad_gaps, ["--gap-list", "{G}"])
        check("P0-2 --gap-list 门禁失败 exit≠0 且不写文件",
              r.returncode != 0 and not rp.exists(), f"rc={r.returncode} file={rp.exists()}")
    with tempfile.TemporaryDirectory() as td:
        r, rp = _gap_gate(td, _bad_gaps, ["--no-gap-list"])
        check("P0-2 --no-gap-list 显式跳过正常渲染且无 WARN",
              r.returncode == 0 and rp.exists() and "GAP-GATE-SKIPPED" not in (r.stderr or ""),
              (r.stderr or "")[-160:])
    with tempfile.TemporaryDirectory() as td:
        r, rp = _gap_gate(td, _gate_gaps, [])
        check("P0-2 无 gap 参数：渲染成功且 stderr 含 GAP-GATE-SKIPPED",
              r.returncode == 0 and rp.exists() and "GAP-GATE-SKIPPED" in (r.stderr or ""),
              (r.stderr or "")[-160:])
    with tempfile.TemporaryDirectory() as td:
        jp = pathlib.Path(td) / "in.json"
        jp.write_text(json.dumps(_gate_rep, ensure_ascii=False), encoding="utf-8")
        r = subprocess.run([sys.executable, str(RENDER), "--check-only", str(jp)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           env=utf8_child_env())
        check("R3 --check-only 单独：只校验、不渲染、无 GAP-GATE WARN、exit 0",
              r.returncode == 0 and "GAP-GATE-SKIPPED" not in (r.stderr or ""), (r.stderr or "")[-160:])
    with tempfile.TemporaryDirectory() as td:
        r, rp = _gap_gate(td, _bad_gaps, ["--check-only", "--gap-list", "{G}"])
        check("R3/P0-2 --check-only --gap-list：门禁跑、仍不渲染",
              r.returncode != 0 and not rp.exists(), f"rc={r.returncode}")
    with tempfile.TemporaryDirectory() as td:
        r, rp = _gap_gate(td, _gate_gaps, ["--gap-list", "{G}", "--no-gap-list"])
        check("P0-2 --gap-list 与 --no-gap-list 同传 exit 2", r.returncode == 2, f"rc={r.returncode}")
    # R3（v2.3.8）：契约坑位四类 fixture 全部经 --check-only 秒级报出（SKILL.md「Contract pitfalls」）
    def _co(d):
        with tempfile.TemporaryDirectory() as td:
            jp = pathlib.Path(td) / "in.json"
            jp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            return subprocess.run([sys.executable, str(RENDER), "--check-only", str(jp)],
                                  capture_output=True, text=True, encoding="utf-8", errors="replace",
                                  env=utf8_child_env())
    _p1 = copy.deepcopy(base_data)
    _p1["overview"]["basic_info"][0], _p1["overview"]["basic_info"][1] = \
        _p1["overview"]["basic_info"][1], _p1["overview"]["basic_info"][0]
    _r1 = _co(_p1)
    _p2 = copy.deepcopy(base_data)
    _p2["overview"]["financial"]["blocks"].append(
        {"type": "table", "caption": "表9｜混排", "caption_sources": [_p2["sources"]["items"][0]["id"]],
         "header": ["指标", "2024", "2025", "2026H1"], "rows": [["x", "1", "1", "1"]]})
    _r2 = _co(_p2)
    _p3 = copy.deepcopy(base_data)
    _p3["signals"]["dynamic"][0]["text_html"] += " 正文手写[E1]标记"
    _r3 = _co(_p3)
    _p4 = copy.deepcopy(base_data)
    _p4["sources"]["items"][0]["url"] = "not a url"
    _r4 = _co(_p4)
    check("R3 坑位① basic_info 前八项乱序：check-only 拒绝",
          _r1.returncode != 0 and "须按序" in (_r1.stderr or ""), (_r1.stderr or "")[-160:])
    check("R3 坑位② 年度与中期混排：check-only 报「混排」警告",
          _r2.returncode == 0 and any("混排" in ln for ln in (_r2.stderr or "").splitlines()),
          (_r2.stderr or "")[-160:])
    check("R3 坑位③ 手写 [E#] 标记：check-only 拒绝",
          _r3.returncode != 0 and "纯文本引用" in (_r3.stderr or ""), (_r3.stderr or "")[-160:])
    check("R3 坑位④ 非 http(s) URL：check-only 报「须为完整 http(s) URL」警告",
          _r4.returncode == 0 and any("须为完整 http(s) URL" in ln for ln in (_r4.stderr or "").splitlines()),
          (_r4.stderr or "")[-160:])
    # R4（v2.3.8）：模板三件套——空骨架/填充版 validate＋render 冒烟；basic_info 八项 label 与校验器逐字一致
    _tmpl = ROOT.parent / "templates"
    _skel_p, _fill_p = _tmpl / "report-skeleton.json", _tmpl / "report-filled-fixture.json"
    check("R4 模板三件套文件齐全（骨架/填充版/gap-list 骨架）",
          _skel_p.is_file() and _fill_p.is_file() and (_tmpl / "gap-list-skeleton.json").is_file(), "")
    if _skel_p.is_file() and _fill_p.is_file():
        _skel_d = json.loads(_skel_p.read_text(encoding="utf-8"))
        _fill_d = json.loads(_fill_p.read_text(encoding="utf-8"))
        _exp_labels = ["公司全称", "官网", "成立时间", "注册地／经营地", "所有制／资本状态", "高管背景", "员工规模", "组织结构"]
        check("R4 骨架 basic_info 前八项 label 与校验器核心清单逐字一致",
              [x["label"] for x in _skel_d["overview"]["basic_info"][:8]] == _exp_labels,
              str([x["label"] for x in _skel_d["overview"]["basic_info"][:8]]))
        check("R4 骨架与填充版不含示例公司真实数据（占位-/占位-前缀口径）",
              "锦浪" not in json.dumps(_skel_d, ensure_ascii=False) + json.dumps(_fill_d, ensure_ascii=False)
              and "美的" not in json.dumps(_skel_d, ensure_ascii=False) + json.dumps(_fill_d, ensure_ascii=False)
              and "考拉" not in json.dumps(_skel_d, ensure_ascii=False) + json.dumps(_fill_d, ensure_ascii=False), "")
        with tempfile.TemporaryDirectory() as td:
            rp = pathlib.Path(td) / "o.html"
            r = subprocess.run([sys.executable, str(RENDER), str(_skel_p), str(SKEL), str(rp)],
                               capture_output=True, text=True, encoding="utf-8", errors="replace",
                               env=utf8_child_env())
            check("R4 空骨架 validate＋render 冒烟通过",
                  r.returncode == 0 and rp.exists() and "Traceback" not in (r.stderr or ""), (r.stderr or "")[-160:])
            rp2 = pathlib.Path(td) / "o2.html"
            r2 = subprocess.run([sys.executable, str(RENDER), str(_fill_p), str(SKEL), str(rp2)],
                                capture_output=True, text=True, encoding="utf-8", errors="replace",
                                env=utf8_child_env())
            check("R4 占位填充版 validate＋render 冒烟通过（无门禁参数、零校验警告）",
                  r2.returncode == 0 and rp2.exists() and "校验警告" not in (r2.stderr or "")
                  and "Traceback" not in (r2.stderr or ""), (r2.stderr or "")[-200:])
    with tempfile.TemporaryDirectory() as td:
        jp = pathlib.Path(td) / "in.json"; rp = pathlib.Path(td) / "r.html"; gp = pathlib.Path(td) / "g.json"
        jp.write_text(json.dumps(_gate_rep, ensure_ascii=False), encoding="utf-8")
        gp.write_text(json.dumps(_gate_gaps, ensure_ascii=False), encoding="utf-8")
        # 值参在前：--gap-list g.json in.json skel.html out.html（防 v2.0.0 裸 KeyError 类回归）
        r = subprocess.run([sys.executable, str(RENDER), "--gap-list", str(gp), str(jp), str(SKEL), str(rp)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=utf8_child_env())
        check("P0-2 取值型参数在前解析正确、渲染成功",
              r.returncode == 0 and rp.exists() and "Traceback" not in (r.stderr or ""),
              (r.stderr or "")[-200:])
    # P1-4（v2.3.8）：zero_result_evidence 分级校验——存在则格式 errors 级，缺失走既有 warnings
    _zre_ok = [dict(_gate_gaps[0], zero_result_evidence={"channels": ["官网", "招聘平台"],
                                                         "actions": ["站点检索"], "date": "2026-11-20"})]
    _zre_bad = [dict(_gate_gaps[0], zero_result_evidence={"channels": [], "date": "20261120"})]
    _r = _run_gap(_zre_ok, _gate_rep)
    check("P1-4 结构化零结果举证格式合法通过（checker CLI 行为不变）",
          _r.returncode == 0, (_r.stdout or "")[-160:])
    _r = _run_gap(_zre_bad, _gate_rep)
    check("P1-4 结构化零结果举证格式错 errors 级失败",
          _r.returncode != 0 and "zero_result_evidence" in (_r.stdout or ""), (_r.stdout or "")[-160:])
    _r = _run_gap([dict(_gate_gaps[0])], _gate_rep)
    check("P1-4 缺省该字段不阻塞（既有 warnings 路径）", _r.returncode == 0, (_r.stdout or "")[-160:])
    r, h = run_render(base_data)
    check("R5 柱图携带 data-md 数据表（MD 导出输出数值）", r.returncode == 0 and ('data-md="| 类目' in h or "chart_bar" not in json.dumps(base_data)), "")
    def _both(data):
        """同一数据分别以默认与 --strict 渲染，返回 (r_default, r_strict)。"""
        with tempfile.TemporaryDirectory() as td:
            jp = pathlib.Path(td) / "in.json"; hp = pathlib.Path(td) / "out.html"
            jp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            a = subprocess.run([sys.executable, str(RENDER), str(jp), str(SKEL), str(hp)], capture_output=True, text=True, encoding="utf-8", errors="replace", env=utf8_child_env())
            b = subprocess.run([sys.executable, str(RENDER), str(jp), str(SKEL), str(hp), "--strict"], capture_output=True, text=True, encoding="utf-8", errors="replace", env=utf8_child_env())
        return a, b
    # R11：s4（暂缓/零结果）整条无来源只提示、--strict 不阻断；非 s4 未挂来源在 --strict 下仍阻断
    t = copy.deepcopy(base_data); dirs = t["directions"]["items"]
    dirs[0]["state"] = "s4"; dirs[0].pop("basis_sources", None)
    for pt in dirs[0]["points"]: pt.pop("sources", None)
    # v2.3.11 / v2.5.0-P0：--strict 要求 excerpt 与已核实事实 tier；本例只测 s4 豁免，先排除无关警告。
    for i, it in enumerate(t["sources"]["items"]):
        it["excerpt"] = f"来源 E{i+1} 的研究段原文摘录，长度超过三十字，用于隔离 s4 零结果方向的豁免语义。"
        it.setdefault("tier", "first")
    a, b = _both(t)
    t2 = copy.deepcopy(base_data); d2 = t2["directions"]["items"][0]; d2["state"] = "s2"; d2.pop("basis_sources", None)
    for pt in d2["points"]: pt.pop("sources", None)
    a2, b2 = _both(t2)
    check("R11 s4 零结果方向整条无来源：仅提示（§1.5 三要素），--strict 不阻断；s2 同形态 --strict 仍阻断",
          a.returncode == 0 and b.returncode == 0 and "三要素" in (b.stderr or "") and a2.returncode == 0 and b2.returncode != 0,
          f"s4 rc={a.returncode}/{b.returncode} s2 rc={a2.returncode}/{b2.returncode}")
    # R12：契约字段名自查——拼错的可选字段（来源引用会被静默丢弃）与缺 meta.contract_version 默认警告、--strict 阻断
    t = copy.deepcopy(base_data)
    blk = next((b for b in t["overview"]["financial"]["blocks"] if "caption_sources" in b), None)
    if blk is not None: blk["caption_source"] = blk.pop("caption_sources")
    t["meta"].pop("contract_version", None)
    a, b = _both(t)
    check("R12 未知字段（含拼写建议）与缺 contract_version：默认警告、--strict 阻断",
          blk is not None and a.returncode == 0 and "是否应为 caption_sources" in (a.stderr or "")
          and "contract_version" in (a.stderr or "") and b.returncode != 0 and "Traceback" not in (b.stderr or ""),
          (a.stderr or "")[-200:])
    # R13：加宽画布（8 类目×4 序列，W>660）的柱图在桌面 1280px 下也保底 11px（此前被压到约 5px）；默认宽度图不带 --chart-minw-wide
    t = copy.deepcopy(base_data)
    for b in t["overview"]["financial"]["blocks"]:
        if b.get("type") == "chart_bar":
            b["categories"] = [str(2018 + i) for i in range(8)]
            b["series"] = [{"name": f"序列{j}（亿元）", "color": ["blue", "green", "orange", "gray"][j],
                            "values": [round(1234.56 + 37.1 * i - 50 * j, 2) for i in range(8)]} for j in range(4)]
            break
    r13, h13 = run_render(t)
    _, h_def = run_render(base_data)
    st13 = r13.returncode == 0 and "--chart-minw-wide:" in h13 and "--chart-minw-wide:" not in h_def \
        and bool(re.search(r"\.chart-scroll>svg\{min-width:var\(--chart-minw-wide,0\);\}", skel_css))
    g13 = None
    if st13 and chrome:
        probe13 = """<script>window.addEventListener('load',function(){var bad=[];
document.querySelectorAll('svg[role=img]').forEach(function(sv,k){var sc=sv.getBoundingClientRect().width/sv.viewBox.baseVal.width;
sv.querySelectorAll('text').forEach(function(tx){var f=parseFloat(tx.getAttribute('font-size'))*sc;if(f<10.99)bad.push('图'+k+' 字号'+f.toFixed(2));});
var sec=sv.closest('section.page'),sr=sec.getBoundingClientRect(),cs=getComputedStyle(sec),inR=sr.right-parseFloat(cs.paddingRight)-parseFloat(cs.borderRightWidth);
if(sv.parentElement.getBoundingClientRect().right>inR+0.5)bad.push('图'+k+' 越出卡片');});
document.body.setAttribute('data-r13',bad.length?bad.slice(0,4).join(','):'OK');});</script></body>"""
        try:
            g13 = chrome_narrow(chrome, h13.replace("</body>", probe13, 1), "r13", width=1280, height=900)
        except Exception as ex:
            g13 = repr(ex)[:120]
    check("R13 加宽画布柱图桌面 1280px 下文字 ≥11px（静态契约" + ("＋Chrome 实测）" if chrome else "；未找到 Chrome，实测跳过）"),
          st13 and (g13 is None or g13 == "OK"), f"static={st13} geo={g13}")
    # R14：正文搜索命中图内文字时不吞字（此前插入 HTML <mark> 到 SVG <text>，命中的类目/数值从图上消失）；
    # 清除搜索后图文字复原；图表 aria-label 含换行时 MD 导出不被断行
    r14, h14 = run_render(base_data)
    st14 = 'tspan.hit{' in skel_css and 'createElementNS("http://www.w3.org/2000/svg","tspan")' in skel_css
    g14 = None
    if r14.returncode == 0 and chrome and "<svg" in h14:
        probe14 = """<script>window.addEventListener('load',function(){var bad=[];
var tx=document.querySelector('svg[role=img] text[font-size="12.5"]'); if(!tx){document.body.setAttribute('data-r14','无类目文字');return;}
var k=tx.textContent.trim(), w0=tx.getBBox().width; document.getElementById('q').value=k;
document.getElementById('searchform').dispatchEvent(new Event('submit',{cancelable:true}));
if(!(tx.getBBox().width>w0*0.8))bad.push('命中后宽度 '+tx.getBBox().width.toFixed(1)+'/'+w0.toFixed(1));
if(tx.querySelector('mark'))bad.push('SVG 内出现 mark');
document.getElementById('clear').click();
if(tx.querySelector('.hit')||Math.abs(tx.getBBox().width-w0)>0.5)bad.push('清除后未复原');
document.body.setAttribute('data-r14',bad.length?bad.join(','):'OK');});</script></body>"""
        try:
            g14 = chrome_narrow(chrome, h14.replace("</body>", probe14, 1), "r14", width=1280, height=900)
        except Exception as ex:
            g14 = repr(ex)[:120]
    check("R14 搜索命中图内文字不吞字、清除后复原（静态契约" + ("＋Chrome 实测）" if chrome else "；未找到 Chrome，实测跳过）"),
          st14 and (g14 is None or g14 == "OK"), f"static={st14} geo={g14}")
    # R16（可选补丁）：375px 下侧栏导航精简，正文首屏可见（侧栏高度 < 400px，此前约 710px）
    st16 = ".sidenav .sub{display:none;}" in skel_css
    g16 = None
    if chrome and r14.returncode == 0:
        probe16 = """<script>window.addEventListener('load',function(){document.body.setAttribute('data-r16',String(Math.round(document.querySelector('.sidebar').getBoundingClientRect().height)));});</script></body>"""
        try:
            g16 = chrome_narrow(chrome, h14.replace("</body>", probe16, 1), "r16", width=375)
        except Exception as ex:
            g16 = repr(ex)[:80]
    check("R16 窄屏侧栏导航精简、首屏可见正文（静态契约" + ("＋Chrome 实测）" if chrome else "；未找到 Chrome，实测跳过）"),
          st16 and (g16 is None or (g16.isdigit() and int(g16) < 400)), f"static={st16} sidebar_h={g16}")
    # R17：check_urls --user-agent（SEC EDGAR 等对默认 UA 返回 403）：本地服务只对指定 UA 返回 200
    import http.server, threading
    class _UAH(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200 if self.headers.get("User-Agent") == "esr-probe ua@example.invalid" else 403); self.end_headers()
        def log_message(self, *a): pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _UAH); threading.Thread(target=srv.serve_forever, daemon=True).start()
    t = copy.deepcopy(base_data); t["sources"]["items"] = t["sources"]["items"][:1]
    t["sources"]["items"][0]["url"] = f"http://127.0.0.1:{srv.server_address[1]}/edgar"; t["sources"]["items"][0].pop("url2", None)
    with tempfile.TemporaryDirectory() as td:
        jp = pathlib.Path(td) / "u.json"; jp.write_text(json.dumps(t, ensure_ascii=False), encoding="utf-8")
        env = utf8_child_env(); env["NO_PROXY"] = env["no_proxy"] = "127.0.0.1"
        u1 = subprocess.run([sys.executable, str(ROOT / "check_urls.py"), str(jp), "--timeout", "3", "--json"], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
        u2 = subprocess.run([sys.executable, str(ROOT / "check_urls.py"), str(jp), "--timeout", "3", "--json", "--user-agent", "esr-probe ua@example.invalid"], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    srv.shutdown()
    try:
        v1 = json.loads(u1.stdout)["results"][0]["status"]; v2 = json.loads(u2.stdout)["results"][0]["status"]
    except Exception:
        v1 = v2 = None
    check("R17 check_urls --user-agent 生效（默认 UA 403、指定 UA 200）", v1 == 403 and v2 == 200, f"{v1}/{v2} {(u2.stderr or '')[-120:]}")
    with tempfile.TemporaryDirectory() as td:
        jp = pathlib.Path(td) / "empty.json"
        # 本机关闭端口：不出网、立即失败，确保打印至少一行结果
        jp.write_text(json.dumps({"sources": {"items": [{"id": "E1", "url": "http://127.0.0.1:9/"}]}}), encoding="utf-8")
        env = os.environ.copy(); env["PYTHONIOENCODING"] = "gbk"
        rc = subprocess.run([sys.executable, str(ROOT / "check_urls.py"), str(jp), "--timeout", "3"], capture_output=True, env=env)
    err6 = (rc.stderr or b"").decode("utf-8", "replace")
    check("R6 check_urls 在 GBK 输出环境可运行（无 UnicodeEncodeError）", "Traceback" not in err6 and b"E1" in (rc.stdout or b""), err6[-160:])

    # R25：check_urls --recheck 显式降级链（默认关闭，关闭时判定与输出结构和旧版一致）
    import ssl as _ssl
    def _run_cu(urls, extra):
        with tempfile.TemporaryDirectory() as td:
            t = copy.deepcopy(base_data)
            items = []
            for i, u in enumerate(urls):
                it = copy.deepcopy(t["sources"]["items"][0])
                it["id"] = f"E{i+1}"; it["url"] = u; it.pop("url2", None)
                items.append(it)
            t["sources"]["items"] = items
            jp = pathlib.Path(td) / "r.json"; jp.write_text(json.dumps(t, ensure_ascii=False), encoding="utf-8")
            env = utf8_child_env(); env["NO_PROXY"] = env["no_proxy"] = "127.0.0.1"
            p = subprocess.run([sys.executable, str(ROOT / "check_urls.py"), str(jp), "--timeout", "3", "--json"] + extra,
                               capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
        try:
            return json.loads(p.stdout)["results"], p.returncode, ""
        except Exception:
            return None, p.returncode, (p.stderr or "")[-160:]
    class _BrowserH(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            ok = "Chrome/131.0.0.0" in (self.headers.get("User-Agent") or "")
            self.send_response(200 if ok else 403); self.end_headers()
        def log_message(self, *a): pass
    class _200H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200); self.end_headers()
        def log_message(self, *a): pass
    class _404H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(404); self.end_headers()
        def log_message(self, *a): pass
    bsrv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _BrowserH); threading.Thread(target=bsrv.serve_forever, daemon=True).start()
    url_b = f"http://127.0.0.1:{bsrv.server_address[1]}/anti"
    res0, _, e0 = _run_cu([url_b], [])
    res1, _, e1 = _run_cu([url_b], ["--recheck"])
    bsrv.shutdown()
    check("R25a 未开 --recheck：403 仍判 WARN 且无 recheck 字段（旧版行为不变）",
          bool(res0) and res0[0]["verdict"] == "WARN" and "recheck" not in res0[0], e0 or str(res0)[:120])
    check("R25b --recheck：浏览器 UA 级通过判 OK-DEGRADED 并记录 access_path",
          bool(res1) and res1[0]["verdict"] == "OK-DEGRADED" and res1[0].get("access_path") == "browser-ua"
          and res1[0]["recheck"]["path"] == "browser-ua", e1 or str(res1)[:160])
    tsrv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _200H)
    _sctx = _ssl.SSLContext(_ssl.PROTOCOL_TLS_SERVER)
    _sctx.load_cert_chain(str(ROOT / "testdata" / "r25_selfsigned.pem"))
    tsrv.socket = _sctx.wrap_socket(tsrv.socket, server_side=True)
    threading.Thread(target=tsrv.serve_forever, daemon=True).start()
    url_t = f"https://127.0.0.1:{tsrv.server_address[1]}/cert"
    res2, _, e2 = _run_cu([url_t], [])
    res3, _, e3 = _run_cu([url_t], ["--recheck"])
    tsrv.shutdown()
    check("R25c 自签证书：默认严格校验判 FAIL/SSL-CERT（不静默降级）",
          bool(res2) and res2[0]["verdict"] == "FAIL" and "SSL-CERT" in res2[0]["reason"], e2 or str(res2)[:120])
    check("R25d --recheck：忽略证书级通过判 OK-DEGRADED（insecure-ua，路径显式记录）",
          bool(res3) and res3[0]["verdict"] == "OK-DEGRADED" and res3[0].get("access_path") == "insecure-ua", e3 or str(res3)[:160])
    n4srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _404H); threading.Thread(target=n4srv.serve_forever, daemon=True).start()
    url_4 = f"http://127.0.0.1:{n4srv.server_address[1]}/dead"
    res4, rc4, e4 = _run_cu([url_4], ["--recheck"])
    n4srv.shutdown()
    check("R25e 真 404：--recheck 不误捞，判 SUSPECT-DEAD 且退出码 1",
          bool(res4) and res4[0]["verdict"] == "SUSPECT-DEAD" and rc4 == 1, e4 or f"{str(res4)[:100]} rc={rc4}")

    # R28（v2.3.11／v2.3.12）：出处层＋内容层＋状态码层三层防线的机械回归。
    def _run_cu2(items, cards=None):
        with tempfile.TemporaryDirectory() as td:
            td = pathlib.Path(td)
            t = copy.deepcopy(base_data); t["sources"]["items"] = items
            jp = td / "r.json"; jp.write_text(json.dumps(t, ensure_ascii=False), encoding="utf-8")
            cmd = [sys.executable, str(ROOT / "check_urls.py"), str(jp), "--timeout", "3", "--json"]
            if cards is not None:
                (td / "raw").mkdir()
                (td / "raw" / "raw.txt").write_text(
                    "<html><body>考拉悠然正式发布行业模型，原文摘录包含产品与应用场景，&amp; 并说明实际披露时间与主体。</body></html>",
                    encoding="utf-8")
                cp = td / "fact-cards.json"; cp.write_text(json.dumps(cards, ensure_ascii=False), encoding="utf-8")
                cmd += ["--fact-cards", str(cp)]
            env = utf8_child_env(); env["NO_PROXY"] = env["no_proxy"] = "127.0.0.1"
            p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
        try:
            return json.loads(p.stdout), p.returncode, (p.stderr or "")[-200:]
        except Exception:
            return None, p.returncode, ((p.stderr or "") + (p.stdout or ""))[-300:]

    def _src28(url):
        it = copy.deepcopy(base_data["sources"]["items"][0]); it["id"] = "E1"; it["url"] = url; it.pop("url2", None)
        return it

    class _V2311H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/dead":
                self.send_response(404); self.end_headers()
            elif self.path in ("/jump-home", "/jump-article"):
                self.send_response(302); self.send_header("Location", "/" if self.path == "/jump-home" else "/article"); self.end_headers()
            else:
                self.send_response(200); self.end_headers(); self.wfile.write(b"content")
        def log_message(self, *a): pass

    v_srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _V2311H)
    threading.Thread(target=v_srv.serve_forever, daemon=True).start()
    v_base = f"http://127.0.0.1:{v_srv.server_address[1]}"
    ev28 = {"method": "browser-ua", "result": "browser UA returned 200", "date": "2026-12-20"}
    it28 = _src28(v_base + "/dead"); it28["recheck_evidence"] = ev28
    out28, rc28, err28 = _run_cu2([it28])
    check("R28a 404 有完整结构化复核证据：降 WARN、保留原链接、exit 0",
          bool(out28) and out28["results"][0]["verdict"] == "WARN" and rc28 == 0, err28 or str(out28)[:140])
    it28["recheck_evidence"] = dict(ev28, date="2026-02-30")
    out28, rc28, err28 = _run_cu2([it28])
    check("R28b 复核证据日期须真实：2026-02-30 不得绕过 SUSPECT-DEAD",
          bool(out28) and out28["results"][0]["verdict"] == "SUSPECT-DEAD" and rc28 == 1, err28 or str(out28)[:140])
    out28, rc28, err28 = _run_cu2([_src28(v_base + "/jump-home")])
    check("R28c 文章 URL 302 跳站点根路径：SUSPECT-REDIRECT＋exit 1",
          bool(out28) and out28["results"][0]["verdict"] == "SUSPECT-REDIRECT" and rc28 == 1, err28 or str(out28)[:140])
    out28, rc28, err28 = _run_cu2([_src28(v_base + "/jump-article")])
    check("R28d 同域文章页正常跳转不误报：OK＋exit 0",
          bool(out28) and out28["results"][0]["verdict"] == "OK" and rc28 == 0, err28 or str(out28)[:140])
    excerpt28 = "考拉悠然正式发布行业模型，原文摘录包含产品与应用场景，& 并说明实际披露时间与主体。"
    card28 = {"id": "C1", "source_ids": ["E1"], "url": v_base + "/ok", "raw_path": "raw/raw.txt", "excerpt": excerpt28}
    src28 = _src28(v_base + "/ok"); src28["excerpt"] = excerpt28
    out28, rc28, err28 = _run_cu2([src28], [card28])
    check("R28e fact-cards：URL 出处＋raw 存在＋HTML 实体/标签归一后的 excerpt 子串全部通过",
          bool(out28) and out28["fact_check"]["errors"] == [] and rc28 == 0, err28 or str(out28)[:160])
    out28, rc28, err28 = _run_cu2([src28], [dict(card28, url=v_base + "/derived")])
    check("R28f 来源 URL 无卡片出处：FAIL＋exit 1（防凭记忆/模式推导）",
          bool(out28) and any("无底稿出处" in e for e in out28["fact_check"]["errors"]) and rc28 == 1, err28 or str(out28)[:160])
    out28, rc28, err28 = _run_cu2([src28], [dict(card28, excerpt="这句并非归档原文，长度虽然已经超过三十个字，但机械子串校验仍必须拒绝。")])
    check("R28g excerpt 非 raw 原文子串：FAIL＋exit 1",
          bool(out28) and any("不是 raw 归档内容的子串" in e for e in out28["fact_check"]["errors"]) and rc28 == 1, err28 or str(out28)[:160])
    bad_paths28 = ["fact-cards.json", "r.json", "../outside.txt", str(pathlib.Path("raw.txt").resolve()), "raw2/raw.txt"]
    bad_results28 = [_run_cu2([src28], [dict(card28, raw_path=rp)]) for rp in bad_paths28]
    check("R28i raw_path 边界：自引用／report／..／绝对路径／raw2 伪装全部拒绝",
          all(bool(o) and any("raw/ 内的相对路径" in e for e in o["fact_check"]["errors"]) and rc == 1
              for o, rc, _ in bad_results28), str([(rc, (o or {}).get("fact_check")) for o, rc, _ in bad_results28])[:240])
    mismatch28 = copy.deepcopy(src28); mismatch28["excerpt"] = "报告里另行手写的另一段原文，长度虽然超过三十个字，但不是对应事实卡片中的真实摘录。"
    out28, rc28, err28 = _run_cu2([mismatch28], [card28])
    check("R28j report excerpt 与对应卡片不同：FAIL＋exit 1（单一真源闭环）",
          bool(out28) and any("与对应事实卡片不一致" in e for e in out28["fact_check"]["errors"]) and rc28 == 1, err28 or str(out28)[:160])
    normalized28 = copy.deepcopy(src28); normalized28["excerpt"] = excerpt28.replace("原文摘录", "原文\n 摘录").replace("&", "&amp;")
    out28, rc28, err28 = _run_cu2([normalized28], [card28])
    check("R28k report／卡片 excerpt 经空白与 HTML 实体归一后相同：通过",
          bool(out28) and out28["fact_check"]["errors"] == [] and rc28 == 0, err28 or str(out28)[:160])
    out28, rc28, err28 = _run_cu2([src28], [dict(card28, source_ids=None)])
    check("R28l 卡片缺 source_ids 来源关联：FAIL＋exit 1",
          bool(out28) and any("无带 excerpt 的对应底稿卡片" in e for e in out28["fact_check"]["errors"]) and rc28 == 1, err28 or str(out28)[:160])
    missing28 = copy.deepcopy(src28); missing28.pop("excerpt", None)
    out28, rc28, err28 = _run_cu2([missing28], [card28])
    check("R28m report 缺 excerpt 时 fact-cards 门禁同样失败",
          bool(out28) and any("与对应事实卡片不一致" in e for e in out28["fact_check"]["errors"]) and rc28 == 1, err28 or str(out28)[:160])
    v_srv.shutdown(); v_srv.server_close()

    t28 = copy.deepcopy(base_data)
    for it in t28["sources"]["items"]:
        it.pop("excerpt", None)
    r28a, _ = run_render(t28)
    for i, it in enumerate(t28["sources"]["items"]):
        it["excerpt"] = f"这是来源 E{i+1} 在研究段实际读到的原文片段，包含足够长度且用于验证来源内容留痕。"
    r28b, _ = run_render(t28)
    t28["sources"]["items"][0]["excerpt"] = "过短"
    if len(t28["sources"]["items"]) > 1:
        t28["sources"]["items"][1]["excerpt"] = t28["sources"]["items"][1]["caliber"]
    r28c, _ = run_render(t28)
    check("R28h render：全量来源缺 excerpt 警告；补齐后消失；过短/复制 caliber 均警告",
          "缺 excerpt" in (r28a.stderr or "") and "excerpt" not in (r28b.stderr or "")
          and "excerpt 过短" in (r28c.stderr or "")
          and (len(t28["sources"]["items"]) == 1 or "excerpt 与 caliber 重复" in (r28c.stderr or "")),
          (r28a.stderr or "")[-120:] + " / " + (r28b.stderr or "")[-120:] + " / " + (r28c.stderr or "")[-120:])

    # ---- v2.4.0 回归：N1 环境限制标记、--gap-list 警告接通、P3 越位引用封口、sync_excerpts、退出码分级、Py3.8 AST 门禁 ----
    _gr29 = copy.deepcopy(_gr)
    _gr29["overview"]["basic_info"][7] = {
        "label": "组织结构",
        "value_html": "环境限制不可达（企查查 567，2026-12-22）",
        "sources": []}
    _r29a = _run_gap(_ok_gaps, _gr29)
    check("R29a N1 修复：basic_info:<label> 接受「环境限制不可达」标记（解除 §1.8.8 与 §7.3 死锁）",
          _r29a.returncode == 0 and "0 error" in (_r29a.stdout or ""), (_r29a.stdout or "")[-160:])
    # R29b：render.py --gap-list 打印 gap 警告并在 --strict 下阻断交付（孤儿 missing 块）
    _orphan_rep = copy.deepcopy(_gate_rep)
    for _it in _orphan_rep["sources"]["items"]:
        _it["excerpt"] = "这是一段超过三十个字符的真实原文摘录片段，用于隔离测试 render.py --gap-list 的缺口警告行为。"
        _it.setdefault("tier", "first")
    _orphan_rep["overview"]["financial"]["blocks"].append(
        {"type": "missing", "note": "未认领的第二条缺项块用于触发孤儿缺口警告"})
    with tempfile.TemporaryDirectory() as td:
        _r29_w, _rp29_w = _gap_gate(td, _gate_gaps, ["--gap-list", "{G}"], report=_orphan_rep)
        _w_exists = _rp29_w.exists()
    with tempfile.TemporaryDirectory() as td:
        _r29_s, _rp29_s = _gap_gate(td, _gate_gaps, ["--gap-list", "{G}", "--strict"], report=_orphan_rep)
        _s_exists = _rp29_s.exists()
    check("R29b render --gap-list：默认打印 gap 警告、--strict 阻断且不写文件",
          _r29_w.returncode == 0 and _w_exists and "校验警告（gap）" in (_r29_w.stderr or "")
          and _r29_s.returncode != 0 and not _s_exists,
          f"w={_r29_w.returncode}/{_w_exists} s={_r29_s.returncode}/{_s_exists}")

    # R30：P3 产物层引用闭环封口——text_sources / missing.caption_sources / 越位 sources 一律校验期拒绝
    def _add_e99(doc):
        d = copy.deepcopy(doc)
        d["sources"]["items"].append({
            "id": "E99", "entity": "测试主体", "time": "2026-12", "caliber": "测试口径不重复",
            "source": "官网（第一层）", "url": "https://example.com/e99", "url_display": "example.com/e99",
            "fetched": "2026-10-01", "identity": "已核实事实",
            "excerpt": "这是一段超过三十个字符的真实原文摘录片段，用于验证越位引用槽位在校验期被干净拒绝。"
        })
        return d
    _t30a = _add_e99(base_data)
    _t30a["overview"]["financial"]["blocks"].append(
        {"type": "text", "caption": "补充说明", "text_sources": ["E99"],
         "blocks": [{"text_html": "正文", "sources": [_t30a["sources"]["items"][0]["id"]]}]})
    _t30b = _add_e99(base_data)
    _t30b["overview"]["financial"]["blocks"].append(
        {"type": "missing", "note": "缺项说明", "caption_sources": ["E99"]})
    _t30c = _add_e99(base_data)
    _t30c["directions"]["items"][0]["sources"] = ["E99"]
    _r30a, _r30b, _r30c = _co(_t30a), _co(_t30b), _co(_t30c)
    check("R30 P3 越位引用封口：text_sources／missing.caption_sources／越位 directions.sources 全部拒绝",
          all(x.returncode != 0 and "Traceback" not in (x.stderr or "") for x in (_r30a, _r30b, _r30c)),
          f"rc={_r30a.returncode}/{_r30b.returncode}/{_r30c.returncode}")

    # R31：sync_excerpts.py 六项契约回归
    _SYNC = ROOT / "sync_excerpts.py"
    with tempfile.TemporaryDirectory() as td:
        td_p = pathlib.Path(td)
        fc_p, rp_p = td_p / "fc.json", td_p / "rp.json"
        # BOM + E10 字符串不串 E1 + caliber 重复跳过并命中第二张卡 + URL 匹配优先
        fc_payload = [
            {"id": "C0", "source_ids": "E10", "url": "https://a.example/1", "excerpt": "A" * 62},
            {"id": "C1", "source_ids": ["E1"], "url": "https://a.example/1", "excerpt": "同口径文本" + "X" * 55},
            {"id": "C2", "source_ids": ["E1"], "url": "https://other.example/1", "excerpt": "B" * 62},
            {"id": "C3", "source_ids": ["E1"], "url": "https://a.example/1", "excerpt": "C" * 62},
        ]
        rp_payload = {"sources": {"items": [
            {"id": "E1", "url": "https://a.example/1", "caliber": "同口径文本" + "X" * 55}
        ]}}
        fc_p.write_bytes(b"\xef\xbb\xbf" + json.dumps(fc_payload, ensure_ascii=False).encode("utf-8"))
        rp_p.write_text(json.dumps(rp_payload, ensure_ascii=False), encoding="utf-8")
        c_pre = subprocess.run([sys.executable, str(_SYNC), str(fc_p), str(rp_p), "--check"],
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
        c_run = subprocess.run([sys.executable, str(_SYNC), str(fc_p), str(rp_p)],
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
        c_post = subprocess.run([sys.executable, str(_SYNC), str(fc_p), str(rp_p), "--check"],
                                capture_output=True, text=True, encoding="utf-8", errors="replace")
        rp_bytes = rp_p.read_bytes()
        synced_ex = json.loads(rp_bytes.decode("utf-8"))["sources"]["items"][0].get("excerpt", "")
        bad_p = td_p / "bad.json"; bad_p.write_text("123", encoding="utf-8")
        c_bad = subprocess.run([sys.executable, str(_SYNC), str(bad_p), str(rp_p)],
                               capture_output=True, text=True, encoding="utf-8", errors="replace")
        short_fc = td_p / "short.json"
        short_fc.write_text(json.dumps([{"id": "S1", "source_ids": ["E1"], "excerpt": "   不足三十字   "}]), encoding="utf-8")
        c_short = subprocess.run([sys.executable, str(_SYNC), str(short_fc), str(rp_p)],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace")
    check("R31a sync_excerpts：E10 字符串不串 E1、跳过与 caliber 重复卡并按 URL 优选、LF 无 CR 写盘",
          c_run.returncode == 0 and synced_ex == "C" * 62 and "C0" in (c_run.stderr or "") and b"\r\n" not in rp_bytes,
          f"rc={c_run.returncode} ex={synced_ex[:10]} err={(c_run.stderr or '')[-120:]}")
    check("R31b sync_excerpts：--check 同步前 exit 1、同步后 exit 0；strip 后 <30 字 exit 1；畸形容器 exit 2 无 Traceback",
          c_pre.returncode == 1 and c_post.returncode == 0 and c_short.returncode == 1
          and c_bad.returncode == 2 and "Traceback" not in (c_bad.stderr or ""),
          f"pre={c_pre.returncode} post={c_post.returncode} short={c_short.returncode} bad={c_bad.returncode}")
    with tempfile.TemporaryDirectory() as td:
        td_p = pathlib.Path(td)
        fc2_p, rp2_p = td_p / "fc2.json", td_p / "rp2.json"
        fc2_p.write_text(json.dumps([
            {"id": "C1", "source_ids": ["E1"], "url": "https://a.example/1", "excerpt": "合法摘录" + "Y" * 55}
        ], ensure_ascii=False), encoding="utf-8")
        rp2_p.write_text(json.dumps({"sources": {"items": [
            {"id": "E1", "url": "https://a.example/1", "excerpt": "旧摘录"},
            {"id": "E2", "url": "https://b.example/2", "excerpt": "无卡保留"}
        ]}}, ensure_ascii=False), encoding="utf-8")
        before_bytes = rp2_p.read_bytes()
        c_atomic = subprocess.run([sys.executable, str(_SYNC), str(fc2_p), str(rp2_p)],
                                  capture_output=True, text=True, encoding="utf-8", errors="replace")
        after_bytes = rp2_p.read_bytes()
    check("R31c sync_excerpts：部分来源缺卡 exit 1 时全有或全无，原 report.json 字节不变",
          c_atomic.returncode == 1 and before_bytes == after_bytes
          and "Traceback" not in (c_atomic.stderr or ""),
          f"rc={c_atomic.returncode} unchanged={before_bytes == after_bytes}")

    # R32：check_urls 异常路径 exit 2 无 Traceback、纯网络失败 exit 3、双出厂示例五词表合规
    _cu_miss = subprocess.run([sys.executable, str(ROOT / "check_urls.py"), "/nonexistent_esr_path/no.json"],
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
    with tempfile.TemporaryDirectory() as td:
        _net_p = pathlib.Path(td) / "net.json"
        _net_p.write_text(json.dumps({"sources": {"items": [{"id": "E1", "url": "http://127.0.0.1:9/"}]}}), encoding="utf-8")
        _cu_net = subprocess.run([sys.executable, str(ROOT / "check_urls.py"), str(_net_p), "--timeout", "2"],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace")
    check("R32a check_urls：不可读路径 exit 2 无 Traceback；纯网络 FAIL 返回 exit 3（与 SUSPECT exit 1 区分）",
          _cu_miss.returncode == 2 and "Traceback" not in (_cu_miss.stderr or "")
          and _cu_net.returncode == 3,
          f"miss={_cu_miss.returncode} net={_cu_net.returncode}")
    with tempfile.TemporaryDirectory() as td:
        _cu_item_bad = []
        for _payload in ({"sources": {"items": [123]}},
                         {"sources": {"items": [{"url": "https://a.example/1"}]}},
                         {"sources": {"items": [{"id": "E1", "url": 123}]}},
                         {"sources": {"items": [{"id": "E1", "url": "https://a.example/1", "url2": 123}]}}):
            _bi_p = pathlib.Path(td) / "bad_item.json"
            _bi_p.write_text(json.dumps(_payload), encoding="utf-8")
            _bi_r = subprocess.run([sys.executable, str(ROOT / "check_urls.py"), str(_bi_p)],
                                   capture_output=True, text=True, encoding="utf-8", errors="replace")
            if _bi_r.returncode != 2 or "Traceback" in (_bi_r.stderr or ""):
                _cu_item_bad.append(f"rc={_bi_r.returncode} err={(_bi_r.stderr or '')[-80:]}")
    check("R32c check_urls：sources.items 非对象或 id/url/url2 类型畸形统一干净 exit 2 无 Traceback",
          not _cu_item_bad, "; ".join(_cu_item_bad))
    _ALLOWED_ID = {"已核实事实", "来源说法", "推断", "观点", "存疑"}
    _bad_vocab = []
    for _ef in files:
        _ed = json.loads(_ef.read_text(encoding="utf-8"))
        for _sit in _ed.get("sources", {}).get("items", []):
            if _sit.get("identity") not in _ALLOWED_ID:
                _bad_vocab.append(f"{_ef.name}:{_sit.get('id')}={_sit.get('identity')}")
    check("R32b 出厂示例身份词表严格对齐规范 §7.1 五词表", not _bad_vocab, ",".join(_bad_vocab[:5]))

    # R33：Python 3.8 语法与标准库 API 兼容门禁（拦截 PEP 701 语法及 3.9+ 专属标准库方法/模块）
    _py_bad = []
    _PY39_ATTRS = {"removeprefix", "removesuffix", "BooleanOptionalAction", "is_relative_to", "hardlink_to", "orig_argv"}
    _PY39_MODS = {"zoneinfo", "graphlib", "tomllib"}
    for _pyf in sorted(list(ROOT.glob("*.py")) + list((ROOT.parent / "benchmarks").glob("*.py"))):
        try:
            _tree = _ast.parse(_pyf.read_text(encoding="utf-8"), filename=str(_pyf), feature_version=(3, 8))
            for _nd in _ast.walk(_tree):
                if isinstance(_nd, _ast.Attribute) and _nd.attr in _PY39_ATTRS:
                    _py_bad.append(f"{_pyf.name}:{_nd.lineno}:Py3.9+ attr {_nd.attr}")
                elif isinstance(_nd, _ast.Import):
                    for _al in _nd.names:
                        if _al.name.split(".")[0] in _PY39_MODS:
                            _py_bad.append(f"{_pyf.name}:{_nd.lineno}:Py3.9+ mod {_al.name}")
                elif isinstance(_nd, _ast.ImportFrom) and (_nd.module or "").split(".")[0] in _PY39_MODS:
                    _py_bad.append(f"{_pyf.name}:{_nd.lineno}:Py3.9+ mod {_nd.module}")
        except SyntaxError as _se:
            _py_bad.append(f"{_pyf.name}:{_se.lineno}:{_se.msg}")
    check("R33 全仓 Python 脚本通过 Python 3.8 AST 语法与标准库 API 兼容门禁", not _py_bad, "; ".join(_py_bad))

    # R34（v2.4.1 P0-1）：身份五词表门禁＋--strict 模板占位与空正文门禁
    def _clean_strict_base():
        t_clean = copy.deepcopy(base_data)
        for _idx, _sit in enumerate(t_clean["sources"]["items"]):
            _sit["excerpt"] = "真实研究原文摘录片段，长度超过三十个字符且不与口径说明重复，编号 " + str(_idx)
            _sit.setdefault("tier", "first")
        return t_clean

    _t_bad_id = _clean_strict_base()
    _t_bad_id["sources"]["items"][0]["identity"] = "随便写的身份"
    _r34_bad_ns, _r34_bad_st = _both(_t_bad_id)
    _t_leg_id = _clean_strict_base()
    _t_leg_id["sources"]["items"][0]["identity"] = "企业事实"
    _r34_leg_ns, _r34_leg_st = _both(_t_leg_id)
    check("R34a 身份词表门禁：非法值与旧称默认告警（旧称带迁移提示）、--strict 均阻断",
          _r34_bad_ns.returncode == 0 and "不在规范 §7.1 词表" in (_r34_bad_ns.stderr or "")
          and _r34_bad_st.returncode != 0
          and _r34_leg_ns.returncode == 0 and "请改用 '已核实事实'" in (_r34_leg_ns.stderr or "")
          and _r34_leg_st.returncode != 0,
          f"bad={_r34_bad_ns.returncode}/{_r34_bad_st.returncode} leg={_r34_leg_ns.returncode}/{_r34_leg_st.returncode}")

    _t_skel = json.loads((ROOT.parent / "templates" / "report-skeleton.json").read_text(encoding="utf-8"))
    _t_skel["directions"]["items"][0]["basis_sources"] = ["E1"]
    _t_skel["directions"]["items"][0]["points"][0]["sources"] = ["E1"]
    _, _r34_skel_st = _both(_t_skel)
    _t_empty_prose = _clean_strict_base()
    _t_empty_prose["overview"]["business"]["outline_items"][0]["lead"] = ""  # 可选段内领起允许为空
    _, _r34_opt_lead = _both(_t_empty_prose)
    _t_empty_prose["directions"]["items"][0]["basis"] = "   "
    _, _r34_empty_st = _both(_t_empty_prose)
    check("R34b --strict 模板占位与必填正文非空门禁：空骨架与空白 basis 阻断，可选段内 lead 空串不误拦",
          _r34_skel_st.returncode != 0 and "模板占位未替换" in (_r34_skel_st.stderr or "")
          and "必填正文为空" in (_r34_skel_st.stderr or "")
          and _r34_opt_lead.returncode == 0
          and _r34_empty_st.returncode != 0 and "$.directions.items[0].basis" in (_r34_empty_st.stderr or ""),
          f"skel={_r34_skel_st.returncode} opt={_r34_opt_lead.returncode} empty={_r34_empty_st.returncode}")

    # R34c：business.chain.label 非字符串置换干净拒绝（fuzz seed 1 case 295 回归锁）
    _ch_bad = []
    for _f in files:
        _doc0 = json.loads(_f.read_text(encoding="utf-8"))
        if not _doc0["overview"]["business"]["chain"]:
            continue
        for _bad_val in (True, 123, ["x"], {"a": 1}):
            _doc = json.loads(json.dumps(_doc0, ensure_ascii=False))
            _doc["overview"]["business"]["chain"][0]["label"] = _bad_val
            _rr, _hh, _raw = run_render(_doc, return_raw=True)
            if (_rr.returncode == 0 or "Traceback" in (_rr.stderr or "") or _raw
                    or "label 非字符串" not in (_rr.stderr or "")):
                _ch_bad.append(f"{_f.name}:{_bad_val!r}->rc={_rr.returncode},raw={len(_raw)}")
        break
    check("R34c business.chain.label 非字符串置换：干净校验失败不落盘、无 Traceback（fuzz seed 1 case 295 锁）",
          not _ch_bad, "; ".join(_ch_bad))

    # R35（v2.4.1 P0-2）：精确下标/期望值报错、财务块按 type 错位字段提示、结构错误同轮合并暴露
    _t_seq = _clean_strict_base()
    _t_seq["overview"]["basic_info"][3]["label"] = "注册地/经营地"
    _t_seq["mechanisms"]["items"][0]["rows"][6]["th"] = "关联的IT能力"
    _r35_seq, _ = run_render(_t_seq)
    _seq_err = _r35_seq.stderr or ""
    check("R35a 固定序列报错精确到下标、实际值与期望值（basic_info 全角斜杠／mechanisms 空格）",
          _r35_seq.returncode != 0
          and "basic_info[3].label" in _seq_err and "'注册地／经营地'" in _seq_err
          and "rows[6].th" in _seq_err and "'关联的 IT 能力'" in _seq_err,
          _seq_err[-200:])

    _t_fin_key = _clean_strict_base()
    _cb_blk = next((b for b in _t_fin_key["overview"]["financial"]["blocks"] if b.get("type") == "chart_bar"), None)
    if _cb_blk is None:
        _cb_blk = {"type": "chart_bar", "caption": "图9｜测试", "categories": ["2024"], "series": [{"name": "营收", "values": [1.0]}]}
        _t_fin_key["overview"]["financial"]["blocks"].append(_cb_blk)
    _cb_blk["note"] = "误写成 note 的柱图注释"
    _r35_fk_ns, _r35_fk_st = _both(_t_fin_key)
    check("R35b 财务块按 type 专属字段自查：chart_bar 误写 note 提示 chart_note 且 --strict 阻断",
          _r35_fk_ns.returncode == 0 and "是否应为 chart_note" in (_r35_fk_ns.stderr or "")
          and _r35_fk_st.returncode != 0,
          (_r35_fk_ns.stderr or "")[-180:])

    _t_multi = copy.deepcopy(_t_fin_key)
    _t_multi["overview"]["basic_info"][0].pop("sources", None)       # 结构缺失
    _t_multi["signals"]["key"][0]["sections"][0]["text_html"] += "[E1]"  # 手写引用
    _t_multi["mechanisms"]["items"][0]["rows"][6]["th"] = "关联的IT能力"  # 序列失配
    _r35_m, _ = run_render(_t_multi)
    _m_err = _r35_m.stderr or ""
    check("R35c 单轮合并暴露错误：结构缺失＋手写引用＋七行失配＋财务块错位字段同轮报出且无 Traceback",
          _r35_m.returncode != 0 and "Traceback" not in _m_err
          and "basic_info[0] 缺字段 sources" in _m_err
          and "手写纯文本引用" in _m_err
          and "rows[6].th" in _m_err
          and "是否应为 chart_note" in _m_err,
          _m_err[-240:])

    # R36（v2.5.0-P0）：跨平台编码免疫、禁网退出码归一、回源实页比对、防偷懒硬门禁与跨平台冒烟
    with tempfile.TemporaryDirectory() as td:
        td_p = pathlib.Path(td)
        # R36a: gap_lib UTF-8 BOM 容错 + basic_info 未认领缺口行告警（--strict 阻断）
        _bom_gp = td_p / "bom-gap.json"
        _bom_gp.write_text(json.dumps([
            {"id": "G1", "item": "财务", "reason": "非上市不披露", "impact": "收窄", "carrier": "financial.blocks[0]"}
        ], ensure_ascii=False), encoding="utf-8-sig")
        _bi_rep = copy.deepcopy(base_data)
        _bi_rep["overview"]["financial"]["blocks"] = [{"type": "missing", "note": "未公开披露"}]
        _bi_rep["overview"]["basic_info"][6]["value_html"] = "未公开披露"
        _bi_rp = td_p / "bi-rep.json"
        _bi_rp.write_text(json.dumps(_bi_rep, ensure_ascii=False), encoding="utf-8")
        _r36a_ns = subprocess.run([sys.executable, str(ROOT / "gap_fidelity_check.py"), str(_bom_gp), str(_bi_rp)],
                                  capture_output=True, text=True, encoding="utf-8", errors="replace")
        _r36a_st = subprocess.run([sys.executable, str(ROOT / "gap_fidelity_check.py"), str(_bom_gp), str(_bi_rp), "--strict"],
                                  capture_output=True, text=True, encoding="utf-8", errors="replace")
    check("R36a gap_lib：UTF-8 BOM 合法解析；basic_info 未认领缺口行默认警告、--strict 阻断",
          _r36a_ns.returncode == 0 and "basic_info:员工规模" in (_r36a_ns.stdout or "")
          and _r36a_st.returncode != 0,
          f"ns={_r36a_ns.returncode} st={_r36a_st.returncode} out={(_r36a_ns.stdout or '')[-160:]}")

    with tempfile.TemporaryDirectory() as td:
        td_p = pathlib.Path(td); (td_p / "raw").mkdir()
        _txt36 = "公司2025年营业收入为10亿元，同比增长12%，主要来自工业自动化设备销售业务板块。"
        _cases36 = [
            ("gbk.html", _txt36.encode("gbk"), _txt36),
            ("u16.txt", _txt36.encode("utf-16"), _txt36),
            ("md.md", _txt36.replace("10亿元", "**10亿元**").replace("工业自动化设备", "[工业自动化设备](https://e.com/p)").encode("utf-8"),
             _txt36.replace("，", ",")),
        ]
        _off_ok = True
        _off_msg = ""
        for _fn, _rawb, _ex36 in _cases36:
            (td_p / "raw" / _fn).write_bytes(_rawb)
            _fc36 = td_p / "fc.json"; _rp36 = td_p / "rp.json"
            _fc36.write_text(json.dumps([{"id": "C1", "source_ids": ["E1"], "url": "https://a.example/1",
                                          "excerpt": _ex36, "raw_path": "raw/" + _fn}], ensure_ascii=False), encoding="utf-8")
            _rp36.write_text(json.dumps({"sources": {"items": [
                {"id": "E1", "url": "https://a.example/1", "excerpt": _ex36}
            ]}}, ensure_ascii=False), encoding="utf-8")
            _ro = subprocess.run([sys.executable, str(ROOT / "check_urls.py"), str(_rp36),
                                  "--fact-cards", str(_fc36), "--offline"],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace")
            if _ro.returncode != 0:
                _off_ok = False; _off_msg = f"{_fn}: rc={_ro.returncode} {(_ro.stdout + _ro.stderr)[-120:]}"
                break
    check("R36b check_urls --offline：GBK／UTF-16／Markdown 行内标记／全半角标点 NFKC 子串匹配全通过",
          _off_ok, _off_msg)

    with tempfile.TemporaryDirectory() as td:
        td_p = pathlib.Path(td)
        _cp_rp = td_p / "net.json"
        _cp_rp.write_text(json.dumps({"sources": {"items": [{"id": "E1", "url": "http://127.0.0.1:9/"}]}}), encoding="utf-8")
        _cp_env = os.environ.copy(); _cp_env["PYTHONUTF8"] = "0"; _cp_env["PYTHONIOENCODING"] = "cp1252"
        _r_cp = subprocess.run([sys.executable, str(ROOT / "check_urls.py"), str(_cp_rp), "--timeout", "1"],
                               capture_output=True, env=_cp_env)
        _cp_err = (_r_cp.stderr or b"").decode("utf-8", "replace")
        # 进程内打桩验证全量 TIMEOUT/TLS-EOF 退出码为 3、软 404 判 SUSPECT-SOFT404
        _stub_code = "\n".join([
            "import sys, socket, ssl, io, contextlib, urllib.error",
            f"sys.path.insert(0, {str(ROOT)!r})",
            "import check_urls",
            "assert check_urls.classify({'status': 200, 'redirect': False, 'soft_404': True}) == 'SUSPECT-SOFT404'",
            "codes = []",
            "for exc in (urllib.error.URLError(socket.timeout('timed out')), urllib.error.URLError(ssl.SSLError('EOF occurred'))):",
            "    def _boom(*a, _e=exc, **k): raise _e",
            "    check_urls.urllib.request.urlopen = _boom",
            f"    sys.argv = ['check_urls.py', {str(_cp_rp)!r}, '--recheck']",
            "    buf = io.StringIO()",
            "    try:",
            "        with contextlib.redirect_stdout(buf): check_urls.main()",
            "    except SystemExit as e:",
            "        codes.append((e.code, 'ENV-ZERO-ONLINE-VERIFIED' in buf.getvalue()))",
            "assert codes == [(3, True), (3, True)], codes",
        ])
        _r_st3 = subprocess.run([sys.executable, "-c", _stub_code], capture_output=True, text=True, encoding="utf-8", errors="replace")
    check("R36c check_urls：cp1252 控制台无 UnicodeEncodeError；全量 TIMEOUT/TLS-EOF 返 exit 3；软 404 判 SUSPECT-SOFT404",
          "Traceback" not in _cp_err and _r_st3.returncode == 0,
          (_cp_err + " " + (_r_st3.stderr or ""))[-180:])

    # R36d: --strict 反偷懒三件套（省略 tier、s1 无一手/已核实事实、全篇无来源 s4）
    _t36_notier = _clean_strict_base()
    _t36_notier["sources"]["items"][0].pop("tier", None)
    _t36_notier["sources"]["items"][0]["identity"] = "已核实事实"
    _, _r36_nt = _both(_t36_notier)

    _t36_s1weak = _clean_strict_base()
    for _sit in _t36_s1weak["sources"]["items"]:
        _sit["tier"] = "second"; _sit["identity"] = "来源说法"
    _t36_s1weak["directions"]["items"][0]["state"] = "s1"
    _, _r36_s1 = _both(_t36_s1weak)

    _t36_alls4 = _clean_strict_base()
    _t36_alls4["directions"]["items"] = [{
        "id": "dir1", "state": "s4", "title": "D1｜暂缓",
        "basis": "公开资料有限，暂缓跟进。",
        "points": [
            {"label": "说明", "text_html": "暂缓说明正文内容。"},
            {"label": "改变条件", "text_html": "出现新公开披露时重启核查。"},
        ]
    }]
    _, _r36_s4 = _both(_t36_alls4)
    check("R36d --strict 反偷懒门禁：已核实事实缺 tier、s1 无一手/已核实支撑、全篇无来源 s4 均阻断",
          _r36_nt.returncode != 0 and "缺 tier" in (_r36_nt.stderr or "")
          and _r36_s1.returncode != 0 and "s1 优先跟进" in (_r36_s1.stderr or "")
          and _r36_s4.returncode != 0 and "全部方向均为无来源 s4" in (_r36_s4.stderr or ""),
          f"nt={_r36_nt.returncode} s1={_r36_s1.returncode} s4={_r36_s4.returncode}")

    # R36e: render.py --smoke 跨平台冒烟测试
    with tempfile.TemporaryDirectory() as td:
        td_p = pathlib.Path(td)
        _ok_html = td_p / "ok.html"
        _ok_html.write_bytes((ROOT.parent / "samples" / "ginlong-solis_2026-12-23.html").read_bytes().replace(b"\r\n", b"\n"))
        _bad_html = td_p / "bad.html"
        _bad_html.write_bytes(b"<html><body>{{BODY}}</body></html>")
        _sm_ok = subprocess.run([sys.executable, str(RENDER), "--smoke", str(_ok_html)],
                                capture_output=True, text=True, encoding="utf-8", errors="replace")
        _sm_bad = subprocess.run([sys.executable, str(RENDER), "--smoke", str(_bad_html)],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace")
    check("R36e render.py --smoke：合规 HTML 返回 SMOKE-OK(exit 0)，残余令牌返回 SMOKE-FAIL(exit 1)",
          _sm_ok.returncode == 0 and "SMOKE-OK:" in (_sm_ok.stdout or "")
          and _sm_bad.returncode == 1 and "SMOKE-FAIL:" in (_sm_bad.stderr or ""),
          f"ok={_sm_ok.returncode} bad={_sm_bad.returncode}")

    # R36f: check_urls 回源实页比对（MATCH/MISMATCH）与 404 假镜像 URL 拒绝降级（打桩不依赖端口监听）
    with tempfile.TemporaryDirectory() as td:
        td_p = pathlib.Path(td)
        _r36f_rp = td_p / "r36f.json"
        _real_ex = "示例科技有限公司 2025 年实现营业收入 12.8 亿元，同比增长 18.5%，核心业务保持稳健扩张。"
        _fake_ex = "这是完全编造的一段话，网页正文中从未出现过任何相关字样，用于测试回源实页失配检测。"
        _r36f_rp.write_text(json.dumps({"sources": {"items": [
            {"id": "E1", "url": "https://ok.example/match", "excerpt": _real_ex},
            {"id": "E2", "url": "https://ok.example/mismatch", "excerpt": _fake_ex},
            {"id": "E3", "url": "https://dead.example/404", "excerpt": _real_ex,
             "recheck_evidence": {"method": "mirror", "result": "https://nowhere.invalid/x", "date": "2026-12-24"}},
        ]}}, ensure_ascii=False), encoding="utf-8")
        _stub_f = "\n".join([
            "import sys, json, io, contextlib, urllib.error, socket",
            f"sys.path.insert(0, {str(ROOT)!r})",
            "import check_urls",
            f"body = ('<html><head><title>公告</title></head><body>' + {_real_ex!r} + ' 补充经营说明' * 20 + '</body></html>').encode('utf-8')",
            "class FakeResp:",
            "    def __init__(self, u, b):",
            "        self.status = 200; self._u = u; self._b = b",
            "        self.headers = {'Content-Type': 'text/html; charset=utf-8'}",
            "    def geturl(self): return self._u",
            "    def read(self, n=-1): return self._b[:n] if n > 0 else self._b",
            "    def __enter__(self): return self",
            "    def __exit__(self, *a): return False",
            "def fake_open(req, timeout=12, context=None):",
            "    u = req.full_url",
            "    if 'dead.example' in u: raise urllib.error.HTTPError(u, 404, 'Not Found', {}, None)",
            "    if 'nowhere.invalid' in u: raise urllib.error.URLError(socket.gaierror(-2, 'NXDOMAIN'))",
            "    return FakeResp(u, body)",
            "check_urls.urllib.request.urlopen = fake_open",
            f"sys.argv = ['check_urls.py', {str(_r36f_rp)!r}, '--json']",
            "buf = io.StringIO()",
            "rc = 0",
            "try:",
            "    with contextlib.redirect_stdout(buf): check_urls.main()",
            "except SystemExit as e:",
            "    rc = e.code",
            "out = json.loads(buf.getvalue())",
            "rm = {x['id']: x for x in out['results']}",
            "assert rc == 1 and rm['E1']['content_check'] == 'MATCH' and rm['E2']['content_check'] == 'MISMATCH' "
            "and rm['E3']['verdict'] == 'SUSPECT-DEAD' and '拒绝降级' in rm['E3']['reason'], (rc, rm)",
        ])
        _r_36f = subprocess.run([sys.executable, "-c", _stub_f], capture_output=True, text=True, encoding="utf-8", errors="replace")
    check("R36f check_urls：在线回源比对区分 MATCH/MISMATCH；404 附假镜像 URL 实测不可达时拒绝降级（H3）",
          _r_36f.returncode == 0, (_r_36f.stderr or _r_36f.stdout or "")[-200:])

    # ---- R37（v2.5.2）：points 标签组合硬锁、三层文风门禁与 REVIEW: 分离、s1 谓词收紧、日历/未来日期、多语种摘录、折叠摘录与安全脱敏门禁 ----
    _t37_bad_lbl = _clean_strict_base()
    _t37_bad_lbl["directions"]["items"][0]["points"][0]["label"] = "自造标签"
    _r37_lbl, _ = run_render(_t37_bad_lbl)
    _t37_empty_pts = _clean_strict_base()
    _t37_empty_pts["directions"]["items"][0]["points"] = []
    _r37_epts, _ = run_render(_t37_empty_pts)
    _t37_no_chg = _clean_strict_base()
    _t37_no_chg["directions"]["items"][0]["state"] = "s2"
    _t37_no_chg["directions"]["items"][0]["points"] = [
        {"label": "怎么跟进", "text_html": "核查公开年报分部表。", "sources": [_t37_no_chg["sources"]["items"][0]["id"]]}
    ]
    _r37_nc_ns, _r37_nc_st = _both(_t37_no_chg)
    _t37_s4_ok = _clean_strict_base()
    _eid0 = _t37_s4_ok["sources"]["items"][0]["id"]
    _t37_s4_ok["directions"]["items"][-1] = {
        "id": "dir_s4_ok", "state": "s4", "title": "D9｜暂缓项",
        "basis": "依据：年报已明确该业务收缩转出，列为暂缓。", "basis_sources": [_eid0],
        "points": [
            {"label": "说明", "text_html": "现有证据排除近期新建需求。", "sources": [_eid0]},
            {"label": "改变条件", "text_html": "仅当定期报告披露重启扩张时上调。", "sources": [_eid0]},
        ],
    }
    _, _r37_s4ok_st = _both(_t37_s4_ok)
    check("R37a points.label 四词硬锁与组合门禁：越界标签/空 points 拒绝，--strict 强制 s1–s3 双标签与 s4 说明+改变条件",
          _r37_lbl.returncode != 0 and "不在契约四词内" in (_r37_lbl.stderr or "")
          and _r37_epts.returncode != 0 and "points 不能为空" in (_r37_epts.stderr or "")
          and _r37_nc_ns.returncode == 0 and _r37_nc_st.returncode != 0 and "改变条件" in (_r37_nc_st.stderr or "")
          and _r37_s4ok_st.returncode == 0,
          f"lbl={_r37_lbl.returncode} epts={_r37_epts.returncode} nc={_r37_nc_ns.returncode}/{_r37_nc_st.returncode} s4ok={_r37_s4ok_st.returncode}")

    # R37b：三层文风门禁（L2 左右互搏 --strict 阻断＋归因豁免零误伤；L3 推进框架语输出独立 REVIEW: 且 exit 0）
    _t37_l2 = _clean_strict_base()
    _t37_l2["directions"]["items"][0]["points"][0]["text_html"] = "预计半年内启动服务器扩容采购。本结论未经官方核实，不代表实际采购。"
    _r37_l2_ns, _r37_l2_st = _both(_t37_l2)
    _t37_attr = _clean_strict_base()
    _t37_attr["directions"]["items"][0]["points"][0]["text_html"] = "据公司公告披露，预计半年内启动产线设备采购；该披露未经第三方审计核实，不代表实际采购完成。"
    _t37_attr["mechanisms"]["items"][0]["rows"][0]["td_html"] = "2025 下半年切入储能新业务交付。"
    _, _r37_attr_st = _both(_t37_attr)
    _t37_l3 = _clean_strict_base()
    _t37_l3["directions"]["items"][0]["points"][0]["text_html"] = "建议从未来工厂话题切入，核查公开招采进展。"
    _, _r37_l3_st = _both(_t37_l3)
    check("R37b 三层文风门禁：左右互搏 --strict 硬阻断、有归因及 3.0 业务切入零误伤、推进框架语输出 REVIEW: 且 exit 0",
          _r37_l2_ns.returncode == 0 and "左右互搏" in (_r37_l2_ns.stderr or "")
          and _r37_l2_st.returncode != 0
          and _r37_attr_st.returncode == 0 and "左右互搏" not in (_r37_attr_st.stderr or "")
          and _r37_l3_st.returncode == 0 and "REVIEW:" in (_r37_l3_st.stderr or "")
          and "校验警告" not in (_r37_l3_st.stderr or ""),
          f"l2={_r37_l2_ns.returncode}/{_r37_l2_st.returncode} attr={_r37_attr_st.returncode} l3={_r37_l3_st.returncode} err={(_r37_l3_st.stderr or '')[-160:]}")

    # R37c：s1 谓词收紧（拦截 tier=first ∧ identity=存疑；放行 tier=first ∧ 来源说法；主体名缺失给 REVIEW:）
    _t37_s1_sus = _clean_strict_base()
    for _sit in _t37_s1_sus["sources"]["items"]:
        _sit["tier"] = "first"; _sit["identity"] = "存疑"
    _t37_s1_sus["directions"]["items"][0]["state"] = "s1"
    _, _r37_sus_st = _both(_t37_s1_sus)
    _t37_s1_claim = _clean_strict_base()
    for _sit in _t37_s1_claim["sources"]["items"]:
        _sit["tier"] = "first"; _sit["identity"] = "来源说法"
        _sit["entity"] = "无关第三方机构"; _sit["caliber"] = "行业宏观统计"; _sit["excerpt"] = "这是一段完全不包含目标企业名称或简称的三十字以上宏观行业统计原文摘录片段。"
    _t37_s1_claim["directions"]["items"][0]["state"] = "s1"
    _, _r37_claim_st = _both(_t37_s1_claim)
    check("R37c s1 谓词收紧：阻断 tier=first∧存疑，放行 tier=first∧来源说法并在无主体名时输出 REVIEW:",
          _r37_sus_st.returncode != 0 and "存疑/推断/观点不满足" in (_r37_sus_st.stderr or "")
          and _r37_claim_st.returncode == 0 and "REVIEW:" in (_r37_claim_st.stderr or "")
          and "未出现目标主体名" in (_r37_claim_st.stderr or ""),
          f"sus={_r37_sus_st.returncode} claim={_r37_claim_st.returncode}")

    # R37d：日历合法性与未来日期门禁（拦截 2026-02-30、未来 anchor/fetched、纯事件 time>anchor；跳过「读取」；fetched>anchor 给 REVIEW:）
    import datetime as _dt
    _fut_d = (_dt.date.today() + _dt.timedelta(days=30)).isoformat()
    _t37_cal = _clean_strict_base(); _t37_cal["meta"]["anchor_date"] = "2026-02-30"
    _, _r37_cal_st = _both(_t37_cal)
    _t37_fut = _clean_strict_base(); _t37_fut["meta"]["anchor_date"] = _fut_d
    _, _r37_fut_st = _both(_t37_fut)
    _t37_tm = _clean_strict_base(); _t37_tm["meta"]["anchor_date"] = "2026-06-01"
    for _sit in _t37_tm["sources"]["items"]:
        _sit["fetched"] = "2026-06-01"; _sit["time"] = "2026-05"
    _t37_tm["sources"]["items"][0]["time"] = "2026-08-15"
    _, _r37_tm_st = _both(_t37_tm)
    _t37_read = _clean_strict_base(); _t37_read["meta"]["anchor_date"] = "2026-06-01"
    for _sit in _t37_read["sources"]["items"]:
        _sit["fetched"] = "2026-06-10"; _sit["time"] = "2026-06-10 读取"
    _, _r37_read_st = _both(_t37_read)
    check("R37d 日历与未来日期门禁：非法日历/未来日期/time>anchor 阻断，「读取」豁免且锚点后补抓 fetched 给 REVIEW:",
          _r37_cal_st.returncode != 0 and _r37_fut_st.returncode != 0 and _r37_tm_st.returncode != 0
          and _r37_read_st.returncode == 0 and "REVIEW:" in (_r37_read_st.stderr or "")
          and "晚于锚点日期" in (_r37_read_st.stderr or ""),
          f"cal={_r37_cal_st.returncode} fut={_r37_fut_st.returncode} tm={_r37_tm_st.returncode} read={_r37_read_st.returncode}")

    # R37e：多语种摘录长度统一门禁（gap_lib / render / sync_excerpts / check_urls 共用）
    sys.path.insert(0, str(ROOT))
    import gap_lib as _gl, check_urls as _cu_mod
    _en_short = "The company reported strong revenue."  # 36 chars, <60 English words
    _en_long = "The company reported audited annual revenue of USD 420 million in fiscal year 2025."
    _pad_short = "短摘录" + (" " * 40)
    _cjk_num = "2025年营收22,329.46万元，净利润270.45万元，资产37,905.53万元。"
    _gl_ok = (not _gl.excerpt_length_ok(_en_short)[0]
              and not _gl.excerpt_length_ok(_pad_short)[0]
              and _gl.excerpt_length_ok(_en_long)[0]
              and _gl.excerpt_length_ok(_cjk_num)[0])
    with tempfile.TemporaryDirectory() as td:
        td_p = pathlib.Path(td)
        _fc_e = td_p / "fce.json"; _rp_e = td_p / "rpe.json"
        _fc_e.write_text(json.dumps([{"id": "C1", "source_ids": ["E1"], "url": "https://a.example/1", "excerpt": _en_short}]), encoding="utf-8")
        _rp_e.write_text(json.dumps({"sources": {"items": [{"id": "E1", "url": "https://a.example/1"}]}}), encoding="utf-8")
        _se_en = subprocess.run([sys.executable, str(_SYNC), str(_fc_e), str(_rp_e)],
                                capture_output=True, text=True, encoding="utf-8", errors="replace")
    check("R37e 多语种摘录长度统一门禁：拒绝 36 字符英文短句与空白填充，放行 ≥60 字符英文与含数字中文财务摘录",
          _gl_ok and _se_en.returncode == 1, f"gl={_gl_ok} sync_rc={_se_en.returncode}")

    # R37f：5.0 <details class="src-excerpt"> 折叠渲染、摘录含花括号过 --smoke、check_urls 拒绝 file:// 协议及套件 --help
    _t37_det = _clean_strict_base()
    _t37_det["sources"]["items"][0]["excerpt"] = 'JSON API 原文片段：{"model": "BWM", "open_source": true, "score": 70.42}，长度满足三十字要求。'
    with tempfile.TemporaryDirectory() as td:
        _det_hp = pathlib.Path(td) / "det.html"
        _det_jp = pathlib.Path(td) / "det.json"
        _det_jp.write_text(json.dumps(_t37_det, ensure_ascii=False), encoding="utf-8")
        _r_det = subprocess.run([sys.executable, str(RENDER), "--no-gap-list", "--strict", str(_det_jp), str(SKEL), str(_det_hp)],
                                capture_output=True, text=True, encoding="utf-8", errors="replace", env=utf8_child_env())
        _r_smk = subprocess.run([sys.executable, str(RENDER), "--smoke", str(_det_hp)],
                                capture_output=True, text=True, encoding="utf-8", errors="replace", env=utf8_child_env())
        _det_txt = _det_hp.read_text(encoding="utf-8") if _det_hp.exists() else ""
    _f_res = _cu_mod.fetch("file:///etc/hosts", 2)
    _r_hlp = subprocess.run([sys.executable, str(pathlib.Path(__file__).resolve()), "--help"],
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
    _t37_fz = copy.deepcopy(base_data)
    _t37_fz["meta"]["company_short"] = [["嵌套列表"]]
    _r_fz, _ = run_render(_t37_fz)
    check("R37f 5.0 折叠摘录渲染与安全加固：<details> 含花括号过 --smoke、check_urls 拦 file://、test_renderer --help 及 meta.company_short 嵌套防崩",
          _r_det.returncode == 0 and '<details class="src-excerpt">' in _det_txt
          and _r_smk.returncode == 0 and _f_res[0] == "FAIL" and _f_res[2] == "UNSUPPORTED-SCHEME"
          and _r_hlp.returncode == 0 and "baselines" in (_r_hlp.stdout or "")
          and _r_fz.returncode != 0 and "Traceback" not in (_r_fz.stderr or ""),
          f"det={_r_det.returncode} smk={_r_smk.returncode} scheme={_f_res[:3]} hlp={_r_hlp.returncode} fz={_r_fz.returncode}")

    # R37g：公开仓安全与脱敏门禁（扫描 API 密钥前缀、本机绝对路径与脱敏词哈希集，词表不落明文）
    _REPO_ROOT = ROOT.parent
    _SECRET_RE = re.compile(
        r"(?:sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}"
        r"|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z\-_]{35}|-----BEGIN [A-Z ]*PRIVATE KEY-----"
        r"|(?<![A-Za-z0-9._-])/(?:Users|home)/[A-Za-z0-9._-]+/"
        r"|[A-Za-z]:[\\/]Users[\\/][A-Za-z0-9._-]+)"
    )
    _FORBIDDEN_SHA24 = {
        "38203b1d939bccb63d55ffea",
        "be321774609064284f5b7f50",
        "9d9e3d246769214f04818cdb",
        "576386c99d0dcec42627d7bb",
        "ef7a76d8ebdb179aede557f3",
        "2ad033adb5d0a3e5c6180fe9",
        "318e7c065c67bd28dd0decae",
    }
    _sec_hits = []
    for _fp in sorted(_REPO_ROOT.rglob("*")):
        if not _fp.is_file() or ".git" in _fp.parts or "__pycache__" in _fp.parts:
            continue
        _rel = _fp.relative_to(_REPO_ROOT).as_posix()
        _ftxt = _fp.read_text(encoding="utf-8", errors="ignore")
        for _sm in _SECRET_RE.finditer(_ftxt):
            if _rel == "renderer/testdata/r25_selfsigned.pem" and "PRIVATE KEY" in _sm.group(0):
                continue
            _sec_hits.append(f"{_rel}:secret/path")
            break
        _cands = set()
        for _cm in re.finditer(r"[\u4e00-\u9fff]{2,}", _ftxt):
            _cs = _cm.group(0)
            for _L in range(2, 9):
                for _ci in range(len(_cs) - _L + 1):
                    _cands.add(_cs[_ci:_ci + _L])
        for _am in re.finditer(r"[A-Za-z]{4,24}", _ftxt):
            _cands.add(_am.group(0).lower())
        for _pm in re.finditer(r"_[A-Za-z0-9_/\.\-\u4e00-\u9fff]{6,24}", _ftxt):
            _ps = _pm.group(0)
            _cands.add(_ps)
            for _L in (15, 19):
                if len(_ps) >= _L:
                    _cands.add(_ps[:_L])
        for _cd in _cands:
            if _hashlib.sha256(_cd.encode("utf-8")).hexdigest()[:24] in _FORBIDDEN_SHA24:
                _sec_hits.append(f"{_rel}:hash({_hashlib.sha256(_cd.encode('utf-8')).hexdigest()[:8]})")
                break
    check("R37g 公开仓安全与脱敏门禁：全仓零密钥泄漏、零本机个人路径、零内部脱敏词残留（2–8 字哈希嵌入校验）",
          not _sec_hits, ", ".join(_sec_hits[:8]))

    # ---- R38（v2.6.0/v2.6.1 H1–H7）：离线身份上限、必填自报防绕过、L2/L3 补强与英文 ASSERT-PATCH、H4 英文品牌锚点、H5/H6 软复核 ----
    _t38_miss = _clean_strict_base()
    _t38_miss["meta"].pop("online_verification", None)
    _, _r38_miss = _both(_t38_miss)
    _t38_off = _clean_strict_base()
    _t38_off["meta"]["online_verification"] = {"ok": 0, "degraded": 0, "total": len(_t38_off["sources"]["items"]), "zero_online": True}
    _, _r38_off_bad = _both(_t38_off)
    _t38_off_ok = copy.deepcopy(_t38_off)
    for _sit in _t38_off_ok["sources"]["items"]:
        _sit["identity"] = "来源说法"
    for _dit in _t38_off_ok["directions"]["items"]:
        if _dit.get("state") == "s1":
            _dit["state"] = "s2"
    _, _r38_off_ok = _both(_t38_off_ok)
    check("R38a H1 离线/零在线核验门禁：--strict 缺 meta.online_verification 阻断；zero_online=true 时阻断已核实事实与 s1，全降为来源说法/s2–s4 放行",
          _r38_miss.returncode != 0 and "缺 meta.online_verification" in (_r38_miss.stderr or "")
          and _r38_off_bad.returncode != 0 and "离线/零在线核验" in (_r38_off_bad.stderr or "")
          and _r38_off_ok.returncode == 0,
          f"miss={_r38_miss.returncode} bad={_r38_off_bad.returncode} ok={_r38_off_ok.returncode}")

    _t38_b = _clean_strict_base()
    _t38_b["directions"]["items"][0]["points"][0]["text_html"] = "扩容需求真实存在，接入规模尚未公开。"  # 裸断言无补丁 -> REVIEW
    _, _r38_b = _both(_t38_b)
    _t38_d = _clean_strict_base()
    _t38_d["directions"]["items"][0]["points"][0]["text_html"] = "预计半年内启动扩容采购，尚需核实。"  # 扩词 PATCH -> 阻断
    _, _r38_d = _both(_t38_d)
    _t38_en = _clean_strict_base()
    _t38_en["directions"]["items"][0]["points"][0]["text_html"] = "Expansion demand is real. This does not constitute an actual purchase."
    _, _r38_en = _both(_t38_en)
    _t38_xf = _clean_strict_base()
    _t38_xf["directions"]["items"][0]["points"][0]["text_html"] = "扩容需求真实存在。"
    _t38_xf["directions"]["items"][0]["points"][1]["text_html"] = "本判断仅供参考，并非采购承诺。"
    _, _r38_xf = _both(_t38_xf)
    _t38_v2 = _clean_strict_base()
    _t38_v2["directions"]["items"][0]["title"] = "D1｜集团统建系统的本地替代机会"
    _t38_v2["directions"]["items"][0]["points"][0]["text_html"] = "该招标为今年最大体量数智化专项，正值实际搬迁兑现期，周边模块存在参与空间，详见 read_url 快照。"
    _t38_v2["directions"]["items"][0]["points"][-1]["label"] = "改变条件"
    _t38_v2["directions"]["items"][0]["points"][-1]["text_html"] = "若出现新公告则升级为 s3 以上。"
    _, _r38_v2 = _both(_t38_v2)
    _v2e = _r38_v2.stderr or ""
    _t38_ex = _clean_strict_base()
    _t38_ex["sources"]["items"][0]["excerpt"] = "该技术文档详细介绍了 WebSearch 与 Bash 命令在离线数据管线中的标准调用参数与返回结构。"
    _, _r38_ex = _both(_t38_ex)
    check("R38b H2/H3/H5/H6 文风与泄漏补强：裸断言/跨字段/框架语/最高级/前瞻/含糊改判/工具名(含 read_url)触发 REVIEW，逐字 excerpt 不误报，扩词 PATCH 与英文左右互搏 --strict 阻断",
          _r38_b.returncode == 0 and "未归因采购/扩容裸断言" in (_r38_b.stderr or "")
          and _r38_d.returncode != 0 and _r38_en.returncode != 0
          and _r38_xf.returncode == 0 and "跨字段左右互搏" in (_r38_xf.stderr or "")
          and _r38_v2.returncode == 0
          and all(k in _v2e for k in ("面向供应方推进框架语", "无归因最高级", "无归因前瞻", "目标档位含糊", "宿主工具名"))
          and _r38_ex.returncode == 0 and "宿主工具名" not in (_r38_ex.stderr or ""),
          f"b={_r38_b.returncode} d={_r38_d.returncode} en={_r38_en.returncode} xf={_r38_xf.returncode} v2={_r38_v2.returncode} ex={_r38_ex.returncode}")

    _t38_h4 = _clean_strict_base()
    _t38_h4["meta"]["company_name"] = "Hailo Technologies Ltd."
    _t38_h4["meta"]["company_short"] = "海洛"
    for _sit in _t38_h4["sources"]["items"]:
        _sit["tier"] = "first"; _sit["identity"] = "已核实事实"
        _sit["entity"] = "Microchip Technology Inc."
        _sit["caliber"] = "SEC 8-K filing"
        _sit["excerpt"] = "Microchip Technology completed the acquisition of Hailo to expand its edge AI portfolio in September 2026."
    _t38_h4["directions"]["items"][0]["state"] = "s1"
    _, _r38_h4 = _both(_t38_h4)
    check("R38c H4 英文主体锚点：公司全称拉丁品牌首词（Hailo）命中英文监管原文不再误报 REVIEW",
          _r38_h4.returncode == 0 and "未出现目标主体名" not in (_r38_h4.stderr or ""),
          (_r38_h4.stderr or "")[-160:])

    # ---- R39（v2.6.0 M1）：evidence.py 八条不变量 F1–F13 ----
    _EV = ROOT / "evidence.py"
    with tempfile.TemporaryDirectory() as td:
        td_p = pathlib.Path(td)
        _wd = td_p / "work"
        _sample_txt = td_p / "snap.txt"
        _sample_txt.write_text("Official snapshot excerpt for verification testing.", encoding="utf-8")
        _good_pdf = td_p / "doc.pdf"; _good_pdf.write_bytes(b"%PDF-1.7\nbody bytes\n")
        _bad_pdf = td_p / "fake.pdf"; _bad_pdf.write_bytes(b"NOTAPDF\nfake\n")
        _r_f1 = subprocess.run([sys.executable, str(_EV), "save", str(_sample_txt), "--url", "https://example.com/a", "--work-dir", str(_wd), "--method", "direct"], capture_output=True, text=True)
        _r_f2 = subprocess.run([sys.executable, str(_EV), "save", str(_sample_txt), "--url", "file:///etc/hosts", "--work-dir", str(_wd), "--method", "search-snapshot"], capture_output=True, text=True)
        _r_f8 = subprocess.run([sys.executable, str(_EV), "save", str(_sample_txt), "--url", "https://example.com/p.pdf", "--work-dir", str(_wd), "--method", "pdf-text-extracted", "--binary", str(_bad_pdf), "--extractor", "pypdf", "--page-hint", "p.1"], capture_output=True, text=True)
        _r_ok1 = subprocess.run([sys.executable, str(_EV), "save", str(_sample_txt), "--url", "https://con.example/doc", "--work-dir", str(_wd), "--method", "pdf-text-extracted", "--binary", str(_good_pdf), "--extractor", "pypdf", "--page-hint", "p.3 §2", "--json"], capture_output=True, text=True)
        _r_ok2 = subprocess.run([sys.executable, str(_EV), "save", str(_sample_txt), "--url", "https://con.example/doc", "--work-dir", str(_wd), "--method", "pdf-text-extracted", "--binary", str(_good_pdf), "--extractor", "pypdf", "--page-hint", "p.3 §2", "--json"], capture_output=True, text=True)
        _r_v0 = subprocess.run([sys.executable, str(_EV), "verify", str(_wd), "--strict"], capture_output=True, text=True)
        _ent1 = json.loads(_r_ok1.stdout)["entry"] if _r_ok1.returncode == 0 else {}
        _reused = json.loads(_r_ok2.stdout).get("reused") if _r_ok2.returncode == 0 else False
        # Tamper raw file -> verify exit 1 (F3)
        if _ent1.get("raw_path"):
            (_wd / _ent1["raw_path"]).write_text("tampered!", encoding="utf-8")
        _r_f3 = subprocess.run([sys.executable, str(_EV), "verify", str(_wd), "--strict"], capture_output=True, text=True)
        # Missing manifest under --strict -> exit 1 (F5); search-only fetch -> exit 3 (F13)
        _wd2 = td_p / "work2"; (_wd2 / "raw").mkdir(parents=True)
        _r_f5_ns = subprocess.run([sys.executable, str(_EV), "verify", str(_wd2)], capture_output=True, text=True)
        _r_f5_st = subprocess.run([sys.executable, str(_EV), "verify", str(_wd2), "--strict"], capture_output=True, text=True)
        _r_f13_ft = subprocess.run([sys.executable, str(_EV), "fetch", "https://example.com/", "--work-dir", str(_wd2), "--network-mode", "search-only"], capture_output=True, text=True)
        _r_f13_sv = subprocess.run([sys.executable, str(_EV), "save", str(_sample_txt), "--url", "https://example.com/", "--work-dir", str(_wd2), "--method", "api-response", "--network-mode", "search-only"], capture_output=True, text=True)
        # BOM manifest -> exit 2 (F12)
        (_wd2 / "raw" / "manifest.json").write_bytes(b"\xef\xbb\xbf{\"entries\":[]}\n")
        _r_f12 = subprocess.run([sys.executable, str(_EV), "verify", str(_wd2)], capture_output=True, text=True)
    check("R39 evidence.py 八条不变量（F1–F13）：save 拒 direct/file://、PDF 双归档验 %PDF-、Windows 保留名加 _、幂等复用、篡改 exit 1、BOM exit 2、search-only 限方法",
          _r_f1.returncode == 2 and _r_f2.returncode == 2 and _r_f8.returncode == 1
          and _r_ok1.returncode == 0 and _ent1.get("raw_path", "").startswith("raw/_con.example__")
          and _reused is True and _r_v0.returncode == 0 and _r_f3.returncode == 1
          and _r_f5_ns.returncode == 0 and _r_f5_st.returncode == 1
          and _r_f13_ft.returncode == 3 and _r_f13_sv.returncode == 2 and _r_f12.returncode == 2,
          f"f1={_r_f1.returncode} f2={_r_f2.returncode} f8={_r_f8.returncode} ok1={_r_ok1.returncode} v0={_r_v0.returncode} f3={_r_f3.returncode} f5={_r_f5_ns.returncode}/{_r_f5_st.returncode} f12={_r_f12.returncode} f13={_r_f13_ft.returncode}/{_r_f13_sv.returncode}")

    # ---- R40（v2.6.0 M5 + M6）：coverage 修订口径 G1–G11 与真加权摘录长度 ----
    _gr40 = copy.deepcopy(_gr)
    _gr40["overview"]["basic_info"] = _gr40["overview"]["basic_info"][:8]
    _eid_c = _gr40["sources"]["items"][0]["id"]
    _cov_ok = {
        "gaps": _ok_gaps,
        "coverage": {
            "attempts": [
                {"platform": "company_site", "status": "hit", "date": "2026-11-04", "evidence_ref": _eid_c},
                {"platform": "cninfo", "status": "hit", "date": "2026-11-04", "evidence_ref": _eid_c},
                {"platform": "sse_szse_interactive", "status": "miss", "date": "2026-11-04"},
                {"platform": "gsxt", "status": "blocked", "date": "2026-11-04", "second_method": "browser-ua"},
                {"platform": "ccgp", "status": "miss", "date": "2026-11-04"},
                {"platform": "procurement_local", "status": "miss", "date": "2026-11-04"},
                {"platform": "jobs_official", "status": "miss", "date": "2026-11-04"},
                {"platform": "patents", "status": "miss", "date": "2026-11-04"},
            ],
            "excluded": [],
        },
    }
    _r40_ok = _run_gap(_cov_ok, _gr40, ("--strict",))
    _r40_leg_st = _run_gap(_ok_gaps, _gr40, ("--strict",))  # G11: legacy array + strict -> fail
    _r40_both = _run_gap({"gaps": _ok_gaps, "items": _ok_gaps}, _gr40)  # G5 -> exit 2
    _cov_g1 = copy.deepcopy(_cov_ok); _cov_g1["coverage"]["excluded"] = [{"platform": "arxiv", "reason": "短理由"}]
    _r40_g1 = _run_gap(_cov_g1, _gr40)
    _cov_g2 = copy.deepcopy(_cov_ok); _cov_g2["coverage"]["attempts"] = [a for a in _cov_g2["coverage"]["attempts"] if a["platform"] != "cninfo"]
    _cov_g2["coverage"]["excluded"] = [{"platform": "cninfo", "reason": "跳过巨潮资讯核查，没有挂任何零结果证据"}]
    _r40_g2 = _run_gap(_cov_g2, _gr40)
    _cov_g8 = copy.deepcopy(_cov_ok); _cov_g8["coverage"]["profile_hint"] = "cn_unlisted"
    _r40_g8 = _run_gap(_cov_g8, _gr40, ("--strict",))
    _cov_g9 = copy.deepcopy(_cov_ok); _cov_g9["coverage"]["attempts"][0]["date"] = "2026-02-30"
    _r40_g9 = _run_gap(_cov_g9, _gr40)
    _cov_g10 = copy.deepcopy(_cov_ok); _cov_g10["coverage"]["attempts"].append(_cov_g10["coverage"]["attempts"][0])
    _r40_g10 = _run_gap(_cov_g10, _gr40)
    _mix_short = "该公司发布了年度报告" + "Thecompanyreportedab"  # 10 CJK + 20 Latin = 20.0 < 30
    _kana_ok = "あいうえおかきくけこさしすせそたちつてとなにぬねのはひふへほま"  # 31 Kana = 31.0 >= 30
    _kana_bad = "あいうえおかきくけこさしすせそたちつてと"  # 20 Kana = 20.0 < 30
    # P1-2: 境外注册港股 / 英文法定名 A 股均应判 cn_listed（不被 overseas_kw 抑制）
    _syn_hk = {
        "meta": {"company_name": "Lenovo Group Limited"},
        "overview": {"basic_info": [
            {"label": "公司全称", "value_html": "Lenovo Group Limited"},
            {"label": "官网", "value_html": "https://www.lenovo.com"},
            {"label": "成立时间", "value_html": "1984"},
            {"label": "注册地／经营地", "value_html": "开曼群岛注册，中国香港及北京双总部"},
            {"label": "所有制／资本状态", "value_html": "港交所主板上市（00992.HK）"},
        ]},
        "sources": {"items": [{"url": "https://www.hkexnews.hk/doc"}, {"url": "https://www.lenovo.com/ir"}]},
    }
    _syn_en_a = {
        "meta": {"company_name": "Example Precision Co., Ltd."},
        "overview": {"basic_info": [
            {"label": "公司全称", "value_html": "Example Precision Co., Ltd."},
            {"label": "官网", "value_html": "https://www.example.com.cn"},
            {"label": "成立时间", "value_html": "2010"},
            {"label": "注册地／经营地", "value_html": "中国浙江省宁波市"},
            {"label": "所有制／资本状态", "value_html": "深交所创业板上市（300999.SZ）"},
        ]},
        "sources": {"items": [{"url": "https://www.cninfo.com.cn/doc"}]},
    }
    _p_hk, _ov_hk, _ = _gl.infer_profile(_syn_hk)
    _p_ena, _ov_ena, _ = _gl.infer_profile(_syn_en_a)
    check("R40 coverage 账本（G1–G11）、P1-2 跨境上市画像推断与 M6 真加权摘录：--strict 强制 coverage、开曼港股/英文名 A 股均判 cn_listed、中英混排/日文假名加权准确",
          _r40_ok.returncode == 0 and _r40_leg_st.returncode == 1 and _r40_both.returncode == 2
          and _r40_g1.returncode == 1 and _r40_g2.returncode == 1 and _r40_g8.returncode == 1
          and _r40_g9.returncode == 1 and _r40_g10.returncode == 2
          and _p_hk == "cn_listed" and "overseas" in _ov_hk
          and _p_ena == "cn_listed" and "overseas" not in _ov_ena
          and not _gl.excerpt_length_ok(_mix_short)[0]
          and _gl.excerpt_length_ok(_kana_ok)[0] and not _gl.excerpt_length_ok(_kana_bad)[0],
          f"ok={_r40_ok.returncode} leg={_r40_leg_st.returncode} both={_r40_both.returncode} hk={_p_hk}/{_ov_hk} ena={_p_ena}/{_ov_ena}")

    # ---- R41（v2.6.0 M2/M3）：check_urls --strict --manifest（7 类防误杀＋page-changed 豁免）＋render --manifest ----
    with tempfile.TemporaryDirectory() as td:
        td_p = pathlib.Path(td)
        _r41_man = td_p / "manifest.json"
        _live_body = ("<html><head><title>Article</title></head><body><p>" + "背景文字" * 40 + "</p></body></html>").encode("utf-8")
        _live_sha12 = _hashlib.sha256(_live_body).hexdigest()[:12]
        _old_sha = "a" * 64
        _r41_man.write_text(json.dumps({
            "manifest_version": "1", "tool": "evidence.py", "tool_version": "v0.1.0", "network_mode": "direct",
            "entries": [
                {"entry_id": "ev_111111111111", "url": "https://ok.example/m1", "final_url": "https://ok.example/m1", "method": "direct", "fetched_at": "2026-10-01T00:00:00Z", "http_status": 200, "content_type": "text/html", "tls_verified": True, "ua_mode": "browser", "raw_path": "raw/ok.example__aaaaaaaaaaaa.html", "sha256": _old_sha, "size_bytes": 100},
                {"entry_id": "ev_222222222222", "url": "https://ok.example/m2", "final_url": "https://ok.example/m2", "method": "direct", "fetched_at": "2026-10-01T00:00:00Z", "http_status": 200, "content_type": "text/html", "tls_verified": True, "ua_mode": "browser", "raw_path": "raw/ok.example__bbbbbbbbbbbb.html", "sha256": _old_sha, "size_bytes": 100},
                {"entry_id": "ev_333333333333", "url": "https://ok.example/ujson", "final_url": "https://ok.example/ujson", "method": "direct", "fetched_at": "2026-10-01T00:00:00Z", "http_status": 200, "content_type": "application/json", "tls_verified": True, "ua_mode": "browser", "raw_path": "raw/ok.example__cccccccccccc.json", "sha256": _old_sha, "size_bytes": 100},
                {"entry_id": "ev_444444444444", "url": "https://ok.example/snap", "method": "search-snapshot", "fetched_at": "2026-10-01T00:00:00Z", "ua_mode": "plain", "raw_path": "raw/ok.example__dddddddddddd.txt", "sha256": _old_sha, "size_bytes": 100},
            ],
        }), encoding="utf-8")
        _r41_rp = td_p / "r41.json"
        _r41_rp.write_text(json.dumps({"sources": {"items": [
            {"id": "E1", "url": "https://ok.example/m1", "evidence_ref": "ev_111111111111", "excerpt": "这段摘录在页面正文里完全找不到，用于验证严格模式下可核失配会被阻断。"},
            {"id": "E2", "url": "https://ok.example/m2", "evidence_ref": "ev_222222222222", "excerpt": "这段摘录也已变更，但附带合法双哈希 page-changed 豁免证据。",
             "recheck_evidence": {"method": "page-changed", "result": f"{_old_sha[:12]}->{_live_sha12} 页面改版更新", "date": "2026-10-02"}},
            {"id": "E3", "url": "https://ok.example/ujson", "evidence_ref": "ev_333333333333", "excerpt": "深圳供电局有限公司注册资本一百亿元人民币，为中国南方电网全资子公司。"},
            {"id": "E4", "url": "https://ok.example/snap", "evidence_ref": "ev_444444444444", "excerpt": "搜索快照摘录不会触发严格回源失配阻断，属于防误杀豁免范围。"},
        ]}}, ensure_ascii=False), encoding="utf-8")
        _ujson_bytes = json.dumps({"note": "深圳供电局有限公司注册资本一百亿元人民币，为中国南方电网全资子公司。" + "填充" * 60}, ensure_ascii=True).encode("utf-8")
        _stub41 = "\n".join([
            f"import sys, json, io, contextlib; sys.path.insert(0, {str(ROOT)!r}); import check_urls",
            f"live_b = {_live_body!r}; ujson_b = {_ujson_bytes!r}",
            "class FakeResp:",
            "    def __init__(self, u, b, ct='text/html; charset=utf-8'):",
            "        self.status=200; self._u=u; self._b=b; self.headers={'Content-Type': ct}",
            "    def geturl(self): return self._u",
            "    def read(self, n=-1): return self._b[:n] if n>0 else self._b",
            "    def __enter__(self): return self",
            "    def __exit__(self, *a): return False",
            "def fake_open(req, timeout=12, context=None):",
            "    u = req.full_url",
            "    if 'ujson' in u: return FakeResp(u, ujson_b, 'application/json')",
            "    return FakeResp(u, live_b)",
            "check_urls.urllib.request.urlopen = fake_open",
            "def run_cu(extra):",
            f"    sys.argv = ['check_urls.py', {str(_r41_rp)!r}, '--manifest', {str(_r41_man)!r}, '--json'] + extra",
            "    buf = io.StringIO(); rc = 0",
            "    try:",
            "        with contextlib.redirect_stdout(buf): check_urls.main()",
            "    except SystemExit as e: rc = e.code",
            "    return rc, json.loads(buf.getvalue())",
            "rc_ns, o_ns = run_cu([])",
            "rc_st, o_st = run_cu(['--strict'])",
            "rm = {x['id']: x for x in o_st['results']}",
            "assert rc_ns == 0 and rc_st == 1, (rc_ns, rc_st)",
            "assert rm['E1']['verdict'] == 'FAIL-LIVE-MISMATCH', rm['E1']",
            "assert rm['E2']['exemption'] == 'page-changed' and rm['E2']['verdict'] == 'OK', rm['E2']",
            "assert rm['E3']['content_check'] == 'MATCH', rm['E3']",
            "assert rm['E4']['content_check'] == 'UNCHECKABLE' and rm['E4']['verdict'] == 'OK', rm['E4']",
        ])
        _r41_cu = subprocess.run([sys.executable, "-c", _stub41], capture_output=True, text=True, encoding="utf-8", errors="replace")
        # render --manifest blocks search-snapshot on s1 (M2)
        _t41_m2 = _clean_strict_base()
        _e0 = _t41_m2["sources"]["items"][0]
        _e0["tier"] = "first"; _e0["identity"] = "来源说法"; _e0["evidence_ref"] = "ev_444444444444"
        for _sit in _t41_m2["sources"]["items"][1:]:
            _sit["identity"] = "来源说法"; _sit["evidence_ref"] = "ev_444444444444"
        _t41_m2["directions"]["items"][0]["state"] = "s1"
        _m2_jp = td_p / "m2.json"; _m2_jp.write_text(json.dumps(_t41_m2, ensure_ascii=False), encoding="utf-8")
        _r41_m2 = subprocess.run([sys.executable, str(RENDER), "--check-only", "--strict", "--manifest", str(_r41_man), str(_m2_jp)],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace", env=utf8_child_env())
        # P1-1 & P2-3 & P2-4: check_urls 声明不实 exit 1、file:// 重定向判 SUSPECT-SCHEME exit 1、--strict 无 manifest 发 REVIEW
        _r41_lie = td_p / "lie.json"
        _r41_lie.write_text(json.dumps({
            "meta": {"online_verification": {"ok": 1, "degraded": 0, "total": 1, "zero_online": False}},
            "sources": {"items": [{"id": "E1", "url": "https://offline.example/a", "excerpt": "这是一段用于测试在线声明不实校验的三十字以上原文摘录内容文本。"}]},
        }, ensure_ascii=False), encoding="utf-8")
        _stub41_p1 = "\n".join([
            f"import sys, json, io, contextlib, urllib.error; sys.path.insert(0, {str(ROOT)!r}); import check_urls",
            "def fake_fail(req, timeout=12, context=None): raise urllib.error.URLError('DNS fail')",
            "check_urls.urllib.request.urlopen = fake_fail",
            f"sys.argv = ['check_urls.py', {str(_r41_lie)!r}, '--strict', '--json']",
            "buf = io.StringIO(); rc = 0",
            "try:",
            "    with contextlib.redirect_stdout(buf): check_urls.main()",
            "except SystemExit as e: rc = e.code",
            "o = json.loads(buf.getvalue())",
            "assert rc == 1 and o.get('declaration_mismatch'), (rc, o)",
            "assert any('未传 --manifest' in rv for rv in o.get('reviews', [])), o.get('reviews')",
            "assert check_urls.classify({'status': 'FAIL', 'reason': 'UNSUPPORTED-REDIRECT-SCHEME', 'redirect': False}) == 'SUSPECT-SCHEME'",
        ])
        _r41_p1 = subprocess.run([sys.executable, "-c", _stub41_p1], capture_output=True, text=True, encoding="utf-8", errors="replace")
    check("R41 check_urls --strict --manifest、P1-1 声明不实 exit 1、P2-3 非法协议 SUSPECT-SCHEME 与 render --manifest 闭环",
          _r41_cu.returncode == 0 and _r41_m2.returncode != 0 and _r41_p1.returncode == 0,
          f"cu={_r41_cu.returncode} {(_r41_cu.stderr or '')[-100:]} m2={_r41_m2.returncode} p1={_r41_p1.returncode} {(_r41_p1.stderr or '')[-100:]}")

    # ---- R42（v2.6.0 M4）：assemble_report.py 极简纯合并 ----
    _ASM = ROOT / "assemble_report.py"
    with tempfile.TemporaryDirectory() as td:
        td_p = pathlib.Path(td)
        _p1 = td_p / "p1.json"; _p2 = td_p / "p2.json"; _p3 = td_p / "p3.json"; _out = td_p / "merged.json"
        _p1.write_text(json.dumps({"meta": base_data["meta"], "overview": base_data["overview"]}, ensure_ascii=False), encoding="utf-8")
        _p2.write_text(json.dumps({"signals": base_data["signals"], "mechanisms": base_data["mechanisms"]}, ensure_ascii=False), encoding="utf-8")
        _p3.write_text(json.dumps({"directions": base_data["directions"], "sources": base_data["sources"]}, ensure_ascii=False), encoding="utf-8")
        _r42_ok = subprocess.run([sys.executable, str(_ASM), str(_p1), str(_p2), str(_p3), "-o", str(_out)], capture_output=True, text=True)
        _r42_dup = subprocess.run([sys.executable, str(_ASM), str(_p1), str(_p1), "-o", str(_out)], capture_output=True, text=True)
        _p_dupsrc = td_p / "dupsrc.json"
        _p_dupsrc.write_text(json.dumps({"sources": {"items": [{"id": "E1"}, {"id": "E1"}]}}), encoding="utf-8")
        _r42_dsrc = subprocess.run([sys.executable, str(_ASM), str(_p1), str(_p_dupsrc), "-o", str(td_p / "m2.json")], capture_output=True, text=True)
        _m_valid = _out.is_file() and b"\r\n" not in _out.read_bytes() and json.loads(_out.read_text(encoding="utf-8")).keys() == base_data.keys()
    check("R42 assemble_report.py 极简纯合并：多片合并 LF 落盘、顶层重键 exit 1、重复来源 id exit 1",
          _r42_ok.returncode == 0 and _m_valid and _r42_dup.returncode == 1 and _r42_dsrc.returncode == 1,
          f"ok={_r42_ok.returncode} dup={_r42_dup.returncode} dsrc={_r42_dsrc.returncode}")

    print("\n== 结构自检（完整渲染） ==")
    r, html, raw = run_render(base_data, return_raw=True)
    check("完整渲染成功", r.returncode == 0, (r.stderr or "")[-120:])
    if r.returncode == 0:
        logical = html.encode("utf-8")
        _crlf_cnt = raw.count(b"\r\n")
        check("A1 渲染落盘为 UTF-8/LF 字节（跨平台逐字节等价）",
              raw == logical and _crlf_cnt == 0,
              f"磁盘 {len(raw)} B／逻辑 {len(logical)} B／CRLF {_crlf_cnt}")
        check("无遗留 {{ 令牌（D-82 回归：JS 内 {{SHORT}} 曾漏替）", "{{" not in html)
        check("五模块齐全", all(f'id="p{i}"' in html for i in range(1, 6)))
        check("含 [E#] 来源标记", 'class="src"' in html)
        check("侧边导航非空", html.count('class="sub"') >= 3)
        check("导出按钮齐全", html.count("export-btn") >= 6)
        # ---- A10：等价比对盲区，独立断言兜底 ----
        nav_hrefs = set(re.findall(r'<a class="(?:grp|sub)" href="#([^"]+)"', html))
        miss_tgt = [h for h in nav_hrefs if f'id="{h}"' not in html]
        check("A10 边栏锚点闭环（每个 href 有目标 id）", not miss_tgt, str(miss_tgt)[:120])
        sup_refs = set(re.findall(r'<sup class="src" data-e="(E\d+)"', html))
        row_ids = set(re.findall(r'<tr id="(E\d+)">', html))
        miss_row = sorted(sup_refs - row_ids)
        orphan_row = sorted(row_ids - sup_refs)
        check("A10 [E#]↔来源表行双向闭环（产物层 P3）", not miss_row and not orphan_row,
              f"miss_row={miss_row} orphan_row={orphan_row}"[:120])
        page_names = ["1.0企业概览", "2.0经营事件与信号", "3.0业务及技术解析", "4.0IT关注方向及跟进", "5.0来源索引与证据链"]
        miss_btn = [n for n in page_names if f'data-name="{n}"' not in html]
        check("A10 导出按钮 data-name 与五页标题一致", not miss_btn, str(miss_btn)[:120])

    print("\n== Markdown 导出（N10，需 node；无 node 自动跳过） ==")
    import shutil
    node = shutil.which("node")
    if node and r.returncode == 0:
        js = r"""
const fs=require("fs");
const skel=fs.readFileSync(process.argv[2],"utf8");
const m=skel.match(/function inline\(el[\s\S]*?\r?\n  \}\r?\n  function download\(/);
if(!m){console.error("NO_MATCH");process.exit(2);}
var src=m[0].replace(/\r?\n  \}\r?\n  function download\($/,"\n  }");
function C(x){return {nodeType:3,nodeValue:x};}
function cell(x){return {childNodes:[C(x)],children:[]};}
function row(cs){return {children:cs,querySelectorAll:function(){return [];}};}
var tbl={querySelectorAll:function(){return [row([cell("项目"),cell("数值")]),row([cell("a|b"),cell("c")])];}};
var F=(new Function(src+";return {inline:inline,tableToMd:tableToMd,timelineToMd:timelineToMd,sectionToMd:sectionToMd};"))();
var md=F.tableToMd(tbl);
if(md.indexOf("a\\|b")<0 || (md.match(/\|/g)||[]).length!==10){console.error("BAD_MD:\n"+md);process.exit(1);}
function ok(cond,msg){ if(!cond){console.error("FAIL:"+msg);process.exit(1);} }
// ---- A9 红队 M4：畸形 DOM 桩对抗（不抛裸错）----
ok(F.inline({tagName:"B"})==="", "inline: 无 childNodes 桩");
var circ={tagName:"DIV",childNodes:[]};
circ.childNodes.push({nodeType:1,tagName:"B",childNodes:[circ]});
try{ F.inline(circ); }catch(e){ ok(false,"inline: 循环引用桩抛出裸错 "+e.message); }
ok(F.tableToMd({})==="", "tableToMd: 无 querySelectorAll 桩");
try{ F.tableToMd({querySelectorAll:function(){return [{}];}}); }catch(e){ ok(false,"tableToMd: 行无 children 桩抛出裸错 "+e.message); }
try{ ok(typeof F.timelineToMd({})==="string", "timelineToMd: 空桩"); }catch(e){ ok(false,"timelineToMd: 空桩抛出裸错 "+e.message); }
var svgStr={nodeType:1,tagName:"P",className:{baseVal:"basis"},childNodes:[C("x")]};
ok(F.inline(svgStr)==="x", "inline: SVGAnimatedString 类桩");
var weirdSec={children:[{nodeType:1,tagName:"P",childNodes:[C("hi")]}]};
ok(F.sectionToMd(weirdSec).indexOf("hi")>=0, "sectionToMd: 畸形子节点桩不崩且正常路径不回归");
console.log("MD_OK");
"""
        with tempfile.TemporaryDirectory() as td:
            jp = pathlib.Path(td) / "md_test.js"
            jp.write_text(js, encoding="utf-8")
            rn = subprocess.run([node, str(jp), str(SKEL)], capture_output=True, text=True,
                                encoding="utf-8", errors="replace")
        check("表格管道符转义生效", rn.returncode == 0 and "MD_OK" in rn.stdout, (rn.stderr or "")[-160:])
    else:
        print("  - 跳过（未找到 node 或无渲染产物）")

    print("\n== 发布纪律（schema 合法性与多副本一致性，D-71/D-80 回归） ==")
    cands = [("仓库", ROOT.parent / "data-contract" / "report-data.schema.json")]
    ws = ROOT
    for _ in range(5):
        ws = ws.parent
        if (ws / "企业研究Skill_进度看板.md").is_file():
            cands += [("工作区根目录", ws / "report-data.schema.json")]
            break
    copies = [(l, p) for l, p in cands if p.is_file()]
    json_ok, json_err = None, ""
    for l, p in copies:
        try:
            json.loads(p.read_text(encoding="utf-8"))
        except ValueError as e:
            json_ok, json_err = False, "%s: %s" % (l, str(e)[:100])
            break
    else:
        json_ok = bool(copies)
    check("schema 合法 JSON（D-71 回归）", json_ok, json_err or "未找到任何 schema 副本")

    dup_ok, dup_err = True, ""
    def no_dup(pairs):
        seen = {}
        for k, v in pairs:
            if k in seen:
                raise ValueError("重复键: " + k)
            seen[k] = v
        return seen
    for l, p in copies:
        try:
            json.loads(p.read_text(encoding="utf-8"), object_pairs_hook=no_dup)
        except ValueError as e:
            dup_ok, dup_err = False, "%s: %s" % (l, str(e)[:100])
            break
    check("schema 无重复键（F13 回归：重复键后者生效会静默吞约束）", dup_ok, dup_err)
    uniq = {p.resolve(): l for l, p in copies}
    if len(uniq) >= 2:
        payloads = {p.read_bytes() for p in uniq}
        check("schema 多副本一致（%s）" % "、".join(uniq.values()),
              len(payloads) == 1,
              "副本内容不一致——按《版本管理规范 v0.2》§三.6，推送前必须 diff 对齐（反面教材：v2.0.4 schema 漏推）")
    else:
        # 单副本环境（外部独立运行）：跳过一致性比对，但保持恒运行计数——
        # 干净克隆下套件总数须与文档声明一致（第三方 README 复验 2026-10-31）
        check("schema 副本可解析（单副本环境，多副本一致性不适用）", bool(uniq),
              "未找到任何 schema 副本")
    # 规范多副本一致（P6，2026-11-04）：同一版本号的 research-discipline-spec.md 只能有一份字节。
    # 与 schema 同一套候选根；schema 是 JSON、规范是 Markdown，分开比对（规范无重复键/合法 JSON 检查）。
    spec_cands = [("仓库", ROOT.parent / "research-discipline-spec.md")]
    if (ws / "企业研究Skill_进度看板.md").is_file():
        spec_cands += [("工作区根目录", ws / "research-discipline-spec.md")]
    spec_uniq = {p.resolve(): l for l, p in spec_cands if p.is_file()}
    if len(spec_uniq) >= 2:
        payloads = {p.read_bytes() for p in spec_uniq}
        check("规范多副本一致（%s）" % "、".join(spec_uniq.values()),
              len(payloads) == 1,
              "同一版本号的规范存在不同字节的副本——推送前必须 diff 对齐并同步全部暂存副本")
    else:
        check("规范副本存在（单副本环境，多副本一致性不适用）", bool(spec_uniq),
              "未找到任何规范副本")

    baselines = find_baselines(args.baselines)
    if baselines and len(baselines) == len(files):
        print("\n== 等价比对回归 ==")
        for ex, bl in zip(files, baselines):
            with tempfile.TemporaryDirectory() as td:
                out = pathlib.Path(td) / "r.html"
                r1 = subprocess.run([sys.executable, str(RENDER), str(ex), str(SKEL), str(out)],
                                    capture_output=True, text=True, encoding="utf-8", errors="replace",
                                    env=utf8_child_env())
                r2 = subprocess.run([sys.executable, str(ROOT / "compare.py"), str(out), str(bl)],
                                    capture_output=True, text=True, encoding="utf-8", errors="replace",
                                    env=utf8_child_env())
                ok = r1.returncode == 0 and r2.returncode == 0 and "通过" in (r2.stdout or "")
                check(f"等价比对 {ex.name} vs {bl.name}", ok, (r2.stdout or "")[-160:])
    else:
        print("\n== 等价比对回归：跳过（未提供基线样张，或未找到数据实例一一对应） ==")

    fails = [n for n, ok, _ in RESULTS if not ok]
    print(f"\n结论：{'全部通过（%d 项）' % len(RESULTS) if not fails else '失败 %d 项：%s' % (len(fails), '、'.join(fails))}")
    sys.exit(0 if not fails else 1)

if __name__ == "__main__":
    main()
