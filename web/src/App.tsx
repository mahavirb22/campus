import { useEffect, useState } from "react";
import {
  Activity,
  BarChart3,
  BrainCircuit,
  CalendarDays,
  ChevronDown,
  CircleHelp,
  ClipboardList,
  Coffee,
  Database,
  DoorOpen,
  GraduationCap,
  LayoutDashboard,
  Menu,
  Route,
  Search,
  Settings2,
  Sparkles,
  UsersRound,
  Workflow,
  X,
} from "lucide-react";
import { getDashboard, searchEvents } from "./api";
import {
  CleaningPage,
  CongestionPage,
  DataExplorerPage,
  FacultyPage,
  FlowPage,
  FreeTimePage,
  MethodPage,
  ModelsPage,
  OverviewPage,
  PipelinePage,
  RoomFinderPage,
  SchedulePage,
  VenueCrowdPage,
  WhatIfPage,
} from "./pages";
import type { DashboardData, EventRow, PageKey } from "./types";

const groups = [
  {
    label: "Workspace",
    items: [
      { id: "overview", label: "Overview", icon: LayoutDashboard },
      { id: "rooms", label: "Find a room", icon: DoorOpen },
      { id: "schedule", label: "Timetable", icon: CalendarDays },
    ],
  },
  {
    label: "Insights",
    items: [
      { id: "congestion", label: "Congestion", icon: BarChart3 },
      { id: "crowd", label: "Crowd forecast", icon: Activity },
      { id: "flow", label: "Campus flow", icon: Route },
      { id: "free", label: "Free periods", icon: Coffee },
      { id: "faculty", label: "Faculty", icon: UsersRound },
    ],
  },
  {
    label: "Project",
    items: [
      { id: "cleaning", label: "Data & cleaning", icon: Database },
      { id: "explore", label: "Explore data", icon: BarChart3 },
      { id: "pipeline", label: "Process data", icon: Workflow },
      { id: "models", label: "Train & evaluate", icon: BrainCircuit },
      { id: "whatif", label: "What-if studio", icon: Settings2 },
      { id: "method", label: "Methodology", icon: CircleHelp },
    ],
  },
] as const;

const pageTitles: Record<PageKey, { title: string; subtitle: string }> = {
  overview: { title: "Campus overview", subtitle: "A calm, clear view of your timetable today." },
  rooms: { title: "Find a classroom", subtitle: "Search the timetable for a room that is free when you need it." },
  schedule: { title: "Timetable explorer", subtitle: "Find an event by division, subject, faculty, room, or time." },
  congestion: { title: "Congestion insights", subtitle: "See which slots and wings carry the most scheduled pressure." },
  crowd: { title: "Venue crowd forecast", subtitle: "Explore a synthetic, hourly crowd forecast for the library and canteens." },
  flow: { title: "Campus flow", subtitle: "Explore student movement between consecutive class hours." },
  free: { title: "Free periods", subtitle: "Review scheduled free time as an assumption-based shared-space signal." },
  faculty: { title: "Faculty workload", subtitle: "Search teaching assignments and compare scheduled hours." },
  cleaning: { title: "Data & cleaning", subtitle: "Follow each source row through the extraction and review process." },
  explore: { title: "Explore the data", subtitle: "Explore schedule distributions before interpreting the derived metrics." },
  pipeline: { title: "Project workflow", subtitle: "Run the reproducible pipeline from raw timetable to analysis." },
  models: { title: "Model studio", subtitle: "Compare timetable-derived models against simple baselines." },
  whatif: { title: "What-if studio", subtitle: "Test a timetable move before changing the schedule." },
  method: { title: "Method & assumptions", subtitle: "Understand the definitions, decisions, and limitations behind each chart." },
};

