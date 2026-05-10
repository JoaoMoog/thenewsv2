export type Article = {
  hash: string;
  title: string;
  url: string;
  source: string;
  published_at: string | null;
  language: string;
  topic: string;
  raw_summary: string;
  ai_summary: string[];
  relevance: number;
  cluster_size: number;
  alternates: { url: string; source: string }[];
  error: string | null;
};

export type TopicDigest = {
  topic: string;
  articles: Article[];
};

export type Digest = {
  date: string;
  total_articles: number;
  topics: TopicDigest[];
  generated_at?: string;
};

export type DigestIndex = {
  dates: string[];
  generated_at: string | null;
};

export type CredentialsStatus = {
  configured: boolean;
  region: string;
  mode: "profile" | "keys" | null;
  profile: string | null;
  access_key_preview: string | null;
  bedrock_model_id: string | null;
};

export type CredentialsPayload = {
  region: string;
  mode: "profile" | "keys";
  profile?: string;
  access_key_id?: string;
  secret_access_key?: string;
  session_token?: string;
  bedrock_model_id?: string;
};

export type RunStatus = {
  id: string;
  status: "queued" | "running" | "success" | "error";
  dry_run?: boolean;
  date?: string | null;
  queued_at?: string;
  started_at?: string;
  finished_at?: string;
  digest_path?: string | null;
  error?: string;
  error_kind?: string;
};

export type SortMode = "relevance" | "date";

// Config types
export type TopicConfig = {
  name: string;
  queries: string[];
  languages: string[];
  max_articles: number;
};

export type ConfigDefaults = {
  lookback_hours: number;
  max_articles_per_topic: number;
  languages: string[];
  dedup_ttl_days: number;
};

export type AppConfig = {
  defaults: ConfigDefaults;
  topics: TopicConfig[];
};

// Toast
export type ToastItem = {
  id: string;
  kind: "success" | "error" | "info";
  message: string;
};

// Digest summary
export type TopicSummary = {
  topic: string;
  summary: string;
};

export type DigestSummary = {
  date: string;
  headline: string;
  key_points: string[];
  topic_summaries: TopicSummary[];
  generated_at: string;
};
