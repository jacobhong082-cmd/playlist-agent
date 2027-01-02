// Hole Town server: serves the game files and runs one room per link code.
import { DurableObject } from "cloudflare:workers";

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    const m = url.pathname.match(/^\/ws\/([A-Z0-9]{4})$/);
    if (m) {
      if (req.headers.get("Upgrade") !== "websocket") return new Response("websocket only", { status: 426 });
      return env.ROOM.get(env.ROOM.idFromName(m[1])).fetch(req);
    }
    return env.ASSETS.fetch(req);
  },
};

export class Room extends DurableObject {
  list(ex) { return this.ctx.getWebSockets().filter(w => w !== ex).map(ws => ({ ws, a: ws.deserializeAttachment() || {} })).filter(x => x.a.id).sort((x, y) => x.a.at - y.a.at); }
  host(ex) { const l = this.list(ex); return l.length ? l[0].a.id : null; }
  roster(ex) {
    const players = this.list(ex).map(x => ({ id: x.a.id, name: x.a.name || "?", skin: x.a.skin || 0 }));
    this.all({ t: "roster", players, host: this.host(ex) }, ex);
  }
  all(m, except) { const s = JSON.stringify(m); for (const ws of this.ctx.getWebSockets()) if (ws !== except) { try { ws.send(s); } catch (e) {} } }
  async fetch(req) {
    const [client, server] = Object.values(new WebSocketPair());
    this.ctx.acceptWebSocket(server);
    if (this.list().length >= 4) { server.send(JSON.stringify({ t: "full" })); server.close(1000, "full"); return new Response(null, { status: 101, webSocket: client }); }
    const id = crypto.randomUUID().slice(0, 8);
    server.serializeAttachment({ id, at: Date.now(), name: "?", skin: 0 });
    server.send(JSON.stringify({ t: "welcome", id }));
    this.roster();
    return new Response(null, { status: 101, webSocket: client });
  }
  webSocketMessage(ws, raw) {
    if (typeof raw !== "string" || raw.length > 20000) return;
    let m; try { m = JSON.parse(raw); } catch (e) { return; }
    const a = ws.deserializeAttachment() || {};
    if (m.t === "hello") {
      a.name = String(m.name || "?").slice(0, 10); a.skin = Math.max(0, Math.min(20, m.skin | 0));
      ws.serializeAttachment(a); this.roster(); return;
    }
    if (m.t === "start") {
      if (a.id !== this.host()) return;
      this.all({ t: "start", level: Math.max(1, Math.min(99, m.level | 0)), seats: this.list().map(x => x.a.id) });
      return;
    }
    if (["st", "ko", "eaten", "freeze"].includes(m.t)) { m.from = a.id; this.all(m, ws); }
  }
  webSocketClose(ws) { try { ws.close(); } catch (e) {} this.roster(ws); }
  webSocketError(ws) { this.roster(ws); }
}
