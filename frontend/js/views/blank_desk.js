const ViewBlankDesk = {
  props: ["canWrite"],
  data() {
    return {
      blanks: [],
      err: "",
      msg: "",
      reg: { batch_code: "", forest_lot: "", grain_count: 1200, nominal_mm: 24, note: "" },
    };
  },
  async mounted() {
    await this.reload();
  },
  methods: {
    async reload() {
      try {
        const b = await CorkApi.blanks();
        this.blanks = b.items || [];
        this.err = "";
      } catch (e) {
        this.err = e.message;
      }
    },
    async doRegister() {
      if (!this.canWrite) return;
      try {
        await CorkApi.registerBlank(this.reg);
        this.msg = "冲坯批次已登记";
        this.reg.batch_code = "";
        await this.reload();
      } catch (e) {
        this.err = e.message;
      }
    },
    async markReady(id) {
      if (!this.canWrite) return;
      try {
        await CorkApi.readyBlank(id);
        this.msg = "已标为待浮选";
        await this.reload();
      } catch (e) {
        this.err = e.message;
      }
    },
  },
  template: `
  <div>
    <div class="panel">
      <h2>冲坯登记</h2>
      <p style="font-size:.88rem;color:#5a6b60;margin-bottom:.6rem">林班冲坯入台账后，方可进入浮选槽。</p>
      <div class="form-row"><label>批次号</label><input v-model="reg.batch_code" :disabled="!canWrite" placeholder="BLK-...." /></div>
      <div class="form-row"><label>林班</label><input v-model="reg.forest_lot" :disabled="!canWrite" /></div>
      <div class="form-row"><label>粒数</label><input type="number" v-model.number="reg.grain_count" :disabled="!canWrite" /></div>
      <div class="form-row"><label>标称孔径 mm</label><input type="number" step="0.1" v-model.number="reg.nominal_mm" :disabled="!canWrite" /></div>
      <div class="form-row"><label>备注</label><input v-model="reg.note" :disabled="!canWrite" /></div>
      <button class="btn" :disabled="!canWrite" @click="doRegister">登记冲坯</button>
    </div>
    <div class="panel">
      <h2>冲坯台账</h2>
      <table class="data">
        <thead><tr><th>id</th><th>批次</th><th>林班</th><th>粒数</th><th>封存</th><th>状态</th><th></th></tr></thead>
        <tbody>
          <tr v-for="b in blanks" :key="b.id">
            <td>{{b.id}}</td><td>{{b.batch_code}}</td><td>{{b.forest_lot}}</td><td>{{b.grain_count}}</td>
            <td>{{b.float_sealed ? '是' : '否'}}</td><td><span class="badge">{{b.status}}</span></td>
            <td>
              <button v-if="canWrite && b.status==='登记'" class="btn ghost" @click="markReady(b.id)">待浮选</button>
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
