export type MeasuredRecord = {
  host: string;
  target_site: string;
  category: string;
  fee: string;
  login: string;
  status: string;
  rel: string;
  submit_url: string;
  verified_date: string;
  evidence_url: string;
  ai_related: string;
  notes: string;
  score: number;
};

export type FormulaDimension = {
  dimension: string;
  values: Array<{ value: string; points: number }>;
};

export type RadarSnapshot = {
  schema_version: number;
  records: MeasuredRecord[];
  summary: {
    total: number;
    live: number;
    submitted: number;
    dead: number;
    categories: string[];
  };
  candidates: {
    total: number;
    reachable: number;
    submit_entry: number;
    ai_submit: number;
    pending: number;
  };
  snapshots: {
    measured: string | null;
    candidates: string | null;
  };
  formula: FormulaDimension[];
  max_score: number;
  tier_threshold: number;
};
