"use client";

import { useEffect, useImperativeHandle, useRef, useState, type Ref } from "react";

// YouTube IFrame Player API のうち、この画面で使う分だけの型。
// @types/youtube を足さないのは、使うのが数個のメソッドだけで、依存を増やすほどではないため。
type YtPlayer = {
  getCurrentTime(): number;
  seekTo(seconds: number, allowSeekAhead: boolean): void;
  playVideo(): void;
  destroy(): void;
};

type YtNamespace = {
  Player: new (
    element: HTMLElement,
    options: {
      videoId: string;
      width?: string;
      height?: string;
      playerVars?: Record<string, number | string>;
      events?: {
        onReady?: () => void;
        onError?: (event: { data: number }) => void;
      };
    },
  ) => YtPlayer;
};

declare global {
  interface Window {
    YT?: YtNamespace;
    onYouTubeIframeAPIReady?: () => void;
  }
}

let apiPromise: Promise<YtNamespace> | null = null;

// API の読み込みは、ページ全体で 1 回だけにする。画面を行き来しても script を重ねて足さないため。
function loadYoutubeApi(): Promise<YtNamespace> {
  if (window.YT?.Player) {
    return Promise.resolve(window.YT);
  }
  if (apiPromise === null) {
    apiPromise = new Promise((resolve, reject) => {
      const previous = window.onYouTubeIframeAPIReady;
      window.onYouTubeIframeAPIReady = () => {
        previous?.();
        if (window.YT) {
          resolve(window.YT);
        }
      };
      const script = document.createElement("script");
      script.src = "https://www.youtube.com/iframe_api";
      script.async = true;
      script.onerror = () => {
        // 失敗を覚えたままにすると、再読み込みするまで二度と試せないため、次の表示で読み直せるようにする。
        apiPromise = null;
        reject(new Error("YouTube IFrame Player API を読み込めませんでした。"));
      };
      document.head.appendChild(script);
    });
  }
  return apiPromise;
}

// 再生位置を読む間隔。字幕の 1 行はたいてい 1 秒以上あるので、これくらいでハイライトの遅れは気にならない。
const POLL_INTERVAL_MS = 250;

export type YoutubePlayerHandle = {
  /** 指定の位置（ミリ秒）へ移動して再生する。 */
  seekTo(ms: number): void;
};

type Props = {
  videoId: string;
  /** 再生位置（ミリ秒）が変わったときに呼ぶ。 */
  onTimeChange: (ms: number) => void;
  ref?: Ref<YoutubePlayerHandle>;
};

export function YoutubePlayer({ videoId, onTimeChange, ref }: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const playerRef = useRef<YtPlayer | null>(null);
  const readyRef = useRef(false);
  const onTimeChangeRef = useRef(onTimeChange);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    onTimeChangeRef.current = onTimeChange;
  }, [onTimeChange]);

  useImperativeHandle(
    ref,
    () => ({
      seekTo(ms: number) {
        const player = playerRef.current;
        if (player === null || !readyRef.current) {
          return;
        }
        player.seekTo(ms / 1000, true);
        player.playVideo();
        // 次の読み取りを待たずにハイライトを動かす。押した行がすぐ光るようにするため。
        onTimeChangeRef.current(ms);
      },
    }),
    [],
  );

  useEffect(() => {
    const container = containerRef.current;
    if (container === null) {
      return;
    }
    let cancelled = false;
    let timer: ReturnType<typeof setInterval> | undefined;
    let lastMs = -1;
    // YouTube の API は渡した要素を iframe に置き換える。React が描いた要素を置き換えられると
    // React の管理とずれるため、中に自前の要素を作って渡す。
    const target = document.createElement("div");
    container.appendChild(target);

    loadYoutubeApi()
      .then((YT) => {
        if (cancelled) {
          return;
        }
        const player = new YT.Player(target, {
          videoId,
          width: "100%",
          height: "100%",
          playerVars: { playsinline: 1, rel: 0 },
          events: {
            onReady: () => {
              // YouTube からの知らせは iframe 経由で非同期に届くため、片付けのあとに呼ばれることがある。
              // ここでタイマーを起動すると、片付けの clearInterval より後なので誰も止められない。
              if (cancelled) {
                return;
              }
              readyRef.current = true;
              // 一時停止中にシークしたときも位置が変わるので、再生中に限らず読み続ける。
              // playerRef ではなく、この effect で作った player を読む。開発時に画面が二重に作られても、
              // 前の effect の処理が次のプレイヤーに触らないようにするため。
              timer = setInterval(() => {
                const ms = Math.round(player.getCurrentTime() * 1000);
                if (ms !== lastMs) {
                  lastMs = ms;
                  onTimeChangeRef.current(ms);
                }
              }, POLL_INTERVAL_MS);
            },
            onError: (event) => {
              // onReady と同じ理由で、片付けたあとのプレイヤーのエラーは、今の画面に出さない。
              if (!cancelled) {
                setError(describePlayerError(event.data));
              }
            },
          },
        });
        playerRef.current = player;
      })
      .catch(() => {
        if (!cancelled) {
          setError("動画プレイヤーを読み込めませんでした。通信を確認して、ページを再読み込みしてください。");
        }
      });

    return () => {
      cancelled = true;
      clearInterval(timer);
      readyRef.current = false;
      playerRef.current?.destroy();
      playerRef.current = null;
      container.replaceChildren();
    };
  }, [videoId]);

  return (
    <div className="player">
      <div className="player-frame" ref={containerRef} />
      {error ? (
        <p className="notice notice-error" role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}

// エラー番号は YouTube IFrame Player API の onError の仕様による。
function describePlayerError(code: number): string {
  if (code === 101 || code === 150) {
    return "この動画は、ほかのサイトでの再生が許可されていません。字幕の一覧は読めます。";
  }
  if (code === 100) {
    return "動画が見つかりません。削除されたか、非公開になった可能性があります。字幕の一覧は読めます。";
  }
  return "動画を再生できませんでした。字幕の一覧は読めます。";
}
