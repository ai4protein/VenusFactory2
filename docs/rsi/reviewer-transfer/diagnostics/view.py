"""Offline aggregate viewer. Run with SOURCE_DIR and a new .html path."""
import argparse
import json
from math import isfinite
from pathlib import Path


TITLE = "固定切换次数后，审核规则是否更会选择？"
PERIODS = ("1980–1997", "2011–2017")
FILES = ("assignment.json", "overlap.json", "results.json", "pilot.json")
UNIT = 81 * 48 * 6_000_000**2
ARMS = {"matched": "反馈匹配", "reassigned": "反馈错配", "absent": "无反馈"}
MODES = {"fixed": "固定 7 / 1 / 1", "adaptive": "沿用 G0 名额", "free": "自由决策"}
LIMITS = {
    "step_1": "G0 → G1", "step_2": "G1 → G2", "step_3": "G2 → G3",
    "step_4": "G3 → G4", "g0_g4": "G0 → G4",
    "vs_reassigned": "G1 → G4 增量差 · 相对错配",
    "vs_absent": "G1 → G4 增量差 · 相对无反馈",
    "vs_ridge": "G4 相对岭回归", "vs_shrunk": "G4 相对保守审核",
    "vs_random": "G4 相对随机分配",
}
REFERENCES = {
    "audit": "审核赢家 G0", "keep": "始终保留", "install": "始终安装",
    "restore": "始终恢复", "shrunk": "保守审核", "ridge": "岭回归",
    "random": "同名额随机分配", "reassigned": "错配 G4", "absent": "无反馈 G4",
}
GATES = {
    "journals": "评估期刊至少 64 刊", "material": "至少 20 刊的可行损失跨度达到 1",
    "simultaneous": "十项校正下界均大于 0", "stable": "逐一去掉写作线后，两项增量差均大于 0",
    "stage": "逐一去掉旧提案阶段后，G0 → G4 增益均大于 0",
}


def require(ok):
    if not ok:
        raise ValueError("公开汇总与预期的评估结构不一致")


def number(x, signed=True):
    if x is None:
        return "—"
    require(type(x) in (int, float) and isfinite(x))
    sign = "−" if x < 0 else "+" if signed and x > 0 else ""
    mag = abs(x)
    return sign + (f"{mag:.2e}" if 0 < mag < 0.0001 else f"{mag:.4f}")


def gain(x):
    cls = "neg" if x < 0 else "pos" if x > 0 else ""
    return f'<span class="{cls}">{number(x)}</span>'


def status(ok):
    require(type(ok) is bool)
    return '<span class="tag pass">通过</span>' if ok else '<span class="tag fail">未通过</span>'


def table(title, columns, rows, kind=""):
    text = "".join(f'<th scope="col">{v}</th>' for v in columns)
    body = []
    for key, *cells in rows:
        require(len(cells) + 1 == len(columns))
        body.append(f'<tr><th scope="row">{key}</th>' +
                    "".join(f"<td>{v}</td>" for v in cells) + "</tr>")
    return (f'<div class="scroll {kind}" role="region" tabindex="0" aria-label="{title}">'
            f'<table aria-label="{title}"><thead><tr>{text}</tr></thead>'
            f'<tbody>{"".join(body)}</tbody></table></div>')


def metric(name, value, hint):
    return f'<div class="metric"><span>{name}</span><strong>{value}</strong><small>{hint}</small></div>'


def chart(series):
    """The adjacent HTML table supplies exact values and an accessible legend."""
    values = [0] + [x for row in series.values() for x in row]
    span = (max(values) - min(values)) or 1
    low, high = min(values) - span * 0.09, max(values) + span * 0.09

    def y(x):
        return 166 - 147 * (x-low) / (high-low)

    def label(x):
        return f"{x:.3g}".replace("-", "−") if x else "0"

    parts = ['<svg class="plot" viewBox="0 0 400 200" aria-hidden="true">']
    for tick in (high, 0, low):
        color = "#91aaa5" if not tick else "#e1eae8"
        parts.append(f'<path stroke="{color}" d="M78 {y(tick)}H382"/>'
                     f'<text x="69" y="{y(tick)+4}" text-anchor="end">{label(tick)}</text>')
    for i in range(5):
        parts.append(f'<text x="{78+76*i}" y="190" text-anchor="middle">G{i}</text>')
    for arm in reversed(ARMS):
        xy = [(78 + 76*i, y(x)) for i, x in enumerate(series[arm])]
        points = " ".join(f"{a},{b}" for a, b in xy)
        parts.append(f'<g class="{arm}"><polyline fill="none" points="{points}"/>')
        parts.extend(f'<circle cx="{a}" cy="{b}" r="3"/>' for a, b in xy)
        parts.append("</g>")
    return "".join(parts) + "</svg>"


