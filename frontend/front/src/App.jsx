import { useMemo, useRef, useState } from "react";
import uploadIcon from "../component/camera.png";
import urlIcon from "../component/link.png";
import textIcon from "../component/text.png";

const API_BASE_URL =
  window.FACT_CHECK_API_BASE_URL ||
  import.meta.env.VITE_API_BASE_URL ||
  (import.meta.env.PROD ? "https://facts-checker.onrender.com" : "http://127.0.0.1:8000");

const DEFAULT_RESULT = {
  source: "Waiting for verification input.",
  status: "Uncertain",
  confidence: 0,
  summary: "Submit text, an image, or a URL to see the backend verdict here.",
};

const modules = [
  {
    id: "01",
    title: "Claim Extraction",
    tag: "NLP pipeline",
    detail: "SpaCy and transformer-based claim parsing",
    body: "Identifies verifiable statements from noisy social text or OCR output and formats them as claims for retrieval.",
  },
  {
    id: "02",
    title: "RAG Verification",
    tag: "Retriever layer",
    detail: "Local vector index and semantic ranking",
    body: "Matches claims to indexed fact-check evidence and returns the strongest grounding context for verdict generation.",
  },
  {
    id: "03",
    title: "Stance Output",
    tag: "Verdict layer",
    detail: "Supported / Refuted / Uncertain",
    body: "Normalizes model output into a reliable response contract with confidence percentage and short summary.",
  },
];

function clampConfidence(value) {
  const parsed = Number(value);
  if (!Number.isFinite(parsed)) return 0;
  return Math.max(0, Math.min(100, parsed));
}

function statusClassName(status) {
  const normalized = String(status || "Uncertain").toLowerCase();
  if (normalized === "supported") return "supported";
  if (normalized === "refuted") return "refuted";
  return "uncertain";
}

async function parseApiResponse(response, fallbackMessage) {
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || fallbackMessage);
  }
  return response.json();
}

