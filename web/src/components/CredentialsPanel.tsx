import * as Dialog from "@radix-ui/react-dialog";
import { motion } from "framer-motion";
import { X } from "lucide-react";
import { useEffect, useState } from "react";
import { api } from "../api";
import type { CredentialsStatus } from "../types";

type Props = {
  current: CredentialsStatus | null;
  onClose: () => void;
  onSaved: () => void | Promise<void>;
  onCleared: () => void | Promise<void>;
};

export function CredentialsPanel({ current, onClose, onSaved, onCleared }: Props) {
  const [mode, setMode] = useState<"profile" | "keys">(current?.mode ?? "keys");
  const [region, setRegion] = useState(current?.region ?? "us-east-1");
  const [profile, setProfile] = useState(current?.profile ?? "default");
  const [accessKey, setAccessKey] = useState("");
  const [secretKey, setSecretKey] = useState("");
  const [sessionToken, setSessionToken] = useState("");
  const [modelId, setModelId] = useState(current?.bedrock_model_id ?? "");
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const [success, setSuccess] = useState<string | null>(null);

  useEffect(() => { setError(null); setSuccess(null); }, [mode]);

  const handleSave = async () => {
    setError(null); setSuccess(null); setSaving(true);
    try {
      const res = await api.saveCredentials({
        region, mode,
        profile: mode === "profile" ? profile : undefined,
        access_key_id: mode === "keys" ? accessKey : undefined,
        secret_access_key: mode === "keys" ? secretKey : undefined,
        session_token: mode === "keys" && sessionToken ? sessionToken : undefined,
        bedrock_model_id: modelId || undefined,
      });
      setSuccess(`Validado — ARN: ${res.identity.arn}`);
      await onSaved();
    } catch (e) {
      setError((e as Error).message);
    } finally { setSaving(false); }
  };

  const handleClear = async () => {
    if (!confirm("Remover credenciais salvas no .env?")) return;
    setError(null); setSaving(true);
    try {
      await api.deleteCredentials();
      await onCleared();
      setSuccess("Credenciais removidas.");
    } catch (e) { setError((e as Error).message); }
    finally { setSaving(false); }
  };

  return (
    <Dialog.Root open onOpenChange={(v) => !v && onClose()}>
      <Dialog.Portal>
        <Dialog.Overlay asChild>
          <motion.div className="modal-backdrop" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} />
        </Dialog.Overlay>
        <Dialog.Content asChild>
          <motion.div
            className="modal"
            initial={{ opacity: 0, scale: 0.96, y: 12 }}
            animate={{ opacity: 1, scale: 1, y: 0 }}
            exit={{ opacity: 0, scale: 0.96, y: 12 }}
            transition={{ type: "spring", damping: 26, stiffness: 320 }}
          >
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 12 }}>
              <Dialog.Title style={{ margin: 0, fontSize: 17, fontWeight: 700 }}>
                Configurar AWS
              </Dialog.Title>
              <Dialog.Close asChild>
                <button className="icon-btn" onClick={onClose} disabled={saving}><X size={15} /></button>
              </Dialog.Close>
            </div>

            <div className="warn">
              Credenciais ficam em <code>.env</code> local (nunca trafegam). Permissões mínimas:{" "}
              <code>bedrock:InvokeModel</code> + <code>sts:GetCallerIdentity</code>. Validado via STS antes de salvar.
            </div>

            {error   && <div className="banner error">{error}</div>}
            {success && <div className="banner success">{success}</div>}

            {current?.configured && (
              <div className="banner info">
                Configurado: <strong>{current.mode}</strong> · {current.region}
                {current.access_key_preview && ` · ${current.access_key_preview}`}
                {current.profile && ` · ${current.profile}`}
              </div>
            )}

            <div className="mode-toggle">
              <button className={mode === "keys" ? "active" : ""} onClick={() => setMode("keys")}>Access Keys</button>
              <button className={mode === "profile" ? "active" : ""} onClick={() => setMode("profile")}>Profile (~/.aws)</button>
            </div>

            <div className="field">
              <label>Região</label>
              <input value={region} onChange={(e) => setRegion(e.target.value)} placeholder="us-east-1" />
            </div>

            {mode === "profile" ? (
              <div className="field">
                <label>Nome do profile</label>
                <input value={profile} onChange={(e) => setProfile(e.target.value)} placeholder="default" />
              </div>
            ) : (
              <>
                <div className="field">
                  <label>AWS_ACCESS_KEY_ID</label>
                  <input value={accessKey} onChange={(e) => setAccessKey(e.target.value)} placeholder="AKIA..." autoComplete="off" />
                </div>
                <div className="field">
                  <label>AWS_SECRET_ACCESS_KEY</label>
                  <input value={secretKey} onChange={(e) => setSecretKey(e.target.value)} type="password" placeholder="••••••••" autoComplete="off" />
                </div>
                <div className="field">
                  <label>AWS_SESSION_TOKEN (opcional)</label>
                  <input value={sessionToken} onChange={(e) => setSessionToken(e.target.value)} placeholder="Apenas se usando STS temporário" autoComplete="off" />
                </div>
              </>
            )}

            <div className="field">
              <label>BEDROCK_MODEL_ID (opcional)</label>
              <input value={modelId} onChange={(e) => setModelId(e.target.value)} placeholder="us.anthropic.claude-haiku-4-5-20251001-v1:0" />
            </div>

            <div className="actions">
              {current?.configured && <button className="danger" onClick={handleClear} disabled={saving}>Limpar</button>}
              <Dialog.Close asChild><button onClick={onClose} disabled={saving}>Cancelar</button></Dialog.Close>
              <button className="primary" onClick={handleSave} disabled={saving}>
                {saving ? "Validando..." : "Salvar e validar"}
              </button>
            </div>
          </motion.div>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}
