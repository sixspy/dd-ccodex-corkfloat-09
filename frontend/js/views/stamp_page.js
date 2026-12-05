const ViewStampPage = {
  props: ["canWrite"],
  data() {
    return {
      overview: [],
      stamps: [],
      err: "",
      msg: "",
    };
  },
  async mounted() {
    await this.load();
  },
  methods: {
    async load() {
      try {
        const [o, s] = await Promise.all([CorkApi.stampsOverview(), CorkApi.stamps()]);
        this.overview = o.items || [];
        this.stamps = s.items || [];
        this.err = "";
      } catch (e) {
        this.err = e.message;
      }
    },
  },
  template: `
  <div>
    <div class="panel">
      <h2>双戳页 · 浮选戳 / 蒸煮戳</h2>
      <p style="font-size:.85rem;color:#5a6b60;margin-bottom:.6rem">
        成品库门岗只认双戳齐套。浮选戳源＝已封存浮选单；蒸煮戳源＝已结批合格消毒批。
        齐套状态实时推导，台账仅作溯源，伪造台账不作数。
      </p>
      <table class="data">
        <thead><tr><th>冲坯</th><th>批次</th><th>浮选戳</th><th>蒸煮戳</th><th>齐套</th><th>缺</th></tr></thead>
        <tbody>
          <tr v-for="b in overview" :key="b.blank_id">
            <td>{{b.blank_id}}</td>
            <td>{{b.batch_code}}</td>
            <td>{{b.float_stamped ? '✔ ' + b.float_ref : '缺'}}</td>
            <td>{{b.steam_stamped ? '✔ ' + b.steam_ref : '缺'}}</td>
            <td><span class="badge">{{b.complete ? '双戳齐' : '未齐'}}</span></td>
            <td>{{b.missing.join('、')}}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <div class="panel">
      <h2>戳台账（溯源）</h2>
      <table class="data">
        <thead><tr><th>戳号</th><th>冲坯</th><th>类型</th><th>来源</th><th>落戳时间</th></tr></thead>
        <tbody>
          <tr v-for="s in stamps" :key="s.id">
            <td>{{s.stamp_code}}</td><td>{{s.blank_id}}</td><td>{{s.stamp_type}}</td>
            <td>{{s.source_ref}}</td><td>{{s.issued_at}}</td>
          </tr>
        </tbody>
      </table>
    </div>
    <p v-if="msg" style="color:#1f6b5c">{{msg}}</p>
    <p v-if="err" class="err">{{err}}</p>
  </div>
  `,
};
