import type { ModelCard } from './modelPlatform';

export type PlazaGroup = { key: string; title: string; model: ModelCard; variants: ModelCard[] };

export function familyKey(m: ModelCard) {
  // A shared task name alone is insufficient: training sets and interfaces differ.
  if (m.source !== 'platform' || m.visibility !== 'public' || m.model_type !== 'finetuned'
      || !['function', 'residue'].includes(m.adapter) || !m.backbone?.name || !m.training_dataset) return m.id;
  return JSON.stringify([m.adapter, m.category, m.training_dataset, m.description, m.input_kind, m.input_accept]);
}

export function groupModels(cards: ModelCard[]) {
  const groups = new Map<string, PlazaGroup>();
  const seen = new Set<string>();
  for (const m of cards) {
    if (seen.has(m.id) || ['scientist', 'capability'].includes(m.adapter) || m.source === 'scientist') continue;
    seen.add(m.id);
    const key = familyKey(m);
    const group = groups.get(key);
    if (!group) {
      groups.set(key, { key, title: m.name, model: m, variants: [m] });
    } else {
      group.variants.push(m);
      group.title = m.training_dataset!;
      if (group.model.available === false && m.available !== false) group.model = m;
    }
  }
  return Array.from(groups.values());
}

export function inputLabel(m: ModelCard, zh: boolean) {
  if (m.category === 'foundation') return zh ? '训练数据' : 'Training data';
  if (m.standalone) return zh ? '文本检索' : 'Text query';
  if (m.input_format) return m.input_format;
  if (m.input_kind === 'structure') {
    const base = (m.input_accept || '.pdb').replace(/\./g, '').split(',').join(' / ').toUpperCase();
    return m.category === 'docking' ? base + (zh ? ' + 配体' : ' + ligand') : base;
  }
  if (m.adapter === 'personal' && (m.features?.length || !m.sequence_column)) return zh ? '数据表' : 'Table';
  return zh ? '序列 / 表格' : 'Sequence / table';
}

export function outputLabel(m: ModelCard, zh: boolean) {
  if (m.category === 'foundation') return zh ? '微调模型' : 'Fine-tuned model';
  if (m.output_kind === 'table') return zh ? '结果表' : 'Results table';
  if (m.category === 'evolution') return zh ? '突变评分' : 'Mutation scores';
  if (m.category === 'residue') return zh ? '残基评分' : 'Residue scores';
  if (m.category === 'function') return zh ? '序列预测值' : 'Predictions';
  if (m.category === 'admet') return zh ? 'ADMET 指标' : 'ADMET endpoints';
  if (m.category === 'docking') return zh ? '对接结果' : 'Docking results';
  if (m.category === 'design') return zh ? '设计结果' : 'Design files';
  return zh ? '结果表' : 'Results table';
}
