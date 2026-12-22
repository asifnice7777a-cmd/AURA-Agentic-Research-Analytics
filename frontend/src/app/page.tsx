"use client";

import { useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { AnimatePresence, motion } from "framer-motion";
import {
  ArrowLeft,
  ArrowRight,
  BarChart3,
  Bell,
  Check,
  ChevronDown,
  ChevronRight,
  Crown,
  DollarSign,
  FileText,
  FolderOpen,
  History,
  Home as HomeIcon,
  Image as ImageIcon,
  LogOut,
  Menu,
  MessageSquarePlus,
  PanelLeftClose,
  PanelLeftOpen,
  Paperclip,
  Search,
  Settings,
  ShoppingCart,
  Sparkles,
  TrendingUp,
  User,
  Wallet,
  Trash2,
  X,
} from "lucide-react";

type Mode = "research" | "data_analysis" | "combined";
type Chart = { name: string; url: string };
type KpiItem = {
  label: string;
  value: string;
  delta?: string;
  positive?: boolean;
};
type Message = {
  id: number;
  role: "user" | "assistant";
  content: string;
  timestamp: string;
  reportTitle?: string;
  reportSubtitle?: string;
  kpis?: KpiItem[];
  insights?: string[];
  charts?: Chart[];
  error?: boolean;
};

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";

const agents: {
  id: Mode;
  label: string;
  subtitle: string;
  icon: typeof Search;
}[] = [
  {
    id: "research",
    label: "Research Agent",
    subtitle: "Explore & Discover",
    icon: Search,
  },
  {
    id: "data_analysis",
    label: "Data Scientist",
    subtitle: "Analyze & Visualize",
    icon: BarChart3,
  },
  {
    id: "combined",
    label: "Report Agent",
    subtitle: "Generate Reports",
    icon: FileText,
  },
];

const examplePrompts = [
  {
    icon: BarChart3,
    mode: "data_analysis" as Mode,
    title: "Analyze a sales dataset and create visualizations",
    prompt:
      "Analyze a sample sales dataset, calculate total revenue and monthly sales trends, and generate a bar chart.",
  },
  {
    icon: Search,
    mode: "research" as Mode,
    title: "Research latest AI trends in 2026",
    prompt:
      "Research the latest developments in artificial intelligence and summarize the key findings.",
  },
  {
    icon: FileText,
    mode: "combined" as Mode,
    title: "Generate a detailed business report",
    prompt:
      "Investigate the key factors, compare available evidence, and generate a comprehensive business report.",
  },
];

/* Crisp Neon AURA 'A' Emblem Matching Reference Design */
function AuraLogo({
  size = 46,
  className = "",
}: {
  size?: number;
  className?: string;
}) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 80 80"
      fill="none"
      className={className}
    >
      <defs>
        <linearGradient
          id="auraRefGrad"
          x1="14"
          y1="10"
          x2="66"
          y2="70"
          gradientUnits="userSpaceOnUse"
        >
          <stop offset="0%" stopColor="#38bdf8" />
          <stop offset="50%" stopColor="#6366f1" />
          <stop offset="100%" stopColor="#c084fc" />
        </linearGradient>
        <filter id="auraGlowFilter" x="-30%" y="-30%" width="160%" height="160%">
          <feGaussianBlur stdDeviation="2.6" result="blur" />
          <feMerge>
            <feMergeNode in="blur" />
            <feMergeNode in="SourceGraphic" />
          </feMerge>
        </filter>
      </defs>

      {/* Outer AURA 'A' silhouette with inner negative space */}
      <path
        fillRule="evenodd"
        clipRule="evenodd"
        d="M35.4 12C37.5 8.3 42.5 8.3 44.6 12L67.8 54.5C69.8 58.2 67.1 62.8 62.9 62.8H55.6C53.4 62.8 51.4 61.6 50.4 59.6L46.8 52.2H33.2L29.6 59.6C28.6 61.6 26.6 62.8 24.4 62.8H17.1C12.9 62.8 10.2 58.2 12.2 54.5L35.4 12ZM40 24.5L35.4 43.2H44.6L40 24.5Z"
        fill="url(#auraRefGrad)"
        filter="url(#auraGlowFilter)"
      />
      {/* Bright cyan highlight edge on left leg */}
      <path
        d="M36.2 13.6C37.8 10.7 41.2 10.6 42.9 13.2L21.5 55.2C20.2 57.7 21.8 60.8 24.5 61.2H17.4C14.3 61.2 12.4 57.8 13.9 55.1L36.2 13.6Z"
        fill="#bae6fd"
        fillOpacity="0.65"
      />
    </svg>
  );
}