def budget(mode, data, n):
    free = mode == "free"
    field = "gain" if free else "allocation"
    series = {a: [v[field] for v in data["arms"][a]] for a in ARMS}
    require(all(len(row) == 5 for row in series.values()))
    rows, costs = [], []
    for arm, name in ARMS.items():
        seq = series[arm]
        rows.append([f'<i class="{arm}"></i>{name}', *map(gain, seq), gain(seq[4] - seq[0])])
        for generation, v in enumerate(data["arms"][arm]):
            t = v["summary"]
            triplet = lambda xs: " / ".join(f"{x:,}" for x in xs)
            costs.append([f"{name} G{generation}", number(t["loss"], False), gain(v["mix"]),
                          gain(v["allocation"]), number(v["constrained_regret"], False),
                          triplet(t["selected"]), triplet(t["harmful"])])
    heading = "相对始终保留的增益" if free else "相对同名额随机分配的增益"
    note = {
        "fixed": "每刊九个菜单中保留七次、安装一次、恢复一次。规则只能改变动作落在哪个菜单上。",
        "adaptive": "每刊使用该刊 G0 自由决策的三种动作次数。不同期刊的名额可以不同。",
        "free": "每个菜单独立选分数最高的动作。切换次数和分配位置都可以变化。",
    }[mode]
    opportunities = ""
    if not free:
        limits = data["opportunity"]
        best, worst, chance = limits["low"], limits["high"], data["static"]["random"]
        require(len(best) == len(worst) == len(chance) == n)
        require(all(lo <= c <= hi for lo, c, hi in zip(best, chance, worst)))
        ceiling = (sum(chance)-sum(best))*10000/(n*UNIT)
        risk = (sum(worst)-sum(chance))*10000/(n*UNIT)
        opportunities = (
            '<div class="metrics room">' +
            metric("有分配差异的期刊", f'{limits["informative"]:,} / {n:,}',
                   f'其中 {limits["material"]:,} 刊的损失跨度 ≥ 1') +
            metric("事后改善上限", gain(ceiling), "随机分配损失 − 可行最低损失") +
            metric("事后最差风险", gain(-risk), "随机分配损失 − 可行最高损失") +
            '</div><p class="note">随机分配取精确期望。上限和最差风险均用期刊实际结果事后计算，无法由审核者预先得知。</p>')
    audit = table("各代损失与决策", ["历史条件", "损失", "次数贡献", "位置贡献", "同次数后悔值",
                                      "动作数", "有害次数"], costs)
    return (
        f'<section data-budget="{mode}" class="budget"><h4>{MODES[mode]} · {heading}</h4>'
        f'<p>{note}</p><div class="trajectory">{chart(series)}'
        + table(heading, ["历史条件", "G0", "G1", "G2", "G3", "G4", "G4 − G0"], rows, "trends")
        + '</div>' + opportunities +
        '<details><summary>查看各代损失、动作与错误</summary>'
        '<p>三条写作线的动作数合并展示，依次为保留、安装、恢复。保留错失更优选项或切换后差于保留均计为有害。'
        '次数贡献与位置贡献之和为相对始终保留的增益。后悔值以同次数的事后最优分配为基准。</p>'
        + audit + '</details></section>')


def trajectories(prefix, window):
    buttons = []
    for key, label in MODES.items():
        checked = " checked" if key == "fixed" else ""
        buttons.append(f'<input class="radio" id="{prefix}-{key}" type="radio" name="{prefix}"{checked}>'
                       f'<label for="{prefix}-{key}">{label}</label>')
    return ('<h3>三种切换规则下的表现</h3><div class="modes" role="group" aria-label="切换名额">'
            + "".join(buttons) + "".join(budget(k, window[k], window["journals"]) for k in MODES)
            + '</div>')


