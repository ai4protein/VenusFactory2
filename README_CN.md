# VenusFactory2

[进入工作台](https://venusfactory.bio/zh/agent/chat) · [模型广场](https://venusfactory.bio/zh/models) · [数据库](https://venusfactory.bio/zh/databases) · [使用手册](docs/wiki/Home.md) · [本地安装](docs/installation.zh-CN.md) · [English](README.md)

VenusFactory2 把蛋白质数据库、文献和预测模型放在同一个科研工作台里。用 **Agent** 查证据、做分析，用 **Scientist** 开发和评估方法，或用 **Researcher** 整理带引文的专题报告。

[![VenusFactory2 首页展示三种研究模式和绿色荧光蛋白结构](docs/images/home-zh.jpg)](https://venusfactory.bio/zh)

## 从一个蛋白质开始

打开 [Agent](https://venusfactory.bio/zh/agent/chat?mode=agent)，无需上传文件，试着问一句。

> 帮我查一下 PDB 1GFL 对应的蛋白质和物种，给出 PDB 条目链接、关联的 UniProt 登录号，以及该条目关联的原始研究论文。

在同一对话里继续追问，就可以让 Agent 把记录整理成表格。也可以根据所需的研究产出切换模式。

| 模式 | 可以这样问 | 可以查看什么 |
| --- | --- | --- |
| [Agent](docs/manual/zh/agent.md) | UniProt 和 InterPro 对这个蛋白的注释有哪些一致之处？ | 原始条目、工具结果和对话中生成的文件 |
| [Scientist](docs/manual/zh/scientist.md) · **仅本地** | 用我的蛋白质文献集比较关键词排序方法。按期刊划分测试集，并保留失败记录。 | 基线、代码修订、评估结果和项目压缩包 |
| [Researcher](docs/manual/zh/researcher.md) | 调研绿色荧光蛋白的结构证据，分别列出实验观测和计算预测。 | 按子课题组织的报告，以及包含参考文献、证据摘录和附件的研究材料包 |

在 Researcher 中，每份报告最多可附 12 份材料。除了目标蛋白，还可以提供论文（PDF）、表格（CSV、TSV、XLSX）或笔记（TXT、MD、JSON）。

<details>
<summary>查看对话界面和语言模型选择方式</summary>

![Agent 新对话中的模式、执行框架和语言模型选项](docs/images/chat-workspace-zh.jpg)

输入框下方可以选择兼容的执行框架（Harness）和对话语言模型。蛋白质模型通过工具或模型广场调用。进入工作台后，可在左下角的**设置**中切换语言。

</details>

## 查找模型与数据来源

可以[按生物学功能浏览](https://venusfactory.bio/zh#supported-models)，例如蛋白质溶解度或亚细胞定位。
同一张模型卡片可以包含多个骨干网络版本。例如，[DLKcat](https://venusfactory.bio/zh/models?q=DLKcat)
这一组使用平台在 DLKcat 数据集上训练的权重。打开卡片即可核对数据来源和骨干网络。

<!-- catalog:start -->

| 资源 | 数量 | 范围 |
| --- | ---: | --- |
| [服务端模型版本](https://venusfactory.bio/zh/models?source=platform&kind=model) | **145** | 68 个微调模型、22 个预训练模型、55 个基础模型 |
| [已启用推理](https://venusfactory.bio/zh/models?source=platform&kind=inference) | **88** | 已计入服务端模型总数（官网快照 2026-12-30） |
| [分析与检索工具](https://venusfactory.bio/zh/models?source=platform&kind=tool) | **25** | 工具单独计数，含仅限本地的 [VenusMine](docs/manual/zh/settings.md) |
| [Pfam 家族模型](https://venusfactory.bio/zh/models/profiles) | **871** | 12 组固定参考集，共 1,164 条人类 UniProt 记录 |
| [数据库与数据服务](https://venusfactory.bio/zh#databases) | **16** | 包括 UniProt、PDB、InterPro 和 Open Targets |
| [文献来源](https://venusfactory.bio/zh#literature) | **6** | PubMed、Europe PMC、OpenAlex、Semantic Scholar、arXiv、bioRxiv |

<!-- catalog:end -->

[官网目录快照](frontend/src/lib/hostedCatalog.json)按服务端模型版本计数，每个版本只计一次。推理状态来自该版本的配置。要查看当前列表，在[首页](https://venusfactory.bio/zh#catalog)展开**资源目录**，点击**核对模型与工具**。也可以[对照模型广场核验中英文 README 的资源表](docs/development.md#keep-the-repository-front-page-current)，核验时不会调用预测服务。

在 Agent 里可以指定已启用的来源进行检索。RCSB 与 PDBe 共享 PDB 档案，合计为一个来源。

- **Pfam 模型库**在浏览器中为固定参考集打分。各模型使用独立参数，分数以比特为单位。该页面不接受自定义序列。[评分方法与来源](docs/development/pfam-browser-library.md) · [CSV 目录](https://venusfactory.bio/assets/pfam.csv) · [JSON 目录](https://venusfactory.bio/assets/pfam.json)
- **[启动 PLMs](https://venusfactory.bio/zh/models/training)** 集中提供训练、评估和自定义预测。加载自己的模型权重需要本地版。
- **[RSI 广场](https://venusfactory.bio/zh/models/rsi)** 展示由管理员发布的 Scientist 项目。项目发布后，可以查看报告并下载代码。Agent 和 Researcher 不能把这些项目当作工具直接调用。

<details>
<summary>查看模型广场的功能筛选和模型卡片</summary>

![模型广场按功能列出模型卡片和骨干网络选项](docs/images/model-plaza-zh.jpg)

</details>

## Scientist 如何利用反馈

给出研究问题、数据和预算后，Scientist 建立基线，执行候选方案，再根据评估结果和失败原因决定下一轮如何修改。可以逐轮查看修订前的实验和对应分数。独立复核会检查拟交付成果及其可复现性。预算用尽时，课题可能只留下进度记录，尚无通过复核的成果。[项目复核与发布](docs/development/model-publication.md)

在蛋白质文献研究中，我们把 **递归自我改进（RSI）** 拆成两个问题。智能体能否用相同数量的新观测学得更好？它能否更准确地判断何时接受、拒绝或回滚修订？

| 研究任务 | 主要发现 |
| --- | --- |
| [从摘要中选取标引词](docs/rsi/curation-adaptation/RESULTS.md) | 在反馈正确配对时，两组评估中第五代候选的平均命中率都高于第一代。最终采用的规则却都落后于第五代候选。 |
| [为下一次修订挑选错误示例](docs/rsi/return-evidence/RESULTS.md) | 在 1,048 对新文章上，两项任务的第五代规则都未让最终排序优于第一代。 |
| [预测 Europe PMC 全文和补充材料标记](docs/rsi/evidence-availability/RESULTS.md) | 五代对照中，完整流程在全文标记上的预测更准，在补充材料标记上更差。给评审相同选项时，两个任务都未显示决策能力持续提高。 |
| [迁移到 Crossref 文本挖掘链接标记](docs/rsi/deposit-coverage/RESULTS.md) | 在 143 个新期刊组中，第五代流程优于第一代，仍落后于简单的经验贝叶斯更新。与无反馈组相比，尚无法确认历史反馈带来增益。 |
| [预测 eLife 证据强度用词是否变化](docs/rsi/assessment-changes/RESULTS.md) · [预测调整分析](docs/rsi/assessment-changes/corrections/README.md) | 在 230 篇后续论文上，第五代从四条新观察中获得的收益低于第一代。第五代评审优于按历史误差选方案的简单规则，相对第一代的优势仍不确定。 |
| [预测预印本是否修订](docs/rsi/revision-alerts/RESULTS.md) | 在 1,093 篇开发期候选文献中，全部 194 篇按期修订的预印本都曾出现在历史清单中。排除这些记录后，研究在拟合前停止。 |
| [在两个新学科复核修订预测](docs/rsi/revision-transfer/RESULTS.md) | 开发集通过准入检查。首批三个名额均在模型启动前失败，960 篇测试文献均未评分。 |

这些实验涉及文献检索、记录覆盖、编辑评价变化和预印本修订。蛋白质性质预测和实验室效果仍待验证。线上决策策略未变。

[研究指南与离线复核](docs/rsi/README.md) · [研究索引与主要发现](docs/rsi/STUDIES.md) · [Europe PMC 第三代后的变化](docs/rsi/evidence-availability/AFTER_G3.md) · [错误如何影响下一次选择](docs/rsi/evidence-availability/CREDIT.md) · [逐步查看一次评审](docs/rsi/evidence-availability/READBACK.md)

## 在线使用还是本地运行？

以下是每位浏览器访客的[在线默认额度](docs/online-access.md)。两项每日额度均在上海时间（`Asia/Shanghai`）零点重置，实际余额可在工作台的 **设置 → 额外额度（反馈）** 中查看。

| 功能 | [在线平台](https://venusfactory.bio/zh) | 本地部署 |
| --- | --- | --- |
| 研究模式 | Agent 和 Researcher | Agent、Scientist 和 Researcher |
| 新对话 | 每天 3 次，Agent 与 Researcher 共用 | 平台不设每日上限 |
| 模型预测 | 每天 20 次，模型广场、Agent 与 Researcher 共用 | 平台不设每日上限 |
| 对话语言模型 | 管理员启用的免费模型 | 自行配置的模型服务和兼容的执行框架 |
| 文件上传 | 单个文件最多 10 MiB | 平台不设单文件大小上限 |
| 蛋白质语言模型微调 | ESM2-8M，受在线预算限制 | 取决于已安装的骨干网络与硬件 |
| 用自己的权重评估或预测 | 仅本地 | 支持 |
| 文件库 | 仅本地 | 浏览上传文件和生成的结果 |

新建一份 Researcher 报告会用掉一次新对话额度。在同一 Agent 对话中追问不额外扣除对话次数。两种模式下调用的预测工具如果需要计次，都会从模型预测额度中扣除。

## 本地运行

准备 Linux 或 WSL2、Git、Python 3.10+ 和可用的 HTTPS 网络。克隆仓库后，用 `plan` 预览安装范围。下一条命令会准备 Python 3.12、网页界面、内置检索和 DeepSeek Harness，并下载固定版本的第三方科学技能库。需要跳过技能库下载时，请参考[安装指南](docs/installation.zh-CN.md#跳过第三方科学技能库)。蛋白质模型运行环境和权重可按需另装。

```bash
git clone --depth 1 https://github.com/ai4protein/VenusFactory2.git
cd VenusFactory2
python3 install_full.py plan --components harnesses --harnesses deepseek-harness
python3 install_full.py --components harnesses --harnesses deepseek-harness
.venv/bin/python scripts/serve.py --mode local --port 7861
```

打开 [127.0.0.1:7861](http://127.0.0.1:7861)，在 **Administration → Environment → LLMs** 中配置模型服务和账号可用的模型 ID。重启后端和工作进程，再新建对话。[模型服务配置指南](docs/model-providers.md)介绍了默认免费模型、自有 API，以及 Codex、Kimi Code、DeepSeek Harness 和 Claude Code 的兼容条件。

[安装与检查](docs/installation.zh-CN.md) · [模型运行环境](docs/model-runtimes.md) · [PBS 或 Slurm](docs/local-clusters.md) · [开发者指南](docs/development.md)

## 许可与引用

VenusFactory2 按[项目许可证](LICENSE_CN.md)提供非商业使用。各模型与工具保留各自的许可证。如有问题，请[联系维护团队](mailto:tanyang.august@sjtu.edu.cn)。可查看[完整引用列表](docs/CITATION.md)，或直接复制下方的 [VenusFactory2 预印本](https://arxiv.org/abs/2603.27303)条目。

```bibtex
@article{tan2026venusfactory2,
  title={Self-evolving AI agents for protein discovery and directed evolution},
  author={Tan, Yang and Zhang, Lingrong and Li, Mingchen and Yu, Yuanxi and Zhong, Bozitao and Zhou, Bingxin and Dong, Nanqing and Hong, Liang},
  journal={arXiv preprint arXiv:2603.27303},
  year={2026}
}
```
