import { Link } from 'react-router-dom';
import { useLang } from '../lib/i18n';
import { ModelGlyph } from '../components/ModelPlatformShared';
import '../online-library.css';

export function OnlineLibraryPage() {
  const { lang } = useLang();
  const zh = lang === 'zh';
  return <section className="online-library-unavailable">
    <h1>{zh ? '文件库' : 'Library'}</h1>
    <div role="status">
      <ModelGlyph kind="data" size={30} />
      <h2>{zh ? '文件库仅在本地版可用' : 'Library is available locally'}</h2>
      <p>{zh ? '在线版请在原对话右上角打开文件，或在模型广场的「我的作业」中下载预测结果。'
        : 'Open Files in the original chat, or use My jobs in Model Plaza to download prediction results.'}</p>
      <div>
        <Link to={`/${lang}/agent/chat`}>{zh ? '返回对话' : 'Back to chat'}</Link>
        <Link to={`/${lang}/models`}>{zh ? '模型广场' : 'Model Plaza'} →</Link>
      </div>
    </div>
  </section>;
}
