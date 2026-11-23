"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { SourceList } from "@/components/SourceList";
import { SubtitleFileImportForm } from "@/components/SubtitleFileImportForm";
import { YoutubeImportForm } from "@/components/YoutubeImportForm";
import {
  importSubtitleFile,
  importYoutubeSource,
  listSources,
  type Source,
  type SourceImportResult,
} from "@/lib/api";
import { checkSubtitleFile, describeImportError, type ImportKind } from "@/lib/importMessages";

// studyHref は、取り込みに成功したときだけ付ける。その字幕の学習画面への入り口にする。
type Notice = { kind: "success" | "error"; text: string; studyHref?: string };

export function SourceImportPanel() {
  // 取り込みは同時に1つだけにする。YouTube とファイルを並行で送ると、どちらの結果か分かりにくくなるため。
  const [busy, setBusy] = useState<ImportKind | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [sources, setSources] = useState<Source[]>([]);
  const [listLoading, setListLoading] = useState(true);
  const [listError, setListError] = useState<string | null>(null);
  const [lastImportedId, setLastImportedId] = useState<string | null>(null);

  const refreshSources = useCallback(async () => {
    try {
      setSources(await listSources());
      setListError(null);
    } catch {
      setListError("一覧を取得できませんでした。ページを再読み込みしてください。");
    } finally {
      setListLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshSources();
  }, [refreshSources]);

  async function runImport(
    kind: ImportKind,
    send: () => Promise<SourceImportResult>,
  ): Promise<boolean> {
    setBusy(kind);
    setNotice(null);
    try {
      const result = await send();
      setNotice({
        kind: "success",
        text: `${result.cue_count}件の字幕を保存しました（${result.title ?? "無題"}）。`,
        studyHref: `/study/${result.id}`,
      });
      setLastImportedId(result.id);
      await refreshSources();
      return true;
    } catch (error) {
      setNotice({ kind: "error", text: describeImportError(error, kind) });
      return false;
    } finally {
      setBusy(null);
    }
  }

  function onImportYoutube(url: string): Promise<boolean> {
    return runImport("youtube", () => importYoutubeSource(url));
  }

  async function onImportFile(file: File): Promise<boolean> {
    const problem = checkSubtitleFile(file);
    if (problem !== null) {
      setNotice({ kind: "error", text: problem });
      return false;
    }
    return runImport("file", () => importSubtitleFile(file));
  }

  return (
    <>
      {/* 広い画面では 2 つの取り込みを横に並べる（issue #48）。 */}
      <div className="import-grid">
        <YoutubeImportForm
          disabled={busy !== null}
          busy={busy === "youtube"}
          onImport={onImportYoutube}
        />
        <SubtitleFileImportForm
          disabled={busy !== null}
          busy={busy === "file"}
          onImport={onImportFile}
        />
      </div>
      {/* 結果の欄は常に置き、中身だけを変える。aria-live が中身の変化を読み上げるため。 */}
      <div className="notice-area" aria-live="polite">
        {notice ? (
          <p className={`notice notice-${notice.kind}`} role={notice.kind === "error" ? "alert" : "status"}>
            {notice.text}
            {notice.studyHref ? (
              <>
                {" "}
                <Link href={notice.studyHref}>学習を始める</Link>
              </>
            ) : null}
          </p>
        ) : null}
      </div>
      <SourceList
        items={sources}
        loading={listLoading}
        error={listError}
        highlightId={lastImportedId}
      />
    </>
  );
}
