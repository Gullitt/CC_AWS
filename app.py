"""Cosplay costume loan CRUD API on EC2, backed by Amazon RDS for MySQL."""
import json
import os
import uuid
from datetime import date

import pymysql
from flask import Flask, jsonify, request

app = Flask(__name__)
REQUIRED = ("costumeName", "characterName", "size", "borrowerName", "borrowerId", "loanDate", "dueDate")
FIELDS = REQUIRED + ("status",)
SIZES = ("XS", "S", "M", "L", "XL", "XXL")
SCHEMA = """CREATE TABLE IF NOT EXISTS loans (
  loanId CHAR(36) PRIMARY KEY,
  costumeName VARCHAR(100) NOT NULL,
  characterName VARCHAR(100) NOT NULL,
  size VARCHAR(4) NOT NULL,
  borrowerName VARCHAR(100) NOT NULL,
  borrowerId VARCHAR(50) NOT NULL,
  loanDate DATE NOT NULL,
  dueDate DATE NOT NULL,
  status VARCHAR(10) NOT NULL)"""


def config():
    """DB settings come from Secrets Manager; DB_CONFIG overrides for local tests."""
    if os.environ.get("DB_CONFIG"):
        return json.loads(os.environ["DB_CONFIG"])
    import boto3
    client = boto3.client("secretsmanager", region_name="us-east-1")
    secret = client.get_secret_value(SecretId="cosplay-loans/db")
    return json.loads(secret["SecretString"])


def query(sql, args=()):
    cfg = config()
    conn = pymysql.connect(host=cfg["host"], user=cfg["username"], password=cfg["password"],
                           database=cfg["dbname"], port=int(cfg.get("port", 3306)), autocommit=True, connect_timeout=5,
                           cursorclass=pymysql.cursors.DictCursor)
    try:
        with conn.cursor() as cur:
            cur.execute(SCHEMA)
            cur.execute(sql, args)
            return cur.fetchall()
    finally:
        conn.close()


def find(loan_id):
    rows = query("SELECT * FROM loans WHERE loanId=%s", (loan_id,))
    if not rows:
        return None
    return {k: v.isoformat() if isinstance(v, date) else v for k, v in rows[0].items()}


def validate(data):
    for field in REQUIRED:
        value = data.get(field)
        if not isinstance(value, str) or not value.strip():
            return f"'{field}' is required"
        limit = 50 if field == "borrowerId" else 100
        if len(value) > limit:
            return f"'{field}' is too long"
    if data["size"] not in SIZES:
        return "size must be one of " + ", ".join(SIZES)
    try:
        start, due = (date.fromisoformat(data[f]) for f in ("loanDate", "dueDate"))
    except ValueError:
        return "dates must use YYYY-MM-DD"
    if due < start:
        return "dueDate cannot be before loanDate"
    if data.get("status") not in ("BORROWED", "RETURNED"):
        return "status must be BORROWED or RETURNED"
    return None


def error(message, code):
    return jsonify(error=message), code


@app.post("/loans")
def create_loan():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error("body must be a JSON object", 400)
    data = {"status": "BORROWED", **data}
    problem = validate(data)
    if problem:
        return error(problem, 400)
    loan_id = str(uuid.uuid4())
    query("INSERT INTO loans (loanId," + ",".join(FIELDS) + ") VALUES (" + ",".join(["%s"] * (len(FIELDS) + 1)) + ")",
          [loan_id] + [data[f] for f in FIELDS])
    return jsonify(find(loan_id)), 201


@app.get("/loans")
def list_loans():
    rows = query("SELECT * FROM loans ORDER BY loanDate DESC, loanId LIMIT 100")
    return jsonify([{k: v.isoformat() if isinstance(v, date) else v for k, v in row.items()}
                    for row in rows])


@app.get("/loans/<loan_id>")
def read_loan(loan_id):
    loan = find(loan_id)
    return jsonify(loan) if loan else error("loan not found", 404)


