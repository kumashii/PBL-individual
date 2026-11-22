import { StudyView } from "@/components/StudyView";

type Props = {
  params: Promise<{ sourceId: string }>;
  searchParams: Promise<{ cue?: string | string[] }>;
};

export default async function StudyPage({ params, searchParams }: Props) {
  const { sourceId } = await params;
  // 単語帳の「開く」から来たときは ?cue={字幕行の id} が付く。その行がわかるように表示する。
  const { cue } = await searchParams;
  return (
    <main className="main main-wide">
      <StudyView sourceId={sourceId} targetCueId={typeof cue === "string" ? cue : null} />
    </main>
  );
}