function App() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [page, setPage] = useState<PageKey>("overview");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [search, setSearch] = useState("");
  const [searchResults, setSearchResults] = useState<EventRow[]>([]);
  const [searchOpen, setSearchOpen] = useState(false);
  const [focusEvent, setFocusEvent] = useState("");

  async function reload() {
    setLoading(true);
    setError("");
    try {
      setData(await getDashboard());
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not load dashboard data.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    void reload();
  }, []);

  useEffect(() => {
    if (search.trim().length < 2) {
      setSearchResults([]);
      return;
    }
    let active = true;
    const timer = window.setTimeout(() => {
      void searchEvents(search.trim()).then((rows) => {
        if (active) setSearchResults(rows.slice(0, 7));
      }).catch((reason: unknown) => {
        if (active) setError(reason instanceof Error ? reason.message : "Search failed.");
      });
    }, 180);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [search]);

  function chooseEvent(event: EventRow) {
    setFocusEvent(event.row_id);
    setPage("schedule");
    setSearchOpen(false);
    setSearch("");
  }

  const title = pageTitles[page];

  return (
    <div className="app-backdrop">
      <div className="app-shell">
        <aside className="sidebar">
          <button className="brand" onClick={() => setPage("overview")} aria-label="CampusFlow home">
            <span className="brand-mark">C.</span>
          </button>
          <div className="sidebar-scroll">
            {groups.map((group) => (
              <section className="nav-group" key={group.label}>
                <p className="nav-heading">{group.label}</p>
                {group.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <button
                      className={`nav-item ${page === item.id ? "active" : ""}`}
                      key={item.id}
                      onClick={() => setPage(item.id)}
                      title={item.label}
                    >
                      <Icon size={17} strokeWidth={2} />
                      <span>{item.label}</span>
                    </button>
                  );
                })}
              </section>
            ))}
          </div>
          <div className="sidebar-footer">
            <span className="status-dot" />
            <span>Timetable data</span>
            <button className="icon-button tiny" onClick={() => void reload()} title="Refresh data">
              <Activity size={15} />
            </button>
          </div>
        </aside>

        <main className="main-panel">
          <header className="topbar">
            <div className="mobile-brand"><span className="brand-mark">C.</span></div>
            <div className="welcome">
              <p className="eyebrow">CampusFlow · timetable intelligence</p>
              <h1>Welcome back <span className="wave">👋</span></h1>
              <p className="page-description">{title.subtitle}</p>
            </div>
            <div className="top-actions">
              <div className="global-search-wrap">
                <Search size={17} />
                <input
                  aria-label="Search timetable"
                  placeholder="Search subject, faculty, division, room..."
                  value={search}
                  onFocus={() => setSearchOpen(true)}
                  onChange={(event) => {
                    setSearch(event.target.value);
                    setSearchOpen(true);
                  }}
                  onKeyDown={(event) => {
                    if (event.key === "Escape") setSearchOpen(false);
                    if (event.key === "Enter" && searchResults[0]) chooseEvent(searchResults[0]);
                  }}
                />
                {search && (
                  <button className="clear-search" onClick={() => setSearch("")} aria-label="Clear search">
                    <X size={14} />
                  </button>
                )}
                {searchOpen && search.trim().length > 1 && (
                  <div className="search-popover">
                    {searchResults.length ? searchResults.map((event) => (
                      <button key={event.row_id} className="search-result" onClick={() => chooseEvent(event)}>
                        <span className="result-icon"><CalendarDays size={15} /></span>
                        <span className="result-copy">
                          <strong>{event.course_code} <small>{event.batch ? `· ${event.batch}` : ""}</small></strong>
                          <span>{event.division} · {event.day} {event.slot_start} · {event.room}</span>
                        </span>
                        <ChevronDown size={14} className="result-arrow" />
                      </button>
                    )) : (
                      <div className="search-empty">{error || "Searching timetable…"}</div>
                    )}
                  </div>
                )}
              </div>
              <button className="avatar-button" onClick={() => setPage("method")} title="About this project">
                CF
              </button>
            </div>
          </header>

          {error && !data && (
            <div className="load-error">
              <div><strong>Dashboard API is not connected.</strong><span>{error}</span></div>
              <p>Start the local API and Vite frontend from the project instructions.</p>
              <button className="button button-dark" onClick={() => void reload()}>Retry connection</button>
            </div>
          )}
          {loading && !data && <div className="loading-state"><span className="loader" /> Loading timetable insights...</div>}

          {data && (
            <div className="page-content" onClick={() => searchOpen && setSearchOpen(false)}>
              <div className="page-title-row">
                <div>
                  <span className="section-kicker">{title.title}</span>
                  <h2>{title.title}</h2>
                </div>
                <span className={`data-badge ${page === "crowd" ? "synthetic-badge" : ""}`}><span className="status-dot" />{page === "crowd" ? "Synthetic demonstration" : "Live from processed timetable"}</span>
              </div>
              {page === "overview" && <OverviewPage data={data} go={setPage} />}
              {page === "rooms" && <RoomFinderPage data={data} />}
              {page === "schedule" && <SchedulePage data={data} focusEvent={focusEvent} />}
              {page === "congestion" && <CongestionPage data={data} />}
              {page === "crowd" && <VenueCrowdPage data={data} />}
              {page === "flow" && <FlowPage data={data} />}
              {page === "free" && <FreeTimePage data={data} />}
              {page === "faculty" && <FacultyPage data={data} />}
              {page === "cleaning" && <CleaningPage data={data} />}
              {page === "explore" && <DataExplorerPage data={data} />}
              {page === "pipeline" && <PipelinePage onComplete={reload} />}
              {page === "models" && <ModelsPage data={data} onComplete={reload} />}
              {page === "whatif" && <WhatIfPage data={data} />}
              {page === "method" && <MethodPage data={data} />}
            </div>
          )}
        </main>
      </div>
    </div>
  );
}

export default App;
