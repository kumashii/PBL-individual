"use client";

import { useEffect, useId, useState, type FormEvent } from "react";

import { Avatar } from "@/components/Avatar";
import { AvatarDialog } from "@/components/AvatarDialog";
import { useProfile } from "@/components/ProfileProvider";
import { ApiError, getProfile, updateDisplayName, type Profile, type ProfileWeek } from "@/lib/api";
import { DISPLAY_NAME_MAX_LENGTH, countChars, displayNameError, shortDate } from "@/lib/profile";

/**
 * プロフィール画面（issue #76）。表示名を決める欄と、単語帳から数えた学習の記録（数とグラフ）を出す。
 * 見せ方は、オーナーがモックで決めた（名前を大きく見せ、記録は 4 枚の数と、割合の帯、週ごとの棒と折れ線）。
 */
export function ProfileView() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    getProfile()
      .then((value) => {
        if (active) {
          setProfile(value);
        }
      })
      .catch(() => {
        if (active) {
          setLoadError("プロフィールを読み込めませんでした。ページを再読み込みしてください。");
        }
      });
    return () => {
      active = false;
    };
  }, []);

  return (
    <section className="profile" aria-labelledby="profile-title">
      <h2 id="profile-title">プロフィール</h2>
      {loadError ? (
        <p className="notice notice-error" role="alert">
          {loadError}
        </p>
      ) : null}
      {profile === null && loadError === null ? <p className="muted">読み込み中です。</p> : null}
      {profile ? (
        <>
          <NameCard profile={profile} onSaved={setProfile} />
          <StudyRecord profile={profile} />
        </>
      ) : null}
    </section>
  );
}

function NameCard({ profile, onSaved }: { profile: Profile; onSaved: (profile: Profile) => void }) {
  const { setDisplayName } = useProfile();
  const name = profile.display_name;
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [saved, setSaved] = useState(false);
  const [choosingAvatar, setChoosingAvatar] = useState(false);
  const inputId = useId();
  const hintId = useId();

  function startEditing() {
    setDraft(name ?? "");
    setError(null);
    setSaved(false);
    setEditing(true);
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    // 送る前に確かめて、だめな名前は送らない。理由はバックエンドと同じ言葉で出す。
    const problem = displayNameError(draft);
    if (problem) {
      setError(problem);
      return;
    }
    setSaving(true);
    try {
      const next = await updateDisplayName(draft.trim());
      onSaved(next);
      setDisplayName(next.display_name);
      setEditing(false);
      setSaved(true);
    } catch (err) {
      setError(
        err instanceof ApiError && err.code === "INVALID_REQUEST" && err.message
          ? err.message
          : "保存できませんでした。時間をおいてもう一度試してください。",
      );
    } finally {
      setSaving(false);
    }
  }

  const length = countChars(draft.trim());

  return (
    <div className="card profile-card">
      <Avatar
        animal={profile.avatar.animal}
        accessory={profile.avatar.accessory}
        name={name}
        size={80}
        className="profile-avatar"
      />
      {editing ? (
        <form className="profile-name-form" onSubmit={save} noValidate>
          <label htmlFor={inputId} className="profile-label">
            表示名
          </label>
          <div className="profile-name-row">
            <input
              id={inputId}
              className="profile-name-input"
              value={draft}
              onChange={(event) => {
                setDraft(event.target.value);
                setError(null);
              }}
              aria-invalid={error ? true : undefined}
              aria-describedby={hintId}
              autoComplete="nickname"
              autoFocus
            />
            <button type="submit" className="button-primary" disabled={saving}>
              {saving ? "保存中…" : "保存する"}
            </button>
            <button type="button" className="button-secondary" onClick={() => setEditing(false)} disabled={saving}>
              やめる
            </button>
          </div>
          <div className="profile-name-hint" id={hintId}>
            {error ? (
              <span className="profile-name-error" role="alert">
                {error}
              </span>
            ) : (
              <span>メニューに出る名前です。</span>
            )}
            <span className={length > DISPLAY_NAME_MAX_LENGTH ? "profile-name-count is-over" : "profile-name-count"}>
              {length} / {DISPLAY_NAME_MAX_LENGTH}
            </span>
          </div>
        </form>
      ) : (
        <>
          <div className="profile-name-block">
            <span className="profile-label">表示名</span>
            {name ? (
              <span className="profile-name">{name}</span>
            ) : (
              <span className="profile-name is-empty">まだ決めていません</span>
            )}
            <span className="profile-email">{profile.email}</span>
            {saved ? (
              <span className="profile-saved" role="status">
                保存しました
              </span>
            ) : null}
          </div>
          <div className="profile-actions">
            <button type="button" className="button-secondary profile-edit" onClick={() => setChoosingAvatar(true)}>
              アイコンを変える
            </button>
            <button type="button" className="button-secondary profile-edit" onClick={startEditing}>
              <PencilIcon />
              {name ? "名前を変える" : "名前を決める"}
            </button>
          </div>
        </>
      )}
      {choosingAvatar ? (
        <AvatarDialog
          profile={profile}
          onClose={() => setChoosingAvatar(false)}
          onSaved={(next) => {
            onSaved(next);
            setChoosingAvatar(false);
          }}
        />
      ) : null}
    </div>
  );
}

