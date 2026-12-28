"""Local development report. Run python -B -S view.py new.html.

Read adjacent anonymous flow.json, support.json and optional learning.json,
assessment.json and exploratory.json. No network, third-party assets or overwrite.
"""
import json
from math import isfinite
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
FIELDS = ("hasLabsLinks", "hasDbCrossReferences")
ACTIONS = {"keep": "保留", "install": "采用修正", "restore": "恢复前版"}
BASE = ("W · 标题词模型", "J · 首组比例平滑", "H · 标题预测修正", "三者概率等权")
LIMITS = {"win": 12, "harm": 12, "exercised": 8, "within_parent": 8}
ARMS = {"matched": "配对反馈", "reassigned": "错配反馈", "absent": "无数值反馈"}

def check(ok):
    if not ok:
        raise ValueError("Invalid decision-updater summary")

def count(v):
    check(type(v) is int and v >= 0)
    return v

def num(v):
    check(type(v) in (int, float) and isfinite(v))
    return v

def vector(row, size, convert=count):
    check(type(row) is list and len(row) == size)
    return [convert(v) for v in row]

def project(flow, screen):
    """Pass only validated counts, losses and test flags to the page."""
    halves = vector(screen["halves"], 4, lambda row: vector(row, 2))
    displays = screen["displays"]
    check(len(displays) == 4 and all(type(p) is list and len(p) == 2 for p in displays))
    visible = [a != b for a, b in displays]
    n = count(flow["eligible"])
    check([sum(row) for row in halves] == vector(flow["waves"], 4) and sum(map(sum, halves)) == n)
    tests = screen["conditions"]
    rows = []
    allowed = {"total", "halves", "visible"}
    check(len(screen["endpoints"]) == len(flow["positive"]) == len(flow["positive_train"]) == 2)
    for i, raw in enumerate(screen["endpoints"]):
        row = {k: vector(raw[k], 3) for k in ("win", "harm", "exercised")}
        row["specific"] = vector(raw["specific"], 3, lambda v: vector(v, 3))
        for k in ("best_changed", "regret_changed", "displaced"):
            row[k] = count(raw[k])
            check(row[k] <= n)
        for j in range(3):
            check(row["win"][j] <= n and row["harm"][j] <= n)
            check(max(v[j] for v in row["specific"]) <= row["exercised"][j] <= row["harm"][j])
        row["baselines"] = vector(raw["baselines"], 4, num)
        row["room"], row["oracle"] = num(raw["room"]), num(raw["oracle"])
        check(abs(min(row["baselines"]) - row["oracle"] - row["room"]) < 2e-11)
        row["positive"] = vector(flow["positive"][i], 4)
        row["train"] = count(flow["positive_train"][i])
        keys = ["best_changed", "regret_changed", "room"]
        keys.extend(f"{a}_{k}" for a in ACTIONS for k in LIMITS)
        row["checks"] = {key: tests[f"{i}_{key}"] for key in keys}
        allowed.update(f"{i}_{key}" for key in keys)
        rows.append(row)
    check(set(tests) == allowed and all(type(v) is bool for v in tests.values()))
    check(screen["advance"] is all(tests.values()))
    return dict(rows=rows, n=n, halves=halves, visible=visible,
                **{k:count(flow[k]) for k in ("articles","training","groups","available","strict")},
                shared={k: tests[k] for k in ("total", "halves", "visible")},
                pass_count=sum(tests.values()), size=len(tests))

