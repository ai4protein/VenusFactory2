import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import { useLang } from '../lib/i18n';
import { controlledDialogEvents } from '../lib/controlledDialog';
import { disconnectQuota, fetchQuota, validateQuota, QUOTA_EVENT, savedQuota, saveQuota, type Quota } from '../lib/onlineQuota';
import { allowanceEmailLink } from '../lib/allowanceEmail';
import './access.css';

const useDialogEffect = typeof window === 'undefined' ? useEffect : useLayoutEffect;

export function QuotaDialog() {
  const { lang } = useLang(); const zh = lang === 'zh'; const t = (a: string, b: string) => zh ? b : a;
  const ref = useRef<HTMLDialogElement>(null);
  const revision = useRef(0);
  const pending = useRef(false);
  const [open, setOpen] = useState(false), [quota, setQuota] = useState<Quota>();
  const [tab, setTab] = useState<'key' | 'request'>('key');
  const [email, setEmail] = useState(''), [key, setKey] = useState(''), [busy, setBusy] = useState<'save' | 'remove' | null>(null), [error, setError] = useState(''), [notice, setNotice] = useState('');
  const [name, setName] = useState(''), [institution, setInstitution] = useState(''), [contact, setContact] = useState(''), [purpose, setPurpose] = useState(''), [amount, setAmount] = useState(10), [predictions, setPredictions] = useState(20);
  useEffect(() => {
    const show = (event: Event) => {
      const data = (event as CustomEvent).detail || {};
      if (data.exhausted) { setOpen(false); return; }
      if (pending.current) { setOpen(true); return; }
      const current = ++revision.current;
      const saved = savedQuota(); setEmail(saved.email); setKey(saved.key);
      setQuota(data.quota); setTab(data.tab === 'request' ? 'request' : 'key'); setError(''); setNotice(''); setOpen(true);
      void fetchQuota().then(value => {
        if (revision.current === current) setQuota(value);
      }).catch(() => {
        if (revision.current === current) setError(zh ? '无法刷新额度，请稍后重试。' : 'Could not refresh the allowance. Try again later.');
      });
    };
    window.addEventListener(QUOTA_EVENT, show); return () => window.removeEventListener(QUOTA_EVENT, show);
  }, [zh]);
  useDialogEffect(() => { if (open) ref.current?.showModal(); else ref.current?.close(); }, [open]);
  function begin(action: 'save' | 'remove') {
    if (pending.current) return false;
    pending.current = true;
    ++revision.current; // An initial status request can still be in flight.
    setBusy(action); setError(''); setNotice('');
    return true;
  }
  function finish() {
    pending.current = false;
    setBusy(null);
  }
  async function remove() {
    if (!begin('remove')) return;
    try {
      const status = await disconnectQuota();
      if (status === 'disconnect-failed') {
        setError(t('Could not disconnect. Your saved key was kept. Try again later.', '未能断开连接，浏览器仍保留原 key。请稍后重试。'));
        return;
      }
      setQuota(undefined);
      if (status === 'storage-failed') {
        setError(t('Disconnected, but the browser could not delete the saved key.', '已断开连接，但浏览器无法删除保存的 key。'));
        return;
      }
      setKey(''); setEmail('');
      setNotice(t('Key removed from this browser.', '已清除此浏览器保存的 key。'));
      try {
        setQuota(await fetchQuota());
      } catch {
        setError(t('Could not refresh the allowance. Try again later.', '无法刷新额度，请稍后重试。'));
      }
    } finally { finish(); }
  }
  async function bind(event: React.FormEvent) {
    event.preventDefault();
    if (!begin('save')) return;
    try {
      const value = { email: email.trim().toLowerCase(), key: key.trim() };
      const result = await validateQuota(value);
      if (result.status !== 'ok') {
        const messages = {
          invalid: t('Check your email and quota key. The key may have expired.', '请检查邮箱和额度 key 是否正确，或确认 key 是否已过期。'),
          'rate-limited': t('Too many attempts. Please try again later.', '尝试次数过多，请稍后重试。'),
          unavailable: t('Could not verify your key. Check your connection and try again.', '暂时无法验证额度 key，请检查网络连接后重试。'),
        };
        setError(messages[result.status]);
        return;
      }
      try { saveQuota(value); }
      catch {
        setError(t('This browser could not save the key.', '浏览器无法保存此 key。'));
        return;
      }
      setEmail(value.email); setKey(value.key); setQuota(result.quota); setNotice(t('Saved on this browser. Your allowance is ready.', '已在此浏览器保存，额度已生效。'));
    } finally { finish(); }
  }
  function request(event: React.FormEvent) {
    event.preventDefault(); setError(''); setNotice('');
    if (![name, institution, email, contact, purpose].every(value => value.trim())) {
      setError(t('Please complete your details and describe a bug or suggestion.', '请填写完整信息和 Bug 或建议。'));
      return;
    }
    window.location.href = allowanceEmailLink({
      name, institution, email, contact, feedback: purpose, conversations: amount, predictions,
    });
    setNotice(t('Complete and send the request in your email app.', '请在邮件客户端中确认并发送申请。'));
  }
  return <dialog ref={ref} className="access-dialog" aria-labelledby="quota-dialog-title"
    {...controlledDialogEvents(() => setOpen(false))}>
    <div className="access-dialog-inner">
      <header><h2 id="quota-dialog-title">{t('Extra allowance (Feedback)', '额外额度（反馈）')}</h2><button type="button" aria-label={t('Close', '关闭')} onClick={() => setOpen(false)}>×</button></header>
      <p>{t('Daily allowances for new conversations and model predictions are shared across the online service. Existing conversations can continue.', '新对话和模型推理的每日额度由各在线入口共享。已有对话可继续使用。')}</p>
      {quota?.enforced && <div className="access-quota-line"><strong>{quota.remaining} / {quota.limit}</strong><span>{t('new conversations remaining today', '个新对话今日可用')}{quota.resets_at ? ` · ${t('Resets', '重置')} ${new Date(quota.resets_at).toLocaleString(zh ? 'zh-CN' : 'en-GB', { month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit' })}` : ''}</span></div>}
      {quota?.enforced && quota.compute?.prediction && <div className="access-quota-line">
        <strong>{quota.compute.prediction.remaining} / {quota.compute.prediction.limit}</strong>
        <span>{t('model predictions remaining today', '次模型推理今日可用')}</span>
      </div>}
      <div className="access-tabs"><button type="button" aria-pressed={tab === 'key'} onClick={() => { setTab('key'); setNotice(''); }}>{t('Use a key', '填写额度 key')}</button><button type="button" aria-pressed={tab === 'request'} onClick={() => { setTab('request'); setNotice(''); }}>{t('Request allowance', '申请额度')}</button></div>
      {tab === 'key' ? <form onSubmit={bind} aria-busy={!!busy}>
        <label>{t('Email', '邮箱')}<input type="email" disabled={!!busy} autoComplete="email" required value={email} onChange={e => setEmail(e.target.value)}/></label>
        <label>{t('Quota key', '额度 key')}<input type="password" autoComplete="off" disabled={!!busy} required value={key} onChange={e => setKey(e.target.value)} placeholder="vfq_…"/></label>
        <p className="access-hint">{t('Saved in this browser. The same key shares its daily allowance across devices.', '保存在此浏览器；同一 key 在不同设备上共享每日额度。')}</p>
        <div className="access-actions">
          <button className="access-primary" disabled={!!busy}>
            {busy === 'save' ? t('Checking…', '验证中…') : t('Save key', '保存并使用')}
          </button>
          {savedQuota().key && <button type="button" disabled={!!busy} onClick={remove}>
            {busy === 'remove' ? t('Removing…', '清除中…') : t('Remove saved key', '清除保存')}
          </button>}
        </div>
      </form> : <form onSubmit={request}>
        <div className="access-form-grid"><label>{t('Name', '姓名')}<input required maxLength={100} value={name} onChange={e => setName(e.target.value)}/></label><label>{t('Institution', '单位')}<input required maxLength={200} value={institution} onChange={e => setInstitution(e.target.value)}/></label></div>
        <label>{t('Email', '邮箱')}<input type="email" required value={email} onChange={e => setEmail(e.target.value)}/></label>
        <label>{t('Contact', '联系方式')}<input required maxLength={200} value={contact} onChange={e => setContact(e.target.value)} placeholder={t('Phone or another contact method', '电话或其他联系方式')}/></label>
        <div className="access-form-grid"><label>{t('Extra conversations per day', '申请额外每日对话数')}<input type="number" min={0} max={10000} required value={amount} onChange={e => setAmount(Number(e.target.value))}/></label>
        <label>{t('Extra model predictions per day', '申请额外每日模型推理数')}<input type="number" min={0} max={10000} required value={predictions} onChange={e => setPredictions(Number(e.target.value))}/></label></div>
        <p className="access-hint">{t('More specific, useful feedback can improve your chances of approval and the allowance awarded.', '更多具体、有价值的 Bug 或建议，有助于提高额度申请的获批机会和数额。')}</p>
        <label>{t('Bugs or suggestions', 'Bug 或改进建议')}<textarea required maxLength={5000} rows={5} value={purpose} onChange={e => setPurpose(e.target.value)}/></label>
        <button className="access-primary" disabled={!!busy}>{t('Request by email','通过邮件申请')}</button><p className="access-hint">tanyang.august@sjtu.edu.cn</p>
      </form>}
      {error && <p role="alert" className="access-error">{error}</p>}{notice && <p role="status" className="access-notice">{notice}</p>}
    </div>
  </dialog>;
}
