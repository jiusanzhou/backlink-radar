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
  flow_url: string;
};

export type SubmissionPriority = {
  score: number;
  observed: number;
  total: number;
};

export type CandidateRecord = {
  host: string;
  added_date: string;
  suggested_category: string;
  suggested_fee: string;
  suggested_login: string;
  probe_status: string;
  probe_http: string;
  probe_title: string;
  ai_signal: string;
  submit_probe: string;
  probed_date: string;
  submit_http: string;
  submit_title: string;
  submit_lang: string;
  submit_form: string;
  probe_category: string;
  probe_fee: string;
  probe_login: string;
  submission_priority: SubmissionPriority;
  flow_url: string;
};

export type FormulaDimension = {
  dimension: string;
  values: Array<{ value: string; points: number }>;
};

export type RadarSnapshot = {
  schema_version: number;
  records: MeasuredRecord[];
  candidate_records: CandidateRecord[];
  summary: {
    total: number;
    live: number;
    submitted: number;
    dead: number;
    categories: string[];
  };
  candidates: {
    total: number;
    probed: number;
    reachable: number;
    submit_entry: number;
    eligible: number;
    withheld: number;
    ai_submit: number;
    pending: number;
    status_counts: Record<string, number>;
  };
  snapshots: {
    measured: string | null;
    candidates: string | null;
    candidates_oldest: string | null;
  };
  formula: FormulaDimension[];
  max_score: number;
  tier_threshold: number;
  candidate_formula: FormulaDimension[];
  candidate_max_score: number;
  candidate_score_version: string;
};
