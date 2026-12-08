import type { ReactNode } from "react";

/**
 * プロフィールのアイコン（issue #80）。動物の絵に小物を重ねる。
 * 絵はアプリに同梱する（画像の置き場所や外部のサービスが要らないように。オーナーとモックで決めた）。
 * 動物を選んでいなければ、名前の頭文字の丸、名前も無ければ人の形を出す（これまでと同じ見た目）。
 */
export function Avatar({
  animal,
  accessory = null,
  name = null,
  size = 36,
  className,
}: {
  animal: string | null;
  accessory?: string | null;
  /** 頭文字に使う表示名。 */
  name?: string | null;
  size?: number;
  className?: string;
}) {
  const face = animal ? ANIMALS[animal] : undefined;
  const letter = name ? (Array.from(name.trim())[0] ?? "").toUpperCase() : "";
  const eyes = (animal && EYES[animal]) || (letter ? EYES.initial : EYES.empty);
  return (
    <span
      className={`avatar${className ? ` ${className}` : ""}`}
      style={{ width: size, height: size }}
      aria-hidden="true"
    >
      {face ? (
        <svg viewBox="0 0 64 64" width={size} height={size} focusable="false">
          {face}
        </svg>
      ) : letter ? (
        <span className="avatar-initial" style={{ fontSize: Math.round(size * 0.44) }}>
          {letter}
        </span>
      ) : (
        <svg viewBox="0 0 64 64" width={size} height={size} focusable="false">
          <circle cx="32" cy="32" r="32" fill="#e5e5e5" />
          <circle cx="32" cy="26" r="9" fill="none" stroke="#5f5f5f" strokeWidth="4" />
          <path d="M16 50 A16 16 0 0 1 48 50" fill="none" stroke="#5f5f5f" strokeWidth="4" strokeLinecap="round" />
        </svg>
      )}
      {accessory && ACCESSORIES[accessory] ? (
        <svg className="avatar-accessory" viewBox="0 0 64 64" width={size} height={size} focusable="false">
          {ACCESSORIES[accessory](eyes)}
        </svg>
      ) : null}
    </span>
  );
}

const DARK = "#3c3c3c";

/** 目の位置（左の x、右の x、y）。メガネを動物ごとの目に合わせて置くために使う。 */
type Eyes = [number, number, number];
const EYES: Record<string, Eyes> = {
  bear: [25, 39, 33],
  cat: [25, 39, 34],
  dog: [25, 39, 32],
  rabbit: [26, 38, 38],
  panda: [24.5, 39.5, 34],
  penguin: [26, 38, 35],
  fox: [25, 39, 34],
  owl: [24, 40, 32],
  frog: [21, 43, 23],
  koala: [24, 40, 33],
  chick: [26, 38, 35],
  hamster: [25, 39, 35],
  initial: [24, 40, 28],
  empty: [25, 39, 26],
};

function Eye({ x, y, r = 2.5 }: { x: number; y: number; r?: number }) {
  return <circle cx={x} cy={y} r={r} fill={DARK} />;
}

