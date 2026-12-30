/* 万智牌上传清单 — frontend logic (vanilla JS, no build step) */
(() => {
  'use strict';

  // ───────────────────────────── constants ─────────────────────────────

  const FILTERS = ['all', 'done', 'pending', 'todo', 'partial'];
  const FILTER_INDEX = { all: 0, done: 1, pending: 2, todo: 3, partial: 4 };
  // "digital" is a pseudo-type for sets without physical cards (Arena / MTGO only).
  const EXCLUDABLE_TYPES = ['token', 'memorabilia', 'alchemy', 'digital'];
  const THEME_KEY = 'mtgcheck.theme';
  const EXPANDED_KEY = 'mtgcheck.expandedAll';

  const TYPE_LABELS = {
    expansion: '扩展系列',
    core: '核心系列',
    masters: '大师系列',
    draft_innovation: '轮抽创新',
    commander: '指挥官',
    eternal: '永恒系列',
    masterpiece: '珍宝系列',
    promo: '纪念牌',
    box: '礼盒套装',
    starter: '入门系列',
    alchemy: '炼金系列',
    funny: '趣味系列',
    minigame: '小游戏',
    memorabilia: '插画牌',
    token: '衍生物',
    duel_deck: '对决套牌',
    from_the_vault: '秘库系列',
    planechase: '时空竞逐',
    archenemy: '魔王系列',
    premium_deck: '高级套牌',
    spellbook: '法术书',
    treasure_chest: '宝藏礼盒',
    vanguard: '先锋系列',
    arsenal: '军械库',
    digital: '纯数字系列',
  };

  const TYPE_ORDER = {
    expansion: 5, core: 6, masters: 7, draft_innovation: 8,
    commander: 9, eternal: 10, masterpiece: 12, promo: 14,
    box: 16, starter: 16, alchemy: 18, funny: 22,
    minigame: 24, memorabilia: 28, token: 40,
  };

  const ICON_ART = {
    search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="6.5"/><path d="M16 16l4.2 4.2"/><path d="M8.3 11h5.4"/></svg>',
    cloud: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M7.2 18.2h9.6a4 4 0 0 0 .7-7.94A5.6 5.6 0 0 0 6.7 9.1a4.6 4.6 0 0 0 .5 9.1Z"/><path d="M9.4 13.2 11.2 15l3.5-3.7"/></svg>',
    check: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.3"/><path d="M8.3 12.3 10.9 14.9 15.9 9.4"/></svg>',
    layers: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3.6 3.8 8l8.2 4.4L20.2 8 12 3.6Z"/><path d="M3.8 12.2 12 16.6l8.2-4.4"/><path d="M3.8 16.2 12 20.6l8.2-4.4"/></svg>',
    inbox: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4.2 13.5 6.3 5.8a1.8 1.8 0 0 1 1.7-1.3h8a1.8 1.8 0 0 1 1.7 1.3l2.1 7.7v4a1.8 1.8 0 0 1-1.8 1.8h-12a1.8 1.8 0 0 1-1.8-1.8v-4Z"/><path d="M4.2 13.5h4.6l1.1 2h4.2l1.1-2h4.6"/></svg>',
    pending: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.3"/><path d="M12 7.4V12l3.2 2"/><path d="M12 2.6v1.6M21.4 12h-1.6M12 21.4v-1.6M2.6 12h1.6" opacity=".45"/></svg>',
    toastInfo: '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M12 11v5"/><circle cx="12" cy="7.8" r="0.7" fill="currentColor"/></svg>',
    toastCheck: '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8.5"/><path d="M8.2 12.3 10.8 14.9 15.8 9.4"/></svg>',
    toastWarn: '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 8.2v5"/><circle cx="12" cy="16.5" r="0.7" fill="currentColor"/><path d="M10.3 3.8 2.6 17.2a2 2 0 0 0 1.7 3h15.4a2 2 0 0 0 1.7-3L13.7 3.8a2 2 0 0 0-3.4 0Z"/></svg>',
    toastError: '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="8.5"/><path d="M9 9l6 6M15 9l-6 6"/></svg>',
  };

  // ───────────────────────────── DOM refs ─────────────────────────────

  const $ = (id) => document.getElementById(id);
  const el = {
    app: $('app'),
    titlebar: $('titlebar'),
    btnSync: $('btn-sync'),
    btnPin: $('btn-pin'),
    btnMin: $('btn-min'),
    btnClose: $('btn-close'),
    statDone: $('stat-done'),
    statTotal: $('stat-total'),
    statPct: $('stat-pct'),
    progress: $('progress'),
    progressFill: $('progress-fill'),
    statUnitsDone: $('stat-units-done'),
    statUnitsPartial: $('stat-units-partial'),
    statUnitsPending: $('stat-units-pending'),
    statUnitsTodo: $('stat-units-todo'),
    statUnitsTotal: $('stat-units-total'),
    tabs: $('tabs'),
    tabCountDone: $('tab-count-done'),
    tabCountPending: $('tab-count-pending'),
    tabCountTodo: $('tab-count-todo'),
    tabCountPartial: $('tab-count-partial'),
    searchWrap: $('search-wrap'),
    search: $('search'),
    searchClear: $('search-clear'),
    searchKbd: $('search-kbd'),
    listSummary: $('list-summary'),
    btnTypes: $('btn-types'),
    typeBadge: $('type-badge'),
    typePopover: $('type-popover'),
    typesReset: $('types-reset'),
    btnExpand: $('btn-expand'),
    btnExpandLabel: $('btn-expand-label'),
    listWrap: $('list-wrap'),
    list: $('list'),
    empty: $('empty'),
    emptyArt: $('empty-art'),
    emptyTitle: $('empty-title'),
    emptyDesc: $('empty-desc'),
    emptyBtn: $('empty-btn'),
    syncStatus: $('sync-status'),
    statusDot: $('status-dot'),
    syncText: $('sync-text'),
    btnTheme: $('btn-theme'),
    iconSun: $('icon-sun'),
    iconMoon: $('icon-moon'),
    btnMenu: $('btn-menu'),
    menu: $('menu'),
    menuClear: $('menu-clear'),
    menuVersion: $('menu-version'),
    toasts: $('toasts'),
    modalBackdrop: $('modal-backdrop'),
    modalDesc: $('modal-desc'),
    modalCancel: $('modal-cancel'),
    modalOk: $('modal-ok'),
  };

  // ───────────────────────────── state ─────────────────────────────

  const emptySets = () => ({ all: new Set(), done: new Set(), pending: new Set(), todo: new Set(), partial: new Set() });

  const state = {
    api: null,
    version: '1.2.0',
    sets: [],
    byCode: new Map(),
    nodes: new Map(),
    roots: [],
    checks: {},
    pending: {},
    excludedTypes: new Set(),
    activeLeafSet: new Set(),
    typeCounts: { token: 0, memorabilia: 0, alchemy: 0, digital: 0 },
    filter: 'all',
    query: '',
    expanded: emptySets(),
    collapsed: emptySets(),
    theme: 'dark',
    pinned: true,
    syncing: false,
    sync: {
      updated_at: null,
      origin: 'bundled',
      sources_status: {},
      last_error: null,
      last_attempt_at: null,
      icon_version: 1,
    },
    bootstrapped: false,
    saveSeq: 0,
    savePromise: null,
    saveErrorShown: false,
    lastSuccessAt: 0,
    lastAttemptAt: 0,
    autoSyncBound: false,
  };

  // ───────────────────────────── small helpers ─────────────────────────────

  function esc(value) {
    return String(value == null ? '' : value).replace(/[&<>"']/g, (c) => (
      { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]
    ));
  }

  function fmtInt(n) {
    return Number(n || 0).toLocaleString('zh-CN');
  }

  function typeLabel(type) {
    return TYPE_LABELS[type] || type || '其他';
  }

  function typeRank(set) {
    const r = TYPE_ORDER[set.set_type];
    return r == null ? 30 : r;
  }

  function pad2(n) {
    return String(n).padStart(2, '0');
  }

  function parseDate(iso) {
    if (!iso) return null;
    const d = new Date(iso);
    return Number.isNaN(d.getTime()) ? null : d;
  }

  function formatShortTime(iso) {
    const d = parseDate(iso);
    if (!d) return '';
    const now = new Date();
    const hm = `${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
    if (d.getFullYear() === now.getFullYear() && d.getMonth() === now.getMonth() && d.getDate() === now.getDate()) {
      return hm;
    }
    if (d.getFullYear() === now.getFullYear()) {
      return `${pad2(d.getMonth() + 1)}-${pad2(d.getDate())} ${hm}`;
    }
    return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
  }

  function formatFullTime(iso) {
    const d = parseDate(iso);
    if (!d) return '未知';
    return `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())} ${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
  }

  function markState(code) {
    if (state.checks[code]) return 'done';
    if (state.pending[code]) return 'pending';
    return 'todo';
  }

  function activeTotals() {
    let done = 0, pending = 0;
    for (const code of state.activeLeafSet) {
      if (state.checks[code]) done += 1;
      else if (state.pending[code]) pending += 1;
    }
    const total = state.activeLeafSet.size;
    return {
      done,
      pending,
      todo: Math.max(0, total - done - pending),
      total,
      hidden: Math.max(0, state.sets.length - total),
    };
  }

  // ───────────────────────────── tree & stats ─────────────────────────────

  function ingestSets(sets) {
    if (!Array.isArray(sets) || !sets.length) return false;
    const clean = [];
    for (const s of sets) {
      if (!s || typeof s.code !== 'string' || !s.code) continue;
      if (typeof s.name !== 'string' || typeof s.released_at !== 'string') continue;
      if (!/^\d{4}-\d{2}-\d{2}/.test(s.released_at)) continue;
      clean.push(Object.assign({}, s, { code: s.code.toLowerCase(), name_zh: s.name_zh || '' }));
    }
    if (!clean.length) return false;

    state.sets = clean;
    state.byCode = new Map(clean.map((s) => [s.code, s]));
    state.nodes = new Map();
    for (const s of clean) {
      state.nodes.set(s.code, {
        code: s.code, set: s, parent: null, children: [],
        activeChildren: [], activeLeaves: [], ownActive: true,
      });
    }

    state.roots = [];
    for (const node of state.nodes.values()) {
      const parent = node.set.parent ? state.nodes.get(String(node.set.parent).toLowerCase()) : null;
      if (parent && parent !== node) {
        node.parent = parent;
        parent.children.push(node);
      } else {
        state.roots.push(node);
      }
    }

    // Safety net: detach any node stuck in a cycle so everything stays reachable.
    const visited = new Set();
    const visit = (n) => {
      if (visited.has(n.code)) return;
      visited.add(n.code);
      for (const c of n.children) visit(c);
    };
    state.roots.forEach(visit);
    if (visited.size < state.nodes.size) {
      for (const n of state.nodes.values()) {
        if (!visited.has(n.code)) {
          if (n.parent) {
            const idx = n.parent.children.indexOf(n);
            if (idx >= 0) n.parent.children.splice(idx, 1);
            n.parent = null;
          }
          state.roots.push(n);
          visit(n);
        }
      }
    }

    const childCmp = (a, b) => (
      typeRank(a.set) - typeRank(b.set)
      || a.set.released_at.localeCompare(b.set.released_at)
      || a.code.localeCompare(b.code)
    );
    for (const n of state.nodes.values()) n.children.sort(childCmp);

    state.roots.sort((a, b) => (
      b.set.released_at.localeCompare(a.set.released_at) || a.code.localeCompare(b.code)
    ));
    rebuildActiveTree();
    return true;
  }

  // Recompute which sets are visible/active under the current type exclusions.
  // Hidden types keep their marks, but never count toward stats, roll-ups or filters.
  function rebuildActiveTree() {
    const excluded = state.excludedTypes;
    const activeCodes = new Set();

    const hideDigital = excluded.has('digital');
    const calc = (n) => {
      const ownActive = !excluded.has(n.set.set_type) && !(hideDigital && n.set.digital);
      const activeChildren = [];
      for (const c of n.children) {
        calc(c);
        if (c.activeLeaves.length) activeChildren.push(c);
      }
      n.ownActive = ownActive;
      n.activeChildren = activeChildren;
      const leaves = [];
      if (ownActive) leaves.push(n.code);
      for (const c of activeChildren) {
        for (const code of c.activeLeaves) leaves.push(code);
      }
      n.activeLeaves = leaves;
      for (const code of leaves) activeCodes.add(code);
    };
    for (const r of state.roots) calc(r);
    state.activeLeafSet = activeCodes;

    const counts = { token: 0, memorabilia: 0, alchemy: 0, digital: 0 };
    for (const s of state.sets) {
      if (s.set_type === 'token') counts.token += 1;
      else if (s.set_type === 'memorabilia') counts.memorabilia += 1;
      else if (s.set_type === 'alchemy') counts.alchemy += 1;
      if (s.digital) counts.digital += 1;
    }
    state.typeCounts = counts;

    for (const mode of FILTERS) {
      for (const bucket of [state.expanded[mode], state.collapsed[mode]]) {
        for (const code of Array.from(bucket)) {
          const n = state.nodes.get(code);
          if (!n || !n.activeChildren.length) bucket.delete(code);
        }
      }
    }
  }

  function statsFromLeaves(codes) {
    const total = codes.length;
    if (!total) return { done: 0, pending: 0, todo: 0, total: 0, state: 'todo' };
    let done = 0, pending = 0;
    for (const code of codes) {
      if (state.checks[code]) done += 1;
      else if (state.pending[code]) pending += 1;
    }
    const todo = Math.max(0, total - done - pending);
    const st = done === total ? 'done' : done > 0 ? 'partial' : pending > 0 ? 'pending' : 'todo';
    return { done, pending, todo, total, state: st };
  }

  function nodeStats(node) {
    return statsFromLeaves(node.activeLeaves || []);
  }

  function rootStatsTotals() {
    let done = 0, partial = 0, pending = 0, todo = 0, total = 0;
    for (const r of state.roots) {
      if (!r.activeLeaves.length) continue;
      total += 1;
      const st = nodeStats(r).state;
      if (st === 'done') done += 1;
      else if (st === 'partial') partial += 1;
      else if (st === 'pending') pending += 1;
      else todo += 1;
    }
    return { done, partial, pending, todo, total };
  }

  function yearStatsMap() {
    const map = new Map();
    for (const root of state.roots) {
      if (!root.activeLeaves.length) continue;
      const year = root.set.released_at.slice(0, 4);
      let entry = map.get(year);
      if (!entry) {
        entry = { done: 0, total: 0 };
        map.set(year, entry);
      }
      entry.total += root.activeLeaves.length;
      for (const code of root.activeLeaves) {
        if (state.checks[code]) entry.done += 1;
      }
    }
    return map;
  }

  // ───────────────────────────── plan (filter + search) ─────────────────────────────

  function buildMatcher(tokens) {
    const cache = new Map();
    return (code) => {
      if (cache.has(code)) return cache.get(code);
      const s = state.byCode.get(code);
      let ok = false;
      if (s && state.activeLeafSet.has(code)) {
        const hay = `${s.code} ${s.name} ${s.name_zh || ''} ${typeLabel(s.set_type)}`.toLowerCase();
        ok = tokens.every((t) => hay.includes(t));
      }
      cache.set(code, ok);
      return ok;
    };
  }

  function computePlan() {
    const filter = state.filter;
    const tokens = state.query.trim().toLowerCase().split(/\s+/).filter(Boolean);
    const searching = tokens.length > 0;
    const matches = buildMatcher(tokens);

    function planNode(node, inheritedShowAll, isRoot) {
      if (!node.activeLeaves.length) return null;
      const isGroup = node.activeChildren.length > 0;

      if (filter === 'partial' && isRoot) {
        if (!isGroup) return null;
        if (nodeStats(node).state !== 'partial') return null;
      }

      const selfActive = state.activeLeafSet.has(node.code);
      const selfMatch = searching ? matches(node.code) : false;
      const forceShowAll = inheritedShowAll || (searching && selfMatch);

      if (!isGroup) {
        const st = markState(node.code);
        if (filter === 'done' && st !== 'done') return null;
        if (filter === 'pending' && st !== 'pending') return null;
        if (filter === 'todo' && st !== 'todo') return null;
        if (searching && !forceShowAll && !selfMatch) return null;
        return { node, selfVisible: true, children: [] };
      }

      let selfVisible = false;
      if (selfActive) {
        const st = markState(node.code);
        if (filter === 'done') selfVisible = st === 'done';
        else if (filter === 'pending') selfVisible = st === 'pending';
        else if (filter === 'todo') selfVisible = st === 'todo';
        else selfVisible = true;
        if (searching && !forceShowAll && !selfMatch) selfVisible = false;
      }

      const children = [];
      for (const child of node.activeChildren) {
        const cp = planNode(child, forceShowAll, false);
        if (cp) children.push(cp);
      }
      if (!selfVisible && !children.length) return null;
      return { node, selfVisible, children };
    }

    const roots = [];
    for (const root of state.roots) {
      if (!root.activeLeaves.length) continue;
      const p = planNode(root, false, true);
      if (p) roots.push(p);
    }
    return { roots, searching, tokens, filter };
  }

  function countPlanLeaves(planNode) {
    if (!planNode.node.activeChildren.length) return 1;
    let n = planNode.selfVisible ? 1 : 0;
    for (const c of planNode.children) n += countPlanLeaves(c);
    return n;
  }

  function collectGroupCodes(planRoots) {
    const codes = [];
    const walk = (p) => {
      if (p.node.activeChildren.length) {
        codes.push(p.node.code);
        for (const c of p.children) walk(c);
      }
    };
    planRoots.forEach(walk);
    return codes;
  }

  // ───────────────────────────── expansion ─────────────────────────────

  function isAutoExpand() {
    return state.query.trim().length > 0 || state.filter === 'partial' || state.filter === 'pending';
  }

  function isNodeExpanded(code) {
    const mode = state.filter;
    if (isAutoExpand()) return !state.collapsed[mode].has(code);
    return state.expanded[mode].has(code);
  }

  function toggleExpand(code) {
    const mode = state.filter;
    if (isAutoExpand()) {
      const bucket = state.collapsed[mode];
      if (bucket.has(code)) bucket.delete(code);
      else bucket.add(code);
    } else {
      const bucket = state.expanded[mode];
      if (bucket.has(code)) bucket.delete(code);
      else bucket.add(code);
      if (mode === 'all') persistExpandedPref();
    }
  }

  function loadExpandedPref() {
    try {
      const raw = JSON.parse(localStorage.getItem(EXPANDED_KEY) || '[]');
      if (Array.isArray(raw)) {
        for (const code of raw) {
          if (typeof code === 'string' && state.nodes.has(code)) state.expanded.all.add(code);
        }
      }
    } catch (e) { /* ignore */ }
  }

  function persistExpandedPref() {
    try {
      localStorage.setItem(EXPANDED_KEY, JSON.stringify(Array.from(state.expanded.all)));
    } catch (e) { /* ignore */ }
  }

  // ───────────────────────────── rendering: summary / tabs / toolbar ─────────────────────────────

  function renderSummary() {
    const totals = activeTotals();
    const total = totals.total;
    const done = totals.done;
    const pct = total ? (done / total) * 100 : 0;
    const u = rootStatsTotals();

    el.statDone.textContent = fmtInt(done);
    el.statTotal.textContent = fmtInt(total);
    let pctText;
    if (pct <= 0) pctText = '0%';
    else if (pct >= 100) pctText = '100%';
    else pctText = `${pct.toFixed(1).replace(/\.0$/, '')}%`;
    el.statPct.textContent = pctText;
    el.progressFill.style.width = `${Math.max(0, Math.min(100, pct))}%`;
    el.progress.classList.toggle('is-zero', done === 0);
    el.progress.setAttribute('aria-valuenow', String(Math.round(pct)));

    el.statUnitsDone.textContent = fmtInt(u.done);
    el.statUnitsPartial.textContent = fmtInt(u.partial);
    el.statUnitsPending.textContent = fmtInt(u.pending);
    el.statUnitsTodo.textContent = fmtInt(u.todo);
    el.statUnitsTotal.textContent = fmtInt(u.total);

    // Keep tab badges compact (no thousands separator) so five tabs fit the panel.
    el.tabCountDone.textContent = String(done);
    el.tabCountPending.textContent = String(totals.pending);
    el.tabCountTodo.textContent = String(totals.todo);
    el.tabCountPartial.textContent = String(u.partial);
    el.menuClear.disabled = done === 0 && totals.pending === 0;
  }

  function updateToolbar(plan) {
    const totals = activeTotals();
    const total = totals.total;
    const matched = plan.roots.reduce((sum, p) => sum + countPlanLeaves(p), 0);
    if (state.filter === 'all' && !plan.searching) {
      el.listSummary.textContent = totals.hidden > 0
        ? `按发售年份排列 · ${fmtInt(total)} 个系列（已隐藏 ${fmtInt(totals.hidden)}）`
        : `按发售年份排列 · 共 ${fmtInt(total)} 个系列`;
    } else {
      el.listSummary.textContent = `匹配 ${fmtInt(matched)} / ${fmtInt(total)} 个系列`;
    }

    const groups = collectGroupCodes(plan.roots);
    if (!groups.length) {
      el.btnExpand.hidden = true;
      return;
    }
    el.btnExpand.hidden = false;
    const allExpanded = groups.every((code) => isNodeExpanded(code));
    el.btnExpandLabel.textContent = allExpanded ? '全部收起' : '全部展开';
    el.btnExpand.classList.toggle('is-collapse', allExpanded);
    el.btnExpand.title = allExpanded ? '收起当前列表中所有系列组' : '展开当前列表中所有系列组';
  }

  // ───────────────────────────── rendering: rows ─────────────────────────────

  function checkboxHtml(kind, st, stats) {
    let cls = '';
    let icon = '<path d="M2.7 7.3 5.6 10.2 11.3 3.9"/>';
    let title;
    let aria = st === 'done' ? 'true' : 'false';
    if (kind === 'group') {
      if (st === 'done') {
        cls = 'checked';
        title = `取消全部标记（已上传 ${stats.done}/${stats.total}）`;
      } else if (st === 'partial') {
        cls = 'partial';
        icon = '<path d="M3.4 7h7.2"/>';
        aria = 'mixed';
        title = `全部标记为已上传（已上传 ${stats.done}/${stats.total}）`;
      } else if (st === 'pending') {
        cls = 'pending';
        icon = '<path d="M3.4 7h7.2"/>';
        title = `全部标记为已上传（待上传 ${stats.pending}/${stats.total}）`;
      } else {
        title = `全部标记为已上传（共 ${stats.total} 个）`;
      }
    } else if (st === 'done') {
      cls = 'checked';
      title = '取消已上传';
    } else if (st === 'pending') {
      cls = 'pending-mark';
      title = '标记为已上传';
    } else {
      title = '标记为已上传';
    }
    return `<button type="button" class="check ${cls}" data-act="check" role="checkbox" aria-checked="${aria}" aria-label="${esc(title)}" title="${esc(title)}">`
      + `<svg viewBox="0 0 14 14" fill="none" stroke="currentColor" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round">${icon}</svg>`
      + '</button>';
  }

  function pillHtml(stats) {
    const st = stats.state;
    if (st === 'pending') {
      return `<span class="pill pending" title="待上传 ${stats.pending} / ${stats.total} 个成员"><span class="pill-dot"></span>待 ${stats.pending}/${stats.total}</span>`;
    }
    const extra = stats.pending > 0 ? ` · 待上传 ${stats.pending}` : '';
    return `<span class="pill ${st}" title="已上传 ${stats.done} / ${stats.total} 个成员${extra}"><span class="pill-dot"></span>${stats.done}/${stats.total}</span>`;
  }

  function leafSideHtml(code, st) {
    const isPending = st === 'pending';
    let title;
    if (isPending) title = '取消待上传标记';
    else if (st === 'done') title = '改为待上传（已做好上架表）';
    else title = '标记为待上传（已做好上架表）';
    const pill = isPending
      ? '<button type="button" class="pill pending pill-btn" data-act="pending" title="取消待上传标记" aria-label="取消待上传标记"><span class="pill-dot"></span>待上传</button>'
      : '';
    return `<div class="row-side">${pill}`
      + `<button type="button" class="clock-btn${isPending ? ' active' : ''}" data-act="pending" aria-pressed="${isPending}" title="${title}" aria-label="${title}">`
      + '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="8"/><path d="M12 7.6V12l3 1.8"/></svg>'
      + '</button></div>';
  }

  function iconUrl(code) {
    const v = state.sync && state.sync.icon_version ? state.sync.icon_version : 1;
    return `/icons/set_${encodeURIComponent(code)}.svg?v=${encodeURIComponent(v)}`;
  }

  function crossYearTag(s, depth, rootYear) {
    if (depth <= 0 || !rootYear) return '';
    if (s.released_at.slice(0, 4) === rootYear) return '';
    return `<span class="meta-dot">·</span><span class="type cross-year" title="发售日期 ${esc(s.released_at)}">${esc(s.released_at)}</span>`;
  }

  function rowTypeText(node) {
    return node.activeChildren.length > 0 && !node.ownActive ? '分组' : typeLabel(node.set.set_type);
  }

  function renderGroupRow(node, stats, expanded, depth, rootYear) {
    const s = node.set;
    const code = node.code;
    const missingZh = !s.name_zh;
    const zh = missingZh ? s.name : s.name_zh;
    const en = missingZh ? '暂无简中译名' : s.name;
    const st = stats.state;
    return `<div class="row group${expanded ? ' expanded' : ''}" data-code="${esc(code)}" data-kind="group" data-state="${st}" style="--icon:url('${iconUrl(code)}')">`
      + `<button type="button" class="chev" data-act="toggle" aria-label="${expanded ? '收起子系列' : '展开子系列'}" aria-expanded="${expanded}">`
      + '<svg viewBox="0 0 12 12" width="11" height="11" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M4.2 2.4 7.8 6l-3.6 3.6"/></svg>'
      + '</button>'
      + checkboxHtml('group', st, stats)
      + '<span class="set-icon" aria-hidden="true"></span>'
      + '<div class="main">'
      + `<div class="line1"><span class="zh${missingZh ? ' missing' : ''}" title="${esc(zh)}">${esc(zh)}</span><span class="code">${esc(code.toUpperCase())}</span></div>`
      + `<div class="line2"><span class="en" title="${esc(s.name)}">${esc(en)}</span><span class="meta-dot">·</span><span class="type">${esc(rowTypeText(node))}</span>${crossYearTag(s, depth, rootYear)}</div>`
      + '</div>'
      + pillHtml(stats)
      + '</div>';
  }

  function renderLeafRow(node, isSelf, depth, rootYear) {
    const s = node.set;
    const code = node.code;
    const st = markState(code);
    const missingZh = !s.name_zh;
    const zh = missingZh ? s.name : s.name_zh;
    const en = missingZh ? '暂无简中译名' : s.name;
    return `<div class="row leaf${isSelf ? ' is-self' : ''}" data-code="${esc(code)}" data-kind="leaf" data-state="${st}" style="--icon:url('${iconUrl(code)}')">`
      + '<span class="chev-spacer" aria-hidden="true"></span>'
      + checkboxHtml('leaf', st)
      + '<span class="set-icon" aria-hidden="true"></span>'
      + '<div class="main">'
      + `<div class="line1"><span class="zh${missingZh ? ' missing' : ''}" title="${esc(zh)}">${esc(zh)}</span><span class="code">${esc(code.toUpperCase())}</span>${isSelf ? '<span class="self-tag">本体</span>' : ''}</div>`
      + `<div class="line2"><span class="en" title="${esc(s.name)}">${esc(en)}</span><span class="meta-dot">·</span><span class="type">${esc(typeLabel(s.set_type))}</span>${crossYearTag(s, depth, rootYear)}</div>`
      + '</div>'
      + leafSideHtml(code, st)
      + '</div>';
  }

  function unitClassForState(st) {
    if (st === 'done') return 'unit is-done';
    if (st === 'partial') return 'unit is-partial';
    if (st === 'pending') return 'unit is-pending';
    return 'unit';
  }

  function renderPlanNode(planNode, depth, rootYear) {
    const node = planNode.node;
    const isGroup = node.activeChildren.length > 0;

    if (!isGroup) {
      const row = renderLeafRow(node, false, depth, rootYear);
      if (depth === 0) {
        return `<div class="${unitClassForState(markState(node.code))}" data-unit="${esc(node.code)}">${row}</div>`;
      }
      return row;
    }

    const stats = nodeStats(node);
    const expanded = isNodeExpanded(node.code);
    let childrenHtml = '';
    if (expanded) {
      const parts = [];
      if (planNode.selfVisible) parts.push(renderLeafRow(node, true, depth + 1, rootYear));
      for (const cp of planNode.children) parts.push(renderPlanNode(cp, depth + 1, rootYear));
      childrenHtml = `<div class="children">${parts.join('')}</div>`;
    }
    const row = renderGroupRow(node, stats, expanded, depth, rootYear);
    if (depth === 0) {
      return `<div class="${unitClassForState(stats.state)}" data-unit="${esc(node.code)}">${row}${childrenHtml}</div>`;
    }
    return `<div class="subnode" data-unit="${esc(node.code)}">${row}${childrenHtml}</div>`;
  }

  function computeEmptyState(plan) {
    const q = state.query.trim();
    if (plan.searching) {
      const shown = q.length > 16 ? `${q.slice(0, 16)}…` : q;
      return {
        art: 'search',
        title: '没有找到匹配的系列',
        desc: `没有符合“${shown}”的系列。试试更短的关键词，或切换上方的筛选条件。`,
        btn: '清除搜索',
        action: 'clear-search',
      };
    }
    if (state.filter === 'done') {
      return {
        art: 'cloud',
        title: '还没有已上传的系列',
        desc: '上传完成后，在清单里勾选对应系列，它们就会出现在这里。',
        btn: '查看全部系列',
        action: 'filter-all',
      };
    }
    if (state.filter === 'pending') {
      return {
        art: 'pending',
        title: '没有待上传的系列',
        desc: '做好上架表后，点击系列行右侧的时钟图标标记为「待上传」，它们会集中出现在这里。',
        btn: '查看全部系列',
        action: 'filter-all',
      };
    }
    if (state.filter === 'todo') {
      const totals = activeTotals();
      if (totals.total > 0 && totals.todo === 0) {
        return {
          art: 'check',
          title: totals.pending > 0 ? '没有未开始的系列' : '全部系列都已上传',
          desc: totals.pending > 0
            ? '当前范围内的每个系列都已上传，或已标记为待上传。'
            : '当前清单中的每一个系列都已勾选完成，干得漂亮。',
          btn: totals.pending > 0 ? '查看待上传' : '查看已上传',
          action: totals.pending > 0 ? 'filter-pending' : 'filter-done',
        };
      }
      return {
        art: 'check',
        title: '没有未开始的系列',
        desc: '当前范围内的每个系列都已上传，或已标记为待上传。',
        btn: '查看全部系列',
        action: 'filter-all',
      };
    }
    if (state.filter === 'partial') {
      return {
        art: 'layers',
        title: '没有进行中的系列',
        desc: '当一个系列组只勾选了部分子系列时，它会以黄色标记出现在这里。',
        btn: '查看全部系列',
        action: 'filter-all',
      };
    }
    return {
      art: 'inbox',
      title: '清单还是空的',
      desc: '暂时没有可显示的系列，点击右上角的同步按钮试试。',
      btn: '',
      action: '',
    };
  }

  function showEmpty(info) {
    el.emptyArt.innerHTML = ICON_ART[info.art] || ICON_ART.inbox;
    el.emptyTitle.textContent = info.title;
    el.emptyDesc.textContent = info.desc;
    if (info.btn) {
      el.emptyBtn.hidden = false;
      el.emptyBtn.textContent = info.btn;
      el.emptyBtn.dataset.action = info.action;
    } else {
      el.emptyBtn.hidden = true;
      el.emptyBtn.dataset.action = '';
    }
    el.empty.hidden = false;
  }

  function yearHeadHtml(year, ys) {
    return `<div class="year-head" data-year="${esc(year)}">`
      + `<span class="year-num">${esc(year)}</span>`
      + '<span class="year-line"></span>'
      + `<span class="year-count${ys.done > 0 ? ' has-done' : ''}${ys.total && ys.done === ys.total ? ' is-done' : ''}"><b>${ys.done}</b> / ${ys.total}</span>`
      + '</div>';
  }

  function renderList(plan) {
    if (!plan.roots.length) {
      el.list.innerHTML = '';
      showEmpty(computeEmptyState(plan));
      return;
    }
    el.empty.hidden = true;

    const yStats = yearStatsMap();
    const html = [];
    let currentYear = null;
    let bucket = [];

    const flush = () => {
      if (currentYear === null) return;
      const ys = yStats.get(currentYear) || { done: 0, total: 0 };
      html.push(yearHeadHtml(currentYear, ys));
      html.push(bucket.join(''));
    };

    for (const p of plan.roots) {
      const year = p.node.set.released_at.slice(0, 4);
      if (year !== currentYear) {
        flush();
        currentYear = year;
        bucket = [];
      }
      bucket.push(renderPlanNode(p, 0, year));
    }
    flush();

    el.list.innerHTML = html.join('');
  }

  function render(opts = {}) {
    if (!state.bootstrapped) return;
    const plan = computePlan();
    renderSummary();
    updateToolbar(plan);
    if (opts.resetScroll) el.listWrap.scrollTop = 0;
    const keep = el.listWrap.scrollTop;
    renderList(plan);
    if (!opts.resetScroll) el.listWrap.scrollTop = keep;
  }

  // ───────────────────────────── toasts ─────────────────────────────

  function showToast(message, type = 'info', ms = 2600) {
    while (el.toasts.children.length >= 3) el.toasts.firstElementChild.remove();
    const icons = { success: ICON_ART.toastCheck, error: ICON_ART.toastError, warn: ICON_ART.toastWarn, info: ICON_ART.toastInfo };
    const node = document.createElement('div');
    node.className = `toast ${type}`;
    node.innerHTML = `${icons[type] || icons.info}<span>${esc(message)}</span>`;
    el.toasts.appendChild(node);
    requestAnimationFrame(() => node.classList.add('show'));
    window.setTimeout(() => {
      node.classList.remove('show');
      window.setTimeout(() => node.remove(), 280);
    }, ms);
  }

  // ───────────────────────────── persistence ─────────────────────────────

  function showSaveError() {
    if (state.saveErrorShown) return;
    state.saveErrorShown = true;
    showToast('勾选已更新，但写入进度文件失败，请检查磁盘权限', 'error', 3600);
  }

  function persistChecks() {
    if (!state.api) return Promise.resolve();
    const seq = ++state.saveSeq;
    const checksSnap = Object.assign({}, state.checks);
    const pendingSnap = Object.assign({}, state.pending);
    state.savePromise = Promise.resolve(state.api.save_checks(checksSnap, pendingSnap, seq))
      .then((res) => {
        if (!res || !res.ok) {
          showSaveError();
        } else {
          state.saveErrorShown = false;
        }
        return res;
      })
      .catch(() => {
        showSaveError();
      });
    return state.savePromise;
  }

  async function flushSaves() {
    try {
      if (state.savePromise) await state.savePromise;
    } catch (e) { /* ignore */ }
  }

  // ───────────────────────────── check mutations ─────────────────────────────

  function topUnitOfRow(row) {
    const parent = row.parentElement;
    return parent && parent.classList.contains('unit') ? parent : null;
  }

  function updateGroupRowDom(row, node) {
    const st = nodeStats(node);
    row.dataset.state = st.state;
    const check = row.querySelector('[data-act="check"]');
    if (check) check.outerHTML = checkboxHtml('group', st.state, st);
    const pill = row.querySelector('.pill');
    if (pill) pill.outerHTML = pillHtml(st);
    const unit = topUnitOfRow(row);
    if (unit) {
      unit.classList.toggle('is-done', st.state === 'done');
      unit.classList.toggle('is-partial', st.state === 'partial');
      unit.classList.toggle('is-pending', st.state === 'pending');
    }
  }

  function updateLeafRowDom(row, code) {
    const st = markState(code);
    row.dataset.state = st;
    const check = row.querySelector('[data-act="check"]');
    if (check) check.outerHTML = checkboxHtml('leaf', st);
    const side = row.querySelector('.row-side');
    if (side) side.outerHTML = leafSideHtml(code, st);
    const unit = topUnitOfRow(row);
    if (unit) {
      unit.classList.toggle('is-done', st === 'done');
      unit.classList.toggle('is-partial', false);
      unit.classList.toggle('is-pending', st === 'pending');
    }
  }

  function refreshYearHeader(year) {
    const head = el.list.querySelector(`.year-head[data-year="${year}"]`);
    if (!head) return;
    let done = 0, total = 0;
    for (const root of state.roots) {
      if (root.set.released_at.slice(0, 4) !== year) continue;
      total += root.activeLeaves.length;
      for (const code of root.activeLeaves) {
        if (state.checks[code]) done += 1;
      }
    }
    head.outerHTML = yearHeadHtml(year, { done, total });
  }

  // Fast in-place update for the common "全部" view: no rows appear/disappear
  // when a check changes, so we only touch the affected rows, pills and headers.
  function patchAfterCheckChange(changedCodes) {
    const dirty = new Set();
    const years = new Set();
    for (const code of changedCodes) {
      let cur = state.nodes.get(code);
      while (cur) {
        dirty.add(cur.code);
        if (!cur.parent) years.add(cur.set.released_at.slice(0, 4));
        cur = cur.parent;
      }
    }
    for (const code of dirty) {
      const node = state.nodes.get(code);
      if (!node) continue;
      el.list.querySelectorAll(`.row[data-code="${code}"]`).forEach((row) => {
        if (row.dataset.kind === 'group') updateGroupRowDom(row, node);
        else updateLeafRowDom(row, code);
      });
    }
    years.forEach(refreshYearHeader);
    updateToolbar(computePlan());
    renderSummary();
  }

  function afterCheckChange(changedCodes) {
    persistChecks();
    if (state.filter === 'all') patchAfterCheckChange(changedCodes);
    else render();
  }

  function toggleLeaf(code) {
    if (state.checks[code]) {
      delete state.checks[code];
    } else {
      state.checks[code] = new Date().toISOString();
      delete state.pending[code];
    }
    afterCheckChange([code]);
  }

  function togglePendingLeaf(code) {
    if (state.pending[code]) {
      delete state.pending[code];
    } else {
      state.pending[code] = new Date().toISOString();
      delete state.checks[code];
    }
    afterCheckChange([code]);
  }

  function toggleGroup(node) {
    const stats = nodeStats(node);
    const target = stats.state !== 'done';
    const stamp = new Date().toISOString();
    for (const code of node.activeLeaves) {
      if (target) {
        if (!state.checks[code]) state.checks[code] = stamp;
        delete state.pending[code];
      } else {
        delete state.checks[code];
        delete state.pending[code];
      }
    }
    afterCheckChange(node.activeLeaves);
  }

  function clearAllChecks() {
    state.checks = {};
    state.pending = {};
    render();
    persistChecks();
  }

  // ───────────────────────────── type exclusions ─────────────────────────────

  function updateTypeUI() {
    const active = EXCLUDABLE_TYPES.filter((t) => state.excludedTypes.has(t));
    const n = active.length;
    el.btnTypes.classList.toggle('active', n > 0);
    el.typeBadge.hidden = n === 0;
    el.typeBadge.textContent = String(n);
    el.typesReset.hidden = n === 0;
    el.btnTypes.title = n
      ? `已隐藏：${active.map((t) => typeLabel(t)).join('、')}（点击调整）`
      : '隐藏衍生物、插画牌、炼金系列或纯数字系列';
    for (const t of EXCLUDABLE_TYPES) {
      const countEl = el.typePopover.querySelector(`#type-count-${t}`);
      if (countEl) countEl.textContent = fmtInt(state.typeCounts[t] || 0);
      const opt = el.typePopover.querySelector(`.type-opt[data-type="${t}"]`);
      if (opt) opt.setAttribute('aria-checked', String(state.excludedTypes.has(t)));
    }
  }

  function applyExclusions() {
    rebuildActiveTree();
    updateTypeUI();
    if (state.api) {
      const active = EXCLUDABLE_TYPES.filter((t) => state.excludedTypes.has(t));
      Promise.resolve(state.api.set_excluded_types(active)).catch(() => {});
    }
    render({ resetScroll: true });
  }

  function toggleExcludedType(type) {
    if (!EXCLUDABLE_TYPES.includes(type)) return;
    if (state.excludedTypes.has(type)) state.excludedTypes.delete(type);
    else state.excludedTypes.add(type);
    applyExclusions();
  }

  function openTypePopover() {
    closeMenu();
    el.typePopover.hidden = false;
    el.btnTypes.setAttribute('aria-expanded', 'true');
  }

  function closeTypePopover() {
    el.typePopover.hidden = true;
    el.btnTypes.setAttribute('aria-expanded', 'false');
  }

  // ───────────────────────────── sync status & network ─────────────────────────────

  function sourceStatusText(v) {
    if (!v) return '未知';
    if (v === 'ok') return '正常';
    if (v === 'bundled') return '随程序附带';
    return `异常（${String(v).replace(/^error:\s*/, '')}）`;
  }

  function updateSyncUI() {
    const syncing = state.syncing;
    const sync = state.sync || {};
    el.btnSync.classList.toggle('syncing', syncing);
    el.btnSync.disabled = syncing;

    el.syncStatus.classList.remove('ok', 'syncing', 'warn', 'error');
    let cls = 'ok';
    let text = '';
    let tip = '';

    if (syncing) {
      cls = 'syncing';
      text = '正在同步…';
      tip = '正在从 Scryfall 与大学院废墟获取最新系列数据';
    } else if (sync.last_error) {
      cls = 'warn';
      text = sync.updated_at ? '离线 · 使用本地数据' : '离线';
      tip = `上次同步失败：${sync.last_error}`;
      if (sync.updated_at) tip += `\n当前数据更新于 ${formatFullTime(sync.updated_at)}`;
      tip += '\n点击重试同步';
    } else if (sync.origin === 'bundled') {
      cls = 'ok';
      const t = formatShortTime(sync.updated_at);
      text = t ? `本地清单 · ${t}` : '本地清单';
      tip = '当前使用随程序附带的清单';
      if (sync.updated_at) tip += `（生成于 ${formatFullTime(sync.updated_at)}）`;
    } else {
      cls = 'ok';
      const t = formatShortTime(sync.updated_at);
      text = t ? `已同步 · ${t}` : '已同步';
      tip = `数据更新于 ${formatFullTime(sync.updated_at)}\n`
        + `Scryfall：${sourceStatusText((sync.sources_status || {}).scryfall)}\n`
        + `大学院废墟：${sourceStatusText((sync.sources_status || {}).mtgch)}\n`
        + '每 10 分钟自动同步，点击可立即同步';
    }
    el.syncStatus.classList.add(cls);
    el.syncText.textContent = text;
    el.syncStatus.title = tip;
  }

  function bumpSyncIcon() {
    el.btnSync.classList.remove('bump');
    void el.btnSync.offsetWidth;
    el.btnSync.classList.add('bump');
  }

  async function refresh(opts = {}) {
    const manual = !!opts.manual;
    if (!state.api || state.syncing) return;
    state.syncing = true;
    state.lastAttemptAt = Date.now();
    updateSyncUI();

    let res = null;
    try {
      res = await state.api.sync();
    } catch (err) {
      res = { ok: false, error: '同步服务异常' };
    }
    state.syncing = false;

    if (res && res.ok) {
      const applied = ingestSets(res.sets);
      if (!applied) {
        const msg = '数据源返回了异常内容';
        state.sync = Object.assign({}, state.sync, { last_error: msg });
        updateSyncUI();
        if (manual) showToast(`同步失败：${msg}`, 'error', 3200);
        return;
      }
      state.lastSuccessAt = Date.now();
      state.sync = Object.assign({}, state.sync, res.sync || {}, { last_error: null });
      const added = Array.isArray(res.added) ? res.added.length : 0;

      if (res.partial) {
        const bad = Object.entries(res.sources || {})
          .filter(([, v]) => v !== 'ok')
          .map(([k]) => (k === 'scryfall' ? 'Scryfall' : '大学院废墟'));
        if (manual) showToast(`已更新，但${bad.join('、') || '部分数据源'}暂时无法访问`, 'warn', 3200);
      } else if (added > 0) {
        showToast(`发现 ${added} 个新系列，已加入清单`, 'success', 3200);
        bumpSyncIcon();
      } else if (manual) {
        const t = activeTotals();
        showToast(t.hidden > 0
          ? `已是最新 · 显示 ${fmtInt(t.total)} 个系列（已隐藏 ${fmtInt(t.hidden)}）`
          : `已是最新 · 共 ${fmtInt(t.total)} 个系列`, 'success');
        bumpSyncIcon();
      }
      render();
    } else {
      const errMsg = (res && res.error) || '请检查网络连接';
      state.sync = Object.assign({}, state.sync, (res && res.sync) || {}, { last_error: errMsg });
      updateSyncUI();
      if (manual) showToast(`同步失败：${errMsg}`, 'error', 3200);
      return;
    }
    updateSyncUI();
  }

  function bindAutoSync() {
    if (state.autoSyncBound) return;
    state.autoSyncBound = true;
    window.setInterval(() => {
      if (!state.syncing && document.visibilityState === 'visible') refresh();
    }, 10 * 60 * 1000);
    window.addEventListener('focus', () => {
      if (!state.bootstrapped || state.syncing) return;
      const last = Math.max(state.lastSuccessAt, state.lastAttemptAt);
      if (Date.now() - last > 5 * 60 * 1000) refresh();
    });
  }

  // ───────────────────────────── theme / pin / menu / modal ─────────────────────────────

  function applyTheme(theme) {
    state.theme = theme === 'light' ? 'light' : 'dark';
    document.documentElement.dataset.theme = state.theme;
    const dark = state.theme === 'dark';
    el.iconSun.toggleAttribute('hidden', !dark);
    el.iconMoon.toggleAttribute('hidden', dark);
    const title = dark ? '切换为浅色主题' : '切换为深色主题';
    el.btnTheme.title = title;
    el.btnTheme.setAttribute('aria-label', title);
  }

  function toggleTheme() {
    const next = state.theme === 'dark' ? 'light' : 'dark';
    applyTheme(next);
    try { localStorage.setItem(THEME_KEY, next); } catch (e) { /* ignore */ }
    if (state.api) {
      Promise.resolve(state.api.set_theme(next)).catch(() => {});
    }
  }

  function updatePinUI() {
    el.btnPin.classList.toggle('active', !!state.pinned);
    el.btnPin.setAttribute('aria-pressed', String(!!state.pinned));
    el.btnPin.title = state.pinned ? '已置顶 · 点击取消' : '置顶窗口';
    el.btnPin.setAttribute('aria-label', el.btnPin.title);
  }

  function openMenu() {
    closeTypePopover();
    el.menu.hidden = false;
    el.btnMenu.setAttribute('aria-expanded', 'true');
  }

  function closeMenu() {
    el.menu.hidden = true;
    el.btnMenu.setAttribute('aria-expanded', 'false');
  }

  function openClearModal() {
    const totals = activeTotals();
    const n = totals.done + totals.pending;
    if (n === 0) return;
    el.modalDesc.innerHTML = `共 <b>${fmtInt(n)}</b> 个系列的进度标记将被清除（已上传 ${fmtInt(totals.done)} · 待上传 ${fmtInt(totals.pending)}），此操作无法撤销。`;
    el.modalBackdrop.hidden = false;
    el.modalCancel.focus();
  }

  function closeClearModal() {
    el.modalBackdrop.hidden = true;
  }

  async function handleMenu(action) {
    closeMenu();
    if (!state.api) return;
    if (action === 'data-dir') {
      const ok = await Promise.resolve(state.api.open_data_dir()).catch(() => false);
      if (!ok) showToast('无法打开数据目录', 'error');
    } else if (action === 'open-mtgch') {
      state.api.open_external('https://mtgch.com/sets').catch(() => {});
    } else if (action === 'open-scryfall') {
      state.api.open_external('https://scryfall.com/sets').catch(() => {});
    } else if (action === 'clear') {
      openClearModal();
    }
  }

  function setFilter(filter) {
    if (!FILTERS.includes(filter) || state.filter === filter) return;
    state.filter = filter;
    el.tabs.style.setProperty('--tab-index', String(FILTER_INDEX[filter]));
    el.tabs.querySelectorAll('.tab').forEach((btn) => {
      const on = btn.dataset.filter === filter;
      btn.classList.toggle('active', on);
      btn.setAttribute('aria-selected', String(on));
    });
    render({ resetScroll: true });
  }

  function updateSearchUI() {
    const has = el.search.value.length > 0;
    el.searchWrap.classList.toggle('has-text', has);
    el.searchClear.hidden = !has;
  }

  function clearSearch() {
    el.search.value = '';
    state.query = '';
    updateSearchUI();
    render({ resetScroll: true });
  }

  // ───────────────────────────── event wiring ─────────────────────────────

  function wireEvents() {
    // Title bar drag
    el.titlebar.addEventListener('mousedown', (e) => {
      if (e.button !== 0) return;
      if (e.target.closest('button, input, .title-actions')) return;
      if (state.api) Promise.resolve(state.api.drag_window()).catch(() => {});
    });

    // Window controls
    el.btnSync.addEventListener('click', () => refresh({ manual: true }));
    el.btnPin.addEventListener('click', async () => {
      const next = !state.pinned;
      state.pinned = next;
      updatePinUI();
      if (!state.api) return;
      try {
        const applied = await state.api.set_pinned(next);
        state.pinned = !!applied;
      } catch (err) {
        state.pinned = !next;
      }
      updatePinUI();
    });
    el.btnMin.addEventListener('click', () => {
      if (state.api) Promise.resolve(state.api.hide_to_tray()).catch(() => {});
    });
    el.btnClose.addEventListener('click', async () => {
      await flushSaves();
      if (state.api) Promise.resolve(state.api.close_app()).catch(() => {});
    });

    // Tabs
    el.tabs.addEventListener('click', (e) => {
      const btn = e.target.closest('.tab');
      if (btn) setFilter(btn.dataset.filter);
    });

    // Search
    el.search.addEventListener('input', () => {
      state.query = el.search.value;
      updateSearchUI();
      render({ resetScroll: true });
    });
    el.searchClear.addEventListener('click', () => {
      clearSearch();
      el.search.focus();
    });

    // Toolbar expand / collapse
    el.btnExpand.addEventListener('click', () => {
      const plan = computePlan();
      const groups = collectGroupCodes(plan.roots);
      if (!groups.length) return;
      const allExpanded = groups.every((code) => isNodeExpanded(code));
      const auto = isAutoExpand();
      const mode = state.filter;
      for (const code of groups) {
        if (auto) {
          if (allExpanded) state.collapsed[mode].add(code);
          else state.collapsed[mode].delete(code);
        } else {
          if (allExpanded) state.expanded[mode].delete(code);
          else state.expanded[mode].add(code);
        }
      }
      if (!auto && mode === 'all') persistExpandedPref();
      render();
    });

    // List interactions
    el.list.addEventListener('click', (e) => {
      const row = e.target.closest('.row');
      if (!row) return;
      const code = row.dataset.code;
      const node = state.nodes.get(code);
      if (!node) return;
      const isGroupRow = row.dataset.kind === 'group';
      const checkBtn = e.target.closest('[data-act="check"]');
      const toggleBtn = e.target.closest('[data-act="toggle"]');
      const pendingBtn = e.target.closest('[data-act="pending"]');
      if (checkBtn) {
        e.stopPropagation();
        if (isGroupRow) toggleGroup(node);
        else toggleLeaf(code);
        return;
      }
      if (pendingBtn) {
        e.stopPropagation();
        if (!isGroupRow) togglePendingLeaf(code);
        return;
      }
      if (toggleBtn) {
        e.stopPropagation();
        if (isGroupRow) {
          toggleExpand(code);
          render();
        }
        return;
      }
      if (isGroupRow) {
        toggleExpand(code);
        render();
      } else {
        toggleLeaf(code);
      }
    });

    // Empty state button
    el.emptyBtn.addEventListener('click', () => {
      const action = el.emptyBtn.dataset.action;
      if (action === 'clear-search') {
        clearSearch();
        el.search.focus();
      } else if (action === 'filter-all') {
        setFilter('all');
      } else if (action === 'filter-done') {
        setFilter('done');
      } else if (action === 'filter-pending') {
        setFilter('pending');
      }
    });

    // Type exclusion popover
    el.btnTypes.addEventListener('click', (e) => {
      e.stopPropagation();
      if (el.typePopover.hidden) openTypePopover(); else closeTypePopover();
    });
    el.typePopover.addEventListener('click', (e) => {
      if (e.target.closest('#types-reset')) {
        if (state.excludedTypes.size) {
          state.excludedTypes.clear();
          applyExclusions();
        }
        return;
      }
      const opt = e.target.closest('.type-opt');
      if (opt) toggleExcludedType(opt.dataset.type);
    });
    document.addEventListener('click', (e) => {
      if (el.typePopover.hidden) return;
      if (el.typePopover.contains(e.target) || el.btnTypes.contains(e.target)) return;
      closeTypePopover();
    });

    // Footer
    el.syncStatus.addEventListener('click', () => refresh({ manual: true }));
    el.btnTheme.addEventListener('click', toggleTheme);
    el.btnMenu.addEventListener('click', (e) => {
      e.stopPropagation();
      if (el.menu.hidden) openMenu(); else closeMenu();
    });
    document.addEventListener('click', (e) => {
      if (el.menu.hidden) return;
      if (el.menu.contains(e.target) || el.btnMenu.contains(e.target)) return;
      closeMenu();
    });
    el.menu.addEventListener('click', (e) => {
      const item = e.target.closest('[data-menu]');
      if (item && !item.disabled) handleMenu(item.dataset.menu);
    });

    // Modal
    el.modalCancel.addEventListener('click', closeClearModal);
    el.modalBackdrop.addEventListener('click', (e) => {
      if (e.target === el.modalBackdrop) closeClearModal();
    });
    el.modalOk.addEventListener('click', () => {
      closeClearModal();
      clearAllChecks();
      showToast('已清空所有进度标记', 'success');
    });

    // Keyboard shortcuts
    document.addEventListener('keydown', (e) => {
      if (!el.modalBackdrop.hidden) {
        if (e.key === 'Escape') {
          closeClearModal();
          e.preventDefault();
        } else if (e.key === 'Enter') {
          e.preventDefault();
          el.modalOk.click();
        }
        return;
      }
      if (e.key === 'Escape') {
        if (!el.modalBackdrop.hidden) {
          closeClearModal();
          e.preventDefault();
          return;
        }
        if (!el.menu.hidden) {
          closeMenu();
          e.preventDefault();
          return;
        }
        if (!el.typePopover.hidden) {
          closeTypePopover();
          e.preventDefault();
          return;
        }
        if (document.activeElement === el.search) {
          if (el.search.value) clearSearch(); else el.search.blur();
        }
        return;
      }
      const typing = e.target && (e.target.tagName === 'INPUT' || e.target.tagName === 'TEXTAREA' || e.target.isContentEditable);
      if ((e.key === '/' && !typing && !e.ctrlKey && !e.altKey && !e.metaKey) || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'f')) {
        e.preventDefault();
        if (!el.modalBackdrop.hidden) closeClearModal();
        closeTypePopover();
        el.search.focus();
        el.search.select();
      }
    });

    // Keep pin state in sync when toggled from the tray menu
    window.__onPinned = (value) => {
      state.pinned = !!value;
      updatePinUI();
    };
  }

  // ───────────────────────────── boot ─────────────────────────────

  function normalizeChecks(raw) {
    const out = {};
    if (!raw || typeof raw !== 'object') return out;
    const stamp = new Date().toISOString();
    for (const [key, value] of Object.entries(raw)) {
      const code = String(key).toLowerCase();
      if (typeof value === 'string' && value) out[code] = value;
      else if (value === true) out[code] = stamp;
    }
    return out;
  }

  function showBootError(message) {
    el.list.innerHTML = '';
    el.listSummary.textContent = '无法载入';
    showEmpty({
      art: 'inbox',
      title: '无法载入清单',
      desc: message,
      btn: '',
      action: '',
    });
  }

  let bootStarted = false;

  function reportClientError(message) {
    try {
      if (window.pywebview && window.pywebview.api && window.pywebview.api.log_client) {
        Promise.resolve(window.pywebview.api.log_client(String(message), 'error')).catch(() => {});
      }
    } catch (e) { /* ignore */ }
  }

  window.addEventListener('error', (e) => {
    reportClientError(`${e.message || 'script error'} @ ${e.filename || '?'}:${e.lineno || 0}:${e.colno || 0}`);
  });
  window.addEventListener('unhandledrejection', (e) => {
    const reason = e.reason && (e.reason.stack || e.reason.message) ? (e.reason.stack || e.reason.message) : e.reason;
    reportClientError(`unhandled rejection: ${reason}`);
  });

  async function boot() {
    if (bootStarted) return;
    bootStarted = true;
    if (!window.pywebview || !window.pywebview.api) {
      showBootError('请通过桌面应用启动本清单。');
      return;
    }
    state.api = window.pywebview.api;
    wireEvents();

    try {
      const data = await state.api.bootstrap();
      if (!data || !data.ok) throw new Error('bootstrap failed');

      state.version = data.version || '1.2.0';
      state.checks = normalizeChecks(data.checks);
      state.pending = normalizeChecks(data.pending);
      for (const code of Object.keys(state.pending)) {
        if (state.checks[code]) delete state.pending[code];
      }
      const settings = data.settings || {};
      state.pinned = settings.pinned !== false;
      state.excludedTypes = new Set(
        Array.isArray(settings.excluded_types)
          ? settings.excluded_types.filter((t) => EXCLUDABLE_TYPES.includes(t))
          : []
      );
      state.sync = Object.assign({}, state.sync, data.sync || {});

      let storedTheme = null;
      try { storedTheme = localStorage.getItem(THEME_KEY); } catch (e) { /* ignore */ }
      applyTheme(storedTheme || settings.theme || 'dark');

      ingestSets(data.sets || []);
      loadExpandedPref();
      state.bootstrapped = true;
      el.menuVersion.textContent = `v${state.version}`;
      updatePinUI();
      updateSyncUI();
      updateTypeUI();
      updateSearchUI();
      render({ resetScroll: true });

      bindAutoSync();
      window.setTimeout(() => refresh(), 350);
    } catch (err) {
      bootStarted = false;
      showBootError('载入清单时出现错误，请重新启动应用。');
    }
  }

  window.addEventListener('pywebviewready', boot);
  window.setTimeout(() => {
    if (bootStarted) return;
    if (window.pywebview && window.pywebview.api) boot();
    else showBootError('请通过桌面应用启动本清单。');
  }, 1500);
})();
