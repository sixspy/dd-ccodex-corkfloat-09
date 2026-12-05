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