def overview(data, record, audit):
    """Keep paired internal choices separate from prospective program decisions."""
    if record is None or audit is None:
        return ""
    tests = record["qualification"]["tests"]
    last = record["rounds"][-1]
    journals = count(last["n"])
    check(journals == data["halves"][-1][1])
    paired = audit["matched"]
    step = paired["adjacent"][2]
    n = count(paired["stats"][2]["n"])
    check(n == count(paired["stats"][3]["n"]) == sum(count(s["pairs"]) for s in step["signals"]))
    changed = sum(count(s["changed"]) for s in step["signals"])
    worse = sum(count(s["worse"]) for s in step["signals"])
    rows = []
    for j, action, label in ((1,"install","采用"), (0,"refusal","保留"), (2,"restore","恢复")):
        cells = []
        for g in (2, 3):
            stat = paired["stats"][g]
            harmful, total = count(stat["harmful"][j]), count(stat["selected"][j])
            check(harmful <= total == last["tables"]["matched"][g]["taken"][j])
            cells.append(f'<td id="{action}-g{g}">{harmful:,}/{total:,}</td>')
        rows.append(f'<tr><th>{label}</th>{"".join(cells)}<td id="{action}-cost">{num(step["parts"][j]):+.3f}</td></tr>')
    decisions = sum(len(r["decisions"]) for r in record["rounds"])
    installs = sum(count(audit[k]["prospective"].get("install", 0)) for k in ARMS)
    available = sum(count(audit[k]["restore_available"]) for k in ARMS)
    best = sum(count(audit[k]["restore_best"]) for k in ARMS)
    check(installs <= decisions and best <= available <= decisions)
    restores = (f'<b id="missed-restores">{best}/{available}</b> 次中最优，均未被选择'
                if installs == decisions and best else f'{best} 次决策中最优')
    return f"""<section id="decision-summary"><h2><em>摘要</em>开发结果与事后分析</h2>
<p class="focus">信息检查 <b id="info-count">{data["pass_count"]}/{data["size"]}</b> 项通过，开发判据
<b id="development-count">{sum(tests.values())}/{len(tests)}</b> 项通过。
<strong id="transfer">{"开发达标" if all(tests.values()) else "开发未达标"}，现有证据尚不支持跨期刊迁移。</strong></p>
<div class="grid"><div><h3>配对反馈组 · 内部预测选择</h3>
<p>第四批共用 <b id="paired-journals">{journals}</b> 个期刊组。每代 <b id="internal-n">{n:,}</b> 次选择中，
G2 到 G3 有 <b id="switches">{changed}</b> 次改选，其中 <b id="switches-worse">{worse}</b> 次损失上升。</p>
<table><caption>有害次数 / 该动作总次数。损失变化为 G3 减 G2，单位为 Brier 损失的万分之一。</caption>
<thead><tr><th>动作</th><th>G2</th><th>G3</th><th>损失变化</th></tr></thead><tbody>{"".join(rows)}</tbody></table>
<p class="note">保留表示拒绝切换。计入其余损失变化 <b id="other-cost">{num(step["parts"][3]):+.3f}</b> 后，
总损失变化为 <b id="net-cost">{num(step["loss"]):+.3f}</b>。重复选择不增加独立期刊数。</p></div>
<div><h3>三组汇总 · 智能体的程序升级决策</h3>
<p>只统计有下一批期刊可检验的决定。撰写程序的智能体在 <b id="program-decisions">{decisions}</b> 次决定中
<b id="program-installs">{installs}</b> 次采用新程序。</p>
<p>其中 <b id="restore-options">{available}</b> 次可以恢复旧版。按下一批损失回看，恢复旧版在 {restores}。</p>
<p class="note">表中统计程序对期刊内预测方法的选择。智能体的升级决定按三种反馈条件、三条修订线和三个后续批次计数。两项任务合并展示，不随下方选择改变。</p></div></div></section>"""

def assessment(record):
    if record is None:
        return ""
    summary = record["qualification"]
    tests = summary["tests"]
    check(all(type(t) is bool for t in tests.values()) and summary["advance"] is all(tests.values()))
    last = record["rounds"][-1]
    check(last["wave"] == 4)
    usage = record["accounting"]["all"]
    tokens = usage["usage"]["total_tokens"]
    status = "达标" if summary["advance"] else "未达标"
    rows = []
    for key, name in ARMS.items():
        scores = last["tables"][key]
        check(len(scores) == 4)
        for g, s in enumerate(scores):
            cells = "".join(f'<td id="{key}-{g}-{k}">{num(s[k]):.6f}</td>' for k in ("loss","A","F","C"))
            rows.append(f'<tr><th>{name} G{g}</th>{cells}</tr>')
    return f"""<section id="assessment"><h2>后续开发比较 · 第四批</h2>
<p>后续判据　<b id="assessment-pass">{status}</b>，满足 {sum(tests.values())} / {len(tests)} 项。
有效提交 <b id="valid">{count(usage["valid"])}</b> / {count(usage["n"])}，
总 token <b id="tokens">{"缺失" if tokens is None else count(tokens)}</b>。</p>
<div class="scroll" tabindex="0" role="region" aria-label="第四批开发比较"><table>
<caption>两项任务的汇总，不随上方选择改变。以下单位为 Brier 损失的万分之一。</caption>
<thead><tr><th>修订方式</th><th>损失</th><th>A</th><th>F</th><th>C</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>
<p>用正确配对的新审核记录拟合后，A 表示相对原规则的损失下降，F 相对错配记录，C 相对屏蔽记录。
只看 C 无法区分规则是否真的利用了反馈内容。</p>
<p class="note">各版本共用第四批期刊，G4 之后没有新的开发批次可供这一比较。这些结果不能代替独立迁移检验。</p></section>"""

