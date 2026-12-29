"""Render an offline report from public program-review summaries.

python -B -S program-review-view.py PATH_TO_PUBLIC_SUMMARIES NEW.html
"""

import json
from math import isfinite
from pathlib import Path
import sys


ACTIONS = {"keep": "保留现版", "install": "采用新版", "restore": "恢复旧版"}
FIXED = {**ACTIONS, "audit": "审核集最优", "shrunk": "收益减一个标准误",
         "ridge": "岭回归", "constant": "开发集最佳固定动作"}
ARMS = {"matched": "配对反馈", "reassigned": "错配反馈", "absent": "无数值反馈"}
EFFECTS = {**{f"step_{i}": f"G{i-1} → G{i}" for i in range(1, 5)},
           "vs_reassigned": "相对错配反馈", "vs_absent": "相对无数值反馈"}
COUNTS = {"win": "独胜", "harm": "落后", "exercised": "已选且有害"}


def require(condition):
    if not condition:
        raise ValueError("Inconsistent public summaries")


def nat(x):
    require(type(x) is int and x >= 0)
    return x


def vector(xs, n):
    require(type(xs) is list and len(xs) == n)
    return [nat(x) for x in xs]


def number(x):
    require(type(x) in (int, float) and isfinite(x))
    return x


def fmt(x, signed=False):
    s = format(number(x), "+.3f" if signed else ".3f")
    if x and abs(x) < .001:
        s = format(x, "+.3g" if signed else ".3g")
    return f'<span title="{x}">{s}</span>'


def state(key, flag):
    require(type(flag) is bool)
    return f'<b id="{key}" class="{"ok" if flag else "bad"}">{"通过" if flag else "未通过"}</b>'


