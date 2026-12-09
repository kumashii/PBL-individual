import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { Avatar } from "@/components/Avatar";
import { AVATAR_ANIMALS } from "@/lib/avatar";

afterEach(cleanup);

describe("プロフィールのアイコン（issue #80）", () => {
  it("動物を選んでいなければ、名前の頭文字を出す", () => {
    const { container } = render(<Avatar animal={null} name="taro" size={36} />);

    expect(container.querySelector(".avatar-initial")?.textContent).toBe("T");
    expect(container.querySelector(".avatar-accessory")).toBeNull();
  });

  it("名前も無ければ、人の形を出す", () => {
    const { container } = render(<Avatar animal={null} size={36} />);

    expect(container.querySelector(".avatar-initial")).toBeNull();
    expect(container.querySelectorAll("svg")).toHaveLength(1);
  });

  it("用意したどの動物にも絵がある", () => {
    for (const animal of AVATAR_ANIMALS) {
      const { container } = render(<Avatar animal={animal.key} size={36} />);
      expect(container.querySelector("svg")?.childElementCount, animal.key).toBeGreaterThan(3);
      cleanup();
    }
  });

  it("小物は動物の上に別の層で重ねる", () => {
    const { container } = render(<Avatar animal="cat" accessory="glasses" size={80} />);

    const layers = container.querySelectorAll("svg");
    expect(layers).toHaveLength(2);
    expect(layers[1].classList.contains("avatar-accessory")).toBe(true);
  });

  it("知らない小物の名前は重ねない", () => {
    const { container } = render(<Avatar animal="cat" accessory="cape" size={80} />);

    expect(container.querySelector(".avatar-accessory")).toBeNull();
  });
});