const ANIMALS: Record<string, ReactNode> = {
  bear: (
    <>
      <circle cx="32" cy="32" r="32" fill="#f3e3d3" />
      <circle cx="17" cy="21" r="8" fill="#b97a4a" />
      <circle cx="47" cy="21" r="8" fill="#b97a4a" />
      <circle cx="17" cy="21" r="4" fill="#e0b48c" />
      <circle cx="47" cy="21" r="4" fill="#e0b48c" />
      <circle cx="32" cy="36" r="19" fill="#b97a4a" />
      <ellipse cx="32" cy="42" rx="9" ry="6.5" fill="#f1d6b8" />
      <ellipse cx="32" cy="39.5" rx="3" ry="2.2" fill={DARK} />
      <Eye x={25} y={33} />
      <Eye x={39} y={33} />
    </>
  ),
  cat: (
    <>
      <circle cx="32" cy="32" r="32" fill="#fde7cf" />
      <path d="M14 28 L17 9 L30 20 Z" fill="#f2a65a" />
      <path d="M50 28 L47 9 L34 20 Z" fill="#f2a65a" />
      <circle cx="32" cy="36" r="19" fill="#f2a65a" />
      <Eye x={25} y={34} />
      <Eye x={39} y={34} />
      <path d="M29.5 40 L34.5 40 L32 42.8 Z" fill="#e0707a" />
      <path
        d="M12 40 L22 41 M12 45 L22 43 M52 40 L42 41 M52 45 L42 43"
        stroke="#9a5f2a"
        strokeWidth="1.5"
        strokeLinecap="round"
      />
    </>
  ),
  dog: (
    <>
      <circle cx="32" cy="32" r="32" fill="#efe3d6" />
      <circle cx="32" cy="35" r="18" fill="#d9a066" />
      <ellipse cx="15" cy="32" rx="6" ry="12" fill="#8c5a2b" />
      <ellipse cx="49" cy="32" rx="6" ry="12" fill="#8c5a2b" />
      <ellipse cx="32" cy="43" rx="9" ry="7" fill="#f3dcc0" />
      <ellipse cx="32" cy="39.5" rx="3.5" ry="2.5" fill={DARK} />
      <Eye x={25} y={32} />
      <Eye x={39} y={32} />
    </>
  ),
  rabbit: (
    <>
      <circle cx="32" cy="32" r="32" fill="#fde4ec" />
      <ellipse cx="24" cy="17" rx="5.5" ry="13" fill="#ffffff" />
      <ellipse cx="40" cy="17" rx="5.5" ry="13" fill="#ffffff" />
      <ellipse cx="24" cy="18" rx="2.5" ry="9" fill="#f7b6c8" />
      <ellipse cx="40" cy="18" rx="2.5" ry="9" fill="#f7b6c8" />
      <circle cx="32" cy="40" r="16" fill="#ffffff" />
      <Eye x={26} y={38} r={2.3} />
      <Eye x={38} y={38} r={2.3} />
      <ellipse cx="32" cy="43" rx="2.2" ry="1.6" fill="#e0707a" />
      <circle cx="22" cy="44" r="2.6" fill="#ffd1dc" />
      <circle cx="42" cy="44" r="2.6" fill="#ffd1dc" />
    </>
  ),
  panda: (
    <>
      <circle cx="32" cy="32" r="32" fill="#e3f3e0" />
      <circle cx="17" cy="20" r="7" fill={DARK} />
      <circle cx="47" cy="20" r="7" fill={DARK} />
      <circle cx="32" cy="36" r="19" fill="#ffffff" />
      <ellipse cx="24.5" cy="34" rx="5" ry="6.5" fill={DARK} />
      <ellipse cx="39.5" cy="34" rx="5" ry="6.5" fill={DARK} />
      <circle cx="25" cy="33" r="1.8" fill="#ffffff" />
      <circle cx="39" cy="33" r="1.8" fill="#ffffff" />
      <ellipse cx="32" cy="42" rx="3" ry="2" fill={DARK} />
    </>
  ),
  penguin: (
    <>
      <circle cx="32" cy="32" r="32" fill="#dff1fb" />
      <circle cx="32" cy="35" r="21" fill="#2e3a59" />
      <ellipse cx="32" cy="39" rx="14" ry="13" fill="#ffffff" />
      <circle cx="26" cy="35" r="2.5" fill="#2e3a59" />
      <circle cx="38" cy="35" r="2.5" fill="#2e3a59" />
      <path d="M28 40 L36 40 L32 45.5 Z" fill="#f5a623" />
    </>
  ),
  fox: (
    <>
      <circle cx="32" cy="32" r="32" fill="#ffe6d5" />
      <path d="M12 30 L15 8 L30 20 Z" fill="#f08a24" />
      <path d="M52 30 L49 8 L34 20 Z" fill="#f08a24" />
      <circle cx="32" cy="36" r="19" fill="#f08a24" />
      <path d="M14 38 Q32 31 50 38 Q44 55 32 55 Q20 55 14 38 Z" fill="#ffffff" />
      <Eye x={25} y={34} />
      <Eye x={39} y={34} />
      <circle cx="32" cy="43" r="2.5" fill={DARK} />
    </>
  ),
  owl: (
    <>
      <circle cx="32" cy="32" r="32" fill="#efe6d8" />
      <path d="M14 22 L17 8 L27 18 Z" fill="#a0703c" />
      <path d="M50 22 L47 8 L37 18 Z" fill="#a0703c" />
      <circle cx="32" cy="36" r="20" fill="#a0703c" />
      <circle cx="24" cy="32" r="8" fill="#ffffff" />
      <circle cx="40" cy="32" r="8" fill="#ffffff" />
      <Eye x={24} y={32} r={4} />
      <Eye x={40} y={32} r={4} />
      <path d="M29 41 L35 41 L32 46 Z" fill="#f5a623" />
    </>
  ),
  frog: (
    <>
      <circle cx="32" cy="32" r="32" fill="#e4f6d9" />
      <circle cx="21" cy="23" r="8" fill="#7ac943" />
      <circle cx="43" cy="23" r="8" fill="#7ac943" />
      <ellipse cx="32" cy="39" rx="21" ry="16" fill="#7ac943" />
      <circle cx="21" cy="23" r="4.5" fill="#ffffff" />
      <circle cx="43" cy="23" r="4.5" fill="#ffffff" />
      <Eye x={21} y={23} r={2.2} />
      <Eye x={43} y={23} r={2.2} />
      <path d="M22 41 Q32 49 42 41" fill="none" stroke="#2f6b00" strokeWidth="2.5" strokeLinecap="round" />
      <circle cx="17" cy="40" r="3" fill="#ffb3a0" />
      <circle cx="47" cy="40" r="3" fill="#ffb3a0" />
    </>
  ),
  koala: (
    <>
      <circle cx="32" cy="32" r="32" fill="#e6ecf0" />
      <circle cx="15" cy="26" r="10" fill="#9aa5ad" />
      <circle cx="49" cy="26" r="10" fill="#9aa5ad" />
      <circle cx="15" cy="26" r="5.5" fill="#dfe4e8" />
      <circle cx="49" cy="26" r="5.5" fill="#dfe4e8" />
      <circle cx="32" cy="36" r="18" fill="#9aa5ad" />
      <ellipse cx="32" cy="40" rx="5" ry="6.5" fill={DARK} />
      <Eye x={24} y={33} r={2.3} />
      <Eye x={40} y={33} r={2.3} />
    </>
  ),
  chick: (
    <>
      <circle cx="32" cy="32" r="32" fill="#fff4c2" />
      <path d="M29 19 Q31 9 33 18 Q36 10 35 19" fill="none" stroke="#e8a800" strokeWidth="2.5" strokeLinecap="round" />
      <circle cx="32" cy="38" r="19" fill="#ffd23f" />
      <Eye x={26} y={35} />
      <Eye x={38} y={35} />
      <path d="M28.5 40 L35.5 40 L32 44.5 Z" fill="#f08a24" />
      <circle cx="21" cy="42" r="3" fill="#ffb3a0" />
      <circle cx="43" cy="42" r="3" fill="#ffb3a0" />
    </>
  ),
  hamster: (
    <>
      <circle cx="32" cy="32" r="32" fill="#fbeee0" />
      <circle cx="18" cy="21" r="6" fill="#e0a96d" />
      <circle cx="46" cy="21" r="6" fill="#e0a96d" />
      <circle cx="18" cy="21" r="3" fill="#f7c9b0" />
      <circle cx="46" cy="21" r="3" fill="#f7c9b0" />
      <ellipse cx="32" cy="38" rx="21" ry="18" fill="#e0a96d" />
      <ellipse cx="32" cy="44" rx="14" ry="10" fill="#fff3e3" />
      <Eye x={25} y={35} r={2.4} />
      <Eye x={39} y={35} r={2.4} />
      <circle cx="32" cy="40" r="1.8" fill="#e0707a" />
    </>
  ),
};

