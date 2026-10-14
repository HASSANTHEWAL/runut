import { describe, expect, it } from "vitest";
import { svgDataUrl, svgSize } from "./image";

describe("svgSize", () => {
  it("reads width and height", () => {
    expect(svgSize('<svg xmlns="http://www.w3.org/2000/svg" width="1650" height="480" viewBox="0 0 1650 480"></svg>'))
      .toEqual({ width: 1650, height: 480 });
  });

  it("falls back to the viewBox", () => {
    expect(svgSize('<svg xmlns="http://www.w3.org/2000/svg" viewBox="44 44 812.5 300"></svg>'))
      .toEqual({ width: 812.5, height: 300 });
  });

  it("never returns zero or NaN", () => {
    expect(svgSize('<svg xmlns="http://www.w3.org/2000/svg"></svg>')).toEqual({ width: 800, height: 600 });
  });
});

describe("svgDataUrl", () => {
  it("is a data: URL, which the app's security policy allows for images", () => {
    const url = svgDataUrl('<svg xmlns="http://www.w3.org/2000/svg"><text>Klaim & “biaya”</text></svg>');
    expect(url.startsWith("data:image/svg+xml;charset=utf-8,")).toBe(true);
    expect(decodeURIComponent(url.split(",")[1])).toContain("Klaim & “biaya”");
  });
});
