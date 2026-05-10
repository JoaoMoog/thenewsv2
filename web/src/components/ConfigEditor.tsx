import {
  DndContext,
  DragEndEvent,
  KeyboardSensor,
  PointerSensor,
  closestCenter,
  useSensor,
  useSensors,
} from "@dnd-kit/core";
import {
  SortableContext,
  arrayMove,
  sortableKeyboardCoordinates,
  useSortable,
  verticalListSortingStrategy,
} from "@dnd-kit/sortable";
import { CSS } from "@dnd-kit/utilities";
import * as Dialog from "@radix-ui/react-dialog";
import { AnimatePresence, motion } from "framer-motion";
import { Copy, GripVertical, Plus, Settings, Trash2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { AppConfig, TopicConfig } from "../types";

const KNOWN_LANGS = ["pt", "en", "es", "de", "fr", "it", "ja", "zh"];

type Props = {
  open: boolean;
  onClose: () => void;
  onSaved: (msg: string) => void;
  onError: (msg: string) => void;
};

type DraftTopic = TopicConfig & { _id: string };

function uid() {
  return Math.random().toString(36).slice(2);
}

function topoToDraft(t: TopicConfig): DraftTopic {
  return { ...t, _id: uid() };
}

function SortableTopicRow({
  topic,
  index,
  defaults,
  onChange,
  onRemove,
  onDuplicate,
}: {
  topic: DraftTopic;
  index: number;
  defaults: AppConfig["defaults"];
  onChange: (t: DraftTopic) => void;
  onRemove: () => void;
  onDuplicate: () => void;
}) {
  const { attributes, listeners, setNodeRef, transform, transition, isDragging } = useSortable({
    id: topic._id,
  });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
    opacity: isDragging ? 0.5 : 1,
  };

  const [queryInput, setQueryInput] = useState("");

  const addQuery = () => {
    const q = queryInput.trim();
    if (!q) return;
    onChange({ ...topic, queries: [...topic.queries, q] });
    setQueryInput("");
  };

  const removeQuery = (i: number) => {
    onChange({ ...topic, queries: topic.queries.filter((_, idx) => idx !== i) });
  };

  const toggleLang = (lang: string) => {
    const cur = topic.languages.length ? topic.languages : defaults.languages;
    const next = cur.includes(lang) ? cur.filter((l) => l !== lang) : [...cur, lang];
    onChange({ ...topic, languages: next.length ? next : cur });
  };

  const effectiveLangs = topic.languages.length ? topic.languages : defaults.languages;

  return (
    <div ref={setNodeRef} style={style} className="topic-row">
      <div className="topic-row-head">
        <span className="drag-handle" {...attributes} {...listeners} title="Arrastar">
          <GripVertical size={15} />
        </span>
        <span className="topic-index">{index + 1}</span>
        <input
          className="topic-name-input"
          value={topic.name}
          placeholder="Nome do tópico"
          onChange={(e) => onChange({ ...topic, name: e.target.value })}
        />
        <div className="topic-row-actions">
          <button className="icon-btn" onClick={onDuplicate} title="Duplicar"><Copy size={13} /></button>
          <button className="icon-btn danger" onClick={onRemove} title="Remover"><Trash2 size={13} /></button>
        </div>
      </div>

      <div className="topic-queries">
        {topic.queries.map((q, i) => (
          <span key={i} className="query-chip">
            {q}
            <button onClick={() => removeQuery(i)}><X size={10} /></button>
          </span>
        ))}
        <div className="query-add">
          <input
            value={queryInput}
            onChange={(e) => setQueryInput(e.target.value)}
            placeholder="+ query (Enter para adicionar)"
            onKeyDown={(e) => {
              if (e.key === "Enter") { e.preventDefault(); addQuery(); }
            }}
          />
          <button onClick={addQuery}><Plus size={13} /></button>
        </div>
      </div>

      <div className="topic-langs">
        <span className="field-label">Idiomas:</span>
        {KNOWN_LANGS.map((lang) => (
          <label key={lang} className="lang-check">
            <input
              type="checkbox"
              checked={effectiveLangs.includes(lang)}
              onChange={() => toggleLang(lang)}
            />
            {lang}
          </label>
        ))}
      </div>

      <div className="topic-max">
        <span className="field-label">Máx. artigos:</span>
        <input
          type="number"
          min={1}
          max={200}
          value={topic.max_articles || defaults.max_articles_per_topic}
          style={{ width: 64 }}
          onChange={(e) =>
            onChange({ ...topic, max_articles: Math.max(1, parseInt(e.target.value) || 1) })
          }
        />
      </div>
    </div>
  );
}

