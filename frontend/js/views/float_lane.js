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
