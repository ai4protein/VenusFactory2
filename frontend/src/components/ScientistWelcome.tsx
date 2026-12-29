import { CompletedExamples } from "./CompletedExamples";
import "./ScientistWelcome.css";

const stages = [
  { name: ["Define", "立项"], detail: ["Set the goal", "明确研究目标"], title: ["Principal Investigator: define the research goal", "研究负责人：明确研究目标"] },
  { name: ["Plan", "规划"], detail: ["Design experiments", "设计实验方案"], title: ["Biology and modelling experts plan data and experiments", "生物学与建模专家规划数据和实验"] },
  { name: ["Run", "实施"], detail: ["Build, train & test", "开发、训练与测试"], title: ["Develop methods, run experiments and collect evidence", "开发方法、执行实验并积累证据"] },
  { name: ["Assess", "验收"], detail: ["Check evidence", "评估证据"], title: ["Assess usefulness from measured evidence; return unmet goals to PI", "依据实测证据验收成果价值，未达到目标时退回 PI"] },
  { name: ["Deliver", "交付"], detail: ["Review outputs", "复核项目材料"], title: ["Review the evidence, code and model deliverables", "审核证据、代码与模型交付物"] },
];

const examples = [
  {
    title: ["Improve enzyme activity", "提高酶活性"],
    detail: ["Build a predictor from wet-lab measurements.", "根据实验测量数据构建预测模型。"],
    prompt: "Use my enzyme activity measurements to develop and improve a variant activity predictor. Evaluate it and suggest variants to test.",
  },
  {
    title: ["Learn from a small dataset", "小样本建模"],
    detail: ["Predict solubility with limited measurements.", "用少量测量数据预测溶解度。"],
    prompt: "Develop a few-shot protein solubility predictor from my small expression dataset, and compare it with simple baselines.",
  },
  {
    title: ["Extend a published study", "延伸研究"],
    detail: ["Develop and test a new idea from a paper.", "基于已发表的论文提出并验证新想法。"],
    prompt: "Use the paper and data I upload to identify a testable improvement, develop a complementary model and design controlled experiments.",
  },
  {
    title: ["Develop an enzyme mining model", "酶挖掘模型"],
    detail: ["Turn public data into a candidate ranking method.", "用公开数据构建候选排序方法。"],
    prompt: "For my target reaction, collect public enzyme data and develop a candidate ranking model. Deliver reproducible code, an evaluation report and a candidate shortlist.",
  },
];

export function ScientistWelcome({ lang, disabled, onExample }: {
  lang: string; disabled: boolean; onExample: (prompt: string) => void;
}) {
  const language = lang === "zh" ? 1 : 0;
  return <div className="scientist-welcome">
    <ol className="scientist-research-cycle" aria-label={language ? "科研协作与迭代流程" : "Research and improvement cycle"}>
      {stages.map((stage, index) => <li key={stage.name[0]} title={stage.title[language]}>
        <strong>{stage.name[language]}</strong><span>{stage.detail[language]}</span>
        {index < stages.length - 1 && <i aria-hidden="true">{index === 2 ? "↔" : "›"}</i>}
      </li>)}
    </ol>
    <h2>{language ? "推荐研究目标" : "Suggested research goals"}</h2>
    <div className="scientist-start-examples" role="group" aria-label={language ? "研究示例" : "Research examples"}>
      {examples.map(example => <button key={example.title[0]} type="button" disabled={disabled} title={example.detail[language]} aria-description={example.detail[language]} onClick={() => onExample(example.prompt)}>
        <strong>{example.title[language]}</strong>
        <svg aria-hidden="true" viewBox="0 0 16 16"><path d="M4 12 12 4M5 4h7v7"/></svg>
      </button>)}
    </div>
    <CompletedExamples mode="scientist" lang={lang}/>
  </div>;
}
