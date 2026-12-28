<script setup>
import { computed, onMounted, ref, watch } from 'vue'
import { useEnigmaStore } from '../stores/enigma'
import api from '../api'
import ExplodedMachine from '../components/ExplodedMachine.vue'
import RotorAnatomy from '../components/RotorAnatomy.vue'
import ReflectorWiring from '../components/ReflectorWiring.vue'

const store = useEnigmaStore()

const data = ref({ layers: [], rotors: [], reflector: null, plugboard: null })
const activeId = ref('rotor-2')
const exploded = ref(true)
const traceLetter = ref('A')
const trace = ref({ steps: [], input: '', output: '' })
const pickedShell = ref(-1)
const loading = ref(false)

const ALPHA = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('')

const DIR_LABEL = {
  press: '按下',
  in: '进',
  forward: '正向',
  reflect: '折返',
  backward: '回程',
  out: '出',
  light: '点亮',
}
const dirLabel = (d) => DIR_LABEL[d] || d

const activeLayer = computed(() => data.value.layers.find((l) => l.id === activeId.value))

const activeRotorIdx = computed(() => {
  const m = /^rotor-(\d+)$/.exec(activeId.value)
  return m ? Number(m[1]) : -1
})

const activeRotor = computed(() =>
  activeRotorIdx.value >= 0 ? data.value.rotors[activeRotorIdx.value] : null,
)

// 转子目前信号进入的那个外壳触点：用静态剖面的正向段自动定位
const autoShell = computed(() => {
  if (activeRotorIdx.value < 0) return -1
  const step = (trace.value.steps || []).find(
    (s) => s.layer === activeId.value && s.direction === 'forward',
  )
  return step ? step.input.charCodeAt(0) - 65 : -1
})

const activeShell = computed(() =>
  pickedShell.value >= 0 ? pickedShell.value : autoShell.value,
)

// 插线板当前经过的那一对
const plugPass = computed(() => {
  const step = (trace.value.steps || []).find(
    (s) => s.layer === 'plugboard' && s.direction === 'in',
  )
  return step && step.input !== step.output ? [step.input, step.output] : []
})

const plugPairs = computed(() => data.value.plugboard?.pairs || [])

const layerNote = computed(() => {
  const kind = activeLayer.value?.kind
  const map = {
    keyboard: '按下按键只是接通一条电路，真正的变换发生在后面几层。键盘本身不含任何密钥。',
    plugboard: '插线板把字母两两交换，去程和回程各经过一次。它把密钥空间放大了约一千五百亿倍，却不改变转子的机械行为。',
    rotor: '转子是唯一会转动的部分。每一只都包含三层：接线芯决定固定映射，字母环决定窗口显示什么，缺口环决定何时带动左边那只。',
    reflector: '反射器把信号原路送回，这也是恩尼格玛「加密即解密」的根本原因；代价是任何字母都不能加密成它自己，这一条后来成了破译的突破口。',
    lampboard: '灯板只负责显示结果。它和键盘之间没有任何电气连接——按下 A 时亮起的灯绝不可能是 A。',
  }
  return map[kind] || ''
})

async function load() {
  loading.value = true
  try {
    data.value = await api.teardown(store.config)
    await runTrace(traceLetter.value)
    // 配置变了，之前手动点的触点可能已无意义
    pickedShell.value = -1
  } catch (e) {
    store.notify(e.message, 'error')
  } finally {
    loading.value = false
  }
}

async function runTrace(letter) {
  try {
    trace.value = await api.teardownTrace(store.config, letter)
  } catch (e) {
    store.notify(e.message, 'error')
  }
}

function pickLetter(ch) {
  traceLetter.value = ch
  pickedShell.value = -1
  runTrace(ch)
}

function rotatePosition(delta) {
  const idx = activeRotorIdx.value
  if (idx < 0) return
  store.moveRotor(idx, delta)
}

function rotateRing(delta) {
  const idx = activeRotorIdx.value
  if (idx < 0) return
  const code = store.rings[idx].charCodeAt(0) - 65
  store.rings[idx] = String.fromCharCode(65 + ((code + delta + 26) % 26))
}

function plugCurve(p, i) {
  const y1 = 18 + p.a_idx * 12.4
  const y2 = 18 + p.b_idx * 12.4
  const mid = 120
  const bulge = 26 + Math.abs(p.a_idx - p.b_idx) * 2.2
  return `M 26 ${y1} C ${mid - bulge} ${y1}, ${mid + bulge} ${y2}, 214 ${y2}`
}

watch(
  () => [store.configVersion, store.positions.join(''), store.rings.join(''), store.reflector].join('|'),
  load,
)

