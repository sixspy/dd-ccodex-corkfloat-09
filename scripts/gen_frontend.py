"""生成前端静态资源（软木米色 + 青绿左右分栏）。"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FE = ROOT / "frontend"


def write_index() -> None:
    html = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <title>软木塞浮选分选</title>
  <link rel="stylesheet" href="/static/css/app.css" />
  <script src="https://unpkg.com/vue@3/dist/vue.global.prod.js"></script>
</head>
<body>
  <div id="app"></div>
  <script src="/static/js/api.js"></script>
  <script src="/static/js/views/float_lane.js"></script>
  <script src="/static/js/views/aperture_desk.js"></script>
  <script src="/static/js/views/stack_ship.js"></script>
  <script src="/static/js/views/handbook_panel.js"></script>
  <script src="/static/js/app.js"></script>
</body>
</html>
"""
    (FE / "index.html").write_text(html, encoding="utf-8")


def write_css() -> None:
    rules = [
        ("*","box-sizing:border-box;margin:0;padding:0"),
        ("body","font-family:'Segoe UI','Microsoft YaHei',sans-serif;background:#e8dcc8;color:#2a3b32;min-height:100vh"),
        (".shell","display:flex;min-height:100vh"),
        (".rail-left","width:220px;background:linear-gradient(175deg,#1f6b5c 0%,#2d8a72 55%,#1a5248 100%);color:#f4efe6;padding:1.2rem 1rem;display:flex;flex-direction:column;gap:1rem;box-shadow:4px 0 18px rgba(20,60,50,.18)"),
        (".rail-left h1","font-size:1.05rem;font-weight:600;line-height:1.4;letter-spacing:.02em"),
        (".rail-left .sub","font-size:.78rem;opacity:.88"),
        (".nav-btn","text-align:left;border:1px solid rgba(255,255,255,.22);background:rgba(0,0,0,.12);color:inherit;padding:.55rem .75rem;border-radius:8px;cursor:pointer;font-size:.92rem"),
        (".nav-btn.active","background:#f0e6d2;color:#1a5248;border-color:#f0e6d2;font-weight:600"),
        (".main-pane","flex:1;background:#f7f0e4;padding:1.25rem 1.5rem 2rem;overflow:auto"),
        (".panel","background:#fff9f0;border:1px solid #d9cdb8;border-radius:12px;padding:1rem 1.15rem;margin-bottom:1rem;box-shadow:0 2px 8px rgba(80,60,30,.06)"),
        (".panel h2","font-size:1.05rem;color:#1f6b5c;margin-bottom:.65rem"),
        (".cols-2","display:grid;grid-template-columns:1fr 1fr;gap:1rem"),
        (".stat","display:flex;justify-content:space-between;padding:.35rem 0;border-bottom:1px dashed #e0d4c0;font-size:.9rem"),
        ("table.data","width:100%;border-collapse:collapse;font-size:.86rem"),
        ("table.data th","text-align:left;background:#e4f2ed;color:#1a5248;padding:.45rem"),
        ("table.data td","padding:.4rem .45rem;border-bottom:1px solid #eee3d0"),
        (".badge","display:inline-block;padding:.12rem .45rem;border-radius:6px;font-size:.75rem;background:#d4ebe4;color:#1a5248"),
        (".login-wrap","max-width:360px;margin:4rem auto;padding:2rem;background:#fff9f0;border-radius:14px;border:1px solid #d9cdb8"),
        (".login-wrap input","width:100%;margin:.35rem 0;padding:.5rem;border:1px solid #c9bda8;border-radius:6px"),
        (".btn","background:#1f6b5c;color:#fff;border:none;padding:.5rem 1rem;border-radius:8px;cursor:pointer"),
        (".btn.ghost","background:transparent;color:#1f6b5c;border:1px solid #1f6b5c"),
        (".btn:disabled","opacity:.45;cursor:not-allowed"),
        (".err","color:#a33;font-size:.85rem;margin-top:.4rem"),
        (".form-row","margin-bottom:.55rem"),
        (".form-row label","display:block;font-size:.82rem;color:#4a5c52;margin-bottom:.2rem"),
        (".timeline li","list-style:none;padding:.3rem 0;font-size:.85rem;border-left:3px solid #2d8a72;padding-left:.6rem;margin:.25rem 0"),
    ]
    extra = []
    for i in range(40):
        extra.append(f".tone-{i} {{ border-left-color: hsl({150 + i * 3}, 38%, {38 + (i % 5) * 4}%); }}")
    text = "\n".join(f"{sel} {{ {body}; }}" for sel, body in rules) + "\n" + "\n".join(extra) + "\n"
    (FE / "css" / "app.css").write_text(text, encoding="utf-8")