def card(key, label):
    return f'<div><span>{label}</span><b id="{key}"></b></div>'

def bar(key, label, limit):
    return (f'<div class="bar"><span>{label}</span><span class="track" aria-hidden="true">'
            f'<i id="fill-{key}"></i><em id="mark-{key}"></em></span>'
            f'<span><b id="{key}"></b> / {limit}</span><small id="pass-{key}"></small></div>')

def action_cards():
    return "".join(f'<article><h3>{label}</h3>'
                   + bar(a + "-win", "独胜", 12) + bar(a + "-harm", "有害", 12)
                   + bar(a + "-exercised", "已选且有害", 8) + '</article>'
                   for a, label in ACTIONS.items())

def parents():
    rows = []
    for a, label in ACTIONS.items():
        cols = "".join(f'<td id="{a}-parent-{i}"></td>' for i in range(1, 4))
        rows.append(f'<tr><th>{label}</th>{cols}<td id="{a}-within_parent"></td>'
                    f'<td id="pass-{a}-within_parent"></td></tr>')
    return "".join(rows)

def waves():
    return "".join(f'<tr><th>第 {i} 批</th><td id="fit-{i}"></td><td id="test-{i}"></td>'
                   f'<td id="different-{i}"></td></tr>' for i in range(1, 5))

def forecasts():
    return "".join(f'<div class="loss"><span>{label}</span><span class="track" aria-hidden="true">'
                   f'<i id="level-{i}"></i></span><b id="baseline-{i}"></b></div>'
                   for i, label in enumerate(BASE))

