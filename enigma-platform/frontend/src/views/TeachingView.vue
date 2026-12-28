<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useEnigmaStore } from '../stores/enigma'
import api from '../api'

const store = useEnigmaStore()
const current = ref('caesar')

// ---------- 3D 演示台 ----------
const frame = ref(null)
const stageReady = ref(false)
const stageNote = ref('运行实验后，配置会自动同步到上面的 3D 机器。')

function api3d() {
  const win = frame.value?.contentWindow
  return win && win.__enigmaEmbed ? win.__enigmaEmbed : null
}

function view3d(key) {
  api3d()?.goView(key)
}

function syncStage(cfg, text) {
  const a = api3d()
  if (!a) return
  a.apply(cfg)
  if (text) a.message(text)
  stageNote.value = `已同步：转子 ${cfg.rotors.join('-')} · 窗口 ${cfg.pos} · 环 ${cfg.rings} · 反射器 ${cfg.reflector}${cfg.plugs ? ' · 插线 ' + cfg.plugs : ''}`
}

function stageOff(note) {
  stageNote.value = note
}

function onStageLoad() {
  stageReady.value = true
  view3d('machine')
}

const experiments = [
  {
    id: 'caesar', n: '01', title: '单表替换密码', sub: '凯撒密码为什么不堪一击',
    goal: '在不知道位移的情况下，仅凭字母频率还原一段凯撒密文。',
    steps: ['把位移设为 3，加密一句英文', '记下密文中出现最多的前三个字母', '把位移改成 11，再比较一次频率表', '对照英文的 E/T/A 顺序，猜回原文'],
    think: '如果密文只有 20 个字母，频率分析还可靠吗？为什么？',
  },
  {
    id: 'rotor', n: '02', title: '单转子', sub: '固定转子其实就是一张替换表',
    goal: '验证「不转动的转子等价于一张固定替换表」。',
    steps: ['选转子 I，位置 A、环 A，抄下 26 组映射', '把位置改到 D，观察整张表如何整体偏移', '把环从 A 改到 B，比较与直接改位置的区别', '找出这张表里有没有字母映射到自己'],
    think: '环设置改变的是映射表，还是不映射的位置？',
  },
  {
    id: 'step', n: '03', title: '转子步进', sub: '同样的 A，为什么每次输出都不同',
    goal: '观察每按一次键替换表就整体换一张，理解多表替换。',
    steps: ['输入 AAAAAA 并执行', '逐行记录按键前后的窗口位置', '统计 6 次输出中有几个不同的字母', '把输入改成 THE 再跑一次，对比结果'],
    think: '如果连续输入 30 个 A，输出会重复吗？周期是多少？',
  },
  {
    id: 'multi', n: '04', title: '多转子组合', sub: '从一个转子到三个转子',
    goal: '比较 1、2、3 只转子串联时的输出差异与复杂度。',
    steps: ['先用 1 只转子加密 AAAAAA，记录结果', '改成 2 只、再改成 3 只，各记录一次', '比较三次输出中不同字母的个数', '展开任意一行的「经过的节点」，数一数信号穿过了几次'],
    think: '每增加一级转子，可能的窗口组合扩大了多少倍？',
  },
  {
    id: 'reflector', n: '05', title: '反射器', sub: '信号为什么一定会折返',
    goal: '验证反射器带来的两个后果：信号折返、以及不存在固定点；并对照「关闭反射器」的后果。',
    steps: ['选反射器 B，查看 13 组配对', '用 A–Z 全部 26 个字母各加密一次', '统计有多少个字母加密成了自己', '换反射器 C 再重复一次', '在「反射器开关对照」里依次看 A / B / C 与关闭反射器，比较密文与回解结果'],
    think: '如果去掉反射器，加密和解密还能用同一套配置吗？',
  },
  {
    id: 'plug', n: '06', title: '插线板', sub: '交换一对字母能改变什么',
    goal: '量化插线板对密文的影响，并理解它为何能放大密钥空间。',
    steps: ['先不插线，加密一段话并记下密文', '加上 AM FI 两对插线，再加密同一段话', '逐位比较两段密文，统计不同的位置数', '把插线改成 BM FI，观察差异如何扩散'],
    think: '只交换一对字母，为什么能让整段密文几乎全变？',
  },
  {
    id: 'double', n: '07', title: '双步进', sub: '两个转子为什么会同时转',
    goal: '亲手触发一次双步进，看清它不是「每 26 次进一位」这么简单。',
    steps: ['点「预置到缺口前」把机器摆到 A D V', '连续点「前进一步」，每次记录三个窗口', '找到中转子与左转子同时变化的那一步', '继续点，观察下一次中转子是否又动了'],
    think: '双步进让转子系统的周期变成了 16900 而不是 17576，为什么？',
  },
  {
    id: 'keyspace', n: '08', title: '密钥空间', sub: '每一层配置贡献了多少',
    goal: '逐项叠加配置，看清密钥空间是被哪一层撑大的。',
    steps: ['先只算起始位置，记下量级', '加入转子顺序，再记一次', '加入插线板并逐步增加对数', '比较「名义总数」与「等价唯一密钥」的差别'],
    think: '既然密钥空间有 10²⁰ 量级，为什么恩尼格玛还是被破了？',
  },
]

const activeExp = computed(
  () => experiments.find((e) => e.id === current.value) || experiments[0],
)

// ---------- 实验 1 ----------
const caesarText = ref('THE QUICK BROWN FOX JUMPS OVER THE LAZY DOG')
const caesarShift = ref(3)
const caesarOut = ref('')
const caesarFreq = ref([])

async function runCaesar() {
  const r = await api.caesar(caesarText.value, caesarShift.value, 'encrypt')
  caesarOut.value = r.result
  const f = await api.frequency(r.result)
  caesarFreq.value = f.rows.slice(0, 8)
  stageOff('凯撒密码是纸笔替换，不需要密码机；3D 舞台保持整机视图。')
}

