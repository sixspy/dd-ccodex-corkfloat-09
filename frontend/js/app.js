const { createApp } = Vue;

createApp({
  data() {
    return {
      user: null,
      tab: "dash",
      dash: null,
      loginForm: { username: "corker", password: "float-demo" },
      err: "",
    };
  },
  computed: {
    canWrite() {
      return this.user && (this.user.role === "corker" || this.user.role === "admin");
    },
  },
  async mounted() {
    if (CorkApi.token) {
      try {
        const me = await CorkApi.json("/api/me");
        this.user = me.user;
        await this.loadDash();
      } catch (_) {
        CorkApi.setToken("");
      }
    }
  },
  methods: {
    async loadDash() {
      const d = await CorkApi.dashboard();
      this.dash = d.data || d;
    },
    async doLogin() {
      try {
        const r = await CorkApi.login(this.loginForm.username, this.loginForm.password);
        CorkApi.setToken(r.token);
        this.user = r.user;
        this.err = "";
        this.tab = "dash";
        await this.loadDash();
      } catch (e) {
        this.err = e.message;
      }
    },
    logout() {
      CorkApi.setToken("");
      this.user = null;
      this.dash = null;
    },
    async setTab(t) {
      this.tab = t;
      if (t === "dash") {
        try {
          await this.loadDash();
        } catch (_) {}
      }
    },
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
      <button class="nav-btn" :class="{active: tab==='stamp'}" @click="setTab('stamp')">双戳页</button>
      <button class="nav-btn" :class="{active: tab==='finish'}" @click="setTab('finish')">成品入库</button>
      <button class="nav-btn" :class="{active: tab==='blank'}" @click="setTab('blank')">冲坯登记</button>
      <button class="nav-btn" :class="{active: tab==='float'}" @click="setTab('float')">浮选封存</button>
      <button class="nav-btn" :class="{active: tab==='aperture'}" @click="setTab('aperture')">孔径检选</button>
      <button class="nav-btn" :class="{active: tab==='steam'}" @click="setTab('steam')">蒸煮消毒</button>
      <button class="nav-btn" :class="{active: tab==='stack'}" @click="setTab('stack')">成品垛位</button>
      <button class="nav-btn" :class="{active: tab==='ship'}" @click="setTab('ship')">出库扣粒</button>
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
        <p style="margin-top:.5rem;font-size:.85rem;color:#5a6b60">主链：冲坯 → 浮选封存 → 孔径检选 → 蒸煮消毒 → 成品垛位 → 出库扣粒</p>
      </div>
      <ViewStampPage v-if="tab==='stamp'" :can-write="canWrite" />
      <ViewFinishInPage v-if="tab==='finish'" :can-write="canWrite" />
      <ViewBlankDesk v-if="tab==='blank'" :can-write="canWrite" />
      <ViewFloatSeal v-if="tab==='float'" :can-write="canWrite" />
      <ViewApertureDesk v-if="tab==='aperture'" :can-write="canWrite" />
      <ViewSteamDesk v-if="tab==='steam'" :can-write="canWrite" />
      <ViewStackDesk v-if="tab==='stack'" :can-write="canWrite" :dash="dash" />
      <ViewShipDesk v-if="tab==='ship'" :can-write="canWrite" />
      <ViewHandbookPanel v-if="tab==='book'" />
    </main>
  </div>
  `,
})
  .component("ViewStampPage", ViewStampPage)
  .component("ViewFinishInPage", ViewFinishInPage)
  .component("ViewBlankDesk", ViewBlankDesk)
  .component("ViewFloatSeal", ViewFloatSeal)
  .component("ViewApertureDesk", ViewApertureDesk)
  .component("ViewSteamDesk", ViewSteamDesk)
  .component("ViewStackDesk", ViewStackDesk)
  .component("ViewShipDesk", ViewShipDesk)
  .component("ViewHandbookPanel", ViewHandbookPanel)
  .mount("#app");
