import { ProvisionalSourceForm } from "@/components/ProvisionalSourceForm";

export default function HomePage() {
  return (
    <div className="page">
      <header className="header">
        <h1>英語字幕学習アプリ</h1>
      </header>
      <main className="main">
        <ProvisionalSourceForm />
      </main>
    </div>
  );
}