// ---------- 实验 2 ----------
const rotorPick = ref('I')
const rotorPos = ref('A')
const rotorRing = ref('A')
const rotorRows = ref([])

async function runRotorMap() {
  const r = await api.rotorMap(rotorPick.value, rotorPos.value, rotorRing.value)
  rotorRows.value = r.rows
  store.trackRotor(rotorPick.value)
  stageOff('单转子实验用「固定映射表」演示；3D 机器是标准三转子结构，因此本实验不上机。')
}

// ---------- 实验 3 ----------
const stepInput = ref('AAAAAA')
const stepRows = ref([])

async function runStepExp() {
  const cfg = {
    rotors: ['I', 'II', 'III'],
    positions: ['A', 'A', 'A'],
    rings: ['A', 'A', 'A'],
    reflector: 'B',
    plugboard: {},
  }
  const r = await api.encrypt(cfg, stepInput.value, true)
  stepRows.value = (r.details || []).map((d, i) => ({
    i: i + 1,
    input: d.input,
    output: d.output,
    before: d.step?.before?.join('') || '',
    after: d.step?.after?.join('') || '',
  }))
  if (stepRows.value.length) api.unlock('stepping_witness').catch(() => {})
  syncStage(
    { rotors: ['I', 'II', 'III'], pos: 'AAA', rings: 'AAA', reflector: 'B', plugs: '' },
    stepInput.value,
  )
  view3d('wheels')
}

// ---------- 实验 4 ----------
const multiCount = ref(3)
const multiText = ref('AAAAAA')
const multiResult = ref(null)

async function runMulti() {
  const all = ['I', 'II', 'III']
  const rotors = all.slice(3 - multiCount.value)
  const cfg = {
    rotors,
    positions: rotors.map(() => 'A'),
    rings: rotors.map(() => 'A'),
    reflector: 'B',
    plugboard: {},
  }
  const r = await api.encrypt(cfg, multiText.value, true)
  multiResult.value = {
    rotors: rotors.join(' '),
    output: r.result,
    details: r.details,
  }
  if (rotors.length === 3) {
    syncStage(
      { rotors, pos: 'AAA', rings: 'AAA', reflector: 'B', plugs: '' },
      multiText.value,
    )
  } else {
    stageOff('3D 机器固定为三转子（或四转子 M4），所以 1 / 2 转子的对比只看上表数据。')
  }
}

// ---------- 实验 5 ----------
const reflectorPick = ref('B')
const reflectorPairs = ref([])
const reflectCompare = ref(null)

// 反射器开关对照：A / B / C 与关闭反射器
const refText = ref('THE WEATHER IS FINE')
const refPlug = ref('')
const refRows = ref(null)
const refBusy = ref(false)
const noRefRow = computed(
  () => (refRows.value?.rows || []).find((r) => r.name === '无') || null,
)

async function runReflectorSwitch() {
  refBusy.value = true
  try {
    refRows.value = await api.reflectorCompare({
      text: refText.value,
      plugboard: refPlug.value,
    })
  } catch (e) {
    store.notify(e.message, 'error')
  } finally {
    refBusy.value = false
  }
}

async function runReflector() {
  const r = await api.reflectorPairs(reflectorPick.value)
  reflectorPairs.value = r.pairs

  const cfg = {
    rotors: ['I', 'II', 'III'],
    positions: ['A', 'A', 'A'],
    rings: ['A', 'A', 'A'],
    reflector: reflectorPick.value,
    plugboard: {},
  }
  const text = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
  const enc = await api.encrypt(cfg, text)
  const pairs = []
  for (let i = 0; i < text.length; i++) {
    pairs.push({ in: text[i], out: enc.result[i], same: text[i] === enc.result[i] })
  }
  reflectCompare.value = pairs

  syncStage(
    { rotors: ['I', 'II', 'III'], pos: 'AAA', rings: 'AAA', reflector: reflectorPick.value, plugs: '' },
    text,
  )
  view3d('current')
}

// ---------- 实验 6 ----------
const plugText = ref('THE WEATHER IS FINE')
const plugSpec = ref('AM FI')
const plugCompare = ref(null)

async function runPlugCompare() {
  const base = {
    rotors: ['I', 'II', 'III'],
    positions: ['A', 'A', 'A'],
    rings: ['A', 'A', 'A'],
    reflector: 'B',
  }
  const noPlug = await api.encrypt({ ...base, plugboard: {} }, plugText.value)
  const withPlug = await api.encrypt({ ...base, plugboard: plugSpec.value }, plugText.value)
  plugCompare.value = {
    none: noPlug.result,
    with: withPlug.result,
    before: plugText.value.toUpperCase().replace(/[^A-Z]/g, ''),
  }
  syncStage(
    { rotors: ['I', 'II', 'III'], pos: 'AAA', rings: 'AAA', reflector: 'B', plugs: plugSpec.value },
    plugText.value,
  )
  view3d('plugs')
}

// ---------- 实验 7 ----------
const doublePos = ref(['A', 'A', 'A'])
const stepHistory = ref([])

function presetDouble() {
  doublePos.value = ['A', 'D', 'V']
  stepHistory.value = []
}

async function advanceStep() {
  const cfg = {
    rotors: ['I', 'II', 'III'],
    positions: [...doublePos.value],
    rings: ['A', 'A', 'A'],
    reflector: 'B',
    plugboard: {},
  }
  const r = await api.step(cfg, 1)
  const h = r.history[0]
  stepHistory.value.push({
    before: h.before.join(''),
    after: h.after.join(''),
    reason: h.reason,
  })
  doublePos.value = r.positions_after
  if (h.reason.includes('双步进')) api.unlock('double_step_found').catch(() => {})
  syncStage(
    {
      rotors: ['I', 'II', 'III'],
      pos: r.positions_after.join(''),
      rings: 'AAA',
      reflector: 'B',
      plugs: '',
    },
    'A'.repeat(stepHistory.value.length),
  )
  view3d('pawls')
}

