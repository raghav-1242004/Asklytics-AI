import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
import axios from "axios";
import "./style.css";

const API = (
  import.meta.env.VITE_API_BASE ||
  (import.meta.env.PROD
    ? "https://asklytics-ai.onrender.com"
    : "http://127.0.0.1:8000")
).replace(/\/+$/, "");

class AppErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { error: null };
  }
  static getDerivedStateFromError(error) {
    return { error };
  }
  componentDidCatch(error, info) {
    console.error("Asklytics AI frontend error:", error, info);
  }
  render() {
    if (this.state.error) {
      return (
        <div style={{ fontFamily: "Segoe UI,Arial,sans-serif", background: "#f5f7fb", minHeight: "100vh", padding: "40px" }}>
          <div style={{ maxWidth: "900px", margin: "0 auto", background: "#fff", border: "1px solid #fecdca", borderRadius: "16px", padding: "28px", boxShadow: "0 5px 20px rgba(16,24,40,.06)" }}>
            <div style={{ fontSize: "12px", fontWeight: 800, color: "#b42318", letterSpacing: ".08em" }}>FRONTEND RUNTIME ERROR</div>
            <h1 style={{ margin: "8px 0 12px", color: "#172033" }}>The application could not render.</h1>
            <p style={{ color: "#475467" }}>This screen replaces the blank page and shows the actual JavaScript error.</p>
            <pre style={{ whiteSpace: "pre-wrap", background: "#fff1f0", border: "1px solid #fecdca", padding: "14px", borderRadius: "10px", color: "#7a271a", overflow: "auto" }}>{String(this.state.error?.stack || this.state.error)}</pre>
            <button onClick={() => window.location.reload()} style={{ marginTop: "12px", background: "#2563eb", color: "#fff", border: 0, borderRadius: "9px", padding: "12px 18px", fontWeight: 800, cursor: "pointer" }}>Reload Application</button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}

function App() {
  const [file, setFile] = useState(null);
  const [data, setData] = useState(null);
  const [page, setPage] = useState("dashboard");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [stage, setStage] = useState("");
  const [elapsed, setElapsed] = useState(0);
  const [showAiModal, setShowAiModal] = useState(false);
  const [aiConfig, setAiConfig] = useState(null);

  // Load AI configuration on start
  useEffect(() => {
    fetchAiConfig();
  }, []);

  async function fetchAiConfig() {
    try {
      const res = await axios.get(API + "/api/ai-config");
      setAiConfig(res.data);
    } catch (e) {
      console.warn("Could not fetch AI config:", e);
    }
  }

  async function runAnalysis() {
    if (!file) {
      setError("Please select a CSV or Excel file.");
      return;
    }
    setBusy(true);
    setError("");
    setStage("Uploading dataset...");
    setElapsed(0);
    const started = Date.now();
    const timer = setInterval(() => setElapsed(Math.floor((Date.now() - started) / 1000)), 500);
    try {
      const form = new FormData();
      form.append("file", file);
      setStage(file.name.toLowerCase().endsWith(".xlsx") ? "Reading Excel workbook..." : "Reading CSV records...");
      setTimeout(() => setStage("Detecting domain, patterns & column meanings..."), 600);
      const response = await axios.post(API + "/api/analyze", form, { timeout: 180000 });
      setStage("Finalizing AI domain & column explanations...");
      setData(response.data);
      setPage("domain"); // Jump straight to AI Domain & Explainer page
    } catch (err) {
      if (err.message === "Network Error" || !err.response) {
        setError("Network Error: Could not connect to API server at " + API + ". Please ensure the backend is running.");
      } else {
        setError(err?.response?.data?.detail || err.message || "Analysis failed.");
      }
    } finally {
      clearInterval(timer);
      setBusy(false);
      setStage("");
    }
  }

  async function loadIndustrySample(endpoint, filename, label) {
    setBusy(true);
    setError("");
    setStage(`Loading ${label} (${filename})...`);
    setElapsed(0);
    const started = Date.now();
    const timer = setInterval(() => setElapsed(Math.floor((Date.now() - started) / 1000)), 500);
    try {
      const response = await axios.get(API + endpoint, { timeout: 180000 });
      setData(response.data);
      setFile({ name: `${filename} (${label})` });
      setPage("domain");
    } catch (err) {
      setError(err?.response?.data?.detail || err.message || `Failed to load ${label} dataset.`);
    } finally {
      clearInterval(timer);
      setBusy(false);
      setStage("");
    }
  }

  const [downloadingClean, setDownloadingClean] = useState(false);
  const [downloadingReport, setDownloadingReport] = useState(false);

  function triggerBlobDownload(blob, filename) {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.setAttribute("download", filename);
    link.style.display = "none";
    document.body.appendChild(link);
    link.click();
    // Do NOT revoke immediately! Chromium/Edge aborts download if revoked synchronously.
    setTimeout(() => {
      try {
        document.body.removeChild(link);
        URL.revokeObjectURL(url);
      } catch (_) {}
    }, 45000);
  }

  async function downloadClean(imputation = "preserve") {
    setDownloadingClean(true);
    setError("");
    try {
      const response = await axios.get(API + "/api/download-clean", {
        params: { imputation },
        responseType: "blob",
        timeout: 20000
      });
      
      const headerLine = response.headers?.["content-disposition"] || "";
      const match = headerLine.match(/filename="?([^"]+)"?/);
      const fallbackName = file?.name ? `cleaned_${file.name.replace(/\.[^/.]+$/, "")}.csv` : "cleaned_dataset.csv";
      const filename = match ? match[1] : fallbackName;

      const blob = new Blob([response.data], { type: "text/csv;charset=utf-8;" });
      triggerBlobDownload(blob, filename);
    } catch (err) {
      console.warn("Axios blob download failed, attempting direct browser download:", err);
      try {
        const link = document.createElement("a");
        link.href = API + "/api/download-clean?imputation=" + encodeURIComponent(imputation);
        link.setAttribute("download", file?.name ? `cleaned_${file.name.replace(/\.[^/.]+$/, "")}.csv` : "cleaned_dataset.csv");
        link.style.display = "none";
        document.body.appendChild(link);
        link.click();
        setTimeout(() => {
          try { document.body.removeChild(link); } catch (_) {}
        }, 3000);
      } catch (e2) {
        let msg = "Failed to download cleaned dataset.";
        if (err?.response?.data instanceof Blob) {
          try {
            const text = await err.response.data.text();
            const json = JSON.parse(text);
            msg = json.detail || msg;
          } catch (_) {}
        }
        setError(msg);
      }
    } finally {
      setTimeout(() => setDownloadingClean(false), 800);
    }
  }

  async function downloadReport() {
    setDownloadingReport(true);
    setError("");
    try {
      const response = await axios.get(API + "/api/download-report", {
        responseType: "blob",
        timeout: 20000
      });
      const headerLine = response.headers?.["content-disposition"] || "";
      const match = headerLine.match(/filename="?([^"]+)"?/);
      const filename = match ? match[1] : "AI_Dataset_Report.txt";

      const blob = new Blob([response.data], { type: "text/plain;charset=utf-8;" });
      triggerBlobDownload(blob, filename);
    } catch (err) {
      console.warn("Axios report download failed, attempting direct browser download:", err);
      try {
        const link = document.createElement("a");
        link.href = API + "/api/download-report";
        link.setAttribute("download", "AI_Dataset_Report.txt");
        link.style.display = "none";
        document.body.appendChild(link);
        link.click();
        setTimeout(() => {
          try { document.body.removeChild(link); } catch (_) {}
        }, 3000);
      } catch (e2) {
        let msg = "Failed to download AI analysis report.";
        if (err?.response?.data instanceof Blob) {
          try {
            const text = await err.response.data.text();
            const json = JSON.parse(text);
            msg = json.detail || msg;
          } catch (_) {}
        }
        setError(msg);
      }
    } finally {
      setTimeout(() => setDownloadingReport(false), 800);
    }
  }

  const activeProvider = aiConfig?.active_provider || "heuristic";
  const providerLabel = activeProvider === "openai"
    ? `OpenAI (${aiConfig?.openai_model || "gpt-4o-mini"})`
    : activeProvider === "gemini"
      ? `Gemini (${aiConfig?.gemini_model || "gemini-2.0-flash"})`
      : "Smart Heuristic (Offline)";

  const providerDot = activeProvider === "openai" ? "green" : (activeProvider === "gemini" ? "blue" : "amber");

  return (
    <div>
      <header className="topbar">
        <div>
          <div className="brand">🧠 Asklytics AI</div>
          <div className="subtitle">Automated AI Dataset Domain Identifier & Plain-English Explainer</div>
        </div>
        <div style={{ display: "flex", gap: "10px", alignItems: "center" }}>
          <button
            type="button"
            className="configBtn"
            onClick={() => setShowAiModal(true)}
            title="Configure OpenAI / Gemini API Keys & Models"
          >
            <span className={`statusDot ${providerDot}`} />
            <span>AI Engine: <b>{providerLabel}</b></span>
            <span>⚙️</span>
          </button>
          <div className="pro">v5.5 · Universal Data Intelligence</div>
        </div>
      </header>

      <nav className="nav container">
        <button className={page === "dashboard" ? "navbtn active" : "navbtn"} onClick={() => setPage("dashboard")}>Dashboard</button>
        <button className={page === "domain" ? "navbtn active" : "navbtn"} onClick={() => setPage("domain")}>🏷️ AI Domain & Explainer</button>
        <button className={page === "ask" ? "navbtn active" : "navbtn"} onClick={() => setPage("ask")}>✨ Ask Your Data (AI)</button>
        <button className={page === "analysis" ? "navbtn active" : "navbtn"} onClick={() => setPage("analysis")}>Deep Analysis</button>
        <button className={page === "patterns" ? "navbtn active" : "navbtn"} onClick={() => setPage("patterns")}>📈 Analytics & Patterns</button>
        <button className={page === "forecast" ? "navbtn active" : "navbtn"} onClick={() => setPage("forecast")}>🔮 Forecasting & ML</button>
        <button className={page === "preview" ? "navbtn active" : "navbtn"} onClick={() => setPage("preview")}>Clean Data Preview</button>
      </nav>

      <main className="container">
        {page === "domain" ? (
          data ? (
            <DomainExplainerPage
              data={data}
              onGoDashboard={() => setPage("dashboard")}
              onGoAsk={() => setPage("ask")}
              onOpenSettings={() => setShowAiModal(true)}
              onDownloadClean={downloadClean}
              onDownloadReport={downloadReport}
              downloadingClean={downloadingClean}
              downloadingReport={downloadingReport}
            />
          ) : (
            <NoDataPlaceholder
              title="AI Domain & Field Detection"
              description="Upload any dataset to have the AI automatically detect its industry (Healthcare, Finance, Agriculture, Education, HR, etc.), calculate confidence, and translate every column into plain English."
              onGoDashboard={() => setPage("dashboard")}
              onLoadSample={() => loadIndustrySample("/api/sample/healthcare", "healthcare_patient_vitals.csv", "Healthcare & Vitals")}
              sampleLabel="⚡ Load Healthcare Sample"
              busy={busy}
            />
          )
        ) : null}

        {page === "ask" ? (
          <AskYourDataPage
            data={data}
            file={file}
            onLoadCampus={() => loadIndustrySample("/api/analyze-campus", "campus_event_registrations.csv", "Campus Events")}
            onGoDashboard={() => setPage("dashboard")}
          />
        ) : null}

        {page === "analysis" ? (
          data ? <AnalysisPage data={data} /> : (
            <NoDataPlaceholder
              title="Data Analysis"
              description="Detailed statistics, distributions, missing value audits, correlations, and business rule reports will appear here once a dataset is analyzed."
              onGoDashboard={() => setPage("dashboard")}
              onLoadSample={() => loadIndustrySample("/api/sample/finance", "finance_loan_portfolio.csv", "Finance & Loans")}
              sampleLabel="⚡ Load Finance Sample"
              busy={busy}
            />
          )
        ) : null}

        {page === "patterns" ? (
          data ? <PatternPage data={data} /> : (
            <NoDataPlaceholder
              title="Pattern Detection"
              description="Discovered patterns, statistical takeaways, and visual comparison charts will appear here once a dataset is analyzed."
              onGoDashboard={() => setPage("dashboard")}
              onLoadSample={() => loadIndustrySample("/api/sample/agriculture", "agriculture_crop_harvest.csv", "Agriculture & Crops")}
              sampleLabel="⚡ Load Agriculture Sample"
              busy={busy}
            />
          )
        ) : null}

        {page === "forecast" ? (
          data ? <ForecastPage data={data} /> : (
            <NoDataPlaceholder
              title="Forecasting & ML"
              description="Upload a dataset with a usable date column and at least 12 months of history to evaluate a forecasting model."
              onGoDashboard={() => setPage("dashboard")}
              onLoadSample={() => loadIndustrySample("/api/sample/agriculture", "agriculture_crop_harvest.csv", "Agriculture & Crops")}
              sampleLabel="⚡ Load Agriculture Sample"
              busy={busy}
            />
          )
        ) : null}

        {page === "preview" ? (
          data ? <PreviewPage data={data} downloadClean={downloadClean} downloadReport={downloadReport} downloadingClean={downloadingClean} downloadingReport={downloadingReport} /> : (
            <NoDataPlaceholder
              title="Clean Data Preview"
              description="A preview of cleaned records with an instant CSV export option will appear here once a dataset is analyzed."
              onGoDashboard={() => setPage("dashboard")}
              onLoadSample={() => loadIndustrySample("/api/sample/hr", "hr_employee_attrition.csv", "Human Resources")}
              sampleLabel="⚡ Load HR Sample"
              busy={busy}
            />
          )
        ) : null}

        {page === "dashboard" ? (
          <Dashboard
            file={file}
            setFile={setFile}
            runAnalysis={runAnalysis}
            loadIndustrySample={loadIndustrySample}
            busy={busy}
            error={error}
            data={data}
            stage={stage}
            elapsed={elapsed}
            openDomain={() => setPage("domain")}
            openAnalysis={() => setPage("analysis")}
            openAsk={() => setPage("ask")}
            openAiSettings={() => setShowAiModal(true)}
            onDownloadClean={downloadClean}
            onDownloadReport={downloadReport}
            downloadingClean={downloadingClean}
            downloadingReport={downloadingReport}
          />
        ) : null}
      </main>

      {/* AI Settings Modal */}
      {showAiModal ? (
        <AiSettingsModal
          config={aiConfig}
          onClose={() => setShowAiModal(false)}
          onSave={fetchAiConfig}
        />
      ) : null}
    </div>
  );
}

