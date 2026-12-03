"use client";

import { useRef, useState } from "react";
import { Loader2, Palette, Undo2, X } from "lucide-react";
import { Button } from "@/components/ui/button";

const SWATCHES = ["#e53935", "#fb8c00", "#fdd835", "#43a047", "#1e88e5", "#8e24aa", "#6d4c41", "#f8bbd0", "#ffe0b2", "#212121"];

// Coretan warna di atas halaman -> dikirim sebagai hint ke /recolor.
export default function ColorHintEditor({
  jobId,
  file,
  imageUrl,
  onClose,
  onSaved,
}: {
  jobId: string;
  file: string;
  imageUrl: string;
  onClose: () => void;
  onSaved: (version: number, archivesUpdated: boolean) => void;
}) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const drawing = useRef(false);
  const history = useRef<ImageData[]>([]);
  const [color, setColor] = useState(SWATCHES[0]);
  const [size, setSize] = useState(20);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const ctx = () => canvas.current?.getContext("2d");
  const point = (e: React.PointerEvent) => {
    const el = canvas.current!;
    const r = el.getBoundingClientRect();
    return { x: ((e.clientX - r.left) / r.width) * el.width, y: ((e.clientY - r.top) / r.height) * el.height };
  };
  // Ukuran kuas dalam piksel layar -> piksel halaman asli.
  const brush = () => (size * canvas.current!.width) / canvas.current!.getBoundingClientRect().width;

  const onDown = (e: React.PointerEvent) => {
    const c = ctx();
    if (!c || !canvas.current) return;
    history.current.push(c.getImageData(0, 0, canvas.current.width, canvas.current.height));
    drawing.current = true;
    canvas.current.setPointerCapture(e.pointerId);
    const { x, y } = point(e);
    c.fillStyle = c.strokeStyle = color;
    c.lineCap = c.lineJoin = "round";
    c.lineWidth = brush();
    c.beginPath();
    c.arc(x, y, c.lineWidth / 2, 0, Math.PI * 2);
    c.fill();
    c.beginPath();
    c.moveTo(x, y);
  };
  const onMove = (e: React.PointerEvent) => {
    if (!drawing.current) return;
    const c = ctx()!;
    const { x, y } = point(e);
    c.lineTo(x, y);
    c.stroke();
  };
  const undo = () => {
    const prev = history.current.pop();
    if (prev) ctx()?.putImageData(prev, 0, 0);
  };

  async function submit() {
    const el = canvas.current;
    if (!el || !history.current.length) {
      setError("Coret dulu minimal satu area.");
      return;
    }
    setBusy(true);
    setError("");
    try {
      const blob = await new Promise<Blob | null>((resolve) => el.toBlob(resolve, "image/png"));
      if (!blob) throw new Error("Gagal membaca coretan");
      const form = new FormData();
      form.append("file", file);
      form.append("hint", blob, "hint.png");
      const res = await fetch(`/api/jobs/${encodeURIComponent(jobId)}/recolor`, { method: "POST", body: form });
      const body = await res.json();
      if (!res.ok) throw new Error(body.error || String(res.status));
      onSaved(Number(body.version) || Date.now(), body.archivesUpdated !== false);
      onClose();
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
      setBusy(false);
    }
  }

  return (
    <div role="dialog" aria-modal="true" aria-label="Koreksi warna" className="bg-background fixed inset-0 z-50 flex flex-col">
      <div className="flex flex-wrap items-center gap-3 border-b p-3">
        <div className="flex items-center gap-1.5">
          {SWATCHES.map((c) => (
            <button
              key={c}
              type="button"
              aria-label={`Warna ${c}`}
              aria-pressed={color === c}
              onClick={() => setColor(c)}
              className="size-6 border"
              style={{ background: c, outline: color === c ? "2px solid currentColor" : undefined, outlineOffset: 1 }}
            />
          ))}
          <input type="color" aria-label="Warna lain" value={color} onChange={(e) => setColor(e.target.value)} className="size-7" />
        </div>
        <label className="flex items-center gap-2 text-xs">
          Kuas
          <input type="range" min={4} max={80} value={size} onChange={(e) => setSize(Number(e.target.value))} />
        </label>
        <Button type="button" variant="outline" size="sm" onClick={undo} disabled={busy}>
          <Undo2 /> Urungkan
        </Button>
        <p className="text-muted-foreground flex-1 text-xs">
          Coret warna yang diinginkan di tiap area, lalu Warnai ulang.
        </p>
        {error && <p role="alert" className="text-xs text-red-600">{error}</p>}
        <Button type="button" onClick={() => void submit()} disabled={busy}>
          {busy ? <Loader2 className="animate-spin" /> : <Palette />} Warnai ulang
        </Button>
        <Button type="button" variant="ghost" size="icon" aria-label="Tutup" onClick={onClose} disabled={busy}>
          <X />
        </Button>
      </div>
      <div className="flex-1 overflow-auto p-4">
        <div className="relative mx-auto w-fit max-w-full">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img
            src={imageUrl}
            alt="Halaman"
            className="block max-w-full"
            onLoad={(e) => {
              if (!canvas.current) return;
              canvas.current.width = e.currentTarget.naturalWidth;
              canvas.current.height = e.currentTarget.naturalHeight;
            }}
          />
          <canvas
            ref={canvas}
            className="absolute inset-0 size-full cursor-crosshair touch-none opacity-70"
            onPointerDown={onDown}
            onPointerMove={onMove}
            onPointerUp={() => (drawing.current = false)}
          />
        </div>
      </div>
    </div>
  );
}
