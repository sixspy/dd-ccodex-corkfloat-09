const ViewShipDesk = {
  props: ["canWrite"],
  data() {
    return {
      stacks: [],
      orders: [],
      err: "",
      msg: "",
      sh: { order_code: "", stack_id: null, grains_out: 100, customer: "精品酒窖C001" },
    };
  },
  async mounted() {
    await this.load();
  },
  methods: {
    async load() {
      try {
        const [a, b] = await Promise.all([CorkApi.stacks(), CorkApi.ships()]);
        this.stacks = a.items || [];
        this.orders = b.items || [];
        if (!this.sh.stack_id && this.stacks.length) this.sh.stack_id = this.stacks[0].id;
        this.err = "";
      } catch (e) {
        this.err = e.message;
      }
    },
    async ship() {
      if (!this.canWrite) return;
      try {
        await CorkApi.ship(this.sh);
        this.msg = "已扣垛出库";
        this.sh.order_code = "";
        await this.load();
      } catch (e) {
        this.err = e.message;
      }
    },
  },
  template: `
  <div>
    <div class="panel">
      <h2>出库扣粒</h2>
      <p style="font-size:.85rem;color:#5a6b60;margin-bottom:.6rem">须合格检选 + 消毒结批 + 垛余充足；扣减后余粒即时回写。</p>
      <div class="form-row"><label>出库单号</label><input v-model="sh.order_code" :disabled="!canWrite" /></div>
      <div class="form-row"><label>垛 id</label><input type="number" v-model.number="sh.stack_id" :disabled="!canWrite" /></div>
      <div class="form-row"><label>扣减粒数</label><input type="number" v-model.number="sh.grains_out" :disabled="!canWrite" /></div>
      <div class="form-row"><label>客户</label><input v-model="sh.customer" :disabled="!canWrite" /></div>
      <button class="btn" :disabled="!canWrite" @click="ship">扣垛发运</button>
    </div>
    <div class="cols-2">
      <div class="panel">
        <h2>可发垛位</h2>
        <table class="data">
          <thead><tr><th>id</th><th>垛号</th><th>余粒</th></tr></thead>
          <tbody>
            <tr v-for="s in stacks" :key="s.id">
              <td>{{s.id}}</td><td>{{s.stack_code}}</td><td>{{s.grain_remain}}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div class="panel">
        <h2>出库单</h2>
        <table class="data">
          <thead><tr><th>单号</th><th>粒数</th><th>客户</th></tr></thead>
          <tbody>
            <tr v-for="o in orders" :key="o.id">
              <td>{{o.order_code}}</td><td>{{o.grains_out}}</td><td>{{o.customer}}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
    <p v-if="msg" style="color:#1f6b5c">{{msg}}</p>
    <p v-if="err" class="err">{{err}}</p>
  </div>
  `,
};