/* ==============================================================================
   AI SETTINGS MODAL (OPENAI / GEMINI / HEURISTIC)
   ============================================================================== */

function AiSettingsModal({ config, onClose, onSave }) {
  const [provider, setProvider] = useState(config?.provider || "auto");
  const [openaiKey, setOpenaiKey] = useState("");
  const [openaiModel, setOpenaiModel] = useState(config?.openai_model || "gpt-4o-mini");
  const [geminiKey, setGeminiKey] = useState("");
  const [geminiModel, setGeminiModel] = useState(config?.gemini_model || "models/gemini-2.0-flash");
  const [showOpenai, setShowOpenai] = useState(false);
  const [showGemini, setShowGemini] = useState(false);
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState("");

  async function handleSave() {
    setSaving(true);
    setMsg("");
    try {
      const payload = {
        provider: provider,
        openai_model: openaiModel,
        gemini_model: geminiModel,
      };
      if (openaiKey.trim()) payload.openai_key = openaiKey.trim();
      if (geminiKey.trim()) payload.gemini_key = geminiKey.trim();

      await axios.post(API + "/api/ai-config", payload);
      setMsg("✓ Settings saved successfully!");
      if (onSave) onSave();
      setTimeout(() => {
        onClose();
      }, 900);
    } catch (err) {
      setMsg("Error saving config: " + (err?.response?.data?.detail || err.message));
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="modalOverlay" onClick={onClose}>
      <div className="modalCard" onClick={(e) => e.stopPropagation()}>
        <div className="modalHeader">
          <div>
            <h2 style={{ margin: "0 0 4px", fontSize: "22px" }}>🤖 AI Engine & API Key Configuration</h2>
            <p style={{ margin: 0, color: "#64748b", fontSize: "13px" }}>
              Configure your OpenAI or Google Gemini API keys. Asklytics also includes a zero-setup Smart Heuristic Engine that works 100% offline.
            </p>
          </div>
          <button className="closeBtn" onClick={onClose}>✕</button>
        </div>

        {msg ? (
          <div style={{ background: msg.startsWith("✓") ? "#ecfdf5" : "#fff1f2", color: msg.startsWith("✓") ? "#047857" : "#be123c", padding: "10px 14px", borderRadius: "8px", fontSize: "13px", fontWeight: 700, marginBottom: "14px" }}>
            {msg}
          </div>
        ) : null}

        <div style={{ marginBottom: "16px" }}>
          <label style={{ fontSize: "12px", fontWeight: 800, color: "#475569", textTransform: "uppercase", letterSpacing: "0.06em" }}>Active Provider Mode</label>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "10px", marginTop: "8px" }}>
            <div className={`providerOption ${provider === "auto" ? "selected" : ""}`} onClick={() => setProvider("auto")}>
              <input type="radio" checked={provider === "auto"} onChange={() => setProvider("auto")} className="providerRadio" />
              <div>
                <b>Auto-Detect (Recommended)</b>
                <small style={{ display: "block", color: "#64748b", fontSize: "11px", marginTop: "2px" }}>Uses OpenAI if key exists, else Gemini, else Smart Heuristic.</small>
              </div>
            </div>
            <div className={`providerOption ${provider === "openai" ? "selected" : ""}`} onClick={() => setProvider("openai")}>
              <input type="radio" checked={provider === "openai"} onChange={() => setProvider("openai")} className="providerRadio" />
              <div>
                <b>OpenAI API Only</b>
                <small style={{ display: "block", color: "#64748b", fontSize: "11px", marginTop: "2px" }}>Force GPT-4o-mini or GPT-4o analysis.</small>
              </div>
            </div>
            <div className={`providerOption ${provider === "gemini" ? "selected" : ""}`} onClick={() => setProvider("gemini")}>
              <input type="radio" checked={provider === "gemini"} onChange={() => setProvider("gemini")} className="providerRadio" />
              <div>
                <b>Google Gemini API Only</b>
                <small style={{ display: "block", color: "#64748b", fontSize: "11px", marginTop: "2px" }}>Force Gemini 2.0/3.8 Flash analysis.</small>
              </div>
            </div>
            <div className={`providerOption ${provider === "heuristic" ? "selected" : ""}`} onClick={() => setProvider("heuristic")}>
              <input type="radio" checked={provider === "heuristic"} onChange={() => setProvider("heuristic")} className="providerRadio" />
              <div>
                <b>Smart Heuristic (Offline)</b>
                <small style={{ display: "block", color: "#64748b", fontSize: "11px", marginTop: "2px" }}>Zero API keys needed; instant offline classifier.</small>
              </div>
            </div>
          </div>
        </div>

        {/* OpenAI Key Section */}
        <div style={{ background: "#f8fafc", border: "1px solid #e2e8f0", borderRadius: "12px", padding: "16px", marginBottom: "14px" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <b style={{ fontSize: "14px" }}>🌐 OpenAI API Key</b>
            <span style={{ fontSize: "11px", color: config?.has_openai_key ? "#15803d" : "#94a3b8", fontWeight: 700 }}>
              {config?.has_openai_key ? `✓ Configured (${config.openai_key_preview})` : "Not Configured"}
            </span>
          </div>
          <div style={{ display: "flex", gap: "8px", marginTop: "8px" }}>
            <input
              type={showOpenai ? "text" : "password"}
              placeholder={config?.has_openai_key ? "Enter new key to replace existing" : "sk-..."}
              value={openaiKey}
              onChange={(e) => setOpenaiKey(e.target.value)}
              style={{ flex: 1, padding: "10px 12px", fontSize: "13px" }}
            />
            <button type="button" className="secondary" onClick={() => setShowOpenai(!showOpenai)} style={{ margin: 0, padding: "8px 12px", fontSize: "12px" }}>
              {showOpenai ? "Hide" : "Show"}
            </button>
          </div>
          <div style={{ display: "flex", gap: "8px", marginTop: "8px", alignItems: "center" }}>
            <small style={{ color: "#64748b", fontSize: "11px" }}>Model:</small>
            <select
              value={openaiModel}
              onChange={(e) => setOpenaiModel(e.target.value)}
              style={{ padding: "6px 10px", borderRadius: "8px", border: "1px solid #cbd5e1", fontSize: "12px" }}
            >
              <option value="gpt-4o-mini">gpt-4o-mini (Fast & Recommended)</option>
              <option value="gpt-4o">gpt-4o (High Intelligence)</option>
              <option value="gpt-3.5-turbo">gpt-3.5-turbo</option>
            </select>
          </div>
        </div>

        {/* Gemini Key Section */}
        <div style={{ background: "#f8fafc", border: "1px solid #e2e8f0", borderRadius: "12px", padding: "16px", marginBottom: "18px" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
            <b style={{ fontSize: "14px" }}>🤖 Google Gemini API Key</b>
            <span style={{ fontSize: "11px", color: config?.has_gemini_key ? "#15803d" : "#94a3b8", fontWeight: 700 }}>
              {config?.has_gemini_key ? `✓ Configured (${config.gemini_key_preview})` : "Not Configured"}
            </span>
          </div>
          <div style={{ display: "flex", gap: "8px", marginTop: "8px" }}>
            <input
              type={showGemini ? "text" : "password"}
              placeholder={config?.has_gemini_key ? "Enter new key to replace existing" : "AQ..."}
              value={geminiKey}
              onChange={(e) => setGeminiKey(e.target.value)}
              style={{ flex: 1, padding: "10px 12px", fontSize: "13px" }}
            />
            <button type="button" className="secondary" onClick={() => setShowGemini(!showGemini)} style={{ margin: 0, padding: "8px 12px", fontSize: "12px" }}>
              {showGemini ? "Hide" : "Show"}
            </button>
          </div>
          <div style={{ display: "flex", gap: "8px", marginTop: "8px", alignItems: "center" }}>
            <small style={{ color: "#64748b", fontSize: "11px" }}>Model:</small>
            <select
              value={geminiModel}
              onChange={(e) => setGeminiModel(e.target.value)}
              style={{ padding: "6px 10px", borderRadius: "8px", border: "1px solid #cbd5e1", fontSize: "12px" }}
            >
              <option value="models/gemini-2.0-flash">models/gemini-2.0-flash (Fast)</option>
              <option value="models/gemini-1.5-flash">models/gemini-1.5-flash</option>
              <option value="models/gemini-3.8-flash">models/gemini-3.8-flash</option>
            </select>
          </div>
        </div>

        <div style={{ display: "flex", gap: "10px", justifyContent: "flex-end" }}>
          <button className="secondary" onClick={onClose} style={{ margin: 0, padding: "10px 18px" }}>Cancel</button>
          <button className="primary" onClick={handleSave} disabled={saving} style={{ margin: 0, padding: "10px 22px" }}>
            {saving ? "Saving..." : "Save AI Configuration"}
          </button>
        </div>
      </div>
    </div>
  );
}

/* ==============================================================================
   PAGE 1: AI DOMAIN CLASSIFIER & PLAIN-ENGLISH DATASET EXPLAINER
   ============================================================================== */

function DomainExplainerPage({ data, onGoDashboard, onGoAsk, onOpenSettings, onDownloadClean, onDownloadReport, downloadingClean, downloadingReport }) {
  const domain = data?.domain_analysis || {};
  const [filterType, setFilterType] = useState("all");
  const [searchQuery, setSearchQuery] = useState("");
  const [showAllCandidates, setShowAllCandidates] = useState(false);

  const conf = domain.confidence_score || 0;
  const confLevel = domain.confidence_level || "Measured";
  const confColorClass = conf >= 80 ? "high" : (conf >= 55 ? "moderate" : "low");
  const columns = domain.column_dictionary || [];
  const candidates = domain.candidate_categories || [];

  // Filter column dictionary
  const filteredColumns = columns.filter((col) => {
    const matchesSearch =
      (col.display_name || "").toLowerCase().includes(searchQuery.toLowerCase()) ||
      (col.column_name || "").toLowerCase().includes(searchQuery.toLowerCase()) ||
      (col.description || "").toLowerCase().includes(searchQuery.toLowerCase());

    if (!matchesSearch) return false;
    if (filterType === "all") return true;
    if (filterType === "dates") return col.simple_type === "Calendar Date";
    if (filterType === "money") return col.simple_type === "Money / Currency";
    if (filterType === "numeric") return col.simple_type === "Number" || col.simple_type === "Measurement / Metric";
    if (filterType === "categories") return col.simple_type === "Category / Group";
    if (filterType === "ids") return col.simple_type === "Unique Code / ID";
    return true;
  });

  return (
    <div>
      {/* Domain Identification Hero Banner */}
      <section className="domainHero">
        <div className="domainHeroTop">
          <div className="domainHeroMain">
            <div className="domainBigIcon">{domain.domain_icon || "📊"}</div>
            <div>
              <div style={{ fontSize: "12px", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.12em", color: "#93c5fd" }}>
                AI DOMAIN & INDUSTRY CLASSIFICATION
              </div>
              <h1 className="domainTitle">{domain.primary_domain || "Universal Dataset"}</h1>
              <div className="subDomainBadge">
                {domain.sub_domain || "General Business & Operations"}
              </div>
            </div>
          </div>

          {/* Confidence Score Meter */}
          <div className="confidenceCard">
            <div style={{ fontSize: "11px", fontWeight: 800, color: "#cbd5e1", textTransform: "uppercase", letterSpacing: "0.06em" }}>
              AI Confidence Score
            </div>
            <div className={`confScore ${confColorClass}`}>
              {conf}%
            </div>
            <div style={{ fontSize: "12px", color: "#e2e8f0", marginTop: "2px" }}>
              {confLevel} Certainty
            </div>
            <div className="confBarBg">
              <div className={`confBarFill ${confColorClass}`} style={{ width: `${conf}%` }} />
            </div>
          </div>
        </div>

        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginTop: "24px", paddingTop: "18px", borderTop: "1px solid rgba(255,255,255,0.15)", flexWrap: "wrap", gap: "10px" }}>
          <div style={{ fontSize: "13px", color: "#dbeafe" }}>
            🤖 Provider: <b>{domain.provider_used || "Asklytics Intelligence Engine"}</b>
          </div>
          <div style={{ display: "flex", gap: "10px", flexWrap: "wrap" }}>
            <button
              className="configBtn"
              onClick={onDownloadClean}
              disabled={downloadingClean}
              style={{ background: "#059669", borderColor: "#059669" }}
            >
              {downloadingClean ? "Downloading..." : "📥 Download Cleaned CSV"}
            </button>
            <button
              className="configBtn"
              onClick={onDownloadReport}
              disabled={downloadingReport}
              style={{ background: "rgba(255,255,255,0.22)" }}
            >
              {downloadingReport ? "Generating..." : "📄 Download AI Report"}
            </button>
            <button className="configBtn" onClick={onOpenSettings} style={{ background: "rgba(255,255,255,0.18)" }}>
              ⚙️ AI Provider
            </button>
            <button className="configBtn" onClick={() => window.print()} style={{ background: "rgba(255,255,255,0.18)" }}>
              🖨️ Print View
            </button>
          </div>
        </div>
      </section>

      {/* Uncertainty Notice / Candidate Categories Widget */}
      {domain.is_uncertain || conf < 80 || showAllCandidates ? (
        <section className="uncertainNotice">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", flexWrap: "wrap", gap: "10px" }}>
            <div>
              <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                <span style={{ fontSize: "20px" }}>🔍</span>
                <b style={{ fontSize: "16px", color: "#6b21a8" }}>
                  {domain.is_uncertain ? "Uncommon or Ambiguous Dataset Detected" : "Candidate Category Breakdown"}
                </b>
              </div>
              <p style={{ margin: "6px 0 0", color: "#475569", fontSize: "13px", maxWidth: "800px", lineHeight: "1.5" }}>
                {domain.domain_explanation || "The system analyzed overlapping column patterns. Instead of making random guesses, below are the most probable categories identified by the AI:"}
              </p>
            </div>
            {conf >= 80 ? (
              <button className="chipBtn" onClick={() => setShowAllCandidates(!showAllCandidates)}>
                {showAllCandidates ? "Hide Alternatives" : "Show Alternative Interpretations"}
              </button>
            ) : null}
          </div>

          <div className="candidateGrid">
            {candidates.map((cand, idx) => (
              <div className="candidateItem" key={idx}>
                <div className="candidateHeader">
                  <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                    <span style={{ fontSize: "20px" }}>{cand.icon || "📁"}</span>
                    <b style={{ fontSize: "14px", color: "#1e293b" }}>{cand.category}</b>
                  </div>
                  <span className="candProb">{cand.probability_percent}%</span>
                </div>
                <div className="candBarTrack">
                  <div className="candBarFill" style={{ width: `${cand.probability_percent}%` }} />
                </div>
                <p className="candEvidence">{cand.evidence}</p>
              </div>
            ))}
          </div>
        </section>
      ) : null}

      {/* Executive Summary for Non-Technical Stakeholders */}
      <section className="execSummaryBox">
        <div style={{ display: "flex", alignItems: "center", gap: "10px", marginBottom: "8px" }}>
          <span style={{ fontSize: "22px" }}>💡</span>
          <b style={{ fontSize: "16px", color: "#1e3a8a" }}>Plain-English Summary (No Data Science Knowledge Needed)</b>
        </div>
        <p className="execSummaryText">{domain.executive_summary}</p>
        {domain.domain_explanation && !domain.is_uncertain ? (
          <p style={{ marginTop: "12px", fontSize: "14px", color: "#475569", lineHeight: "1.6" }}>
            <b>Why this domain?</b> {domain.domain_explanation}
          </p>
        ) : null}
      </section>

      {/* Dataset Purpose & Practical Applications */}
      <section className="purposeGrid">
        {/* Purpose Card */}
        <div className="appCard">
          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <span style={{ fontSize: "22px" }}>🎯</span>
            <h3 style={{ margin: 0, fontSize: "17px" }}>What is This Dataset For?</h3>
          </div>
          <p style={{ color: "#475569", fontSize: "14px", marginTop: "10px", lineHeight: "1.6" }}>
            <b>Primary Purpose:</b> {domain.dataset_purpose?.summary || "Record operational activity and measure domain-specific performance."}
          </p>
          <div style={{ background: "#f8fafc", borderRadius: "10px", padding: "12px", marginTop: "12px", fontSize: "13px" }}>
            <b style={{ color: "#0f172a" }}>👥 Who Uses This Data?</b>
            <p style={{ margin: "4px 0 0", color: "#475569" }}>
              {domain.dataset_purpose?.target_audience || `${domain.primary_domain} managers, analysts, and domain operators.`}
            </p>
          </div>
          <div style={{ marginTop: "14px" }}>
            <b style={{ fontSize: "12px", textTransform: "uppercase", color: "#64748b", letterSpacing: "0.06em" }}>Key Operational Objectives:</b>
            <ul style={{ margin: "8px 0 0", paddingLeft: "18px", fontSize: "13px", color: "#334155", lineHeight: "1.6" }}>
              {(domain.dataset_purpose?.details || []).map((d, i) => (
                <li key={i}>{d}</li>
              ))}
            </ul>
          </div>
        </div>

        {/* Practical Applications Card */}
        <div className="appCard">
          <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
            <span style={{ fontSize: "22px" }}>🚀</span>
            <h3 style={{ margin: 0, fontSize: "17px" }}>What Can You Do With This Data?</h3>
          </div>
          <p style={{ color: "#64748b", fontSize: "13px", margin: "6px 0 0" }}>
            Actionable things a non-technical manager or user can do with this dataset:
          </p>
          <div className="useCaseList">
            {(domain.practical_applications || []).map((appText, idx) => (
              <div className="useCaseItem" key={idx}>
                <span className="useCaseIcon">✓</span>
                <div>{appText}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Plain-English Column-by-Column Dictionary */}
      <section className="card" style={{ marginTop: "24px" }}>
        <div className="dictHeader">
          <div>
            <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
              <span style={{ fontSize: "22px" }}>📖</span>
              <h2 style={{ margin: 0, fontSize: "20px" }}>Plain-English Column Dictionary</h2>
            </div>
            <p style={{ color: "#64748b", fontSize: "13px", margin: "4px 0 0" }}>
              Every column in your dataset explained simply without statistics jargon.
            </p>
          </div>

          <input
            type="text"
            className="dictSearchInput"
            placeholder="🔍 Search column name or meaning..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>

        {/* Filter Pills */}
        <div className="dictFilters">
          <button className={`dictFilterBtn ${filterType === "all" ? "active" : ""}`} onClick={() => setFilterType("all")}>All ({columns.length})</button>
          <button className={`dictFilterBtn ${filterType === "dates" ? "active" : ""}`} onClick={() => setFilterType("dates")}>📅 Dates</button>
          <button className={`dictFilterBtn ${filterType === "money" ? "active" : ""}`} onClick={() => setFilterType("money")}>💵 Money</button>
          <button className={`dictFilterBtn ${filterType === "numeric" ? "active" : ""}`} onClick={() => setFilterType("numeric")}>🔢 Numbers & Metrics</button>
          <button className={`dictFilterBtn ${filterType === "categories" ? "active" : ""}`} onClick={() => setFilterType("categories")}>🏷️ Categories</button>
          <button className={`dictFilterBtn ${filterType === "ids" ? "active" : ""}`} onClick={() => setFilterType("ids")}>🔑 IDs & Codes</button>
        </div>

        {/* Column Cards Grid */}
        <div className="columnCardsGrid">
          {filteredColumns.map((col, idx) => (
            <div className="colCard" key={idx}>
              <div>
                <div className="colCardTop">
                  <div>
                    <h3 className="colDisplayName">{col.display_name}</h3>
                    <code className="colRawName">{col.column_name}</code>
                  </div>
                  <span className="colTypePill">
                    <span>{col.type_icon || "📝"}</span>
                    <span>{col.simple_type}</span>
                  </span>
                </div>

                <div className="colDescBox">
                  <b>What is this?</b>
                  <p style={{ margin: "4px 0 0" }}>{col.description}</p>
                </div>

                {col.business_value ? (
                  <div className="colSection">
                    <b>🎯 Why it matters:</b>
                    <p>{col.business_value}</p>
                  </div>
                ) : null}

                {col.how_to_use ? (
                  <div className="colSection">
                    <b>💡 How to use it:</b>
                    <p>{col.how_to_use}</p>
                  </div>
                ) : null}

                <details className="colSection" style={{ marginTop: "12px", paddingTop: "10px", borderTop: "1px solid #e2e8f0" }}>
                  <summary style={{ cursor: "pointer", fontWeight: 750, color: "#1d4ed8" }}>View field intelligence & data quality</summary>
                  <div style={{ paddingTop: "10px" }}>
                    <b>🏷️ Field classification:</b>
                    <p>{col.field_classification || col.simple_type || "Not classified"}</p>
                    {col.suggested_field_name && col.suggested_field_name !== col.column_name ? <p><b>Suggested field name:</b> {col.suggested_field_name}</p> : null}
                    {col.data_type ? <p><b>Observed data type:</b> {col.data_type}</p> : null}
                    {col.ai_confidence !== undefined ? <p><b>Interpretation confidence:</b> {col.ai_confidence}% <small>(evidence index, not probability)</small></p> : null}
                    {col.confidence_evidence ? <p><b>Confidence evidence:</b> Semantic {col.confidence_evidence.semantic_prior}% · Coverage {col.confidence_evidence.observed_coverage_pct}% · Header {col.confidence_evidence.header_evidence_score}% · Samples {col.confidence_evidence.sample_evidence_score}%</p> : null}
                    {col.reasoning_evidence ? <p><b>Evidence:</b> {col.reasoning_evidence}</p> : null}
                    {col.relationships?.length ? <p><b>Related fields:</b> {col.relationships.join(" · ")}</p> : null}
                    {col.business_purpose ? <p><b>Business purpose:</b> {col.business_purpose}</p> : null}
                    {col.quality ? <><b>📊 Data quality:</b><p>Missing: {col.quality.missing_count} ({col.quality.missing_pct}%) · Non-empty: {col.quality.non_null_count} · Unique: {col.quality.unique_count}</p>{col.quality.numeric_range ? <p>Numeric range: {col.quality.numeric_range.min ?? "—"} to {col.quality.numeric_range.max ?? "—"} · Average: {col.quality.numeric_range.mean ?? "—"}</p> : null}</> : null}
                  </div>
                </details>

                {col.sample_values?.length ? (
                  <div className="colSection" style={{ marginTop: "10px" }}>
                    <b>Actual Sample Values:</b>
                    <div className="samplePillsRow">
                      {col.sample_values.map((v, sIdx) => (
                        <span className="samplePill" key={sIdx} title={String(v)}>{String(v)}</span>
                      ))}
                    </div>
                  </div>
                ) : null}
              </div>

              <div className="colCardFooter">
                <span>{col.unique_values ?? "—"} distinct values</span>
                <span className={col.completeness_pct === 100 ? "filledBadge" : "missingBadge"}>
                  {col.status_badge || `${col.completeness_pct}% filled`}
                </span>
              </div>
            </div>
          ))}
        </div>

        {filteredColumns.length === 0 ? (
          <div style={{ textAlign: "center", padding: "40px", color: "#64748b" }}>
            No columns match your filter or search query.
          </div>
        ) : null}
      </section>

      {/* Quick Action Navigation */}
      <section className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "14px", marginTop: "24px" }}>
        <div>
          <b style={{ fontSize: "16px" }}>Ready to ask questions or view numbers?</b>
          <p style={{ margin: "4px 0 0", color: "#64748b", fontSize: "13px" }}>
            Explore visual distributions or ask questions in plain English.
          </p>
        </div>
        <div style={{ display: "flex", gap: "10px" }}>
          <button className="secondary" onClick={onGoAsk} style={{ margin: 0, padding: "12px 20px" }}>
            ✨ Ask Questions (QA Portal)
          </button>
          <button className="primary" onClick={onGoDashboard} style={{ margin: 0, padding: "12px 20px" }}>
            🏠 Return to Dashboard
          </button>
        </div>
      </section>
    </div>
  );
}

/* ==============================================================================
   DASHBOARD COMPONENT
   ============================================================================== */

function Dashboard({ file, setFile, runAnalysis, loadIndustrySample, busy, error, data, stage, elapsed, openDomain, openAnalysis, openAsk, openAiSettings, onDownloadClean, onDownloadReport, downloadingClean, downloadingReport }) {
  const q = data?.quality || {};
  const domain = data?.domain_analysis || {};

  return (
    <div>
      <section className="hero">
        <div className="eyebrow">AUTOMATED AI DOMAIN IDENTIFIER & PLAIN-ENGLISH DATASET EXPLAINER</div>
        <h1>Upload Any Dataset. AI Tells You What It Is.</h1>
        <p>
          Upload any CSV or Excel file from healthcare, banking, agriculture, human resources, retail, or an uncommon specialized field.
          Our AI instantly classifies the industry, measures confidence, predicts purpose, and explains every column in simple everyday language.
        </p>
      </section>

      {/* Main Upload Box */}
      <section className="card upload">
        <h2>1. Upload Your Dataset (CSV or Excel)</h2>
        <p className="muted" style={{ marginTop: "-6px", marginBottom: "16px" }}>
          Select any data file from your computer, or test immediately using one of the multi-industry presets below.
        </p>
        <input type="file" accept=".csv,.xlsx,.xlsm" onChange={(e) => setFile(e.target.files?.[0] || null)} />
        {file ? <div className="file">✓ Selected: {file.name}</div> : null}

        <div style={{ display: "flex", gap: "12px", flexWrap: "wrap", marginTop: "16px", alignItems: "center" }}>
          <button className="primary big" disabled={busy || !file} onClick={runAnalysis} style={{ margin: 0 }}>
            {busy ? "AI IS ANALYZING & CLASSIFYING..." : "🚀 START AI DOMAIN & DATASET ANALYSIS"}
          </button>
          <button className="secondary" onClick={openAiSettings} style={{ margin: 0, padding: "14px 18px" }}>
            ⚙️ AI Provider Settings
          </button>
        </div>

        {busy ? (
          <div className="processingBox">
            <div className="spinner" />
            <div>
              <b>{stage || "Processing..."}</b>
              <small>Elapsed: {elapsed}s · Analyzing columns, detecting domain, and crafting plain-English explanations.</small>
            </div>
          </div>
        ) : null}
        {error ? <div className="error">{error}</div> : null}
      </section>

      {/* 1-Click Multi-Industry Presets */}
      <section className="demosSection">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "8px" }}>
          <div>
            <h3 style={{ margin: 0, fontSize: "16px" }}>⚡ Test AI Domain Detection Instantly (1-Click Industry Demos)</h3>
            <p style={{ margin: "4px 0 0", color: "#64748b", fontSize: "13px" }}>
              See how the AI detects Healthcare, Finance, Agriculture, HR, Education, and uncommon scientific datasets:
            </p>
          </div>
          <span className="tag">Ready to test</span>
        </div>

        <div className="demosGrid">
          <button
            type="button"
            className="demoBtn"
            disabled={busy}
            onClick={() => loadIndustrySample("/api/sample/healthcare", "healthcare_patient_vitals.csv", "Healthcare & Vitals")}
          >
            <span className="demoBtnIcon">🏥</span>
            <div>
              <div className="demoBtnTitle">Healthcare & Clinical</div>
              <div className="demoBtnSub">Vitals, BP, Blood Glucose</div>
            </div>
          </button>

          <button
            type="button"
            className="demoBtn"
            disabled={busy}
            onClick={() => loadIndustrySample("/api/sample/finance", "finance_loan_portfolio.csv", "Finance & Loans")}
          >
            <span className="demoBtnIcon">💰</span>
            <div>
              <div className="demoBtnTitle">Finance & Banking</div>
              <div className="demoBtnSub">Loans, FICO, APR, Debt</div>
            </div>
          </button>

          <button
            type="button"
            className="demoBtn"
            disabled={busy}
            onClick={() => loadIndustrySample("/api/sample/agriculture", "agriculture_crop_harvest.csv", "Agriculture & Crops")}
          >
            <span className="demoBtnIcon">🌱</span>
            <div>
              <div className="demoBtnTitle">Agriculture & Farming</div>
              <div className="demoBtnSub">Harvest Yield, Soil pH, Rainfall</div>
            </div>
          </button>

          <button
            type="button"
            className="demoBtn"
            disabled={busy}
            onClick={() => loadIndustrySample("/api/sample/hr", "hr_employee_attrition.csv", "Human Resources")}
          >
            <span className="demoBtnIcon">💼</span>
            <div>
              <div className="demoBtnTitle">Human Resources (HR)</div>
              <div className="demoBtnSub">Attrition, Salaries, Roles</div>
            </div>
          </button>

          <button
            type="button"
            className="demoBtn"
            disabled={busy}
            onClick={() => loadIndustrySample("/api/analyze-campus", "campus_event_registrations.csv", "Campus Events")}
          >
            <span className="demoBtnIcon">🎓</span>
            <div>
              <div className="demoBtnTitle">Education & Campus</div>
              <div className="demoBtnSub">Student Registrations, Attendance</div>
            </div>
          </button>

          <button
            type="button"
            className="demoBtn"
            disabled={busy}
            onClick={() => loadIndustrySample("/api/sample/wildlife", "wildlife_gps_tracking.csv", "Wildlife Conservation / Uncommon")}
          >
            <span className="demoBtnIcon">🦁</span>
            <div>
              <div className="demoBtnTitle">Uncommon / Wildlife</div>
              <div className="demoBtnSub">GPS Collars, Biome, Speed</div>
            </div>
          </button>
        </div>
      </section>

      {/* Dataset Results Callout */}
      {data ? (
        <div>
          <section className="card" style={{ background: "linear-gradient(110deg,#eff6ff,#ffffff)", border: "1.5px solid #bfdbfe" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "14px" }}>
              <div>
                <span style={{ fontSize: "11px", fontWeight: 800, color: "#2563eb", textTransform: "uppercase", letterSpacing: "0.08em" }}>
                  DATASET LOADED & CLASSIFIED
                </span>
                <h2 style={{ margin: "6px 0 4px", fontSize: "24px" }}>
                  {domain.domain_icon || "📊"} {domain.primary_domain || "Universal Dataset"}
                </h2>
                <div style={{ color: "#475569", fontSize: "14px" }}>
                  Sub-Domain: <b>{domain.sub_domain}</b> · AI Confidence: <b>{domain.confidence_score}%</b> · {q.cleaned_rows?.toLocaleString()} Records
                </div>
              </div>
              <div style={{ display: "flex", gap: "10px", flexWrap: "wrap", alignItems: "center" }}>
                <button className="primary" onClick={openDomain} style={{ margin: 0, padding: "14px 22px", fontSize: "14px" }}>
                  🏷️ VIEW FULL DOMAIN & COLUMN EXPLAINER →
                </button>
                <button
                  className="primary"
                  onClick={onDownloadClean}
                  disabled={downloadingClean}
                  style={{ margin: 0, padding: "14px 20px", fontSize: "14px", background: "#059669", display: "inline-flex", alignItems: "center", gap: "6px" }}
                >
                  <span>📥</span>
                  <span>{downloadingClean ? "Downloading..." : "Download Clean CSV"}</span>
                </button>
                <button
                  className="secondary"
                  onClick={onDownloadReport}
                  disabled={downloadingReport}
                  style={{ margin: 0, padding: "14px 18px", fontSize: "14px", display: "inline-flex", alignItems: "center", gap: "6px" }}
                >
                  <span>📄</span>
                  <span>{downloadingReport ? "Generating..." : "Download AI Report"}</span>
                </button>
                <button className="secondary" onClick={openAsk} style={{ margin: 0, padding: "14px 18px", fontSize: "14px" }}>
                  ✨ Ask Questions
                </button>
              </div>
            </div>
          </section>

          {/* Quick Actions & Instant Downloads Card */}
          <section className="card" style={{ background: "#ffffff", border: "1.5px solid #a7f3d0" }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "14px" }}>
              <div>
                <div style={{ display: "flex", alignItems: "center", gap: "8px" }}>
                  <span style={{ fontSize: "20px" }}>📥</span>
                  <h3 style={{ margin: 0, fontSize: "16px", color: "#065f46" }}>Instant Dashboard Downloads (In-Memory Processing)</h3>
                </div>
                <p style={{ margin: "4px 0 0", color: "#475569", fontSize: "13px" }}>
                  Your uploaded data is processed 100% in memory and never stored permanently on disk. Download your cleaned dataset or full AI report directly:
                </p>
              </div>
              <div style={{ display: "flex", gap: "10px", flexWrap: "wrap" }}>
                <button
                  type="button"
                  className="primary"
                  onClick={onDownloadClean}
                  disabled={downloadingClean}
                  style={{ margin: 0, padding: "12px 20px", background: "#059669", fontSize: "13px" }}
                >
                  {downloadingClean ? "Downloading..." : "📥 Download Cleaned CSV"}
                </button>
                <button
                  type="button"
                  className="secondary"
                  onClick={onDownloadReport}
                  disabled={downloadingReport}
                  style={{ margin: 0, padding: "12px 20px", fontSize: "13px" }}
                >
                  {downloadingReport ? "Generating..." : "📄 Download AI Analysis Report (.txt)"}
                </button>
              </div>
            </div>
          </section>

          <section className="kpis">
            <Kpi label="Rows Cleaned" value={q.cleaned_rows} />
            <Kpi label="Columns Detected" value={Object.keys(data.roles || {}).length} />
            <Kpi label="Duplicates Removed" value={q.duplicates_removed} />
            <Kpi label="Identified Domain" value={domain.primary_domain || "Universal"} />
          </section>

          <section className="card">
            <h2>Detailed Exploration Pages</h2>
            <p className="muted">Explore deep statistical analysis or ask questions in natural language:</p>
            <div style={{ display: "flex", gap: "12px", flexWrap: "wrap", marginTop: "12px" }}>
              <button className="secondary" onClick={openAnalysis}>📊 View Deep Statistics</button>
              <button className="secondary" onClick={openAsk}>✨ Natural Language QA</button>
            </div>
          </section>
        </div>
      ) : null}
    </div>
  );
}

