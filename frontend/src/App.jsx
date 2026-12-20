
import React, { useEffect, useRef, useState } from "react";
import {
  Activity, CheckCircle2, FileImage, Moon, Sun,
  Upload, X, RefreshCw, ShieldCheck, Microscope,
  Download, Brain, BookOpen, ExternalLink, ChartColumn,
  ArrowUpRight, FileText, Sparkles, HeartPulse,
  Clipboard, FileSearch
} from "lucide-react";
import "./index.css";

const API_URL = "http://127.0.0.1:8000";

const tabs = [
  { id: "original", label: "Original scan", field: "original_image_url" },
  { id: "attention", label: "Grad-CAM", field: "gradcam_overlay_url" },
  { id: "heatmap", label: "Heatmap", field: "heatmap_url" },
  { id: "region", label: "Highlighted region", field: "highlighted_region_url" }
];

const categoryDescriptions = {
  Normal: "The model assigned the highest score to the Normal category.",
  Cyst: "The model assigned the highest score to the Cyst category.",
  Stone: "The model assigned the highest score to the Stone category.",
  Tumor: "The model assigned the highest score to the Tumor category."
};

function formatScore(value) {
  const number = Number(value);
  return Number.isFinite(number) ? number.toFixed(2) : "0.00";
}

function App() {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState("");
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [reportLoading, setReportLoading] = useState(false);
  const [activeTab, setActiveTab] = useState("original");
  const [strength, setStrength] = useState(65);
  const [dark, setDark] = useState(true);
  const inputRef = useRef(null);

  const [ocrFile, setOcrFile] = useState(null);
  const [ocrLoading, setOcrLoading] = useState(false);
  const [ocrError, setOcrError] = useState("");
  const [ocrResult, setOcrResult] = useState(null);
  const [copyStatus, setCopyStatus] = useState("");
  const ocrInputRef = useRef(null);
  const [authToken, setAuthToken] = useState(
    () => localStorage.getItem("kidneycare_access_token") || ""
  );
  const [authUser, setAuthUser] = useState(null);
  const [authMode, setAuthMode] = useState("login");
  const [authName, setAuthName] = useState("");
  const [authEmail, setAuthEmail] = useState("");
  const [authPassword, setAuthPassword] = useState("");
  const [authLoading, setAuthLoading] = useState(false);
  const [authError, setAuthError] = useState("");


  async function handleAuthSubmit(event) {
    event.preventDefault();

    if (authLoading) return;

    setAuthLoading(true);
    setAuthError("");

    const endpoint = authMode === "login"
      ? "/api/auth/login"
      : "/api/auth/register";

    const payload = authMode === "login"
      ? { email: authEmail.trim(), password: authPassword }
      : {
          full_name: authName.trim(),
          email: authEmail.trim(),
          password: authPassword
        };

    try {
      const response = await fetch(API_URL + endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });

      const data = await response.json();

      if (!response.ok) {
        const detail = data.detail;
        throw new Error(
          Array.isArray(detail)
            ? detail.map(item => item.msg).join(", ")
            : detail || "Authentication failed."
        );
      }

      if (authMode === "register") {
        setAuthMode("login");
        setAuthPassword("");
        setAuthError("Account created successfully. Please log in.");
      } else {
        localStorage.setItem("kidneycare_access_token", data.access_token);
        setAuthToken(data.access_token);
        setAuthUser(data.user);
        setAuthPassword("");
        setAuthError("");
      }
    } catch (err) {
      setAuthError(err.message || "Unable to connect to the backend.");
    } finally {
      setAuthLoading(false);
    }
  }

  function logout() {
    localStorage.removeItem("kidneycare_access_token");
    setAuthToken("");
    setAuthUser(null);
    setAuthPassword("");
    setAuthError("");
    setResult(null);
    setFile(null);
    setPreview("");
    setOcrFile(null);
    setOcrResult(null);
  }

  function handleUnauthorizedResponse(response) {
    if (response.status !== 401) return false;

    localStorage.removeItem("kidneycare_access_token");
    setAuthToken("");
    setAuthUser(null);
    setAuthPassword("");
    setAuthError("Your session is no longer valid. Please sign in again.");
    return true;
  }

  useEffect(() => {
    if (!authToken) {
      setAuthUser(null);
      return;
    }

    let active = true;

    async function verifySession() {
      try {
        const response = await fetch(API_URL + "/api/auth/me", {
          headers: {
            Authorization: "Bearer " + authToken
          }
        });

        if (response.status === 401) {
          if (active) {
            handleUnauthorizedResponse(response);
          }
          return;
        }

        if (!response.ok) {
          throw new Error(`Session verification failed with status ${response.status}.`);
        }

        const user = await response.json();

        if (active) {
          setAuthUser(user);
        }
      } catch {
        if (active) {
          setAuthError("Unable to verify your session. Check the backend.");
        }
      }
    }

    verifySession();

    return () => {
      active = false;
    };
  }, [authToken]);
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);

  useEffect(() => {
    return () => {
      if (preview) URL.revokeObjectURL(preview);
    };
  }, [preview]);

  function selectFile(selected) {
    if (!selected) return;

    const extension = selected.name.split(".").pop().toLowerCase();

    if (!["jpg", "jpeg", "png"].includes(extension)) {
      setError("Unsupported format. Please choose a JPG, JPEG or PNG image.");
      return;
    }

    if (preview) URL.revokeObjectURL(preview);

    setError("");
    setResult(null);
    setFile(selected);
    setPreview(URL.createObjectURL(selected));
  }

  function removeFile() {
    if (preview) URL.revokeObjectURL(preview);
    setFile(null);
    setPreview("");
    setError("");

    if (inputRef.current) {
      inputRef.current.value = "";
    }
  }

  function selectOcrFile(selected) {
    if (!selected) return;

    if (!selected.name.toLowerCase().endsWith(".pdf")) {
      setOcrError("Please select a PDF medical report.");
      return;
    }

    setOcrFile(selected);
    setOcrResult(null);
    setOcrError("");
    setCopyStatus("");
  }

  function removeOcrFile() {
    setOcrFile(null);
    setOcrResult(null);
    setOcrError("");
    setCopyStatus("");

    if (ocrInputRef.current) {
      ocrInputRef.current.value = "";
    }
  }

  async function extractReport() {
    if (!ocrFile || ocrLoading) return;

    setOcrLoading(true);
    setOcrError("");
    setOcrResult(null);
    setCopyStatus("");

    const formData = new FormData();
    formData.append("file", ocrFile);

    try {
      const response = await fetch(`${API_URL}/api/ocr/extract`, {
        method: "POST",
        headers: { Authorization: "Bearer " + authToken },
        body: formData
      });

      if (handleUnauthorizedResponse(response)) {
        throw new Error("Your session is no longer valid. Please sign in again.");
      }

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : JSON.stringify(data.detail || "Report extraction failed.")
        );
      }

      if (data.status !== "success") {
        throw new Error("The report could not be extracted successfully.");
      }

      setOcrResult(data);
    } catch (err) {
      setOcrError(
        err.message || "Unable to extract the PDF. Check your backend."
      );
    } finally {
      setOcrLoading(false);
    }
  }

  async function copyExtractedText() {
    if (!ocrResult?.extracted_text) return;

    try {
      await navigator.clipboard.writeText(ocrResult.extracted_text);
      setCopyStatus("Extracted text copied successfully.");
    } catch {
      setCopyStatus("Unable to copy. Please select and copy the text manually.");
    }
  }

  async function analyze() {
    if (!file || loading) return;

    setLoading(true);
    setError("");
    setResult(null);
    setStatus("Preparing your CT image...");

    const formData = new FormData();
    formData.append("file", file);

    try {
      setStatus("Running kidney CT classification...");

      const response = await fetch(`${API_URL}/api/predict`, {
        method: "POST",
        headers: { Authorization: "Bearer " + authToken },
        body: formData
      });

      if (handleUnauthorizedResponse(response)) {
        throw new Error("Your session is no longer valid. Please sign in again.");
      }

      const data = await response.json();

      if (!response.ok) {
        if (typeof data.detail === "object" && data.detail?.reason) {
          const validation = data.detail.validation;
          const stage = validation?.stage;
          throw new Error(
            stage
              ? `${data.detail.reason} (validation stage: ${stage})`
              : data.detail.reason
          );
        }

        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Analysis failed."
        );
      }

      setStatus("Preparing visual explanations...");
      setResult(data);
      setActiveTab("original");
      setStatus("Analysis completed successfully.");
    } catch (err) {
      setError(err.message || "Unable to analyze the image. Check your backend.");
      setStatus("Analysis could not be completed.");
    } finally {
      setLoading(false);
    }
  }

  async function downloadReport() {
    if (!result || reportLoading) return;

    setReportLoading(true);
    setError("");

    try {
      const response = await fetch(`${API_URL}/api/report`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: "Bearer " + authToken
        },
        body: JSON.stringify(result)
      });

      if (handleUnauthorizedResponse(response)) {
        throw new Error("Your session is no longer valid. Please sign in again.");
      }

      if (!response.ok) {
        let message = "PDF generation failed.";

        try {
          const data = await response.json();
          message = data.detail || message;
        } catch {
          // Keep the default error message.
        }

        throw new Error(message);
      }

      const blob = await response.blob();
      const downloadUrl = window.URL.createObjectURL(blob);
      const link = document.createElement("a");

      link.href = downloadUrl;
      link.download = "KidneyCare_AI_Report.pdf";
      document.body.appendChild(link);
      link.click();
      link.remove();

      window.setTimeout(() => {
        window.URL.revokeObjectURL(downloadUrl);
      }, 1000);
    } catch (err) {
      setError(err.message || "Unable to download the PDF report.");
    } finally {
      setReportLoading(false);
    }
  }

  function reset() {
    setResult(null);
    setError("");
    setStatus("");
    setActiveTab("original");
    removeFile();
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  const scores = result?.class_probabilities || {};
  const rag = result?.rag_information || {};
  const passages = rag.medical_information || [];
  const sources = rag.sources || [];
  const currentTab = tabs.find(tab => tab.id === activeTab) || tabs[0];
  const imagePath = result?.[currentTab.field];

  const imageUrl = imagePath
    ? imagePath.startsWith("http")
      ? imagePath
      : `${API_URL}${imagePath}`
    : "";

  const sortedScores = Object.entries(scores).sort(
    (a, b) => Number(b[1]) - Number(a[1])
  );

  const prediction = result?.prediction || "Not available";
  const confidence = Number(result?.confidence || 0);

  if (!authToken || !authUser) {
    return (
      <div className="app-shell">
        <style>{`
          .auth-screen {
            min-height: calc(100vh - 78px);
            display: grid;
            place-items: center;
            padding: 42px 28px 64px;
            background:
              radial-gradient(circle at 12% 20%, var(--accent-soft), transparent 22rem),
              linear-gradient(135deg, var(--page) 0%, var(--surface) 100%);
          }
          .auth-landing {
            width: 100%;
            max-width: 1120px;
            min-height: 610px;
            display: grid;
            grid-template-columns: 1.12fr 0.88fr;
            align-items: center;
            gap: clamp(30px, 6vw, 82px);
          }
          .auth-story {
            max-width: 600px;
          }
          .auth-story-badge {
            display: inline-flex;
            align-items: center;
            gap: 9px;
            color: var(--accent);
            font-size: 11px;
            font-weight: 800;
            letter-spacing: 1.4px;
            text-transform: uppercase;
          }
          .auth-story-badge span {
            width: 26px;
            height: 1px;
            background: var(--accent);
          }
          .auth-story h1 {
            max-width: 580px;
            margin: 24px 0 18px;
            font-family: "Manrope", sans-serif;
            font-size: clamp(44px, 6vw, 72px);
            line-height: 0.98;
            letter-spacing: -4px;
          }
          .auth-story h1 span {
            color: var(--accent);
          }
          .auth-story-copy {
            max-width: 520px;
            color: var(--muted);
            font-size: 16px;
            line-height: 1.75;
          }
          .auth-feature-row {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin-top: 30px;
          }
          .auth-feature {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            min-height: 42px;
            padding: 9px 12px;
            border: 1px solid var(--border);
            border-radius: 12px;
            background: color-mix(in srgb, var(--surface) 88%, transparent);
            color: var(--ink);
            font-size: 12px;
            font-weight: 700;
          }
          .auth-feature svg {
            color: var(--accent);
          }
          .auth-panel {
            width: 100%;
            max-width: 430px;
            justify-self: end;
            padding: 34px;
            border: 1px solid var(--border);
            border-radius: 20px;
            background: var(--surface);
            box-shadow: 0 24px 70px rgba(20, 35, 60, 0.10);
          }
          .auth-panel-heading {
            display: flex;
            align-items: center;
            gap: 13px;
            margin-bottom: 24px;
          }
          .auth-panel-heading .brand-icon {
            width: 46px;
            height: 46px;
          }
          .auth-panel-heading strong {
            display: block;
            font-family: "Manrope", sans-serif;
            font-size: 15px;
          }
          .auth-panel-heading span {
            display: block;
            margin-top: 3px;
            color: var(--muted);
            font-size: 11px;
          }
          .auth-panel h1 {
            font-family: "Manrope", sans-serif;
            font-size: 28px;
            letter-spacing: -1px;
            margin: 0 0 7px;
          }
          .auth-panel > p {
            color: var(--muted);
            line-height: 1.6;
            margin: 0 0 24px;
            font-size: 13px;
          }
          .auth-field {
            display: flex;
            flex-direction: column;
            gap: 8px;
            margin-bottom: 18px;
          }
          .auth-field label {
            font-size: 13px;
            font-weight: 600;
          }
          .auth-field input {
            width: 100%;
            box-sizing: border-box;
            padding: 13px 14px;
            border: 1px solid var(--border);
            border-radius: 10px;
            background: var(--page);
            color: var(--ink);
            outline: none;
          }
          .auth-field input:focus {
            border-color: var(--accent);
            box-shadow: 0 0 0 3px var(--accent-soft);
          }
          .auth-submit {
            width: 100%;
            margin-top: 8px;
          }
          .auth-switch {
            text-align: center;
            margin-top: 22px;
            color: var(--muted);
            font-size: 14px;
          }
          .auth-switch button {
            border: 0;
            background: none;
            color: var(--accent);
            font-weight: 700;
            cursor: pointer;
            margin-left: 5px;
          }
          .auth-message {
            padding: 12px;
            margin-bottom: 18px;
            border-radius: 9px;
            background: var(--background);
            color: var(--text);
            font-size: 13px;
            overflow-wrap: anywhere;
          }
          .auth-user {
            font-size: 13px;
            color: var(--muted);
            margin-right: 12px;
          }
          .auth-logout {
            border: 1px solid var(--border);
            border-radius: 9px;
            padding: 9px 12px;
            background: var(--surface);
            color: var(--text);
            cursor: pointer;
          }
          @media (max-width: 900px) {
            .auth-screen {
              align-items: start;
              padding: 24px 18px 48px;
            }
            .auth-landing {
              min-height: auto;
              grid-template-columns: 1fr;
              gap: 28px;
            }
            .auth-story {
              padding-top: 18px;
            }
            .auth-story h1 {
              max-width: 620px;
              font-size: clamp(42px, 10vw, 64px);
              letter-spacing: -3px;
            }
            .auth-panel {
              max-width: none;
              justify-self: stretch;
            }
          }
          @media (max-width: 560px) {
            .auth-screen {
              padding: 16px 12px 36px;
            }
            .auth-story h1 {
              font-size: 41px;
              letter-spacing: -2.2px;
            }
            .auth-story-copy {
              font-size: 14px;
            }
            .auth-feature-row {
              display: grid;
              grid-template-columns: 1fr 1fr;
            }
            .auth-feature:last-child {
              grid-column: 1 / -1;
            }
            .auth-panel {
              padding: 24px 20px;
            }
          }
        `}</style>

        <header className="topbar">
          <div className="topbar-inner">
            <div className="brand">
              <div className="brand-icon"><Activity size={23} /></div>
              <div>
                <div className="brand-name">KidneyCare AI</div>
                <div className="brand-subtitle">Intelligent CT analysis workspace</div>
              </div>
            </div>
            <span className="research-pill">Research use only</span>
          </div>
        </header>

        <main className="auth-screen">
          <section className="auth-landing">
            <div className="auth-story">
              <div className="auth-story-badge">
                <span />
                AI-assisted kidney imaging
              </div>
              <h1>Clarity for every <span>kidney scan.</span></h1>
              <p className="auth-story-copy">
                A focused workspace for CT interpretation, visual attention
                mapping and structured medical report extraction.
              </p>
              <div className="auth-feature-row">
                <div className="auth-feature">
                  <Microscope size={16} />
                  CT classification
                </div>
                <div className="auth-feature">
                  <ChartColumn size={16} />
                  Explainable results
                </div>
                <div className="auth-feature">
                  <ShieldCheck size={16} />
                  Private workspace
                </div>
              </div>
            </div>

            <section className="auth-panel">
              <div className="auth-panel-heading">
                <div className="brand-icon"><Activity size={22} /></div>
                <div>
                  <strong>KidneyCare AI</strong>
                  <span>Clinical imaging workspace</span>
                </div>
              </div>

              <h1>
                {authToken && !authUser
                  ? "Verifying session"
                  : authMode === "login"
                    ? "Welcome back"
                    : "Create your account"}
              </h1>

              <p>
                {authToken && !authUser
                  ? "Checking your account with the backend..."
                  : authMode === "login"
                    ? "Sign in to continue to your analysis workspace."
                    : "Register to start using the KidneyCare AI workspace."}
              </p>

              {authToken && !authUser ? (
                <div className="auth-message">Please wait while your account is verified.</div>
              ) : (
                <form onSubmit={handleAuthSubmit}>
                  {authMode === "register" && (
                    <div className="auth-field">
                      <label htmlFor="auth-name">Full name</label>
                      <input
                        id="auth-name"
                        type="text"
                        value={authName}
                        onChange={event => setAuthName(event.target.value)}
                        placeholder="Enter your full name"
                        autoComplete="name"
                        required
                      />
                    </div>
                  )}

                  <div className="auth-field">
                    <label htmlFor="auth-email">Email address</label>
                    <input
                      id="auth-email"
                      type="email"
                      value={authEmail}
                      onChange={event => setAuthEmail(event.target.value)}
                      placeholder="Enter your email"
                      autoComplete="email"
                      required
                    />
                  </div>

                  <div className="auth-field">
                    <label htmlFor="auth-password">Password</label>
                    <input
                      id="auth-password"
                      type="password"
                      value={authPassword}
                      onChange={event => setAuthPassword(event.target.value)}
                      placeholder="Enter your password"
                      autoComplete={authMode === "login" ? "current-password" : "new-password"}
                      minLength={8}
                      required
                    />
                  </div>

                  {authError && (
                    <div className="auth-message" role="alert">{authError}</div>
                  )}

                  <button
                    className="primary-button auth-submit"
                    type="submit"
                    disabled={authLoading}
                  >
                    {authLoading
                      ? "Please wait..."
                      : authMode === "login"
                        ? "Sign in"
                        : "Create account"}
                  </button>
                </form>
              )}

              {!authToken && (
                <div className="auth-switch">
                  {authMode === "login"
                    ? "Don't have an account?"
                    : "Already have an account?"}
                  <button
                    type="button"
                    onClick={() => {
                      setAuthMode(authMode === "login" ? "register" : "login");
                      setAuthError("");
                    }}
                  >
                    {authMode === "login" ? "Register" : "Login"}
                  </button>
                </div>
              )}
            </section>
          </section>
        </main>
      </div>
    );
  }
  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <div className="brand-icon">
              <Activity size={23} />
            </div>
            <div>
              <div className="brand-name">KidneyCare AI</div>
              <div className="brand-subtitle">Intelligent CT analysis workspace</div>
            </div>
          </div>

          <div className="header-actions">
            <span className="auth-user">
              {authUser.full_name || authUser.email}
            </span>
            <button className="auth-logout" onClick={logout}>
              Logout
            </button>
            <span className="research-pill">Research use only</span>
            <span className="system-status">
              <span className="status-dot" />
              System online
            </span>
            <button
              className="icon-button"
              onClick={() => setDark(!dark)}
              aria-label="Toggle theme"
            >
              {dark ? <Sun size={18} /> : <Moon size={18} />}
            </button>
          </div>
        </div>
      </header>

      <main className="main-container">
        {!result ? (
          <>
            <section className="hero-section">
              <div className="eyebrow">
                <span className="eyebrow-line" />
                AI-POWERED KIDNEY IMAGING
              </div>

              <h1>
                Understand your scan.
                <span> Explore the AI analysis.</span>
              </h1>

              <p className="hero-description">
                Upload a kidney CT image to explore its predicted category,
                visual attention maps, classification scores and related
                educational medical information.
              </p>

              <div className="workflow">
                {["Upload scan", "AI analysis", "Explore results", "Get report"].map(
                  (step, index) => (
                    <React.Fragment key={step}>
                      <div className="workflow-step">
                        <span className="workflow-number">{index + 1}</span>
                        <span>{step}</span>
                      </div>
                      {index !== 3 && <span className="workflow-line" />}
                    </React.Fragment>
                  )
                )}
              </div>
            </section>

            <section className="upload-layout">
              <div className="surface upload-card">
                <div className="section-heading">
                  <div>
                    <span className="section-kicker">START ANALYSIS</span>
                    <h2>Upload CT image</h2>
                    <p>Select a kidney CT image from your device.</p>
                  </div>
                  <div className="heading-icon">
                    <FileImage size={23} />
                  </div>
                </div>

                {!file ? (
                  <div
                    className={`drop-zone ${dragging ? "dragging" : ""}`}
                    role="button"
                    tabIndex={0}
                    onClick={() => inputRef.current?.click()}
                    onKeyDown={event => {
                      if (event.key === "Enter" || event.key === " ") {
                        inputRef.current?.click();
                      }
                    }}
                    onDragOver={event => {
                      event.preventDefault();
                      setDragging(true);
                    }}
                    onDragLeave={() => setDragging(false)}
                    onDrop={event => {
                      event.preventDefault();
                      setDragging(false);
                      selectFile(event.dataTransfer.files[0]);
                    }}
                  >
                    <div className="upload-icon">
                      <Upload size={27} />
                    </div>
                    <h3>Drop your CT image here</h3>
                    <p>or browse files from your computer</p>
                    <span className="browse-label">Browse files</span>
                    <span className="file-format">JPG · JPEG · PNG</span>
                  </div>
                ) : (
                  <div className="selected-file">
                    <img src={preview} alt="Selected CT scan preview" />
                    <div className="selected-file-info">
                      <strong>{file.name}</strong>
                      <span>{(file.size / 1024 / 1024).toFixed(2)} MB</span>
                      <span className="file-ready">
                        <CheckCircle2 size={14} /> Ready for analysis
                      </span>
                    </div>
                    <button
                      className="icon-button"
                      onClick={removeFile}
                      aria-label="Remove selected image"
                    >
                      <X size={17} />
                    </button>
                  </div>
                )}

                <input
                  ref={inputRef}
                  type="file"
                  accept=".jpg,.jpeg,.png,image/jpeg,image/png"
                  className="hidden-input"
                  onChange={event => selectFile(event.target.files[0])}
                />

                {error && <div className="error-message">{error}</div>}

                <button
                  className="primary-button analyze-button"
                  disabled={!file || loading}
                  onClick={analyze}
                >
                  {loading ? (
                    <RefreshCw className="spin" size={18} />
                  ) : (
                    <Microscope size={18} />
                  )}
                  {loading ? "Analyzing..." : "Analyze CT image"}
                  {!loading && <ArrowUpRight size={17} />}
                </button>

                <div className="status-message" aria-live="polite">
                  {status}
                </div>
              </div>

              <div className="surface overview-card">
                <span className="section-kicker">ANALYSIS OVERVIEW</span>
                <h2>What happens next?</h2>
                <p className="overview-intro">
                  Your uploaded image is processed through an AI-based
                  classification and explanation workflow.
                </p>

                <div className="feature-list">
                  <div className="feature-item">
                    <div className="feature-icon"><Brain size={19} /></div>
                    <div>
                      <strong>Four-class classification</strong>
                      <p>Normal, Cyst, Stone and Tumor categories.</p>
                    </div>
                  </div>

                  <div className="feature-item">
                    <div className="feature-icon"><ChartColumn size={19} /></div>
                    <div>
                      <strong>Visual analytics</strong>
                      <p>Category scores and Grad-CAM visualizations.</p>
                    </div>
                  </div>

                  <div className="feature-item">
                    <div className="feature-icon"><BookOpen size={19} /></div>
                    <div>
                      <strong>RAG knowledge retrieval</strong>
                      <p>Educational information from referenced medical sources.</p>
                    </div>
                  </div>

                  <div className="feature-item">
                    <div className="feature-icon"><FileText size={19} /></div>
                    <div>
                      <strong>Detailed PDF report</strong>
                      <p>A downloadable summary of the analysis.</p>
                    </div>
                  </div>
                </div>

                <div className="notice-card">
                  <ShieldCheck size={19} />
                  <div>
                    <strong>Research and educational use</strong>
                    <p>
                      This system does not provide a medical diagnosis or
                      replace professional medical assessment.
                    </p>
                  </div>
                </div>
              </div>
            </section>

            <section className="section-block ocr-section">
              <div className="section-title-row">
                <div>
                  <span className="section-kicker">MEDICAL DOCUMENT PROCESSING</span>
                  <h2>Medical Report OCR</h2>
                  <p>
                    Upload a medical PDF report to extract its text page by page.
                  </p>
                </div>
                <div className="heading-icon">
                  <FileSearch size={22} />
                </div>
              </div>

              <div className="surface ocr-card">
                <div className="ocr-studio-banner"><div className="ocr-studio-content"><span className="ocr-studio-kicker">KIDNEYCARE AI | DOCUMENT INTELLIGENCE</span><h2>Medical Report<br /><span>Intelligence Studio</span></h2><p>Transform medical PDF reports into clear, readable digital text using intelligent document extraction.</p><div className="ocr-studio-features"><span><FileText size={15} /> PDF extraction</span><span><Sparkles size={15} /> OCR technology</span><span><ShieldCheck size={15} /> Page-wise results</span></div></div><div className="ocr-studio-visual"><div className="ocr-studio-orbit"></div><div className="ocr-studio-document"><FileText size={48} /><div className="ocr-document-line"></div><div className="ocr-document-line short"></div><div className="ocr-document-line"></div><div className="ocr-document-scan"><Sparkles size={18} /></div></div><span className="ocr-studio-tag">AI POWERED</span></div></div>{!ocrFile ? (
  <div
    className="ocr-upload-studio"
    role="button"
    tabIndex={0}
    onClick={() => ocrInputRef.current?.click()}
    onKeyDown={event => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        ocrInputRef.current?.click();
      }
    }}
    onDragOver={event => event.preventDefault()}
    onDrop={event => {
      event.preventDefault();
      selectOcrFile(event.dataTransfer.files[0]);
    }}
  >
    <div className="ocr-upload-art">
      <div className="ocr-upload-glow"></div>
      <div className="ocr-upload-icon"><Upload size={31} /></div>
      <span className="ocr-upload-floating"><FileText size={18} /></span>
    </div>
    <span className="ocr-upload-label">UPLOAD YOUR DOCUMENT</span>
    <h3>Drop your medical report here</h3>
    <p>Drag and drop your PDF file or <strong>browse files</strong> from your computer.</p>
    <div className="ocr-upload-format">
      <span>PDF DOCUMENT</span>
      <span>SECURE PROCESSING</span>
      <span>PAGE-WISE EXTRACTION</span>
    </div>
    <div className="ocr-upload-bottom">
      <FileText size={17} />
      <span>Supported format: PDF</span>
      <span className="ocr-upload-browse">Browse files <Upload size={15} /></span>
    </div>
  </div>
) : (
  <div className="ocr-file-studio">
    <div className="ocr-file-icon"><FileText size={30} /></div>
    <div className="ocr-file-details">
      <span className="ocr-upload-label">DOCUMENT READY FOR EXTRACTION</span>
      <strong>{ocrFile.name}</strong>
      <span>{(ocrFile.size / 1024 / 1024).toFixed(2)} MB · PDF document</span>
    </div>
    <span className="ocr-file-ready"><CheckCircle2 size={16} /> Ready</span>
    <button className="icon-button" onClick={event => { event.stopPropagation(); removeOcrFile(); }} aria-label="Remove PDF">
      <X size={18} />
    </button>
  </div>
)}
<input
                  ref={ocrInputRef}
                  type="file"
                  accept=".pdf,application/pdf"
                  className="hidden-input"
                  onChange={event => selectOcrFile(event.target.files[0])}
                />

                {ocrError && (
                  <div className="error-message">{ocrError}</div>
                )}

                <button
                  className="primary-button ocr-button"
                  disabled={!ocrFile || ocrLoading}
                  onClick={extractReport}
                >
                  {ocrLoading ? (
                    <RefreshCw className="spin" size={18} />
                  ) : (
                    <FileSearch size={18} />
                  )}
                  {ocrLoading ? "Extracting report..." : "Start Text Extraction"}
                </button>

                {ocrResult && (
                  <div className="ocr-dashboard">
                    <div className="ocr-dashboard-header">
                      <div className="ocr-success-icon">
                        <CheckCircle2 size={25} />
                      </div>
                      <div className="ocr-header-content">
                        <span className="ocr-eyebrow">DOCUMENT PROCESSING COMPLETE</span>
                        <h3>Report successfully extracted</h3>
                        <p>{ocrResult.filename || ocrFile?.name}</p>
                      </div>
                      <span className="ocr-status-pill">
                        <CheckCircle2 size={13} /> {ocrResult.status}
                      </span>
                    </div>

                    <div className="ocr-dashboard-stats">
                      <div className="ocr-dashboard-stat">
                        <div className="ocr-stat-icon"><FileText size={19} /></div>
                        <span className="ocr-stat-label">Total pages</span>
                        <strong>{ocrResult.total_pages ?? ocrResult.pages?.length ?? 0}</strong>
                        <small>Pages processed</small>
                      </div>

                      <div className="ocr-dashboard-stat">
                        <div className="ocr-stat-icon"><FileSearch size={19} /></div>
                        <span className="ocr-stat-label">Extraction method</span>
                        <strong className="ocr-method-value">
                          {ocrResult.extraction_method || "PDF_TEXT"}
                        </strong>
                        <small>Text recognition method</small>
                      </div>

                      <div className="ocr-dashboard-stat">
                        <div className="ocr-stat-icon"><CheckCircle2 size={19} /></div>
                        <span className="ocr-stat-label">Extracted characters</span>
                        <strong>
                          {(ocrResult.extracted_text || "").length.toLocaleString()}
                        </strong>
                        <small>Characters extracted</small>
                      </div>
                    </div>

                    <div className="ocr-document-heading">
                      <div>
                        <span className="ocr-eyebrow">EXTRACTED DOCUMENT</span>
                        <h3>Page-by-page text</h3>
                        <p>Open any page to inspect its extracted content.</p>
                      </div>
                      <button
                        className="ocr-copy-button"
                        onClick={copyExtractedText}
                        disabled={!ocrResult.extracted_text}
                      >
                        <Clipboard size={17} />
                        Copy all text
                      </button>
                    </div>

                    {copyStatus && (
                      <div className="ocr-copy-feedback" role="status">
                        {copyStatus}
                      </div>
                    )}

                    <div className="ocr-document-pages">
                      {(ocrResult.pages || []).map(page => (
                        <details
                          className="ocr-document-page"
                          key={page.page_number}
                        >
                          <summary>
                            <span className="ocr-page-number">
                              {String(page.page_number).padStart(2, "0")}
                            </span>
                            <span className="ocr-page-heading">
                              <strong>Page {page.page_number}</strong>
                              <span>
                                {page.text
                                  ? `${page.text.length.toLocaleString()} characters extracted`
                                  : "No text available"}
                              </span>
                            </span>
                            <span className="ocr-page-method">
                              {page.method || "UNKNOWN"}
                            </span>
                            <span className="ocr-expand">⌄</span>
                          </summary>
                          <div className="ocr-page-content">
                            <pre>{page.text || "No text extracted from this page."}</pre>
                          </div>
                        </details>
                      ))}
                    </div>

                    <div className="ocr-dashboard-footer">
                      <ShieldCheck size={21} />
                      <div>
                        <strong>Extraction quality notice</strong>
                        <p>
                          Text extraction may contain recognition errors,
                          especially in scanned pages. Verify important
                          medical information against the original PDF.
                        </p>
                      </div>
                    </div>
                  </div>
                )}
              </div>

              <div className="ocr-disclaimer">
                <ShieldCheck size={17} />
                Extracted text may contain recognition errors. Always verify
                important medical information against the original report.
              </div>
            </section>
          </>
        ) : (
          <section className="results-page">
            <div className="results-heading">
              <div>
                <div className="eyebrow">
                  <span className="eyebrow-line" />
                  ANALYSIS COMPLETE
                </div>
                <h1>Kidney CT analysis</h1>
                <p>{file?.name || "Uploaded CT image"}</p>
              </div>

              <button className="secondary-button" onClick={reset}>
                <RefreshCw size={16} />
                Analyze another image
              </button>
            </div>

            <section className="result-banner">
              <div className="result-symbol">
                <HeartPulse size={27} />
              </div>
              <div className="result-main">
                <span className="result-label">MODEL PREDICTED CATEGORY</span>
                <h2>{prediction}</h2>
                <p>{categoryDescriptions[prediction] || "The model's highest-scoring category."}</p>
              </div>
              <div className="confidence-block">
                <span>Model confidence score</span>
                <strong>{formatScore(confidence)}%</strong>
                <small>Classifier score, not clinical certainty</small>
              </div>
            </section>

            <section className="section-block">
              <div className="section-title-row">
                <div>
                  <span className="section-kicker">01 · MODEL OUTPUT</span>
                  <h2>Classification analytics</h2>
                  <p>Comparison of the four category scores returned by the model.</p>
                </div>
                <div className="heading-icon"><ChartColumn size={22} /></div>
              </div>

              <div className="analytics-grid">
                <div className="surface chart-card">
                  <h3>Category probability scores</h3>
                  <p className="card-description">
                    Displayed model scores for each category.
                  </p>

                  <div className="score-list">
                    {sortedScores.map(([name, value]) => {
                      const isTop = name.toLowerCase() === prediction.toLowerCase();
                      const score = Math.min(100, Math.max(0, Number(value) || 0));

                      return (
                        <div className="score-row" key={name}>
                          <div className="score-label-row">
                            <span className="score-name">
                              {name}
                              {isTop && <span className="top-score-tag">Top score</span>}
                            </span>
                            <strong>{formatScore(value)}%</strong>
                          </div>
                          <div className="score-track">
                            <div
                              className={`score-fill ${isTop ? "score-top" : ""}`}
                              style={{ width: `${score}%` }}
                            />
                          </div>
                        </div>
                      );
                    })}
                  </div>
                  <p className="chart-footnote">
                    These scores represent model outputs and should not be
                    interpreted as calibrated clinical probabilities.
                  </p>
                </div>

                <div className="surface validation-card">
                  <div className="validation-icon"><ShieldCheck size={23} /></div>
                  <h3>Analysis information</h3>
                  <div className="info-line">
                    <span>Prediction</span>
                    <strong>{prediction}</strong>
                  </div>
                  <div className="info-line">
                    <span>Classifier score</span>
                    <strong>{formatScore(confidence)}%</strong>
                  </div>
                  <div className="info-line">
                    <span>Image validation</span>
                    <strong>{result.validation_performed ? "Performed" : "Not performed"}</strong>
                  </div>
                  <div className="info-line">
                    <span>Grad-CAM layer</span>
                    <strong>{result.gradcam_layer || "Not provided"}</strong>
                  </div>
                  <div className="mini-notice">
                    The classifier result alone does not establish a medical
                    condition in the uploaded image.
                  </div>
                </div>
              </div>
            </section>

            <section className="section-block">
              <div className="section-title-row">
                <div>
                  <span className="section-kicker">02 · VISUAL EXPLANATION</span>
                  <h2>Explore the CT visualization</h2>
                  <p>Switch between the original scan and model attention visualizations.</p>
                </div>
                <div className="heading-icon"><Microscope size={22} /></div>
              </div>

              <div className="surface visual-card">
                <div className="visual-tabs" role="tablist" aria-label="CT image views">
                  {tabs.map(tab => (
                    <button
                      key={tab.id}
                      role="tab"
                      aria-selected={activeTab === tab.id}
                      className="visual-tab"
                      onClick={() => setActiveTab(tab.id)}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>

                <div className="scan-stage" role="tabpanel">
                  {imageUrl ? (
                    <img
                      key={imageUrl}
                      src={imageUrl}
                      alt={`${currentTab.label} visualization`}
                      style={
                        activeTab === "attention"
                          ? { opacity: strength / 100 }
                          : undefined
                      }
                      onError={event => {
                        event.currentTarget.style.display = "none";
                      }}
                    />
                  ) : (
                    <div className="image-placeholder">Visualization unavailable</div>
                  )}
                </div>

                {activeTab === "attention" && (
                  <div className="overlay-control">
                    <label htmlFor="strength">Overlay strength</label>
                    <input
                      id="strength"
                      type="range"
                      min="10"
                      max="100"
                      value={strength}
                      onChange={event => setStrength(Number(event.target.value))}
                    />
                    <span>{strength}%</span>
                  </div>
                )}

                <div className="visual-caption">
                  <Sparkles size={16} />
                  <span>
                    {result.explanation ||
                      "Grad-CAM highlights image regions that influenced the model prediction. It is not a medical segmentation."}
                  </span>
                </div>
              </div>

              <div className="visual-disclaimer">
                <ShieldCheck size={17} />
                Grad-CAM is an attention visualization. Highlighted areas are
                not confirmed anatomical boundaries or lesions.
              </div>
            </section>

            <section className="section-block">
              <div className="section-title-row">
                <div>
                  <span className="section-kicker">03 · KNOWLEDGE RETRIEVAL</span>
                  <h2>Medical knowledge insights</h2>
                  <p>
                    General educational information retrieved using the
                    predicted category.
                  </p>
                </div>
                <div className="heading-icon"><BookOpen size={22} /></div>
              </div>

              <div className="rag-intro">
                <div className="rag-intro-icon"><Brain size={23} /></div>
                <div>
                  <strong>Retrieval-Augmented Generation (RAG)</strong>
                  <p>
                    The knowledge retrieval component searches its medical
                    reference collection for information related to the
                    predicted category. These passages describe general
                    medical knowledge and do not confirm findings in your scan.
                  </p>
                </div>
              </div>

              {rag.information_available && passages.length > 0 ? (
                <>
                  <div className="rag-status">
                    <CheckCircle2 size={17} />
                    {rag.retrieved_passage_count || passages.length} relevant
                    knowledge passages retrieved
                  </div>

                  <div className="rag-grid">
                    {passages.map((passage, index) => (
                      <article className="surface knowledge-card" key={`${index}-${passage.source?.title || "passage"}`}>
                        <div className="knowledge-card-top">
                          <span className="knowledge-number">
                            KNOWLEDGE {String(index + 1).padStart(2, "0")}
                          </span>
                          {passage.similarity_score != null && (
                            <span className="relevance-tag">
                              Relevance {formatScore(Number(passage.similarity_score) * 100)}%
                            </span>
                          )}
                        </div>

                        <p className="knowledge-preview">{passage.content}</p>
                      <details className="knowledge-details">
                        <summary>
                          <span>Read full passage</span>
                          <span className="knowledge-expand-icon">⌄</span>
                        </summary>
                        <p className="knowledge-full-content">{passage.content}</p>
                      </details>

                        {passage.source && (
                          <div className="knowledge-source">
                            <div className="source-icon"><FileText size={16} /></div>
                            <div className="source-info">
                              <strong>{passage.source.title || "Medical reference"}</strong>
                              <span>{passage.source.organization || "Reference organization"}</span>
                            </div>
                            {passage.source.url && (
                              <a
                                href={passage.source.url}
                                target="_blank"
                                rel="noreferrer"
                                className="source-link"
                                aria-label="Open medical source"
                              >
                                <ExternalLink size={16} />
                              </a>
                            )}
                          </div>
                        )}
                      </article>
                    ))}
                  </div>

                  {sources.length > 0 && (
                    <div className="surface references-card">
                      <div className="references-heading">
                        <BookOpen size={19} />
                        <div>
                          <h3>Reference library</h3>
                          <p>Sources associated with the retrieved information.</p>
                        </div>
                      </div>

                      <div className="reference-list">
                        {sources.map((source, index) => (
                          <div className="reference-item" key={`${index}-${source.url || source.title}`}>
                            <div>
                              <strong>{source.title || "Medical reference"}</strong>
                              <span>{source.organization || "Reference organization"}</span>
                            </div>
                            {source.url && (
                              <a href={source.url} target="_blank" rel="noreferrer">
                                View source <ExternalLink size={14} />
                              </a>
                            )}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {rag.confidence_note && (
                    <div className="rag-note">{rag.confidence_note}</div>
                  )}
                </>
              ) : (
                <div className="surface empty-knowledge">
                  <BookOpen size={25} />
                  <h3>Knowledge information unavailable</h3>
                  <p>
                    The classification result is available, but the knowledge
                    retrieval service did not return educational passages.
                    Check the backend RAG service.
                  </p>
                  {rag.message && <span>{rag.message}</span>}
                </div>
              )}

              <div className="medical-disclaimer">
                <ShieldCheck size={19} />
                <div>
                  <strong>Rule-based screening is not anatomical confirmation</strong>
                  <p>
                    The image passed file, quality and body-outline checks;
                    these checks do not prove that it shows kidney anatomy.
                    The predicted category is not a diagnosis. Have the scan
                    reviewed by a qualified healthcare professional.
                  </p>
                </div>
              </div>
            </section>

            <section className="section-block final-report-section">
              <div className="report-panel">
                <div className="report-icon"><FileText size={28} /></div>
                <div className="report-copy">
                  <span className="section-kicker">04 · YOUR DOCUMENT</span>
                  <h2>Your analysis report is ready</h2>
                  <p>
                    Generate and download a PDF containing the classification
                    result, visual explanations and available medical
                    knowledge information.
                  </p>
                  <div className="report-includes">
                    <span><CheckCircle2 size={15} /> Classification summary</span>
                    <span><CheckCircle2 size={15} /> Visual explanations</span>
                    <span><CheckCircle2 size={15} /> RAG information and references</span>
                  </div>
                </div>
                <button
                  className="download-button"
                  onClick={downloadReport}
                  disabled={reportLoading}
                >
                  {reportLoading ? (
                    <RefreshCw className="spin" size={18} />
                  ) : (
                    <Download size={19} />
                  )}
                  {reportLoading ? "Generating report..." : "Download PDF report"}
                </button>
              </div>

              {error && <div className="error-message report-error">{error}</div>}
              <p className="report-footnote">
                The PDF is an AI-generated research document and is not a
                medical diagnosis.
              </p>
            </section>
          </section>
        )}
      </main>

      <footer className="footer">
        <div className="footer-inner">
          <span>KidneyCare AI <span className="footer-separator">·</span> Research interface</span>
          <span>AI-generated results require professional review</span>
        </div>
      </footer>
    </div>
  );
}

export default App;