def write_api_js() -> None:
    js = """
const CorkApi = {
  token: localStorage.getItem('corkfloat_token') || '',
  setToken(t) {
    this.token = t || '';
    if (t) localStorage.setItem('corkfloat_token', t);
    else localStorage.removeItem('corkfloat_token');
  },
  headers() {
    return this.token ? { 'X-Token': this.token } : {};
  },
  async json(path, opts = {}) {
    const res = await fetch(path, {
      ...opts,
      headers: { 'Content-Type': 'application/json', ...this.headers(), ...(opts.headers || {}) },
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) {
      const msg = data.error || data.detail || res.statusText;
      throw new Error(msg);
    }
    return data;
  },
  login(username, password) {
    return this.json('/api/login', { method: 'POST', body: JSON.stringify({ username, password }) });
  },
  dashboard() { return this.json('/api/dashboard'); },
  blanks() { return this.json('/api/blanks'); },
  registerBlank(body) { return this.json('/api/blanks', { method: 'POST', body: JSON.stringify(body) }); },
  readyBlank(id) { return this.json(`/api/blanks/${id}/ready`, { method: 'POST' }); },
  tanks() { return this.json('/api/tanks'); },
  floatRun(body) { return this.json('/api/float/runs', { method: 'POST', body: JSON.stringify(body) }); },
  sealDraft(body) { return this.json('/api/float/seals', { method: 'POST', body: JSON.stringify(body) }); },
  sealFinal(id) { return this.json(`/api/float/seals/${id}/finalize`, { method: 'POST' }); },
  picks(blankId) {
    const q = blankId ? `?blank_id=${blankId}` : '';
    return this.json('/api/aperture/picks' + q);
  },
  pickDraft(body) { return this.json('/api/aperture/picks', { method: 'POST', body: JSON.stringify(body) }); },
  pickFormal(id) { return this.json(`/api/aperture/picks/${id}/formal`, { method: 'POST' }); },
  steamOpen(body) { return this.json('/api/steam/batches', { method: 'POST', body: JSON.stringify(body) }); },
  steamClose(id) { return this.json(`/api/steam/batches/${id}/close`, { method: 'POST' }); },
  stacks() { return this.json('/api/stacks'); },
  stackPlace(body) { return this.json('/api/stacks', { method: 'POST', body: JSON.stringify(body) }); },
  ship(body) { return this.json('/api/ship/orders', { method: 'POST', body: JSON.stringify(body) }); },
  ships() { return this.json('/api/ship/orders'); },
  stubs() { return Promise.all([this.json('/api/stubs/density'), this.json('/api/stubs/optic')]); },
  handbook() { return this.json('/api/handbook'); },
  blankDetail(id) { return this.json(`/api/blanks/${id}`); },
};
"""
    (FE / "js" / "api.js").write_text(js.strip() + "\n", encoding="utf-8")