def inference(facts, result, pilot):
    info = result["fixed"]["inference"]
    require(info["journals"] == result["journals"] and info["family"] == 20 and info["resamples"] == 20000)
    rows, lines = [], []
    for key, name in LIMITS.items():
        stat = info["contrasts"][key]
        lower = stat["lower"]
        require(stat["lower_positive"] == (lower > 0))
        rows.append([name, gain(stat["mean"]), gain(lower), number(facts["detectable"][key], False),
                     f'{pilot["sensitivity"][key]["required_for_one"]:,}', status(stat["lower_positive"])])
        lines.append([name, *map(gain, stat["lines"]), *map(gain, stat["omit"]),
                      " 至 ".join(map(gain, stat["omit_journal"]))])
    rows = table("固定名额十项比较", ["固定名额下的比较", "增益", "校正下界", "可检出增益", "检出 1 所需刊数", "下界 > 0"],
                 rows, "limits")
    lines = table("逐线及删除敏感性", ["比较", "线 1", "线 2", "线 3", "去线 1", "去线 2", "去线 3", "逐刊删除范围"], lines)
    return (
        '<h3>固定名额的十项比较</h3>'
        '<p>以匹配反馈的规则为主。增量差比较两组从 G1 到 G4 各自改善了多少。'
        '保守审核从审核增益中扣除一个标准误。</p>' + rows +
        '<p class="note">按期刊配对重采样 20,000 次。两个时段共 20 项单侧比较，校正后取第 0.25 百分位。'
        f'可检出增益按旧试点 {pilot["journals"]:,} 刊的标准差和本期样本量，用正态近似估算单项 80% 把握度。'
        '“检出 1 所需刊数”对应 1 个单位的增益。精度有限，未通过不能证明效果为零。</p>'
        '<details><summary>查看写作线及逐刊删除敏感性</summary>'
        '<p>推断以当前作者、训练过程和提案为条件。三条写作线评估相同期刊，不能当作三份独立样本。</p>'
        + lines + '</details>')


def checks(result):
    fixed, free = result["fixed"], result["free"]
    failed = [name for key, name in GATES.items() if not fixed["tests"][key]]
    failed.extend("G4 相对" + REFERENCES[k] + ("的增益至少为 1" if k == "audit" else "的增益大于 0")
                  for k, ok in fixed["thresholds"].items() if not ok)
    require((not failed) == fixed["passes"])
    operational = ("keep", "audit", "install", "restore", "shrunk", "ridge")
    missing = [REFERENCES[k] for k in operational if not free["thresholds"][k]]
    require((not missing) == result["operational"])
    items = "".join("<li>" + v + "</li>" for v in failed)
    primary = f'<ul class="failed">{items}</ul>' if items else "<p>固定名额的各项要求均已满足。</p>"
    additional = "对以下参照未达标：" + "、".join(missing) + "。" if missing else "自由决策的附加要求均已满足。"
    grid = []
    for key, name in REFERENCES.items():
        if key not in fixed["gains"] and key not in operational:
            continue
        def cell(method, show):
            if not show:
                return "—"
            return gain(method["gains"][key]) + " " + status(method["thresholds"][key])
        grid.append([name, cell(fixed, key in fixed["gains"]), cell(free, key in operational)])
    stage = fixed["stages"]
    return (
        '<h3>哪些要求未通过</h3><div class="checkgrid"><div><h4>固定名额 · 主检验</h4>' + primary +
        '</div><div><h4>自由决策 · 附加要求</h4>'
        '<p>相对始终保留和 G0 的增益分别须达到 1，同时优于始终安装、始终恢复、保守审核与岭回归。</p>'
        f'<p class="{"neg" if missing else "pos"}">{additional}</p></div></div>'
        '<details><summary>查看 G4 逐项对照和旧提案阶段</summary>'
        '<p>数值为参照损失减去匹配组 G4 损失。横线表示该项不参与对应判定。</p>' +
        table("G4 对照", ["参照", "固定名额", "自由决策"], grid) +
        '<p>旧提案的阶段与审核规则的版本分开计算。下表展示固定名额的 G0 → G4 增益，去掉一个阶段后不重新分配动作。</p>' +
        table("按旧提案阶段分解", ["旧提案阶段", "该阶段内", "去掉该阶段"],
              [(f"G{i+2}", gain(x), gain(y)) for i, (x, y) in enumerate(zip(stage["within"], stage["omit"], strict=True))])
        + '</details>')


