const ViewApertureDesk = {
  props: ["canWrite"],
  data() {
    return {
      picks: [],
      err: "",
      msg: "",
      pd: {
        pick_code: "",
        blank_id: null,
        target_mm: 24,
        measured_mm: 24.02,
        ovality_pct: 0.5,
      },
    };
  },
  async mounted() {
    await this.load();
  },
  methods: {
    async load() {
      try {
        const p = await CorkApi.picks();
        this.picks = p.items || [];
        this.err = "";
      } catch (e) {
        this.err = e.message;
      }
    },
    async draft() {
      if (!this.canWrite) return;
      try {
        await CorkApi.pickDraft(this.pd);
        this.msg = "检选草稿已记";
        await this.load();
      } catch (e) {
        this.err = e.message;
      }
    },
    async formal(id) {
      if (!this.canWrite) return;
      try {
        await CorkApi.pickFormal(id);
        this.msg = "已升正式检选";
        await this.load();
      } catch (e) {
        this.err = e.message;
      }
    },
  },
  template: `
  <div>
    <div class="panel">
      <h2>孔径检选</h2>
      <p style="font-size:.85rem;color:#5a6b60;margin-bottom:.6rem">未浮选封存不得升正式；光学仪空桩未接通禁止用缓存顶替。</p>
      <div class="form-row"><label>检选号</label><input v-model="pd.pick_code" :disabled="!canWrite" /></div>
      <div class="form-row"><label>冲坯 id</label><input type="number" v-model.number="pd.blank_id" :disabled="!canWrite" /></div>
      <div class="form-row"><label>目标孔径 mm</label><input type="number" step="0.01" v-model.number="pd.target_mm" :disabled="!canWrite" /></div>
      <div class="form-row"><label>实测 mm</label><input type="number" step="0.01" v-model.number="pd.measured_mm" :disabled="!canWrite" /></div>
      <div class="form-row"><label>椭圆度 %</label><input type="number" step="0.1" v-model.number="pd.ovality_pct" :disabled="!canWrite" /></div>
      <button class="btn" :disabled="!canWrite" @click="draft">记检选草稿</button>
    </div>
    <div class="panel">
      <h2>检选台账</h2>
      <table class="data">
        <thead><tr><th>单号</th><th>冲坯</th><th>模式</th><th>等级</th><th></th></tr></thead>
        <tbody>
          <tr v-for="p in picks" :key="p.id">
            <td>{{p.pick_code}}</td><td>{{p.blank_id}}</td><td>{{p.mode}}</td><td>{{p.grade}}</td>
            <td>
              <button v-if="p.mode==='草稿'" class="btn ghost" :disabled="!canWrite" @click="formal(p.id)">升正式</button>
              <span v-else class="badge">正式</span>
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
