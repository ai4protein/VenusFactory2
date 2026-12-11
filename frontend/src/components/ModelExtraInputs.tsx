import { Dataset, ModelCard } from '../lib/modelPlatform';
import { DataUpload } from './ModelPlatformShared';

type Props = {
  model: ModelCard;
  datasets: Dataset[];
  config: Record<string, unknown>;
  onChange: (key: string, value: string | null) => void;
  onBusyChange: (busy: boolean) => void;
  onUpload: (dataset: Dataset) => void;
  disabled?: boolean;
  zh?: boolean;
};

export function ModelExtraInputs({ model, datasets, config, onChange, onBusyChange, onUpload, disabled, zh }: Props) {
  return <>{model.extra_inputs?.map(input => {
    // After a failed replacement, omitting an optional input is an explicit choice.
    const unresolved = !input.required && config[input.key] === null;
    const options = datasets.filter(d => input.accept.split(',').some(ext => d.name.toLowerCase().endsWith(ext)));
    const choose = zh ? '选择配体' : 'Choose ligand';
    return <section key={input.key}>
      <h3>{zh ? '配体' : input.label}{!input.required && (zh ? '（可选）' : ' (optional)')}</h3>
      <DataUpload compact accept={input.accept} formats={input.accept.replace(/\./g, '').toUpperCase().replace(/,/g, ' · ')}
        disabled={disabled} selection={config[input.key] === null ? null : String(config[input.key] || '')}
        onBusyChange={pending => {
          onBusyChange(pending);
          if (pending) onChange(input.key, null);
        }}
        onUpload={d => { onUpload(d); onChange(input.key, d.id); }}/>
      <label className="mp-field">{zh ? '已上传配体' : 'Uploaded ligand'}
        <select disabled={disabled} value={unresolved ? 'unselected' : String(config[input.key] || '')}
          onChange={e => onChange(input.key, e.target.value)}>
          {unresolved && <option value="unselected" disabled>{choose}</option>}
          <option value="">{input.required ? choose : (zh ? '不使用配体' : 'No ligand')}</option>
          {options.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
        </select>
      </label>
    </section>;
  })}</>;
}