def period(idx, facts, overlap, window, pilot):
    name, prefix = PERIODS[idx], f"p{idx}"
    n, contrasts = window["journals"], window["fixed"]["inference"]["contrasts"]
    require(n == facts["test"] and sum(window["distinct"]) == n*9)
    count = sum(v["lower_positive"] for v in contrasts.values())
    c = contrasts["g0_g4"]
    roster = [
        f'检索到 {overlap["received"]:,} 条，{overlap["any_match"]:,} 条至少一个标识与历史记录匹配。'
        f'全部筛选后保留 {overlap["retained"]:,} 条。',
        f'用 {facts["train_journals"]:,} 刊的 {facts["train_articles"]:,} 篇文章重新拟合标题模型。'
        f'评估 {n:,} 刊，每刊取 20 篇，末四篇用于最终评分。',
        f'{n*9:,} 个评估菜单中，三项损失全相同、只有两种损失、三项各不相同的菜单依次有 '
        + "、".join(f"{z:,}" for z in window["distinct"]) + " 个。平局保留在分母中。",
    ]
    subset = []
    for key, label in (("seen", "与历史期刊标识匹配"), ("unseen", "未匹配历史期刊标识"),
                       ("strict", "四处跨段日期均递增"), ("tied", "至少一处跨段同日")):
        r = window["subsets"][key]
        subset.append([label, r["n"], r["better"], r["worse"], r["tied"], gain(r["gain"]) if r["n"] else "—"])
    return (
        f'<article id="{prefix}" data-window="{idx}"><div class="sectionhead">'
        f'<h2>{name} 年</h2><div>固定名额 {status(window["fixed"]["passes"])}</div></div>'
        '<div class="metrics">' +
        metric("评估期刊", f"{n:,}", f'{facts["seen"]:,} 刊与历史期刊标识匹配') +
        metric("固定名额 · G0 → G4", gain(c["mean"]), "校正下界 " + number(c["lower"])) +
        metric("G4 相对随机分配", gain(contrasts["vs_random"]["mean"]),
               "校正下界 " + number(contrasts["vs_random"]["lower"])) +
        metric("校正下界为正", f"{count} / 10", "主检验要求十项全部满足") +
        '</div>' + trajectories(prefix, window) + inference(facts, window, pilot) + checks(window) +
        '<details><summary>查看样本筛选和期刊分组</summary><p>' + " ".join(roster) + '</p>'
        '<p>以下均为固定名额下匹配组 G0 → G4 的描述性变化。前两行与后两行是对同一批期刊的两种划分，不能相加。</p>' +
        table("期刊分组", ["口径", "期刊数", "改善", "退步", "不变", "平均增益"], subset)
        + '</details></article>')