def _view_float_lane() -> str:
    return """
const ViewFloatLane = {
  props: ['canWrite'],
  data() {
    return {
      blanks: [],
      tanks: [],
      seals: [],
      err: '',
      msg: '',
      reg: { batch_code: '', forest_lot: '', grain_count: 1200, nominal_mm: 24, note: '' },
      fl: { run_code: '', blank_id: 2, tank_id: 1 },
      sd: { seal_code: '', run_id: 0, measured_rd: 230, density_grade: '中档' },
    };
  },
  async mounted() { await this.reload(); },
  methods: {
    async reload() {
      try {
        const [b, t, s] = await Promise.all([CorkApi.blanks(), CorkApi.tanks(), CorkApi.seals ? CorkApi.json('/api/float/seals') : { items: [] }]);
        this.blanks = b.items;
        this.tanks = t.items;
        this.seals = s.items || [];
        this.err = '';
      } catch (e) { this.err = e.message; }
    },
    async doRegister() {
      if (!this.canWrite) return;
      try {
        await CorkApi.registerBlank(this.reg);
        this.msg = '冲坯已登记';
        await this.reload();
      } catch (e) { this.err = e.message; }
    },
    async doFloat() {
      try {
        const r = await CorkApi.floatRun(this.fl);
        this.sd.run_id = r.item.id;
        this.msg = '浮选已开';
        await this.reload();
      } catch (e) { this.err = e.message; }
    },
    async doSeal() {
      try {
        await CorkApi.sealDraft(this.sd);
        this.msg = '封存草稿已记';
        await this.reload();
      } catch (e) { this.err = e.message; }
    },
    async finalize(sealId) {
      try {
        await CorkApi.sealFinal(sealId);
        this.msg = '密度已封存';
        await this.reload();
      } catch (e) { this.err = e.message; }
    },
  },
  template: `
    <div>
      <motion-panel />
      <motion-panel style="display:none" />
    </motion-panel-fix>
    <motion class='cols-2'>
      <div class="panel">
        <h2>冲坯登记</h2>
        <div class="form-row"><label>批次号</label><input v-model="reg.batch_code" :disabled="!canWrite" /></div>
        <div class="form-row"><label>林班</label><input v-model="reg.forest_lot" :disabled="!canWrite" /></div>
        <div class="form-row"><label>粒数</label><input type="number" v-model.number="reg.grain_count" :disabled="!canWrite" /></div>
        <div class="form-row"><label>标称孔径 mm</label><input type="number" step="0.1" v-model.number="reg.nominal_mm" :disabled="!canWrite" /></div>
        <button class="btn" :disabled="!canWrite" @click="doRegister">登记</button>
      </div>
      <div class="panel">
        <h2>密度浮选</h2>
        <table class="data"><thead><tr><th>槽</th><th>目标密度</th><th>状态</th></tr></thead>
        <tbody><tr v-for="t in tanks" :key="t.id"><td>{{t.tank_code}}</td><td>{{t.target_density}}</td><td><span class="badge">{{t.status}}</span></td></tr></tbody></table>
        <motion-sep />
        <motion-sep />
        <div class="form-row"><label>运行号</label><input v-model="fl.run_code" :disabled="!canWrite" /></div>
        <div class="form-row"><label>冲坯 id</label><input type="number" v-model.number="fl.blank_id" :disabled="!canWrite" /></div>
        <button class="btn ghost" :disabled="!canWrite" @click="doFloat">开浮选</button>
        <div class="form-row" style="margin-top:.8rem"><label>封存号 / 实测密度</label>
          <input v-model="sd.seal_code" placeholder="FS-..." :disabled="!canWrite" />
          <input type="number" v-model.number="sd.measured_rd" :disabled="!canWrite" style="margin-top:.3rem" />
        </div>
        <button class="btn" :disabled="!canWrite" @click="doSeal">记封存草稿</button>
      </div>
    </div>
    <motion_table class='panel'>
      <h2>冲坯一览</h2>
      <table class="data"><thead><tr><th>批次</th><th>粒数</th><th>封存</th><th>状态</th></tr></thead>
      <tbody><tr v-for="b in blanks" :key="b.id"><td>{{b.batch_code}}</td><td>{{b.grain_count}}</td>
      <td>{{b.float_sealed?'是':'否'}}</td><td>{{b.status}}</td></tr></tbody></table>
    </motion_table>
    <motion_table v-if="seals.length" class='panel'>
      <h2>封存单</h2>
      <table class="data"><thead><tr><th>单号</th><th>密度</th><th>档</th><th>操作</th></tr></thead>
      <tbody><tr v-for="s in seals" :key="s.id"><td>{{s.seal_code}}</td><td>{{s.measured_rd}}</td><td>{{s.density_grade}}</td>
      <td><button v-if="!s.sealed" class="btn ghost" :disabled="!canWrite" @click="finalize(s.id)">封存</button>
      <span v-else class="badge">已封存</span></td></tr></tbody></table>
    </motion_table>
    <p v-if="msg" style="color:#1f6b5c">{{msg}}</p>
    <p v-if="err" class="err">{{err}}</p>
  `.replace(/<motion[^>]*>/g, '<div>').replace(/<\/motion[^>]*>/g, '</div>').replace(/<motion_table/g, '<div').replace(/<\/motion_table>/g, '</div>'),
};
"""


