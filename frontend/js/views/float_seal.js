const ViewFloatSeal = {
  props: ["canWrite"],
  data() {
    return {
      blanks: [],
      tanks: [],
      seals: [],
      err: "",
      msg: "",
      fl: { run_code: "", blank_id: null, tank_id: 1 },
      sd: { seal_code: "", run_id: 0, measured_rd: 230, density_grade: "中档" },
    };
  },
  async mounted() {
    await this.reload();
  },
  methods: {
    async reload() {
      try {
        const [b, t, s] = await Promise.all([
          CorkApi.blanks(),
          CorkApi.tanks(),
          CorkApi.json("/api/float/seals"),
        ]);
        this.blanks = (b.items || []).filter((x) => !x.float_sealed);
        this.tanks = t.items || [];
        this.seals = s.items || [];
        if (!this.fl.blank_id && this.blanks.length) this.fl.blank_id = this.blanks[0].id;
        if (this.tanks.length) this.fl.tank_id = this.tanks[0].id;
        this.err = "";
      } catch (e) {
        this.err = e.message;
      }
    },
    async doFloat() {
      if (!this.canWrite) return;
      try {
        const r = await CorkApi.floatRun(this.fl);
        this.sd.run_id = r.item?.id || r.id || this.sd.run_id;
        this.msg = "浮选运行已开";
        await this.reload();
      } catch (e) {
        this.err = e.message;
      }
    },
    async doSeal() {
      if (!this.canWrite) return;
      try {
        await CorkApi.sealDraft(this.sd);
        this.msg = "密度封存草稿已记";
        await this.reload();
      } catch (e) {
        this.err = e.message;
      }
    },
    async finalize(sealId) {
      if (!this.canWrite) return;
      try {
        await CorkApi.sealFinal(sealId);
        this.msg = "密度已正式封存";
        await this.reload();
      } catch (e) {
        this.err = e.message;
      }
    },
  },
  template: `
  <div>
    <div class="cols-2">
      <div class="panel">
        <h2>浮选槽</h2>
        <table class="data">
          <thead><tr><th>槽号</th><th>目标密度</th><th>状态</th></tr></thead>
          <tbody>
            <tr v-for="t in tanks" :key="t.id">
              <td>{{t.tank_code}}</td><td>{{t.target_density}}</td><td><span class="badge">{{t.status}}</span></td>
            </tr>
          </tbody>
        </table>
        <div class="form-row" style="margin-top:.8rem"><label>运行号</label><input v-model="fl.run_code" :disabled="!canWrite" /></div>
        <div class="form-row"><label>冲坯 id</label><input type="number" v-model.number="fl.blank_id" :disabled="!canWrite" /></div>
        <div class="form-row"><label>槽 id</label><input type="number" v-model.number="fl.tank_id" :disabled="!canWrite" /></div>
        <button class="btn" :disabled="!canWrite" @click="doFloat">开浮选</button>
      </div>
      <div class="panel">
        <h2>密度封存</h2>
        <p style="font-size:.85rem;color:#5a6b60;margin-bottom:.6rem">未封存密度则正式孔径检选不得升正。</p>
        <div class="form-row"><label>封存号</label><input v-model="sd.seal_code" :disabled="!canWrite" placeholder="FS-...." /></div>
        <div class="form-row"><label>运行 id</label><input type="number" v-model.number="sd.run_id" :disabled="!canWrite" /></div>
        <div class="form-row"><label>实测密度</label><input type="number" v-model.number="sd.measured_rd" :disabled="!canWrite" /></div>
        <div class="form-row"><label>密度档</label><input v-model="sd.density_grade" :disabled="!canWrite" /></div>
        <button class="btn ghost" :disabled="!canWrite" @click="doSeal">记封存草稿</button>
      </div>
    </div>
    <div class="panel">
      <h2>封存单</h2>
      <table class="data">
        <thead><tr><th>单号</th><th>密度</th><th>档</th><th>状态</th><th></th></tr></thead>
        <tbody>
          <tr v-for="s in seals" :key="s.id">
            <td>{{s.seal_code}}</td><td>{{s.measured_rd}}</td><td>{{s.density_grade}}</td>
            <td>{{s.sealed ? '已封存' : '草稿'}}</td>
            <td>
              <button v-if="!s.sealed" class="btn" :disabled="!canWrite" @click="finalize(s.id)">正式封存</button>
              <span v-else class="badge">完成</span>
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