@app.put("/loans/<loan_id>")
def update_loan(loan_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not set(data) & set(FIELDS):
        return error("supply a JSON object with fields to change", 400)
    current = find(loan_id)
    if not current:
        return error("loan not found", 404)
    merged = {**current, **data}
    problem = validate(merged)
    if problem:
        return error(problem, 400)
    query("UPDATE loans SET " + ",".join(f + "=%s" for f in FIELDS) + " WHERE loanId=%s",
          [merged[f] for f in FIELDS] + [loan_id])
    return jsonify(find(loan_id))


@app.delete("/loans/<loan_id>")
def delete_loan(loan_id):
    if not find(loan_id):
        return error("loan not found", 404)
    query("DELETE FROM loans WHERE loanId=%s", (loan_id,))
    return "", 204


@app.get("/health")
def health():
    try:
        row = query("SELECT VERSION() AS version")[0]
    except Exception:
        app.logger.exception("health check failed")  # details stay in the server log
        return jsonify(status="error"), 500
    return jsonify(status="ok", database="connected", mysqlVersion=row["version"])


@app.errorhandler(Exception)
def unexpected(exc):
    from werkzeug.exceptions import HTTPException
    if isinstance(exc, HTTPException):
        return error(exc.description, exc.code)
    app.logger.exception("request failed")
    return error("internal error", 500)


PAGE = """<!doctype html>
<html lang="id"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Cosplay Loans</title>
<style>
:root{--ink:#3b2a4d;--mute:#8a7a9e;--pink:#ff7eb6;--pinkd:#e0488e;--mint:#7fe0c3;--card:#ffffffcc;--line:#ffd3e6}
*{box-sizing:border-box}
body{margin:0;min-height:100vh;color:var(--ink);font-family:"Hiragino Maru Gothic ProN","Yu Gothic","Noto Sans JP",system-ui,sans-serif;background:linear-gradient(160deg,#fff0f7 0%,#f2eeff 55%,#e8f6ff 100%)}
main{max-width:720px;margin:auto;padding:32px 16px 48px}
header{text-align:center;margin-bottom:22px}
h1{margin:0;font-size:34px;letter-spacing:1px}h1 span{color:var(--pink)}
.jp{color:var(--mute);margin:6px 0 12px;font-size:15px;letter-spacing:4px}
.badge{display:inline-block;background:#fff;border:2px dashed var(--line);border-radius:99px;padding:5px 14px;font-size:13px;color:var(--pinkd)}
section{background:var(--card);border:2px solid var(--line);border-radius:22px;padding:20px;margin-bottom:18px;box-shadow:0 8px 24px #ff7eb622}
h2{margin:0 0 14px;font-size:18px}
form{display:grid;grid-template-columns:1fr 1fr;gap:12px}
@media(max-width:560px){form{grid-template-columns:1fr}}
.full{grid-column:1/-1}
label{display:block;font-size:13px;color:var(--mute);margin-bottom:4px}
input,select{width:100%;padding:10px 12px;border-radius:12px;border:2px solid var(--line);background:#fff;color:var(--ink);font:inherit}
input:focus,select:focus{outline:none;border-color:var(--pink)}
button{cursor:pointer;border:0;border-radius:99px;padding:9px 18px;font:inherit;font-weight:700;background:var(--pink);color:#fff}
button:hover{background:var(--pinkd)}
button.alt{background:#fff;color:var(--pinkd);border:2px solid var(--pink)}
form button{width:100%}
#msg{min-height:20px;margin:6px 0 0;font-size:14px;color:var(--pinkd);text-align:center}
.item{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;background:#fff;border:2px solid var(--line);border-radius:16px;padding:12px 14px;margin-bottom:10px}
.item b{font-size:16px}.item small{display:block;color:var(--mute);margin-top:3px}
.tag{font-size:11px;border-radius:99px;padding:2px 9px;margin-left:8px;background:var(--pink);color:#fff;font-weight:700}.tag.RETURNED{background:var(--mint);color:#0b4a3a}
.actions{display:flex;gap:8px}
.empty{text-align:center;color:var(--mute);margin:8px 0}
pre{white-space:pre-wrap;word-break:break-all;font-size:12px;background:#fff;border:2px solid var(--line);border-radius:12px;padding:12px;margin:12px 0 0}pre:empty{display:none}
</style></head><body><main>
<header><h1>Cosplay <span>Loans</span> &#10047;</h1><p class="jp">コスプレ貸出</p><span class="badge" id="db">Memeriksa database...</span></header>
<section><h2>Pinjam kostum &#9825;</h2><form id="form">
<div><label for="costumeName">Nama kostum</label><input id="costumeName" required maxlength="100"></div>
<div><label for="characterName">Karakter</label><input id="characterName" required maxlength="100"></div>
<div><label for="size">Ukuran</label><select id="size"><option>XS</option><option>S</option><option selected>M</option><option>L</option><option>XL</option><option>XXL</option></select></div>
<div><label for="borrowerName">Nama peminjam</label><input id="borrowerName" required maxlength="100"></div>
<div><label for="borrowerId">ID peminjam</label><input id="borrowerId" required maxlength="50"></div>
<div><label for="loanDate">Tanggal pinjam</label><input id="loanDate" type="date" required></div>
<div><label for="dueDate">Tanggal kembali</label><input id="dueDate" type="date" required></div>
<div class="full"><button>Simpan peminjaman</button><p id="msg" role="status"></p></div></form></section>
<section><h2>Daftar peminjaman</h2><div id="list"></div></section>
<section><h2>Tes koneksi dan CRUD</h2><button class="alt" id="runBtn" type="button">Run test</button><pre id="out"></pre></section>
</main>
<script>
const $ = id => document.getElementById(id);
const FIELDS = ["costumeName","characterName","size","borrowerName","borrowerId","loanDate","dueDate"];
async function api(method, path, body) {
  const r = await fetch(path, {method, headers: {"Content-Type": "application/json"},
                               body: body && JSON.stringify(body)});
  const text = await r.text();
  let data = {};
  try { data = JSON.parse(text); } catch (e) {}
  return {ok: r.ok, status: r.status, text, data};
}
function el(tag, text, cls) {
  const node = document.createElement(tag);
  node.textContent = text || "";
  if (cls) node.className = cls;
  return node;
}
function button(text, cls, action) {
  const b = el("button", text, cls);
  b.onclick = async () => {
    const r = await action();
    $("msg").textContent = r.ok ? "" : (r.data.error || "Gagal");
    load();
  };
  return b;
}
async function load() {
  const r = await api("GET", "/loans");
  const list = $("list");
  list.replaceChildren();
  if (!r.ok) return list.append(el("p", "Daftar tidak bisa dimuat.", "empty"));
  if (!r.data.length) return list.append(el("p", "Belum ada peminjaman (´・ω・`)", "empty"));
  for (const x of r.data) {
    const card = el("div", "", "item"), info = el("div"), actions = el("div", "", "actions");
    const title = el("b", x.costumeName);
    title.append(el("span", x.status === "RETURNED" ? "Dikembalikan" : "Dipinjam", "tag " + x.status));
    info.append(title, el("small", x.characterName + " | Ukuran " + x.size),
      el("small", x.borrowerName + " (" + x.borrowerId + ")"),
      el("small", x.loanDate + " s.d. " + x.dueDate));
    if (x.status === "BORROWED")
      actions.append(button("Kembalikan", "alt", () => api("PUT", "/loans/" + x.loanId, {status: "RETURNED"})));
    actions.append(button("Hapus", "", async () => confirm("Hapus data ini?")
      ? api("DELETE", "/loans/" + x.loanId) : {ok: true}));
    card.append(info, actions);
    list.append(card);
  }
}
$("form").onsubmit = async e => {
  e.preventDefault();
  const r = await api("POST", "/loans", Object.fromEntries(FIELDS.map(f => [f, $(f).value])));
  $("msg").textContent = r.ok ? "Tersimpan ✿" : r.data.error;
  if (r.ok) { $("form").reset(); load(); }
};
$("runBtn").onclick = async () => {
  const out = $("out");
  out.textContent = new Date().toISOString() + " on " + location.host + "\\n\\n";
  async function call(method, path, body) {
    const r = await api(method, path, body);
    out.textContent += method + " " + path + " -> " + r.status + "\\n" + r.text + "\\n";
    return r.data;
  }
  await call("GET", "/health");
  const loan = await call("POST", "/loans", {costumeName: "Wizard robe set", characterName: "Original wizard",
    size: "M", borrowerName: "Test User", borrowerId: "T001", loanDate: "2026-11-27", dueDate: "2026-11-30"});
  if (!loan.loanId) return;
  const p = "/loans/" + loan.loanId;
  await call("GET", p);
  await call("PUT", p, {status: "RETURNED"});
  await call("DELETE", p);
  await call("GET", p);
  load();
};
api("GET", "/health").then(r => $("db").textContent = r.ok
  ? "Database terhubung (MySQL " + r.data.mysqlVersion + ")" : "Database belum terhubung");
load();
</script></body></html>"""


@app.get("/")
def index():
    return PAGE
