const BGBridgesView = {
  props: ["refreshKey"],
  data() {
    return {
      summary: null,
      rows: [],
      scan: null,
      batches: [],
      contention: [],
      error: '',
      note: '',
      filter: '',
      intentForm: { intent_code: '', asset_symbol: 'WETH', amount_wei: '', depositor: '' },
      intentMsg: '',
      intentErr: '',
    };
  },
  computed: {
    filtered() {
      if (!this.filter) return this.rows;
      const f = this.filter.toLowerCase();
      return this.rows.filter(r => JSON.stringify(r).toLowerCase().includes(f));
    },
    closedCount() {
      return this.rows.filter(r => r.status === 'closed').length;
    },
    scanLine() {
      const s = this.scan;
      if (!s) return '';
      const closedCodes = s.closed_codes && s.closed_codes.length ? s.closed_codes.join('、') : '无';
      const writer = (this.summary && this.summary.write_path) || '甲';
      const shift = (this.summary && this.summary.shift_writer) || '（待首个拒写会话占位）';
      const key = (this.summary && this.summary.mutex_key) || '桥停意图互斥';
      return '桥态扫描 ' + s.scan_code + ' · 共 ' + s.total + ' 桥 · 停用 ' + s.closed_count
        + '（' + closedCodes + '）· 当班写口 ' + writer + ' · 互斥键 ' + key + ' · 当班写手 ' + shift;
    },
  },
  template: `
    <section class="panel bridge-panel">
      <header class="panel-head">
        <h2>跨链桥</h2>
        <p class="hint">跨链桥铸赎守卫 · 桥态与意图受理对照（甲写口：停用桥禁止新锁定意图）</p>
        <input class="filter" v-model="filter" placeholder="筛选关键字…" />
      </header>

      <details class="help-block">
        <summary>守卫台说明 · 跨链桥停用闸案</summary>
        <p>桥态为「停用（closed）」时，本页与新锁定意图页一律显示「禁止新意图 / 整笔拒写」，不将停用桥渲染成可受理。</p>
        <p>停用桥登记新锁定意图走甲写口：整笔拒写、正式意图册禁止增号，并留「桥停用批」与意图号对照；并发争用占位键为「桥停意图互斥」，败方仅记痕、不入正式册。</p>
        <ul>
          <li>桥态扫描：只核桥态与受理旗标，挂起队列单列，不并入本页高亮</li>
          <li>乙写口（挂起影子迁移）当班为空桩，不与甲混用</li>
        </ul>
      </details>

      <p v-if="error" class="err">{{ error }}</p>

      <div class="stat-grid">
        <div class="stat"><span>跨链桥</span><b>{{ rows.length }}</b></div>
        <div class="stat"><span>停用桥</span><b>{{ closedCount }}</b></div>
        <div class="stat"><span>桥停用批</span><b>{{ batches.length }}</b></div>
        <div class="stat"><span>争用痕</span><b>{{ contention.length }}</b></div>
      </div>

      <p v-if="scanLine" class="hint">{{ scanLine }}</p>

      <table class="data-table" v-if="filtered.length">
        <thead>
          <tr><th>ID</th><th>桥码</th><th>标题</th><th>桥态</th><th>意图受理</th><th>旗标</th></tr>
        </thead>
        <tbody>
          <tr v-for="r in filtered" :key="r.id">
            <td>{{ r.id }}</td>
            <td class="mono">{{ r.bridge_code }}</td>
            <td>{{ r.title }}</td>
            <td>{{ r.status }}</td>
            <td>
              <span class="badge" :class="r.accepts_new_intents ? '' : 'stub'">
                {{ r.accepts_new_intents ? '可受理新意图' : '禁止新意图 · 整笔拒写' }}
              </span>
            </td>
            <td class="mono">{{ r.intent_admission }}</td>
          </tr>
        </tbody>
      </table>
      <p v-else class="hint">暂无记录</p>

      <h3>停用桥登记锁定意图（甲写口）</h3>
      <div class="field"><label>意图号</label><input v-model="intentForm.intent_code" placeholder="INT-..." /></div>
      <div class="field"><label>资产</label><input v-model="intentForm.asset_symbol" /></div>
      <div class="field"><label>金额 wei</label><input v-model="intentForm.amount_wei" placeholder="1" /></div>
      <div class="field"><label>存款人</label><input v-model="intentForm.depositor" placeholder="0x..." /></div>
      <button class="btn" @click="submitClosedIntent">对停用桥登记</button>
      <p v-if="intentErr" class="err">{{ intentErr }}</p>
      <p v-if="intentMsg" class="msg ok">{{ intentMsg }}</p>

      <h3>桥停用批（拒写留痕 · 意图号对照）</h3>
      <table class="data-table" v-if="batches.length">
        <thead><tr><th>批号</th><th>桥码</th><th>意图号</th><th>操作人</th></tr></thead>
        <tbody>
          <tr v-for="b in batches" :key="b.id">
            <td class="mono">{{ b.batch_code }}</td>
            <td class="mono">{{ b.bridge_code }}</td>
            <td class="mono">{{ b.intent_code }}</td>
            <td>{{ b.actor }}</td>
          </tr>
        </tbody>
      </table>
      <p v-else class="hint">尚无拒写批</p>

      <h3>桥停意图互斥 · 争用痕（败方仅记痕，不入正式释册）</h3>
      <table class="data-table" v-if="contention.length">
        <thead><tr><th>痕号</th><th>动作</th><th>意图号</th><th>说明</th></tr></thead>
        <tbody>
          <tr v-for="c in contention" :key="c.id">
            <td class="mono">{{ c.trace_code }}</td>
            <td>{{ c.action }}</td>
            <td class="mono">{{ c.intent_code }}</td>
            <td class="hint">{{ c.reason }}</td>
          </tr>
        </tbody>
      </table>
      <p v-else class="hint">暂无争用痕</p>
    </section>
  `,
  async mounted() { await this.reload(); },
  watch: { refreshKey() { this.reload(); } },
  methods: {
    async reload() {
      try {
        const [rows, batches, contention] = await Promise.all([
          BridgeAPI.list_bridges(),
          BridgeAPI.list_bridge_off_batches(),
          BridgeAPI.list_bridge_off_contention(),
        ]);
        this.rows = rows;
        this.batches = batches;
        this.contention = contention;
        this.scan = await BridgeAPI.bridge_state_scan();
        this.summary = await BridgeAPI.bridge_off_summary();
        this.error = '';
      } catch (e) { this.error = e.message; }
    },
    async submitClosedIntent() {
      this.intentMsg = '';
      this.intentErr = '';
      const closed = this.rows.find(r => r.status === 'closed');
      if (!closed) { this.intentErr = '当前无停用桥可复现'; return; }
      const code = this.intentForm.intent_code;
      try {
        await BridgeAPI.create_intent({
          intent_code: code,
          bridge_id: closed.id,
          src_chain_id: 1,
          asset_symbol: this.intentForm.asset_symbol,
          amount_wei: this.intentForm.amount_wei || '1',
          depositor: this.intentForm.depositor || '0xui',
        });
        this.intentErr = '异常：停用桥意图竟被受理（红灯）';
      } catch (e) {
        this.intentErr = '拒写：' + e.message;
      }
      await this.reload();
      if (code && this.batches.some(b => b.intent_code === code)) {
        this.intentMsg = '已留桥停用批，意图号 ' + code + ' 未入正式册';
      }
    },
  },
};