/* Glowing Plasma Rings & Sparkles Around Center Orb */
function OrbPlasmaRings() {
  return (
    <svg className="cosmic-rings-svg" viewBox="0 0 360 176" fill="none">
      <defs>
        <linearGradient
          id="plasmaGrad1"
          x1="20"
          y1="125"
          x2="340"
          y2="50"
          gradientUnits="userSpaceOnUse"
        >
          <stop offset="0%" stopColor="#c084fc" stopOpacity="0.95" />
          <stop offset="48%" stopColor="#38bdf8" stopOpacity="1" />
          <stop offset="100%" stopColor="#818cf8" stopOpacity="0.95" />
        </linearGradient>
        <linearGradient
          id="plasmaGrad2"
          x1="45"
          y1="115"
          x2="315"
          y2="60"
          gradientUnits="userSpaceOnUse"
        >
          <stop offset="0%" stopColor="#a855f7" stopOpacity="0.8" />
          <stop offset="55%" stopColor="#7dd3fc" stopOpacity="1" />
          <stop offset="100%" stopColor="#6366f1" stopOpacity="0.8" />
        </linearGradient>
      </defs>

      <ellipse
        cx="180"
        cy="88"
        rx="152"
        ry="38"
        transform="rotate(-13 180 88)"
        stroke="url(#plasmaGrad1)"
        strokeWidth="2.5"
      />
      <ellipse
        cx="180"
        cy="91"
        rx="124"
        ry="29"
        transform="rotate(-13 180 91)"
        stroke="url(#plasmaGrad2)"
        strokeWidth="1.6"
        strokeDasharray="205 50"
      />
      <circle cx="44" cy="114" r="3" fill="#d8b4fe" />
      <circle cx="314" cy="62" r="2.8" fill="#38bdf8" />
      <circle cx="266" cy="118" r="2.2" fill="#818cf8" />
      <circle cx="94" cy="54" r="2.2" fill="#7dd3fc" />
    </svg>
  );
}

function getKpiIcon(index: number) {
  switch (index) {
    case 0:
      return <DollarSign size={14} />;
    case 1:
      return <ShoppingCart size={14} />;
    case 2:
      return <Wallet size={14} />;
    default:
      return <TrendingUp size={14} />;
  }
}

type UploadedFile = {
  id: string;
  filename: string;
  type: "pdf" | "csv" | "xlsx";
  status: string;
  size: number;
  chunks: number;
  pages: number;
};