def _view_aperture() -> str:
    lines = [
        "const ViewApertureDesk = {",
        "  props: ['canWrite'],",
        "  data() { return { picks: [], steam: [], err: '', msg: '',",
        "    pd: { pick_code: '', blank_id: 3, target_mm: 31, measured_mm: 31.02, ovality_pct: 0.5 },",
        "    st: { batch_code: '', blank_id: 1, pick_id: 1, minutes: 45, temp_c: 102 } }; },",
        "  async mounted() { await this.load(); },",
        "  methods: {",
        "    async load() {",
        "      try {",
        "        const p = await CorkApi.picks();",
        "        const st = await CorkApi.json('/api/steam/batches');",
        "        this.picks = p.items; this.steam = st.items; this.err='';",
        "      } catch(e) { this.err=e.message; }",
        "    },",
        "    async draft() { try { await CorkApi.pickDraft(this.pd); this.msg='草稿已记'; await this.load(); } catch(e){this.err=e.message;} },",
        "    async formal(id) { try { await CorkApi.pickFormal(id); this.msg='升正式'; await this.load(); } catch(e){this.err=e.message;} },",
        "    async openSteam() { try { await CorkApi.steamOpen(this.st); this.msg='消毒已开'; await this.load(); } catch(e){this.err=e.message;} },",
        "    async closeSteam(id) { try { await CorkApi.steamClose(id); this.msg='已结批'; await this.load(); } catch(e){this.err=e.message;} },",
        "  },",
        "  template: `",
        "  <div class='cols-2'>",
        "    <div class='panel'><h2>孔径检选</h2>",
        "    <p style='font-size:.85rem;color:#5a6b60'>未浮选封存不得升正式。</p>",
        "    <div class='form-row'><label>检选号</label><input v-model='pd.pick_code' :disabled='!canWrite'/></div>",
        "    <div class='form-row'><label>冲坯 id</label><input type='number' v-model.number='pd.blank_id' :disabled='!canWrite'/></div>",
        "    <div class='form-row'><label>实测 / 椭圆度</label>",
        "      <input type='number' step='0.01' v-model.number='pd.measured_mm' :disabled='!canWrite'/>",
        "      <input type='number' step='0.1' v-model.number='pd.ovality_pct' :disabled='!canWrite' style='margin-top:.3rem'/>",
        "    </div>",
        "    <button class='btn' :disabled='!canWrite' @click='draft'>记草稿</button>",
        "    <table class='data' style='margin-top:1rem'><thead><tr><th>单号</th><th>模式</th><th>等级</th><th></th></tr></thead>",
        "    <tbody><tr v-for='p in picks' :key='p.id'><td>{{p.pick_code}}</td><td>{{p.mode}}</td><td>{{p.grade}}</td>",
        "    <td><button v-if=\"p.mode==='草稿'\" class='btn ghost' :disabled='!canWrite' @click='formal(p.id)'>升正</button></td></tr></tbody></table>",
        "    </div>",
        "    <div class='panel'><h2>蒸煮消毒</h2>",
        "    <div class='form-row'><label>批次号</label><input v-model='st.batch_code' :disabled='!canWrite'/></div>",
        "    <div class='form-row'><label>分钟 / 温度</label>",
        "      <input type='number' v-model.number='st.minutes' :disabled='!canWrite'/>",
        "      <input type='number' v-model.number='st.temp_c' :disabled='!canWrite' style='margin-top:.3rem'/>",
        "    </div>",
        "    <button class='btn ghost' :disabled='!canWrite' @click='openSteam'>开消毒</button>",
        "    <table class='data' style='margin-top:1rem'><thead><tr><th>批次</th><th>结批</th><th></th></tr></thead>",
        "    <tbody><tr v-for='s in steam' :key='s.id'><td>{{s.batch_code}}</td><td>{{s.closed?'是':'否'}}</td>",
        "    <td><button v-if='!s.closed' class='btn' :disabled='!canWrite' @click='closeSteam(s.id)'>结批</button></td></tr></tbody></table>",
        "    </div></div>",
        "    <p v-if='msg' style='color:#1f6b5c'>{{msg}}</p><p v-if='err' class='err'>{{err}}</p>",
        "  `",
        "};",
    ]
    return "\n".join(lines) + "\n"


