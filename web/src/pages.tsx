import { useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import {
  Activity,
  ArrowDownRight,
  ArrowUpRight,
  BrainCircuit,
  CalendarDays,
  Check,
  ChevronRight,
  CircleAlert,
  Clock3,
  Database,
  DoorOpen,
  Download,
  LoaderCircle,
  Search,
  Sparkles,
  UsersRound,
  WandSparkles,
  Workflow,
  X,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  getAvailability,
  getScenarios,
  runPipeline,
  saveScenario,
} from "./api";
import type {
  AvailabilityRoom,
  DashboardData,
  EventRow,
  ModelRow,
  ScenarioRecord,
  ScenarioResult,
  PageKey,
  VenueCrowdForecast,
} from "./types";

const DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];
const HOURS = Array.from({ length: 10 }, (_, index) => index + 8);
const COLORS = ["#cfe4e1", "#f7cde0", "#ffe4a3", "#d9c9e6", "#d7e8f4"];

function Panel({
  title,
  subtitle,
  action,
  className = "",
  children,
}: {
  title: string;
  subtitle?: string;
  action?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  return (
    <section className={`panel ${className}`}>
      <div className="panel-heading">
        <div>
          <h3>{title}</h3>
          {subtitle && <p>{subtitle}</p>}
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}

function StatCard({
  label,
  value,
  note,
  tint = "mint",
  icon,
}: {
  label: string;
  value: string | number;
  note?: string;
  tint?: string;
  icon?: ReactNode;
}) {
  return (
    <div className={`stat-card tint-${tint}`}>
      <div className="stat-top"><span>{label}</span>{icon && <span className="stat-icon">{icon}</span>}</div>
      <strong>{value}</strong>
      {note && <span className="stat-note">{note}</span>}
    </div>
  );
}

function SelectField({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: Array<string | { value: string; label: string }>;
}) {
  return (
    <label className="field">
      <span>{label}</span>
      <select value={value} onChange={(event) => onChange(event.target.value)}>
        {options.map((option) => typeof option === "string"
          ? <option key={option} value={option}>{option}</option>
          : <option key={option.value} value={option.value}>{option.label}</option>)}
      </select>
    </label>
  );
}

function AssumptionBadge() {
  return <span className="assumption-badge"><CircleAlert size={12} /> assumption-based</span>;
}

function DownloadButton({ rows, filename }: { rows: object[]; filename: string }) {
  const download = () => {
    const columns = [...new Set(rows.flatMap((row) => Object.keys(row)))];
    const escape = (value: unknown) => `"${String(value ?? "").replaceAll('"', '""')}"`;
    const csv = [columns.map(escape).join(","), ...rows.map((row) =>
      columns.map((column) => escape((row as Record<string, unknown>)[column])).join(","))]
      .join("\r\n");
    const url = URL.createObjectURL(new Blob([csv], { type: "text/csv" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    anchor.click();
    URL.revokeObjectURL(url);
  };
  return (
    <button className="button button-quiet button-small" onClick={download} disabled={!rows.length}>
      <Download size={14} /> Export
    </button>
  );
}

function Heatmap({ data }: { data: DashboardData["slots"] }) {
  const overall = data.filter((row) => row.wing === "ALL");
  const maximum = Math.max(...overall.map((row) => row.CCS), 1);
  const scoreAt = new Map(overall.map((row) => [`${row.day}-${row.hour}`, row.CCS]));
  return (
    <div className="heatmap-wrap">
      <div className="heatmap-grid">
        <span className="heatmap-corner" />
        {HOURS.map((hour) => <span className="heatmap-hour" key={hour}>{hour}</span>)}
        {DAYS.map((day) => (
          <div className="heatmap-row" key={day}>
            <span className="heatmap-day">{day.slice(0, 3)}</span>
            {HOURS.map((hour) => {
              const score = scoreAt.get(`${day}-${hour}`) ?? 0;
              return (
                <span
                  key={hour}
                  className="heatmap-cell"
                  title={`${day} ${hour}:00 · CCS ${score.toFixed(1)}`}
                  style={{ backgroundColor: `rgba(236, 142, 165, ${0.08 + score / maximum * 0.78})` }}
                />
              );
            })}
          </div>
        ))}
      </div>
      <div className="heatmap-legend"><span>Lower pressure</span><i /><i /><i /><i /><span>Higher</span></div>
    </div>
  );
}

function EventCard({ event, onClick }: { event: EventRow; onClick?: () => void }) {
  return (
    <button className="event-card" onClick={onClick} disabled={!onClick}>
      <span className={`event-dot ${event.event_type}`} />
      <span className="event-card-main">
        <strong>{event.course_code} {event.batch && <small>{event.batch}</small>}</strong>
        <span>{event.division} · {event.faculty || "Faculty not listed"}</span>
      </span>
      <span className="event-card-time">{event.slot_start}<br /><small>{event.room}</small></span>
      {event.needs_review && <span className="review-dot" title="Needs review" />}
    </button>
  );
}

export function OverviewPage({ data, go }: { data: DashboardData; go: (page: PageKey) => void }) {
  const quality = data.quality[0] ?? {};
  const dayEvents = new Map<string, number>();
  data.events.forEach((event) => dayEvents.set(event.day, (dayEvents.get(event.day) ?? 0) + 1));
  const busiestDays = [...dayEvents.entries()].sort((a, b) => b[1] - a[1]).slice(0, 4);
  const today = DAYS[new Date().getDay() === 0 ? 6 : new Date().getDay() - 1];
  const todayTop = data.events.filter((event) => event.day === today).slice(0, 4);
  const peak = data.top_slots[0];
  return (
    <div className="overview-layout">
      <div className="overview-main">
        <div className="stats-grid">
          <StatCard label="Scheduled sessions" value={data.events.length} note="Across this timetable" tint="mint" icon={<CalendarDays size={16} />} />
          <StatCard label="Classrooms" value={data.rooms.length} note="Named rooms in the file" tint="pink" icon={<DoorOpen size={16} />} />
          <StatCard label="Divisions" value={new Set(data.events.map((event) => event.division)).size} note="Six divisions represented" tint="yellow" icon={<UsersRound size={16} />} />
          <StatCard label="Trusted rows" value={`${Number(quality.trusted_pct ?? 0).toFixed(1)}%`} note={`${quality.rows_flagged ?? 0} rows need review`} tint="lavender" icon={<Check size={16} />} />
        </div>

        <Panel title="Campus congestion at a glance" subtitle="Day × hour score from the timetable · 0–100">
          <Heatmap data={data.slots} />
        </Panel>

        <div className="section-title-inline"><div><h3>Peak moments</h3><p>Slots with the highest combined schedule pressure</p></div><span className="pill pill-soft">{data.top_slots.length} highlights</span></div>
        <div className="peak-list">
          {data.top_slots.slice(0, 4).map((slot, index) => (
            <div className={`peak-card peak-${index}`} key={`${slot.day}-${slot.hour}`}>
              <span className="peak-rank">0{index + 1}</span>
              <div><strong>{slot.day} · {String(slot.hour).padStart(2, "0")}:00</strong><span>{slot.students_in_class} assumed scheduled students · {slot.rooms_occupied} rooms</span></div>
              <span className="peak-score">{Number(slot.CCS).toFixed(1)}</span>
            </div>
          ))}
        </div>
      </div>

      <aside className="overview-rail">
        <Panel title="Today’s schedule" subtitle={today}>
          <div className="schedule-peek">
            {todayTop.length ? todayTop.map((event) => <EventCard key={event.row_id} event={event} />) :
              <p className="empty-note">No events are listed for this weekday in the timetable.</p>}
          </div>
          <button className="text-link" onClick={() => go("schedule")}>Explore timetable <ChevronRight size={15} /></button>
        </Panel>

        <Panel title="Quick room finder" subtitle="Check a room before you plan a change">
          <div className="quick-room-spotlight">
            <span className="round-icon mint-icon"><DoorOpen size={19} /></span>
            <div><strong>{data.rooms.length} rooms indexed</strong><span>Search free rooms by day and hour</span></div>
          </div>
          <button className="button button-dark full-width" onClick={() => go("rooms")}>Find an available room <ArrowUpRight size={15} /></button>
          <p className="fine-print"><AssumptionBadge /> Capacity uses the configured default.</p>
        </Panel>

        <Panel title="At a glance" subtitle="The shape of the current data">
          <div className="mini-bar-list">
            {busiestDays.map(([day, count], index) => (
              <div className="mini-bar-row" key={day}>
                <span>{day.slice(0, 3)}</span><div className="mini-bar"><i style={{ width: `${count / Math.max(...busiestDays.map((item) => item[1])) * 100}%`, background: COLORS[index] }} /></div><strong>{count}</strong>
              </div>
            ))}
          </div>
          {peak && <div className="peak-callout"><Sparkles size={16} /><span>Peak score is <b>{Number(peak.CCS).toFixed(1)}</b> at {peak.day} {peak.hour}:00.</span></div>}
        </Panel>
      </aside>
    </div>
  );
}

export function RoomFinderPage({ data }: { data: DashboardData }) {
  const [day, setDay] = useState("Monday");
  const [hour, setHour] = useState(8);
  const [duration, setDuration] = useState(1);
  const [wing, setWing] = useState("All wings");
  const [query, setQuery] = useState("");
  const [rooms, setRooms] = useState<AvailabilityRoom[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [searched, setSearched] = useState(false);
  const wings = ["All wings", ...new Set(data.rooms.map((room) => room.wing))];

  async function findRooms() {
    setLoading(true);
    setError("");
    setSearched(true);
    try {
      setRooms(await getAvailability({ day, hour, duration, wing, query }));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Room search failed.");
    } finally {
      setLoading(false);
    }
  }

  const availableCount = rooms.filter((room) => room.available).length;
  return (
    <div className="page-stack">
      <div className="finder-banner">
        <div className="finder-copy"><span className="round-icon white-icon"><DoorOpen size={20} /></span><div><h3>Room finder</h3><p>Choose when you need space. We’ll show only rooms without a scheduled event.</p></div></div>
        <AssumptionBadge />
      </div>
      <Panel title="When and where?" subtitle="Search by timetable availability, then open a room card to see what is occupying it.">
        <div className="filter-grid room-filter-grid">
          <SelectField label="Day" value={day} onChange={setDay} options={DAYS} />
          <SelectField label="Start time" value={`${String(hour).padStart(2, "0")}:00`} onChange={(value) => setHour(Number(value.slice(0, 2)))} options={HOURS.map((value) => `${String(value).padStart(2, "0")}:00`)} />
          <SelectField label="Duration" value={String(duration)} onChange={(value) => setDuration(Number(value))} options={["1", "2", "3", "4"].map((value) => ({ value, label: `${value} hour${value === "1" ? "" : "s"}` }))} />
          <SelectField label="Wing" value={wing} onChange={setWing} options={wings} />
          <label className="field room-query"><span>Room ID (optional)</span><div className="field-search"><Search size={15} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="e.g. 1324" /></div></label>
          <button className="button button-dark search-rooms-button" onClick={() => void findRooms()} disabled={loading}>
            {loading ? <LoaderCircle className="spin" size={16} /> : <Search size={16} />} Find available rooms
          </button>
        </div>
      </Panel>
      {error && <div className="inline-error"><CircleAlert size={16} />{error}</div>}
      {searched && !error && (
        <Panel title={loading ? "Checking rooms…" : `${availableCount} rooms available`} subtitle={`${day}, ${String(hour).padStart(2, "0")}:00–${String(hour + duration).padStart(2, "0")}:00 · ${wing}`}>
          {loading ? <div className="loading-inline"><span className="loader" /> Checking room schedule…</div> :
            <div className="room-results">
              {rooms.filter((room) => room.available).map((room) => <RoomCard key={room.room} room={room} />)}
              {!availableCount && <div className="empty-state"><DoorOpen size={25} /><strong>No free rooms match that search.</strong><span>Try a different hour, wing, or room number.</span></div>}
            </div>}
        </Panel>
      )}
      {!searched && <div className="room-tip"><Sparkles size={18} /><div><strong>Find a quiet slot, not just an empty row.</strong><span>Availability checks the full requested duration against overlapping scheduled sessions.</span></div></div>}
    </div>
  );
}

function RoomCard({ room }: { room: AvailabilityRoom }) {
  const [expanded, setExpanded] = useState(false);
  return (
    <button className={`room-card ${room.available ? "room-free" : "room-busy"}`} onClick={() => setExpanded(!expanded)}>
      <span className="room-card-top"><span className="room-door"><DoorOpen size={18} /></span><span className={`status-pill ${room.available ? "status-free" : "status-busy"}`}>{room.available ? "Available" : "Occupied"}</span></span>
      <strong className="room-number">{room.room}</strong>
      <span className="room-meta">{room.wing} <i /> Floor {room.floor}</span>
      <div className="room-card-bottom"><span>Capacity <b>{room.capacity}</b> <small>assumed</small></span><span>{Math.round(room.utilization * 100)}% used</span></div>
      {expanded && room.conflicts.length > 0 && <div className="room-conflict"><b>Scheduled during this window</b>{room.conflicts.map((conflict, index) => <span key={`${conflict.course_code}-${index}`}>{conflict.course_code} · {conflict.division} · {conflict.start_hour}:00</span>)}</div>}
    </button>
  );
}

export function SchedulePage({ data, focusEvent }: { data: DashboardData; focusEvent: string }) {
  const [query, setQuery] = useState("");
  const [day, setDay] = useState("All days");
  const [type, setType] = useState("All types");
  const [selected, setSelected] = useState("");
  useEffect(() => { if (focusEvent) setSelected(focusEvent); }, [focusEvent]);
  const filtered = useMemo(() => data.events.filter((event) => {
    const searchable = [event.course_code, event.division, event.faculty, event.room, event.batch, event.subject].join(" ").toLowerCase();
    return (!query || searchable.includes(query.toLowerCase())) &&
      (day === "All days" || event.day === day) &&
      (type === "All types" || event.event_type.toLowerCase() === type.toLowerCase());
  }).slice(0, 48), [data.events, query, day, type]);
  const current = data.events.find((event) => event.row_id === selected) ?? filtered[0];
  return (
    <div className="schedule-explorer">
      <Panel title="Search the schedule" subtitle="Filter first; choose a result to inspect event details.">
        <div className="explorer-controls">
          <label className="field explorer-search"><span>Search timetable</span><div className="field-search"><Search size={15} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Course, faculty, division, room..." /></div></label>
          <SelectField label="Day" value={day} onChange={setDay} options={["All days", ...DAYS]} />
          <SelectField label="Event type" value={type} onChange={setType} options={["All types", "lecture", "lab", "tutorial"]} />
          <DownloadButton rows={filtered} filename="campusflow-events.csv" />
        </div>
      </Panel>
      <div className="schedule-results-layout">
        <Panel title={`${filtered.length} matching events`} subtitle="Showing the first 48 matches">
          <div className="event-list">
            {filtered.map((event) => <div key={event.row_id} className={selected === event.row_id ? "selected-event" : ""} onClick={() => setSelected(event.row_id)}><EventCard event={event} onClick={() => setSelected(event.row_id)} /></div>)}
            {!filtered.length && <div className="empty-state"><Search size={23} /><strong>No events found</strong><span>Try a different search term.</span></div>}
          </div>
        </Panel>
        {current && (
          <Panel title="Event details" subtitle="Selected timetable session" className="event-detail-panel">
            <div className="event-detail-code"><span className="round-icon mint-icon"><CalendarDays size={18} /></span><div><strong>{current.course_code}</strong><span>{current.event_type} · {current.batch || "Full division / batch unspecified"}</span></div></div>
            <div className="detail-grid">
              <Detail label="Division" value={current.division} />
              <Detail label="When" value={`${current.day}, ${current.slot_start}–${current.slot_end}`} />
              <Detail label="Room" value={current.room} />
              <Detail label="Faculty" value={current.faculty || "Not listed"} />
              <Detail label="Wing / floor" value={`${current.wing} · ${current.floor}`} />
              <Detail label="Assumed headcount" value={String(current.headcount)} />
            </div>
            <div className={`review-callout ${current.needs_review ? "needs-review" : "is-trusted"}`}>
              {current.needs_review ? <CircleAlert size={16} /> : <Check size={16} />}
              <span>{current.needs_review ? current.clean_notes || "This source row needs human review." : "No extraction review flag on this row."}</span>
            </div>
          </Panel>
        )}
      </div>
    </div>
  );
}

function Detail({ label, value }: { label: string; value: string }) {
  return <div className="detail-item"><span>{label}</span><strong>{value}</strong></div>;
}

export function CongestionPage({ data }: { data: DashboardData }) {
  const [day, setDay] = useState("All days");
  const rows = data.slots.filter((slot) => slot.wing === "ALL" && (day === "All days" || slot.day === day));
  const top = [...rows].sort((a, b) => b.CCS - a.CCS).slice(0, 8).map((slot) => ({
    ...slot, label: `${slot.day.slice(0, 3)} ${String(slot.hour).padStart(2, "0")}:00`,
  }));
  const byDay = DAYS.map((name) => {
    const values = rows.filter((row) => row.day === name);
    return { day: name.slice(0, 3), congestion: values.length ? values.reduce((sum, item) => sum + item.CCS, 0) / values.length : 0 };
  });
  return (
    <div className="page-stack">
      <div className="filter-strip"><SelectField label="View day" value={day} onChange={setDay} options={["All days", ...DAYS]} /><span className="pill pill-soft">CCS is a timetable metric, not measured crowd density</span></div>
      <div className="chart-grid-two">
        <Panel title="Highest pressure slots" subtitle="CCS by day and start hour"><ResponsiveContainer width="100%" height={280}><BarChart data={top} margin={{ top: 8, right: 8, left: -20, bottom: 4 }}><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#edf0ee" /><XAxis dataKey="label" tick={{ fontSize: 10 }} /><YAxis tick={{ fontSize: 11 }} /><Tooltip /><Bar dataKey="CCS" name="Congestion score" radius={[8, 8, 0, 0]}>{top.map((_, index) => <Cell key={index} fill={COLORS[index % COLORS.length]} />)}</Bar></BarChart></ResponsiveContainer></Panel>
        <Panel title="Average score by day" subtitle="Compare daily timetable pressure"><ResponsiveContainer width="100%" height={280}><LineChart data={byDay} margin={{ top: 8, right: 10, left: -20, bottom: 4 }}><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#edf0ee" /><XAxis dataKey="day" /><YAxis /><Tooltip /><Line type="monotone" dataKey="congestion" name="Average CCS" stroke="#718f8b" strokeWidth={3} dot={{ fill: "#718f8b", r: 4 }} /></LineChart></ResponsiveContainer></Panel>
      </div>
      <Panel title="Slot details" subtitle="Select a peak card to focus the timetable explorer">
        <div className="peak-list">
          {top.map((slot, index) => <div className={`peak-card peak-${index % 4}`} key={`${slot.day}-${slot.hour}`}><span className="peak-rank">0{index + 1}</span><div><strong>{slot.day} at {slot.hour}:00</strong><span>{slot.students_in_class} assumed students · {slot.rooms_occupied} rooms · {slot.transition_load_in} moving students</span></div><span className="peak-score">{slot.CCS.toFixed(1)}</span></div>)}
        </div>
      </Panel>
    </div>
  );
}

export function FlowPage({ data }: { data: DashboardData }) {
  const [day, setDay] = useState("All days");
  const flow = data.flows.filter((row) => day === "All days" || row.day === day);
  const pairs = new Map<string, number>();
  flow.forEach((row) => {
    const key = `${row.from_wing} → ${row.to_wing}`;
    pairs.set(key, (pairs.get(key) ?? 0) + row.students);
  });
  const pairData = [...pairs.entries()].map(([route, students]) => ({ route, students })).sort((a, b) => b.students - a.students).slice(0, 10);
  const total = flow.reduce((sum, row) => sum + row.students, 0);
  return (
    <div className="page-stack">
      <div className="filter-strip"><SelectField label="Filter day" value={day} onChange={setDay} options={["All days", ...DAYS]} /><AssumptionBadge /><span className="pill pill-soft">Movement is inferred from consecutive scheduled slots</span></div>
      <div className="stats-grid compact-stats"><StatCard label="Recorded transitions" value={flow.length} note="Event-to-event links" tint="mint" /><StatCard label="Scheduled students moving" value={total.toLocaleString()} note="Assumption-based total" tint="pink" /><StatCard label="Wing paths" value={pairData.length} note="Top paths shown" tint="yellow" /></div>
      <div className="chart-grid-two">
        <Panel title="Busiest wing-to-wing paths" subtitle="Student transitions between consecutive hours"><ResponsiveContainer width="100%" height={290}><BarChart data={pairData} layout="vertical" margin={{ left: 18, right: 16 }}><CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#edf0ee" /><XAxis type="number" /><YAxis type="category" dataKey="route" width={104} tick={{ fontSize: 11 }} /><Tooltip /><Bar dataKey="students" name="Assumed students" fill="#cfe4e1" radius={[0, 8, 8, 0]} /></BarChart></ResponsiveContainer></Panel>
        <Panel title="Recent transitions" subtitle="A small sample, not the full raw table">
          <div className="transition-list">{flow.slice(0, 8).map((item, index) => <div className="transition-item" key={`${item.day}-${item.from_hour}-${index}`}><span className="transition-time">{item.day.slice(0, 3)}<b>{item.from_hour}:00</b></span><span className="wing-chip">{item.from_wing}</span><ArrowUpRight size={14} /><span className="wing-chip">{item.to_wing}</span><strong>{item.students}</strong></div>)}</div>
        </Panel>
      </div>
    </div>
  );
}

export function FreeTimePage({ data }: { data: DashboardData }) {
  const [day, setDay] = useState("All days");
  const rows = data.slots.filter((slot) => slot.wing === "ALL" && (day === "All days" || slot.day === day));
  const hourly = HOURS.map((hour) => {
    const values = rows.filter((row) => row.hour === hour);
    return { hour: `${hour}:00`, ...Object.fromEntries(DAYS.map((name) => [name, values.find((row) => row.day === name)?.free_students ?? 0])) };
  });
  const gaps = data.division_days.map((row) => ({
    division: String(row.division).replace("Second Year ", ""),
    day: String(row.day).slice(0, 3),
    gap: Number(row.longest_gap ?? 0),
  })).sort((a, b) => b.gap - a.gap).slice(0, 8);
  return (
    <div className="page-stack">
      <div className="assumption-banner"><AssumptionBadge /><span>Free-student counts use the configured division and lab-batch headcounts. They are a scheduled-pressure signal, not observed canteen or library attendance.</span></div>
      <div className="filter-strip"><SelectField label="View day" value={day} onChange={setDay} options={["All days", ...DAYS]} /></div>
      <Panel title="Free students by hour" subtitle="Estimated students with no scheduled event in the selected timetable slot">
        <ResponsiveContainer width="100%" height={320}><LineChart data={hourly} margin={{ top: 16, right: 20, left: -15, bottom: 4 }}><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#edf0ee" /><XAxis dataKey="hour" /><YAxis /><Tooltip /><Legend />{(day === "All days" ? DAYS : [day]).map((name, index) => <Line key={name} type="monotone" dataKey={name} name={name} stroke={COLORS[index % COLORS.length].replace(")", ", 1)").replace("rgb", "rgba")} strokeWidth={2} dot={false} />)}</LineChart></ResponsiveContainer>
      </Panel>
      <Panel title="Longest gaps to review" subtitle="Largest between-class gaps in the selected data">
        <div className="gap-list">{gaps.map((item, index) => <div className="gap-card" key={`${item.division}-${item.day}`}><span className="gap-rank">{index + 1}</span><span><b>{item.division}</b><small>{item.day} · scheduled day</small></span><strong>{item.gap}h <small>gap</small></strong></div>)}</div>
      </Panel>
    </div>
  );
}

export function FacultyPage({ data }: { data: DashboardData }) {
  const [query, setQuery] = useState("");
  const rows = data.faculty.filter((row) => String(row.faculty ?? "").toLowerCase().includes(query.toLowerCase()));
  const totals = new Map<string, number>();
  rows.forEach((row) => totals.set(String(row.faculty), (totals.get(String(row.faculty)) ?? 0) + Number(row.hours_per_day ?? 0)));
  const chart = [...totals.entries()].map(([faculty, hours]) => ({ faculty, hours })).sort((a, b) => b.hours - a.hours).slice(0, 12);
  const clashes = rows.filter((row) => Number(row.clash_flags ?? 0) > 0);
  return (
    <div className="page-stack">
      <div className="filter-strip"><label className="field explorer-search"><span>Find a faculty member</span><div className="field-search"><Search size={15} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search faculty code..." /></div></label><span className="pill pill-soft">{rows.length} faculty-day records</span></div>
      <div className="chart-grid-two">
        <Panel title="Scheduled teaching load" subtitle="Top faculty by summed daily hours"><ResponsiveContainer width="100%" height={300}><BarChart data={chart} margin={{ left: -12, right: 8, bottom: 28 }}><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#edf0ee" /><XAxis dataKey="faculty" angle={-24} textAnchor="end" interval={0} height={48} tick={{ fontSize: 10 }} /><YAxis /><Tooltip /><Bar dataKey="hours" name="Scheduled hours" fill="#d9c9e6" radius={[7, 7, 0, 0]} /></BarChart></ResponsiveContainer></Panel>
        <Panel title="Faculty records" subtitle="Search results, open a card for daily details">
          <div className="faculty-list">{chart.map((person) => {
            const details = rows.filter((row) => String(row.faculty) === person.faculty);
            return <details className="faculty-card" key={person.faculty}><summary><span className="faculty-initial">{person.faculty.slice(0, 2)}</span><span><b>{person.faculty}</b><small>{person.hours} scheduled hours across {details.length} days</small></span><ChevronRight size={16} /></summary><div className="faculty-days">{details.map((row) => <span key={String(row.day)}>{String(row.day)} · {row.hours_per_day}h · max run {row.max_consecutive}h</span>)}</div></details>;
          })}</div>
          <div className="faculty-clash-note"><CircleAlert size={15} />{clashes.length ? `${clashes.length} faculty-day records have overlap flags.` : "No faculty clash flags in the generated report."}</div>
        </Panel>
      </div>
    </div>
  );
}

export function CleaningPage({ data }: { data: DashboardData }) {
  const [query, setQuery] = useState("");
  const quality = data.quality[0] ?? {};
  const filtered = data.cleaning_log.filter((row) =>
    Object.values(row).some((value) => String(value ?? "").toLowerCase().includes(query.toLowerCase())),
  ).slice(0, 16);
  const chartData = data.cleaning_rules.filter((row) => row.items > 0);
  const pieData = [
    { name: "Trusted", value: Number(quality.trusted_pct ?? 0) },
    { name: "Needs review", value: Number(quality.flagged_pct ?? 0) },
  ];
  return (
    <div className="page-stack">
      <div className="stats-grid compact-stats">
        <StatCard label="Source rows" value={quality.rows_before ?? 0} note={`${quality.rows_removed ?? 0} event rows removed`} tint="mint" />
        <StatCard label="Rows changed" value={quality.rows_changed ?? 0} note={`${quality.change_records ?? 0} changed-value audit entries`} tint="yellow" />
        <StatCard label="Rows without room" value={quality.missing_room_rows ?? 0} note={`${Number(quality.missing_room_pct ?? 0).toFixed(1)}% · kept as UNASSIGNED`} tint="pink" />
        <StatCard label="Rows to review" value={quality.rows_flagged ?? 0} note={`${Number(quality.flagged_pct ?? 0).toFixed(1)}% of source`} tint="lavender" />
      </div>
      <div className="chart-grid-two">
        <Panel title="What changed in cleaning?" subtitle="Counts by applied or review rule"><ResponsiveContainer width="100%" height={300}><BarChart data={chartData} margin={{ left: 4, right: 14, bottom: 28 }}><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#edf0ee" /><XAxis dataKey="rule" angle={-18} textAnchor="end" height={56} interval={0} tick={{ fontSize: 9 }} /><YAxis allowDecimals={false} /><Tooltip /><Bar dataKey="items" name="Rows / records" fill="#cfe4e1" radius={[7, 7, 0, 0]} /></BarChart></ResponsiveContainer><p className="chart-footnote">Rule counts can overlap: a row may need review for more than one reason.</p></Panel>
        <Panel title="Trust and review" subtitle="Row flags retained after cleaning">
          <div className="trust-chart"><ResponsiveContainer width="100%" height={220}><PieChart><Pie data={pieData} dataKey="value" nameKey="name" innerRadius={62} outerRadius={88} paddingAngle={4}>{pieData.map((_, index) => <Cell key={index} fill={index ? "#f7cde0" : "#cfe4e1"} />)}</Pie><Tooltip formatter={(value) => `${Number(value).toFixed(1)}%`} /></PieChart></ResponsiveContainer><strong>{Number(quality.trusted_pct ?? 0).toFixed(1)}<small>% trusted</small></strong></div>
          <div className="quality-key"><span><i className="key-mint" />Trusted rows</span><span><i className="key-pink" />Needs review</span></div>
        </Panel>
      </div>
      <Panel title="Audit trail" subtitle="Search row-level changes and review flags">
        <label className="field audit-search"><span>Find a row or rule</span><div className="field-search"><Search size={15} /><input value={query} onChange={(event) => setQuery(event.target.value)} placeholder="R0116, missing_room, verify_sunday..." /></div></label>
        <div className="audit-list">{filtered.map((row, index) => <div className="audit-item" key={`${row.log_id ?? index}`}><span className="audit-id">{row.row_id}</span><div><b>{row.rule}</b><small>{row.reason}</small></div><span className="audit-change">{String(row.old_value ?? "—")} <ArrowUpRight size={12} /> {String(row.new_value ?? "—")}</span><span className={`audit-confidence ${row.needs_human_check ? "flag" : ""}`}>{row.needs_human_check ? "Review" : String(row.confidence ?? "Logged")}</span></div>)}{!filtered.length && <div className="empty-note">No audit records match the search.</div>}</div>
        <DownloadButton rows={data.cleaning_log} filename="campusflow-cleaning-audit.csv" />
      </Panel>
    </div>
  );
}

export function DataExplorerPage({ data }: { data: DashboardData }) {
  const [day, setDay] = useState("All days");
  const dayRows = day === "All days"
    ? data.events
    : data.events.filter((event) => event.day === day);
  const dayCounts = DAYS.map((name) => ({
    day: name.slice(0, 3),
    events: data.events.filter((event) => event.day === name).length,
  }));
  const hourlyCounts = HOURS.map((hour) => ({
    hour: `${String(hour).padStart(2, "0")}:00`,
    sessions: dayRows.filter((event) =>
      event.start_hour !== null && event.end_hour !== null
      && event.start_hour < hour + 1 && event.end_hour > hour,
    ).length,
  }));
  const subjectCounts = [...dayRows.reduce((counts, event) => {
    const subject = event.course_code || "Unspecified";
    counts.set(subject, (counts.get(subject) ?? 0) + 1);
    return counts;
  }, new Map<string, number>()).entries()]
    .map(([subject, sessions]) => ({ subject, sessions }))
    .sort((a, b) => b.sessions - a.sessions)
    .slice(0, 10);
  const roomUsage = [...data.rooms]
    .sort((a, b) => b.utilization - a.utilization)
    .slice(0, 10)
    .map((room) => ({ room: room.room, occupied: Number((room.utilization * 100).toFixed(1)) }));
  const quality = data.quality[0] ?? {};

  return (
    <div className="page-stack">
      <div className="filter-strip">
        <SelectField label="Timetable day" value={day} onChange={setDay} options={["All days", ...DAYS]} />
        <span className="pill pill-soft">{dayRows.length} schedule rows in view</span>
      </div>
      <div className="stats-grid compact-stats">
        <StatCard label="Source rows" value={data.events.length} note="All source events retained" tint="mint" icon={<Database size={16} />} />
        <StatCard label="Subjects" value={new Set(data.events.map((event) => event.course_code)).size} note="Distinct course codes" tint="pink" icon={<CalendarDays size={16} />} />
        <StatCard label="Named rooms" value={data.rooms.length} note="Rooms with a source assignment" tint="yellow" icon={<DoorOpen size={16} />} />
        <StatCard label="Rows without room" value={quality.missing_room_rows ?? 0} note="Retained as UNASSIGNED" tint="lavender" icon={<CircleAlert size={16} />} />
      </div>
      <div className="chart-grid-two">
        <Panel title="Schedule rows by weekday" subtitle="Counts from the extracted timetable; not attendance">
          <ResponsiveContainer width="100%" height={280}>
            <BarChart data={dayCounts} margin={{ left: 0, right: 12, top: 8 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#edf0ee" />
              <XAxis dataKey="day" /><YAxis allowDecimals={false} /><Tooltip />
              <Bar dataKey="events" name="Schedule rows" fill="#cfe4e1" radius={[7, 7, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Panel>
        <Panel title="Sessions active by hour" subtitle={`${day} · one session is counted in each hour it overlaps`}>
          <ResponsiveContainer width="100%" height={280}>
            <LineChart data={hourlyCounts} margin={{ left: 0, right: 12, top: 8 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#edf0ee" />
              <XAxis dataKey="hour" interval={0} tick={{ fontSize: 9 }} />
              <YAxis allowDecimals={false} /><Tooltip />
              <Line type="monotone" dataKey="sessions" name="Active sessions" stroke="#718f88" strokeWidth={3} />
            </LineChart>
          </ResponsiveContainer>
        </Panel>
        <Panel title="Most frequent course codes" subtitle={`${day} · top 10 by source-row count`}>
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={subjectCounts} layout="vertical" margin={{ left: 12, right: 16 }}>
              <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#edf0ee" />
              <XAxis type="number" allowDecimals={false} />
              <YAxis type="category" dataKey="subject" width={115} tick={{ fontSize: 10 }} />
              <Tooltip /><Bar dataKey="sessions" name="Schedule rows" fill="#f7cde0" radius={[0, 7, 7, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Panel>
        <Panel title="Room utilization" subtitle="Occupied room-hours / 60 weekly room-hours, Monday–Saturday">
          <ResponsiveContainer width="100%" height={300}>
            <BarChart data={roomUsage} layout="vertical" margin={{ left: 12, right: 16 }}>
              <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#edf0ee" />
              <XAxis type="number" domain={[0, 100]} unit="%" />
              <YAxis type="category" dataKey="room" width={90} tick={{ fontSize: 10 }} />
              <Tooltip formatter={(value) => `${Number(value).toFixed(1)}%`} />
              <Bar dataKey="occupied" name="Utilization" fill="#d9c9e6" radius={[0, 7, 7, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </Panel>
      </div>
      <p className="chart-footnote">These charts describe the extracted schedule only. Headcount and room-hour figures are not measured occupancy.</p>
    </div>
  );
}

export function PipelinePage({ onComplete }: { onComplete: () => Promise<void> }) {
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [log, setLog] = useState("");
  const steps = [
    ["01", "Load source", "Read the raw Excel timetable without editing it."],
    ["02", "Clean & audit", "Standardize fields, flag ambiguous rows, preserve every event."],
    ["03", "Analyze", "Build the hourly grid, room metrics, student flows, and CCS."],
    ["04", "Train & validate", "Fit grouped CV models, compare baselines, save predictions."],
    ["05", "Publish", "Refresh dashboard-ready CSV outputs and model artifacts."],
  ];
  async function start() {
    setRunning(true);
    setError("");
    setLog("");
    try {
      const result = await runPipeline();
      setLog(result.log);
      await onComplete();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Pipeline failed.");
    } finally {
      setRunning(false);
    }
  }
  return (
    <div className="page-stack">
      <div className="workflow-hero tint-yellow">
        <span className="round-icon white-icon"><Workflow size={21} /></span>
        <div><span className="eyebrow">One reproducible workflow</span><h3>From spreadsheet to campus insights</h3><p>Every run starts with the raw timetable and regenerates the data products. No synthetic outcome data is used.</p></div>
        <button className="button button-dark" onClick={() => void start()} disabled={running}>{running ? <LoaderCircle className="spin" size={16} /> : <Sparkles size={16} />}{running ? "Running pipeline…" : "Run full pipeline"}</button>
      </div>
      <Panel title="Project steps" subtitle="The pipeline runs these stages in order">
        <div className="workflow-steps">{steps.map(([number, title, description], index) => <div className="workflow-step" key={number}><span className={`step-number ${index % 2 ? "pink-step" : ""}`}>{number}</span><div><b>{title}</b><span>{description}</span></div>{index < steps.length - 1 && <span className="step-arrow"><ChevronRight size={15} /></span>}</div>)}</div>
      </Panel>
      <div className="pipeline-files">
        <Panel title="Current source" subtitle="The original workbook is kept untouched"><div className="file-card"><Database size={18} /><div><b>data/raw/timetable.xlsx</b><span>Source sheet: timetable_long · 256 events</span></div><span className="status-pill status-free">Ready</span></div></Panel>
        <Panel title="Generated outputs" subtitle="Regenerated after each successful run"><div className="file-stack">{["data/processed/clean_timetable.csv", "data/processed/slot_features.csv", "outputs/cleaning_log.csv", "outputs/model_results.csv", "data/synthetic/venue_crowd_history.csv", "outputs/venue_crowd_forecast.csv"].map((file) => <span key={file}><Check size={14} />{file}</span>)}</div></Panel>
      </div>
      {error && <div className="inline-error"><CircleAlert size={16} /><span>{error}</span></div>}
      {log && <Panel title="Latest run log" subtitle="Pipeline console summary"><pre className="pipeline-log">{log}</pre></Panel>}
    </div>
  );
}

export function VenueCrowdPage({ data }: { data: DashboardData }) {
  const venues = data.venue_crowd_dataset.venues;
  const dates = [...new Set(data.venue_crowd_forecast.map((row) => row.date))];
  const [venue, setVenue] = useState(venues[0] ?? "Library");
  const [forecastDate, setForecastDate] = useState(dates[0] ?? "");
  const [forecastHour, setForecastHour] = useState("12:00");
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 30_000);
    return () => window.clearInterval(timer);
  }, []);
  const selectedDate = dates.includes(forecastDate) ? forecastDate : dates[0];
  const selectedForecast = useMemo(() => data.venue_crowd_forecast
    .filter((row) => row.venue === venue && row.date === selectedDate)
    .sort((a, b) => a.hour - b.hour), [data.venue_crowd_forecast, venue, selectedDate]);
  const openForecast = selectedForecast.filter((row) => row.is_open);
  const selectedHour = Number(forecastHour.slice(0, 2));
  const selectedHourForecast = selectedForecast.find((row) => row.hour === selectedHour);
  const peak = openForecast.reduce<VenueCrowdForecast | null>(
    (current, row) => !current || row.predicted_people > current.predicted_people ? row : current,
    null,
  );
  const average = openForecast.length
    ? Math.round(openForecast.reduce((sum, row) => sum + row.predicted_people, 0) / openForecast.length)
    : 0;
  const campusStartHour = Number(String(data.assumptions.day_start ?? "08:00").split(":")[0]);
  const campusEndHour = Number(String(data.assumptions.day_end ?? "18:00").split(":")[0]);
  const campusOpenNow = now.getHours() >= campusStartHour && now.getHours() < campusEndHour;
  const today = `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
  const currentHourForecast = data.venue_crowd_forecast.filter(
    (row) => row.date === today && row.hour === now.getHours() && row.is_open,
  );
  const currentExpectedPeople = currentHourForecast.reduce(
    (sum, row) => sum + row.predicted_people, 0,
  );
  const allVenueScores = data.venue_crowd_results.filter((row) => row.scope === "All venues");
  const modelScore = allVenueScores.find((row) => row.model === "RandomForest");
  const baselineScore = allVenueScores.find((row) => row.model === "same_venue_hour_weekday_mean");
  const validationDates = [...new Set(data.venue_crowd_validation
    .filter((row) => row.venue === venue && row.model === "RandomForest")
    .map((row) => row.date))].slice(-7);
  const validationChart = data.venue_crowd_validation
    .filter((row) => row.venue === venue && row.model === "RandomForest" && validationDates.includes(row.date))
    .map((row) => ({
      ...row,
      label: `${row.date.slice(5)} ${String(row.hour).padStart(2, "0")}:00`,
    }));

  return (
    <div className="page-stack">
      <div className="model-banner crowd-banner">
        <div><span className="eyebrow">Synthetic training data · demonstration only</span><h3>Forecast hourly crowd levels by venue.</h3><p>This model is trained and scored on generated attendance patterns for the library, food canteen, and fruit canteen. Its scores do not measure real campus accuracy.</p></div>
        <span className="crowd-origin"><Sparkles size={15} /> Synthetic data</span>
      </div>
      <div className={`campus-now ${campusOpenNow ? "campus-open" : "campus-closed"}`}>
        <Clock3 size={18} />
        <div><strong>{campusOpenNow ? "Within configured campus hours" : "Campus closed by schedule"}</strong><span>Local time {now.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })} · campus hours {String(campusStartHour).padStart(2, "0")}:00–{String(campusEndHour).padStart(2, "0")}:00</span></div>
        <b>{!campusOpenNow ? "0 expected people by schedule" : currentHourForecast.length ? `${currentExpectedPeople} expected across venues` : "No forecast loaded for this hour"}</b>
        <small>Schedule assumption, not a live sensor reading</small>
      </div>
      <div className="filter-strip">
        <SelectField label="Venue" value={venue} onChange={setVenue} options={venues} />
        <SelectField label="Forecast date" value={selectedDate} onChange={setForecastDate} options={dates} />
        <SelectField label="Prediction time" value={forecastHour} onChange={setForecastHour}
          options={Array.from({ length: 24 }, (_, hour) => `${String(hour).padStart(2, "0")}:00`)} />
        <span className="pill pill-soft">{data.venue_crowd_dataset.rows.toLocaleString()} hourly records, including closed hours</span>
      </div>
      <div className="stats-grid compact-stats">
        <StatCard label="Selected-hour prediction" value={selectedHourForecast ? `${selectedHourForecast.predicted_people} people` : "—"} note={`${venue} · ${selectedDate} ${forecastHour}${selectedHourForecast && !selectedHourForecast.is_open ? " · closed by schedule" : ""}`} tint="mint" icon={<Clock3 size={16} />} />
        <StatCard label="Predicted peak" value={peak ? `${peak.predicted_people} people` : "—"} note={peak ? `${String(peak.hour).padStart(2, "0")}:00 · ${peak.crowd_level} crowd` : "No forecast"} tint="pink" icon={<UsersRound size={16} />} />
        <StatCard label="Average per hour" value={`${average} people`} note={`${venue} · ${selectedDate}`} tint="mint" icon={<Activity size={16} />} />
        <StatCard label="Model holdout MAE" value={modelScore ? `${modelScore.MAE.toFixed(1)} people` : "—"} note={`${modelScore?.n_eval ?? 0} time-held-out hours`} tint="yellow" icon={<BrainCircuit size={16} />} />
        <StatCard label="Historical baseline MAE" value={baselineScore ? `${baselineScore.MAE.toFixed(1)} people` : "—"} note="Same venue, weekday and hour" tint="lavender" icon={<CalendarDays size={16} />} />
      </div>
      <Panel title={`${venue} · 24-hour forecast`} subtitle={`${selectedDate} · zero outside campus hours by schedule rule; dashed line is assumed capacity`}>
        <ResponsiveContainer width="100%" height={285}>
          <LineChart data={selectedForecast} margin={{ left: 0, right: 12, top: 8, bottom: 4 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#edf0ee" />
            <XAxis dataKey="hour" interval={1} tickFormatter={(hour: number) => `${String(hour).padStart(2, "0")}:00`} tick={{ fontSize: 9 }} />
            <YAxis allowDecimals={false} tick={{ fontSize: 10 }} />
            <Tooltip labelFormatter={(hour) => `${String(hour).padStart(2, "0")}:00`} />
            {selectedForecast[0] && <ReferenceLine y={selectedForecast[0].capacity} stroke="#e5a56f" strokeDasharray="5 4" label="Capacity" />}
            <Line type="monotone" dataKey="predicted_people" name="Predicted people" stroke="#718f88" strokeWidth={3} dot={{ r: 3 }} />
          </LineChart>
        </ResponsiveContainer>
        {peak && <div className="crowd-peak-note"><span className={`crowd-level crowd-${peak.crowd_level.toLowerCase().replaceAll(" ", "-")}`}>{peak.crowd_level}</span><span>Expected busiest time: <b>{String(peak.hour).padStart(2, "0")}:00</b> · {peak.predicted_people} people out of {peak.capacity} assumed spaces.</span></div>}
      </Panel>
      <div className="chart-grid-two">
        <Panel title="Chronological holdout check" subtitle={`Last 7 held-out days · ${venue} · synthetic actual vs model prediction`}>
          <ResponsiveContainer width="100%" height={265}>
            <LineChart data={validationChart} margin={{ left: 0, right: 12, top: 8, bottom: 22 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#edf0ee" />
              <XAxis dataKey="label" interval="preserveStartEnd" angle={-24} textAnchor="end" height={42} tick={{ fontSize: 8 }} />
              <YAxis allowDecimals={false} tick={{ fontSize: 9 }} />
              <Tooltip />
              <Legend />
              <Line type="monotone" dataKey="actual_people" name="Synthetic observed" stroke="#d7a4be" strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="predicted_people" name="Predicted" stroke="#718f88" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </Panel>
        <Panel title="What the model learns" subtitle="Features available before the hourly slot">
          <div className="crowd-feature-list">{data.venue_crowd_features.slice(0, 6).map((feature, index) => <div className="crowd-feature" key={feature.feature}><span>{index + 1}</span><b>{feature.feature.replaceAll("_", " ")}</b><i style={{ width: `${Math.max(4, feature.importance * 100)}%` }} /><small>{(feature.importance * 100).toFixed(0)}%</small></div>)}</div>
          <p className="chart-footnote">Inputs: venue, time of day, day of week, weekend and synthetic exam-calendar flags. Attendance and crowd level are targets, never inputs.</p>
        </Panel>
      </div>
      <Panel title="Recent holdout residuals" subtitle="Predicted minus synthetic observed people · zero is a perfect hourly prediction">
        <ResponsiveContainer width="100%" height={230}>
          <BarChart data={validationChart} margin={{ left: 0, right: 12, top: 8, bottom: 22 }}>
            <CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#edf0ee" />
            <XAxis dataKey="label" interval="preserveStartEnd" angle={-24} textAnchor="end" height={42} tick={{ fontSize: 8 }} />
            <YAxis allowDecimals={false} tick={{ fontSize: 9 }} />
            <Tooltip />
            <ReferenceLine y={0} stroke="#718f88" />
            <Bar dataKey="residual" name="Residual (people)" fill="#d9c9e6" />
          </BarChart>
        </ResponsiveContainer>
      </Panel>
      <Panel title="Chronological model comparison" subtitle="One 80/20 date-ordered split; every model uses the same open-hour holdout">
        <div className="model-score-grid">{allVenueScores.map((row) => (
          <div className={`model-score-card ${row.model === "RandomForest" ? "score-highlight" : ""}`} key={row.model}>
            <span className="model-name">{row.model.replaceAll("_", " ")}</span>
            <strong>MAE {row.MAE.toFixed(2)} people</strong>
            <div><span>MSE <b>{row.MSE.toFixed(2)}</b></span><span>RMSE <b>{row.RMSE.toFixed(2)}</b></span><span>R² <b>{row.R2.toFixed(3)}</b></span></div>
            <small>{row.n_train.toLocaleString()} train · {row.n_eval.toLocaleString()} test · {row.test_start}–{row.test_end}</small>
          </div>
        ))}</div>
      </Panel>
      <Panel title="Synthetic dataset sample" subtitle={`Generated from ${data.venue_crowd_dataset.from} through ${data.venue_crowd_dataset.through}; CSV saved at data/synthetic/venue_crowd_history.csv`}>
        <div className="crowd-sample-list">{data.venue_crowd_sample.slice(-6).map((row, index) => <div className="crowd-sample-row" key={`${row.date}-${row.venue}-${row.hour}-${index}`}><span>{String(row.date)}</span><b>{String(row.venue)}</b><span>{String(row.hour).padStart(2, "0")}:00</span><strong>{String(row.people_present)} people</strong><span className={`crowd-level crowd-${String(row.crowd_level).toLowerCase().replaceAll(" ", "-")}`}>{String(row.crowd_level)}</span></div>)}</div>
      </Panel>
      <div className="crowd-disclaimer"><CircleAlert size={16} /><span><b>Important limitation:</b> values, venue capacities, and exam effects are simulated assumptions. Outside the configured campus window (08:00–18:00), zero is imposed by the schedule rule; it is not measured occupancy. Replace this dataset with privacy-safe measured counts before treating forecasts as campus evidence.</span></div>
    </div>
  );
}

export function ModelsPage({ data, onComplete }: { data: DashboardData; onComplete: () => Promise<void> }) {
  const targets = [...new Set(data.model_results.map((row) => row.target))];
  const [target, setTarget] = useState(targets[0] ?? "students_in_class");
  const [running, setRunning] = useState(false);
  const [message, setMessage] = useState("");
  const rows = data.model_results.filter((row) => row.target === target);
  const features = data.model_features.filter((row) => row.target === target);
  const chart = rows.map((row) => ({ model: row.model.replaceAll("_", " "), MAE: row.MAE, RMSE: row.RMSE }));
  const baseline = rows.find((row) => row.model === "previous_hour");
  const best = rows.filter((row) => !["same_hour_mean", "previous_hour", "same_hour_previous_day"].includes(row.model)).sort((a, b) => a.MAE - b.MAE)[0];
  async function retrain() {
    setRunning(true);
    setMessage("");
    try {
      await runPipeline();
      await onComplete();
      setMessage("Pipeline completed. The results shown above will refresh when the data reloads.");
    } catch (reason) {
      setMessage(reason instanceof Error ? reason.message : "Training pipeline failed.");
    } finally {
      setRunning(false);
    }
  }
  return (
    <div className="page-stack">
      <div className="model-banner">
        <div><span className="eyebrow">Honest model evaluation</span><h3>Does timetable structure predict scheduled load?</h3><p>Targets are derived from the timetable. The models do not predict observed attendance or venue behaviour.</p></div>
        <button className="button button-dark" disabled={running} onClick={() => void retrain()}>{running ? <LoaderCircle className="spin" size={15} /> : <BrainCircuit size={15} />}{running ? "Rebuilding…" : "Re-run pipeline"}</button>
      </div>
      <div className="filter-strip"><SelectField label="Model target" value={target} onChange={setTarget} options={targets} /><span className="pill pill-soft">Leave-one-day-out cross-validation</span></div>
      <div className="stats-grid compact-stats">
        <StatCard label="Best fitted model" value={best?.model ?? "—"} note="Lowest fitted-model MAE" tint="mint" />
        <StatCard label="Model MAE" value={best ? best.MAE.toFixed(1) : "—"} note={`${best?.n_eval ?? 0} held-out slots`} tint="yellow" />
        <StatCard label="Previous-hour MAE" value={baseline ? baseline.MAE.toFixed(1) : "—"} note={best && baseline && best.MAE > baseline.MAE ? "Baseline currently performs better" : "Baseline comparison"} tint="pink" />
      </div>
      <Panel title="Baselines vs fitted models" subtitle="Lower MAE is better; compare RMSE and R² in the detail cards below">
        <ResponsiveContainer width="100%" height={300}><BarChart data={chart} margin={{ left: 0, right: 12, bottom: 24 }}><CartesianGrid strokeDasharray="3 3" vertical={false} stroke="#edf0ee" /><XAxis dataKey="model" angle={-18} textAnchor="end" interval={0} height={55} tick={{ fontSize: 10 }} /><YAxis /><Tooltip /><Legend /><Bar dataKey="MAE" fill="#cfe4e1" radius={[6, 6, 0, 0]} /><Bar dataKey="RMSE" fill="#f7cde0" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer>
      </Panel>
      <Panel title="Model scorecards" subtitle="Cross-validation metrics, not training-set fit">
        <div className="model-score-grid">{rows.map((row) => <div className={`model-score-card ${["same_hour_mean", "previous_hour", "same_hour_previous_day"].includes(row.model) ? "score-highlight" : ""}`} key={row.model}><span className="model-name">{row.model.replaceAll("_", " ")}</span><strong>MAE {row.MAE.toFixed(2)}</strong><div><span>MSE <b>{row.MSE.toFixed(2)}</b></span><span>RMSE <b>{row.RMSE.toFixed(2)}</b></span><span>R² <b>{row.R2.toFixed(3)}</b></span><span>n <b>{row.n_eval}</b></span></div></div>)}</div>
      </Panel>
      <Panel title="Leakage check" subtitle="Exact features used for this target">
        <div className="feature-chips">{features.map((feature) => <span className="feature-chip" key={feature.feature}><Check size={13} />{feature.feature}</span>)}</div>
        <p className="chart-footnote">Only cyclical hour/day features are used. Target components such as active division counts, room density, and lagged target values are excluded.</p>
      </Panel>
      {message && <div className="inline-note"><CircleAlert size={15} />{message}</div>}
    </div>
  );
}

export function WhatIfPage({ data }: { data: DashboardData }) {
  const [search, setSearch] = useState("");
  const [eventId, setEventId] = useState("");
  const [day, setDay] = useState("Monday");
  const [hour, setHour] = useState(13);
  const [room, setRoom] = useState("");
  const [result, setResult] = useState<ScenarioResult | null>(null);
  const [history, setHistory] = useState<ScenarioRecord[]>([]);
  const [loadingHistory, setLoadingHistory] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const matches = data.events.filter((event) => [event.row_id, event.course_code, event.division, event.day, event.room].join(" ").toLowerCase().includes(search.toLowerCase())).slice(0, 8);
  const selected = data.events.find((event) => event.row_id === eventId);
  useEffect(() => {
    if (selected && !room) setRoom(selected.room === "UNASSIGNED" ? "" : selected.room);
  }, [selected, room]);
  useEffect(() => {
    let active = true;
    void getScenarios().then((rows) => { if (active) setHistory(rows.reverse()); })
      .catch((reason: unknown) => setError(reason instanceof Error ? reason.message : "Could not load scenario history."))
      .finally(() => { if (active) setLoadingHistory(false); });
    return () => { active = false; };
  }, []);

  async function evaluate() {
    if (!selected) {
      setError("Choose a scheduled event before simulating a move.");
      return;
    }
    if (!room.trim()) {
      setError("Enter an assigned room for the proposed move.");
      return;
    }
    setSaving(true);
    setError("");
    setResult(null);
    try {
      const response = await saveScenario({ event_id: eventId, day, hour, room });
      setResult(response.result);
      setHistory(response.history.reverse());
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not evaluate this move.");
    } finally {
      setSaving(false);
    }
  }

  function loadSuggestion(suggestion: Record<string, string | number | boolean>) {
    setEventId(String(suggestion.event_id));
    setSearch(String(suggestion.event_id));
    setDay(String(suggestion.new_day));
    setHour(Number(suggestion.new_hour));
    setRoom(String(suggestion.new_room));
    setResult(null);
    setError("");
  }

  return (
    <div className="page-stack">
      <div className="whatif-intro"><span className="round-icon white-icon"><WandSparkles size={21} /></span><div><h3>Try a small change, see the timetable-wide effect.</h3><p>Moves are checked against room, faculty, division, and teaching-hour constraints. The original timetable stays unchanged.</p></div></div>
      <div className="whatif-grid">
        <Panel title="Choose an event" subtitle="Search by ID, course, division, day, or room">
          <label className="field"><span>Find event</span><div className="field-search"><Search size={15} /><input value={search} onChange={(event) => { setSearch(event.target.value); setEventId(""); }} placeholder="e.g. CS2305, CS-A, R0028..." /></div></label>
          <div className="event-picker-list">{matches.map((event) => <button key={event.row_id} className={`event-picker ${event.row_id === eventId ? "selected" : ""}`} onClick={() => { setEventId(event.row_id); setRoom(event.room === "UNASSIGNED" ? "" : event.room); }}><span><b>{event.course_code} {event.batch && <small>{event.batch}</small>}</b><small>{event.row_id} · {event.division} · {event.day} {event.slot_start}</small></span><ChevronRight size={15} /></button>)}{!matches.length && <p className="empty-note">No matching scheduled event.</p>}</div>
          {selected && <div className="selected-event-summary"><span className="eyebrow">Current assignment</span><b>{selected.day} {selected.slot_start} · {selected.room}</b><small>{selected.division} · {selected.session_type} · {selected.duration_h}h</small></div>}
        </Panel>
        <Panel title="Proposed move" subtitle="Select the new day, hour, and room">
          <div className="whatif-form">
            <SelectField label="New day" value={day} onChange={setDay} options={DAYS.filter((item) => item !== "Sunday")} />
            <SelectField label="New start hour" value={`${String(hour).padStart(2, "0")}:00`} onChange={(value) => setHour(Number(value.slice(0, 2)))} options={HOURS.map((value) => `${String(value).padStart(2, "0")}:00`)} />
            <label className="field"><span>Room ID</span><input className="text-input" value={room} onChange={(event) => setRoom(event.target.value)} placeholder="e.g. 1324" /></label>
            <button className="button button-dark full-width" onClick={() => void evaluate()} disabled={saving}>{saving ? <LoaderCircle className="spin" size={15} /> : <Sparkles size={15} />}{saving ? "Checking constraints…" : "Evaluate this move"}</button>
          </div>
          {error && <div className="inline-error compact-error"><CircleAlert size={15} />{error}</div>}
          {result && <div className={`scenario-result ${result.valid ? "scenario-valid" : "scenario-invalid"}`}>{result.valid ? <Check size={17} /> : <CircleAlert size={17} />}<div><b>{result.valid ? result.verdict : "Move rejected"}</b><span>{result.valid ? `Peak CCS ${Number(result.before_peak_ccs).toFixed(2)} → ${Number(result.after_peak_ccs).toFixed(2)} (${Number(result.delta_peak_ccs).toFixed(2)})` : result.reason}</span></div></div>}
        </Panel>
      </div>
      <Panel title="Suggested moves" subtitle="Greedy screen of free same-room slots, followed by CCS recomputation">
        <div className="suggestion-list">{data.suggested_moves.slice(0, 5).map((suggestion, index) => <button className="suggestion-card" key={`${suggestion.event_id}-${suggestion.new_day}-${suggestion.new_hour}`} onClick={() => loadSuggestion(suggestion)}><span className="suggestion-number">0{index + 1}</span><span><b>{suggestion.event_id} · {suggestion.new_day} {String(suggestion.new_hour).padStart(2, "0")}:00</b><small>Room {suggestion.new_room} · peak score change {Number(suggestion.delta_peak_ccs).toFixed(2)}</small></span><ArrowDownRight size={17} /></button>)}</div>
      </Panel>
      <Panel title="Scenario history" subtitle="Valid and rejected attempts are saved to outputs/scenarios.csv">
        {loadingHistory ? <div className="loading-inline"><span className="loader" />Loading scenario history…</div> : history.length ? <div className="history-list">{history.slice(0, 8).map((scenario) => <div className="history-item" key={scenario.scenario_id}><span className={`history-status ${scenario.valid ? "valid" : "invalid"}`}>{scenario.valid ? <Check size={13} /> : <X size={13} />}</span><span><b>{scenario.event_id} → {scenario.new_day} {String(scenario.new_hour).padStart(2, "0")}:00 · {scenario.new_room}</b><small>{scenario.reason}</small></span><time>{scenario.created_at?.slice(0, 16).replace("T", " ")}</time></div>)}</div> : <div className="empty-note">No scenarios yet. Try a move to create the first history entry.</div>}
      </Panel>
    </div>
  );
}

export function MethodPage({ data }: { data: DashboardData }) {
  const assumptions = Object.entries(data.assumptions);
  const stages = [
    ["Raw timetable", "Excel extraction, kept untouched"],
    ["Cleaning & review", "Audited changes and unresolved source flags"],
    ["Hourly model", "Events expanded into hourly room/division records"],
    ["Metrics", "Room use, transitions, gaps, and congestion score"],
    ["Models", "Grouped timetable tests and synthetic venue-crowd forecasting"],
  ];
  return (
    <div className="page-stack">
      <div className="method-hero"><span className="round-icon white-icon"><Sparkles size={21} /></span><div><h3>Facts, assumptions, and estimates—kept separate.</h3><p>CampusFlow studies the schedule that was provided. It does not claim to measure real attendance or actual pedestrian movement.</p></div></div>
      <div className="chart-grid-two">
        <Panel title="How the data moves" subtitle="Reproducible processing stages"><div className="method-stages">{stages.map(([title, detail], index) => <div className="method-stage" key={title}><span>{index + 1}</span><div><b>{title}</b><small>{detail}</small></div></div>)}</div></Panel>
        <Panel title="Configured assumptions" subtitle="Applied only where the timetable has no measured value"><div className="assumption-list">{assumptions.map(([name, value]) => <div key={name}><span>{name.replaceAll("_", " ")}</span><b>{typeof value === "object" ? JSON.stringify(value) : String(value ?? "Not configured")}</b></div>)}</div></Panel>
      </div>
      <div className="chart-grid-two">
        <Panel title="Campus Congestion Score" subtitle="Equal-weight min-max composite, scaled to 0–100"><div className="formula-block">0.2 × z(scheduled students)<br />+ 0.2 × z(transition load)<br />+ 0.2 × z(back-to-back penalty)<br />+ 0.2 × z(free students)<br />+ 0.2 × z(room density)</div><p className="chart-footnote">Headcount-dependent components are assumption-based. CCS is a schedule pressure index, not measured crowding.</p></Panel>
        <Panel title="Limits to keep in mind" subtitle="What this timetable cannot tell us"><ul className="limit-list"><li>Scheduled events are not attendance records.</li><li>The venue-crowd dataset is generated; it does not measure campus attendance.</li><li>Headcounts and room capacities are configured assumptions.</li><li>Wing mappings and walking times are inferred/configured.</li><li>Rows flagged for review can affect confidence in downstream results.</li><li>Source PDF was not supplied, so Sunday labels remain unverified.</li></ul></Panel>
      </div>
    </div>
  );
}

