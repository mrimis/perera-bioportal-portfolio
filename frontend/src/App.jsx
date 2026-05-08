import { useEffect, useMemo, useRef, useState } from "react";
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { Activity, ArrowUpRight, CheckCircle2, ChevronDown, Download, FileText, FlaskConical, KeyRound, Lock, LogOut, Mail, Play, RefreshCw, UploadCloud, UserPlus } from "lucide-react";
import {
  clearTokens,
  confirmEmail,
  downloadJobBundle,
  getFunction,
  getJob,
  getMe,
  getTool,
  getTokens,
  listTools,
  listJobs,
  login,
  logout,
  downloadOutput,
  fetchOutputBlob,
  register,
  requestPasswordReset,
  resetPassword,
  submitJob,
  uploadFileChunked,
} from "./api.js";

const TOOL_ORDER = ["fastqc", "plink19", "plink20", "gcta", "beagle", "flare", "association", "variant", "rnaseq"];
const TOOL_NAV_ITEMS = [
  { key: "overview", label: "Overview" },
  { key: "fastqc", label: "FASTQC" },
  {
    key: "plink",
    label: "PLINK",
    children: [
      { key: "plink19", label: "PLINK 1.9" },
      { key: "plink20", label: "PLINK 2.0" },
    ],
  },
  { key: "gcta", label: "GCTA" },
  { key: "beagle", label: "BEAGLE" },
  { key: "flare", label: "FLARE" },
  { key: "association", label: "GWAS / TWAS" },
  { key: "variant", label: "Variant calling" },
  { key: "rnaseq", label: "RNA-seq" },
];
const TOOL_TAB_KEYS = TOOL_NAV_ITEMS.flatMap((item) => (item.children ? item.children.map((child) => child.key) : [item.key]));

const TOOL_DETAIL_CONTENT = {
  fastqc: {
    title: "Read-quality checks",
    copy: "Use FASTQC when you want a quick visual review of sequencing-read quality before or after trimming, with emphasis on per-base quality, adapter content, GC distribution, and duplication trends.",
    sections: [
      { title: "Best for", items: ["Raw FASTQ inspection", "Trimmed-read quality comparison", "Shareable HTML QC reports"] },
      { title: "Typical outputs", items: ["Interactive HTML report", "FastQC ZIP archive", "Per-module summary tables"] },
    ],
  },
  plink19: {
    title: "Classical genotype analysis",
    copy: "PLINK 1.9 is strongest for day-to-day genotype QC, pruning, association testing, relationship checks, PCA preparation, and data-format conversion in established array-based workflows.",
    sections: [
      { title: "Best for", items: ["Genotype QC and filtering", "LD pruning and relatedness checks", "Classic association and scoring workflows"] },
      { title: "Common workflow groups", items: ["Quality control", "Association testing", "LD, PCA, and file conversion"] },
    ],
  },
  plink20: {
    title: "Large-scale modern PLINK workflows",
    copy: "PLINK 2.0 is the better fit for PGEN-native workflows, scalable GWAS regression, newer file formats, and higher-throughput analyses where memory and speed matter more.",
    sections: [
      { title: "Best for", items: ["PGEN-based workflows", "Regression-heavy association studies", "Modern scoring and matrix-generation tasks"] },
      { title: "Common workflow groups", items: ["GWAS and regression", "QC and data handling", "PCA, scoring, and relationship analyses"] },
    ],
  },
  beagle: {
    title: "Phasing and imputation",
    copy: "BEAGLE is designed for genotype phasing and reference-panel imputation, especially when you want a browser workflow around VCF-based inputs and multiple imputation outputs.",
    sections: [
      { title: "Best for", items: ["Reference-based imputation", "Phasing study samples", "Producing phased or imputed VCF outputs"] },
      { title: "Typical outputs", items: ["Imputed VCFs", "Phased haplotype files", "Run logs and summary files"] },
    ],
  },
  flare: {
    title: "Local ancestry inference",
    copy: "FLARE focuses on local ancestry inference from phased study haplotypes plus a labeled reference panel, making it useful for admixed-population analyses and ancestry-segment interpretation.",
    sections: [
      { title: "Best for", items: ["Local ancestry tracts", "Reference-panel ancestry assignment", "Admixed-cohort follow-up analyses"] },
      { title: "Typical outputs", items: ["Ancestry-annotated VCFs", "Segment-level ancestry summaries", "Model and runtime logs"] },
    ],
  },
  association: {
    title: "GWAS and TWAS studies",
    copy: "This area combines association workflows for variant-level and gene-level analysis, including GWAS execution, TWAS integration, and downstream result visualization such as Manhattan, QQ, and volcano-style views.",
    sections: [
      { title: "Best for", items: ["GWAS with phenotype and covariate files", "TWAS from summary statistics", "Plot-driven result review before download"] },
      { title: "Typical outputs", items: ["Association result tables", "Manhattan and QQ plots", "Top-hit summaries and HTML reports"] },
    ],
  },
  variant: {
    title: "DNA variant-calling pipeline",
    copy: "The variant-calling workflows connect read QC, trimming, alignment, BAM processing, and GATK variant calling so users can move from FASTQ inputs to reviewable VCF outputs in one run.",
    sections: [
      { title: "Best for", items: ["FASTQ-to-VCF processing", "Alignment QC and BAM review", "Variant calling with downloadable intermediate files"] },
      { title: "Pipeline emphasis", items: ["FastQC and fastp", "BWA and samtools alignment stages", "GATK HaplotypeCaller outputs"] },
    ],
  },
  rnaseq: {
    title: "Expression quantification and DE",
    copy: "The RNA-seq workflows handle read QC, trimming, Salmon quantification, gene-level TPM/RPKM/count matrices, and optional differential expression from the same browser-based run surface.",
    sections: [
      { title: "Best for", items: ["Batch RNA-seq quantification", "Gene-level expression matrices", "Optional differential-expression analysis"] },
      { title: "Typical outputs", items: ["TPM, RPKM, and count tables", "RNA-seq summary report", "DE table and volcano plot when enabled"] },
    ],
  },
  gcta: {
    title: "Complex-trait modeling",
    copy: "GCTA adds mixed-model and summary-statistics workflows that are especially useful for heritability estimation, GRM-based PCA, COJO fine-mapping style follow-up, and LD-oriented downstream analysis.",
    sections: [
      { title: "Best for", items: ["GRM construction and reuse", "GREML heritability estimation", "COJO and LD-based follow-up analyses"] },
      { title: "Typical outputs", items: ["GRM binary files", "Eigenvectors and heritability reports", "COJO result tables and LD summaries"] },
    ],
  },
};

function groupByCategory(functions) {
  return functions.reduce((acc, item) => {
    const category = item.category || "General";
    acc[category] ||= [];
    acc[category].push(item);
    return acc;
  }, {});
}

function AuthContextProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(Boolean(getTokens().access));

  useEffect(() => {
    if (!getTokens().access) {
      setLoading(false);
      return;
    }
    getMe()
      .then(setUser)
      .catch(() => {
        clearTokens();
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  return children({ user, setUser, loading });
}

function Shell({ user, setUser, children }) {
  const navigate = useNavigate();

  async function handleLogout() {
    await logout();
    setUser(null);
    navigate("/login");
  }

  return (
    <div className="app-shell">
      <header className="top-band">
        <div className="container-fluid px-4">
          <div className="d-flex align-items-center justify-content-between gap-3">
            <Link to="/" className="brand-lockup">
              <span className="brand-mark">P</span>
              <span>
                <span className="brand-title">Perera Lab BioPortal</span>
                <span className="brand-subtitle">Northwestern University</span>
              </span>
            </Link>
            {user ? (
              <div className="d-flex align-items-center gap-3">
                <span className="user-chip">{user.email}</span>
                <button className="btn btn-outline-light btn-sm icon-button-text" onClick={handleLogout}>
                  <LogOut size={16} aria-hidden="true" />
                  Sign out
                </button>
              </div>
            ) : null}
          </div>
        </div>
      </header>
      <main>{children}</main>
    </div>
  );
}

function RequireAuth({ user, loading, children }) {
  const location = useLocation();
  if (loading) {
    return <LoadingScreen label="Restoring secure session" />;
  }
  if (!user) {
    return <Navigate to="/login" replace state={{ from: location }} />;
  }
  return children;
}

function LoadingScreen({ label = "Loading" }) {
  return (
    <div className="loading-screen">
      <RefreshCw className="spin" size={24} aria-hidden="true" />
      <span>{label}</span>
    </div>
  );
}

function AuthLayout({ children }) {
  return (
    <div className="auth-page">
      <div className="auth-hero">
        <div className="auth-copy">
          <span className="eyebrow">Perera Lab</span>
          <h1>Bioinformatics tools</h1>
          <p>Run genome workflows, track queued jobs, and download reproducible outputs from one lab portal.</p>
        </div>
      </div>
      <div className="auth-panel">{children}</div>
    </div>
  );
}

function LoginPage({ setUser }) {
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const signedInUser = await login(email, password);
      setUser(signedInUser);
      navigate(location.state?.from?.pathname || "/", { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthLayout>
      <form onSubmit={handleSubmit} className="auth-card">
        <div className="auth-icon"><Lock size={22} /></div>
        <h2>Sign in</h2>
        <label className="form-label" htmlFor="email">Email</label>
        <input id="email" type="email" className="form-control" value={email} onChange={(event) => setEmail(event.target.value)} required />
        <label className="form-label mt-3" htmlFor="password">Password</label>
        <input id="password" type="password" className="form-control" value={password} onChange={(event) => setPassword(event.target.value)} required />
        {error ? <div className="alert alert-danger mt-3">{error}</div> : null}
        <button className="btn btn-nu w-100 mt-4" disabled={busy}>
          {busy ? "Signing in..." : "Sign in"}
        </button>
        <div className="auth-links">
          <Link to="/register">Create account</Link>
          <Link to="/password-reset">Reset password</Link>
        </div>
      </form>
    </AuthLayout>
  );
}

function RegisterPage() {
  const [form, setForm] = useState({ email: "", password: "", full_name: "", lab_role: "" });
  const [message, setMessage] = useState("");
  const [emailHint, setEmailHint] = useState("");
  const [emailInboxUrl, setEmailInboxUrl] = useState("");
  const [debugConfirmationUrl, setDebugConfirmationUrl] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  function update(key, value) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setMessage("");
    setEmailHint("");
    setEmailInboxUrl("");
    setDebugConfirmationUrl("");
    try {
      const data = await register(form);
      setMessage(data.detail);
      setEmailHint(data.email_delivery_hint || "");
      setEmailInboxUrl(data.email_inbox_url || "");
      setDebugConfirmationUrl(data.debug_confirmation_url || "");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthLayout>
      <form onSubmit={handleSubmit} className="auth-card">
        <div className="auth-icon"><UserPlus size={22} /></div>
        <h2>Create account</h2>
        <input className="form-control mb-3" placeholder="Full name" value={form.full_name} onChange={(event) => update("full_name", event.target.value)} />
        <input className="form-control mb-3" placeholder="Lab role" value={form.lab_role} onChange={(event) => update("lab_role", event.target.value)} />
        <input type="email" className="form-control mb-3" placeholder="Email" value={form.email} onChange={(event) => update("email", event.target.value)} required />
        <input type="password" className="form-control" placeholder="Password" value={form.password} onChange={(event) => update("password", event.target.value)} required />
        {message ? <div className="alert alert-success mt-3">{message}</div> : null}
        {emailHint ? (
          <div className="alert alert-info mt-3">
            {emailHint}
            {emailInboxUrl ? <a className="ms-1 fw-bold" href={emailInboxUrl} target="_blank" rel="noreferrer">Open inbox</a> : null}
          </div>
        ) : null}
        {debugConfirmationUrl ? <a className="btn btn-outline-nu w-100 mt-2" href={debugConfirmationUrl}>Confirm account locally</a> : null}
        {error ? <div className="alert alert-danger mt-3">{error}</div> : null}
        <button className="btn btn-nu w-100 mt-4" disabled={busy}>{busy ? "Creating..." : "Create account"}</button>
        <div className="auth-links"><Link to="/login">Back to sign in</Link></div>
      </form>
    </AuthLayout>
  );
}

function ConfirmEmailPage() {
  const [params] = useSearchParams();
  const [message, setMessage] = useState("Confirming email...");
  const [error, setError] = useState("");

  useEffect(() => {
    confirmEmail(params.get("token") || "")
      .then((data) => setMessage(data.detail))
      .catch((err) => setError(err.message));
  }, [params]);

  return (
    <AuthLayout>
      <div className="auth-card">
        <div className="auth-icon"><Mail size={22} /></div>
        <h2>Email confirmation</h2>
        {error ? <div className="alert alert-danger">{error}</div> : <div className="alert alert-success">{message}</div>}
        <Link className="btn btn-nu w-100" to="/login">Sign in</Link>
      </div>
    </AuthLayout>
  );
}

function PasswordResetPage() {
  const [params] = useSearchParams();
  const token = params.get("token");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [emailHint, setEmailHint] = useState("");
  const [emailInboxUrl, setEmailInboxUrl] = useState("");
  const [error, setError] = useState("");

  async function handleSubmit(event) {
    event.preventDefault();
    setMessage("");
    setEmailHint("");
    setEmailInboxUrl("");
    setError("");
    try {
      const data = token ? await resetPassword(token, password) : await requestPasswordReset(email);
      setMessage(data.detail);
      setEmailHint(data.email_delivery_hint || "");
      setEmailInboxUrl(data.email_inbox_url || "");
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <AuthLayout>
      <form onSubmit={handleSubmit} className="auth-card">
        <div className="auth-icon"><KeyRound size={22} /></div>
        <h2>{token ? "Set new password" : "Reset password"}</h2>
        {token ? (
          <input type="password" className="form-control" placeholder="New password" value={password} onChange={(event) => setPassword(event.target.value)} required />
        ) : (
          <input type="email" className="form-control" placeholder="Email" value={email} onChange={(event) => setEmail(event.target.value)} required />
        )}
        {message ? <div className="alert alert-success mt-3">{message}</div> : null}
        {emailHint ? (
          <div className="alert alert-info mt-3">
            {emailHint}
            {emailInboxUrl ? <a className="ms-1 fw-bold" href={emailInboxUrl} target="_blank" rel="noreferrer">Open inbox</a> : null}
          </div>
        ) : null}
        {error ? <div className="alert alert-danger mt-3">{error}</div> : null}
        <button className="btn btn-nu w-100 mt-4">{token ? "Update password" : "Send reset link"}</button>
        <div className="auth-links"><Link to="/login">Back to sign in</Link></div>
      </form>
    </AuthLayout>
  );
}

function DashboardPage() {
  const [tools, setTools] = useState([]);
  const [toolDetails, setToolDetails] = useState({});
  const [error, setError] = useState("");
  const [searchParams, setSearchParams] = useSearchParams();
  const [openMenu, setOpenMenu] = useState("");
  const selectedTab = useMemo(() => {
    const requested = searchParams.get("tab");
    return TOOL_TAB_KEYS.includes(requested) ? requested : "overview";
  }, [searchParams]);

  function selectTab(tabKey) {
    const next = new URLSearchParams(searchParams);
    if (!tabKey || tabKey === "overview") {
      next.delete("tab");
    } else {
      next.set("tab", tabKey);
    }
    setOpenMenu("");
    setSearchParams(next, { replace: true });
  }

  useEffect(() => {
    listTools()
      .then((data) => setTools(data.tools || []))
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    if (selectedTab === "overview" || toolDetails[selectedTab]) {
      return;
    }
    getTool(selectedTab)
      .then((data) => setToolDetails((current) => ({ ...current, [selectedTab]: data })))
      .catch((err) => setError(err.message));
  }, [selectedTab, toolDetails]);

  const toolMap = useMemo(() => Object.fromEntries(tools.map((tool) => [tool.key, tool])), [tools]);
  const functionCount = useMemo(() => tools.reduce((total, tool) => total + (tool.function_count || 0), 0), [tools]);

  return (
    <section className="workspace">
      <div className="container-fluid px-4">
        <div className="workspace-header workspace-hero">
          <div>
            <span className="eyebrow">Secure genomics workflow portal</span>
            <h1>Run lab bioinformatics tools from one queue</h1>
            <p className="workspace-subcopy">Choose a workflow, follow guided upload examples, and keep downloadable reports organized in one place for your lab.</p>
          </div>
          <div className="workspace-hero-meta">
            <span>{tools.length || "8"} tool areas</span>
            <span>{functionCount || "60+"} workflows</span>
            <span>One-week result history</span>
          </div>
        </div>

        <ul className="nav nav-tabs tool-tabs" role="tablist">
          {TOOL_NAV_ITEMS.map((item) => {
            if (!item.children) {
              return (
                <li className="nav-item" key={item.key} role="presentation">
                  <button className={`nav-link ${selectedTab === item.key ? "active" : ""}`} onClick={() => selectTab(item.key)} type="button">
                    {item.label}
                  </button>
                </li>
              );
            }
            const childActive = item.children.some((child) => child.key === selectedTab);
            const expanded = openMenu === item.key;
            return (
              <li
                className={`nav-item tool-tab-menu ${expanded ? "open" : ""}`}
                key={item.key}
                onMouseEnter={() => setOpenMenu(item.key)}
                onMouseLeave={() => setOpenMenu("")}
                role="presentation"
              >
                <button
                  className={`nav-link tool-tab-trigger ${childActive ? "active" : ""}`}
                  onClick={() => setOpenMenu((current) => (current === item.key ? "" : item.key))}
                  type="button"
                  aria-haspopup="menu"
                  aria-expanded={expanded}
                >
                  {item.label}
                  <ChevronDown size={16} />
                </button>
                <div className={`tool-tab-dropdown ${expanded ? "show" : ""}`} role="menu" aria-label={`${item.label} versions`}>
                  {item.children.map((child) => (
                    <button
                      className={`tool-tab-option ${selectedTab === child.key ? "active" : ""}`}
                      key={child.key}
                      onClick={() => {
                        selectTab(child.key);
                        setOpenMenu("");
                      }}
                      role="menuitem"
                      type="button"
                    >
                      {child.label}
                    </button>
                  ))}
                </div>
              </li>
            );
          })}
        </ul>

        {error ? <div className="alert alert-danger mt-4">{error}</div> : null}
        {selectedTab === "overview" ? <OverviewPanel tools={tools} /> : <ToolPanel tool={toolDetails[selectedTab]} summary={toolMap[selectedTab]} />}
        <JobHistory />
      </div>
    </section>
  );
}

function formatDateTime(value) {
  if (!value) {
    return "Not available";
  }
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(new Date(value));
}

function JobHistory() {
  const [jobs, setJobs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [downloadError, setDownloadError] = useState("");

  async function loadHistory() {
    setLoading(true);
    setError("");
    try {
      const data = await listJobs();
      setJobs(data.results || data.jobs || []);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadHistory();
  }, []);

  async function handleDownload(job, output) {
    setDownloadError("");
    try {
      await downloadOutput(job.id, output);
    } catch (err) {
      setDownloadError(err.message);
    }
  }

  async function handleDownloadAll(job) {
    setDownloadError("");
    try {
      await downloadJobBundle(job);
    } catch (err) {
      setDownloadError(err.message);
    }
  }

  return (
    <section className="history-panel">
      <div className="history-head">
        <div>
          <span className="eyebrow">Account history</span>
          <h2>Recent jobs</h2>
          <p>Completed outputs remain available for one week.</p>
        </div>
        <button className="btn btn-outline-nu icon-button-text" type="button" onClick={loadHistory}>
          <RefreshCw size={16} /> Refresh
        </button>
      </div>
      {error ? <div className="alert alert-danger">{error}</div> : null}
      {downloadError ? <div className="alert alert-danger">{downloadError}</div> : null}
      {loading ? <LoadingScreen label="Loading job history" /> : null}
      {!loading && jobs.length === 0 ? <div className="empty-history">No jobs have been submitted from this account yet.</div> : null}
      {!loading && jobs.length ? (
        <div className="history-list">
          {jobs.map((job) => (
            <article className="history-row" key={job.id}>
              <div className="history-main">
                <span className={`status-pill status-${job.status}`}>{job.status}</span>
                <h3>{job.name || `${job.tool_key} ${job.function_key}`}</h3>
                <p>{job.status_message}</p>
                <code>{job.output_dir || "Output folder will appear after the job starts."}</code>
              </div>
              <div className="history-meta">
                <span>Created {formatDateTime(job.created_at)}</span>
                <span>Expires {formatDateTime(job.expires_at)}</span>
              </div>
              {job.outputs?.length ? (
                <>
                  <div className="history-downloads">
                    <button className="btn btn-nu btn-sm icon-button-text" type="button" onClick={() => handleDownloadAll(job)}>
                      <Download size={14} /> Download all results (.zip)
                    </button>
                    {job.outputs.map((output) => (
                      <button className="btn btn-outline-nu btn-sm icon-button-text" key={output.id} type="button" onClick={() => handleDownload(job, output)}>
                        <Download size={14} /> {output.file_name}
                      </button>
                    ))}
                  </div>
                  <details className="history-preview">
                    <summary>Preview results in browser</summary>
                    <OutputPreviews job={job} />
                  </details>
                </>
              ) : null}
            </article>
          ))}
        </div>
      ) : null}
    </section>
  );
}

function OverviewPanel({ tools }) {
  const orderedTools = TOOL_ORDER.map((key) => tools.find((tool) => tool.key === key)).filter(Boolean);
  return (
    <div className="overview-grid">
      {orderedTools.map((tool) => (
        <article className="tool-overview" key={tool.key}>
          <div className="tool-icon"><FlaskConical size={24} /></div>
          <h2>{tool.label}</h2>
          <p>{tool.description}</p>
          <div className="tool-meta">
            <span>{tool.function_count} functions</span>
            <a href={tool.documentation_url} target="_blank" rel="noreferrer">Docs <ArrowUpRight size={14} /></a>
          </div>
        </article>
      ))}
    </div>
  );
}

function ToolPanel({ tool, summary }) {
  const [selectedFunction, setSelectedFunction] = useState("");
  const [showOverview, setShowOverview] = useState(false);
  const visibleTool = tool || summary;
  const grouped = groupByCategory(tool?.functions || []);
  const overviewRef = useRef(null);
  const detailContent = TOOL_DETAIL_CONTENT[visibleTool?.key] || {
    title: "Workflow coverage",
    copy: "This tool area groups related workflows together so users can choose the right analysis, review supported workflow groups, and open the official documentation when needed.",
    sections: [],
  };
  const toolCategories = useMemo(() => {
    if (tool?.functions?.length) {
      return Object.keys(grouped);
    }
    return visibleTool?.categories || [];
  }, [grouped, tool?.functions, visibleTool]);

  function openFunction() {
    if (!selectedFunction || !visibleTool?.key) {
      return;
    }
    const url = `/tools/${visibleTool.key}/functions/${selectedFunction}`;
    window.open(url, "_blank", "noopener,noreferrer");
  }

  useEffect(() => {
    if (showOverview) {
      overviewRef.current?.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }, [showOverview]);

  if (!visibleTool) {
    return <LoadingScreen label="Loading tool catalog" />;
  }

  return (
    <div className="tool-panel">
      <div className="tool-panel-head">
        <div>
          <h2>{visibleTool.label}</h2>
          <p>{visibleTool.description}</p>
        </div>
        <button className="btn btn-outline-nu" onClick={() => setShowOverview((current) => !current)}>
          {showOverview ? "Hide tool details" : "Tool details"}
        </button>
      </div>
      {showOverview ? (
        <section className="tool-summary-card" ref={overviewRef}>
          <div className="tool-summary-head">
            <div>
              <span className="eyebrow">Tool details</span>
              <h3>{detailContent.title}</h3>
            </div>
            {visibleTool.documentation_url ? (
              <a className="btn btn-outline-nu icon-button-text" href={visibleTool.documentation_url} target="_blank" rel="noreferrer">
                Docs <ArrowUpRight size={16} />
              </a>
            ) : null}
          </div>
          <p className="tool-summary-copy">{detailContent.copy}</p>
          <div className="tool-summary-metrics">
            {visibleTool.version_label ? <span>Version: {visibleTool.version_label}</span> : null}
            {visibleTool.function_count ? <span>{visibleTool.function_count} workflows</span> : null}
            {toolCategories.length ? <span>{toolCategories.length} workflow groups</span> : null}
          </div>
          {detailContent.sections.length ? (
            <div className="tool-summary-sections">
              {detailContent.sections.map((section) => (
                <section className="tool-summary-section" key={section.title}>
                  <h4>{section.title}</h4>
                  <ul>
                    {section.items.map((item) => <li key={item}>{item}</li>)}
                  </ul>
                </section>
              ))}
            </div>
          ) : null}
          {toolCategories.length ? (
            <div className="tool-summary-tags" aria-label={`${visibleTool.label} workflow groups`}>
              {toolCategories.map((category) => <span key={category}>{category}</span>)}
            </div>
          ) : null}
        </section>
      ) : null}
      <div className="function-picker">
        <label className="form-label" htmlFor="function-select">Function</label>
        <div className="function-picker-row">
          <select id="function-select" className="form-select" value={selectedFunction} onChange={(event) => setSelectedFunction(event.target.value)}>
            <option value="">Select a function</option>
            {Object.entries(grouped).map(([category, functions]) => (
              <optgroup key={category} label={category}>
                {functions.map((item) => <option key={item.key} value={item.key}>{item.label}</option>)}
              </optgroup>
            ))}
          </select>
          <button className="btn btn-nu icon-button-text" disabled={!selectedFunction} onClick={openFunction}>
            <ArrowUpRight size={16} /> Open
          </button>
        </div>
      </div>
      <div className="category-columns">
        {Object.entries(grouped).map(([category, functions]) => (
          <section className="category-block" key={category}>
            <h3>{category}</h3>
            <ul>
              {functions.map((item) => <li key={item.key}>{item.label}</li>)}
            </ul>
          </section>
        ))}
      </div>
    </div>
  );
}

function FunctionPage() {
  const { toolKey, functionKey } = useParams();
  const [definition, setDefinition] = useState(null);
  const [inputGroup, setInputGroup] = useState("");
  const [uploads, setUploads] = useState({});
  const [progress, setProgress] = useState({});
  const [parameters, setParameters] = useState({});
  const [outputFolder, setOutputFolder] = useState("default");
  const [job, setJob] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    getFunction(toolKey, functionKey)
      .then((data) => {
        setDefinition(data);
        const firstGroup = data.input_groups?.[0]?.key || "";
        setInputGroup(firstGroup);
        const defaults = {};
        for (const parameter of data.parameters || []) {
          defaults[parameter.key] = parameter.default ?? "";
        }
        setParameters(defaults);
        setOutputFolder(`${data.tool_key}-${data.key}`);
      })
      .catch((err) => setError(err.message));
  }, [toolKey, functionKey]);

  useEffect(() => {
    if (!job || !["pending", "queued", "running"].includes(job.status)) {
      return undefined;
    }
    const timer = window.setInterval(async () => {
      try {
        const data = await getJob(job.id);
        setJob(data);
      } catch (err) {
        setError(err.message);
      }
    }, 5000);
    return () => window.clearInterval(timer);
  }, [job]);

  const selectedGroup = definition?.input_groups?.find((group) => group.key === inputGroup);
  const fileSpecs = [...(selectedGroup?.files || []), ...(definition?.extra_inputs || [])];
  const runDifferentialExpression = Boolean(parameters.run_differential_expression);

  function displaySpec(spec) {
    if (definition?.key !== "salmon-expression-pipeline" || spec.key !== "sample_sheet" || !spec.format_guide) {
      return spec;
    }
    const baseColumns = [
      { name: "sample_id", description: "Unique sample name used throughout the RNA-seq report." },
      { name: "read1", description: "FASTQ file name for read 1 inside the archive." },
      { name: "read2", description: "Optional FASTQ file name for paired-end read 2." },
    ];
    if (runDifferentialExpression) {
      return {
        ...spec,
        format_guide: {
          ...spec.format_guide,
          summary: "RNA-seq sample sheet describing each sample, its FASTQ file names inside the uploaded ZIP archive, and the condition labels required for differential expression.",
          columns: [
            ...baseColumns,
            { name: "condition", description: "Required when differential expression is enabled. Use labels such as control and treatment." },
          ],
          example_lines: [
            "sample_id\tread1\tread2\tcondition",
            "S1\tS1_R1.fastq.gz\tS1_R2.fastq.gz\tcontrol",
            "S2\tS2_R1.fastq.gz\tS2_R2.fastq.gz\ttreatment",
          ],
          tips: [
            "FASTQ names must exactly match the files stored inside the uploaded ZIP archive.",
            "Because differential expression is enabled, every row should include a condition value.",
          ],
        },
      };
    }
    return {
      ...spec,
      format_guide: {
        ...spec.format_guide,
        summary: "RNA-seq sample sheet describing each sample and the FASTQ file names inside the uploaded ZIP archive. Add a condition column only if you plan to run differential expression.",
        columns: baseColumns,
        example_lines: [
          "sample_id\tread1\tread2",
          "S1\tS1_R1.fastq.gz\tS1_R2.fastq.gz",
          "S2\tS2_R1.fastq.gz\tS2_R2.fastq.gz",
        ],
        tips: [
          "FASTQ names must exactly match the files stored inside the uploaded ZIP archive.",
          "If you enable differential expression, add a condition column with values such as control and treatment.",
        ],
      },
    };
  }

  function updateParameter(key, value, type) {
    let nextValue = value;
    if (type === "boolean") {
      nextValue = Boolean(value);
    }
    setParameters((current) => ({ ...current, [key]: nextValue }));
  }

  async function handleFileChange(spec, file) {
    if (!file) {
      return;
    }
    setError("");
    setProgress((current) => ({ ...current, [spec.key]: { value: 1, label: "Uploading" } }));
    try {
      const uploaded = await uploadFileChunked(file, spec.kind, (value) => {
        setProgress((current) => ({ ...current, [spec.key]: { value, label: "Uploading" } }));
      });
      setUploads((current) => ({ ...current, [spec.key]: uploaded }));
      setProgress((current) => ({ ...current, [spec.key]: { value: 100, label: "Validated" } }));
    } catch (err) {
      setProgress((current) => ({ ...current, [spec.key]: { value: 0, label: "Upload failed" } }));
      setError(`Input file upload failed: ${err.message}`);
    }
  }

  async function runJob() {
    setBusy(true);
    setError("");
    try {
      const inputMap = {};
      for (const [key, upload] of Object.entries(uploads)) {
        inputMap[key] = upload.id;
      }
      const created = await submitJob({
        name: `${definition.tool_label} ${definition.label}`,
        tool_key: definition.tool_key,
        function_key: definition.key,
        input_group: inputGroup,
        inputs: inputMap,
        parameters,
        output_folder: outputFolder,
      });
      setJob(created);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (!definition) {
    return (
      <section className="workspace">
        <div className="container-fluid px-4">{error ? <div className="alert alert-danger">{error}</div> : <LoadingScreen label="Loading function" />}</div>
      </section>
    );
  }

  const missingRequired = fileSpecs.some((spec) => spec.required && !uploads[spec.key]);

  return (
    <section className="workspace function-workspace">
      <div className="container-fluid px-4">
        <div className="function-header">
          <div>
            <span className="eyebrow">{definition.tool_label}</span>
            <h1>{definition.label}</h1>
            <p>{definition.description}</p>
          </div>
          <Link className="btn btn-outline-nu" to="/">Back to tools</Link>
        </div>

        {definition.workflow_steps?.length ? <WorkflowStepsGuide steps={definition.workflow_steps} /> : null}

        {error ? <div className="alert alert-danger">{error}</div> : null}

        <div className="function-layout">
          <section className="run-panel">
            <div className="section-title">
              <UploadCloud size={20} />
              <h2>Input files</h2>
            </div>
            {definition.input_groups?.length > 1 ? (
              <div className="mb-4">
                <label className="form-label" htmlFor="input-group">Input format</label>
                <select className="form-select" id="input-group" value={inputGroup} onChange={(event) => {
                  setInputGroup(event.target.value);
                  setUploads({});
                  setProgress({});
                }}>
                  {definition.input_groups.map((group) => <option key={group.key} value={group.key}>{group.label}</option>)}
                </select>
                <p className="hint">{selectedGroup?.hint}</p>
              </div>
            ) : <p className="hint">{selectedGroup?.hint}</p>}

            <div className="upload-list">
              {fileSpecs.map((spec) => {
                const visibleSpec = displaySpec(spec);
                return (
                  <FileUploadRow
                    key={spec.key}
                    spec={visibleSpec}
                    upload={uploads[spec.key]}
                    progress={progress[spec.key]}
                    onFile={(file) => handleFileChange(spec, file)}
                  />
                );
              })}
            </div>
          </section>

          <section className="run-panel">
            <div className="section-title">
              <Activity size={20} />
              <h2>Parameters</h2>
            </div>
            <label className="output-folder-field">
              <span className="form-label">Output folder</span>
              <input className="form-control" type="text" value={outputFolder} onChange={(event) => setOutputFolder(event.target.value)} placeholder="default" />
              <span className="hint">Stored under the app results directory. Use letters, numbers, dashes, underscores, dots, or simple subfolders.</span>
            </label>
            <div className="parameter-grid">
              {(definition.parameters || []).map((parameter) => (
                <ParameterInput key={parameter.key} parameter={parameter} value={parameters[parameter.key]} onChange={updateParameter} />
              ))}
            </div>
          </section>
        </div>

        <section className="job-console">
          <div className="console-head">
            <div>
              <h2>Run status</h2>
              <p>{job?.status_message || `${definition.tool_label} ${definition.label} is ready to run`}</p>
            </div>
            <button className="btn btn-nu icon-button-text" disabled={busy || missingRequired || Boolean(job && ["queued", "running", "pending"].includes(job.status))} onClick={runJob}>
              <Play size={16} />
              {busy ? "Submitting..." : "Run function"}
            </button>
          </div>
          {missingRequired ? <div className="alert alert-warning">Upload all required input files before running this function.</div> : null}
          {job ? <JobStatus job={job} /> : null}
        </section>
      </div>
    </section>
  );
}

function WorkflowStepsGuide({ steps }) {
  return (
    <section className="workflow-guide" aria-label="Pipeline step guide">
      <div className="workflow-guide-head">
        <h2>Pipeline steps</h2>
        <p>Each run follows the stages below so users can see what is happening and where each output file comes from.</p>
      </div>
      <ol className="workflow-step-list">
        {steps.map((step) => (
          <li className="workflow-step-item" key={step.title}>
            <h3>{step.title}</h3>
            <p>{step.description}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}

function FileUploadRow({ spec, upload, progress, onFile }) {
  return (
    <div className="upload-row">
      <div>
        <label className="upload-label" htmlFor={`file-${spec.key}`}>
          {spec.label}
          {spec.required ? <span className="required">Required</span> : <span className="optional">Optional</span>}
        </label>
        <p className="hint">{spec.hint || `Accepted: ${(spec.extensions || []).join(", ")}`}</p>
      </div>
      <div className="upload-control">
        <input id={`file-${spec.key}`} className="form-control" type="file" onChange={(event) => onFile(event.target.files?.[0])} />
        {progress ? (
          <div className="progress mt-2" role="progressbar" aria-valuenow={progress.value} aria-valuemin="0" aria-valuemax="100">
            <div className="progress-bar" style={{ width: `${progress.value}%` }}>{progress.label}</div>
          </div>
        ) : null}
        {upload?.status === "available" ? <span className="validated"><CheckCircle2 size={16} /> {upload.original_name}</span> : null}
      </div>
      {spec.format_guide ? (
        <div className="upload-format-guide">
          <InputFormatGuide guide={spec.format_guide} />
        </div>
      ) : null}
    </div>
  );
}

function InputFormatGuide({ guide }) {
  const columns = guide.columns || [];
  const tips = guide.tips || [];
  const exampleLines = guide.example_lines || [];

  return (
    <details className="format-guide">
      <summary>
        <FileText size={15} />
        Expected file structure
      </summary>
      <div className="format-guide-body">
        {guide.summary ? <p className="format-guide-summary">{guide.summary}</p> : null}
        {guide.extensions?.length ? (
          <div className="format-guide-tags">
            {guide.extensions.map((extension) => <span key={extension}>{extension}</span>)}
          </div>
        ) : null}
        {columns.length ? (
          <div className="format-guide-columns">
            <h3>Suggested columns</h3>
            <ul>
              {columns.map((column) => (
                <li key={column.name}>
                  <strong>{column.name}</strong>
                  <span>{column.description}</span>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
        {exampleLines.length ? (
          <div className="format-guide-example">
            <h3>{guide.example_title || "Example"}</h3>
            <pre>{exampleLines.join("\n")}</pre>
          </div>
        ) : null}
        {tips.length ? (
          <div className="format-guide-tips">
            <h3>Notes</h3>
            <ul>
              {tips.map((tip) => <li key={tip}>{tip}</li>)}
            </ul>
          </div>
        ) : null}
      </div>
    </details>
  );
}

function ParameterInput({ parameter, value, onChange }) {
  const inputId = `parameter-${parameter.key}`;
  const helpId = `${inputId}-help`;
  const defaultDisplay = parameter.default_display ?? formatParameterDefault(parameter.default);
  const helpText = parameter.help || "Tool parameter for this workflow.";
  const constraintText = parameter.constraint_text || parameterConstraintText(parameter);
  const guidanceBlock = (parameter.guidance?.length || parameter.examples?.length) ? <ParameterGuidance parameter={parameter} /> : null;
  const meta = [
    `Default: ${defaultDisplay}`,
    constraintText,
  ].filter(Boolean);

  if (parameter.type === "input_as_flag") {
    return (
      <div className="param-field parameter-wide">
        <div className="param-label-row">
          <span className="form-label">{parameter.label}</span>
          <span className="param-default">Default: automatic</span>
        </div>
        <p className="param-help">{helpText}</p>
        {guidanceBlock}
        <div className="param-meta"><span>This value is populated from the matching uploaded input file.</span></div>
      </div>
    );
  }

  if (parameter.type === "boolean") {
    return (
      <div className="param-field">
        <label className="form-check param-check" htmlFor={inputId}>
          <input id={inputId} className="form-check-input" type="checkbox" checked={Boolean(value)} aria-describedby={helpId} onChange={(event) => onChange(parameter.key, event.target.checked, parameter.type)} />
          <span className="form-check-label">{parameter.label}</span>
        </label>
        <p id={helpId} className="param-help">{helpText}</p>
        {guidanceBlock}
        <div className="param-meta">{meta.map((item) => <span key={item}>{item}</span>)}</div>
      </div>
    );
  }
  if (parameter.type === "raw_flags" || parameter.type === "raw_kv") {
    return (
      <label className="param-field parameter-wide" htmlFor={inputId}>
        <span className="param-label-row">
          <span className="form-label">{parameter.label}</span>
          <span className="param-default">Default: {defaultDisplay}</span>
        </span>
        <textarea id={inputId} className="form-control" rows="3" value={value || ""} aria-describedby={helpId} onChange={(event) => onChange(parameter.key, event.target.value, parameter.type)} />
        <span id={helpId} className="param-help">{helpText}</span>
        {guidanceBlock}
        <span className="param-meta"><span>{constraintText}</span></span>
      </label>
    );
  }
  if (parameter.type === "choice") {
    return (
      <label className="param-field" htmlFor={inputId}>
        <span className="param-label-row">
          <span className="form-label">{parameter.label}</span>
          <span className="param-default">Default: {defaultDisplay}</span>
        </span>
        <select id={inputId} className="form-select" value={value || ""} aria-describedby={helpId} onChange={(event) => onChange(parameter.key, event.target.value, parameter.type)}>
          {(parameter.choices || []).map((choice) => <option key={choice} value={choice}>{choice}</option>)}
        </select>
        <span id={helpId} className="param-help">{helpText}</span>
        {guidanceBlock}
        <span className="param-meta"><span>{constraintText}</span></span>
      </label>
    );
  }
  const inputType = parameter.type === "integer" || parameter.type === "float" ? "number" : "text";
  return (
    <label className="param-field" htmlFor={inputId}>
      <span className="param-label-row">
        <span className="form-label">{parameter.label}</span>
        <span className="param-default">Default: {defaultDisplay}</span>
      </span>
      <input
        id={inputId}
        className="form-control"
        type={inputType}
        step={parameter.type === "float" ? "any" : undefined}
        min={parameter.min ?? undefined}
        max={parameter.max ?? undefined}
        value={value ?? ""}
        aria-describedby={helpId}
        onChange={(event) => onChange(parameter.key, event.target.value, parameter.type)}
      />
      <span id={helpId} className="param-help">{helpText}</span>
      {guidanceBlock}
      <span className="param-meta"><span>{constraintText}</span></span>
    </label>
  );
}

function ParameterGuidance({ parameter }) {
  const guidance = parameter.guidance || [];
  const examples = parameter.examples || [];
  if (!guidance.length && !examples.length) {
    return null;
  }
  return (
    <div className="param-guidance" aria-label={`${parameter.label} examples and tips`}>
      {guidance.length ? (
        <ul className="param-guidance-tips">
          {guidance.map((tip) => <li key={tip}>{tip}</li>)}
        </ul>
      ) : null}
      {examples.length ? (
        <div className="param-guidance-examples">
          {examples.map((example) => (
            <article className="param-guidance-card" key={`${example.label || "example"}-${example.value || ""}`}>
              <div className="param-guidance-card-head">
                <span>{example.label || "Example"}</span>
              </div>
              {example.value ? <code className="param-guidance-code">{example.value}</code> : null}
              {example.description ? <p>{example.description}</p> : null}
            </article>
          ))}
        </div>
      ) : null}
    </div>
  );
}

function formatParameterDefault(value) {
  if (value === "") {
    return "not set";
  }
  if (value === true) {
    return "true";
  }
  if (value === false) {
    return "false";
  }
  if (value === undefined || value === null) {
    return "not set";
  }
  return String(value);
}

function parameterConstraintText(parameter) {
  const constraints = [parameter.required ? "required" : "optional"];
  if (parameter.min !== undefined && parameter.max !== undefined) {
    constraints.push(`allowed range: ${parameter.min} to ${parameter.max}`);
  } else if (parameter.min !== undefined) {
    constraints.push(`minimum: ${parameter.min}`);
  } else if (parameter.max !== undefined) {
    constraints.push(`maximum: ${parameter.max}`);
  }
  if (parameter.choices?.length) {
    constraints.push(`choices: ${parameter.choices.join(", ")}`);
  }
  return constraints.join("; ");
}

function JobStatus({ job }) {
  const isComplete = job.status === "succeeded";
  const [downloadError, setDownloadError] = useState("");

  async function handleDownload(output) {
    setDownloadError("");
    try {
      await downloadOutput(job.id, output);
    } catch (err) {
      setDownloadError(err.message);
    }
  }

  async function handleDownloadAll() {
    setDownloadError("");
    try {
      await downloadJobBundle(job);
    } catch (err) {
      setDownloadError(err.message);
    }
  }

  return (
    <div className="job-status">
      <div className={`status-pill status-${job.status}`}>{job.status}</div>
      {job.output_dir ? (
        <div className="storage-location">
          <strong>Stored output folder</strong>
          <code>{job.output_dir}</code>
        </div>
      ) : null}
      {job.command_preview ? <pre className="command-preview">{job.command_preview}</pre> : null}
      {job.error_message ? <div className="alert alert-danger">{job.error_message}</div> : null}
      {downloadError ? <div className="alert alert-danger">{downloadError}</div> : null}
      {job.stderr_tail ? <details><summary>Tool stderr</summary><pre>{job.stderr_tail}</pre></details> : null}
      {isComplete && job.outputs?.length ? (
        <div className="outputs">
          <OutputPreviews job={job} />
          <h3>Result Download</h3>
          <div className="bundle-download-row">
            <button className="btn btn-nu icon-button-text" type="button" onClick={handleDownloadAll}>
              <Download size={16} />
              Download all results (.zip)
            </button>
            <p>The ZIP bundle includes a `RESULTS_README.txt` file explaining what each output contains and which pipeline step generated it.</p>
          </div>
          <div className="output-grid">
            {job.outputs.map((output) => (
              <button className="btn btn-outline-nu icon-button-text" key={output.id} type="button" onClick={() => handleDownload(output)}>
                <Download size={16} />
                {output.file_name}
              </button>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}

function previewKind(fileName) {
  const lower = fileName.toLowerCase();
  if (lower.endsWith(".html")) {
    return "html";
  }
  if (lower.endsWith(".svg") || lower.endsWith(".png") || lower.endsWith(".jpg") || lower.endsWith(".jpeg")) {
    return "image";
  }
  return "";
}

const PREVIEW_PRIORITY_RULES = [
  { pattern: /^result\.gwas_report\.html$/i, priority: 120, label: "GWAS summary report" },
  { pattern: /^result\.gwas_manhattan\.svg$/i, priority: 118, label: "GWAS Manhattan plot" },
  { pattern: /^result\.gwas_qq\.svg$/i, priority: 116, label: "GWAS QQ plot" },
  { pattern: /^result\.twas_report\.html$/i, priority: 114, label: "TWAS summary report" },
  { pattern: /^result\.twas_manhattan\.svg$/i, priority: 112, label: "TWAS Manhattan plot" },
  { pattern: /^result\.twas_qq\.svg$/i, priority: 110, label: "TWAS QQ plot" },
  { pattern: /^result\.variant_report\.html$/i, priority: 108, label: "Variant-calling summary" },
  { pattern: /^result\.rnaseq_report\.html$/i, priority: 108, label: "RNA-seq summary" },
  { pattern: /^result\.de_volcano\.svg$/i, priority: 106, label: "Differential-expression volcano plot" },
  { pattern: /^result\.fastqc_report\.html$/i, priority: 104, label: "FastQC summary report" },
  { pattern: /\.fastp_report\.html$/i, priority: 98, label: "fastp report" },
  { pattern: /\.raw_read\d+_fastqc_report\.html$/i, priority: 96, label: "Raw-read FastQC report" },
  { pattern: /\.trimmed_read\d+_fastqc_report\.html$/i, priority: 94, label: "Trimmed-read FastQC report" },
];

function previewLabel(output) {
  const fileName = output.file_name || "";
  const rule = PREVIEW_PRIORITY_RULES.find((item) => item.pattern.test(fileName));
  if (rule?.label && !rule.label.includes("report") && !rule.label.includes("plot")) {
    return `${humanizePreviewName(fileName)} ${rule.label}`;
  }
  if (rule?.label) {
    return rule.label;
  }
  return humanizePreviewName(fileName);
}

function previewPriority(output) {
  const fileName = output.file_name || "";
  const rule = PREVIEW_PRIORITY_RULES.find((item) => item.pattern.test(fileName));
  if (rule) {
    return rule.priority;
  }
  const kind = previewKind(fileName);
  if (kind === "html") {
    return 70;
  }
  if (kind === "image") {
    return 68;
  }
  return 0;
}

function humanizePreviewName(fileName) {
  return fileName
    .replace(/^result\./i, "")
    .replace(/\.(html|svg|png|jpg|jpeg)$/i, "")
    .replace(/\bfastqc\b/gi, "FastQC")
    .replace(/\bfastp\b/gi, "fastp")
    .replace(/\bgwas\b/gi, "GWAS")
    .replace(/\btwas\b/gi, "TWAS")
    .replace(/\brnaseq\b/gi, "RNA-seq")
    .replace(/\bqq\b/gi, "QQ")
    .replace(/_/g, " ")
    .replace(/\./g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function previewOutputs(outputs = []) {
  return (outputs || [])
    .filter((output) => previewKind(output.file_name))
    .sort((left, right) => {
      const priorityDelta = previewPriority(right) - previewPriority(left);
      if (priorityDelta !== 0) {
        return priorityDelta;
      }
      return left.file_name.localeCompare(right.file_name);
        });
}

function normalizePreviewReference(reference) {
  return String(reference || "")
    .split(/[?#]/, 1)[0]
    .replace(/^\.\/+/, "")
    .replace(/^\/+/, "")
    .trim();
}

function previewReferenceKey(reference) {
  return normalizePreviewReference(reference).toLowerCase();
}

function previewReferenceBasename(reference) {
  const normalized = normalizePreviewReference(reference);
  if (!normalized) {
    return "";
  }
  const parts = normalized.split("/");
  return parts[parts.length - 1].toLowerCase();
}

function isRelativePreviewReference(reference) {
  const raw = String(reference || "").trim();
  if (!raw || raw.startsWith("#")) {
    return false;
  }
  return !/^(?:[a-z][a-z0-9+.-]*:|\/\/)/i.test(raw);
}

async function buildHtmlPreviewDocument(job, output) {
  const blob = await fetchOutputBlob(job.id, output);
  const html = await blob.text();
  const parser = new window.DOMParser();
  const document = parser.parseFromString(html, "text/html");
  const outputIndex = new Map();
  for (const candidate of job.outputs || []) {
    outputIndex.set(previewReferenceKey(candidate.file_name), candidate);
    outputIndex.set(previewReferenceBasename(candidate.file_name), candidate);
  }
  const objectUrls = [];

  async function rewriteAsset(element, attribute) {
    const original = element.getAttribute(attribute);
    if (!isRelativePreviewReference(original)) {
      return;
    }
    const matchedOutput =
      outputIndex.get(previewReferenceKey(original)) ||
      outputIndex.get(previewReferenceBasename(original));
    if (!matchedOutput) {
      return;
    }
    const referencedBlob = await fetchOutputBlob(job.id, matchedOutput);
    const typedBlob =
      attribute === "src" && matchedOutput.file_name.toLowerCase().endsWith(".svg")
        ? new Blob([referencedBlob], { type: "image/svg+xml" })
        : referencedBlob;
    const objectUrl = window.URL.createObjectURL(typedBlob);
    objectUrls.push(objectUrl);
    element.setAttribute(attribute, objectUrl);
    if (attribute === "href") {
      element.setAttribute("download", matchedOutput.file_name);
      element.setAttribute("target", "_blank");
      element.setAttribute("rel", "noopener");
    }
  }

  const nodes = Array.from(document.querySelectorAll("[src], [href]"));
  for (const element of nodes) {
    if (element.hasAttribute("src")) {
      // eslint-disable-next-line no-await-in-loop
      await rewriteAsset(element, "src");
    }
    if (element.hasAttribute("href")) {
      // eslint-disable-next-line no-await-in-loop
      await rewriteAsset(element, "href");
    }
  }

  return {
    html: `<!DOCTYPE html>\n${document.documentElement.outerHTML}`,
    objectUrls,
  };
}

function OutputPreviews({ job }) {
  const previewableOutputs = useMemo(() => previewOutputs(job.outputs), [job.outputs]);
  const [selectedOutputId, setSelectedOutputId] = useState(previewableOutputs[0]?.id || "");

  useEffect(() => {
    if (!previewableOutputs.length) {
      setSelectedOutputId("");
      return;
    }
    if (!previewableOutputs.some((output) => output.id === selectedOutputId)) {
      setSelectedOutputId(previewableOutputs[0].id);
    }
  }, [previewableOutputs, selectedOutputId]);

  if (!previewableOutputs.length) {
    return null;
  }
  const selectedOutput = previewableOutputs.find((output) => output.id === selectedOutputId) || previewableOutputs[0];
  return (
    <div className="visualization-panel">
      <div className="visualization-head">
        <div>
          <h3>Result Visualization</h3>
          <p>Inspect summary reports, plots, and QC artifacts in the browser before downloading.</p>
        </div>
      </div>
      {previewableOutputs.length > 1 ? (
        <div className="preview-picker" role="tablist" aria-label="Result previews">
          {previewableOutputs.map((output) => (
            <button
              key={output.id}
              type="button"
              role="tab"
              className={`preview-pill ${output.id === selectedOutput.id ? "active" : ""}`}
              aria-selected={output.id === selectedOutput.id}
              onClick={() => setSelectedOutputId(output.id)}
            >
              {previewLabel(output)}
            </button>
          ))}
        </div>
      ) : null}
      <div className="visualization-grid">
        <OutputPreview job={job} output={selectedOutput} />
      </div>
    </div>
  );
}

function OutputPreview({ job, output }) {
  const [url, setUrl] = useState("");
  const [htmlDoc, setHtmlDoc] = useState("");
  const [error, setError] = useState("");
  const kind = previewKind(output.file_name);

  useEffect(() => {
    let revoked = false;
    let objectUrls = [];
    async function loadPreview() {
      try {
        setError("");
        setUrl("");
        setHtmlDoc("");
        if (kind === "html") {
          const preview = await buildHtmlPreviewDocument(job, output);
          objectUrls = preview.objectUrls;
          if (!revoked) {
            setHtmlDoc(preview.html);
          }
          return;
        }
        const blob = await fetchOutputBlob(job.id, output);
        const typedBlob =
          kind === "image" && output.file_name.toLowerCase().endsWith(".svg")
            ? new Blob([blob], { type: "image/svg+xml" })
            : blob;
        const objectUrl = window.URL.createObjectURL(typedBlob);
        objectUrls = [objectUrl];
        if (!revoked) {
          setUrl(objectUrl);
        }
      } catch (err) {
        if (!revoked) {
          setError(err.message);
        }
      }
    }
    loadPreview();
    return () => {
      revoked = true;
      for (const objectUrl of objectUrls) {
        window.URL.revokeObjectURL(objectUrl);
      }
    };
  }, [job.id, output, kind]);

  if (error) {
    return <div className="alert alert-danger">{error}</div>;
  }
  if (!url && !htmlDoc) {
    return <div className="preview-loading">Loading {output.file_name}</div>;
  }
  return (
    <figure className="output-preview">
      <figcaption>{output.file_name}</figcaption>
      {kind === "html" ? (
        <iframe title={output.file_name} srcDoc={htmlDoc} />
      ) : (
        <img src={url} alt={output.file_name} />
      )}
    </figure>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AuthContextProvider>
        {({ user, setUser, loading }) => (
          <Shell user={user} setUser={setUser}>
            <Routes>
              <Route path="/login" element={<LoginPage setUser={setUser} />} />
              <Route path="/register" element={<RegisterPage />} />
              <Route path="/auth/confirm-email" element={<ConfirmEmailPage />} />
              <Route path="/password-reset" element={<PasswordResetPage />} />
              <Route path="/auth/reset-password" element={<PasswordResetPage />} />
              <Route path="/" element={<RequireAuth user={user} loading={loading}><DashboardPage /></RequireAuth>} />
              <Route path="/tools/:toolKey/functions/:functionKey" element={<RequireAuth user={user} loading={loading}><FunctionPage /></RequireAuth>} />
              <Route path="*" element={<Navigate to="/" replace />} />
            </Routes>
          </Shell>
        )}
      </AuthContextProvider>
    </BrowserRouter>
  );
}