function StudyRecord({ profile }: { profile: Profile }) {
  const stats = profile.stats;
  return (
    <>
      <h3 className="profile-heading">学習の記録</h3>
      <div className="profile-tiles">
        <Tile label="単語帳の単語" value={stats.vocabulary_count} />
        <Tile label="復習した単語" value={stats.reviewed_count} tone="blue" />
        <Tile label="覚えた" value={stats.known_count} tone="green" />
        <Tile label="まだ" value={stats.learning_count} tone="orange" />
      </div>
      <BreakdownBar
        known={stats.known_count}
        learning={stats.learning_count}
        unreviewed={stats.unreviewed_count}
        total={stats.vocabulary_count}
      />
      <div className="profile-charts">
        <WeekChart
          kind="bar"
          title="週ごとに保存した単語"
          weeks={stats.weeks}
          values={stats.weeks.map((week) => week.saved)}
          tip={(week) => `${shortDate(week.week_start)} の週：${week.saved} 語`}
        />
        <WeekChart
          kind="line"
          title="単語帳の単語数の移り変わり"
          weeks={stats.weeks}
          values={stats.weeks.map((week) => week.total)}
          tip={(week) => `${shortDate(week.week_start)} の週の終わり：${week.total} 語`}
        />
      </div>
    </>
  );
}

function Tile({ label, value, tone }: { label: string; value: number; tone?: "blue" | "green" | "orange" }) {
  return (
    <div className="card profile-tile">
      <span className="profile-tile-label">{label}</span>
      <span className={`profile-tile-value${tone ? ` is-${tone}` : ""}`}>
        {value}
        <span className="profile-tile-unit">語</span>
      </span>
    </div>
  );
}

/** 単語帳の中身を、覚えた・まだ・まだ答えていないの割合で 1 本の帯にする。 */
function BreakdownBar({
  known,
  learning,
  unreviewed,
  total,
}: {
  known: number;
  learning: number;
  unreviewed: number;
  total: number;
}) {
  const parts = [
    { key: "known", label: "覚えた", value: known },
    { key: "learning", label: "まだ", value: learning },
    { key: "unreviewed", label: "まだ答えていない", value: unreviewed },
  ];
  return (
    <div className="card profile-breakdown">
      <div className="profile-breakdown-head">
        <h3>単語帳の中身（{total} 語）</h3>
        <ul className="profile-legend">
          {parts.map((part) => (
            <li key={part.key}>
              <span className={`profile-swatch is-${part.key}`} aria-hidden="true" />
              {part.label} {part.value} 語
            </li>
          ))}
        </ul>
      </div>
      {total === 0 ? (
        <div className="profile-bar is-empty">
          <span>単語を保存すると、ここに割合が出ます。</span>
        </div>
      ) : (
        <div className="profile-bar" role="img" aria-label={parts.map((part) => `${part.label} ${part.value} 語`).join("、")}>
          {parts
            .filter((part) => part.value > 0)
            .map((part) => (
              <span
                key={part.key}
                className={`profile-bar-part is-${part.key}`}
                style={{ flexGrow: part.value }}
                title={`${part.label} ${part.value} 語`}
              />
            ))}
        </div>
      )}
    </div>
  );
}

// グラフの描き方。座標は viewBox の中の値で、画面の幅に合わせて縮む。
const CHART = { width: 440, height: 232, left: 52, right: 432, top: 20, bottom: 180 } as const;

/** 目盛りの上の値。0〜上の値を 3 つに分けて、きりのよい数（1・2・5 の 10 倍）になるようにする。 */
export function niceTop(max: number): number {
  const rough = Math.max(max, 3) / 3;
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 5, 10].map((unit) => unit * power).find((value) => value >= rough) ?? 10 * power;
  return step * 3;
}

