// Cek jalur mode "colorize" tanpa GPU. Jalankan stub dulu:
//   python -I scripts/colorize-stub.py   (balik warna halaman, port 7861)
//   COLORIZE_URL=http://127.0.0.1:7861 COLORIZE_TOKEN=t npx tsx scripts/test-colorize.ts
import assert from "assert";
import fs from "fs";
import os from "os";
import path from "path";
import sharp from "sharp";
import { processCollectedImages } from "../lib/processJob";

async function main() {
  const page = await sharp({
    create: { width: 60, height: 200, channels: 3, background: { r: 255, g: 255, b: 255 } },
  })
    .png()
    .toBuffer();
  const jobDir = fs.mkdtempSync(path.join(os.tmpdir(), "colorize-"));

  const { pages } = await processCollectedImages([{ name: "a.png", buffer: page }], {
    jobId: "t2", jobDir, provider: "auto", bubbleParam: "1", ocrEngine: "tesseract",
    mode: "colorize", reference: page, colorEngine: "colab",
  });
  assert.equal(pages.length, 1);
  const out = await sharp(path.join(jobDir, pages[0].file)).raw().toBuffer({ resolveWithObject: true });
  assert.equal(out.info.width, 60);
  assert.equal(out.data[0], 0, "halaman harus berasal dari server coloring (stub membalik putih jadi hitam)");
  assert.equal(pages[0].via, "color-ninja");

  // Tanpa referensi -> v2 lokal sungguhan (butuh `python colorizer/setup_v2.py`).
  const auto = await processCollectedImages([{ name: "b.png", buffer: page }], {
    jobId: "t3", jobDir, provider: "auto", bubbleParam: "1", ocrEngine: "tesseract", mode: "colorize",
  });
  assert.equal(auto.pages[0].via, "color-v2");
  const meta = await sharp(path.join(jobDir, auto.pages[0].file)).metadata();
  assert.deepEqual([meta.width, meta.height], [60, 200]);

  // Lokal + referensi -> cGAN sungguhan (butuh `python colorizer/setup_cgan.py`); Colab tanpa referensi ditolak.
  const cgan = await processCollectedImages([{ name: "c.png", buffer: page }], {
    jobId: "t4", jobDir, provider: "auto", bubbleParam: "1", ocrEngine: "tesseract",
    mode: "colorize", reference: page, colorEngine: "local",
  });
  assert.equal(cgan.pages[0].via, "color-cgan");
  await assert.rejects(
    processCollectedImages([{ name: "d.png", buffer: page }], {
      jobId: "t5", jobDir, provider: "auto", bubbleParam: "1", ocrEngine: "tesseract",
      mode: "colorize", colorEngine: "colab",
    }),
    /referensi/,
  );
  fs.rmSync(jobDir, { recursive: true, force: true });
  console.log("ok");
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});