// ---------- 实验 8 ----------
const ks = ref({ rotor_count: 3, plug_pairs: 0, include_rings: true, rotor_pool: 5 })
const ksResult = ref(null)

async function runKeyspace() {
  const r = await api.keyspace(ks.value)
  ksResult.value = r
  stageOff('密钥空间是纯计算量，3D 舞台保持当前机位不变。')
}

const fmt = (n) => {
  if (!n) return '0'
  if (n >= 1e15) return n.toExponential(3)
  return n.toLocaleString('en-US')
}

// ---------- 实验记录 ----------
const conclusion = ref('')
const records = ref([])
const totalRecords = ref(0)
const saving = ref(false)

/* ---------- 实验记录对比：勾选两条，逐字段并排 ---------- */
const comparePick = ref([])

function togglePick(id) {
  const i = comparePick.value.indexOf(id)
  if (i >= 0) {
    comparePick.value.splice(i, 1)
    return
  }
  if (comparePick.value.length >= 2) comparePick.value.shift()
  comparePick.value.push(id)
}

const show = (v) => {
  if (v === undefined) return '—'
  if (v === null) return '—'
  if (typeof v === 'object') {
    return Object.entries(v)
      .map(([k, x]) => `${k}=${typeof x === 'object' && x !== null ? JSON.stringify(x) : x}`)
      .join(' ')
  }
  return String(v)
}

const compareRows = computed(() => {
  const picked = comparePick.value
    .map((id) => records.value.find((r) => r.id === id))
    .filter(Boolean)
  if (picked.length !== 2) return []
  const [a, b] = picked
  const keys = []
  const addKeys = (section, obj) => {
    Object.keys(obj || {}).forEach((k) => {
      const key = `${section}·${k}`
      if (!keys.includes(key)) keys.push(key)
    })
  }
  addKeys('参数', a.params)
  addKeys('参数', b.params)
  addKeys('结果', a.result)
  addKeys('结果', b.result)
  const pick = (rec, key) => {
    const [section, k] = key.split('·')
    const obj = section === '参数' ? rec.params : rec.result
    return show(obj ? obj[k] : undefined)
  }
  return keys.map((key) => {
    const left = pick(a, key)
    const right = pick(b, key)
    return { key, left, right, diff: left !== right }
  })
})

const comparePair = computed(() =>
  comparePick.value.map((id) => records.value.find((r) => r.id === id)).filter(Boolean)
)

function snapshot() {
  switch (current.value) {
    case 'caesar':
      return {
        params: { 明文: caesarText.value, 位移: caesarShift.value },
        result: {
          密文: caesarOut.value,
          最高频: caesarFreq.value.slice(0, 3).map((r) => `${r.letter}(${r.count})`).join(' '),
        },
      }
    case 'rotor': {
      const fixed = rotorRows.value.filter((r) => r.input === r.output).map((r) => r.input)
      return {
        params: { 转子: rotorPick.value, 位置: rotorPos.value, 环: rotorRing.value },
        result: {
          前六组映射: rotorRows.value.slice(0, 6).map((r) => `${r.input}→${r.output}`).join(' '),
          固定点: fixed.length ? fixed.join(' ') : '无',
        },
      }
    }
    case 'step': {
      const outs = stepRows.value.map((r) => r.output)
      return {
        params: { 输入: stepInput.value },
        result: {
          输出序列: outs.join(''),
          不同字母数: new Set(outs).size,
          末位窗口: stepRows.value.length ? stepRows.value[stepRows.value.length - 1].after : '',
        },
      }
    }
    case 'multi':
      return {
        params: { 转子数量: multiCount.value, 输入: multiText.value },
        result: multiResult.value
          ? {
              转子: multiResult.value.rotors,
              输出: multiResult.value.output,
              不同字母数: new Set(multiResult.value.output.split('')).size,
            }
          : {},
      }
    case 'reflector': {
      const same = (reflectCompare.value || []).filter((p) => p.same).map((p) => p.in)
      const off = noRefRow.value
      return {
        params: { 反射器: reflectorPick.value, 对照明文: refText.value, 插线: refPlug.value || '无' },
        result: {
          配对数: reflectorPairs.value.length,
          固定点: same.length ? same.join(' ') : '无',
          对照: (refRows.value?.rows || [])
            .map((r) => `${r.label}→${r.ciphertext.slice(0, 24)}`)
            .join(' | '),
          关闭反射器回解: off ? (off.self_decrypt ? '回到明文' : '解不回明文') : '未运行',
        },
      }
    }
    case 'plug': {
      const a = plugCompare.value?.none || ''
      const b = plugCompare.value?.with || ''
      let diff = 0
      for (let i = 0; i < Math.min(a.length, b.length); i++) if (a[i] !== b[i]) diff++
      return {
        params: { 明文: plugText.value, 插线: plugSpec.value || '无' },
        result: {
          无插线密文: a.slice(0, 40),
          有插线密文: b.slice(0, 40),
          不同位数: diff,
        },
      }
    }
    case 'double':
      return {
        params: { 起始位置: doublePos.value.join('') },
        result: {
          步进次数: stepHistory.value.length,
          双步进次数: stepHistory.value.filter((h) => h.reason.includes('双步进')).length,
          轨迹: stepHistory.value.map((h) => `${h.before}→${h.after}`).join(' '),
        },
      }
    case 'keyspace':
      return {
        params: {
          转子数: ks.value.rotor_count,
          插线对数: ks.value.plug_pairs,
          计入环设置: ks.value.include_rings,
        },
        result: ksResult.value
          ? {
              名义总数: fmt(ksResult.value.total),
              量级: `10^${ksResult.value.log10}`,
              等价唯一密钥: fmt(ksResult.value.effective_total),
            }
          : {},
      }
    default:
      return { params: {}, result: {} }
  }
}

