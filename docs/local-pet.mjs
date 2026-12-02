const MiB = 1024 * 1024;
const sheetLimit = 20 * MiB;

function safePath(path) {
  return typeof path === "string" && path.length > 0 && !/[\\:\0]/.test(path)
    && !path.startsWith("/") && !path.split("/").includes("..");
}

async function openZip(file) {
  const { unzipSync } = await import("./vendor/fflate-0.8.3.mjs");
  const bytes = new Uint8Array(await file.arrayBuffer());
  const names = new Set();
  let manifestPath;
  const manifests = unzipSync(bytes, { filter(entry) {
    if (names.size >= 512 || names.has(entry.name) || !safePath(entry.name)) {
      throw new Error("Choose a ZIP with unique, relative member paths and at most 512 entries.");
    }
    names.add(entry.name);
    if (entry.name.split("/").pop() !== "pet.json") return false;
    if (manifestPath || Math.max(entry.originalSize, entry.size) > 65536) {
      throw new Error("The ZIP needs one pet.json smaller than 64 KiB.");
    }
    manifestPath = entry.name;
    return true;
  } });
  if (!manifestPath) throw new Error("The ZIP is missing pet.json.");
  let meta;
  try { meta = JSON.parse(new TextDecoder().decode(manifests[manifestPath])); }
  catch { throw new Error("pet.json is unreadable. Check its JSON syntax."); }
  if (meta?.spriteVersionNumber !== 2 || !safePath(meta.spritesheetPath)) {
    throw new Error("Choose a v2 ZIP with a relative spritesheetPath in pet.json.");
  }
  const sheetPath = manifestPath.slice(0, manifestPath.lastIndexOf("/") + 1)
    + meta.spritesheetPath.split("/").filter(p => p && p !== ".").join("/");
  if (!names.has(sheetPath)) throw new Error("The sprite sheet named in pet.json is missing.");
  const files = unzipSync(bytes, { filter(entry) {
    if (entry.name !== sheetPath) return false;
    if (Math.max(entry.originalSize, entry.size) > sheetLimit) throw new Error("The sheet exceeds 20 MiB.");
    return true;
  } });
  return { blob: new Blob([files[sheetPath]]), name: typeof meta.displayName === "string" && meta.displayName.trim() || file.name };
}

// Read the image dimensions before asking the browser to allocate a decoded bitmap.
async function dimensions(blob) {
  const bytes = new Uint8Array(await blob.slice(0, 32).arrayBuffer());
  if (bytes.length < 30) return [];
  const view = new DataView(bytes.buffer);
  const tag = start => String.fromCharCode(...bytes.slice(start, start + 4));
  if (view.getUint32(0) === 0x89504e47 && view.getUint32(4) === 0x0d0a1a0a && tag(12) === "IHDR") {
    return [view.getUint32(16), view.getUint32(20)];
  }
  if (tag(0) !== "RIFF" || tag(8) !== "WEBP") return [];
  const chunk = tag(12);
  if (chunk === "VP8X") {
    if (bytes[20] & 2) throw new Error("Choose a single-frame atlas, not an animated WebP.");
    const uint24 = n => bytes[n] + bytes[n + 1] * 256 + bytes[n + 2] * 65536;
    return [1 + uint24(24), 1 + uint24(27)];
  }
  if (chunk === "VP8L" && bytes[20] === 0x2f) {
    const bits = view.getUint32(21, true);
    return [(bits & 16383) + 1, ((bits >>> 14) & 16383) + 1];
  }
  if (chunk === "VP8 ") return [view.getUint16(26, true) & 16383, view.getUint16(28, true) & 16383];
  return [];
}

export async function readLocal(file, cell, rows) {
  if (file.size > 24 * MiB) throw new Error("Choose a pet ZIP or sheet under 24 MiB.");
  const source = /\.zip$/i.test(file.name) ? await openZip(file) : { blob: file, name: file.name };
  if (source.blob.size > sheetLimit) throw new Error("The sheet exceeds 20 MiB.");
  const [w, h] = cell, cols = Math.max(...Object.values(rows));
  const expected = [w * cols, h * Object.keys(rows).length];
  const actual = await dimensions(source.blob);
  if (actual[0] !== expected[0] || actual[1] !== expected[1]) {
    throw new Error("Choose a " + expected.join(" × ") + " v2 PNG or WebP sprite sheet.");
  }
  const url = URL.createObjectURL(source.blob);
  const image = new Image();
  try {
    image.src = url;
    await image.decode();
  } finally { URL.revokeObjectURL(url); }
  if (image.naturalWidth !== expected[0] || image.naturalHeight !== expected[1]) {
    throw new Error("The decoded sprite sheet has unexpected dimensions.");
  }
  const strip = document.createElement("canvas");
  strip.width = expected[0]; strip.height = h;
  const ctx = strip.getContext("2d", { willReadFrequently: true });
  let neutralColumn = 0;
  for (const [row, [state, count]] of Object.entries(rows).entries()) {
    ctx.clearRect(0, 0, strip.width, h);
    ctx.drawImage(image, 0, row * h, strip.width, h, 0, 0, strip.width, h);
    const pixels = ctx.getImageData(0, 0, strip.width, h).data;
    for (let col = 0; col < cols; col++) {
      let visible = false, transparent = false;
      for (let y = 0; y < h && !(visible && transparent); y++) {
        let i = 4 * (y * strip.width + col * w) + 3;
        for (const end = i + 4 * w; i < end; i += 4) {
          visible ||= pixels[i] > 0;
          transparent ||= pixels[i] < 255;
          if (visible && transparent) break;
        }
      }
      const optionalIdle = row === 0 && col === 6;
      if (optionalIdle && visible) neutralColumn = col;
      if ((col < count && !visible) || (visible && !transparent)
          || (col >= count && !optionalIdle && visible)) {
        throw new Error(state + "/" + String(col).padStart(2, "0") + ": check the frame and its transparency.");
      }
    }
  }
  return { name: source.name, image, neutralColumn };
}
