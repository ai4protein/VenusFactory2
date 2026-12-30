import { Fragment } from 'react';
import { isUtility } from '../lib/platformCoverage';
import { publicTask, tasks, taskPurpose } from '../lib/modelTasks';
import { unavailableLabel } from '../lib/capabilityAvailability';
import { categoryNames, sourceNames, type ModelCard } from '../lib/modelPlatform';
import { inputLabel, outputLabel, type PlazaGroup } from '../lib/plazaGroups';
import { ModelGlyph } from './ModelPlatformShared';

type EntryProps = { zh: boolean; open: (model: ModelCard) => void };

// Both views describe and open the same representative variant of each family.
function describe({ model: m, variants }: PlazaGroup, zh: boolean) {
  const unavailable = m.available === false;
  const task = publicTask(m);
  const meta = m.visibility === 'private' ? (zh ? '仅自己' : 'Private')
    : m.source !== 'platform' ? sourceNames[m.source]?.[zh ? 1 : 0] || m.source
    : task && task !== 'other' ? tasks[task].label[zh ? 1 : 0]
    : categoryNames[m.category]?.[zh ? 1 : 0] || m.category;
  const action = unavailable ? unavailableLabel(m, zh) : m.category === 'foundation' ? (zh ? '微调模型' : 'Fine-tune model')
    : isUtility(m) ? (zh ? '使用工具' : 'Use tool') : (zh ? '使用模型' : 'Use model');
  const description = taskPurpose(m, zh) ?? (m.description && m.description !== m.name ? m.description : outputLabel(m, zh));
  const sameTask = variants.length > 1;
  const distinct = new Set(variants.map(v => v.backbone?.name)).size === variants.length;
  const backbones = !sameTask ? '' : distinct
    ? `${variants.length} ${zh ? '种骨干' : 'backbones'}`
    : `${variants.length} ${zh ? '个版本' : 'variants'}`;
  const label = sameTask && m.training_dataset && (!task || task === 'other') ? (zh ? '微调数据集 · ' : 'Fine-tuning data · ') + meta : meta;
  return { unavailable, meta: label, action, description, backbones, input: inputLabel(m, zh) };
}

function EntryName({ value }: { value: string }) {
  return <>{value.split('_').map((part, i) =>
    <Fragment key={i}>{i > 0 && <>_<wbr /></>}{part}</Fragment>
  )}</>;
}

export function CatalogCard({ group, zh, open }: EntryProps & { group: PlazaGroup }) {
  const { model: m, title } = group;
  const { unavailable, meta, action, description, backbones, input } = describe(group, zh);
  return <article className={'mp-card' + (unavailable ? ' is-unavailable' : '')} title={unavailable ? action : description}>
    <button type="button" className="mp-card-main" aria-disabled={unavailable} onClick={() => open(m)}>
      <span className="px-heading">
        <span className={'mp-model-mark compact ' + m.category}><ModelGlyph kind={m.category} size={20}/></span>
        <span className="px-name">
          <small>{meta}</small>
          <strong><EntryName value={title}/></strong>
        </span>
      </span>
      <span className="px-purpose">{description}</span>
      <span className="px-card-foot">
        <span>{input}</span>
        {backbones && <span className="px-variants">{backbones}</span>}
        <span className="px-open">{unavailable ? action : <><span>{action}</span> <b aria-hidden="true">→</b></>}</span>
      </span>
    </button>
  </article>;
}

export function CatalogTable({ groups, zh, open }: EntryProps & { groups: PlazaGroup[] }) {
  const inputHeading = zh ? '输入' : 'Input';
  return <table className="catalog-index" role="table" aria-label={zh ? '模型与工具比较' : 'Compare models and tools'}>
    <thead role="rowgroup"><tr role="row">
      <th scope="col" role="columnheader">{zh ? '名称与类别' : 'Name and category'}</th>
      <th scope="col" role="columnheader">{zh ? '用途' : 'Purpose'}</th>
      <th scope="col" role="columnheader">{inputHeading}</th>
      <th scope="col" role="columnheader">{zh ? '可用操作' : 'Action'}</th>
    </tr></thead>
    <tbody role="rowgroup">{groups.map(group => {
      const { model, title, key } = group;
      const { unavailable, meta, action, description, backbones, input } = describe(group, zh);
      return <tr role="row" key={key}>
        <th scope="row" role="rowheader">
          <strong><EntryName value={title}/></strong>
          <small>{meta}{backbones && <span> · {backbones}</span>}</small>
        </th>
        <td role="cell">{description}</td>
        <td role="cell"><span className="catalog-input-label" aria-hidden="true">{inputHeading} · </span>{input}</td>
        <td role="cell">
          <button type="button" aria-label={action + ' · ' + title} aria-disabled={unavailable} onClick={() => open(model)}>
            {action}{!unavailable && <span aria-hidden="true"> →</span>}
          </button>
        </td>
      </tr>;
    })}</tbody>
  </table>;
}