/* ==============================================================================
   ASK YOUR DATA PAGE (QA PORTAL)
   ============================================================================== */

function AskYourDataPage({ data, file, onLoadCampus, onGoDashboard }) {
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [datasetInfo, setDatasetInfo] = useState(null);
  const [showPreview, setShowPreview] = useState(false);
  const [chartView, setChartView] = useState("bars");

  useEffect(() => {
    axios.get(API + "/api/dataset-info")
      .then(res => setDatasetInfo(res.data))
      .catch(() => { });
  }, [data]);

  const suggestions = [
    "What is the average attendance by event category?",
    "Which department has the highest feedback score?",
    "Show events with attendance > 300",
    "Total attendance per department",
    "Top 5 highest rated events"
  ];

  async function handleAsk(q) {
    const queryToRun = q || question;
    if (!queryToRun.trim()) return;
    setLoading(true);
    setError("");
    try {
      const form = new FormData();
      form.append("question", queryToRun);
      const res = await axios.post(API + "/api/ask", form, { timeout: 45000 });
      setResult(res.data);
    } catch (err) {
      setError(err?.response?.data?.detail || err.message || "Failed to process question.");
    } finally {
      setLoading(false);
    }
  }

  const chart = result?.chart;
  const table = result?.table;

  return (
    <div>
      <section className="askHero">
        <div className="eyebrow" style={{ color: "#93c5fd" }}>NATURAL LANGUAGE AI ANALYTICS PORTAL</div>
        <h1>Ask Questions About Your Data in Plain English</h1>
        <p>Ask questions in conversational language. The engine translates your questions into validated queries, shows rankings and charts, and explains the takeaways clearly.</p>
      </section>

      {/* Dataset Info & Preview */}
      <section className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "14px" }}>
        <div>
          <span style={{ fontSize: "11px", fontWeight: "800", color: "#2563eb", textTransform: "uppercase", letterSpacing: "0.08em" }}>ACTIVE DATASET</span>
          <h3 style={{ margin: "4px 0 6px" }}>{datasetInfo?.name || file?.name || "Active Dataset"}</h3>
          <div style={{ display: "flex", gap: "8px", flexWrap: "wrap", alignItems: "center" }}>
            <span className="tag" style={{ background: "#e0f2fe", color: "#0369a1" }}>{datasetInfo?.rows || 0} Records</span>
            {(datasetInfo?.columns || []).slice(0, 10).map(c => (
              <span key={c} style={{ fontSize: "11px", background: "#f1f5f9", padding: "4px 9px", borderRadius: "10px", color: "#475569", fontWeight: 600 }}>{c}</span>
            ))}
          </div>
        </div>
        <div style={{ display: "flex", gap: "10px", flexWrap: "wrap" }}>
          <button className="secondary" onClick={() => setShowPreview(!showPreview)} style={{ margin: 0, padding: "10px 16px", fontSize: "13px" }}>
            {showPreview ? "Hide Preview" : "👁️ Dataset Preview"}
          </button>
        </div>
      </section>

      {/* Expandable Preview Table */}
      {showPreview && datasetInfo?.preview ? (
        <section className="card" style={{ marginTop: "-6px" }}>
          <h3 style={{ marginTop: 0 }}>Dataset Records Preview (First 10 Records)</h3>
          <div className="tableWrap">
            <table>
              <thead>
                <tr>
                  {datasetInfo.columns.map(c => <th key={c}>{c}</th>)}
                </tr>
              </thead>
              <tbody>
                {datasetInfo.preview.map((row, i) => (
                  <tr key={i}>
                    {datasetInfo.columns.map(c => <td key={c}>{String(row[c] ?? "")}</td>)}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : null}

      {/* Natural Language Question Input */}
      <section className="questionBox">
        <h3 style={{ margin: "0 0 6px" }}>💬 Ask a Question</h3>
        <p style={{ color: "#64748b", fontSize: "14px", margin: "0 0 14px" }}>
          Ask about averages, rankings, highest values, categories, or totals.
        </p>

        <form onSubmit={(e) => { e.preventDefault(); handleAsk(question); }} className="questionInputWrap">
          <input
            type="text"
            className="questionInput"
            placeholder="e.g. What is the average value by category?"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
          <button className="primary" type="submit" disabled={loading || !question.trim()} style={{ margin: 0, padding: "14px 24px", minWidth: "120px" }}>
            {loading ? "Analyzing..." : "✨ Ask AI"}
          </button>
        </form>

        {/* Suggestion Chips */}
        <div className="chipsRow">
          <span className="chipsLabel">Click to test:</span>
          {suggestions.map((s, idx) => (
            <button key={idx} className="chipBtn" onClick={() => { setQuestion(s); handleAsk(s); }}>
              {s}
            </button>
          ))}
        </div>

        {error ? <div className="error" style={{ marginTop: "14px" }}>{error}</div> : null}
      </section>

      {loading ? (
        <div className="processingBox" style={{ margin: "24px 0", padding: "20px" }}>
          <div className="spinner" />
          <div>
            <b>Analyzing question with AI...</b>
            <small>Translating query, aggregating data values, and formatting response.</small>
          </div>
        </div>
      ) : null}

      {/* Results Section */}
      {result ? (
        <div style={{ marginTop: "24px" }}>
          <section className="aiCard">
            <div className="aiHeader">
              <div style={{ display: "flex", alignItems: "center", gap: "10px" }}>
                <span style={{ fontSize: "24px" }}>🤖</span>
                <b style={{ fontSize: "16px", color: "#166534" }}>AI Natural Language Explanation</b>
              </div>
              <span className="aiBadge">✓ Validated Insight</span>
            </div>
            <p className="aiText">{result.explanation}</p>
            <div className="operationInfo">
              <span>⚙️ <b>Operation:</b> {result.operation_type}</span>
              <span>·</span>
              <span>{result.execution_description}</span>
              <span>·</span>
              <span>{result.total_matches} records processed</span>
            </div>
          </section>

          <div className="queryGrid">
            <div className="card" style={{ margin: 0 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px", flexWrap: "wrap", gap: "10px" }}>
                <div>
                  <h3 style={{ margin: 0 }}>📊 {chart?.title || "Result Chart"}</h3>
                  <small style={{ color: "#64748b" }}>Top ranked categories by metric</small>
                </div>
                <div className="chartHeaderActions">
                  <button
                    type="button"
                    className={`viewToggleBtn ${chartView === "bars" ? "active" : ""}`}
                    onClick={() => setChartView("bars")}
                  >
                    📊 Ranked Bars
                  </button>
                  <button
                    type="button"
                    className={`viewToggleBtn ${chartView === "cards" ? "active" : ""}`}
                    onClick={() => setChartView("cards")}
                  >
                    🃏 Cards
                  </button>
                  <span className="tag" style={{ marginLeft: "4px" }}>{chart?.type?.toUpperCase() || "BAR"}</span>
                </div>
              </div>

              {chart?.type === "metric" ? (
                <div style={{ textAlign: "center", padding: "40px 0" }}>
                  <span style={{ fontSize: "14px", color: "#64748b" }}>{chart.data?.[0]?.label}</span>
                  <div style={{ fontSize: "48px", fontWeight: "800", color: "#2563eb", marginTop: "8px" }}>
                    {chart.data?.[0]?.value?.toLocaleString()}
                  </div>
                </div>
              ) : chart?.data?.length ? (
                (() => {
                  const maxVal = Math.max(...chart.data.map(d => Number(d.value) || 0), 0);
                  const totalVal = chart.data.reduce((sum, d) => sum + (Number(d.value) || 0), 0);

                  if (chartView === "cards") {
                    return (
                      <div className="cardsGrid" style={{ maxHeight: "420px", overflowY: "auto", padding: "4px 2px" }}>
                        {chart.data.map((item, idx) => {
                          const val = Number(item.value) || 0;
                          const pct = totalVal > 0 ? ((val / totalVal) * 100).toFixed(1) : "0";
                          const barPct = maxVal > 0 ? (val / maxVal) * 100 : 0;
                          return (
                            <div className="metricCardItem" key={idx}>
                              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                                <span className={`rankBadge ${idx === 0 ? "gold" : idx === 1 ? "silver" : idx === 2 ? "bronze" : ""}`}>
                                  {idx === 0 ? "🥇" : idx === 1 ? "🥈" : idx === 2 ? "🥉" : `#${idx + 1}`}
                                </span>
                                <small style={{ color: "#64748b", fontWeight: 700 }}>{pct}%</small>
                              </div>
                              <div className="metricCardTitle" title={item.label}>{item.label}</div>
                              <div className="metricCardVal">{val.toLocaleString()}</div>
                              <div className="barTrackModern">
                                <div className={`barFillModern ${idx === 0 ? "topItem" : ""}`} style={{ width: `${barPct}%` }} />
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    );
                  }

                  return (
                    <div className="rankedBarList" style={{ maxHeight: "420px", overflowY: "auto" }}>
                      {chart.data.map((item, idx) => {
                        const val = Number(item.value) || 0;
                        const pct = maxVal > 0 ? (val / maxVal) * 100 : 0;
                        const share = totalVal > 0 ? ` (${((val / totalVal) * 100).toFixed(0)}%)` : "";
                        return (
                          <div className="rankedBarItem" key={idx}>
                            <span className={`rankBadge ${idx === 0 ? "gold" : idx === 1 ? "silver" : idx === 2 ? "bronze" : ""}`}>
                              {idx === 0 ? "🥇" : idx === 1 ? "🥈" : idx === 2 ? "🥉" : `#${idx + 1}`}
                            </span>
                            <div className="barLabel" title={item.label}>{item.label}</div>
                            <div className="barTrackModern">
                              <div className={`barFillModern ${idx === 0 ? "topItem" : ""}`} style={{ width: `${pct}%` }} />
                            </div>
                            <div className="barValueModern">
                              <b>{val.toLocaleString()}</b>
                              <small>{share}</small>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  );
                })()
              ) : (
                <div className="info">No chart data available for this query.</div>
              )}
            </div>

            <div className="card" style={{ margin: 0 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "16px" }}>
                <h3 style={{ margin: 0 }}>📋 Result Table</h3>
                <span className="tag">{table?.rows?.length || 0} rows displayed</span>
              </div>
              {table?.rows?.length ? (
                <div className="tableWrap" style={{ maxHeight: "420px" }}>
                  <table>
                    <thead>
                      <tr>
                        {table.columns.map(c => <th key={c}>{c}</th>)}
                      </tr>
                    </thead>
                    <tbody>
                      {table.rows.map((row, i) => (
                        <tr key={i}>
                          {table.columns.map(c => <td key={c}>{String(row[c] ?? "")}</td>)}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <div className="info">No matching rows returned.</div>
              )}
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}

/* ==============================================================================
   ANALYSIS PAGE
   ============================================================================== */

function AnalysisPage({ data }) {
  const a = data.analysis || {};
  const q = data.quality || {};
  const issues = q.business_rule_issues || [];
  const parseIssues = q.parse_issues || [];
  const sensitive = q.sensitive_findings || [];
  const outliers = q.outliers || {};
  const numeric = a.numeric || [];
  const ordinal = a.ordinal || [];
  const categorical = a.categorical || [];
  const multiSelect = a.multi_select || [];
  const dates = a.dates || [];
  const missing = a.missing || [];
  const ruleSummary = q.business_rule_summary || {};
  const overview = a.overview || {};

  return (
    <div>
      <section className="analysisHero">
        <div className="eyebrow">STEP 3 · DEEP DATA ANALYSIS</div>
        <h1>Statistical Overview & Data Health</h1>
        <p>Evidence-based audit of data types, distributions, missingness, relationships, outliers and privacy signals.</p>
      </section>

      <section className="kpis">
        <Kpi label="Rows" value={overview.rows} />
        <Kpi label="Columns" value={overview.columns} />
        <Kpi label="Numeric Measures" value={overview.numeric_columns} />
        <Kpi label="Quality Score" value={a.quality_score} suffix="/100" />
      </section>

      <section className="card">
        <h2>Dataset Overview</h2>
        <div className="overviewGrid">
          <Metric title="Total Records" value={overview.rows} />
          <Metric title="Total Columns" value={overview.columns} />
          <Metric title="Numeric Measures" value={overview.numeric_columns} />
          <Metric title="Ordinal / Rating Fields" value={overview.ordinal_columns} />
          <Metric title="Category Fields" value={overview.categorical_columns} />
          <Metric title="Multi-select Fields" value={overview.multi_select_columns} />
          <Metric title="Date Fields" value={overview.date_columns} />
          <Metric title="Missing Cells" value={overview.missing_cells ?? overview.total_missing} />
          <Metric title="Rows With Missing Data" value={overview.missing_rows} />
          <Metric title="Fully Empty Columns" value={overview.fully_empty_columns} />
          <Metric title="Duplicate Rows" value={q.duplicates_removed} />
          <Metric title="Outlier Columns" value={Object.keys(outliers).length} />
        </div>
        <p className="muted">Missing cells and rows containing missing data are separate measures. Empty columns: {(overview.empty_column_names || []).join(", ") || "None"}.</p>
        <details className="qualityMethod">
          <summary>How is the quality score calculated?</summary>
          <p>{a.quality_score_method?.formula || "Score methodology unavailable."}</p>
          <div className="overviewGrid">
            {Object.entries(a.quality_score_method?.dimensions || {}).map(([name, value]) => <Metric key={name} title={name.replaceAll("_", " ")} value={`${value}%`} />)}
          </div>
          <p className="muted">{a.quality_score_method?.warning || a.quality_score_method?.limitations || ""}</p>
        </details>
      </section>

      <section className="card">
        <h2>📊 Numeric Analysis</h2>
        {numeric.length ? (
          <>
          <div className="tableWrap"><table><thead><tr><th>Column</th><th>Count</th><th>Min</th><th>Average</th><th>Median</th><th>Max</th><th>Std Dev</th></tr></thead><tbody>
            {numeric.map((n) => <tr key={n.column}><td><b>{n.column}</b></td><td>{n.count}</td><td>{n.min}</td><td>{n.mean}</td><td>{n.median}</td><td>{n.max}</td><td>{n.std}</td></tr>)}
          </tbody></table></div>
        {numeric.filter(n=>n.histogram?.length).map(n=><React.Fragment key={n.column}>
          <Chart chart={{chart_type:"histogram",title:`Histogram — ${n.column}`,series_key:"value",denominator:n.count,denominator_label:"valid values",explanation:"Histogram of the observed numeric measure. Bin intervals are calculated from the uploaded values.",data:n.histogram}} />
          {n.boxplot ? <Chart chart={{chart_type:"boxplot",title:`Five-number summary — ${n.column}`,boxplot:n.boxplot,explanation:"The box shows the middle 50% of observations (Q1 to Q3); the center line is the median and whiskers show the observed minimum and maximum."}} /> : null}
        </React.Fragment>)}
          </>
        ) : <Empty text="No non-empty continuous numeric measures were detected." />}
      </section>

      {ordinal.length ? <section className="card">
        <h2>⭐ Ordinal Ratings & Likert Scales</h2>
        {ordinal.map((n) => <div className="analysisBlock" key={n.column}>
          <h3>{n.column} <span className="rolePill">Ordinal rating</span></h3>
          <p className="muted">Count: {n.count} · Range: {n.min}–{n.max} · Mean: {n.mean} · Median: {n.median}</p>
          <Chart chart={{chart_type:"bar",title:`Rating distribution — ${n.column}`,series_key:"value",denominator:n.count,denominator_label:"valid ratings",explanation:"Counts for each ordered rating level. Confirm the survey scale labels before interpreting the numeric gaps.",data:(n.distribution || []).map(v=>({label:String(v.value),value:v.count,percent:v.percent}))}} />
          <p className="muted">Ratings are ordered categories. Confirm the scale labels before interpreting the numeric distance between levels.</p>
        </div>)}
      </section> : null}

      <section className="card">
        <h2>🏷️ Category Distributions</h2>
        {categorical.length ? categorical.map((c) => (
          <div className="analysisBlock" key={c.column}>
            <h3>{c.column} <span className="rolePill">{c.role}</span></h3>
            <Chart chart={{chart_type:c.top.length <= 5 ? "donut" : "bar",title:`${c.column} distribution`,series_key:"value",denominator:c.denominator,denominator_label:"non-empty records",explanation:`Top observed categories. Percentages use all ${c.denominator} non-empty records.`,data:c.top.map(v=>({label:v.value,value:v.count,percent:v.percent}))}} />
            <small className="muted">Percentages use {c.denominator} non-empty records.</small>
          </div>
        )) : <Empty text="No categorical fields were detected." />}
      </section>

      {multiSelect.length ? <section className="card">
        <h2>☑️ Multi-select Responses</h2>
        {multiSelect.map((m) => <div className="analysisBlock" key={m.column}>
          <h3>{m.column} <span className="rolePill">Multi-select</span></h3>
          <p className="muted">{m.respondents} respondents · {m.unique_combinations} raw combinations · {m.canonical_unique_combinations ?? m.unique_combinations} normalized combinations</p>
          <Chart chart={{chart_type:"bar",title:`Individual selections — ${m.column}`,series_key:"value",denominator:m.respondents,denominator_label:"respondents",explanation:"Each respondent contributes once to each selected option; percentages may add up to more than 100%.",data:(m.individual_options || []).slice(0,10).map(v=>({label:v.value,value:v.count,percent:v.percent_of_respondents}))}} />
          {(m.top_normalized_combinations || []).length ? <><h4>Normalized combinations (option order ignored)</h4><div className="miniBars">{m.top_normalized_combinations.slice(0,6).map(v => <div className="miniRow" key={v.value}><span>{v.value}</span><b>{v.count}</b><div className="miniTrack"><i style={{width: `${Math.min(100, v.percent)}%`}} /></div><small>{v.percent}%</small></div>)}</div></> : null}
          <h4>Individual options</h4>
          <div className="miniBars">{m.individual_options.map(v => <div className="miniRow" key={v.value}><span>{v.value}</span><b>{v.count}</b><div className="miniTrack"><i style={{width: `${Math.min(100, v.percent_of_respondents)}%`}} /></div><small>{v.percent_of_respondents}%</small></div>)}</div>
          <p className="muted">Each respondent is counted once per option. Percentages can sum above 100% because multiple selections are allowed.</p>
        </div>)}
      </section> : null}

      <section className="card">
        <h2>📅 Date & Time Intervals</h2>
        {dates.length ? dates.map((d) => <div className="dateBox" key={d.column}>
          <b>{d.column}</b><span>{d.min} → {d.max}</span><span>{d.unique_dates} unique dates</span>
          {d.peak_date ? <p className="warningText">Peak date: {d.peak_date_count} of {d.valid_dates} records ({d.peak_date_percent}%) on {d.peak_date}. Check for date concentration before trend analysis.</p> : null}
          {d.monthly_observations !== undefined ? <small>{d.monthly_observations} observed calendar months.</small> : null}
          {(d.unique_dates > 90 ? d.monthly_distribution : d.daily_distribution)?.length ? <Chart chart={{chart_type:(d.unique_dates > 90 ? d.monthly_distribution : d.daily_distribution).length >= 6 ? "line" : "bar",title:`${d.unique_dates > 90 ? "Monthly" : "Daily"} record distribution — ${d.column}`,series_key:"value",denominator:d.valid_dates,denominator_label:"valid dated records",explanation:d.unique_dates > 90 ? "Monthly aggregation is used to keep a long daily timeline readable. Counts describe record volume, not business demand by themselves." : "Records per observed date. This describes data capture volume, not business demand by itself.",data:(d.unique_dates > 90 ? d.monthly_distribution : d.daily_distribution).map(v=>({label:v.date,value:v.count,percent:v.percent}))}} /> : null}
        </div>) : <Empty text="No date field was detected." />}
      </section>

      <section className="card">
        <h2>🔗 Statistical Correlations</h2>
        {a.correlations?.length ? <div className="correlationGrid">{a.correlations.map((c) => <div className="correlation" key={c.x + c.y}><b>{c.x}</b><span>↔</span><b>{c.y}</b><strong>{c.correlation}</strong><small>{c.strength} relationship</small></div>)}</div> : <Empty text={a.correlation_status || "At least two suitable numeric measure fields are required for correlation analysis."} />}
      </section>

      <section className="card">
        <h2>⚠️ Missing Data Audit</h2>
        <div className="overviewGrid">
          <Metric title="Missing Cells" value={overview.missing_cells ?? overview.total_missing} />
          <Metric title="Rows With Missing Values" value={overview.missing_rows} />
          <Metric title="Fully Empty Columns" value={overview.fully_empty_columns} />
          <Metric title="Overall Missing Rate" value={`${overview.missing_pct ?? 0}%`} />
        </div>
        {missing.length ? missing.map((m) => <div className="issueRow" key={m.column}><b>{m.column}</b><span>{m.count} missing cells</span><span>{m.percent}% of rows</span>{m.fully_empty ? <strong>Fully empty</strong> : null}</div>) : <div className="success">✓ No missing values were detected in the analyzed dataset.</div>}
      </section>

      <section className="card">
        <h2>🚨 Business Rule & Logical Checks</h2>
        <p className="muted">Rules evaluated: {ruleSummary.rules_evaluated ?? "Not reported"} · Rule violations: {issues.length} · Parse issues: {parseIssues.length}</p>
        {ruleSummary.status === "no_applicable_rules_configured" ? <Empty text="No applicable business rules were configured for these fields. This does not mean that all business rules passed." /> : null}
        {issues.map((i, idx) => <div className="issueCard high" key={`rule-${idx}`}><b>{i.type}</b><span>{i.column || (i.columns || []).join(" ↔ ")}</span><p>{i.count} records — {i.rule}</p></div>)}
        {parseIssues.map((i, idx) => <div className="issueCard high" key={`parse-${idx}`}><b>Parse issue</b><span>{i.column}</span><p>{i.count} records — {i.rule}</p></div>)}
        {!issues.length && !parseIssues.length && ruleSummary.status !== "no_applicable_rules_configured" ? <div className="success">✓ No violations were found in the applicable checks that were evaluated.</div> : null}
      </section>

      {sensitive.length ? <section className="card"><h2>🔒 Privacy Signals</h2>{sensitive.map((x,i)=><div className="issueRow" key={i}><b>{x.column}</b><span>{x.type}</span><span>{x.action}</span></div>)}</section> : null}
    </div>
  );
}

/* ==============================================================================
   PATTERNS PAGE
   ============================================================================== */

function PatternPage({ data }) {
  const p = data.patterns || {};
  const patterns = p.patterns || [];
  const charts = p.charts || [];
  return (
    <div>
      <section className="patternHero"><div className="eyebrow">STEP 4 · IDENTIFY PATTERNS</div><h1>What keeps happening in your data?</h1><p>The system converts raw numbers into understandable patterns and actionable takeaways.</p></section>
      <section className="card"><h2>Patterns Found: {p.pattern_count || 0}</h2><p className="muted">Every pattern includes the finding, meaning, strength and evidence. Findings are calculated from the uploaded dataset.</p>
        {p.insights?.length ? <ul className="insightList">{p.insights.slice(0, 8).map((x, i) => <li key={i}>{x}</li>)}</ul> : null}
      </section>
      {patterns.length ? <div className="patternGrid">{patterns.map((x, i) => <PatternCard key={i} pattern={x} />)}</div> : <section className="card empty"><h2>No strong pattern found</h2><p>There is not enough repeated evidence to claim a strong pattern.</p></section>}
      {charts.length ? <section className="visualSection">
        <div className="visualHeader">
          <div>
            <div className="eyebrow">VISUAL EVIDENCE</div>
            <h2>Understand the data in 10 seconds</h2>
            <p>Charts are selected from the field type and analytical purpose. Each percentage states its denominator; multi-select percentages may exceed 100% in total.</p>
          </div>
          <div className="legend"><span className="legendBox" /> More records</div>
        </div>
        <div className="chartGrid">{charts.map((x, i) => <Chart key={i} chart={x} />)}</div>
      </section> : null}
    </div>
  );
}

function ForecastPage({ data }) {
  const f = data?.forecast || {};
  const points = f.forecast || [];
  const max = Math.max(1, ...points.map(x => Number(x.predicted_demand) || 0));
  return (
    <div>
      <section className="patternHero"><div className="eyebrow">FORECASTING & MACHINE LEARNING</div><h1>What could happen next?</h1><p>Forecasts are generated from monthly historical observations and evaluated with a time-ordered validation split.</p></section>
      {!f.available ? <section className="card empty"><h2>Forecast is not available for this dataset</h2><p>{f.message || f.reason || "A usable date field and sufficient monthly history are required."}</p><p className="muted">{f.explanation || "Add a transaction/event date and a numeric demand, quantity, order or revenue field. With no explicit target, the system may use monthly record counts only when enough dated records exist."}</p></section> : (
        <>
          <section className="card"><h2>Forecast setup</h2><p><b>Target:</b> {f.target_label || f.target_column} · <b>Date:</b> {f.date_column} · <b>Frequency:</b> Monthly · <b>History:</b> {f.historical_months} months</p>
            {f.mode === "proxy_record_count" ? <p className="warningText">Record-count proxy: this estimates monthly admission/record volume only. It is not a patient-level clinical prediction, outcome forecast, revenue forecast or unit-demand forecast.</p> : null}
            <div className="kpis"><Kpi label="Selected model" value={f.model_selected} /><Kpi label="Validation MAE" value={f.validation_mae} /><Kpi label="Validation RMSE" value={f.validation_rmse} /><Kpi label="Projected change (scenario)" value={f.expected_change_percent} suffix="%" /></div>
            <p className="muted">Baseline last-value MAE: {f.baseline_last_value_mae ?? "—"} · Model beats baseline: {f.model_beats_baseline ? "Yes" : "No"} · Validation observations: {f.validation_observations ?? "—"}</p>
            {!f.model_beats_baseline ? <p className="warningText">Low-confidence baseline scenario: the selected model does not outperform the last-value baseline. Treat the projected change as a scenario for planning, not as a confirmed expected business change.</p> : null}
            {f.validation_note ? <p className="warningText">{f.validation_note}</p> : null}
            <p className="muted">Forecasts are estimates, not guarantees or 100% accurate predictions. Actual outcomes may differ because of data quality, changing patterns, model assumptions and external factors.</p>
          </section>
          <section className="card"><h2>Next {points.length} months forecast</h2>
            <Chart chart={{chart_type:"line",title:"Forecasted monthly record volume",series_key:"value",explanation:"Hover over each point to see the month and forecast value. This forecast uses the selected model shown above.",data:points.map(x=>({label:x.period,value:Number(x.predicted_demand)||0}))}} />
            <div className="tableWrap"><table><thead><tr><th>Month</th><th>Forecast value</th></tr></thead><tbody>{points.map((x,i)=><tr key={x.period || i}><td>{x.period}</td><td>{Number(x.predicted_demand).toLocaleString(undefined,{maximumFractionDigits:2})}</td></tr>)}</tbody></table></div>
            <p><b>Expected direction:</b> {f.direction} · <b>Historical average:</b> {f.historical_average} · <b>Forecast average:</b> {f.forecast_average}</p>
            <p className="muted">{f.limitations}</p>
            <section className="recommendationPanel"><h3>Future recommendations</h3><ul>
              <li>Compare each future month's actual value with its forecast and review forecast errors.</li>
              <li>Investigate unusual spikes or drops in the historical series before making operational decisions.</li>
              <li>Collect additional consistent observations and retrain the model when new data becomes available.</li>
            </ul><p className="muted">These are general monitoring recommendations; validate them against the dataset's business context before acting.</p></section>
          </section>
        </>
      )}
    </div>
  );
}

function PatternCard({ pattern }) {
  return <section className="patternCard"><div className="cardTop"><span className="tag">{pattern.type || "pattern"}</span><span className="strength">{pattern.strength || "Measured"}</span></div><h2>{pattern.title || pattern.finding}</h2><div className="found"><b>What we found</b><p>{pattern.finding}</p></div><div className="meaning"><b>What this means</b><p>{pattern.simple_explanation}</p></div><div className="evidence"><b>Evidence:</b> {pattern.evidence}</div></section>;
}

function Chart({ chart }) {
  const values = chart.data || [];
  const key = chart.series_key || "value";
  const numeric = values.map((v) => Number(v[key]) || 0);
  const total = Number(chart.denominator) || numeric.reduce((a, b) => a + b, 0);
  const max = Math.max(...numeric, 1);
  const top = values.length ? values.reduce((a, b) => (Number(a[key]) >= Number(b[key]) ? a : b)) : null;
  const palette = ["#2563eb", "#06b6d4", "#8b5cf6", "#10b981", "#f59e0b", "#ef4444", "#64748b", "#ec4899"];

  if (chart.chart_type === "scatter") {
    const xs = values.map((v) => Number(v.x) || 0);
    const ys = values.map((v) => Number(v.y) || 0);
    const xMin = Math.min(...xs), xMax = Math.max(...xs);
    const yMin = Math.min(...ys), yMax = Math.max(...ys);
    return <div className="chartBox">
      <div className="chartTitleRow"><div><span className="chartIcon">🔗</span><h3>{chart.title}</h3></div><span className="chartType">Scatter</span></div>
      <p className="chartExplain">{chart.explanation}</p>
      <svg className="chartSvg" viewBox="0 0 640 300" role="img" aria-label={chart.title}>
        <line x1="54" y1="18" x2="54" y2="252" stroke="#94a3b8"/><line x1="54" y1="252" x2="620" y2="252" stroke="#94a3b8"/>
        {values.slice(0,300).map((v,i)=><circle key={i} cx={54+((Number(v.x)-xMin)/Math.max(xMax-xMin,1e-9))*550} cy={252-((Number(v.y)-yMin)/Math.max(yMax-yMin,1e-9))*220} r="3.5" fill="#2563eb" opacity=".65"><title>{`${chart.x_column}: ${v.x}, ${chart.y_column}: ${v.y}`}</title></circle>)}
        <text x="330" y="288" textAnchor="middle" fill="currentColor" fontSize="12">{chart.x_column}</text>
        <text x="12" y="16" fill="currentColor" fontSize="12">{chart.y_column}</text>
      </svg>
    </div>;
  }

  if (chart.chart_type === "boxplot" && chart.boxplot) {
    const b = chart.boxplot;
    const range = Math.max(Number(b.max) - Number(b.min), 1e-9);
    const x = value => 48 + ((Number(value) - Number(b.min)) / range) * 540;
    return <div className="chartBox">
      <div className="chartTitleRow"><div><span className="chartIcon">📦</span><h3>{chart.title}</h3></div><span className="chartType">Box plot</span></div>
      <p className="chartExplain">{chart.explanation}</p>
      <svg className="chartSvg" viewBox="0 0 640 180" role="img" aria-label={chart.title}>
        <line x1="48" y1="90" x2="588" y2="90" stroke="#64748b" strokeWidth="2"><title>Observed range: {Number(b.min).toLocaleString()} to {Number(b.max).toLocaleString()}</title></line>
        <line x1={x(b.min)} y1="68" x2={x(b.min)} y2="112" stroke="#64748b" strokeWidth="2"><title>Minimum: {Number(b.min).toLocaleString()}</title></line>
        <line x1={x(b.max)} y1="68" x2={x(b.max)} y2="112" stroke="#64748b" strokeWidth="2"><title>Maximum: {Number(b.max).toLocaleString()}</title></line>
        <line x1={x(b.min)} y1="90" x2={x(b.q1)} y2="90" stroke="#64748b" strokeWidth="3"><title>Minimum to Q1</title></line>
        <line x1={x(b.q3)} y1="90" x2={x(b.max)} y2="90" stroke="#64748b" strokeWidth="3"><title>Q3 to maximum</title></line>
        <rect x={x(b.q1)} y="54" width={Math.max(2,x(b.q3)-x(b.q1))} height="72" rx="8" fill="#dbeafe" stroke="#2563eb" strokeWidth="2"><title>{`Interquartile range: Q1 ${Number(b.q1).toLocaleString()} to Q3 ${Number(b.q3).toLocaleString()}`}</title></rect>
        <line x1={x(b.median)} y1="54" x2={x(b.median)} y2="126" stroke="#1d4ed8" strokeWidth="4"><title>Median: {Number(b.median).toLocaleString()}</title></line>
      </svg>
      <div className="boxplotSummary">{[["Min",b.min],["Q1",b.q1],["Median",b.median],["Q3",b.q3],["Max",b.max]].map(([label,value])=><div key={label} title={`${label}: ${Number(value).toLocaleString()}`}><small>{label}</small><b>{Number(value).toLocaleString()}</b></div>)}</div>
    </div>;
  }

  if (chart.chart_type === "donut" && values.length <= 8) {
    let cursor = 0;
    const stops = values.map((v,i) => {
      const pct = total ? (Number(v[key]) || 0) / total * 100 : 0;
      const start = cursor; cursor += pct;
      return `${palette[i % palette.length]} ${start}% ${cursor}%`;
    }).join(", ");
    return <div className="chartBox">
      <div className="chartTitleRow"><div><span className="chartIcon">🍩</span><h3>{chart.title}</h3></div><span className="chartType">Donut</span></div>
      <p className="chartExplain">{chart.explanation}</p>
      <div className="donutLayout"><div className="donutChart" style={{background: `conic-gradient(${stops})`}}><div className="donutHole"><b>{total.toLocaleString()}</b><small>{chart.denominator_label || "records"}</small></div></div>
        <div className="donutLegend">{values.map((v,i)=><div key={i} title={`${v.label}: ${Number(v[key]).toLocaleString()} (${Number(v.percent ?? ((Number(v[key])/Math.max(total,1))*100)).toFixed(1)}%)`}><i style={{background:palette[i%palette.length]}}/><span>{v.label}</span><b>{Number(v[key]).toLocaleString()}</b><small>{Number(v.percent ?? ((Number(v[key])/Math.max(total,1))*100)).toFixed(1)}%</small></div>)}</div>
      </div>
    </div>;
  }

  if (chart.chart_type === "line") {
    const pts = values.map((v,i)=>({x:50+(i/Math.max(values.length-1,1))*540,y:240-((Number(v[key])||0)/max)*200,label:v.label,value:Number(v[key])||0}));
    const poly = pts.map(p=>`${p.x},${p.y}`).join(" ");
    return <div className="chartBox">
      <div className="chartTitleRow"><div><span className="chartIcon">📈</span><h3>{chart.title}</h3></div><span className="chartType">Trend</span></div>
      <p className="chartExplain">{chart.explanation}</p>
      <svg className="chartSvg" viewBox="0 0 640 300" role="img" aria-label={chart.title}>
        <line x1="48" y1="250" x2="610" y2="250" stroke="#94a3b8"/>
        <polyline points={poly} fill="none" stroke="#2563eb" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round"/>
        {pts.map((p,i)=><g key={i}><circle cx={p.x} cy={p.y} r="5" fill="#2563eb" tabIndex="0"><title>{`${p.label}: ${p.value.toLocaleString()}`}</title></circle>{(i===0 || i===pts.length-1 || i % Math.max(1,Math.ceil(pts.length/6))===0) ? <text x={p.x} y="274" textAnchor="middle" fontSize="10" fill="currentColor">{String(p.label).length>10 ? String(p.label).slice(0,10) : p.label}</text> : null}</g>)}
      </svg>
    </div>;
  }

  return <div className="chartBox">
    <div className="chartTitleRow"><div><span className="chartIcon">{chart.chart_type === "histogram" ? "📶" : "📊"}</span><h3>{chart.title}</h3></div><span className="chartType">{chart.chart_type === "histogram" ? "Histogram" : "Bar comparison"}</span></div>
    <p className="chartExplain">{chart.explanation}</p>
    <div className="simpleBars">
      {values.slice(0,10).map((v,i)=>{
        const value=Number(v[key])||0;
        const pct=Number.isFinite(Number(v.percent)) ? Number(v.percent) : (total ? value/total*100 : 0);
        return <div className="simpleBarRow" key={i} title={`${v.label}: ${value.toLocaleString()} (${pct.toFixed(1)}%)`}>
          <div className="simpleBarLabel" title={v.label}>{v.label}</div>
          <div className="simpleBarTrack" aria-label={`${v.label}: ${value}`}><div className="simpleBarFill" style={{width:`${Math.max(value?1:0,value/max*100)}%`,background:palette[i%palette.length]}} /></div>
          <div className="simpleBarValue"><b>{value.toLocaleString()}</b><small>{pct.toFixed(1)}%</small></div>
        </div>;
      })}
    </div>
    {chart.denominator ? <small className="muted">Percentages use {Number(chart.denominator).toLocaleString()} {chart.denominator_label || "records"} as the denominator.</small> : null}
    {top ? <div className="chartTakeaway"><span>💡</span><div><b>What should you understand?</b><br/><b>{top.label}</b> has the highest count with <b>{Number(top[key]).toLocaleString()}</b> records.</div></div> : null}
  </div>;
}

/* ==============================================================================
   CLEAN DATA PREVIEW PAGE
   ============================================================================== */

function PreviewPage({ data, downloadClean, downloadReport, downloadingClean, downloadingReport }) {
  const [imputation, setImputation] = useState("preserve");
  const rows = data.preview || [];
  const cols = Object.keys(data.roles || {});
  return (
    <div>
      <section className="hero">
        <div className="eyebrow">CLEAN DATA</div>
        <h1>Cleaned Dataset Preview</h1>
        <p>These are the first cleaned records produced by the data intelligence engine (processed 100% in-memory).</p>
        <div style={{ display: "flex", gap: "12px", flexWrap: "wrap", alignItems: "center", marginTop: "12px" }}>
          <label className="cleaningMode">Missing-value handling
            <select value={imputation} onChange={(e) => setImputation(e.target.value)}>
              <option value="preserve">Preserve missing values (recommended)</option>
              <option value="median_mode">Fill numeric median + category mode (opt-in; not for clinical use)</option>
            </select>
          </label>
          <button
            className="primary"
            onClick={() => downloadClean(imputation)}
            disabled={downloadingClean}
            style={{ margin: 0, padding: "12px 22px", background: "#059669" }}
          >
            {downloadingClean ? "Downloading..." : "📥 DOWNLOAD CLEAN CSV"}
          </button>
          <button
            className="secondary"
            onClick={downloadReport}
            disabled={downloadingReport}
            style={{ margin: 0, padding: "12px 20px" }}
          >
            {downloadingReport ? "Generating..." : "📄 DOWNLOAD AI REPORT (.TXT)"}
          </button>
        </div>
      </section>
      <section className="card">
        <h2>Cleaning actions & data integrity</h2>
        <div className="overviewGrid">
          <Metric title="Original rows" value={data.quality?.original_rows} />
          <Metric title="Cleaned rows" value={data.quality?.cleaned_rows} />
          <Metric title="Exact duplicates removed" value={data.quality?.duplicates_removed} />
          <Metric title="Missing values preserved" value={data.quality?.missing_after} />
        </div>
        <p className="muted">The engine standardizes whitespace and null markers, parses supported dates and numeric fields, and removes exact duplicate rows. Missing clinical, financial or other measured values are preserved by default. Median/mode imputation is optional, can change statistical meaning, and should not be used for clinical decision-making without expert review.</p>
        {(data.cleaning_report || []).filter(x => (x.actions || []).length).slice(0, 30).map(x => <div className="issueRow" key={x.column}><b>{x.column}</b><span>{x.role}</span><span>{x.actions.join(" · ")}</span></div>)}
        {data.quality?.parse_issues?.length ? <div className="warningText">Unparseable values were retained as missing and listed in the data quality audit. Check these before using the cleaned export.</div> : null}
      </section>
      <section className="card">
        <div className="tableWrap">
          <table>
            <thead>
              <tr>{cols.map((c) => <th key={c}>{c}</th>)}</tr>
            </thead>
            <tbody>
              {rows.map((r, i) => (
                <tr key={i}>{cols.map((c) => <td key={c}>{String(r[c] ?? "")}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

/* ==============================================================================
   SHARED HELPER COMPONENTS
   ============================================================================== */

function NoDataPlaceholder({ title, description, onGoDashboard, onLoadSample, sampleLabel, busy }) {
  return (
    <div style={{ padding: "30px 0" }}>
      <section className="card" style={{ textAlign: "center", padding: "48px 24px", maxWidth: "680px", margin: "30px auto" }}>
        <div style={{ fontSize: "44px", marginBottom: "12px" }}>📊</div>
        <h2 style={{ fontSize: "22px", margin: "0 0 10px" }}>No Dataset Loaded for {title}</h2>
        <p style={{ color: "#667085", fontSize: "14px", lineHeight: "1.6", maxWidth: "520px", margin: "0 auto 24px" }}>
          {description}
        </p>
        <div style={{ display: "flex", gap: "12px", justifyContent: "center", flexWrap: "wrap" }}>
          <button className="primary" disabled={busy} onClick={onLoadSample} style={{ margin: 0, padding: "12px 20px" }}>
            {busy ? "Loading..." : (sampleLabel || "⚡ Load Sample Dataset")}
          </button>
          <button className="secondary" onClick={onGoDashboard} style={{ margin: 0, padding: "12px 20px" }}>
            📁 Upload Your File on Dashboard
          </button>
        </div>
      </section>
    </div>
  );
}

function Metric({ title, value }) { return <div className="metric"><small>{title}</small><strong>{value ?? 0}</strong></div>; }
function Kpi({ label, value, suffix = "" }) { return <div className="kpi"><small>{label}</small><strong>{typeof value === "number" ? value.toLocaleString() : (value || 0)}{suffix}</strong></div>; }
function Empty({ text }) { return <div className="info">{text}</div>; }

const rootElement = document.getElementById("root");
if (!rootElement) throw new Error("Root element #root was not found in index.html.");
createRoot(rootElement).render(<AppErrorBoundary><App /></AppErrorBoundary>);
