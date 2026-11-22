import Link from "next/link";

import { StudyView } from "@/components/StudyView";

type Props = {
  params: Promise<{ sourceId: string }>;
};

export default async function StudyPage({ params }: Props) {
  const { sourceId } = await params;
  return (
    <div className="page">
      <header className="header header-row">
        <h1>
          <Link href="/">英語字幕学習アプリ</Link>
        </h1>
        <Link href="/" className="header-link">
          トップへ
        </Link>
      </header>
      <main className="main main-wide">
        <StudyView sourceId={sourceId} />
      </main>
    </div>
  );
}