STYLE = """
:root{--ink:#162f47;--green:#006651;--muted:#4c6277;--clay:#9f4125;--blue:#246396;--paper:#fffef9;
 --line:#cedddc;color:var(--ink);background:#f1f5f2;font:16px/1.6 system-ui,"Microsoft YaHei",sans-serif}
*{box-sizing:border-box}body{margin:auto;padding:clamp(.5rem,2.3vw,1.8rem);max-width:74rem;font-size:.94rem;font-variant-numeric:tabular-nums}
header,section,footer{padding:clamp(.83rem,2.2vw,1.65rem);background:var(--paper);border:1px solid var(--line);margin-bottom:1rem}
header{background:linear-gradient(#23648c13 1px,transparent 1px) 0 0/24px 24px,linear-gradient(90deg,#23648c13 1px,transparent 1px) 0 0/24px 24px,#ebf8f5;
 border:2px solid var(--ink);box-shadow:4px 4px #bdd2d1}
h1,h2,h3,p{margin:0}h1,h2,h3{line-height:1.4;text-wrap:balance}p{margin:.6rem 0;max-width:65rem}
h1{font-size:clamp(1.39rem,3.2vw,2rem);margin:.75rem 0}h2{font-size:clamp(1.12rem,2.4vw,1.35rem)}h3{font-size:1rem}
h2 em{font:700 .95rem monospace;padding:.12rem .28rem;background:#95e6c7;box-shadow:2px 2px;border:1px solid;margin-right:.64rem;vertical-align:.06rem}
small,.note,summary,footer,caption{font-size:.85rem;color:var(--muted)}
.head,.brand,label{display:flex;align-items:center;gap:.62rem 1rem;flex-wrap:wrap}.head{justify-content:space-between}
.brand{font:bold .86rem/1.4 monospace;letter-spacing:.045rem;color:var(--green)}
select,#advance{font:inherit;background:var(--paper);padding:.4rem .65rem;box-shadow:2px 2px;border:1px solid;border-radius:2px}
select{max-width:100%;color:inherit;cursor:pointer;min-height:2.65rem;font-weight:500}
#advance{font-weight:700}label{font-size:.89rem;font-weight:600}
:focus-visible{outline:3px solid var(--blue);outline-offset:3px}
[data-pass=true]{color:var(--green)}[data-pass=false]{color:var(--clay)}
.stats,.cards,.grid{display:grid;gap:.65rem;grid-template-columns:repeat(4,minmax(0,1fr));margin:.9rem 0}
.cards{grid-template-columns:repeat(3,minmax(0,1fr))}.grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:1.65rem}
.grid>*{min-width:0}.stats>div,article{padding:.6rem .72rem;border:1px solid var(--line);background:#f6faf9}
header .stats div{background:var(--paper)}.stats span{font-size:.84rem;color:var(--muted)}
.stats b{display:block;font-size:1.28rem}.focus{padding:.34rem .68rem;border-left:4px solid #70baa9;background:#ebf6f3}
.bar,.loss{display:grid;grid-template-columns:5rem minmax(0,1fr) 4.35rem 2.75rem;gap:.47rem;align-items:center;
 padding:.55rem 0;border-bottom:1px solid var(--line);font-size:.84rem}
.bar>span:last-of-type,.bar small,.loss b{text-align:right;white-space:nowrap}.bar small{font-size:.81rem}
.bar:last-child{border-bottom:0}.track{display:block;height:.72rem;position:relative;background:#dce8e8}
.track i{display:block;height:100%;background:var(--blue)}
.track em{position:absolute;top:-.22rem;bottom:-.22rem;width:2px;background:var(--ink)}
.loss{grid-template-columns:9rem minmax(0,1fr) 5.7rem}.loss .track i{background:var(--green)}
.scroll{overflow-x:auto;max-width:100%;margin:.65rem 0}table{min-width:100%;border-collapse:collapse;font-size:.855rem}
caption{text-align:left;margin-bottom:.5rem}
td,th{text-align:right;padding:.44rem .54rem;border-bottom:1px solid var(--line);white-space:nowrap;word-break:normal;overflow-wrap:normal}
th:first-child{position:sticky;left:0;background:var(--paper);text-align:left}thead th,thead th:first-child{background:#edf3f2}
#decision-summary .grid{margin:1rem 0 0}#decision-summary b{white-space:nowrap}
#decision-summary td,#decision-summary th{padding:.38rem .18rem;font-size:clamp(.77rem,2vw,.88rem)}
#decision-summary td:last-child,#net-cost{font-weight:700;color:var(--blue)}
details{margin-top:.8rem}summary{color:var(--blue);cursor:pointer;font-weight:600}
@media(max-width:65rem){.cards,.grid{grid-template-columns:minmax(0,1fr);gap:1rem}}
@media(max-width:42rem){.stats{grid-template-columns:repeat(2,minmax(0,1fr));gap:.45rem}
 .stats>div{padding:.4rem .54rem}.stats b{font-size:1.03rem}
 label,select{width:100%}.bar{grid-template-columns:4.6rem minmax(0,1fr) 3.95rem 2.6rem;gap:.34rem;font-size:.79rem}
 .bar small{font-size:.77rem}.loss{grid-template-columns:minmax(0,1fr) 5.55rem}
 .loss .track{grid-column:1/-1;grid-row:2}.loss b{grid-column:2;grid-row:1}
 article{padding:.6rem .52rem}th,td{padding:.36rem .4rem;font-size:.81rem}}
@media print{body{padding:0}article,table,.stats{break-inside:avoid}}
"""

