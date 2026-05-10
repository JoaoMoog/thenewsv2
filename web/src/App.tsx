import { AnimatePresence, motion } from "framer-motion";
import { Newspaper, Play, RefreshCw, Settings } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "./api";
import { ConfigEditor } from "./components/ConfigEditor";
import { CredentialsPanel } from "./components/CredentialsPanel";
import { DigestList } from "./components/DigestList";
import { DigestView } from "./components/DigestView";
import { SearchBar } from "./components/SearchBar";
import { DigestSkeleton } from "./components/Skeleton";
import { SortToggle } from "./components/SortToggle";
import { TopicFilter } from "./components/TopicFilter";
import { ToastStack, useToasts } from "./components/Toast";
import type { CredentialsStatus, Digest, RunStatus, SortMode } from "./types";

export default function App() {
  const [dates, setDates] = useState<string[]>([]);
  const [selectedDate, setSelectedDate] = useState<string | null>(null);
  const [digest, setDigest] = useState<Digest | null>(null);
  const [loadingDigest, setLoadingDigest] = useState(false);

  const [search, setSearch] = useState("");
  const [sort, setSort] = useState<SortMode>("relevance");
  const [selectedTopics, setSelectedTopics] = useState<Set<string>>(new Set());

  const [creds, setCreds] = useState<CredentialsStatus | null>(null);
  const [showCreds, setShowCreds] = useState(false);
  const [showConfig, setShowConfig] = useState(false);

  const [activeRun, setActiveRun] = useState<RunStatus | null>(null);

  const { toasts, addToast, dismiss } = useToasts();

  const refreshIndex = useCallback(async () => {
    try {
      const idx = await api.fetchDigestIndex();
      setDates(idx.dates);
      setSelectedDate((cur) => cur ?? idx.dates[0] ?? null);
    } catch (e) {
      addToast("error", `Falha ao listar digests: ${(e as Error).message}`);
    }
  }, [addToast]);

  const refreshCreds = useCallback(async () => {
    try {
      const status = await api.fetchCredentials();
      setCreds(status);
    } catch (e) {
      addToast("error", `Falha ao consultar credenciais: ${(e as Error).message}`);
    }
  }, [addToast]);

  useEffect(() => {
    refreshIndex();
    refreshCreds();
  }, [refreshIndex, refreshCreds]);

  useEffect(() => {
    if (!selectedDate) { setDigest(null); return; }
    setLoadingDigest(true);
    api
      .fetchDigest(selectedDate)
      .then((d) => { setDigest(d); setSelectedTopics(new Set()); })
      .catch((e) => addToast("error", `Falha ao carregar ${selectedDate}: ${(e as Error).message}`))
      .finally(() => setLoadingDigest(false));
  }, [selectedDate, addToast]);

  useEffect(() => {
    if (!activeRun || activeRun.status === "success" || activeRun.status === "error") return;
    const timer = setInterval(async () => {
      try {
        const r = await api.fetchRun(activeRun.id);
        setActiveRun(r);
        if (r.status === "success") {
          await refreshIndex();
          addToast("success", "Pipeline concluído! Novo digest disponível.");
        }
        if (r.status === "error") {
          addToast("error", `Pipeline falhou: ${r.error ?? "erro desconhecido"}${r.error_kind === "credentials" ? " — configure credenciais AWS." : ""}`);
        }
      } catch (e) {
        clearInterval(timer);
        addToast("error", `Falha ao consultar run: ${(e as Error).message}`);
      }
    }, 2000);
    return () => clearInterval(timer);
  }, [activeRun, refreshIndex, addToast]);

  const triggerRun = async () => {
    try {
      const { run_id } = await api.triggerRun(false, null);
      setActiveRun({ id: run_id, status: "queued" });
      addToast("info", "Pipeline iniciado...");
    } catch (e) {
      addToast("error", `Falha ao disparar run: ${(e as Error).message}`);
    }
  };

  const allTopics = useMemo(
    () => (digest ? digest.topics.map((t) => t.topic) : []),
    [digest],
  );

  const runActive = activeRun?.status === "running" || activeRun?.status === "queued";

  return (
    <div className="app">
      <header className="header">
        <h1 className="icon-inline"><Newspaper size={20} /> TheNews</h1>
        <div className="controls">
          {runActive && (
            <motion.span
              className="run-indicator icon-inline"
              animate={{ opacity: [1, 0.4, 1] }}
              transition={{ duration: 1.2, repeat: Infinity }}
            >
              <RefreshCw size={13} className="spin" /> rodando
            </motion.span>
          )}
          <button
            className="icon-inline"
            onClick={triggerRun}
            disabled={!creds?.configured || runActive}
            title={!creds?.configured ? "Configure credenciais AWS primeiro" : runActive ? "Pipeline em execução" : "Rodar pipeline agora"}
          >
            {runActive ? <><RefreshCw size={13} className="spin" /> Rodando...</> : <><Play size={13} /> Rodar agora</>}
          </button>
          <button className="icon-inline" onClick={() => setShowConfig(true)}><Settings size={14} /> Configurações</button>
          <button
            onClick={() => setShowCreds(true)}
            className={creds?.configured ? "" : "primary"}
          >
            {creds?.configured ? `AWS: ${creds.region}` : "Configurar AWS"}
          </button>
        </div>
      </header>

      <aside className="sidebar">
        <h2>Digests</h2>
        <DigestList dates={dates} selected={selectedDate} onSelect={setSelectedDate} />
      </aside>

      <main className="main">
        {!creds?.configured && (
          <motion.div
            className="banner info"
            initial={{ opacity: 0, y: -8 }}
            animate={{ opacity: 1, y: 0 }}
          >
            Credenciais AWS não configuradas. Clique em <strong>Configurar AWS</strong>.
          </motion.div>
        )}

        {!selectedDate && !loadingDigest && (
          <div className="empty">
            {dates.length === 0
              ? "Nenhum digest ainda. Configure credenciais e clique em Rodar agora."
              : "Selecione um digest na barra lateral."}
          </div>
        )}

        <AnimatePresence mode="wait">
          {loadingDigest && (
            <motion.div key="skeleton" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
              <DigestSkeleton />
            </motion.div>
          )}

          {digest && !loadingDigest && (
            <motion.div key={digest.date} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
              <div className="toolbar">
                <SearchBar value={search} onChange={setSearch} />
                <SortToggle value={sort} onChange={setSort} />
              </div>
              <TopicFilter topics={allTopics} selected={selectedTopics} onChange={setSelectedTopics} />
              <DigestView digest={digest} search={search} sort={sort} selectedTopics={selectedTopics} onToast={addToast} />
            </motion.div>
          )}
        </AnimatePresence>
      </main>

      <AnimatePresence>
        {showCreds && (
          <CredentialsPanel
            current={creds}
            onClose={() => setShowCreds(false)}
            onSaved={async () => { await refreshCreds(); setShowCreds(false); addToast("success", "Credenciais salvas e validadas!"); }}
            onCleared={() => { refreshCreds(); addToast("info", "Credenciais removidas."); }}
          />
        )}
      </AnimatePresence>

      <ConfigEditor
        open={showConfig}
        onClose={() => setShowConfig(false)}
        onSaved={(msg) => addToast("success", msg)}
        onError={(msg) => addToast("error", msg)}
      />

      <ToastStack toasts={toasts} onDismiss={dismiss} />
    </div>
  );
}