async function loadRecords() {
  try {
    const r = await api.listLabRecords()
    totalRecords.value = r.items.length
    records.value = r.items.filter((x) => x.exp_id === current.value).slice(0, 6)
  } catch (e) {
    /* 记录加载失败不打断实验 */
  }
}

async function saveRecord() {
  const s = snapshot()
  if (!Object.keys(s.result).length) {
    store.notify('先运行一次实验，再保存记录', 'error')
    return
  }
  saving.value = true
  try {
    await api.saveLabRecord({
      exp_id: current.value,
      exp_title: activeExp.value.title,
      params: s.params,
      result: s.result,
      conclusion: conclusion.value,
    })
    conclusion.value = ''
    await loadRecords()
    store.notify('实验记录已保存', 'ok')
  } catch (e) {
    store.notify(e.message, 'error')
  } finally {
    saving.value = false
  }
}

async function removeRecord(id) {
  try {
    await api.deleteLabRecord(id)
    await loadRecords()
  } catch (e) {
    store.notify(e.message, 'error')
  }
}

async function exportReport() {
  try {
    const r = await api.exportLabReport()
    const blob = new Blob([r.markdown], { type: 'text/markdown;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = 'enigma-lab-report.md'
    a.click()
    URL.revokeObjectURL(url)
    store.notify('实验报告已导出', 'ok')
  } catch (e) {
    store.notify(e.message, 'error')
  }
}

function fmtValue(v) {
  if (Array.isArray(v)) return v.join('、')
  if (v && typeof v === 'object') {
    return Object.entries(v).map(([k, x]) => `${k}=${x}`).join('；')
  }
  return String(v)
}

onMounted(() => {
  runCaesar()
  runRotorMap()
  runStepExp()
  runMulti()
  runReflector()
  runReflectorSwitch()
  runPlugCompare()
  runKeyspace()
  loadRecords()
})

watch(current, (v) => {
  if (v === 'caesar') runCaesar()
  if (v === 'rotor') runRotorMap()
  if (v === 'step') runStepExp()
  if (v === 'multi') runMulti()
  if (v === 'reflector') {
    runReflector()
    runReflectorSwitch()
  }
  if (v === 'plug') runPlugCompare()
  if (v === 'keyspace') runKeyspace()
  loadRecords()
})
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>原理与实验</h1>
        <p>八个实验，从最简单的替换密码一路推到双步进与密钥空间。每个实验都可以自己改参数重跑。</p>
      </div>
    </div>

    <div class="grid grid-side">
      <aside class="list">
        <button
          v-for="e in experiments"
          :key="e.id"
          class="exp-item"
          :class="{ on: current === e.id }"
          @click="current = e.id"
        >
          <span class="exp-n mono">{{ e.n }}</span>
          <span class="exp-body">
            <span class="exp-title">{{ e.title }}</span>
            <span class="exp-sub">{{ e.sub }}</span>
          </span>
        </button>
      </aside>

      <section class="content">
        <div class="stage-card">
          <div class="stage-head">
            <span class="tag brass">3D 演示台</span>
            <div class="row" style="margin-left: auto">
              <button class="ghost sm" @click="view3d('machine')">整机</button>
              <button class="ghost sm" @click="view3d('wheels')">转子</button>
              <button class="ghost sm" @click="view3d('current')">电流</button>
              <button class="ghost sm" @click="view3d('pawls')">步进</button>
            </div>
          </div>
          <iframe
            ref="frame"
            class="stage-frame"
            src="/enigma/index.html?embed=1"
            title="3D 演示台"
            allow="fullscreen"
            @load="onStageLoad"
          />
          <p class="stage-note">{{ stageNote }}</p>
        </div>

        <div class="guide">
          <div class="guide-head">
            <span class="tag brass">实验 {{ activeExp.n }} · 指导</span>
            <span class="guide-goal">{{ activeExp.goal }}</span>
          </div>
          <ol class="guide-steps">
            <li v-for="(s, i) in activeExp.steps" :key="i">{{ s }}</li>
          </ol>
          <div class="guide-think">
            <span class="tag">思考</span>
            <span>{{ activeExp.think }}</span>
          </div>
        </div>

        <!-- 01 凯撒 -->
        <div v-if="current === 'caesar'" class="card fade-up">
          <h2>单表替换密码</h2>
          <p>
            凯撒密码把每个字母整体后移固定位数，映射表从头到尾不变。
            正因为不变，字母频率会原封不动地保留下来——英文里 E 最多，密文里出现最多的字母大概率也是 E。
          </p>
          <div class="row" style="margin: 14px 0">
            <label class="field" style="flex: 1">
              <span>明文</span>
              <input v-model="caesarText" type="text" />
            </label>
            <label class="field" style="width: 140px">
              <span>位移 {{ caesarShift }}</span>
              <input v-model.number="caesarShift" type="range" min="0" max="25" />
            </label>
            <button class="primary" @click="runCaesar">加密</button>
          </div>

          <div class="result mono">{{ caesarOut }}</div>

          <div class="grid grid-2" style="margin-top: 16px">
            <div>
              <div class="card-title">密文字母频率（前 8）</div>
              <table class="data">
                <thead>
                  <tr><th>字母</th><th>次数</th><th>占比</th></tr>
                </thead>
                <tbody>
                  <tr v-for="r in caesarFreq" :key="r.letter">
                    <td class="mono">{{ r.letter }}</td>
                    <td>{{ r.count }}</td>
                    <td>{{ (r.ratio * 100).toFixed(1) }}%</td>
                  </tr>
                </tbody>
              </table>
            </div>
            <div class="note">
              <strong>观察</strong>
              <p style="margin: 6px 0 0">
                无论怎么移位，频率的「形状」都不变。这就是单表替换的致命弱点：
                只要收集足够长的密文，按频率从高到低对上去，明文就出来了。
              </p>
            </div>
          </div>
        </div>

        <!-- 02 单转子 -->
        <div v-if="current === 'rotor'" class="card fade-up">
          <h2>单转子</h2>
          <p>
            转子内部是一组固定接线，看起来比凯撒复杂得多。但如果不转动它，
            它仍然只是一张 26 行、永不改变的替换表。
          </p>
          <div class="row" style="margin: 14px 0">
            <label class="field">
              <span>转子</span>
              <select v-model="rotorPick" @change="runRotorMap">
                <option>I</option><option>II</option><option>III</option>
                <option>IV</option><option>V</option>
              </select>
            </label>
            <label class="field" style="width: 90px">
              <span>位置</span>
              <input v-model="rotorPos" maxlength="1" style="text-align: center" @change="runRotorMap" />
            </label>
            <label class="field" style="width: 90px">
              <span>环</span>
              <input v-model="rotorRing" maxlength="1" style="text-align: center" @change="runRotorMap" />
            </label>
          </div>

          <div class="map-grid">
            <div v-for="r in rotorRows" :key="r.input" class="map-cell mono">
              <span class="mi">{{ r.input }}</span>
              <span class="ma">→</span>
              <span class="mo">{{ r.output }}</span>
            </div>
          </div>

          <div class="note" style="margin-top: 14px">
            26 个字母一一对应，构成一张完整的置换表。需要说明的是：<strong>单个转子本身允许
            某个字母映射到自己</strong>（例如转子 II 在窗口 A 时 A→A）；真正保证「字母绝不会
            被加密成自身」的，是末端那枚两两短接的反射器。
            把上表抄下来当作密码本，这和凯撒密码在本质上是同一类东西——只是表更长、更乱。
          </div>
        </div>

        <!-- 03 转子步进 -->
        <div v-if="current === 'step'" class="card fade-up">
          <h2>转子步进</h2>
          <p>
            现在让转子动起来。连续输入 6 个 A，看看每次的输出是否相同。
          </p>
          <div class="row" style="margin: 14px 0">
            <label class="field" style="flex: 1">
              <span>连续输入</span>
              <input v-model="stepInput" type="text" />
            </label>
            <button class="primary" @click="runStepExp">执行</button>
          </div>

          <table class="data">
            <thead>
              <tr><th>#</th><th>按键前</th><th>按键后</th><th>输入</th><th>输出</th></tr>
            </thead>
            <tbody>
              <tr v-for="r in stepRows" :key="r.i">
                <td class="mono">{{ r.i }}</td>
                <td class="mono dim">{{ r.before }}</td>
                <td class="mono">{{ r.after }}</td>
                <td class="mono">{{ r.input }}</td>
                <td class="mono out">{{ r.output }}</td>
              </tr>
            </tbody>
          </table>

          <div class="note" style="margin-top: 14px">
            同样的输入 A，输出却逐个不同——因为每按一次键，右转子就转过一格，
            整张替换表随之整体偏移。这就是「多表替换」，也是恩尼格玛第一次真正超越古典密码的地方。
          </div>
        </div>

        <!-- 04 多转子 -->
        <div v-if="current === 'multi'" class="card fade-up">
          <h2>多转子组合</h2>
          <p>转子串联后，信号要连续穿过每一级，每级都在不同的偏移上做映射。</p>
          <div class="row" style="margin: 14px 0">
            <label class="field" style="width: 160px">
              <span>转子数量</span>
              <select v-model.number="multiCount" @change="runMulti">
                <option :value="1">1 个（III）</option>
                <option :value="2">2 个（II III）</option>
                <option :value="3">3 个（I II III）</option>
              </select>
            </label>
            <label class="field" style="flex: 1">
              <span>输入</span>
              <input v-model="multiText" type="text" />
            </label>
            <button class="primary" @click="runMulti">执行</button>
          </div>

          <div v-if="multiResult" class="result">
            <div class="row" style="justify-content: space-between">
              <span class="dim">配置：{{ multiResult.rotors }}</span>
              <span class="mono big">{{ multiResult.output }}</span>
            </div>
            <table class="data" style="margin-top: 12px">
              <thead>
                <tr><th>#</th><th>输入</th><th>输出</th><th>经过的节点</th></tr>
              </thead>
              <tbody>
                <tr v-for="(d, i) in multiResult.details" :key="i">
                  <td class="mono">{{ i + 1 }}</td>
                  <td class="mono">{{ d.input }}</td>
                  <td class="mono out">{{ d.output }}</td>
                  <td class="dim" style="font-size: 11.5px">
                    {{ d.path.map((p) => p.label).join(' → ') }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="note" style="margin-top: 14px">
            每增加一级转子，路径就被多折叠一次。三个转子的窗口位置共有 26 × 26 × 26 = 17576 种组合，
            远长于任何一段电报。顺带一提：由于双步进会让中转子跳过个别位置，转子的实际步进周期是
            26 × 25 × 26 = 16900 次按键。
          </div>
        </div>

        <!-- 05 反射器 -->
        <div v-if="current === 'reflector'" class="card fade-up">
          <h2>反射器</h2>
          <p>
            反射器把 26 个字母两两短接。信号进去之后，从另一根线折返，沿原路反向走回灯板。
          </p>
          <div class="row" style="margin: 14px 0">
            <label class="field" style="width: 130px">
              <span>反射器</span>
              <select v-model="reflectorPick" @change="runReflector">
                <option>A</option><option>B</option><option>C</option>
              </select>
            </label>
          </div>

          <div class="pairs">
            <span v-for="p in reflectorPairs" :key="p.a" class="pair mono">{{ p.a }} ↔ {{ p.b }}</span>
          </div>

          <div class="grid grid-2" style="margin-top: 16px">
            <div>
              <div class="card-title">26 个字母的加密结果</div>
              <div class="alpha-grid">
                <div v-for="p in reflectCompare" :key="p.in" class="alpha-cell mono">
                  <span>{{ p.in }}</span>
                  <span class="a">→</span>
                  <span class="b">{{ p.out }}</span>
                </div>
              </div>
            </div>
            <div class="note">
              <strong>两条重要推论</strong>
              <p style="margin: 8px 0 0">1. 没有任何字母会被加密成它自己，这在后来成了破译者的突破口。</p>
              <p style="margin: 8px 0 0">2. 加密与解密是同一个操作：用同一套配置再输一遍密文，就回到明文。</p>
            </div>
          </div>

          <div class="switch-box">
            <div class="card-title">反射器开关对照 · 同一明文四种配置</div>
            <div class="row" style="margin: 12px 0">
              <label class="field" style="flex: 1">
                <span>明文</span>
                <input v-model="refText" type="text" />
              </label>
              <label class="field" style="width: 140px">
                <span>插线（可空）</span>
                <input v-model="refPlug" type="text" />
              </label>
              <button class="primary" :disabled="refBusy" @click="runReflectorSwitch">
                {{ refBusy ? '计算中…' : '对照' }}
              </button>
            </div>

            <table class="data" v-if="refRows">
              <thead>
                <tr><th>配置</th><th>密文</th><th>同配置再输一遍</th><th>固定点</th></tr>
              </thead>
              <tbody>
                <tr v-for="r in refRows.rows" :key="r.name">
                  <td>{{ r.label }}</td>
                  <td class="mono" style="letter-spacing: 1px">{{ r.ciphertext }}</td>
                  <td :class="{ out: r.self_decrypt }">{{ r.self_decrypt ? '回到明文' : '解不回明文' }}</td>
                  <td class="mono">{{ r.fixed_points.length ? r.fixed_points.join(' ') : '无' }}</td>
                </tr>
              </tbody>
            </table>

            <p v-if="refRows" class="diff-line">
              密文差异（不同位数 / 总长度）：{{ refRows.comparisons.map((c) => `${c.left} ↔ ${c.right} ${c.diff}/${c.total}`).join('　') }}
            </p>

            <div class="note warn" v-if="refRows" style="margin-top: 10px">
              <strong>结论</strong>
              <p style="margin: 6px 0 0">
                关闭反射器后，信号只从插线板穿过转子直达灯板，不再折返，因此同一套设置解不回明文，
                「字母不会加密成自身」这条铁律也失效：
                <template v-if="noRefRow && noRefRow.fixed_points.length">
                  单向路径下出现了 {{ noRefRow.fixed_points.length }} 个固定点（{{ noRefRow.fixed_points.join(' ') }}）。
                </template>
                <template v-else>本例的单向路径恰好没有固定点，换一段明文或换环设置通常就会出现。</template>
                这正是反射器既是「缺陷」又是「必需品」的原因。
              </p>
            </div>
          </div>
        </div>

        <!-- 06 插线板 -->
        <div v-if="current === 'plug'" class="card fade-up">
          <h2>插线板</h2>
          <p>插线板在信号进出机器时各交换一次字母，它不改变转子，只改变首尾。</p>
          <div class="row" style="margin: 14px 0">
            <label class="field" style="flex: 1">
              <span>明文</span>
              <input v-model="plugText" type="text" />
            </label>
            <label class="field" style="width: 140px">
              <span>插线（如 AM FI）</span>
              <input v-model="plugSpec" type="text" />
            </label>
            <button class="primary" @click="runPlugCompare">对比</button>
          </div>

          <table class="data" v-if="plugCompare">
            <thead>
              <tr><th>项目</th><th>结果</th></tr>
            </thead>
            <tbody>
              <tr>
                <td>明文</td>
                <td class="mono">{{ plugCompare.before }}</td>
              </tr>
              <tr>
                <td>无插线板</td>
                <td class="mono">{{ plugCompare.none }}</td>
              </tr>
              <tr>
                <td>插线 {{ plugSpec }}</td>
                <td class="mono out">{{ plugCompare.with }}</td>
              </tr>
            </tbody>
          </table>

          <div class="note" style="margin-top: 14px">
            每加一对插线，密钥空间就乘以一个不小的因子。六对插线的组合数已经超过 10¹¹，
            这也是为什么二战中破译者必须依靠已知明文和环路推理，而不能只靠穷举。
          </div>
        </div>

        <!-- 07 双步进 -->
        <div v-if="current === 'double'" class="card fade-up">
          <h2>双步进</h2>
          <p>
            这是恩尼格玛最容易实现错的一处。中转子处在缺口位置时，按下一次键会让中转子
            和左转子同时前进——而不是等右转子转满一圈才带动中转子。
          </p>
          <div class="row" style="margin: 14px 0">
            <button class="sm" @click="presetDouble">把位置设到 ADV（即将触发）</button>
            <button class="primary" @click="advanceStep">前进一格</button>
            <span class="mono dim">当前位置 {{ doublePos.join('') }}</span>
          </div>

          <table class="data">
            <thead>
              <tr><th>#</th><th>按键前</th><th>按键后</th><th>判定</th></tr>
            </thead>
            <tbody>
              <tr v-for="(h, i) in stepHistory" :key="i">
                <td class="mono">{{ i + 1 }}</td>
                <td class="mono dim">{{ h.before }}</td>
                <td class="mono">{{ h.after }}</td>
                <td :class="{ out: h.reason.includes('双步进') }">{{ h.reason }}</td>
              </tr>
            </tbody>
          </table>

          <div class="note warn" style="margin-top: 14px">
            先点「把位置设到 ADV」，再连点两次「前进一格」：第一次右转子到 V 带动中转子，
            第二次中转子正好在 E（缺口），于是中转子与左转子一起转——这就是双步进。
          </div>
        </div>

        <!-- 08 密钥空间 -->
        <div v-if="current === 'keyspace'" class="card fade-up">
          <h2>密钥空间</h2>
          <p>把每一项配置的贡献拆开看，就明白恩尼格玛当年的强度来自哪里。</p>

          <div class="row" style="margin: 14px 0">
            <label class="field" style="width: 150px">
              <span>转子数量</span>
              <select v-model.number="ks.rotor_count" @change="runKeyspace">
                <option :value="3">3 个</option>
                <option :value="4">4 个</option>
              </select>
            </label>
            <label class="field" style="width: 150px">
              <span>转子池</span>
              <select v-model.number="ks.rotor_pool" @change="runKeyspace">
                <option :value="5">5 个（陆军）</option>
                <option :value="8">8 个（海军）</option>
              </select>
            </label>
            <label class="field" style="width: 190px">
              <span>插线板对数 {{ ks.plug_pairs }}</span>
              <input v-model.number="ks.plug_pairs" type="range" min="0" max="13" @change="runKeyspace" />
            </label>
            <label class="field" style="width: 120px">
              <span>计入环设置</span>
              <select v-model="ks.include_rings" @change="runKeyspace">
                <option :value="true">是</option>
                <option :value="false">否</option>
              </select>
            </label>
          </div>

          <table class="data" v-if="ksResult">
            <thead>
              <tr><th>组成部分</th><th>数量</th></tr>
            </thead>
            <tbody>
              <tr><td>转子选择与排列</td><td class="mono">{{ fmt(ksResult.rotor_permutations) }}</td></tr>
              <tr><td>起始位置</td><td class="mono">{{ fmt(ksResult.positions) }}</td></tr>
              <tr><td>环设置</td><td class="mono">{{ fmt(ksResult.rings) }}</td></tr>
              <tr><td>插线板</td><td class="mono">{{ fmt(ksResult.plugboard) }}</td></tr>
              <tr>
                <td><strong>配置组合总数</strong></td>
                <td class="mono out"><strong>{{ fmt(ksResult.total) }}</strong>（10<sup>{{ ksResult.log10 }}</sup>）</td>
              </tr>
              <tr>
                <td>等价唯一密钥（环设置与位置折算后）</td>
                <td class="mono">{{ fmt(ksResult.effective_total) }}（10<sup>{{ ksResult.effective_log10 }}</sup>）</td>
              </tr>
            </tbody>
          </table>

          <div class="note" style="margin-top: 14px">
            纯穷举在这个数字面前完全不可行：即使每秒试一百万个密钥，也要比宇宙年龄更久。
            真正让恩尼格玛倒下的是「操作员的习惯」和「已知明文」——这正是密码分析模块要演示的。
            <p style="margin: 8px 0 0">
              注：环设置与窗口位置并不独立。对单只转子，(位置, 环) 的 676 种组合只有 26 种可区分的
              加密行为，因此按等价类折算后才是真正的唯一密钥数。经典 Enigma I（5 选 3、10 对插线）
              正是文献中常引用的 60 × 17576 × 1.5×10¹⁴ ≈ 1.59×10²⁰。
            </p>
          </div>
        </div>
      </section>
    </div>

    <!-- 实验记录 -->
    <div class="card record-card">
      <div class="card-title">
        实验记录
        <span class="hint">已保存 {{ totalRecords }} 条 · 当前实验 {{ records.length }} 条</span>
        <button class="sm ghost" style="margin-left: auto" @click="exportReport">
          导出全部实验报告
        </button>
      </div>

      <div class="rec-form">
        <label class="field" style="flex: 1">
          <span>写下这次实验的结论（可留空）</span>
          <input
            v-model="conclusion"
            type="text"
            :placeholder="`例如：${activeExp.title}——观察到的现象是……`"
          />
        </label>
        <button class="primary" :disabled="saving" @click="saveRecord">
          {{ saving ? '保存中…' : '保存本次结果' }}
        </button>
      </div>

      <div v-if="compareRows.length" class="rec-compare">
        <div class="rec-top">
          <b>对比所选两条记录</b>
          <span class="dim" style="margin-left: 8px">
            A {{ comparePair[0]?.created_at }} · B {{ comparePair[1]?.created_at }}
          </span>
          <button class="sm ghost" style="margin-left: auto" @click="comparePick = []">
            退出对比
          </button>
        </div>
        <table style="width: 100%; border-collapse: collapse; font-size: 12px">
          <thead>
            <tr>
              <th style="text-align: left; padding: 4px 6px; width: 22%">字段</th>
              <th style="text-align: left; padding: 4px 6px">记录 A</th>
              <th style="text-align: left; padding: 4px 6px">记录 B</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in compareRows" :key="row.key">
              <td style="padding: 4px 6px; border-top: 1px solid var(--line)">{{ row.key }}</td>
              <td
                class="mono"
                style="padding: 4px 6px; border-top: 1px solid var(--line); background: #fff7ed"
                :style="row.diff ? '' : 'background: transparent'"
              >
                {{ row.left }}
              </td>
              <td
                class="mono"
                style="padding: 4px 6px; border-top: 1px solid var(--line); background: #fff7ed"
                :style="row.diff ? '' : 'background: transparent'"
              >
                {{ row.right }}
              </td>
            </tr>
          </tbody>
        </table>
        <div class="dim" style="margin-top: 6px; font-size: 12px">
          底色标出的是两条记录不一致的字段；一致的行保持透明。
        </div>
      </div>

      <div v-if="!records.length" class="rec-empty">
        还没有记录。运行上面的实验后点「保存本次结果」，参数与数据会自动带上。
      </div>

      <div v-else class="rec-list">
        <div v-for="r in records" :key="r.id" class="rec-item">
          <div class="rec-top">
            <input
              type="checkbox"
              :checked="comparePick.includes(r.id)"
              style="margin-right: 6px"
              title="勾选两条记录用于对比"
              @change="togglePick(r.id)"
            />
            <span class="mono dim">{{ r.created_at }}</span>
            <button class="sm ghost" @click="removeRecord(r.id)">删除</button>
          </div>
          <div class="rec-body">
            <div v-if="Object.keys(r.params).length">
              <span class="rec-k">参数</span>{{ fmtValue(r.params) }}
            </div>
            <div v-if="Object.keys(r.result).length">
              <span class="rec-k">结果</span>{{ fmtValue(r.result) }}
            </div>
            <div v-if="r.conclusion">
              <span class="rec-k">结论</span>{{ r.conclusion }}
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.page-head {
  margin-bottom: 18px;
}

.list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

/* ---------- 3D 演示台 ---------- */
.stage-card {
  border: 1px solid var(--line);
  border-radius: 10px;
  background: var(--panel);
  padding: 12px 14px 10px;
  margin-bottom: 14px;
}

.stage-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 10px;
}

.stage-frame {
  display: block;
  width: 100%;
  height: 280px;
  border: 0;
  border-radius: 8px;
  background: #0b0d10;
}

.stage-note {
  margin: 8px 0 0;
  font-size: 11.5px;
  color: var(--text-faint);
  line-height: 1.7;
}

/* ---------- 实验指导 ---------- */
.guide {
  border: 1px solid rgba(210, 162, 76, 0.28);
  background: linear-gradient(180deg, rgba(210, 162, 76, 0.07), rgba(210, 162, 76, 0.015));
  border-radius: 10px;
  padding: 14px 16px;
  margin-bottom: 16px;
}

.guide-head {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.guide-goal {
  font-size: 13px;
  color: var(--text);
}

.guide-steps {
  margin: 10px 0 0;
  padding-left: 20px;
  font-size: 12.5px;
  color: var(--text-dim);
  line-height: 1.95;
}

.guide-steps li::marker {
  color: var(--brass);
}

.guide-think {
  display: flex;
  gap: 8px;
  align-items: baseline;
  margin-top: 10px;
  padding-top: 10px;
  border-top: 1px dashed var(--line);
  font-size: 12.5px;
  color: var(--text-dim);
  line-height: 1.7;
}

/* ---------- 实验记录 ---------- */
.record-card {
  margin-top: 20px;
}

.hint {
  margin-left: 10px;
  font-size: 11px;
  color: var(--text-faint);
  text-transform: none;
  letter-spacing: 0;
}

.rec-form {
  display: flex;
  gap: 10px;
  align-items: flex-end;
  margin-bottom: 14px;
  flex-wrap: wrap;
}

.rec-form .field {
  min-width: 0;
}

.rec-form input {
  width: 100%;
}

.rec-empty {
  font-size: 12.5px;
  color: var(--text-faint);
  padding: 16px;
  text-align: center;
  border: 1px dashed var(--line);
  border-radius: 8px;
}

.rec-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.rec-item {
  padding: 10px 12px;
  border-radius: 8px;
  background: #131a20;
  border: 1px solid var(--line-soft);
}

.rec-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 11px;
}

.rec-body {
  margin-top: 6px;
  display: flex;
  flex-direction: column;
  gap: 3px;
  font-size: 12px;
  color: var(--text-dim);
  line-height: 1.7;
  word-break: break-all;
}

.rec-k {
  display: inline-block;
  min-width: 36px;
  color: var(--text-faint);
  margin-right: 6px;
}

.exp-item {
  display: flex;
  gap: 11px;
  align-items: flex-start;
  padding: 11px 13px;
  text-align: left;
  border-radius: 9px;
  background: var(--panel);
  border: 1px solid var(--line-soft);
  cursor: pointer;
  transition: all 0.16s;
}

.exp-item:hover {
  border-color: var(--line);
  background: #1e262e;
}

.exp-item.on {
  border-color: var(--brass);
  background: rgba(210, 162, 76, 0.09);
}

.exp-n {
  font-size: 11px;
  color: var(--text-faint);
  padding-top: 2px;
}

.exp-item.on .exp-n {
  color: var(--brass);
}

.exp-body {
  display: flex;
  flex-direction: column;
  gap: 1px;
}

.exp-title {
  font-size: 13px;
  color: var(--text);
}

.exp-item.on .exp-title {
  color: var(--amber);
  font-weight: 600;
}

.exp-sub {
  font-size: 11px;
  color: var(--text-faint);
}

.content {
  min-height: 420px;
}

.result {
  padding: 12px 14px;
  border-radius: 8px;
  background: #0f1418;
  border: 1px solid var(--line-soft);
  font-size: 14px;
  letter-spacing: 2px;
  color: var(--amber);
  word-break: break-all;
}

.big {
  font-size: 18px;
  font-weight: 700;
}

.map-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(88px, 1fr));
  gap: 6px;
}

