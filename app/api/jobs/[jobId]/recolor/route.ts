import { NextResponse } from "next/server";
import fs from "fs";
import path from "path";
import sharp from "sharp";
import { getJob } from "@/lib/jobs";
import { buildJobArchives } from "@/lib/jobFiles";
import { colorizeLocal } from "@/lib/colorize";
import { readRenderStore, sourceFilePath } from "@/lib/renderStore";

export const runtime = "nodejs";
export const maxDuration = 600;

const OUT_DIR = path.join(process.cwd(), "outputs");

// POST /api/jobs/<jobId>/recolor  (multipart: file, hint = PNG RGBA seukuran halaman)
// Warnai ulang halaman asli dengan coretan warna sebagai hint (manga-colorization-v2).
export async function POST(
  req: Request,
  { params }: { params: Promise<{ jobId: string }> },
) {
  const { jobId } = await params;
  if (!/^[a-z0-9]+$/i.test(jobId)) {
    return NextResponse.json({ error: "jobId tidak valid" }, { status: 400 });
  }
  const job = getJob(jobId);
  if (!job || (job.expiresAt && job.expiresAt <= Date.now())) {
    return NextResponse.json({ error: "Hasil tidak ditemukan / sudah kedaluwarsa" }, { status: 404 });
  }
  const form = await req.formData();
  const file = String(form.get("file") || "");
  const hint = form.get("hint");
  if (!(hint instanceof File) || !hint.size || hint.size > 20 * 1024 * 1024) {
    return NextResponse.json({ error: "Coretan warna tidak valid" }, { status: 400 });
  }
  const jobDir = path.join(OUT_DIR, jobId);
  const page = readRenderStore(jobDir)?.pages[file];
  if (!page) return NextResponse.json({ error: "Halaman tidak ditemukan" }, { status: 404 });
  const source = sourceFilePath(jobDir, page.sourceFile);
  if (!fs.existsSync(source)) {
    return NextResponse.json({ error: "Sumber halaman sudah tidak tersedia" }, { status: 404 });
  }

  try {
    const hintPng = await sharp(Buffer.from(await hint.arrayBuffer())).ensureAlpha().png().toBuffer();
    const colored = await colorizeLocal(fs.readFileSync(source), hintPng);
    fs.writeFileSync(path.join(jobDir, page.file), await sharp(colored).png().toBuffer());
  } catch (e) {
    return NextResponse.json({ error: String((e as Error).message || e) }, { status: 500 });
  }

  let archivesUpdated = true;
  try {
    const files = job.result?.pages?.length ? job.result.pages.map((p) => p.file) : [page.file];
    await buildJobArchives(jobDir, files);
  } catch (e) {
    archivesUpdated = false;
    console.error(`[recolor] gagal memperbarui ZIP/PDF job ${jobId}:`, e);
  }
  return NextResponse.json(
    { ok: true, version: Date.now(), archivesUpdated },
    { headers: { "Cache-Control": "no-store" } },
  );
}
