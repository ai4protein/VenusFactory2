"""Offline, aggregate-only viewer for the archived program audit.

Run python -B -S view.py /path/to/new.html. Read adjacent results.json
and diagnosis.json only. A destination is required and never overwritten.
"""
import json
import math
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
MODES = {"ordinary": "常规抽取 · 主分析", "diverse": "名单差异优先 · 诊断", "full": "完整面板 · 参考"}
ROLES = {"keep": "保留", "install": "安装", "restore": "恢复"}
EVENTS = {"sole_win": "独胜", "harm": "有害", "regret": "未达最优", "sole_worst": "独自最差"}
CHANGES = {"triple": "三项命中数", "relative": "相对保留的增益", "sign": "增益方向",
           "optimal": "最优动作集合", "mistake": "原动作是否失去最优"}
REFERENCES = {
    "keep": "保留当前程序", "archived": "沿用历史动作",
    "start": "起始程序 G0", "word": "词", "bigram": "相邻词对",
    "trigram": "字符三元组", "logistic": "词逻辑回归",
}
SUPERVISED = {"intercept": "仅截距", "menu": "仅菜单", "full": "菜单与共享特征"}
RULES = {
    "total_journals": "期刊组数", "oracle_room": "相对最佳固定动作的上限增益",
    "changed_journals": "同菜单错配改变最优集合的期刊组",
    "changed_bins": "同菜单错配改变的条件分组",
}
for role, label in ROLES.items():
    RULES[role + "_win"] = label + "独胜的期刊组"
    RULES[role + "_harm"] = label + "有害的期刊组"
    RULES[role + "_harm_exercised"] = "历史上选择" + label + "且有害的期刊组"


def require(ok):
    if not ok:
        raise ValueError("Invalid or inconsistent program audit summary")


def count(x):
    require(type(x) is int and x >= 0)
    return x


def number(x, minimum=0):
    require(type(x) in (int, float) and math.isfinite(x) and minimum <= x <= 2)
    return x


def counts(row, total):
    require(type(row) is list and len(row) == 3)
    values = [count(x) for x in row]
    require(sum(values) == total)
    return values


def rotation(source, rows, journals):
    out = {k: count(source[k]) for k in ("max_cross", "bins", "changed_bins", "changed_menus")}
    require(out["changed_bins"] <= out["bins"] <= rows and out["max_cross"] <= rows)
    for k in CHANGES:
        event = {x: count(source[k][x]) for x in ("n", "journals")}
        require(event["journals"] <= min(journals, event["n"]) and event["n"] <= rows)
        out[k] = event
    return out


def panel(raw, full):
    rows, journals = count(raw["rows"]), count(raw["journals"])
    require(rows >= journals > 1)
    output = dict(rows=rows, journals=journals, pairs=counts(raw["pairs"], rows),
                  values=counts(raw["values"], rows), historic=number(raw["historic"]),
                  oracle=number(raw["oracle"]), roles={})
    require(type(raw["constant"]) is list and len(raw["constant"]) == 3)
    output["constant"] = [number(x) for x in raw["constant"]]
    output["ceiling"] = {k: number(raw["ceiling"][k]) for k in ("keep", "role", "by_menu")}
    for name in ROLES:
        role = {}
        for kind in EVENTS:
            source = raw["roles"][name][kind]
            d = {k: count(source[k]) for k in ("count", "journals", "exercised", "exposed")}
            require(d["exposed"] <= d["journals"] <= journals)
            require(d["exposed"] <= d["exercised"] <= d["count"] <= rows)
            require(d["journals"] <= d["count"])
            role[kind] = d
        output["roles"][name] = role
    if not full:
        for key in ("same", "pooled"):
            output[key] = rotation(raw[key], rows, journals)
    return output


def project(report):
    """Allowlist numeric summaries; ignore extra fields or provenance text."""
    result = {k: panel(report[k], k == "full") for k in MODES}
    result.update({key: count(report[key]) for key in
                   ("menus", "programs", "distinct", "common_mix", "initial_restore")})
    result["moves"] = counts(report["moves"], result["menus"])
    require(result["ordinary"]["rows"] == result["diverse"]["rows"])
    require(result["full"]["rows"] == result["ordinary"]["rows"] * result["menus"])
    require(len({result[key]["journals"] for key in MODES}) == 1)
    tests = {k: report["criteria"]["tests"][k] for k in RULES}
    require(all(type(x) is bool for x in tests.values()))
    require(report["criteria"]["advance"] is all(tests.values()))
    result.update(tests=tests, advance=all(tests.values()))
    controls = {}
    for key in (*SUPERVISED, *REFERENCES):
        data = report["full"]["comparators"][key]
        omit = data["omission"]
        require(type(omit) is list and len(omit) == 2)
        row = dict(hits=number(data["hits"]), gain=number(data["gain"], -2),
                   omission=[number(x, -2) for x in omit])
        require(row["omission"][0] <= row["omission"][1])
        if key in SUPERVISED:
            row["actions"] = counts(data["actions"], result["full"]["rows"])
        controls[key] = row
    result["baselines"] = controls
    return result