SCRIPT = """
const el=id=>document.getElementById(id), data=JSON.parse(el('data').textContent);
const text=(id,s)=>{el(id).textContent=s};
function value(id,x,places){
 const e=el(id);e.title=String(x);e.dataset.value=String(x);
 e.textContent=places===undefined?x.toLocaleString('en-US'):x.toFixed(places);
}
function flag(id,b){el(id).dataset.pass=String(b);text(id,b?'达标':'未达标')}
function bar(id,x,limit,pass){
 value(id,x);flag('pass-'+id,pass);
 const max=Math.max(limit*1.5,x*1.08);
 el('fill-'+id).style.width=100*x/max+'%';el('mark-'+id).style.left=100*limit/max+'%';
}
function update(){
 const r=data.rows[el('endpoint').selectedIndex], tests=r.checks;
 value('endpoint-passed',Object.values(tests).filter(Boolean).length);
 value('displaced',r.displaced);value('positive-train',r.train);
 r.positive.forEach((x,i)=>value('positive-'+i,x));
 ['keep','install','restore'].forEach((a,i)=>{
   for(const key of ['win','harm','exercised'])bar(a+'-'+key,r[key][i],key==='exercised'?8:12,tests[a+'_'+key]);
   const col=r.specific.map(row=>row[i]);
   col.forEach((x,p)=>value(a+'-parent-'+(p+1),x));
   value(a+'-within_parent',Math.max(...col));flag('pass-'+a+'-within_parent',tests[a+'_within_parent']);
 });
 for(const k of ['best_changed','regret_changed'])bar(k,r[k],20,tests[k]);
 r.baselines.forEach((x,i)=>{
   value('baseline-'+i,x,7);
   el('level-'+i).style.width=100*x/Math.max(.00001,...r.baselines)+'%';
 });
 value('best',Math.min(...r.baselines),7);value('oracle',r.oracle,7);
 value('room',r.room,7);flag('pass-room',tests.room);
 if(r.curves){
  const method=el('method').value;
  r.curves[method].forEach((point,i)=>{
   for(const [field,v] of Object.entries(point))value(field+'-'+(i+1),v,7);
   text('positiveF-'+(i+1),point.F>0?'是':point.F<0?'否':'为零');
  });
  for(const k of ['A','F']){
   const [delta,lo,hi]=r.bounds[method+'_'+k];
   text('delta-'+k,delta+' ['+lo+', '+hi+']');
  }
 }
 text('raw-loss',[...r.baselines,r.oracle,r.room].map(x=>x.toFixed(12)).join(' / '));
}
flag('advance',data.pass_count===data.size);
value('passed',data.pass_count);value('checks',data.size);
bar('min-half',Math.min(...data.halves.flat()),20,data.shared.halves);
bar('visible',data.visible.filter(Boolean).length,4,data.shared.visible);
bar('total',data.n,160,data.shared.total);
data.halves.forEach(([a,b],i)=>{
 value('fit-'+(i+1),a);value('test-'+(i+1),b);text('different-'+(i+1),data.visible[i]?'不同':'相同');
});
for(const key of ['articles','training','groups'])value(key,data[key]);
value('eligible',data.n);
el('endpoint').addEventListener('change',update);el('method')?.addEventListener('change',update);update();
"""

METHODS = {"start": "初始残差规则", "ridge": "直接岭回归", "harm": "只给错误赋值", "presence": "常数负对照"}

