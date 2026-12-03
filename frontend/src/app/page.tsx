import { SourceImportPanel } from "@/components/SourceImportPanel";

export default function HomePage() {
  return (
    <main className="main">
      <p className="lead">英語の字幕を取り込んで、学習の素材にしましょう。</p>
      <SourceImportPanel />
    </main>
  );
}