def table(label, columns, rows):
    head = "".join(f'<th scope="col">{x}</th>' for x in columns)
    return (f'<div class="scroll" role="region" aria-label="{label}" tabindex="0">'
            f'<table><caption>{label}</caption><thead><tr>{head}</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


def tile(key, label, value):
    return f'<div><small>{label}</small><strong id="{key}">{value}</strong></div>'


def eligibility(flow, q, sizes):
    checks = q["checks"]
    wave, held = sizes[:4], sizes[4:]
    n, cases, varying = (nat(q[k]) for k in ("journals", "cases", "variable"))
    require(n == sum(wave) and n > 0 and cases > 0 and cases % n == 0 and varying <= n)
    mult = vector(q["distinct"], 4)
    require(mult[0] == 0 and sum(mult) == cases and len(q["reports"]) == 4)
    visible = sum(a != b for a, b in q["reports"])
    gates = {
        "support": ("支持期刊", nat(flow["support"]), 20),
        "development": ("最小开发批次", min(wave), 16),
        "evaluation": ("测试期刊合计", sum(held), 64),
        "rotated": ("错配后最优集合改变", nat(q["changed"]), 16),
        "visible": ("反馈摘要不同的批次", visible, 4),
        "room": ("可改善空间", number(q["room"]), 1),
    }
    for i, label in enumerate(ACTIONS.values()):
        for key, title in COUNTS.items():
            gates[f"{key}_{i}"] = (label + " · " + title, vector(q["counts"][key], 3)[i], 8)
    require(set(checks) == set(gates) and q["advance"] is all(checks.values()))
    failures, rows = [], []
    for key, (title, x, floor) in gates.items():
        flag = checks[key]
        if not flag:
            failures.append(f'<li>{title}　{x} / {floor}</li>')
        width = min(100, 100*x/floor)
        rows.append(f'<div class="gate"><span>{title}</span><div class="track" aria-hidden="true">'
                    f'<i style="width:{width:.4f}%"></i></div><span id="value-{key}">'
                    f'{x} / {floor}</span>{state("check-"+key, flag)}</div>')
    notice = (f'<aside id="failures"><b>未达到的下限</b><ul>{"".join(failures)}</ul>'
              '最后四个测试组仍封存。组规模只说明样本量，不含测试结局。</aside>') if failures else ""
    stats = (tile("journals", "开发期刊", n) + tile("per-journal", "每刊选择次数", cases//n)
             + tile("cases", "开发选择总数", f"{cases:,}") + tile("held-n", "测试期刊", sum(held)))
    strip = "".join(f'<i style="width:{mult[k]*100/cases:.5f}%"></i>' for k in range(1, 4))
    legend = "".join(f'<span>{k} 种损失　<b id="distinct-{k}">{mult[k]:,}</b> 次</span>' for k in range(1, 4))
    return notice, f"""<section id="eligibility"><h2><em>01</em>是否具备比较条件？</h2>
<div class="tiles">{stats}</div>
<p>开发四批各有 {"、".join(map(str, wave))} 个期刊组，测试四组各有 {"、".join(map(str, held))} 个。
同一刊物面对多组程序。先在刊内平均，再对期刊等权汇总。重复选择不增加独立样本量。</p>
<p class="note">以下为观测值 / 下限。横条在下限处截断。除反馈批次数、可改善空间外，均按期刊计数。判据按舍入前的值计算。</p>
<div class="columns"><div>{"".join(rows[:6])}</div><div>{"".join(rows[6:])}</div></div>
<p class="note">每种动作每刊最多计一次。独胜要求优于次优，落后指差于最优。已选且有害指审核集最优规则实际作出了有害选择。
保留的代价是错失的收益，采用与恢复的代价是相对保留多出的损失。上述差距均须至少为 1 个损失单位。</p>
<h3>三种选择能否产生不同结果？</h3>
<p><b id="variable">{varying}</b> 个开发期刊组至少有一次选择会改变损失。下图按选择次数统计三项方案产生的不同损失值数量。</p>
<div class="strip" aria-hidden="true">{strip}</div><div class="legend">{legend}</div>
<p class="note">只有一种损失时，改变选择也不影响结果。错配检查在批次内轮换结果标记，比较最优动作集合和反馈摘要是否改变。</p>
</section>"""


def control_table(stage, controls, mixture, panels, result=None):
    rows = []
    subject = "开发" if stage == "dev" else "测试"
    for key, name in FIXED.items():
        s = controls[key]
        ident = stage + "-" + key
        panels[ident] = (subject + " · " + name, s)
        extra = ""
        if result:
            extra = (f'<td id="gain-{key}">{fmt(result["gains"][key], True)}</td>'
                     f'<td>{state("test-"+key, result["tests"][key])}</td>')
        rows.append(f'<tr><th scope="row">{name}</th><td id="{ident}-loss">{fmt(s["loss"])}</td>'
                    f'<td>{fmt(s["regret"])}</td>{extra}</tr>')
    cols = ["选择规则", "损失", "距事后最优"] + (["配对 G4 收益", "判据"] if result else [])
    return (table(subject + "期刊上的固定对照", cols, rows)
            + f'<p>三种基础预测等权混合的损失为 <b id="{stage}-mixture">{fmt(mixture)}</b>。'
            '该参考方案不属于三选一的动作集合。</p>')


def development(q, panels):
    block = q["comparison"]
    controls = block["controls"]
    labels = list(ACTIONS.values())
    chosen = vector(block["constants"], 4)
    require(max(chosen) < 3 and len(q["losses"]) == 5)
    return f"""<section id="development"><h2><em>02</em>开发期刊上的对照</h2>
<p>依次留出一批，用其余三批拟合岭回归、选定最佳固定动作。四次选定的动作依次为
<b id="constants">{"、".join(labels[i] for i in chosen)}</b>。审核集最优按审核文章上的表现作选择。</p>
{control_table("dev", controls, block["mixture"], panels)}
<p class="note">逐次选择事后最优方案的损失为 <b id="oracle">{fmt(q["losses"][4])}</b>。
可改善空间是三种固定动作与审核集最优规则中最低的损失减去该值。事后最优使用了已知结果，只作为参考。</p></section>"""


def evaluation(result, held, panels):
    ci, tests = result["contrasts"], result["tests"]
    require(vector(ci["sizes"], 4) == held and result["pass_all"] is all(tests.values()))
    trajectory, effects, line_rows = [], [], []
    for key, name in ARMS.items():
        series = result["summary"][key]
        require(len(series) == 5)
        cells = []
        for g, obj in enumerate(series):
            ident = f"{key}-{g}"
            panels[ident] = (f"测试 · {name} G{g}", obj)
            cells.append(f'<td id="loss-{ident}">{fmt(obj["loss"])}</td>')
        trajectory.append(f'<tr><th scope="row">{name}</th>{"".join(cells)}</tr>')
    for key, label in EFFECTS.items():
        effect = ci["contrasts"][key]
        lo = number(effect["lower"])
        effects.append(f'<tr><th scope="row">{label}</th><td id="mean-{key}">{fmt(effect["mean"], True)}</td>'
                       f'<td id="lower-{key}" class="{"ok" if lo > 0 else "bad"}">{fmt(lo, True)}</td></tr>')
        for kind, desc in (("lines", "单线"), ("omit", "排除该线")):
            require(len(effect[kind]) == 3)
            cells = "".join(f'<td>{fmt(x, True)}</td>' for x in effect[kind])
            line_rows.append(f'<tr id="{kind}-{key}"><th scope="row">{label} · {desc}</th>{cells}</tr>')
    change = "　".join(name + " " + state("test-change-"+key, tests["change_"+key])
                      for key, name in ARMS.items() if key != "matched")
    return f"""<section id="evaluation"><h2><em>03</em>封存期刊上的独立评估</h2>
<p>三条修订线共用同一批测试期刊。G0 都从审核集最优规则开始，G1 至 G4 每轮修订一次审核规则。</p>
{table("三组规则的平均损失，越低越好", ["反馈条件", "G0", "G1", "G2", "G3", "G4"], trajectory)}
<h3>配对反馈组的改善有多大？</h3>
<p>前四行是相邻两代的损失下降。最后两行是配对反馈组从 G1 到 G4 的收益减去相应对照的收益。正值有利于配对反馈组。</p>
{table("六项配对收益与单侧同时下界", ["比较", "平均收益", "下界"], effects)}
<p>六项下界均大于零　{state("sustained", tests["sustained"])}　逐一排除修订线后两项组间收益仍均为正　{state("stable", tests["stable"])}</p>
<p>G1 到 G4 的平均收益超过对照　{change}</p>
<details><summary>逐条修订线与排除一条后的收益</summary>
{table("单线值与排除对应线后的双线平均值", ["比较", "线 1", "线 2", "线 3"], line_rows)}</details>
<p class="note">四个测试组内按期刊有放回重采样 {nat(ci["resamples"]):,} 次，六项共用抽样索引。单侧 Bonferroni 校正将 5% 分给六项比较。
下界仅反映给定支持样本、候选程序和审核规则下的期刊差异。三条修订线无法确定重新撰写规则的普遍可重复性。</p>
<h3>与固定规则相比</h3>
<p>配对反馈组 G4 相对保留现版和审核集最优各需至少降低 1 个损失单位，相对其余固定对照须严格降低。</p>
{control_table("test", result["fixed"], result["mixture"], panels, result)}
</section>"""


def action_view(panels, selected):
    options, levels = [], []
    for key, (name, obj) in panels.items():
        options.append(f'<option value="{key}"{" selected" if key == selected else ""}>{name}</option>')
        n = nat(obj["n"])
        counts = vector(obj["selected"], 3)
        require(sum(counts) == n)
        cards = []
        for j, (act, label) in enumerate(ACTIONS.items()):
            columns = [("selected", "已选"), ("harmful", "已选且有害"), ("strict", "选中独胜"),
                       ("opportunities", "独胜机会"), ("cost", "代价"), ("contribution", "收益贡献")]
            pairs = []
            for field, text in columns:
                value = obj[field][j]
                cell = fmt(value, field == "contribution") if field in ("cost", "contribution") else f"{nat(value):,}"
                pairs.append(f'<dt>{text}</dt><dd id="{key}-{act}-{field}">{cell}</dd>')
            cards.append(f'<article><h3>{label}</h3><dl>{"".join(pairs)}</dl></article>')
        levels.append(f'<div id="panel-{key}" data-choice="{key}"><p>{name}　共 <b id="{key}-n">{n:,}</b> 次选择，'
                      f'距事后最优 <b>{fmt(obj["regret"])}</b>。</p><div class="cards">{"".join(cards)}</div></div>')
    return f"""<section id="action-inspector"><div class="row"><h2>三种动作的实际使用</h2>
<label>查看规则<select id="reviewer">{"".join(options)}</select></label></div>
<div aria-live="polite">{"".join(levels)}</div>
<p class="note">这里按选择次数统计。{"每个反馈组各自汇总三条修订线。" if selected == "matched-4" else ""}独胜和有害只要求严格差异，不用筛查下限。
代价和相对保留的收益贡献均除以全部选择次数，包含没有选择该动作的情形。</p></section>"""


STYLE = """
:root{--ink:#16334b;--soft:#506578;--line:#cbdad9;--green:#00634d;--clay:#9c3a20;--card:#fffef9;
 color:var(--ink);background:#f1f5f3;font:16px/1.65 system-ui,"Microsoft YaHei",sans-serif}
*{box-sizing:border-box}body{max-width:73rem;margin:auto;padding:clamp(.5rem,2vw,1.75rem);font-size:.94rem;font-variant-numeric:tabular-nums}
section,header,footer{background:var(--card);padding:clamp(.78rem,2.4vw,1.75rem);border:1px solid var(--line);margin-bottom:1rem}
header{background:linear-gradient(#1165710c 1px,transparent 1px) 0 0/24px 24px,linear-gradient(90deg,#1165710c 1px,transparent 1px) 0 0/24px 24px,#e9f7f4;
 border:2px solid;box-shadow:4px 4px #bfd4d1}
.row,.legend,.brand{display:flex;gap:.55rem 1rem;flex-wrap:wrap;align-items:center;justify-content:space-between}
.brand{justify-content:flex-start;font:700 .85rem/1.4 monospace;color:var(--green);letter-spacing:.045rem}
h1,h2,h3{margin:0;line-height:1.4;text-wrap:balance}h1{font-size:clamp(1.38rem,3.1vw,2rem);margin:.88rem 0 .47rem}
h2{font-size:clamp(1.13rem,2.5vw,1.4rem)}h3{font-size:1rem;margin:1.15rem 0 .5rem}
em{font:bold .94rem monospace;background:#9ee7cc;padding:.13rem .25rem;box-shadow:2px 2px;border:1px solid;margin-right:.7rem;vertical-align:.08rem}
p{margin:.61rem 0;max-width:66rem}small,.note,caption,footer{font-size:.86rem;color:var(--soft)}
.ok{color:var(--green)}.bad{color:var(--clay)}b,td span{white-space:nowrap}
aside{margin:.8rem 0 .25rem;background:#fff6ea;border-left:4px solid var(--clay);padding:.67rem .9rem;font-size:.89rem}
ul{margin:.3rem 0 .48rem;padding-left:1.24rem}li::marker{color:var(--clay)}
.tiles,.cards,.columns{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.65rem;margin:.94rem 0}
.tiles div,article{padding:.6rem .8rem;background:#f5faf9;border:1px solid var(--line)}
.tiles strong{display:block;font-size:1.38rem}.columns{grid-template-columns:repeat(2,minmax(0,1fr));gap:1.55rem}
.gate{display:grid;grid-template-columns:minmax(0,1.9fr) minmax(0,1fr) minmax(4.3rem,max-content) 3rem;gap:.55rem;align-items:center;
 text-align:right;font-size:.88rem;padding:.49rem 0;border-bottom:1px solid var(--line)}
.gate>span:first-child{text-align:left}.track,.strip{height:.63rem;background:#dfe9e9;display:flex}
.gate>span:nth-child(3){white-space:nowrap}.gate:has(.bad) .track i{background:var(--clay)}
.track i,.strip i:nth-child(2),.legend span:nth-child(2)::before{background:#3270a4}
.strip i:first-child,.legend span:first-child::before{background:#8a99a5}
.strip i:last-child,.legend span:last-child::before{background:#107a62}
.strip{height:.92rem;margin:.8rem 0}.legend{justify-content:flex-start;font-size:.87rem}
.legend span::before{content:"";display:inline-block;width:.65rem;height:.65rem;margin-right:.38rem}
table{min-width:100%;border-collapse:collapse;font-size:.88rem}.scroll{max-width:100%;overflow-x:auto;margin:.85rem 0}
caption{text-align:left;margin-bottom:.48rem}td,th{padding:.46rem .62rem;border-bottom:1px solid var(--line);text-align:right;white-space:nowrap}
th:first-child{position:sticky;left:0;background:var(--card);text-align:left}thead th,thead th:first-child{background:#eaf2f2}
summary{cursor:pointer;color:#155a8a;font-weight:600;margin:.74rem 0}
label{display:flex;align-items:center;flex-wrap:wrap;gap:.54rem;font-size:.89rem;max-width:100%}
select{font:inherit;font-weight:600;color:inherit;background:var(--card);padding:.48rem;min-height:2.65rem;max-width:100%;
 border:1px solid;border-radius:2px;box-shadow:2px 2px;cursor:pointer}
:focus-visible{outline:3px solid #1962a9;outline-offset:2px}
.cards{grid-template-columns:repeat(3,minmax(0,1fr))}article h3{margin:.1rem 0 .5rem}dl{display:grid;grid-template-columns:1fr auto;
 gap:.24rem;margin:0;font-size:.88rem}dd{text-align:right;margin:0;font-weight:700}dt{color:var(--soft)}
@media(max-width:62rem){.columns{grid-template-columns:minmax(0,1fr);gap:0}}
@media(max-width:46rem){section{overflow-wrap:anywhere}.cards{grid-template-columns:minmax(0,1fr)}.tiles{grid-template-columns:repeat(2,minmax(0,1fr))}
 .tiles strong{font-size:1.1rem}.tiles div{padding:.45rem .52rem}.gate{font-size:.83rem}
 th,td{padding:.42rem .32rem;font-size:.8rem}label,select{width:100%}.legend{gap:.35rem .75rem}}
@media(max-width:30rem){.gate{grid-template-columns:minmax(0,1fr) max-content 2.65rem;gap:.33rem}
 .gate .track{grid-row:2;grid-column:1/-1;height:.29rem}
 th:first-child{position:static}.tiles small{font-size:.79rem}}
@media print{section,header,footer{border:none;padding:0}table,article,.gate{break-inside:avoid}.scroll{overflow:visible}}
"""

SCRIPT = """
const picker=document.getElementById('reviewer');
function refresh(){
 for(const node of document.querySelectorAll('[data-choice]')){
  node.hidden=node.dataset.choice!==picker.value;
 }
}
picker.addEventListener('change',refresh);
refresh();
"""


def render(flow, qualification, result=None):
    q = qualification
    sizes = vector(flow["sizes"], 8)
    notice, gate = eligibility(flow, q, sizes)
    panels = {}
    dev = development(q, panels)
    if result is not None:
        require(q["advance"])
        test = evaluation(result, sizes[4:], panels)
        status = state("evaluation-status", result["pass_all"])
        default = "matched-4"
    else:
        test = ""
        text = "暂无结果" if q["advance"] else "未进入评估"
        status = f'<b id="evaluation-status">{text}</b>'
        default = "dev-audit"
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>审核规则的三种选择 · VenusFactory2</title><style>{STYLE}</style></head><body>
<header><div class="brand"><svg aria-hidden="true" width="44" height="28" viewBox="0 0 22 14" shape-rendering="crispEdges">
<path fill="#16334b" d="M0 0h6v6H0zM8 0h6v6H8zM16 0h6v6h-6zM10 6h2v4h2v2h-2v2h-2v-2H8v-2h2z"/>
<path fill="#9ee7cc" d="M1 1h4v4H1zM17 1h4v4h-4z"/><path fill="#ffdc85" d="M9 1h4v4H9z"/></svg>
VENUSFACTORY2　/　SCIENTIST</div>
<h1>保留、采用或恢复，审核规则如何选择程序？</h1>
<p>面对已有的三版预测程序，智能体能否利用上一批反馈，改进下一轮的选择规则？研究考察文献标记预测。
所有损失和收益均按 Brier × 10,000 报告。损失越低越好。</p>
<div class="row"><div>资格筛查　{state("eligibility-status",q["advance"])}　
<b id="gate-score">{sum(q["checks"].values())}/{len(q["checks"])}</b></div><div>正式评估　{status}</div></div>
{notice}</header><main>{gate}{dev}{test}{action_view(panels, default)}</main>
<footer>筛查只判断是否有足够的比较机会。审核规则的修订按研究方案执行，恢复旧版是每次选择中的一个动作。
这些比较无法判定智能体能否提出更好的候选程序，也不能说明生物实验效果。</footer>
<script>{SCRIPT}</script></body></html>"""


def generate(folder, destination):
    def read(name, optional=False):
        p = Path(folder) / name
        require(not p.is_symlink())
        if optional and not p.exists():
            return None
        return json.loads(p.read_bytes())

    page = render(read("flow.json"), read("qualification.json"), read("result.json", True))
    with Path(destination).open("x", encoding="utf-8", newline="\n") as f:
        f.write(page)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("python -B -S program-review-view.py FOLDER NEW.html")
    generate(*sys.argv[1:])