onMounted(async () => {
  if (!store.rotorMeta.length) {
    try {
      await store.loadMeta()
    } catch (e) {
      store.notify(e.message, 'error')
    }
  }
  await load()
})
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>拆解实验室</h1>
        <p>
          一台恩尼格玛由七层叠成。把外壳拿掉，从键盘到灯板逐层拆开，
          每一层的接线、转动的环、缺口的位置都能单独看清楚。
        </p>
      </div>
      <div class="row">
        <button class="sm ghost" @click="exploded = !exploded">
          {{ exploded ? '装配起来' : '拆开摊平' }}
        </button>
        <button class="sm ghost" :disabled="loading" @click="load">刷新</button>
      </div>
    </div>

    <div class="card">
      <div class="card-title">
        整机分层 · 点一层拆开
        <span class="hint">信号已经走过的层会变成铜色</span>
      </div>
      <ExplodedMachine
        :layers="data.layers"
        :active-id="activeId"
        :trace-steps="trace.steps"
        :exploded="exploded"
        @select="(id) => { activeId = id; pickedShell = -1 }"
      />
    </div>

    <div class="grid grid-side">
      <div class="side">
        <div class="card">
          <div class="card-title">当前这台机器</div>
          <div class="cfg mono">
            <div><span>转子</span><b>{{ store.rotors.join('-') }}</b></div>
            <div><span>窗口</span><b>{{ store.positions.join('') }}</b></div>
            <div><span>环设置</span><b>{{ store.rings.join('') }}</b></div>
            <div><span>反射器</span><b>{{ store.reflector }}</b></div>
            <div>
              <span>插线</span>
              <b>{{ store.plugPairs.length ? store.plugPairs.join(' ') : '无' }}</b>
            </div>
          </div>
          <p class="tip">这里的改动会同步到「可交互密码机」，两页看的是同一台机器。</p>
        </div>

        <div class="card">
          <div class="card-title">注入一个字母</div>
          <div class="alpha-grid">
            <button
              v-for="ch in ALPHA"
              :key="ch"
              class="alpha"
              :class="{ on: traceLetter === ch }"
              @click="pickLetter(ch)"
            >
              {{ ch }}
            </button>
          </div>
          <div class="trace-out mono">
            {{ traceLetter }} → <b>{{ trace.output }}</b>
          </div>
          <div class="note" style="margin-top: 10px; font-size: 12px">
            这里演示的是「静止状态下」的线路，不会让转子转动，方便把机器摊开对照。
          </div>
        </div>
      </div>

      <div class="main">
        <div class="card">
          <div class="card-title">
            {{ activeLayer?.title || '内部结构' }}
            <span class="hint">{{ activeLayer?.subtitle }}</span>
          </div>

          <RotorAnatomy
            v-if="activeRotor"
            :anatomy="activeRotor"
            :active-shell="activeShell"
            @pick="pickedShell = $event"
            @rotate-position="rotatePosition"
            @rotate-ring="rotateRing"
          />

          <ReflectorWiring
            v-else-if="activeLayer?.kind === 'reflector' && data.reflector"
            :reflector="data.reflector"
            :highlight="trace.steps.find((s) => s.layer === 'reflector')?.input || ''"
          />

          <div v-else-if="activeLayer?.kind === 'plugboard'" class="plug-wrap">
            <svg viewBox="0 0 240 340" class="plug-svg">
              <g>
                <path
                  v-for="(p, i) in plugPairs"
                  :key="'pl' + i"
                  :d="plugCurve(p, i)"
                  class="plug-line"
                  :class="{
                    on:
                      plugPass.includes(p.a) && plugPass.includes(p.b),
                  }"
                />
              </g>
              <g v-for="ch in ALPHA" :key="'pj' + ch">
                <circle
                  :cx="ch.charCodeAt(0) - 65 < 13 ? 26 : 214"
                  :cy="18 + (ch.charCodeAt(0) - 65) * 12.4"
                  r="3.2"
                  class="jack"
                  :class="{ on: plugPass.includes(ch) }"
                />
                <text
                  :x="ch.charCodeAt(0) - 65 < 13 ? 14 : 226"
                  :y="21 + (ch.charCodeAt(0) - 65) * 12.4"
                  class="jack-lbl"
                  :class="{ on: plugPass.includes(ch) }"
                  :text-anchor="ch.charCodeAt(0) - 65 < 13 ? 'end' : 'start'"
                >
                  {{ ch }}
                </text>
              </g>
            </svg>
            <div class="plug-read mono">
              <template v-if="plugPass.length">
                {{ plugPass[0] }} ⇄ {{ plugPass[1] }}：这个字母在进入转子之前被换掉了
              </template>
              <template v-else>
                当前字母没有插线，原样进入转子；左侧列是 A–M，右侧是 N–Z
              </template>
            </div>
          </div>

          <div v-else class="static-note">
            <div class="big">{{ activeLayer?.title }}</div>
            <p>{{ layerNote }}</p>
          </div>

          <div v-if="layerNote" class="layer-note">{{ layerNote }}</div>
        </div>

        <div v-if="trace.steps?.length" class="card">
          <div class="card-title">
            静态信号剖面
            <span class="mono trace-head">{{ trace.input }} → {{ trace.output }}</span>
          </div>
          <p class="trace-sub">
            这是一张静止状态的剖面：只把此刻的线路走一遍，转子不步进。真实按键时右转子会先转一格，所以同一配置下密码机给的字母可能不同——差别正是那一格造成的。
          </p>
          <table class="data">
            <thead>
              <tr>
                <th style="width: 40px">#</th>
                <th style="width: 110px">层</th>
                <th style="width: 90px">方向</th>
                <th style="width: 90px">输入 → 输出</th>
                <th>说明</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="(s, i) in trace.steps"
                :key="i"
                :class="{ hot: s.layer === activeId }"
              >
                <td class="mono dim">{{ i + 1 }}</td>
                <td>
                  {{
                    data.layers.find((l) => l.id === s.layer)?.title || s.layer
                  }}
                </td>
                <td class="dim">{{ dirLabel(s.direction) }}</td>
                <td class="mono">
                  {{ s.input }} → <b class="out">{{ s.output }}</b>
                </td>
                <td class="dim">{{ s.note }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.page-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 18px;
}