const ACCESSORIES: Record<string, (eyes: Eyes) => ReactNode> = {
  ribbon: () => (
    <>
      <path d="M44 16 L36 10 L37 22 Z" fill="#ff6b9a" />
      <path d="M44 16 L52 10 L51 22 Z" fill="#ff6b9a" />
      <circle cx="44" cy="16" r="3.2" fill="#e0407a" />
    </>
  ),
  glasses: ([left, right, y]) => {
    // フクロウは目が大きいので、レンズも大きくする。
    const radius = right - left > 15 ? 9 : 6;
    return (
      <g fill="rgba(255,255,255,0.25)" stroke="#2b2b2b" strokeWidth="2">
        <circle cx={left} cy={y} r={radius} />
        <circle cx={right} cy={y} r={radius} />
        <path d={`M${left + radius} ${y} L${right - radius} ${y}`} fill="none" />
      </g>
    );
  },
  headphones: () => (
    <>
      <path d="M9 38 A23 23 0 0 1 55 38" fill="none" stroke="#58cc02" strokeWidth="5" strokeLinecap="round" />
      <rect x="3" y="31" width="10" height="17" rx="5" fill="#58cc02" />
      <rect x="51" y="31" width="10" height="17" rx="5" fill="#58cc02" />
    </>
  ),
  beret: () => (
    <>
      <ellipse cx="30" cy="16" rx="17" ry="6.5" fill="#e5484d" />
      <circle cx="30" cy="9" r="2.2" fill="#e5484d" />
    </>
  ),
  scarf: () => (
    <>
      <path d="M13 50 Q32 58 51 50 L51 56 Q32 64 13 56 Z" fill="#1cb0f6" />
      <rect x="38" y="53" width="7" height="11" rx="2" fill="#1cb0f6" />
    </>
  ),
  crown: () => (
    <>
      <path
        d="M19 21 L21 7 L27 14 L32 5 L37 14 L43 7 L45 21 Z"
        fill="#ffc800"
        stroke="#d9a400"
        strokeWidth="1.5"
        strokeLinejoin="round"
      />
      <circle cx="32" cy="15" r="2" fill="#e5484d" />
    </>
  ),
};
