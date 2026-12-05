export type PageKey =
  | "overview"
  | "rooms"
  | "schedule"
  | "congestion"
  | "crowd"
  | "flow"
  | "free"
  | "faculty"
  | "cleaning"
  | "explore"
  | "pipeline"
  | "models"
  | "whatif"
  | "method";

export interface EventRow {
  row_id: string;
  division: string;
  day: string;
  slot_start: string;
  slot_end: string;
  start_hour: number | null;
  end_hour: number | null;
  duration_h: number | null;
  course_code: string;
  subject: string;
  batch: string | null;
  session_type: string;
  event_type: string;
  room: string;
  faculty: string;
  faculty_code: string;
  headcount: number;
  wing: string;
  floor: string;
  needs_review: boolean;
  clean_notes: string;
}

export interface SlotRow {
  day: string;
  hour: number;
  wing: string;
  students_in_class: number;
  rooms_occupied: number;
  room_density: number;
  free_students: number;
  transition_load_in: number;
  btb_penalty: number;
  CCS: number;
}

export interface RoomRow {
  room: string;
  wing: string;
  floor: string;
  utilization: number;
  idle_hours: number;
  avg_headcount: number;
  lab_share: number;
}

export interface FlowRow {
  day: string;
  from_hour: number;
  from_wing: string;
  to_wing: string;
  students: number;
}

export interface ModelRow {
  target: string;
  model: string;
  MAE: number;
  MSE: number;
  RMSE: number;
  R2: number;
  MAPE: number;
  n_eval: number;
}

export interface VenueCrowdResult {
  scope: string;
  model: string;
  MAE: number;
  MSE: number;
  RMSE: number;
  R2: number;
  n_eval: number;
  n_train: number;
  test_start: string;
  test_end: string;
}

export interface VenueCrowdForecast {
  date: string;
  venue: string;
  hour: number;
  day_of_week: string;
  is_weekend: boolean;
  is_exam_period: boolean;
  is_open: boolean;
  capacity: number;
  predicted_people: number;
  crowd_fraction: number;
  crowd_level: string;
  data_origin: string;
}

export interface VenueCrowdValidation {
  date: string;
  venue: string;
  hour: number;
  actual_people: number;
  predicted_people: number;
  residual: number;
  capacity: number;
  model: string;
}

export interface DashboardData {
  events: EventRow[];
  slots: SlotRow[];
  rooms: RoomRow[];
  flows: FlowRow[];
  division_days: Array<Record<string, string | number>>;
  faculty: Array<Record<string, string | number>>;
  quality: Array<Record<string, number>>;
  cleaning_rules: Array<{ rule: string; items: number }>;
  cleaning_log: Array<Record<string, string | number | boolean>>;
  metrics: Array<Record<string, number>>;
  top_slots: SlotRow[];
  model_results: ModelRow[];
  model_features: Array<{ target: string; feature: string; direct_target_component: boolean }>;
  predictions: Array<Record<string, string | number>>;
  suggested_moves: Array<Record<string, string | number | boolean>>;
  room_clusters: Array<Record<string, string | number>>;
  anomalies: Array<Record<string, string | number>>;
  venue_crowd_results: VenueCrowdResult[];
  venue_crowd_validation: VenueCrowdValidation[];
  venue_crowd_forecast: VenueCrowdForecast[];
  venue_crowd_features: Array<{ feature: string; importance: number }>;
  venue_crowd_dataset: {
    rows: number;
    from: string;
    through: string;
    venues: string[];
    origin: string;
  };
  venue_crowd_sample: Array<Record<string, string | number | boolean>>;
  assumptions: Record<string, unknown>;
}

export interface AvailabilityRoom extends RoomRow {
  available: boolean;
  capacity: number;
  capacity_is_assumption: boolean;
  conflicts: Array<{
    division: string;
    course_code: string;
    start_hour: number;
    end_hour: number;
    faculty: string;
  }>;
}

export interface ScenarioResult {
  valid: boolean;
  reason: string;
  before_peak_ccs?: number;
  after_peak_ccs?: number;
  delta_peak_ccs?: number;
  verdict?: string;
}

export interface ScenarioRecord {
  scenario_id: string;
  created_at: string;
  event_id: string;
  new_day: string;
  new_hour: number;
  new_room: string;
  valid: boolean;
  reason: string;
  before_peak_ccs?: number;
  after_peak_ccs?: number;
  delta_peak_ccs?: number;
  verdict?: string;
}
