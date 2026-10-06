import { useEffect, useRef, useState } from "react";
import { ImagePlus, LoaderCircle, X } from "lucide-react";

export default function PhotoReader({ text, onTextChange, onBusyChange, disabled }) {
  const input = useRef(null);
  const worker = useRef(null);
  const generation = useRef(0);
  const [photo, setPhoto] = useState(null);
  const [busy, setBusy] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState("");
  const [language, setLanguage] = useState("ms");
  const [engine, setEngine] = useState("");

  useEffect(() => () => {
    generation.current += 1;
    worker.current?.terminate().catch(() => {});
  }, []);
  useEffect(() => () => { if (photo) URL.revokeObjectURL(photo.url); }, [photo]);

  function remove() {
    generation.current += 1;
    worker.current?.terminate().catch(() => {});
    worker.current = null;
    setPhoto(null);
    setBusy(false);
    onBusyChange(false);
    onTextChange("");
    setError("");
  }

  async function read(file) {
    if (!file || disabled || busy) return;
    setError("");
    if (!["image/jpeg", "image/png", "image/webp"].includes(file.type)) {
      setError("Gunakan gambar JPG, PNG atau WebP. Tukarkan HEIC kepada JPG dahulu.");
      return;
    }
    if (file.size > 10 * 1024 * 1024) {
      setError("Saiz gambar maksimum ialah 10 MB.");
      return;
    }
    const id = ++generation.current;
    setPhoto({ url: URL.createObjectURL(file), name: file.name });
    onTextChange("");
    setBusy(true);
    onBusyChange(true);
    setProgress(0);
    let activeWorker;
    try {
      // Resize photos before sending to keep the server request below its size limit.
      const bitmap = await createImageBitmap(file);
      const scale = Math.min(1, 2200 / Math.max(bitmap.width, bitmap.height));
      const canvas = document.createElement("canvas");
      canvas.width = Math.round(bitmap.width * scale);
      canvas.height = Math.round(bitmap.height * scale);
      canvas.getContext("2d").drawImage(bitmap, 0, 0, canvas.width, canvas.height);
      bitmap.close();
      const image = canvas.toDataURL("image/jpeg", 0.85);
      if (image.length > 4_000_000) throw new Error("Image too large");
      let remote;
      try {
        const response = await fetch("/api/ocr", {
          method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ image, language }), signal: AbortSignal.timeout(58000),
        });
        if (response.ok) remote = await response.json();
      } catch { /* Browser OCR remains available when the university service is offline. */ }
      if (generation.current !== id) return;
      if (remote && typeof remote.text === "string") {
        onTextChange(remote.text.trim());
        setEngine("PaddleOCR · H200");
        if (!remote.text.trim()) setError("Tiada teks dapat dibaca. Cuba gambar yang lebih jelas.");
        return;
      }
      const { createWorker } = await import("tesseract.js");
      setEngine("OCR pelayar");
      activeWorker = await createWorker(language === "ch" ? "chi_sim+chi_tra+eng" : "msa+eng", 1, {
        logger: (event) => {
          if (generation.current === id && event.status === "recognizing text") {
            setProgress(Math.round(event.progress * 100));
          }
        },
      });
      if (generation.current !== id) return;
      worker.current = activeWorker;
      const result = await activeWorker.recognize(canvas);
      if (generation.current !== id) return;
      const extracted = result.data.text.trim();
      onTextChange(extracted);
      if (!extracted) setError("Tiada teks dapat dibaca. Cuba gambar yang lebih jelas atau taip teks di bawah.");
    } catch {
      if (generation.current === id) setError("Gambar tidak dapat dibaca. Semak sambungan internet dan cuba lagi.");
    } finally {
      await activeWorker?.terminate().catch(() => {});
      if (generation.current === id) {
        worker.current = null;
        setBusy(false);
        onBusyChange(false);
      }
    }
  }

  return (
    <div className="photo-reader">
      <input ref={input} type="file" accept="image/jpeg,image/png,image/webp" hidden
        onChange={(event) => { read(event.target.files?.[0]); event.target.value = ""; }} />
      <button type="button" className="photo-upload" disabled={disabled || busy}
        onClick={() => input.current?.click()} title="Baca teks daripada gambar">
        <ImagePlus size={16} /> Muat naik gambar
      </button>
      <select className="photo-upload" aria-label="Bahasa gambar" value={language} disabled={disabled || busy}
        onChange={(event) => setLanguage(event.target.value)}>
        <option value="ms">Melayu / English</option>
        <option value="ch">中文 / English</option>
      </select>
      {photo && <div className="photo-attachment">
        <div className="photo-heading">
          <img src={photo.url} alt="Pratonton gambar yang dipilih" />
          <span>{photo.name}</span>
          <button type="button" className="icon-button" onClick={remove} disabled={disabled} aria-label="Buang gambar"><X size={16} /></button>
        </div>
        {busy ? <p role="status"><LoaderCircle size={14} className="spin" /> Membaca gambar… {progress}%</p> : <>
          <label>Teks daripada gambar — semak dan betulkan jika perlu
            <textarea className="photo-text" value={text} disabled={disabled}
              onChange={(event) => onTextChange(event.target.value)} rows={3} />
          </label>
          <small>{text.length} aksara · {engine}</small>
        </>}
      </div>}
      {error && <p className="photo-error" role="alert">{error}</p>}
    </div>
  );
}