.hint {
  margin-left: auto;
  font-size: 11px;
  color: var(--text-faint);
  text-transform: none;
  letter-spacing: 0;
}

.side {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.main {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.cfg {
  display: flex;
  flex-direction: column;
  gap: 6px;
  font-size: 12.5px;
}

.cfg div {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  padding-bottom: 5px;
  border-bottom: 1px dashed var(--line-soft);
}

.cfg span {
  color: var(--text-faint);
}

.cfg b {
  color: var(--amber);
  font-weight: 600;
}

.tip {
  margin: 12px 0 0;
  font-size: 11.5px;
  color: var(--text-faint);
  line-height: 1.6;
}

.alpha-grid {
  display: grid;
  grid-template-columns: repeat(7, 1fr);
  gap: 4px;
}

.alpha {
  padding: 5px 0;
  font-family: var(--mono);
  font-size: 11.5px;
  border-radius: 5px;
  background: #131a20;
}

.alpha.on {
  background: rgba(210, 162, 76, 0.18);
  border-color: var(--brass);
  color: var(--amber);
}

.trace-out {
  margin-top: 10px;
  text-align: center;
  font-size: 14px;
  color: var(--text-dim);
  letter-spacing: 1px;
}

.trace-out b {
  color: var(--amber);
  font-size: 17px;
}

.static-note {
  padding: 22px 8px;
  text-align: center;
}

.static-note .big {
  font-size: 20px;
  color: var(--text);
  margin-bottom: 8px;
}

.static-note p {
  max-width: 460px;
  margin: 0 auto;
  font-size: 13px;
}

.layer-note {
  margin-top: 14px;
  padding: 11px 14px;
  border-left: 3px solid var(--brass-soft);
  background: rgba(210, 162, 76, 0.06);
  border-radius: 0 7px 7px 0;
  font-size: 12.5px;
  color: var(--text-dim);
  line-height: 1.7;
}

.plug-wrap {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}

.plug-svg {
  width: 100%;
  max-width: 300px;
}

.plug-line {
  fill: none;
  stroke: var(--brass-soft);
  stroke-width: 1.2;
  opacity: 0.55;
}

.plug-line.on {
  stroke: var(--amber);
  stroke-width: 2.2;
  opacity: 1;
  filter: drop-shadow(0 0 4px rgba(255, 200, 97, 0.7));
}

.jack {
  fill: #3a4753;
}

.jack.on {
  fill: var(--amber);
}

.jack-lbl {
  font-family: var(--mono);
  font-size: 7.5px;
  fill: var(--text-faint);
}

.jack-lbl.on {
  fill: var(--amber);
}

.plug-read {
  font-size: 11.5px;
  color: var(--text-dim);
  text-align: center;
  padding: 7px 12px;
  background: #131a20;
  border-radius: 7px;
  border: 1px solid var(--line-soft);
}

.trace-head {
  margin-left: auto;
  color: var(--amber);
  font-size: 12px;
  text-transform: none;
  letter-spacing: 0;
}

.trace-sub {
  margin: -8px 0 12px;
  font-size: 11.5px;
  line-height: 1.65;
  color: var(--text-faint);
}

tr.hot td {
  background: rgba(210, 162, 76, 0.07);
}

.dim {
  color: var(--text-faint);
}

.out {
  color: var(--amber);
}
</style>