def learning_section(data, record):
    if record is None or record["status"] == "insufficient":
        note = "至少一批不足两个支持期刊组。" if record else "未提供此项分析。"
        return f'<section id="learning"><h2>固定规则的支持量对照</h2><p>{note}不影响主判据。</p></section>'
    check(record["status"] == "observed" and len(record["results"]) == 2)
    check(record["targets"] == [x[1] for x in data["halves"]])
    rows = []
    for i, sizes in enumerate(record["sizes"], 1):
        check(sizes == [max(2, n*i//4) for n, _ in data["halves"]])
        cells = "".join(f'<td id="{key}-{i}"></td>' for key in ("A","F","positiveF","C","loss"))
        rows.append(f'<tr><th>{i*25}%</th><td id="size-{i}">{sum(sizes)}</td>{cells}</tr>')
    check(len(rows) == 4)
    for item, raw in zip(data["rows"], record["results"], strict=True):
        item["curves"] = {k: vector(raw["curves"][k], 4, lambda point:
                           {f:num(point[f]) for f in ("A","F","C","loss")}) for k in METHODS}
        item["bounds"] = {k:vector(raw["intervals"][k], 3, num)
                          for m in METHODS for k in (m+"_A",m+"_F")}
    opts = "".join(f'<option value="{key}">{label}</option>' for key,label in METHODS.items())
    return f"""<section id="learning"><div class="head"><h2>补充对照 · 固定规则能否利用更多审核记录？</h2>
<label>固定规则<select id="method">{opts}</select></label></div>
<p>每批按比例取前半批期刊组，向下取整且至少取两组。四批分别拟合，同一批的后半组始终不变，合计留出 {sum(record["targets"])} 个期刊组。</p>
<p>使用正确配对的新记录，相比保留父规则少损失 A，相比错配记录少损失 F，相比屏蔽记录少损失 C。
F 为正表示正确配对的损失更低，仅看 C 不能判断是否用到了反馈内容。</p>
<div class="scroll" tabindex="0" role="region" aria-label="四档支持量对照"><table>
<caption>单位为 Brier 损失的万分之一。支持组数为四批之和。F 的方向按报告精度显示。</caption>
<thead><tr><th>比例</th><th>支持组数</th><th>A</th><th>F</th><th>F &gt; 0</th><th>C</th><th>损失</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>
<p class="focus">全量减四分之一　A <b id="delta-A"></b>　F <b id="delta-F"></b></p>
<p class="note">括号为各批内配对重采样目标期刊组 10,000 次的描述性 95% 区间。区间以当前支持样本为条件。规则本身没有演化，结果不改变主判据。</p></section>"""

def render(flow, support, learning=None, extra=None, exploratory=None):
    data = project(flow, support)
    secondary = learning_section(data, learning)
    raw = json.dumps(data, allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    opts = "".join(f'<option>{key}</option>' for key in FIELDS)
    ties = "、".join(map(str, vector(flow["ties"], 3)))
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>链接标记预测 · 开发期信息检查</title><style>{STYLE}</style></head><body>
<header><div class="head"><div class="brand">
<svg width="48" height="32" viewBox="0 0 24 16" aria-hidden="true" shape-rendering="crispEdges">
<path fill="#162f47" d="M0 0h10v7H0zM0 9h10v7H0zM14 0h10v7H14zM14 9h10v7H14z"/>
<path fill="#95e6c7" d="M1 1h8v5H1zM15 10h8v5h-8z"/><path fill="#ffe497" d="M15 1h8v5h-8z"/></svg>
SCIENTIST　/　开发期信息检查</div><div>信息检查　<b id="advance"></b></div></div>
<h1>现有反馈足以研究何时更换预测方法吗？</h1>
<p>按 2009 年发表的文献分组，预测 Europe PMC 在检索时是否记录了两种链接标记。两项任务共用同一批文章。
共有 <b id="passed"></b> / <b id="checks"></b> 项达标，须全部达到下限才满足启动后续程序修订研究的条件。</p>
<div class="stats">{card("articles","检索记录")}{card("training","标题模型拟合篇数")}{card("groups","开发期刊组")}{card("eligible","满 16 篇的期刊组")}</div>
<p class="note">按 ISSN 计数，每组只算一次。两种起点、三个父规则和两项任务均不增加独立样本数。不同 ISSN 仍可能相关。</p></header>
<noscript>请启用本地 JavaScript 查看交互读数。</noscript><main>
{overview(data, extra, exploratory)}
<section><div class="head"><h2><em>01</em>动作机会与实际受损</h2>
<label>链接标记<select id="endpoint">{opts}</select></label></div>
<p aria-live="polite">本项任务达标 <b id="endpoint-passed"></b> / 15 项。至少一个起点发生过替换的期刊组有 <b id="displaced"></b> 个，只有替换过才有恢复选项。</p>
<p>每组前 16 篇依次分成四组。前四篇估计本刊标记率，第二组比较标题模型与本刊估计，只有损失更低才替换。第三组补充审核，随后决定对最后四篇使用哪种方法。</p>
<div class="cards">{"".join(action_cards())}</div>
<p class="note">数字为期刊组数 / 下限，竖线为下限，每条按自身数值和下限缩放。两种起点取并集。独胜要求比次优至少少损失 0.002。
切换有害指比保留多损失至少 0.002，保留有害指错过至少 0.002 的改善。</p>
<h3>哪条父规则真正选了有害动作？</h3>
<div class="scroll" tabindex="0" role="region" aria-label="分父规则的实际受损期刊数"><table>
<caption>上方“已选且有害”合并三条父规则。下表每行还须有单条规则达到 8 个期刊组，不能用并集代替。</caption>
<thead><tr><th>动作</th><th>规则 1</th><th>规则 2</th><th>规则 3</th><th>最多</th><th>判据</th></tr></thead>
<tbody>{parents()}</tbody></table></div>
<details><summary>规则与标记计数</summary>
<p>三条父规则分别按 (b+c)/2、c、(b+3c−d)/4 评分。b 和 c 是选项在第二、三组相对当前方法减少的损失，d 是两者对最后四篇的预测均方差。</p>
<p>拟合文献中标记为 Y 的有 <b id="positive-train"></b> 篇。开发样本四组依次有 <b id="positive-0"></b>、<b id="positive-1"></b>、<b id="positive-2"></b>、<b id="positive-3"></b> 篇，每组共 {4*data["n"]} 篇。</p></details></section>
<section><h2><em>02</em>错配反馈改变了多少决策信息？</h2>
<p>在每批的前后两半内分别轮换，把每个期刊最后四篇的两项标记一起移给下一期刊。保留预测值与前十二篇信息，重新计算各方案的损失。</p>
<div class="grid"><div><h3>所选任务 · 期刊组数</h3>
{bar("best_changed","最优项改变",20)}{bar("regret_changed","落后判定改变",20)}
<p class="note">“落后判定改变”指至少一个原父规则的已选动作在错配前后从最优变为落后，或从落后变为最优。只看最优集合改变还不够。</p>
<h3>两项任务共用的条件</h3>{bar("total","总期刊组",160)}{bar("min-half","最小半批",20)}{bar("visible","摘要不同",4)}</div>
<div class="scroll" tabindex="0" role="region" aria-label="每批期刊数与摘要差异"><table>
<caption>每批前半用于拟合更新，后半检查决策。摘要不同只说明错配后的汇总发生变化。</caption>
<thead><tr><th>批次</th><th>前半</th><th>后半</th><th>两份摘要</th></tr></thead><tbody>{waves()}</tbody></table></div></div></section>
<section><h2><em>03</em>事后选对方案，最多能比固定预测少损失多少？</h2>
<div class="stats">{card("best","最佳固定损失")}{card("oracle","事后择优损失")}{card("room","可改善空间")}{card("pass-room","下限 0.002")}</div>
<div class="grid"><div>{forecasts()}</div><div>
<p>Brier 损失为预测概率和实际标记之差的平方均值，越低越好。横条从零起算。修正方法按首组预测误差调整标题概率。</p>
<p>改善空间等于最佳固定方法的平均损失减去逐次选择最佳可用方案的平均损失。固定方法不受动作可用性的限制，因此差值可能为负。事后择优需要知道结果，无法直接部署。</p></div></div>
<details><summary>原始精度读数</summary><p class="note">按 W、J、H、三者等权、事后择优、改善空间排列。判据取自舍入前的计算。</p><p id="raw-loss"></p></details></section>
{secondary}{assessment(extra)}
</main><footer>开发区可用文献 {data["available"]:,} 篇，其中 {data["strict"]} 个合格组的三次分组边界日期均严格递增，各边界同日的组数依次为 {ties}。
发表顺序不代表链接当时已存在。标记不反映内容质量或实验表现。即使通过上述条件，也不能证明智能体持续改进或迁移到新期刊。</footer>
<script type="application/json" id="data">{raw}</script><script>{SCRIPT}</script></body></html>"""

def generate(destination):
    def load(name, optional=False):
        path = HERE / name
        check(not path.is_symlink())
        if optional and not path.exists():
            return None
        return json.loads(path.read_bytes())

    extra = load("assessment.json", True)
    page = render(load("flow.json"), load("support.json"), load("learning.json", True), extra,
                  load("exploratory.json", True) if extra is not None else None)
    with Path(destination).open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(page)

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("python -B -S view.py output.html")
    generate(sys.argv[1])