.map-cell {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  padding: 5px 0;
  border-radius: 6px;
  background: #131a20;
  border: 1px solid var(--line-soft);
  font-size: 12px;
}

.mi {
  color: var(--text-dim);
}

.ma {
  color: var(--text-faint);
  font-size: 10px;
}

.mo {
  color: var(--amber);
  font-weight: 700;
}

.pairs {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}

.switch-box {
  margin-top: 18px;
  padding-top: 16px;
  border-top: 1px solid var(--line-soft);
}

.diff-line {
  margin: 10px 0 0;
  font-size: 11.5px;
  color: var(--text-faint);
  line-height: 1.9;
}

.pair {
  padding: 4px 10px;
  border-radius: 6px;
  background: #131a20;
  border: 1px solid var(--line-soft);
  font-size: 12px;
  color: var(--blue);
}

.alpha-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(84px, 1fr));
  gap: 5px;
}

.alpha-cell {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  padding: 3px 0;
  font-size: 11.5px;
  background: #131a20;
  border-radius: 5px;
}

.alpha-cell .a {
  color: var(--text-faint);
  font-size: 9px;
}

.alpha-cell .b {
  color: var(--amber);
}

.dim {
  color: var(--text-faint);
}

.out {
  color: var(--amber);
}

sup {
  font-size: 9px;
}
</style>