function WeekChart({
  kind,
  title,
  weeks,
  values,
  tip,
}: {
  kind: "bar" | "line";
  title: string;
  weeks: ProfileWeek[];
  values: number[];
  tip: (week: ProfileWeek) => string;
}) {
  const [hovered, setHovered] = useState<number | null>(null);
  const top = niceTop(Math.max(0, ...values));
  const step = (CHART.right - CHART.left) / Math.max(weeks.length, 1);
  const y = (value: number) => CHART.bottom - (value / top) * (CHART.bottom - CHART.top);
  const x = (index: number) => CHART.left + step * (index + 0.5);
  const ticks = [0, top / 3, (top / 3) * 2, top];
  const points = values.map((value, index) => ({ x: x(index), y: y(value) }));
  const barWidth = Math.min(24, step * 0.6);
  const last = values.length - 1;

  return (
    <div className="card profile-chart">
      <h3>{title}</h3>
      <div className="profile-chart-plot">
        <svg viewBox={`0 0 ${CHART.width} ${CHART.height}`} width="100%" aria-hidden="true" focusable="false">
          {ticks.map((tick, index) => (
            <g key={tick}>
              <line x1={CHART.left} x2={CHART.right} y1={y(tick)} y2={y(tick)} className="chart-grid" />
              <text x={CHART.left - 8} y={y(tick) + 4} textAnchor="end" className="chart-tick">
                {index === ticks.length - 1 ? `${tick}語` : tick}
              </text>
            </g>
          ))}
          <line x1={CHART.left} x2={CHART.right} y1={CHART.bottom} y2={CHART.bottom} className="chart-axis" />
          {kind === "line" ? (
            <path d={points.map((point, index) => `${index ? "L" : "M"}${point.x} ${point.y}`).join("")} className="chart-line" />
          ) : null}
          {values.map((value, index) => {
            const on = hovered === index;
            return (
              <g key={weeks[index].week_start}>
                {kind === "bar" && value > 0 ? (
                  <path d={barPath(x(index) - barWidth / 2, y(value), barWidth)} className={on ? "chart-bar is-on" : "chart-bar"} />
                ) : null}
                {kind === "line" ? (
                  <circle cx={points[index].x} cy={points[index].y} r={on ? 6 : 4} className="chart-dot" />
                ) : null}
                <text x={x(index)} y={200} textAnchor="middle" className="chart-tick">
                  {shortDate(weeks[index].week_start)}
                </text>
                <rect
                  x={CHART.left + step * index}
                  y={12}
                  width={step}
                  height={CHART.bottom - 12 + 4}
                  fill="transparent"
                  onMouseEnter={() => setHovered(index)}
                  onMouseLeave={() => setHovered(null)}
                />
              </g>
            );
          })}
          {kind === "line" && last >= 0 ? (
            <text x={points[last].x - 10} y={points[last].y - 8} textAnchor="end" className="chart-last">
              {values[last]} 語
            </text>
          ) : null}
          <text x={(CHART.left + CHART.right) / 2} y={228} textAnchor="middle" className="chart-axis-title">
            週（月曜日の日付）
          </text>
        </svg>
        {hovered !== null ? (
          <div className="chart-tip" style={{ left: `${(x(hovered) / CHART.width) * 100}%` }}>
            {tip(weeks[hovered])}
          </div>
        ) : null}
      </div>
      {/* グラフは目で見る人向け。読み上げでは、同じ数を表で伝える。 */}
      <table className="visually-hidden">
        <caption>{title}</caption>
        <tbody>
          {weeks.map((week, index) => (
            <tr key={week.week_start}>
              <th scope="row">{shortDate(week.week_start)} の週</th>
              <td>{values[index]} 語</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** 上の角だけを丸めた棒。下は軸にそろえる。 */
function barPath(left: number, top: number, width: number): string {
  const radius = Math.min(4, (CHART.bottom - top) / 2, width / 2);
  const right = left + width;
  return `M${left} ${CHART.bottom}V${top + radius}Q${left} ${top} ${left + radius} ${top}H${right - radius}Q${right} ${top} ${right} ${top + radius}V${CHART.bottom}Z`;
}

function PencilIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" focusable="false">
      <path d="M4 20h4L19 9l-4-4L4 16z" />
    </svg>
  );
}