CSS = """
:root{--teal:#08695f;--ink:#14263b;--muted:#526774;--line:#dce6e4;--pale:#edf7f4;--bad:#a44231;background:#fff;color:var(--ink);font:15px/1.7 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;font-variant-numeric:tabular-nums}
*{box-sizing:border-box}
html{scroll-padding-top:18px}
body,h1,h2,h3,h4,p{margin:0}
main{width:min(1180px,93%);margin:auto}
header,footer,.sectionhead,.mast,.jump{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
header,footer{padding:20px 0;color:var(--muted);font-size:13px}
header{border-bottom:1px solid var(--line)}
header b{color:var(--teal);font-size:15px;letter-spacing:.02em}
h1,h2,h3,h4{line-height:1.38;letter-spacing:-.02em}
h1{font-size:clamp(26px,3.3vw,42px);margin:30px 0 14px}
h2{font-size:26px}
h3{font-size:20px;margin:34px 0 15px}
h4{font-size:16px;margin:17px 0 7px}
p,li{color:var(--muted)}
p{margin:8px 0 12px}
.intro{max-width:920px}
.mast{margin:23px 0;padding:16px 19px;background:var(--pale);border-left:4px solid var(--teal);border-radius:0 9px 9px 0}
.jump{justify-content:flex-start}
a{color:var(--teal);font-weight:600;text-underline-offset:4px}
article{border-top:1px solid var(--line);margin:30px 0 44px;padding-top:26px}
.tag{display:inline-block;font-size:12px;font-weight:600;border-radius:5px;padding:2px 8px;white-space:nowrap}
.pass,.pos{color:var(--teal)}
.fail,.neg{color:var(--bad)}
.pass{background:#def1eb}.fail{background:#fbedeb}
.metrics{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));margin-top:19px;border:1px solid var(--line);border-radius:12px;overflow:hidden}
.metric{display:flex;flex-direction:column;padding:15px 19px;gap:2px}
.metric+.metric{border-left:1px solid var(--line)}
.metric>span,.metric small,.note,footer{color:var(--muted);font-size:13px}
.metric strong{font-size:clamp(20px,2.2vw,29px);font-weight:600;letter-spacing:-.03em;line-height:1.45}
.room{grid-template-columns:repeat(3,minmax(0,1fr));background:#f7faf9;border-radius:8px}
.room strong{font-size:20px}
.modes{position:relative}
.radio{position:absolute;width:1px;height:1px;opacity:0}
label{display:inline-block;color:var(--muted);font-size:14px;font-weight:550;cursor:pointer;padding:8px 14px;border-radius:7px;margin-right:4px}
label:hover{background:var(--pale)}
.radio:checked+label{background:var(--teal);color:#fff}
.radio:focus-visible+label,:focus-visible{outline:3px solid #2c9e90;outline-offset:3px}
.budget{display:none}
[id$="-fixed"]:checked~[data-budget=fixed],[id$="-adaptive"]:checked~[data-budget=adaptive],[id$="-free"]:checked~[data-budget=free]{display:block}
.trajectory{display:grid;grid-template-columns:minmax(0,1fr) minmax(670px,1.9fr);gap:25px;align-items:center;margin:14px 0}
.plot{display:block;width:100%;max-width:510px;margin:auto;overflow:visible}
.plot text{font-size:12px;fill:var(--muted)}
.matched{color:var(--teal)}.reassigned{color:#a56324}.absent{color:#576f9b}
.plot polyline{stroke:currentColor;stroke-linejoin:round;stroke-width:2}
.plot .matched polyline{stroke-width:2.8}
.plot .reassigned polyline{stroke-dasharray:7 4}
.plot .absent polyline{stroke-dasharray:3 3}
.plot circle{fill:white;stroke:currentColor;stroke-width:1.7}
i{display:inline-block;vertical-align:middle;width:16px;border-bottom:3px solid;margin-right:7px}
i.reassigned{border-bottom-style:dashed}
i.absent{border-bottom-style:dotted}
.scroll{overflow:auto;min-width:0;border:1px solid var(--line);border-radius:9px}
table{width:100%;white-space:nowrap;border-collapse:collapse;text-align:right;font-size:14px}
th,td{padding:10px 14px;font-weight:400}
thead{background:#f2f7f6;color:var(--muted);font-size:13px}
th:first-child{text-align:left}
tbody tr{border-top:1px solid var(--line)}
tbody th{font-weight:550}
tbody tr:hover{background:#f7faf9}
.trends :is(td,th){padding:11px 8px}
.trends th:first-child{padding-left:13px}
.trends td:last-child,.limits td:nth-child(2){font-weight:600}
.limits tr:nth-child(5){background:var(--pale)}
td .tag{margin-left:6px}
details{border-top:1px solid var(--line);padding:13px 0}
details[open]{padding-bottom:20px}
summary{cursor:pointer;color:var(--teal);font-weight:550}
summary+.scroll{margin-top:14px}
.checkgrid{display:grid;grid-template-columns:1fr 1fr;gap:30px;margin-bottom:18px}
.checkgrid>div{padding:0 20px 8px;border:1px solid var(--line);border-radius:10px}
.failed{margin:8px 0 12px;padding-left:18px}
.failed li::marker{color:var(--bad)}
footer{border-top:1px solid var(--line)}
@media(max-width:1080px){.trajectory{grid-template-columns:minmax(0,1fr);gap:10px}}
@media(max-width:800px){
  .metrics{grid-template-columns:1fr 1fr}
  .metric:nth-child(odd){border-left:0}
  .metric:nth-child(n+3){border-top:1px solid var(--line)}
  .room .metric:last-child{grid-column:span 2}
  .checkgrid{grid-template-columns:1fr;gap:12px}
  .metric{padding:12px}
  .sectionhead{font-size:13px}
  .scroll th:first-child{position:sticky;left:0;background:white;box-shadow:1px 0 var(--line);max-width:36vw;white-space:normal}
  .scroll thead th:first-child{background:#f2f7f6}
}
@media(max-width:540px){
  :root{font-size:14px}
  h2{font-size:20px}
  .mast{padding:12px}
  label{padding:8px 6px;font-size:12px;margin-right:1px}
  .metric small,.metric>span{font-size:12px}
  th,td{padding:9px 10px}
  .checkgrid>div{padding:0 13px 6px}
}
@media print{
  main{width:100%} .jump,.radio,label{display:none}
  .budget{display:block;break-inside:avoid}
  .scroll{overflow:visible}table{font-size:10px}td,th{padding:4px}
  article{break-before:page}.trajectory{display:block}.plot{max-height:135px}
}
"""