def select(key, title, choices):
    options = "".join(f'<option value="{k}">{v}</option>' for k, v in choices.items())
    return f'<label>{title}<select id="{key}">{options}</select></label>'


def cell(key, label):
    return f'<div><span>{label}</span><b id="{key}"></b></div>'


def agreement(key, label):
    bars = "".join(f'<i id="{key}-bar-{i}"></i>' for i in range(1, 4))
    labels = "".join(f'<span>{v} <b id="{key}-{i}"></b></span>'
                     for i, v in enumerate(("全同", "两种", "三种"), 1))
    return (f'<div><h3>{label}</h3><div class="stack" aria-hidden="true">{bars}</div>'
            f'<div class="categories">{labels}</div></div>')


def action_cards():
    cards = []
    for role, label in ROLES.items():
        groups = []
        for k, name in (("win", "独胜"), ("harm", "有害"), ("taken", "已选且有害")):
            groups.append(f'<div class="stat"><span>{name}</span><div class="rail" aria-hidden="true">'
                          f'<i id="{k}-bar-{role}" class="{k}"></i></div><b id="{k}-{role}"></b></div>')
        cards.append(f'<article><h3>{label}</h3>{"".join(groups)}</article>')
    return "".join(cards)


def details_table():
    rows = []
    for key, label in EVENTS.items():
        cells = "".join(f'<td id="{key}-{field}"></td>' for field in
                        ("count", "journals", "exercised", "exposed"))
        rows.append(f'<tr><th scope="row">{label}</th>{cells}</tr>')
    return ('<div class="scroll" tabindex="0" role="region" aria-label="所选动作的全部机会与历史选择"><table>'
            '<thead><tr><th>情形</th><th>记录数</th><th>期刊组</th><th>已选记录</th><th>已选期刊组</th>'
            f'</tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


def changes():
    return "".join(f'<div class="shift"><span>{text}</span><b id="change-{key}"></b>'
                   f'<b id="journals-{key}"></b></div>' for key, text in CHANGES.items())


def controls():
    rows = []
    for key, title in {**SUPERVISED, **REFERENCES}.items():
        rows.append(f'<tr><th scope="row">{title}</th><td id="hits-{key}"></td>'
                    f'<td id="gain-{key}"></td><td id="omit-{key}"></td>'
                    f'<td id="actions-{key}"></td></tr>')
    return ('<div class="scroll" tabindex="0" role="region" aria-label="完整面板基线表"><table>'
            '<thead><tr><th>方法</th><th>命中数</th><th>较保留增益</th><th>每次去掉一组后的增益范围</th>'
            f'<th>保留 / 安装 / 恢复</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>')


def criteria():
    rows = []
    for key, label in RULES.items():
        threshold = {"total_journals": "24", "oracle_room": "0.02"}.get(key, "8")
        rows.append(f'<tr><th scope="row">{label}</th><td id="actual-{key}"></td>'
                    f'<td>{threshold}</td><td id="pass-{key}"></td></tr>')
    return ('<div class="scroll" tabindex="0" role="region" aria-label="常规抽取的预设判据"><table class="criteria">'
            '<thead><tr><th>判据</th><th>实际</th><th>下限</th><th>状态</th></tr></thead>'
            f'<tbody>{"".join(rows)}</tbody></table></div>')


STYLE = """
:root{--ink:#172f45;--muted:#4b6476;--sea:#006858;--blue:#246298;--clay:#a14224;
 --line:#cddcdd;--paper:#fffefa;--mint:#9ee7cb;color:var(--ink);background:#f1f5f3;
 font:16px/1.62 system-ui,"Microsoft YaHei",sans-serif}
*{box-sizing:border-box}
body{margin:auto;max-width:72rem;padding:clamp(.5rem,2.3vw,1.8rem);
 font-size:.94rem;font-variant-numeric:tabular-nums}
header,section,footer{background:var(--paper);border:1px solid var(--line);
 padding:clamp(.83rem,2.2vw,1.7rem);margin-bottom:1.05rem}
header{border:2px solid var(--ink);box-shadow:4px 4px #bed5d3;
 background:linear-gradient(#24628b12 1px,transparent 1px) 0 0/24px 24px,
 linear-gradient(90deg,#24628b12 1px,transparent 1px) 0 0/24px 24px,#eaf8f5}
h1,h2,h3,p{margin:0}h1,h2,h3{line-height:1.4;text-wrap:balance}
h1{font-size:clamp(1.38rem,3.4vw,2.02rem);margin:.65rem 0}
h2{font-size:clamp(1.12rem,2.35vw,1.38rem)}
h2 em{display:inline-block;font:700 .94rem monospace;margin-right:.68rem;vertical-align:.06rem;
 padding:.14rem .32rem;background:var(--mint);box-shadow:2px 2px;border:1px solid}
h3{font-size:1rem}
p{margin:.55rem 0;max-width:65rem}
.note,small,summary,footer{font-size:.85rem;color:var(--muted)}
.head,.brand,.controls,.categories{display:flex;align-items:center;flex-wrap:wrap;gap:.65rem 1.05rem}
.head,.categories{justify-content:space-between}
.brand{font:bold .86rem/1.4 monospace;color:var(--sea);letter-spacing:.045rem}
label{display:flex;align-items:center;font-size:.89rem;gap:.55rem;font-weight:600}
select,button{border:1px solid var(--ink);box-shadow:2px 2px var(--ink);background:white;color:inherit;
 border-radius:2px;cursor:pointer;padding:.4rem .65rem;font:inherit;font-weight:400;min-height:2.58rem}
#reset{background:#ffe394;font-size:.875rem;padding-inline:1rem}
:focus-visible{outline:3px solid var(--blue);outline-offset:3px}
#advance{display:inline-block;padding:.2rem .52rem;background:var(--paper);border:1px solid;
 font-size:.88rem;box-shadow:2px 2px}
[data-pass=true],.positive{color:var(--sea)}
[data-pass=false],.negative{color:var(--clay)}
.stats,.grid,.cards{display:grid;gap:.65rem;grid-template-columns:repeat(4,minmax(0,1fr));margin:.85rem 0}
.grid{grid-template-columns:repeat(2,minmax(0,1fr));gap:1.6rem;margin:1.25rem 0}
.cards{grid-template-columns:repeat(3,minmax(0,1fr));margin-top:1rem}
.stats>div,article{padding:.62rem .75rem;border:1px solid var(--line);background:#f7faf8;min-width:0}
header .stats>div{background:var(--paper)}
.stats span{color:var(--muted);font-size:.85rem}
.stats b{display:block;font:700 clamp(1.15rem,2.2vw,1.57rem)/1.45 ui-monospace,monospace;
 overflow-wrap:normal;white-space:nowrap}
.stats.three{grid-template-columns:repeat(3,minmax(0,1fr))}
.focus{background:#eaf6f2;border-left:4px solid #65bca8;padding:.35rem .68rem}
.stack{display:flex;height:1.2rem;margin:.72rem 0;background:#e1e8e9}
.stack i:first-child,.categories span:first-child:before{background:#3f6382}
.stack i:nth-child(2),.categories span:nth-child(2):before{background:#3c9d8d}
.stack i:last-child,.categories span:last-child:before{background:#e8ac4c}
.categories{font-size:.87rem;gap:.45rem .6rem}
.categories span{white-space:nowrap}
.categories span:before{content:"";display:inline-block;width:.58rem;height:.58rem;margin-right:.32rem}
.action-detail{margin-top:1.15rem}
article h3{padding-bottom:.42rem;border-bottom:1px solid var(--line)}
.stat,.reward{display:grid;grid-template-columns:5rem minmax(0,1fr) 2.45rem;gap:.6rem;
 align-items:center;font-size:.85rem;margin:.65rem 0}
.stat b,.reward b{text-align:right}
.rail{height:.68rem;position:relative;background:#dfebea}
.rail i{display:block;height:100%;background:var(--blue)}.rail .win{background:var(--sea)}
.rail .harm{background:#d28c6b}.rail .taken,.rail .down{background:var(--clay)}
.rail .zero{background:var(--muted);transform:translateX(-50%)}
.reward{grid-template-columns:6.8rem minmax(0,1fr) 5.7rem;margin:.72rem 0}
.reward .rail i{position:absolute;top:0}
.reward .rail:after{content:"";position:absolute;top:-.25rem;bottom:-.25rem;left:50%;border-left:1px dashed var(--muted)}
.reward b{white-space:nowrap}
.shift{display:grid;grid-template-columns:minmax(0,1fr) 4.2rem 4.2rem;gap:.45rem;
 padding:.42rem .25rem;border-bottom:1px solid var(--line);font-size:.87rem}
.shift b{text-align:right;white-space:nowrap}
.shift.header{background:#ebf3f2;font-size:.83rem}
details{margin:.86rem 0 .2rem}summary{cursor:pointer;color:var(--blue);font-weight:600}
.scroll{max-width:100%;overflow-x:auto;margin:.82rem 0}
table{min-width:100%;border-collapse:collapse;font-size:.85rem}
th,td{white-space:nowrap;word-break:normal;overflow-wrap:normal;text-align:right;
 border-bottom:1px solid var(--line);padding:.42rem .53rem}
th:first-child{text-align:left;position:sticky;left:0;background:var(--paper)}
thead th,thead th:first-child{background:#e9f3f1}
.criteria th:first-child{white-space:normal;min-width:7.5rem}
[hidden]{display:none!important}
@media(max-width:56rem){
 .cards,.grid{grid-template-columns:minmax(0,1fr);gap:1rem}
 .stats{grid-template-columns:repeat(2,minmax(0,1fr))}
}
@media(max-width:37rem){
 .controls,label{width:100%}label{justify-content:space-between}
 select{min-width:0;width:68%}
 .brand{font-size:.8rem}
 .stats{gap:.48rem}.stats>div{padding:.48rem .52rem}
 .stats span{font-size:.81rem}.stats b{font-size:1.02rem}
 .stats.three{grid-template-columns:repeat(2,minmax(0,1fr))}
 .stats.three>div:last-child{grid-column:1/-1}
 .categories{font-size:.795rem}
 .shift{grid-template-columns:minmax(0,1fr) 3.5rem 3.5rem;gap:.3rem;font-size:.82rem}
 .reward{grid-template-columns:6.3rem minmax(0,1fr) 4.85rem;gap:.45rem;font-size:.805rem}
 table{font-size:.81rem}th,td{padding:.35rem .42rem}
}
@media print{body{padding:0}#reset{display:none}article,.stats,.stack,table{break-inside:avoid}}
"""


SCRIPT = """
const $=id=>document.getElementById(id);
const data=JSON.parse($('data').textContent);
const put=(id,s)=>{$(id).textContent=s};
const roles=['keep','install','restore'];
const signed=(v,n=4)=>(v>0?'+':'')+(v!==0&&Math.abs(v)<0.5*10**(-n)?v.toExponential(1):v.toFixed(n));
const diff=(x,y)=>(Math.round(x*1e9)-Math.round(y*1e9))/1e9;
function value(id,v,style='count'){
 const e=$(id);
 const sign=style==='gain'||style==='exact';
 e.dataset.value=String(v);
 e.title=String(v);
 e.textContent=sign?signed(v,style==='exact'?9:4):style==='hits'?v.toFixed(4):
   style==='raw'?v.toFixed(9):v.toLocaleString('en-US');
 e.classList.toggle('positive',sign&&v>0);
 e.classList.toggle('negative',sign&&v<0);
}
function flag(id,v){
 $(id).dataset.pass=String(v);
 put(id,v?'达标':'未达标');
}
function fixed(){
 const p=data.ordinary,s=p.same;
 const tests={total_journals:p.journals,oracle_room:p.ceiling.role,
              changed_journals:s.optimal.journals,changed_bins:s.changed_bins};
 roles.forEach((k,i)=>{
  const a=p.roles[k];
  tests[k+'_win']=a.sole_win.journals;
  tests[k+'_harm']=a.harm.journals;
  tests[k+'_harm_exercised']=a.harm.exposed;
  value('moves-'+k,data.moves[i]);
 });
 for(const [k,x] of Object.entries(tests)){
   flag('pass-'+k,data.tests[k]);
   value('actual-'+k,x,k==='oracle_room'?'raw':'count');
 }
 flag('advance',data.advance);
 value('criteria-count',Object.values(data.tests).filter(Boolean).length);
 for(const k of ['programs','menus','distinct','common_mix','initial_restore'])value(k,data[k]);
 value('full-rows',data.full.rows);value('full-journals',data.full.journals);
 const limit=Math.max(.0001,...Object.values(data.baselines).map(row=>Math.abs(row.gain)))*1.08;
 for(const [k,row] of Object.entries(data.baselines)){
   value('hits-'+k,row.hits,'raw');value('gain-'+k,row.gain,'exact');
   put('omit-'+k,row.omission.map(x=>signed(x,9)).join(' 至 '));
   put('actions-'+k,row.actions?row.actions.join(' / '):'不适用');
   const bar=$('baseline-'+k);
   bar.classList.toggle('down',row.gain<0);
   bar.classList.toggle('zero',row.gain===0);
   bar.style.width=row.gain===0?'3px':50*Math.abs(row.gain)/limit+'%';
   bar.style.left=50+50*Math.min(0,row.gain)/limit+'%';
   value('net-'+k,row.gain,'gain');
 }
}
const selected=()=>data[$('mode').value];
function roleDetail(){
 const k=$('role').value;
 for(const [event,record] of Object.entries(selected().roles[k])){
  for(const [field,n] of Object.entries(record))value(event+'-'+field,n);
 }
 put('harm-note',k==='keep'?'保留有害指至少有一个可用替代程序严格胜过保留。':
  '安装或恢复有害指所选程序的命中数严格低于保留。');
}
function rotation(){
 const k=$('rotation').value;
 const scope=selected()[k];
 $('shift-panel').hidden=!scope;
 $('shift-unavailable').hidden=Boolean(scope);
 if(!scope)return;
 for(const key of ['triple','relative','sign','optimal','mistake']){
  value('change-'+key,scope[key].n);value('journals-'+key,scope[key].journals);
 }
 for(const key of ['max_cross','bins','changed_bins','changed_menus'])value(key,scope[key]);
 put('shift-note',k==='same'?
    '限定同一历史菜单后，结果在菜单内重新分配，各菜单的未加权均值保持不变。如果作者只看到这些均值，错配不会改变反馈。':
    '仅按历史动作合并多个菜单后，各菜单的回报分布可能变化。这个对照改变了约束，不能替代同菜单错配。');
}
function update(){
 const mode=$('mode').value,p=selected();
 const note={
  ordinary:'主分析 · 每个文献块按预设哈希选一套菜单，研究推进判据只用这个视图。',
  diverse:'诊断 · 每块优先选择能给出更多不同名单的菜单，再比较替换篇数。这个选择不看命中标签，结果不用于决定是否推进。',
  full:'参考 · 每块重放全部历史菜单。重复决策增加记录行数，但不会增加期刊组数。完整面板另用于监督学习对照。'
 };
 put('mode-note',note[mode]);
 value('rows',p.rows);value('journals',p.journals);
 value('blocks',data.ordinary.rows);
 value('menus-per-block',mode==='full'?data.menus:1);
 for(const k of ['pairs','values']){
  p[k].forEach((n,i)=>{
   value(k+'-'+(i+1),n);
   $(k+'-bar-'+(i+1)).style.width=100*n/p.rows+'%';
  });
 }
 const y=p.constant[0];
 value('historic',p.historic,'hits');value('keep',y,'hits');
 value('net',diff(p.historic,y),'gain');
 value('ceiling-role',p.ceiling.role,'gain');
 let sole=0;
 roles.forEach((k,i)=>{
   const a=p.roles[k];
   sole+=a.sole_win.count;
   for(const [label,n] of [['win',a.sole_win.journals],['harm',a.harm.journals],['taken',a.harm.exposed]]){
     value(label+'-'+k,n);$(label+'-bar-'+k).style.width=100*n/p.journals+'%';
   }
   value('score-'+k,p.constant[i],'raw');
   value('reward-'+k,diff(p.constant[i],y),'exact');
 });
 value('unique-best',sole);value('best-tied',p.rows-sole);
 value('equal-pairs',p.pairs[0]);value('equal-hits',p.values[0]);
 value('score-history',p.historic,'raw');value('reward-history',diff(p.historic,y),'exact');
 value('score-oracle',p.oracle,'raw');value('reward-oracle',p.ceiling.keep,'exact');
 for(const key of ['keep','role','by_menu'])value('limit-'+key,p.ceiling[key],'exact');
 roleDetail();rotation();
}
$('mode').addEventListener('change',update);
$('role').addEventListener('change',roleDetail);
$('rotation').addEventListener('change',rotation);
$('reset').addEventListener('click',()=>{
 $('mode').value='ordinary';$('role').value='keep';$('rotation').value='same';update();
});
fixed();update();
"""


def comparators():
    return "".join(f'<div class="reward"><span>{name}</span><div class="rail" aria-hidden="true">'
                   f'<i id="baseline-{key}"></i></div><b id="net-{key}"></b></div>'
                   for key, name in {**SUPERVISED, **REFERENCES}.items())


def rewards():
    roles = {**{"history": "沿用历史动作"}, **ROLES, "oracle": "逐条择优上限"}
    rows = "".join(f'<tr><th scope="row">{name}</th><td id="score-{k}"></td>'
                   f'<td id="reward-{k}"></td></tr>' for k, name in roles.items())
    return ('<div class="scroll" tabindex="0" role="region" aria-label="命中数与相对保留的变化"><table>'
            '<thead><tr><th>程序选择</th><th>命中数</th><th>相对保留</th></tr></thead>'
            f'<tbody>{rows}</tbody></table></div>')


def exploration(report, diagnosis):
    """Summarize only public counts and scores. Do not embed the program catalog."""
    missing = diagnosis["missing"]
    lost, absent = missing["missing_score"], missing["missing_option"]
    gaps, unavailable = count(lost["blocks"]), count(absent["blocks"])
    n, blocks = report["ordinary"]["journals"], report["ordinary"]["rows"]
    require(unavailable <= gaps <= blocks)
    require(count(absent["journals"]) <= count(lost["journals"]) <= n)
    # Specialists were appended in fixed order: word, word pair, character, logistic.
    size = report["programs"]
    catalog, scores = diagnosis["catalog"], diagnosis["scores"]
    require(len(catalog) == len(scores) == size + 4)
    require(diagnosis["specialist_indices"] == list(range(size, size + 4)))
    char = diagnosis["specialist_indices"][2]
    require(catalog[char]["mix"] == "c")
    require(number(scores[char]) == report["full"]["comparators"]["trigram"]["hits"])

    names = ("archive", "specialists", "combined")
    methods = diagnosis["methods"]
    columns = {}
    for key in names:
        item = methods[key]
        require(len(item["steps"]) == 4)
        columns[key] = [number(step["score"]) for step in item["steps"]] + [number(item["static"])]
    combined = methods["combined"]
    final, fixed = combined["steps"][-1]["chosen"], combined["static_indices"]
    for choices in (final, fixed):
        require(len(choices) == n and all(count(i) < len(catalog) for i in choices))
    matches = sum(i == j for i, j in zip(final, fixed, strict=True))
    shared = set(final) | set(fixed)
    if len(shared) == 1:
        index = next(iter(shared))
        require(columns["combined"][-2] == columns["combined"][-1] == scores[index])
        method = "字符三元组排序" if index == char else "同一份程序"
        finding = f'两者在所有轮换中都选了{method}（从零编号的程序 <b id="combined-index">{index}</b>）。'
    else:
        finding = '<span id="combined-index">不同轮换中涉及多份程序。</span>'
    rows = []
    for i, tag in enumerate(("第 1 批", "第 2 批", "第 3 批", "第 4 批", "静态选择")):
        suffix = str(i + 1) if i < 4 else "static"
        cells = "".join(f'<td id="{key}-{suffix}">{columns[key][i]:.9f}</td>' for key in names)
        rows.append(f'<tr><th scope="row">{tag}</th>{cells}</tr>')
    return f"""<section id="exploratory">
<div class="head"><h2><em>06</em>探索分析</h2><b>事后诊断 · 不改变主判据</b></div>
<p>在 {blocks} 个文献块中，字符三元组排序有 <b id="missing-score">{gaps}</b> 个块的命中数超过全部 {size} 份历史程序，
涉及 {lost["journals"]} 个期刊组。其中 <b id="missing-option">{unavailable}</b> 个块的所有程序内部选项都无法达到该分数，
另有 <b id="option-not-selected">{gaps - unavailable}</b> 个块存在能达到该分数的选项，但没有程序选中。</p>
<p>轮流留出一个期刊组用于检验，将其余期刊组分成四批，逐批修订。静态选择一次使用其余全部期刊组挑出一份程序。
表中为在留出组上每两篇文献的平均命中数。</p>
<div class="scroll" tabindex="0" role="region" aria-label="三个候选库的四批修订与静态选择">
<table id="exploration-table"><thead><tr><th>选择时点</th><th>历史程序（{size}）</th>
<th>单一排序器（4）</th><th>合并（{size + 4}）</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
<p class="focus">合并库第 4 批与静态选择有 <b id="combined-matches">{matches}</b> / {n} 次选中相同程序。{finding}</p>
<p class="note">分析方案是在看到固定排序器的表现后确定的。三个库使用相同的标注文献，但评估程序的次数不同，轮换之间的训练材料也有重叠。
最终选中已知表现好的固定排序器，不能说明智能体学会了更好地修订程序。</p>
</section>"""


def render(report, diagnosis):
    payload = json.dumps(project(report), allow_nan=False, separators=(",", ":")).replace("<", "\\u003c")
    return f"""<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Scientist · 历史程序决策的延迟复核</title><style>{STYLE}</style></head>
<body><header>
<div class="head"><div class="brand"><svg aria-hidden="true" width="54" height="32" viewBox="0 0 27 16" shape-rendering="crispEdges">
<path fill="#172f45" d="M0 0h7v16H0zM10 0h7v16h-7zM20 0h7v16h-7z"/>
<path fill="#99e4ca" d="M1 1h5v14H1zM21 1h5v14h-5z"/>
<path fill="#ffe394" d="M11 1h5v14h-5z"/>
<path fill="#172f45" d="M2 3h3v1H2zM2 6h3v1H2zM2 12h3v1H2zM12 3h3v1h-3zM12 8h3v1h-3zM12 12h3v1h-3zM22 3h3v1h-3zM22 6h3v1h-3zM22 9h3v1h-3z"/>
</svg>SCIENTIST　/　程序决策复核</div>
<div>主分析推进条件　<b id="advance"></b></div></div>
<h1>何时值得更换文献筛选程序？</h1>
<p>把历史上可以保留、安装或恢复的三份程序放到同一批文献上重放。每份程序从待筛选的 8 篇文献中选出两篇，命中数为其中带有索引标记的篇数。
这里检查的是程序之间的选择机会，历史动作来自另一项任务。</p>
<div class="controls">{select("mode","分析视图",MODES)}<button type="button" id="reset">重置</button></div>
<p id="mode-note" aria-live="polite"></p>
<div class="stats">{cell("journals","期刊组数")}{cell("blocks","文献块数")}{cell("menus-per-block","每块菜单数")}{cell("rows","重放记录数")}</div>
<p class="note">每块含 24 篇文献。前 8 篇提供初步反馈，中间 8 篇用于复核，最后 8 篇用于筛选。每套菜单对应一次历史程序选择。
三种视图共用文献，不能合并计算样本量。视图切换只改变第 01 至 03 节。</p>
</header>
<noscript>请启用本地 JavaScript 查看交互图表。</noscript>
<main>
<section><h2><em>01</em>程序不同，选出的文献和命中数有多大差别？</h2>
<div class="grid">{agreement("pairs","三份程序选出的两篇名单")}{agreement("values","三份程序各自的命中数")}</div>
<p>在 <b id="equal-pairs"></b> 条记录中，三份名单完全相同。三者命中数相同的有 <b id="equal-hits"></b> 条。
有 <b id="unique-best"></b> 条记录出现唯一最佳动作，另有 <b id="best-tied"></b> 条并列最佳。</p>
<p class="note">“两种”指三份程序中两份相同、另一份不同。比较名单时忽略两篇文献的先后顺序。即使名单不同，命中数也可能相同。</p>
<h3>每读两篇的平均命中数</h3>
<div class="stats" aria-live="polite">{cell("historic","沿用历史动作")}{cell("keep","始终保留")}{cell("net","历史动作相对保留")}{cell("ceiling-role","逐条择优较最佳固定动作")}</div>
<p class="note">先在每个期刊组内按文献块和菜单平均，再让各期刊组等权。历史动作的净变化来自同一批文献上重放的命中差。逐条择优需要事先知道结果，只能作为事后上限。</p>
<details><summary>精确读数与三个事后上限</summary>{rewards()}
<p>逐条选择最优程序，相对始终保留可多命中 <b id="limit-keep"></b> 篇，相对全局最佳固定动作多
<b id="limit-role"></b> 篇，相对每套菜单各自固定最佳动作多 <b id="limit-by_menu"></b> 篇。</p>
<p class="note">固定动作指对每条记录都执行同一类选择。数值保留九位小数。历史与固定动作之间的差由公布的两项均值相减，末位可能受舍入影响。</p>
</details></section>
<section><h2><em>02</em>有多少个期刊组提供了可复核的决策？</h2>
<p>每个横条统计至少出现一次相应情况的期刊组，以全部期刊组为满格。“已选且有害”只统计历史动作恰好选择了该方案，且在本次重放中受损的情况。</p>
<div class="cards">{action_cards()}</div>
<div class="head action-detail"><h3>可选机会与实际选择</h3>{select("role","动作",ROLES)}</div>
{details_table()}
<p id="harm-note" aria-live="polite"></p>
<p class="note">独胜要求严格超过另外两项，独自最差要求严格低于另外两项。未达最优包含虽胜过保留、却不如另一方案的情形。
同一期刊组可在不同文献块中同时出现独胜和受损，不能将各列相加。</p>
</section>
<section><h2><em>03</em>错配反馈能否改变可见信息？</h2>
<div id="shift-unavailable" hidden><p class="focus">完整面板只用于参考。错配检查仅在每块选一套菜单的两个视图中进行，完整面板无此结果。</p></div>
<div id="shift-panel">
<div class="head"><p>移动整组三项命中数时，保持三份名单的重叠结构相同。</p>
{select("rotation","错配约束",{"same": "同一菜单", "pooled": "同一历史动作"})}</div>
<div class="grid"><div>
<div class="shift header"><span>发生改变的内容</span><b>记录数</b><b>期刊组</b></div>
{changes()}
<p class="note">表中只统计跨期刊组移动且实际改变比较结果的记录。原动作是否失去最优指它是否落后于某个可用方案的判定发生变化，与上一节“有害”的判定不同。</p></div>
<div>
<p id="shift-note" class="focus" aria-live="polite"></p>
<p>满足分组约束时，最多 <b id="max_cross"></b> 条记录能换到其他期刊组的反馈。实际有
<b id="changed_menus"></b> 套菜单的命中数组合分布改变。</p>
<p>共 <b id="bins"></b> 个条件分组，其中 <b id="changed_bins"></b> 个的相对增益总和发生变化。</p>
</div></div>
<p class="note">条件分组使用菜单、名单之间的替换篇数和与四个排序器的一致性差异方向。只有一个成员的小组无法轮换。
即使更换反馈来源，若三项命中数接近或相同，最优动作或汇总信息仍可能不变。</p>
</div></section>
<section><div class="head"><h2><em>04</em>监督选择与固定排序对照</h2><b>完整面板 · 参考</b></div>
<p>以下始终使用全部 <b id="full-rows"></b> 条记录、<b id="full-journals"></b> 个期刊组。
三种监督规则每次留出一个期刊组，用其余组预测安装或恢复相对保留的增益。它们使用的反馈多于单菜单设计。</p>
<div class="grid"><div>{comparators()}</div><div>
<h3>相对始终保留，每两篇的净命中变化</h3>
<p>虚线为零，向左表示命中减少，向右表示增加。各方法使用同一尺度。近零值请查阅下表。</p>
<p>仅截距的规则使用总体信息。仅菜单的规则再区分历史菜单。第三种规则加入名单替换、排序器一致性及起始程序信息。
三种规则都按预先规定的惩罚系数拟合。</p>
<p class="note">四种单独排序器与起始程序 G0 直接挑选文献。在留出的期刊组上检验预测，只能反映这批开发材料的可预测性，无法说明历史动作的因果作用。</p>
</div></div>
<details><summary>各方法的得分、增益范围与监督规则的动作次数</summary>{controls()}
<p class="note">每次从已计分的结果中去掉一个期刊组，再计算平均增益。表中列出最小值与最大值，未重新拟合，不代表置信区间。动作列仅对三种监督规则统计。</p>
</details></section>
<section><h2><em>05</em>是否具备下一次同菜单反馈试验的条件？</h2>
<p>仅依据常规抽取，共 <b id="criteria-count"></b> 项达到下限。所有条件都满足才有继续研究的依据。
这些下限用于检查信息量，不能作为显著性检验或统计把握度证明。</p>
{criteria()}
<details><summary>历史菜单与解释边界</summary>
<p>九条历史提案线在 G2、G3、G4 前形成 <b id="menus"></b> 套菜单，其中 <b id="distinct"></b> 套互不相同，涉及
<b id="programs"></b> 份不同程序。每次比较均保留重复菜单和持平结果。</p>
<p>原选择中，保留 <b id="moves-keep"></b> 次、安装 <b id="moves-install"></b> 次、恢复 <b id="moves-restore"></b> 次。
三份程序使用同一混合规则的菜单有 <b id="common_mix"></b> 套，可恢复到 G0 的有 <b id="initial_restore"></b> 套。</p>
<p>研究使用开发期刊组。日期相同的记录按预定顺序打破平局，不能还原真实决策时间线。本次重放没有检验新作者是否学会修订，也没有追踪行动对未来提案的影响。</p>
</details></section>
{exploration(report, diagnosis)}
</main>
<footer>离线汇总报告 · 仅使用汇总计数和命中均值。选择框支持键盘操作，窄屏可在表格内横向滚动。</footer>
<script type="application/json" id="data">{payload}</script><script>{SCRIPT}</script>
</body></html>"""


def generate(destination):
    def load(name):
        source = HERE / name
        require(source.is_file() and not source.is_symlink())
        return json.loads(source.read_bytes())

    page = render(load("results.json"), load("diagnosis.json"))
    with Path(destination).open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(page)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("请指定一个新 HTML 路径。用法为 python -B -S view.py output.html")
    generate(sys.argv[1])
