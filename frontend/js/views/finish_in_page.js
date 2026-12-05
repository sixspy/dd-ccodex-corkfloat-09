const ViewFinishInPage = {
  props: ["canWrite"],
  data() {
    return {
      requests: [],
      blanks: [],
      err: "",
      msg: "",
      flt: { blank_id: null, steam_batch_id: null },
      form: {
        stack_code: "",
        blank_id: null,
        steam_batch_id: null,
        bay_code: "南垛-01",
        grain_total: 500,
      },
    };
  },
  async mounted() {
    await this.load();
  },
  methods: {
    async load() {
      try {
        const [q, b] = await Promise.all([CorkApi.finishRequests(), CorkApi.blanks()]);
        this.requests = q.items || [];
        this.blanks = b.items || [];
        this.err = "";
      } catch (e) {
        this.err = e.message;
      }
    },
    async checkState() {
      if (!this.flt.blank_id) return;
      try {
        const r = await CorkApi.finishState(this.flt.blank_id, this.flt.steam_batch_id || undefined);
        this.msg = r.data.complete
          ? "双戳齐套，可入成品"
          : "未齐套：缺 " + r.data.missing.join("、");
        this.err = "";
      } catch (e) {
        this.err = e.message;
      }
    },
    async direct() {
      if (!this.canWrite) return;
      try {
        await CorkApi.finishDirect(this.form);
        this.msg = "双戳齐套，已入成品库";
        await this.load();
      } catch (e) {
        this.err = e.message;
      }
    },
    async requestEntry() {
      if (!this.canWrite) return;
      try {
        const r = await CorkApi.finishRequest(this.form);
        this.msg = r.item.missing ? "已进待双戳匣（缺 " + r.item.missing + "）" : "已进待双戳匣";
        await this.load();
      } catch (e) {
        this.err = e.message;
      }
    },
    async publish(id) {
      if (!this.canWrite) return;
      try {
        await CorkApi.finishPublish(id);
        this.msg = "双戳齐套，匣已转正式在库";
        await this.load();
      } catch (e) {
        this.err = e.message;
      }
    },
    async reject(id) {
      if (!this.canWrite) return;
      try {
        await CorkApi.finishReject(id, "缺戳驳回");
        this.msg = "已驳回";
        await this.load();
      } catch (e) {
        this.err = e.message;
      }
    },
  },
  template: `
  <div>
    <div class="panel">
      <h2>成品入库页 · 双戳齐套才放行</h2>
      <p style="font-size:.85rem;color:#5a6b60;margin-bottom:.6rem">
        甲：双戳齐套校验与入成品登记同事务，缺任一戳登记失败。
        乙：申请进待双戳匣，齐套前在库栏不生效，齐套后原子入库。禁止单戳入正式成品。
      </p>
      <div class="stat"><span>待双戳匣</span><strong>{{requests.filter(r => r.status==='待双戳').length}}</strong></div>
    </div>
    <div class="cols-2">
      <div class="panel">
        <h2>齐套预检</h2>
        <div class="form-row"><label>冲坯 id</label><input type="number" v-model.number="flt.blank_id" /></div>
        <div class="form-row"><label>消毒批 id（可选）</label><input type="number" v-model.number="flt.steam_batch_id" /></div>
        <button class="btn ghost" @click="checkState">查双戳状态</button>
      </div>
      <div class="panel">
        <h2>入成品</h2>
        <div class="form-row"><label>垛号</label><input v-model="form.stack_code" :disabled="!canWrite" /></div>
        <div class="form-row"><label>冲坯 id</label><input type="number" v-model.number="form.blank_id" :disabled="!canWrite" /></div>
        <div class="form-row"><label>消毒批 id</label><input type="number" v-model.number="form.steam_batch_id" :disabled="!canWrite" /></div>
        <div class="form-row"><label>货位</label><input v-model="form.bay_code" :disabled="!canWrite" /></div>
        <div class="form-row"><label>入垛粒数</label><input type="number" v-model.number="form.grain_total" :disabled="!canWrite" /></div>
        <button class="btn" :disabled="!canWrite" @click="direct">甲·直接入成品</button>
        <button class="btn ghost" :disabled="!canWrite" style="margin-left:.5rem" @click="requestEntry">乙·申请进待双戳匣</button>
      </div>
    </div>
    <div class="panel">
      <h2>待双戳匣</h2>
      <table class="data">
        <thead><tr><th>id</th><th>垛号</th><th>冲坯</th><th>消毒批</th><th>状态</th><th>当前缺</th><th></th></tr></thead>
        <tbody>
          <tr v-for="q in requests" :key="q.id">
            <td>{{q.id}}</td><td>{{q.stack_code}}</td><td>{{q.blank_id}}</td><td>{{q.steam_batch_id}}</td>
            <td><span class="badge">{{q.status}}</span></td>
            <td>{{(q.missing_now||[]).join('、')}}</td>
            <td>
              <button v-if="q.status==='待双戳' && q.complete" class="btn" :disabled="!canWrite" @click="publish(q.id)">齐套入库</button>
              <button v-if="q.status==='待双戳'" class="btn ghost" :disabled="!canWrite" @click="reject(q.id)">驳回</button>
              <span v-if="q.status==='已入库'" class="badge">已入正式库</span>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-if="msg" style="color:#1f6b5c">{{msg}}</p>
    <p v-if="err" class="err">{{err}}</p>
  </div>
  `,
};
