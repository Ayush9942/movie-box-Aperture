import { Hono } from "hono";
import { cors } from "hono/cors";
import { API_VERSION } from "./config.js";
import { catalogRoutes } from "./routes/catalog.js";
import { homeRoutes } from "./routes/home.js";
import { searchRoutes } from "./routes/search.js";
import { streamRoutes } from "./routes/stream.js";
import { UpstreamError } from "./upstream.js";

const app = new Hono();

app.use("*", cors());

app.onError((err, c) => {
  if (err instanceof UpstreamError) {
    return c.json({ detail: err.message }, err.status as any);
  }
  return c.json({ detail: err?.message || "Internal server error" }, 500);
});

app.get("/health", (c) =>
  c.json({ status: "ok", runtime: "hono-ts", version: API_VERSION })
);

app.route("/", homeRoutes);
app.route("/", catalogRoutes);
app.route("/", searchRoutes);
app.route("/", streamRoutes);

export default app;
