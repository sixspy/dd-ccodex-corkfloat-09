const ViewStackDesk = {
  props: ["canWrite", "dash"],
  data() {
    return {
      stacks: [],
      err: "",
      msg: "",
      sk: {
        stack_code: "",
        blank_id: null,
        steam_batch_id: null,
        bay_code: "南垛-01",
        grain_total: 1000,
      },
    };
  },
  async mounted() {
    await this.load();
  },
  methods: {
    async load() {
      try {
        const a = await CorkApi.stacks();
        this.stacks = a.items || [];
        this.err = "";
      } catch (e) {
        this.err = e.message;
      }
    },
    async place() {
      if (!this.canWrite) return;
      try {
        await CorkApi.stackPlace(this.sk);
        this.msg = "成品已入垛";
        this.sk.stack_code = "";
        await this.load();
      } catch (e) {
        this.err = e.message;
      }
    },
  },
  template: `
  <div>
    <div class="panel">
      <h2>成品垛位</h2>
      <div class="stat" v-if="dash"><span>在场粒数</span><strong>{{dash.grains_in_yard}}</strong></div>
      <p style="font-size:.85rem;color:#5a6b60;margin:.6rem 0">须绑定已结批消毒批次方可入垛。</p>
      <div class="form-row"><label>垛号</label><input v-model="sk.stack_code" :disabled="!canWrite" /></div>
      <div class="form-row"><label>冲坯 id</label><input type="number" v-model.number="sk.blank_id" :disabled="!canWrite" /></div>
      <div class="form-row"><label>消毒批 id</label><input type="number" v-model.number="sk.steam_batch_id" :disabled="!canWrite" /></div>
      <div class="form-row"><label>货位</label><input v-model="sk.bay_code" :disabled="!canWrite" /></div>
      <div class="form-row"><label>入垛粒数</label><input type="number" v-model.number="sk.grain_total" :disabled="!canWrite" /></div>
      <button class="btn" :disabled="!canWrite" @click="place">入垛</button>
    </div>
    <div class="panel">
      <h2>垛场台账</h2>
      <table class="data">
        <thead><tr><th>id</th><th>垛号</th><th>货位</th><th>余粒/总粒</th></tr></thead>
        <tbody>
          <tr v-for="s in stacks" :key="s.id">
            <td>{{s.id}}</td><td>{{s.stack_code}}</td><td>{{s.bay_code}}</td>
            <td>{{s.grain_remain}}/{{s.grain_total}}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-if="msg" style="color:#1f6b5c">{{msg}}</p>
    <p v-if="err" class="err">{{err}}</p>
  </div>
  `,
};