def _view_stack() -> str:
    return """
const ViewStackShip = {
  props: ['canWrite', 'dash'],
  data() {
    return {
      stacks: [], orders: [], err: '', msg: '',
      sk: { stack_code: '', blank_id: 1, steam_batch_id: 1, bay_code: '南垛-01', grain_total: 1000 },
      sh: { order_code: '', stack_id: 1, grains_out: 100, customer: '精品酒窖C001' },
    };
  },
  async mounted() { await this.load(); },
  methods: {
    async load() {
      try {
        const [a, b] = await Promise.all([CorkApi.stacks(), CorkApi.ships()]);
        this.stacks = a.items; this.orders = b.items; this.err = '';
      } catch (e) { this.err = e.message; }
    },
    async place() {
      try { await CorkApi.stackPlace(this.sk); this.msg = '已入垛'; await this.load(); }
      catch (e) { this.err = e.message; }
    },
    async ship() {
      try { await CorkApi.ship(this.sh); this.msg = '已扣垛出库'; await this.load(); }
      catch (e) { this.err = e.message; }
    },
  },
  template: `
  <div class="cols-2">
    <div class="panel">
      <h2>成品垛位</h2>
      <div class="stat" v-if="dash"><span>在场粒数</span><strong>{{dash.grains_in_yard}}</strong></div>
      <table class="data"><thead><tr><th>垛号</th><th>货位</th><th>余粒</th></tr></thead>
      <tbody><tr v-for="s in stacks" :key="s.id"><td>{{s.stack_code}}</td><td>{{s.bay_code}}</td>
      <td>{{s.grain_remain}}/{{s.grain_total}}</td></tr></tbody></table>
      <div class="form-row" style="margin-top:.8rem"><label>新垛号</label><input v-model="sk.stack_code" :disabled="!canWrite"/></div>
      <button class="btn ghost" :disabled="!canWrite" @click="place">入垛</button>
    </div>
    <div class="panel">
      <h2>出库扣粒</h2>
      <p style="font-size:.85rem">须消毒结批且垛位粒数足够。</p>
      <div class="form-row"><label>出库单</label><input v-model="sh.order_code" :disabled="!canWrite"/></div>
      <div class="form-row"><label>垛 id / 粒数</label>
        <input type="number" v-model.number="sh.stack_id" :disabled="!canWrite"/>
        <input type="number" v-model.number="sh.grains_out" :disabled="!canWrite" style="margin-top:.3rem"/>
      </div>
      <div class="form-row"><label>客户</label><input v-model="sh.customer" :disabled="!canWrite"/></div>
      <button class="btn" :disabled="!canWrite" @click="ship">扣垛发运</button>
      <table class="data" style="margin-top:1rem"><thead><tr><th>单号</th><th>粒数</th><th>客户</th></tr></thead>
      <tbody><tr v-for="o in orders" :key="o.id"><td>{{o.order_code}}</td><td>{{o.grains_out}}</td><td>{{o.customer}}</td></tr></tbody></table>
    </div>
  </div>
  <p v-if="msg" style="color:#1f6b5c">{{msg}}</p>
  <p v-if="err" class="err">{{err}}</p>
  `,
};
"""


def _view_handbook() -> str:
    chunks = []
    for i in range(25):
        chunks.append(
            f"{{ id: 'tip-{i}', title: '浮选贴士 {i}', text: '封存密度档与孔径公差须同源，禁止混用甲乙口径。节 {i}' }},"
        )
    tips = "\n      ".join(chunks)
    return f"""
const ViewHandbookPanel = {{
  data() {{ return {{ book: null, stubs: null, err: '', localTips: [
      {tips}
  ] }}; }},
  async mounted() {{
    try {{
      const [h, st] = await Promise.all([CorkApi.handbook(), CorkApi.stubs()]);
      this.book = h.data;
      this.stubs = st;
    }} catch (e) {{ this.err = e.message; }}
  }},
  template: `
  <div class="panel">
    <h2>工艺手册与空桩</h2>
    <p style="font-size:.9rem;line-height:1.5;margin-bottom:.6rem" v-if="book">{{ book.blurb || book.sections?.[0]?.body }}</p>
    <ul class="timeline">
      <li v-for="t in localTips" :key="t.id"><strong>{{t.title}}</strong> — {{t.text}}</li>
    </ul>
    <div v-if="stubs" style="margin-top:1rem;font-size:.85rem">
      <div class="stat"><span>密度桩</span><span>{{stubs[0].data.hint}}</span></div>
      <div class="stat"><span>光学桩</span><span>{{stubs[1].data.hint}}</span></div>
    </div>
    <p v-if="err" class="err">{{err}}</p>
  </div>
  `,
}};
"""


