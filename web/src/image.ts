// Diagram images for the Ekspor screen: SVG from bpmn-js saveSVG, PNG drawn from that SVG.
import NavigatedViewer from "bpmn-js/lib/NavigatedViewer";

/** Draw the BPMN XML with bpmn-js (off-screen) and return it as SVG text. */
export async function renderSvg(xml: string): Promise<string> {
  // bpmn-js measures labels, so its container must be in the page (just not visible).
  const host = document.createElement("div");
  host.style.cssText = "position:fixed;left:-10000px;top:0;width:1600px;height:900px;";
  document.body.appendChild(host);
  const viewer = new NavigatedViewer({ container: host });
  try {
    await viewer.importXML(xml);
    const { svg } = await viewer.saveSVG();
    return svg;
  } finally {
    viewer.destroy();
    host.remove();
  }
}

export function svgSize(svg: string): { width: number; height: number } {
  const root = new DOMParser().parseFromString(svg, "image/svg+xml").documentElement;
  let width = parseFloat(root.getAttribute("width") ?? "");
  let height = parseFloat(root.getAttribute("height") ?? "");
  if (!(width > 0 && height > 0)) {
    const box = (root.getAttribute("viewBox") ?? "").split(/[\s,]+/).map(Number);
    [width, height] = box.length === 4 ? [box[2], box[3]] : [NaN, NaN];
  }
  return width > 0 && height > 0 ? { width, height } : { width: 800, height: 600 };
}

/** A data: URL (allowed by the app's CSP for images; blob: is not). */
export function svgDataUrl(svg: string): string {
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`;
}

/** Paint the SVG on a white canvas at `scale`x and return a PNG. */
export async function svgToPng(svg: string, scale = 2): Promise<Blob> {
  const { width, height } = svgSize(svg);
  const image = new Image();
  image.decoding = "async";
  await new Promise<void>((resolve, reject) => {
    image.onload = () => resolve();
    image.onerror = () => reject(new Error("The diagram image could not be drawn."));
    image.src = svgDataUrl(svg);
  });
  const canvas = document.createElement("canvas");
  canvas.width = Math.ceil(width * scale);
  canvas.height = Math.ceil(height * scale);
  const ctx = canvas.getContext("2d")!;
  ctx.fillStyle = "#ffffff"; // BPMN SVGs are transparent; a white page reads better everywhere
  ctx.fillRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(image, 0, 0, canvas.width, canvas.height);
  return new Promise((resolve, reject) =>
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error("PNG export failed."))), "image/png"));
}
