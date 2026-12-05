const ViewSteamDesk = {
  props: ["canWrite"],
  data() {
    return {
      steam: [],
      err: "",
      msg: "",
      st: { batch_code: "", blank_id: null, pick_id: null, minutes: 45, temp_c: 102 },
    };
  },
  async mounted() {
    await this.load();
  },
  methods: {
    async load() {
      try {
        const st = await CorkApi.json("/api/steam/batches");
        this.steam = st.items || [];
        this.err = "";
      } catch (e) {
        this.err = e.message;
      }
    },
    async openSteam() {
      if (!this.canWrite) return;
      try {
        await CorkApi.steamOpen(this.st);
        this.msg = "蒸煮消毒已开";
        await this.load();
      } catch (e) {
        this.err = e.message;
      }
    },
    async closeSteam(id) {
      if (!this.canWrite) return;
      try {
        await CorkApi.steamClose(id);
        this.msg = "消毒已结批";
        await this.load();
      } catch (e) {
        this.err = e.message;
      }
    },
  },
  template: `
  <div>
    <div class="panel">
      <h2>蒸煮消毒</h2>
      <p style="font-size:.85rem;color:#5a6b60;margin-bottom:.6rem">正式检选通过后开消毒；结批后方可入垛出库。</p>
      <div class="form-row"><label>批次号</label><input v-model="st.batch_code" :disabled="!canWrite" /></div>
      <div class="form-row"><label>冲坯 id</label><input type="number" v-model.number="st.blank_id" :disabled="!canWrite" /></div>
      <div class="form-row"><label>检选 id</label><input type="number" v-model.number="st.pick_id" :disabled="!canWrite" /></div>
      <div class="form-row"><label>时长分钟</label><input type="number" v-model.number="st.minutes" :disabled="!canWrite" /></div>
      <div class="form-row"><label>槽温 ℃</label><input type="number" v-model.number="st.temp_c" :disabled="!canWrite" /></div>
      <button class="btn" :disabled="!canWrite" @click="openSteam">开消毒</button>
    </div>
    <div class="panel">
      <h2>消毒批次</h2>
      <table class="data">
        <thead><tr><th>批次</th><th>分钟</th><th>温度</th><th>结批</th><th></th></tr></thead>
        <tbody>
          <tr v-for="s in steam" :key="s.id">
            <td>{{s.batch_code}}</td><td>{{s.minutes}}</td><td>{{s.temp_c}}</td>
            <td>{{s.closed ? '是' : '否'}}</td>
            <td>
              <button v-if="!s.closed" class="btn ghost" :disabled="!canWrite" @click="closeSteam(s.id)">结批</button>
              <span v-else class="badge">已结</span>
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
