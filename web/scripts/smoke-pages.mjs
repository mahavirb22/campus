import React from "react";
import { renderToString } from "react-dom/server";
import { fileURLToPath } from "node:url";
import { createServer } from "vite";

const server = await createServer({
  configFile: fileURLToPath(new URL("../vite.config.ts", import.meta.url)),
  server: { middlewareMode: true },
  appType: "custom",
});

try {
  const pages = await server.ssrLoadModule("/src/pages.tsx");
  const data = {
    events: [],
    slots: [],
    rooms: [],
    flows: [],
    division_days: [],
    faculty: [],
    quality: [{}],
    cleaning_rules: [],
    cleaning_log: [],
    metrics: [],
    top_slots: [],
    model_results: [],
    model_features: [],
    predictions: [],
    suggested_moves: [],
    room_clusters: [],
    anomalies: [],
    venue_crowd_results: [],
    venue_crowd_validation: [],
    venue_crowd_forecast: [],
    venue_crowd_features: [],
    venue_crowd_dataset: { rows: 0, from: "", through: "", venues: [], origin: "synthetic" },
    venue_crowd_sample: [],
    assumptions: {},
  };
  const pageCases = [
    ["Overview", pages.OverviewPage, { data, go: () => {} }],
    ["Rooms", pages.RoomFinderPage, { data }],
    ["Schedule", pages.SchedulePage, { data, focusEvent: "" }],
    ["Congestion", pages.CongestionPage, { data }],
    ["Crowd forecast", pages.VenueCrowdPage, { data }],
    ["Flow", pages.FlowPage, { data }],
    ["Free periods", pages.FreeTimePage, { data }],
    ["Faculty", pages.FacultyPage, { data }],
    ["Cleaning", pages.CleaningPage, { data }],
    ["Explore data", pages.DataExplorerPage, { data }],
    ["Pipeline", pages.PipelinePage, { onComplete: async () => {} }],
    ["Models", pages.ModelsPage, { data, onComplete: async () => {} }],
    ["What-if", pages.WhatIfPage, { data }],
    ["Methodology", pages.MethodPage, { data }],
  ];

  for (const [name, Component, props] of pageCases) {
    if (!Component) throw new Error(`Missing page component: ${name}`);
    const markup = renderToString(React.createElement(Component, props));
    if (!markup) throw new Error(`Page rendered no markup: ${name}`);
    console.log(`PASS ${name}`);
  }
} finally {
  await server.close();
}