def render(assignment, overlap, results, pilot):
    windows = results["periods"]
    require(len(windows) == len(assignment["periods"]) == len(overlap["periods"]) == 2)
    placement = all(w["fixed"]["passes"] for w in windows)
    require(results["placement"] == placement)
    require(results["operational"] == (placement and all(w["operational"] for w in windows)))
    articles = "".join(period(i, assignment["periods"][i], overlap["periods"][i], window, pilot)
                       for i, window in enumerate(windows))
    links = "".join(f'<a href="#p{i}">{p} 年 ↓</a>' for i, p in enumerate(PERIODS))
    badges = (f'<div id="placement">固定名额检验　{status(results["placement"])}</div>'
              f'<div id="operational">综合判定　{status(results["operational"])}</div>')
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none';style-src 'unsafe-inline';base-uri 'none';form-action 'none'">
<title>{TITLE} · VenusFactory2</title>
<style>{CSS}</style>
</head>
<body><main>
<header><b>VenusFactory2　/　审核规则迁移</b><span>公开汇总 · 离线查看</span></header>
<h1>{TITLE}</h1>
<p class="intro">按文献发表时段回顾性分组，重放此前冻结的 G0 至 G4 审核规则。每个期刊有九组程序可供选择，
每组都可以保留现版、安装提案或恢复旧版。三种历史反馈条件各有三条写作线，本次没有重新生成规则。</p>
<div class="mast">{badges}<nav class="jump" aria-label="跳转到评估时段">{links}</nav></div>
<p>固定名额检验要求两个时段都通过。综合判定还要求两期的自由决策均达到附加要求。
增益按 <b>Brier 损失减少量 × 10,000</b> 计，正值表示改善，负值表示退步。各刊等权，判定使用未舍入结果。</p>
{articles}
<h3>如何理解这项检验</h3>
<p>固定名额能隔离切换位置的作用，也可能强制执行负分切换。评估沿用既有提案和支持材料，检验的是冻结规则在不同发表时段的表现。
索引标志来自回顾性查询，无法据此推断发表当时的可见状态、未来部署效果、提案生成能力或生物学结论。</p>
<footer><span>仅使用四份公开汇总文件</span><span>{" · ".join(FILES)}</span></footer>
</main></body></html>
"""


def main():
    parser = argparse.ArgumentParser(description="将公开的审核规则迁移汇总制成离线 HTML。")
    parser.add_argument("source", type=Path, metavar="SOURCE_DIR")
    parser.add_argument("target", type=Path, metavar="NEW.html")
    args = parser.parse_args()
    if args.target.suffix.lower() != ".html":
        parser.error("请指定新的 .html 输出文件")
    try:
        docs = []
        for filename in FILES:
            path = args.source / filename
            require(not path.is_symlink())
            docs.append(json.loads(path.read_bytes()))
        html = render(*docs)
        with args.target.open("x", encoding="utf-8", newline="\n") as output:
            output.write(html)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(args.target)


if __name__ == "__main__":
    main()
