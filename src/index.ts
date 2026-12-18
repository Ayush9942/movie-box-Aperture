import { serve } from "@hono/node-server";
import app from "./app.js";
import { BIND_HOST, DEFAULT_HOST, PORT } from "./config.js";
import { backgroundRefreshHome } from "./upstream.js";

// Pre-warm home cache & bearer token on startup
void backgroundRefreshHome(DEFAULT_HOST);

serve({ fetch: app.fetch, hostname: BIND_HOST, port: PORT }, (info) => {
  console.log(`Movie Box Aperture (Hono/TS) listening on http://${BIND_HOST}:${info.port}`);
});
