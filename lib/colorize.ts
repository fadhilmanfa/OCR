import { execFile } from "child_process";
import fs from "fs";
import os from "os";
import path from "path";
import { promisify } from "util";

// Klien server pewarnaan MangaNinja (colorizer/server.py) yang jalan di
// mesin GPU terpisah. Alamat & token dari env COLORIZE_URL / COLORIZE_TOKEN.

export function colorizeConfig() {
  return {
    url: (process.env.COLORIZE_URL || "").trim().replace(/\/+$/, ""),
    token: (process.env.COLORIZE_TOKEN || "").trim(),
  };
}

export async function colorizePage(page: Buffer, reference: Buffer): Promise<Buffer> {
  const { url, token } = colorizeConfig();
  if (!url) throw new Error("Server coloring belum diatur. Isi COLORIZE_URL di .env.");
  const form = new FormData();
  form.append("page", new Blob([new Uint8Array(page)], { type: "image/png" }), "page.png");
  form.append("reference", new Blob([new Uint8Array(reference)], { type: "image/png" }), "reference.png");
  const res = await fetch(`${url}/colorize`, {
    method: "POST",
    body: form,
    headers: token ? { "X-Token": token } : undefined,
    signal: AbortSignal.timeout(1_200_000),
  });
  if (!res.ok) {
    const detail = (await res.text().catch(() => "")).slice(0, 200);
    throw new Error(`Server coloring gagal (${res.status}) ${detail}`.trim());
  }
  return Buffer.from(await res.arrayBuffer());
}

// ---- Mode Lokal: skrip python di colorizer/ (v2 tanpa referensi, cGAN dengan referensi).

const execFileAsync = promisify(execFile);

function pythonCandidates(): string[] {
  const explicit = (process.env.COLORIZE_PYTHON || process.env.BUBBLE_PYTHON || "").trim();
  if (explicit) return [explicit];
  return process.platform === "win32" ? ["python", "py", "python3"] : ["python3", "python"];
}

// files = gambar tambahan untuk skrip (flag -> isi), mis. { "--hint": buffer }.
async function runColorizer(script: string, page: Buffer, files: Record<string, Buffer>, label: string): Promise<Buffer> {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "colorize-"));
  try {
    const outPath = path.join(dir, "out.png");
    fs.writeFileSync(path.join(dir, "in.png"), page);
    const args = [path.join(process.cwd(), "colorizer", script), "--page", path.join(dir, "in.png"), "--out", outPath];
    for (const [flag, buf] of Object.entries(files)) {
      const file = path.join(dir, flag.replace(/^-+/, "") + ".png");
      fs.writeFileSync(file, buf);
      args.push(flag, file);
    }
    let lastError = "python tidak ditemukan";
    for (const bin of pythonCandidates()) {
      try {
        await execFileAsync(bin, args, { timeout: 600_000, maxBuffer: 16 * 1024 * 1024 });
        return fs.readFileSync(outPath);
      } catch (e) {
        const err = e as NodeJS.ErrnoException & { stderr?: string };
        if (err.code === "ENOENT") continue; // interpreter tidak ada, coba berikutnya
        lastError = String(err.stderr || err.message).trim().split("\n").slice(-3).join(" ");
        break;
      }
    }
    throw new Error(`${label} gagal: ${lastError}`);
  } finally {
    fs.rmSync(dir, { recursive: true, force: true });
  }
}

// hint = PNG RGBA seukuran halaman (coretan warna); tanpa hint = otomatis penuh.
export const colorizeLocal = (page: Buffer, hint?: Buffer) =>
  runColorizer("v2_colorize.py", page, hint ? { "--hint": hint } : {}, "Coloring lokal");

// Lokal + referensi: Example-Based cGAN (colorizer/cgan_colorize.py).
export const colorizeCgan = (page: Buffer, reference: Buffer) =>
  runColorizer("cgan_colorize.py", page, { "--reference": reference }, "Coloring dengan referensi");
