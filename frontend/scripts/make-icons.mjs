// アプリのアイコン（issue #62）の PNG と ICO を、元の絵 `src/app/icon.svg` から作り直す。
// 絵を変えたときだけ手で実行する: `node scripts/make-icons.mjs`（frontend の中で）。
// 画像の変換には、Next.js が画像の最適化に使っていて node_modules に入っている sharp を使う。
// 道具を新しく足さずに済み、費用もかからないため。
import { readFile, writeFile } from "node:fs/promises";

import sharp from "sharp";

const appDir = new URL("../src/app/", import.meta.url);
const svg = await readFile(new URL("icon.svg", appDir));

// ホーム画面のアイコン（iPhone・iPad）。180px が決まった大きさ。
// 透明な所が黒く出る端末があるので白い地を敷く。端末が角を丸めて切るので、ヘッドホンが欠けないよう周りを空ける。
const APPLE_SIZE = 180;
const APPLE_INNER = 148;
const bear = await sharp(svg, { density: 72 * (APPLE_INNER / 64) })
  .resize(APPLE_INNER, APPLE_INNER)
  .png()
  .toBuffer();
const offset = (APPLE_SIZE - APPLE_INNER) / 2;
await sharp({
  create: { width: APPLE_SIZE, height: APPLE_SIZE, channels: 4, background: "#ffffff" },
})
  .composite([{ input: bear, left: offset, top: offset }])
  .png()
  .toFile(new URL("apple-icon.png", appDir).pathname);

// SVG のアイコンを読めない古いブラウザ向けの favicon.ico。16・32・48px の PNG を 1 つの ICO にまとめる。
const sizes = [16, 32, 48];
const pngs = await Promise.all(
  sizes.map((size) => sharp(svg, { density: 72 * (size / 64) * 4 }).resize(size, size).png().toBuffer()),
);
await writeFile(new URL("favicon.ico", appDir), toIco(sizes, pngs));

console.log("apple-icon.png と favicon.ico を作り直しました。");

// ICO は「見出し 6 バイト + 画像ごとの目次 16 バイト + 画像の中身」の並び。中身は PNG のまま入れてよい。
function toIco(sizeList, images) {
  const header = Buffer.alloc(6);
  header.writeUInt16LE(0, 0); // 予約
  header.writeUInt16LE(1, 2); // 1 = アイコン
  header.writeUInt16LE(images.length, 4);
  const entries = [];
  let dataOffset = 6 + 16 * images.length;
  images.forEach((image, i) => {
    const entry = Buffer.alloc(16);
    const size = sizeList[i];
    entry.writeUInt8(size >= 256 ? 0 : size, 0); // 幅
    entry.writeUInt8(size >= 256 ? 0 : size, 1); // 高さ
    entry.writeUInt8(0, 2); // 色数（使わない）
    entry.writeUInt8(0, 3); // 予約
    entry.writeUInt16LE(1, 4); // 色の面の数
    entry.writeUInt16LE(32, 6); // 1 画素のビット数
    entry.writeUInt32LE(image.length, 8);
    entry.writeUInt32LE(dataOffset, 12);
    dataOffset += image.length;
    entries.push(entry);
  });
  return Buffer.concat([header, ...entries, ...images]);
}
