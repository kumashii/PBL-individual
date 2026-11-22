import { SourceImportPanel } from "@/components/SourceImportPanel";

export default function HomePage() {
  return (
    <div className="page">
      <header className="header">
        <h1>英語字幕学習アプリ</h1>
      </header>
      <main className="main">
        <p className="lead">英語の字幕を取り込んで、学習の素材にしましょう。</p>
        <SourceImportPanel />
      </main>
    </div>
  );
}