export default function App() {
  const [photos, setPhotos] = useState([]);
  const [claimText, setClaimText] = useState("");
  const [urlText, setUrlText] = useState("");
  const [result, setResult] = useState(DEFAULT_RESULT);
  const [dragOver, setDragOver] = useState(false);
  const fileInputRef = useRef(null);

  const photoCountLabel = useMemo(() => `(${photos.length})`, [photos.length]);

  const setLoading = (source) => {
    setResult({
      source,
      status: "Verifying...",
      confidence: 0,
      summary: "Please wait while we process your input.",
    });
  };

  const setError = (source, message) => {
    setResult({
      source,
      status: "Verification failed",
      confidence: 0,
      summary: message || "The request failed unexpectedly.",
      error: true,
    });
  };

  const setSuccess = (source, payload) => {
    setResult({
      source,
      status: payload?.status || "Uncertain",
      confidence: clampConfidence(payload?.confidence),
      summary: payload?.summary || "No summary returned.",
      error: false,
    });
  };

  const verifyText = async () => {
    const text = claimText.trim();
    if (!text) {
      setError("Text verification", "Please paste a claim or post text.");
      return;
    }

    try {
      setLoading("Text verification");
      const inputText = text;
      const response = await fetch(`${API_BASE_URL}/verify-text`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text: inputText }),
      });
      const data = await parseApiResponse(response, "Text verification request failed.");
      console.log(data);
      setSuccess("Text verification", data);
    } catch (error) {
      setError("Text verification", error.message);
    }
  };

  const verifyUrl = async () => {
    const url = urlText.trim();
    if (!url) {
      setError("URL verification", "Please paste a URL first.");
      return;
    }

    try {
      setLoading("URL verification");
      const response = await fetch(`${API_BASE_URL}/verify-url`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url }),
      });
      const payload = await parseApiResponse(response, "URL verification request failed.");
      setSuccess("URL verification", payload);
      setUrlText("");
    } catch (error) {
      setError("URL verification", error.message);
    }
  };

  const verifyImage = async (file) => {
    if (!file) return;

    const formData = new FormData();
    formData.append("file", file);

    try {
      setLoading(`Image verification: ${file.name}`);
      const response = await fetch(`${API_BASE_URL}/verify-image`, {
        method: "POST",
        body: formData,
      });
      const payload = await parseApiResponse(response, "Image verification request failed.");
      setSuccess(`Image verification: ${file.name}`, payload);
    } catch (error) {
      setError(`Image verification: ${file.name}`, error.message);
    }
  };

  const addPhotosFromFiles = (fileList) => {
    const imageFiles = Array.from(fileList || []).filter((file) => file.type.startsWith("image/"));
    if (!imageFiles.length) return;

    const newEntries = imageFiles.map((file) => ({
      id: `${Date.now()}-${Math.random()}-${file.name}`,
      name: file.name,
      url: URL.createObjectURL(file),
      isBlob: true,
    }));

    setPhotos((prev) => [...prev, ...newEntries]);
    verifyImage(imageFiles[0]);
  };

  const removePhoto = (photoId) => {
    setPhotos((prev) => {
      const target = prev.find((item) => item.id === photoId);
      if (target?.isBlob && target.url.startsWith("blob:")) {
        URL.revokeObjectURL(target.url);
      }
      return prev.filter((item) => item.id !== photoId);
    });
  };

  const clearAll = () => {
    photos.forEach((item) => {
      if (item?.isBlob && item.url.startsWith("blob:")) {
        URL.revokeObjectURL(item.url);
      }
    });
    setPhotos([]);
    setClaimText("");
    setUrlText("");
    setResult(DEFAULT_RESULT);
  };

  const onDrop = (event) => {
    event.preventDefault();
    setDragOver(false);
    addPhotosFromFiles(event.dataTransfer.files);
  };

  return (
    <div className="page">
      <header className="topbar">
        <div className="brand">Fact Checker</div>
      </header>

      <main>
        <section id="source" className="section">
          <div className="section-head">
            <h1>Verification Desk</h1>
            <p>Upload or paste a claim and verify against the backend.</p>
            <span>{photoCountLabel}</span>
          </div>

          <div className="source-grid">
            <article className="panel">
              <div className="panel-title">
                <img src={textIcon} alt="Text input" />
                <h2>Text Claim</h2>
              </div>
              <textarea
                value={claimText}
                onChange={(event) => setClaimText(event.target.value)}
                rows={4}
                placeholder="Paste a claim or social post text"
              />
              <button type="button" onClick={verifyText}>Verify Text</button>
            </article>

            <article className={`panel drop ${dragOver ? "drag-over" : ""}`}>
              <div className="panel-title">
                <img src={uploadIcon} alt="Upload" />
                <h2>Image Upload</h2>
              </div>
              <div
                className="dropzone"
                onDragOver={(event) => {
                  event.preventDefault();
                  setDragOver(true);
                }}
                onDragLeave={() => setDragOver(false)}
                onDrop={onDrop}
              >
                <p>Drag and drop an image screenshot</p>
                <small>JPG, PNG, WEBP, GIF</small>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept="image/jpeg,image/png,image/webp,image/gif"
                  multiple
                  onChange={(event) => {
                    addPhotosFromFiles(event.target.files);
                    event.target.value = "";
                  }}
                />
                <button type="button" onClick={() => fileInputRef.current?.click()}>
                  Select Image
                </button>
              </div>
            </article>

            <article className="panel">
              <div className="panel-title">
                <img src={urlIcon} alt="URL input" />
                <h2>Article or Post URL</h2>
              </div>
              <input
                type="url"
                value={urlText}
                onChange={(event) => setUrlText(event.target.value)}
                placeholder="https://example.com/article"
                onKeyDown={(event) => {
                  if (event.key === "Enter") {
                    event.preventDefault();
                    verifyUrl();
                  }
                }}
              />
              <button type="button" onClick={verifyUrl}>Verify URL</button>
            </article>
          </div>

          <div className="actions">
            <button type="button" className="secondary" onClick={clearAll}>
              Clear all sources
            </button>
          </div>

          <section className={`result ${result.error ? "error" : ""}`} aria-live="polite">
            <p className="meta">{result.source}</p>
            <p className={`status ${statusClassName(result.status)}`}>{result.status}</p>
            <p className="confidence">Confidence: {clampConfidence(result.confidence)}%</p>
            <p className="summary">{result.summary}</p>
          </section>

          <section className="photo-grid">
            {!photos.length ? (
              <div className="empty">No uploads yet. Add a screenshot to preview it here.</div>
            ) : (
              photos.map((photo) => (
                <article key={photo.id} className="photo-card">
                  <img src={photo.url} alt={photo.name} />
                  <button type="button" onClick={() => removePhoto(photo.id)} aria-label="Remove image">
                    x
                  </button>
                </article>
              ))
            )}
          </section>
        </section>

        <section id="modules" className="section">
          <div className="section-head compact">
            <h1>Pipeline Overview</h1>
            <p>Current backend architecture reflected in the frontend.</p>
          </div>
          <div className="module-grid">
            {modules.map((item) => (
              <article key={item.id} className="module-card">
                <p className="module-id">#{item.id}</p>
                <h3>{item.title}</h3>
                <p className="module-tag">{item.tag}</p>
                <p>{item.body}</p>
                <small>{item.detail}</small>
              </article>
            ))}
          </div>
        </section>
      </main>
    </div>
  );
}
