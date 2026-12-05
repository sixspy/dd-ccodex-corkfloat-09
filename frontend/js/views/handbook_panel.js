const ViewHandbookPanel = {
  data() {
    return {
      book: null,
      stubs: null,
      err: "",
      localTips: [
        { id: "t1", title: "冲坯", text: "林班冲坯先入台账，状态待浮选后才开槽。" },
        { id: "t2", title: "浮选封存", text: "密度须正式封存；未封存则孔径检选不得升正。" },
        { id: "t3", title: "孔径检选", text: "正式检选绑定已封存冲坯，椭圆度与孔径公差同源。" },
        { id: "t4", title: "蒸煮消毒", text: "检选合格后方可开消毒，结批后才能入垛。" },
        { id: "t5", title: "垛位出库", text: "出库扣粒须垛余充足，并回写余粒与审计。" },
        { id: "t6", title: "空桩", text: "密度计 / 孔径光学仪未接通时禁止用缓存顶替实测。" },
      ],
    };
  },
  async mounted() {
    try {
      const [h, st] = await Promise.all([CorkApi.handbook(), CorkApi.stubs()]);
      this.book = h.data || h;
      this.stubs = st;
    } catch (e) {
      this.err = e.message;
    }
  },
  template: `
  <div class="panel">
    <h2>工艺手册与空桩</h2>
    <p style="font-size:.9rem;line-height:1.5;margin-bottom:.6rem" v-if="book">
      {{ book.blurb || (book.sections && book.sections[0] && book.sections[0].body) || '' }}
    </p>
    <ul class="timeline">
      <li v-for="t in localTips" :key="t.id"><strong>{{t.title}}</strong> — {{t.text}}</li>
    </ul>
    <div v-if="stubs" style="margin-top:1rem;font-size:.85rem">
      <div class="stat"><span>密度桩</span><span>{{stubs[0].data?.hint || stubs[0].hint || '空桩'}}</span></div>
      <div class="stat"><span>光学桩</span><span>{{stubs[1].data?.hint || stubs[1].hint || '空桩'}}</span></div>
    </div>
    <p v-if="err" class="err">{{err}}</p>
  </div>
  `,
};