export default function Home() {
  const [prompt, setPrompt] = useState("");
  const [mode, setMode] = useState<Mode>("data_analysis");
  const [messages, setMessages] = useState<Message[]>([]);
  const [running, setRunning] = useState(false);
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [showProCard, setShowProCard] = useState(true);
  const [activeNav, setActiveNav] = useState("Home");

  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [uploadedFiles, setUploadedFiles] = useState<UploadedFile[]>([]);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState("");

  const hasConversation = messages.length > 0;

  useEffect(() => {
    void refreshUploadedFiles();
  }, []);
  const selectedAgent = agents.find((a) => a.id === mode) ?? agents[0];

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, running]);

  function getCurrentTime() {
    return new Date().toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function resolveChartUrl(url: string) {
    if (!url) return "";
    return url.startsWith("http") ? url : `${API_BASE}${url}`;
  }

  async function handleSend(customPrompt?: string, customMode?: Mode) {
    const query = (customPrompt ?? prompt).trim();
    const activeMode = customMode ?? mode;
    if (!query || running) return;

    if (customMode) setMode(customMode);

    const userMsg: Message = {
      id: Date.now(),
      role: "user",
      content: query,
      timestamp: getCurrentTime(),
    };

    setMessages((prev) => [...prev, userMsg]);
    setPrompt("");
    setRunning(true);
    setDropdownOpen(false);

    try {
      const response = await fetch(`${API_BASE}/api/runs`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, mode: activeMode }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Workflow execution failed.");
      }

      const agentLabel =
        agents.find((a) => a.id === activeMode)?.label ?? "AURA";

      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          role: "assistant",
          content: data.result || "Workflow completed without a result.",
          timestamp: getCurrentTime(),
          reportTitle: data.report_title || `${agentLabel} Report`,
          reportSubtitle:
            data.report_subtitle ||
            "Comprehensive analysis with insights and visualizations",
          kpis: Array.isArray(data.kpis) ? data.kpis : [],
          insights: Array.isArray(data.insights) ? data.insights : [],
          charts: Array.isArray(data.charts) ? data.charts : [],
        },
      ]);
    } catch (err) {
      const errMsg =
        err instanceof Error
          ? err.message
          : "Unable to connect to AURA API. Check that the backend is running.";
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + 1,
          role: "assistant",
          content: errMsg,
          timestamp: getCurrentTime(),
          error: true,
        },
      ]);
    } finally {
      setRunning(false);
    }
  }

  function handleNewChat() {
    if (running) return;
    setMessages([]);
    setPrompt("");
    setActiveNav("Home");
    setTimeout(() => inputRef.current?.focus(), 50);
  }

  async function refreshUploadedFiles() {
    try {
      const response = await fetch(`${API_BASE}/api/files`);
      if (!response.ok) throw new Error("Could not load uploaded files.");
      const data = await response.json();
      setUploadedFiles(data.files || []);
    } catch (error) {
      console.error("AURA file list error:", error);
    }
  }

  async function handleFileUpload(files: File[]) {
    setUploading(true);
    setUploadError("");

    try {
      for (const file of files) {
        const formData = new FormData();
        formData.append("file", file);

        const response = await fetch(`${API_BASE}/api/files/upload`, {
          method: "POST",
          body: formData,
        });

        const data = await response.json();

        if (!response.ok) {
          throw new Error(data.detail || `Upload failed: ${file.name}`);
        }
      }

      await refreshUploadedFiles();
      setActiveNav("Files");
    } catch (error) {
      setUploadError(
        error instanceof Error ? error.message : "File upload failed."
      );
      await refreshUploadedFiles();
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  }

  async function handleDeleteFile(fileId: string) {
    setUploadError("");

    try {
      const response = await fetch(`${API_BASE}/api/files/${fileId}`, {
        method: "DELETE",
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(data.detail || "Could not delete file.");
      }

      await refreshUploadedFiles();
    } catch (error) {
      setUploadError(
        error instanceof Error ? error.message : "File deletion failed."
      );
    }
  }

  const renderComposer = () => (
    <div className="composer-box">
      <div className="composer-input-row">
        <Sparkles size={16} className="composer-sparkle" />
        <textarea
          ref={inputRef}
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && !e.shiftKey) {
              e.preventDefault();
              handleSend();
            }
          }}
          placeholder='Ask anything... e.g. "Analyze sales data and show trends"'
          rows={hasConversation ? 1 : 2}
          disabled={running}
        />
      </div>

      <div className="composer-actions">
        <div className="composer-left-tools">
          <button
            type="button"
            className="tool-icon-btn"
            title="Attach PDF, CSV or XLSX"
            onClick={() => fileInputRef.current?.click()}
            disabled={uploading}
          >
            <Paperclip size={14} />
          </button>
          <button type="button" className="tool-icon-btn" title="Upload image">
            <ImageIcon size={14} />
          </button>
          <button type="button" className="tool-icon-btn" title="Saved prompts">
            <MessageSquarePlus size={14} />
          </button>
        </div>

        <div className="composer-right-tools">
          <button
            type="button"
            className="agent-dropdown-btn"
            onClick={() => setDropdownOpen((prev) => !prev)}
            disabled={running}
          >
            <selectedAgent.icon size={13} />
            <span>{selectedAgent.label}</span>
            <ChevronDown size={13} />
          </button>

          <AnimatePresence>
            {dropdownOpen && (
              <motion.div
                className="agent-dropdown-menu"
                initial={{ opacity: 0, y: 6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: 6 }}
              >
                {agents.map((ag) => {
                  const Icon = ag.icon;
                  return (
                    <button
                      key={ag.id}
                      type="button"
                      className={`dropdown-opt ${mode === ag.id ? "active" : ""}`}
                      onClick={() => {
                        setMode(ag.id);
                        setDropdownOpen(false);
                      }}
                    >
                      <Icon size={15} />
                      <div>
                        <strong>{ag.label}</strong>
                        <small>{ag.subtitle}</small>
                      </div>
                      {mode === ag.id && <Check size={13} />}
                    </button>
                  );
                })}
              </motion.div>
            )}
          </AnimatePresence>

          <button
            type="button"
            className="submit-circle-btn"
            onClick={() => handleSend()}
            disabled={running || !prompt.trim()}
            aria-label="Send prompt"
          >
            <ChevronRight size={16} />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <main className={`aura-shell ${sidebarOpen ? "" : "panel-collapsed"}`}>
      <input
        ref={fileInputRef}
        type="file"
        accept=".pdf,.csv,.xlsx"
        multiple
        hidden
        onChange={(event) => {
          const selected = event.target.files;
          if (selected?.length) {
            void handleFileUpload(Array.from(selected));
          }
        }}
      />

      <aside className={`sidebar ${sidebarOpen ? "open" : "closed"}`}>
        <div className="sidebar-top-row">
          <button
            type="button"
            className="panel-toggle-btn"
            onClick={() => setSidebarOpen((prev) => !prev)}
            title={sidebarOpen ? "Close panel" : "Open panel"}
            aria-label={sidebarOpen ? "Close panel" : "Open panel"}
          >
            <PanelLeftClose size={16} />
          </button>
        </div>

        <div className="brand-header">
          <div className="brand-logo-wrap">
            <AuraLogo size={54} />
          </div>
          <h2 className="brand-title">AURA</h2>
          <span className="brand-subtitle">Agentic AI Platform</span>
        </div>

        <nav className="sidebar-nav">
          {[
            { name: "Home", icon: HomeIcon, action: handleNewChat },
            {
              name: "Analytics",
              icon: BarChart3,
              action: () => {
                setActiveNav("Analytics");
                setMode("data_analysis");
              },
            },
            {
              name: "Research",
              icon: Search,
              action: () => {
                setActiveNav("Research");
                setMode("research");
              },
            },
            {
              name: "Files",
              icon: FolderOpen,
              action: () => setActiveNav("Files"),
            },
            {
              name: "History",
              icon: History,
              action: () => setActiveNav("History"),
            },
            {
              name: "Settings",
              icon: Settings,
              action: () => setActiveNav("Settings"),
            },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.name}
                type="button"
                className={`nav-item ${activeNav === item.name ? "active" : ""}`}
                onClick={() => item.action()}
              >
                <Icon size={16} />
                <span>{item.name}</span>
              </button>
            );
          })}
        </nav>

        <div className="sidebar-spacer" />

        {showProCard && (
          <div className="pro-card">
            <button
              type="button"
              className="pro-close"
              onClick={() => setShowProCard(false)}
              aria-label="Close Pro card"
            >
              <X size={13} />
            </button>
            <div className="pro-crown">
              <Crown size={14} />
            </div>
            <h4>Upgrade to Pro</h4>
            <p>Unlock advanced capabilities</p>
            <button type="button" className="pro-btn">
              <span>Go Pro</span>
              <ArrowRight size={13} />
            </button>
          </div>
        )}

        <div className="user-footer">
          <div className="user-avatar">AS</div>
          <div className="user-info">
            <strong>Asif Khan</strong>
            <span>Free Plan</span>
          </div>
          <button type="button" className="logout-btn" title="Sign out">
            <LogOut size={15} />
          </button>
        </div>
      </aside>

      <section className="main-stage">
        <header className="top-header">
          <div className="top-left">
            {!sidebarOpen && (
              <button
                type="button"
                className="panel-toggle-btn open-pill"
                onClick={() => setSidebarOpen(true)}
                title="Open panel"
                aria-label="Open panel"
              >
                <PanelLeftOpen size={16} />
                <span>Panel</span>
              </button>
            )}

            <button
              type="button"
              className="mobile-toggle"
              onClick={() => setSidebarOpen((prev) => !prev)}
              aria-label="Toggle menu"
            >
              <Menu size={18} />
            </button>

            {hasConversation && (
              <button
                type="button"
                className="new-chat-pill"
                onClick={handleNewChat}
              >
                <ArrowLeft size={14} />
                <span>New Chat</span>
              </button>
            )}
          </div>

          <div className="top-right">
            <div className="status-pill">
              <span className="status-dot" />
              <span>Online</span>
            </div>
            <button type="button" className="bell-btn" aria-label="Notifications">
              <Bell size={15} />
            </button>
          </div>
        </header>

        <div className="stage-scroll">
          {activeNav === "Files" ? (
            <div className="files-page">
              <div className="files-page-header">
                <div>
                  <h1>My Files</h1>
                  <p>Upload and manage documents and datasets for AURA.</p>
                </div>
                <button
                  type="button"
                  className="files-upload-btn"
                  onClick={() => fileInputRef.current?.click()}
                  disabled={uploading}
                >
                  <Paperclip size={15} />
                  {uploading ? "Uploading..." : "Upload files"}
                </button>
              </div>

              {uploadError && (
                <div className="files-error">{uploadError}</div>
              )}

              <div className="files-supported">
                Supported formats: PDF, CSV and XLSX · Maximum size: 25 MB
              </div>

              {uploadedFiles.length === 0 ? (
                <div className="files-empty">
                  <FolderOpen size={34} />
                  <strong>No files uploaded yet</strong>
                  <span>Upload a PDF document or a CSV/XLSX dataset to get started.</span>
                </div>
              ) : (
                <div className="files-list">
                  {uploadedFiles.map((file) => (
                    <div className="uploaded-file-row" key={file.id}>
                      <div className="uploaded-file-icon">
                        <FileText size={19} />
                      </div>
                      <div className="uploaded-file-info">
                        <strong>{file.filename}</strong>
                        <span>
                          {file.type.toUpperCase()} · {(file.size / 1024 / 1024).toFixed(2)} MB
                          {file.type === "pdf" &&
                            ` · ${file.pages} pages · ${file.chunks} chunks`}
                        </span>
                      </div>
                      <span className={`file-status ${file.status}`}>
                        {file.status === "indexed" ? "Indexed" : "Ready"}
                      </span>
                      <button
                        type="button"
                        className="file-delete-btn"
                        title={`Delete ${file.filename}`}
                        onClick={() => void handleDeleteFile(file.id)}
                      >
                        <Trash2 size={15} />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>
          ) : !hasConversation ? (
            <motion.div
              className="welcome-container"
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.4 }}
            >
              <div className="cosmic-orb-stage">
                <div className="orb-nebula-glow" />
                <div className="cosmic-orb">
                  <AuraLogo size={68} className="cosmic-orb-logo" />
                </div>
                <OrbPlasmaRings />
              </div>

              <h1 className="welcome-heading">
                Welcome to <span>AURA</span>
              </h1>
              <p className="welcome-sub">
                Your Intelligent AI Agent for Research, Analytics &amp; More
              </p>

              <div className="agent-cards-row">
                {agents.map((ag) => {
                  const Icon = ag.icon;
                  return (
                    <button
                      key={ag.id}
                      type="button"
                      className={`agent-pill-card ${mode === ag.id ? "selected" : ""}`}
                      onClick={() => setMode(ag.id)}
                    >
                      <div className="agent-pill-icon">
                        <Icon size={16} />
                      </div>
                      <div className="agent-pill-text">
                        <strong>{ag.label}</strong>
                        <span>{ag.subtitle}</span>
                      </div>
                    </button>
                  );
                })}
              </div>

              {renderComposer()}

              <div className="examples-divider">Try these examples</div>

              <div className="examples-grid">
                {examplePrompts.map((ex) => {
                  const Icon = ex.icon;
                  return (
                    <button
                      key={ex.title}
                      type="button"
                      className="example-card"
                      onClick={() => handleSend(ex.prompt, ex.mode)}
                    >
                      <div className="example-icon">
                        <Icon size={15} />
                      </div>
                      <span>{ex.title}</span>
                    </button>
                  );
                })}
              </div>
            </motion.div>
          ) : (
            <div className="chat-wrapper">
              {messages.map((msg) =>
                msg.role === "user" ? (
                  <motion.div
                    key={msg.id}
                    className="user-prompt-row"
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                  >
                    <div className="prompt-user-badge">
                      <User size={16} />
                    </div>
                    <div className="user-prompt-bubble">{msg.content}</div>
                    <span className="prompt-time">{msg.timestamp}</span>
                  </motion.div>
                ) : (
                  <motion.div
                    key={msg.id}
                    className="assistant-response-block"
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                  >
                    <div className="aura-status-header">
                      <AuraLogo size={24} />
                      <span className="aura-name-label">AURA</span>
                      <span
                        className={`completed-badge ${msg.error ? "error" : ""}`}
                      >
                        <Check size={12} />
                        {msg.error ? "Error" : "Completed"}
                      </span>
                    </div>

                    <div className="report-card">
                      <div className="report-card-banner">
                        <div className="report-banner-left">
                          <div className="report-check-circle">
                            <Check size={20} />
                          </div>
                          <div>
                            <h3>
                              {msg.reportTitle || `${selectedAgent.label} Report`}
                            </h3>
                            <p>
                              {msg.reportSubtitle ||
                                "Comprehensive analysis with insights and visualizations"}
                            </p>
                          </div>
                        </div>

                        <div className="report-banner-graphic" aria-hidden="true">
                          <div className="mini-bar" style={{ height: "45%" }} />
                          <div className="mini-bar" style={{ height: "65%" }} />
                          <div className="mini-bar" style={{ height: "82%" }} />
                          <div className="mini-bar" style={{ height: "100%" }} />
                        </div>
                      </div>

                      {!!msg.kpis?.length && (
                        <>
                          <h4 className="report-section-title">Key Metrics</h4>
                          <div className="report-metrics-grid">
                            {msg.kpis.map((kpi, idx) => (
                              <div key={kpi.label} className="metric-tile">
                                <div className="metric-tile-top">
                                  <span>{kpi.label}</span>
                                  {getKpiIcon(idx)}
                                </div>
                                <strong>{kpi.value}</strong>
                                {kpi.delta && (
                                  <small
                                    className={
                                      kpi.positive === false ? "negative" : ""
                                    }
                                  >
                                    {kpi.delta}
                                  </small>
                                )}
                              </div>
                            ))}
                          </div>
                        </>
                      )}

                      {(!!msg.charts?.length || !!msg.insights?.length) && (
                        <div className="report-split-row">
                          {!!msg.charts?.length && (
                            <div className="charts-showcase">
                              <h4 className="report-section-title">
                                Visualizations ({msg.charts.length})
                              </h4>
                              <div className="charts-grid">
                                {msg.charts.map((chart) => {
                                  const fullUrl = resolveChartUrl(chart.url);
                                  return (
                                    <a
                                      key={chart.url}
                                      href={fullUrl}
                                      target="_blank"
                                      rel="noreferrer"
                                      className="chart-thumb-card"
                                    >
                                      <div className="chart-thumb-head">
                                        <strong>
                                          {chart.name.replaceAll("_", " ")}
                                        </strong>
                                        <span>OPEN ↗</span>
                                      </div>
                                      <img
                                        src={fullUrl}
                                        alt={chart.name}
                                        loading="lazy"
                                      />
                                    </a>
                                  );
                                })}
                              </div>
                            </div>
                          )}

                          {!!msg.insights?.length && (
                            <div className="insights-box">
                              <h4 className="report-section-title">
                                Key Insights
                              </h4>
                              <ul>
                                {msg.insights.map((item) => (
                                  <li key={item}>{item}</li>
                                ))}
                              </ul>
                            </div>
                          )}
                        </div>
                      )}

                      <h4 className="report-section-title">Detailed Analysis</h4>
                      <div
                        className={`detailed-analysis-box ${
                          msg.error ? "error-text" : ""
                        }`}
                      >
                        <ReactMarkdown
                          remarkPlugins={[remarkGfm]}
                          components={{
                            h1: ({ children }) => <h2 className="analysis-heading">{children}</h2>,
                            h2: ({ children }) => <h3 className="analysis-heading">{children}</h3>,
                            h3: ({ children }) => <h4 className="analysis-subheading">{children}</h4>,
                            table: ({ children }) => (
                              <div className="analysis-table-wrap">
                                <table className="analysis-table">{children}</table>
                              </div>
                            ),
                            a: ({ href, children }) => (
                              <a href={href} target="_blank" rel="noreferrer">
                                {children}
                              </a>
                            ),
                          }}
                        >
                          {msg.content}
                        </ReactMarkdown>
                      </div>
                    </div>
                  </motion.div>
                )
              )}

              {running && (
                <div className="assistant-response-block">
                  <div className="aura-status-header">
                    <AuraLogo size={24} />
                    <span className="aura-name-label">AURA</span>
                    <span className="completed-badge">Running...</span>
                  </div>
                  <div className="thinking-box">
                    <div className="pulse-ring" />
                    <div>
                      <strong style={{ display: "block", fontSize: "12.5px" }}>
                        Generating {selectedAgent.label} response...
                      </strong>
                      <span style={{ fontSize: "11px", color: "#9ba8d4" }}>
                        Analyzing query and preparing insights
                      </span>
                    </div>
                  </div>
                </div>
              )}

              <div ref={endRef} />
            </div>
          )}
        </div>

        {hasConversation && <div className="bottom-dock">{renderComposer()}</div>}
      </section>
    </main>
  );
}