export function ConfigEditor({ open, onClose, onSaved, onError }: Props) {
  const [topics, setTopics] = useState<DraftTopic[]>([]);
  const [defaults, setDefaults] = useState<AppConfig["defaults"]>({
    lookback_hours: 24,
    max_articles_per_topic: 10,
    languages: ["pt", "en"],
    dedup_ttl_days: 30,
  });
  const [saving, setSaving] = useState(false);
  const [loading, setLoading] = useState(false);
  const dirty = useRef(false);

  useEffect(() => {
    if (!open) return;
    setLoading(true);
    api
      .fetchConfig()
      .then((cfg) => {
        setDefaults(cfg.defaults);
        setTopics(cfg.topics.map(topoToDraft));
        dirty.current = false;
      })
      .catch((e) => onError(`Falha ao carregar config: ${(e as Error).message}`))
      .finally(() => setLoading(false));
  }, [open, onError]);

  const sensors = useSensors(
    useSensor(PointerSensor),
    useSensor(KeyboardSensor, { coordinateGetter: sortableKeyboardCoordinates }),
  );

  const handleDragEnd = (event: DragEndEvent) => {
    const { active, over } = event;
    if (over && active.id !== over.id) {
      setTopics((ts) => {
        const from = ts.findIndex((t) => t._id === active.id);
        const to = ts.findIndex((t) => t._id === over.id);
        return arrayMove(ts, from, to);
      });
      dirty.current = true;
    }
  };

  const updateTopic = (id: string, updated: DraftTopic) => {
    setTopics((ts) => ts.map((t) => (t._id === id ? updated : t)));
    dirty.current = true;
  };

  const addTopic = () => {
    setTopics((ts) => [
      ...ts,
      topoToDraft({ name: "", queries: [], languages: [], max_articles: defaults.max_articles_per_topic }),
    ]);
    dirty.current = true;
  };

  const handleSave = async () => {
    const errors: string[] = [];
    topics.forEach((t, i) => {
      if (!t.name.trim()) errors.push(`Tópico ${i + 1}: nome obrigatório.`);
      if (!t.queries.length) errors.push(`Tópico "${t.name || i + 1}": ao menos uma query.`);
    });
    if (!topics.length) errors.push("Ao menos um tópico precisa ser cadastrado.");
    if (errors.length) { onError(errors.join(" ")); return; }

    setSaving(true);
    try {
      await api.saveConfig({
        defaults,
        topics: topics.map(({ _id: _unused, ...t }) => ({
          ...t,
          languages: t.languages.length ? t.languages : defaults.languages,
        })),
      });
      dirty.current = false;
      onSaved("Configuração salva!");
      onClose();
    } catch (e) {
      onError(`Falha ao salvar: ${(e as Error).message}`);
    } finally {
      setSaving(false);
    }
  };

  const handleClose = () => {
    if (dirty.current && !confirm("Fechar sem salvar?")) return;
    onClose();
  };

  return (
    <Dialog.Root open={open} onOpenChange={(v) => !v && handleClose()}>
      <Dialog.Portal>
        <AnimatePresence>
          {open && (
            <>
              <Dialog.Overlay asChild>
                <motion.div
                  className="modal-backdrop"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                />
              </Dialog.Overlay>
              <Dialog.Content asChild>
                <motion.div
                  className="config-panel"
                  initial={{ x: "100%" }}
                  animate={{ x: 0 }}
                  exit={{ x: "100%" }}
                  transition={{ type: "spring", damping: 28, stiffness: 300 }}
                >
                  <div className="config-panel-head">
                    <Dialog.Title className="config-panel-title icon-inline"><Settings size={15} /> Configurações</Dialog.Title>
                    <Dialog.Close asChild>
                      <button className="icon-btn" onClick={handleClose}><X size={15} /></button>
                    </Dialog.Close>
                  </div>

                  {loading ? (
                    <div className="loading" style={{ padding: 32 }}>Carregando...</div>
                  ) : (
                    <div className="config-panel-body">
                      <section className="config-section">
                        <h3>Padrões globais</h3>
                        <div className="defaults-grid">
                          <label>
                            <span>Janela de busca (horas)</span>
                            <input type="number" min={1} max={720} value={defaults.lookback_hours}
                              onChange={(e) => { setDefaults((d) => ({ ...d, lookback_hours: parseInt(e.target.value) || 24 })); dirty.current = true; }} />
                          </label>
                          <label>
                            <span>Artigos por tópico</span>
                            <input type="number" min={1} max={200} value={defaults.max_articles_per_topic}
                              onChange={(e) => { setDefaults((d) => ({ ...d, max_articles_per_topic: parseInt(e.target.value) || 10 })); dirty.current = true; }} />
                          </label>
                          <label>
                            <span>TTL dedup (dias)</span>
                            <input type="number" min={1} max={365} value={defaults.dedup_ttl_days}
                              onChange={(e) => { setDefaults((d) => ({ ...d, dedup_ttl_days: parseInt(e.target.value) || 30 })); dirty.current = true; }} />
                          </label>
                          <div>
                            <span className="field-label">Idiomas padrão:</span>
                            <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginTop: 4 }}>
                              {KNOWN_LANGS.map((lang) => (
                                <label key={lang} className="lang-check">
                                  <input type="checkbox"
                                    checked={defaults.languages.includes(lang)}
                                    onChange={() => {
                                      const cur = defaults.languages;
                                      const next = cur.includes(lang) ? cur.filter((l) => l !== lang) : [...cur, lang];
                                      if (next.length) { setDefaults((d) => ({ ...d, languages: next })); dirty.current = true; }
                                    }} />
                                  {lang}
                                </label>
                              ))}
                            </div>
                          </div>
                        </div>
                      </section>

                      <section className="config-section">
                        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                          <h3>Tópicos ({topics.length})</h3>
                          <button onClick={addTopic} className="primary icon-inline" style={{ fontSize: 12, padding: "4px 10px" }}>
                            <Plus size={13} /> Novo tópico
                          </button>
                        </div>

                        <DndContext sensors={sensors} collisionDetection={closestCenter} onDragEnd={handleDragEnd}>
                          <SortableContext items={topics.map((t) => t._id)} strategy={verticalListSortingStrategy}>
                            {topics.map((topic, i) => (
                              <SortableTopicRow
                                key={topic._id}
                                topic={topic}
                                index={i}
                                defaults={defaults}
                                onChange={(updated) => updateTopic(topic._id, updated)}
                                onRemove={() => { setTopics((ts) => ts.filter((t) => t._id !== topic._id)); dirty.current = true; }}
                                onDuplicate={() => { setTopics((ts) => { const idx = ts.findIndex((t) => t._id === topic._id); const copy = topoToDraft({ ...topic }); const next = [...ts]; next.splice(idx + 1, 0, copy); return next; }); dirty.current = true; }}
                              />
                            ))}
                          </SortableContext>
                        </DndContext>

                        {topics.length === 0 && (
                          <div className="empty" style={{ padding: 24 }}>
                            Nenhum tópico. Clique em "+ Novo tópico".
                          </div>
                        )}
                      </section>
                    </div>
                  )}

                  <div className="config-panel-footer">
                    <button onClick={handleClose} disabled={saving}>Cancelar</button>
                    <button className="primary" onClick={handleSave} disabled={saving || loading}>
                      {saving ? "Salvando..." : "Salvar"}
                    </button>
                  </div>
                </motion.div>
              </Dialog.Content>
            </>
          )}
        </AnimatePresence>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