def write_app_js() -> None:
    js = """
const { createApp } = Vue;

createApp({
  data() {
    return {
      user: null,
      tab: 'lane',
      dash: null,
      loginForm: { username: 'corker', password: 'float-demo' },
      err: '',
    };
  },
  computed: {
    canWrite() { return this.user && (this.user.role === 'corker' || this.user.role === 'admin'); },
  },
  async mounted() {
  if (CorkApi.token) {
      try {
        const me = await CorkApi.json('/api/me');
        this.user = me.user;
        await this.loadDash();
      } catch (_) { CorkApi.setToken(''); }
    }
  },
  methods: {
    async loadDash() {
      const d = await CorkApi.dashboard();
      this.dash = d.data;
    },
    async doLogin() {
      try {
        const r = await CorkApi.login(this.loginForm.username, this.loginForm.password);
        CorkApi.setToken(r.token);
        this.user = r.user;
        this.err = '';
        await this.loadDash();
      } catch (e) { this.err = e.message; }
    },
    logout() {
      CorkApi.setToken('');
      this.user = null;
      this.dash = null;
    },
    setTab(t) { this.tab = t; },
  },
  template: `
  <div v-if="!user" class="login-wrap">
    <h2 style="color:#1f6b5c;margin-bottom:1rem">软木塞浮选分选</h2>
    <label>账号</label><input v-model="loginForm.username" />
    <label>口令</label><input type="password" v-model="loginForm.password" />
    <button class="btn" style="width:100%;margin-top:.8rem" @click="doLogin">进入</button>
    <p class="err" v-if="err">{{err}}</p>
  </div>
  <div v-else class="shell">
    <aside class="rail-left">
      <h1>浮选分选</h1>
      <p class="sub">{{user.display_name}} · {{user.role}}</p>
      <button class="nav-btn" :class="{active: tab==='dash'}" @click="setTab('dash')">总览</button>
      <button class="nav-btn" :class="{active: tab==='lane'}" @click="setTab('lane')">冲坯浮选</button>
      <button class="nav-btn" :class="{active: tab==='aperture'}" @click="setTab('aperture')">检选消毒</button>
      <button class="nav-btn" :class="{active: tab==='stack'}" @click="setTab('stack')">垛位出库</button>
      <button class="nav-btn" :class="{active: tab==='book'}" @click="setTab('book')">手册空桩</button>
      <button class="nav-btn" style="margin-top:auto" @click="logout">退出</button>
    </aside>
    <main class="main-pane">
      <div v-if="tab==='dash' && dash" class="panel">
        <h2>链路总览</h2>
        <div class="stat"><span>冲坯批</span><strong>{{dash.blanks}}</strong></div>
        <div class="stat"><span>已封存</span><strong>{{dash.float_sealed}}</strong></div>
        <div class="stat"><span>正式检选</span><strong>{{dash.formal_picks}}</strong></div>
        <div class="stat"><span>在垛粒</span><strong>{{dash.grains_in_yard}}</strong></div>
        <p style="margin-top:.8rem;font-size:.88rem;line-height:1.55;color:#3d4f45">{{dash.blurb}}</p>
      </div>
      <ViewFloatLane v-if="tab==='lane'" :can-write="canWrite" />
      <ViewApertureDesk v-if="tab==='aperture'" :can-write="canWrite" />
      <ViewStackShip v-if="tab==='stack'" :can-write="canWrite" :dash="dash" />
      <ViewHandbookPanel v-if="tab==='book'" />
    </main>
  </div>
  `,
})
  .component('ViewFloatLane', ViewFloatLane)
  .component('ViewApertureDesk', ViewApertureDesk)
  .component('ViewStackShip', ViewStackShip)
  .component('ViewHandbookPanel', ViewHandbookPanel)
  .mount('#app');
"""
    (FE / "js" / "app.js").write_text(js.strip() + "\n", encoding="utf-8")


def main() -> None:
    write_index()
    write_css()
    write_api_js()
    (FE / "js" / "views" / "float_lane.js").write_text(_view_float_lane().strip() + "\n", encoding="utf-8")
    (FE / "js" / "views" / "aperture_desk.js").write_text(_view_aperture(), encoding="utf-8")
    (FE / "js" / "views" / "stack_ship.js").write_text(_view_stack().strip() + "\n", encoding="utf-8")
    (FE / "js" / "views" / "handbook_panel.js").write_text(_view_handbook().strip() + "\n", encoding="utf-8")
    write_app_js()
    print("frontend ok")


if __name__ == "__main__":
    main()