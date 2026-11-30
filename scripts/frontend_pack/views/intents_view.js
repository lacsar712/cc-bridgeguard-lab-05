const BGIntentsView = {
  props: ["refreshKey"],
  data() {
    return { summary: null, rows: [], bridges: [], error: '', note: '', filter: '' };
  },
  computed: {
    filtered() {
      if (!this.filter) return this.rows;
      const f = this.filter.toLowerCase();
      return this.rows.filter(r => JSON.stringify(r).toLowerCase().includes(f));
    },
    blockedCount() {
      return this.rows.filter(r => r.intent_admission === 'blocked').length;
    },
  },
  template: `
    <section class="panel bridge-panel">
      <header class="panel-head">
        <h2>锁定意图</h2>
        <p class="hint">跨链桥铸赎守卫 · 锁定意图册（甲写口：停用桥整笔拒写，正式册禁止增号）</p>
        <input class="filter" v-model="filter" placeholder="筛选关键字…" />
      </header>

      <details class="help-block">
        <summary>守卫台说明 · 锁定意图受理</summary>
        <p>锁定意图须挂在可受理的跨链桥上；桥态为停用时，登记新意图整笔拒写，正式意图册禁止增号，并到「跨链桥」页核对桥停用批与意图号对照。</p>
        <p>停用的桥旁标为「整笔拒写」；开放桥方可登记草案意图。挂起队列（乙写口）当班为空桩，不并入本页。</p>
      </details>

      <p v-if="error" class="err">{{ error }}</p>

      <div class="stat-grid">
        <div class="stat"><span>意图总数</span><b>{{ rows.length }}</b></div>
        <div class="stat"><span>停用桥意图</span><b>{{ blockedCount }}</b></div>
        <div class="stat"><span>可受理桥</span><b>{{ bridges.filter(b => b.accepts_new_intents).length }}</b></div>
      </div>

      <table class="data-table" v-if="filtered.length">
        <thead>
          <tr><th>ID</th><th>意图号</th><th>桥</th><th>状态</th><th>受理口径</th></tr>
        </thead>
        <tbody>
          <tr v-for="r in filtered" :key="r.id">
            <td>{{ r.id }}</td>
            <td class="mono">{{ r.intent_code }}</td>
            <td>{{ r.bridge_title }}</td>
            <td>{{ r.status }}</td>
            <td>
              <span class="badge" :class="r.intent_admission === 'blocked' ? 'stub' : ''">
                {{ r.intent_admission === 'blocked' ? '停用桥 · 禁止新意图' : '可受理' }}
              </span>
            </td>
          </tr>
        </tbody>
      </table>
      <p v-else class="hint">暂无记录</p>
    </section>
  `,
  async mounted() { await this.reload(); },
  watch: { refreshKey() { this.reload(); } },
  methods: {
    async reload() {
      try {
        const [rows, bridges] = await Promise.all([
          BridgeAPI.list_intents(),
          BridgeAPI.list_bridges(),
        ]);
        this.rows = rows;
        this.bridges = bridges;
        this.error = '';
      } catch (e) { this.error = e.message; }
    },
  },
};
