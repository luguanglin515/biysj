<script setup>
import { computed, onMounted, ref } from 'vue'
import { useEnigmaStore } from '../stores/enigma'
import api from '../api'
import Enigma3D from '../components/Enigma3D.vue'
import PartInspector from '../components/PartInspector.vue'

const store = useEnigmaStore()
const stageRef = ref(null)

const mode = ref(3)
const rotors = ref(['I', 'II', 'III'])
const positions = ref(['A', 'A', 'A'])
const initial = ref(['A', 'A', 'A'])
const reflector = ref('B')
const plugboard = ref('')
const autoRotate = ref(false)
const showConfig = ref(false)
const inspecting = ref(null)
const busy = ref(false)
const trace = ref(null)
const activeSeg = ref(-1)
const plain = ref('')
const cipher = ref('')
const lastOut = ref('')
const wiringMap = ref({})
const coverOpen = ref(false)

const stdRotors = computed(() => store.rotorMeta.filter((r) => !r.greek).map((r) => r.name))
const greekRotors = computed(() => store.rotorMeta.filter((r) => r.greek).map((r) => r.name))
const thinReflectors = computed(() =>
  store.reflectorMeta.filter((r) => r.thin).map((r) => r.name),
)
const stdReflectors = computed(() =>
  store.reflectorMeta.filter((r) => !r.thin).map((r) => r.name),
)
const reflectorOptions = computed(() =>
  mode.value === 4 ? thinReflectors.value : stdReflectors.value,
)
const rotorChoices = computed(() =>
  rotors.value.map((_, i) => (i === 0 && mode.value === 4 ? greekRotors.value : stdRotors.value)),
)
const rings = computed(() => rotors.value.map(() => 'A'))

const config = computed(() => ({
  rotors: [...rotors.value],
  positions: [...positions.value],
  rings: rings.value,
  reflector: reflector.value,
  plugboard: plugboard.value,
}))

const segments = computed(() => trace.value?.path || [])

const DIR_CN = { in: '进入', forward: '正向', reflect: '折返', backward: '回程', out: '输出', lamp: '点灯' }
const slotCN = (s) =>
  ({ left: '左', middle: '中', 'middle-inner': '中左', 'middle-outer': '中右', right: '右' }[s] || '')

const partList = computed(() => [
  { id: 'keyboard', kind: 'keyboard', kindLabel: '输入部件', title: '键盘', subtitle: '26 个按键，按下即闭合一条电路' },
  { id: 'lampboard', kind: 'lampboard', kindLabel: '输出部件', title: '灯板', subtitle: '26 盏灯，一次只亮一盏' },
  { id: 'plugboard', kind: 'plugboard', kindLabel: '替换层', title: '插线板', subtitle: '字母两两交换，去程回程各一次' },
  ...rotors.value.map((name, i) => ({
    id: `rotor-${i}`,
    kind: 'rotor',
    index: i,
    rotorName: name,
    kindLabel: '核心部件',
    title: `转子 ${name}`,
    subtitle: `窗口 ${positions.value[i] || 'A'} · 接线芯 + 字母环 + 缺口环`,
  })),
  {
    id: 'reflector',
    kind: 'reflector',
    kindLabel: '折返部件',
    title: `反射器 ${reflector.value}`,
    subtitle: '13 组固定配对，信号在此原路返回',
  },
  { id: 'cover', kind: 'cover', kindLabel: '结构件', title: '外壳盖板', subtitle: '拆下后才能更换转子' },
])

function switchMode(next) {
  if (mode.value === next) return
  mode.value = next
  if (next === 4) {
    rotors.value = [greekRotors.value[0] || 'Beta', 'I', 'II', 'III']
    positions.value = ['A', 'A', 'A', 'A']
    initial.value = ['A', 'A', 'A', 'A']
    reflector.value = thinReflectors.value[0] || 'B-Thin'
  } else {
    rotors.value = ['I', 'II', 'III']
    positions.value = ['A', 'A', 'A']
    initial.value = ['A', 'A', 'A']
    reflector.value = stdReflectors.value[0] || 'B'
  }
  resetRun()
}

function setPosition(i, e) {
  const v = (e.target.value || '').toUpperCase().replace(/[^A-Z]/g, '').slice(-1)
  if (v) positions.value[i] = v
  e.target.value = positions.value[i]
}

function resetRun() {
  trace.value = null
  activeSeg.value = -1
  plain.value = ''
  cipher.value = ''
  lastOut.value = ''
}

function resetMachine() {
  positions.value = [...initial.value]
  resetRun()
}

async function press(letter) {
  if (busy.value) return
  busy.value = true
  try {
    const res = await api.traceOne(config.value, letter)
    trace.value = res
    positions.value = [...res.positions_after]
    plain.value += letter
    cipher.value += res.output
    if (plain.value.length > 30) {
      plain.value = plain.value.slice(-30)
      cipher.value = cipher.value.slice(-30)
    }
  } catch (e) {
    store.notify(e.message, 'error')
  } finally {
    busy.value = false
  }
}

function onInspect(id) {
  const p = partList.value.find((x) => x.id === id)
  if (p) inspecting.value = p
}

function explodeAll() {
  stageRef.value?.explodeAll?.()
}

function collapseAll() {
  stageRef.value?.collapseAll?.()
}

function fitView() {
  stageRef.value?.fitView?.()
}

onMounted(async () => {
  if (!store.rotorMeta.length) {
    try {
      await store.loadMeta()
    } catch (e) {
      store.notify('后端未启动，无法读取转子数据', 'error')
    }
  }
  try {
    const idx = await api.rotorIndex()
    wiringMap.value = Object.fromEntries(idx.rotors.map((r) => [r.name, r.wiring]))
  } catch (e) {
    /* 线束画不出来不影响主流程 */
  }
})
</script>

<template>
  <div class="lab">
    <Enigma3D
      ref="stageRef"
      :rotors="rotors"
      :positions="positions"
      :reflector="reflector"
      :path-data="trace"
      :auto-rotate="autoRotate"
      :wiring="wiringMap"
      @key="press"
      @cover="(v) => (coverOpen = v)"
      @segment="(i) => (activeSeg = i)"
      @done="(o) => (lastOut = o)"
      @inspect="onInspect"
    />

    <!-- 左上：标题与操作指引 -->
    <div class="hud tl">
      <h1>3D 实验室</h1>
      <p class="hint">
        <span><b>点盖子</b>掀开 / 盖上</span>
        <span><b>拖动部件</b>拆下来</span>
        <span><b>单击部件</b>看内部原理</span>
        <span><b>敲字母键</b>看电流走向</span>
        <span>每次按键的走线都会保留（最多 8 条，越新越粗）</span>
      </p>
    </div>

    <!-- 右上：操作 -->
    <div class="hud tr">
      <button class="sm" @click="stageRef?.toggleCover?.()">
        {{ coverOpen ? '盖上盖子' : '掀开盖子' }}
      </button>
      <button class="sm" @click="explodeAll">全部拆开</button>
      <button class="sm" @click="collapseAll">合拢</button>
      <button class="sm" @click="autoRotate = !autoRotate">
        {{ autoRotate ? '停止环绕' : '自动环绕' }}
      </button>
      <button class="sm" @click="fitView">视角复位</button>
      <button class="sm primary" @click="showConfig = !showConfig">
        {{ showConfig ? '收起配置' : '机器配置' }}
      </button>
    </div>

    <!-- 配置抽屉 -->
    <div v-if="showConfig" class="hud drawer">
      <div class="group">
        <div class="group-label">机型</div>
        <div class="row">
          <button class="chip" :class="{ on: mode === 3 }" @click="switchMode(3)">三转子</button>
          <button class="chip" :class="{ on: mode === 4 }" @click="switchMode(4)">四转子 M4</button>
        </div>
      </div>

      <div class="group">
        <div class="group-label">转子（左 → 右）与窗口字母</div>
        <div class="slot-list">
          <div v-for="(_, i) in rotors" :key="'r' + i" class="slot">
            <span class="slot-idx">{{ i + 1 }}</span>
            <select v-model="rotors[i]">
              <option v-for="r in rotorChoices[i]" :key="r + i" :value="r">{{ r }}</option>
            </select>
            <input
              type="text"
              maxlength="1"
              class="pos"
              :value="positions[i]"
              @change="setPosition(i, $event)"
            />
          </div>
        </div>
      </div>

      <div class="group">
        <div class="group-label">反射器</div>
        <div class="row">
          <button
            v-for="r in reflectorOptions"
            :key="r"
            class="chip"
            :class="{ on: reflector === r }"
            @click="reflector = r"
          >{{ r }}</button>
        </div>
      </div>

      <div class="group">
        <div class="group-label">插线板</div>
        <input v-model="plugboard" placeholder="例如 AM FI NV" style="width: 100%" />
      </div>

      <div class="row">
        <button class="sm" @click="resetMachine">机器复位</button>
        <span class="dim mono">{{ rotors.join('-') }} · {{ reflector }}</span>
      </div>
    </div>

    <!-- 右侧：本次信号路径 -->
    <div v-if="segments.length && !showConfig" class="hud seg-panel">
      <div class="seg-head">
        <span>信号路径 {{ segments.length }} 段</span>
        <b class="mono amber">{{ trace.input }} → {{ trace.output }}</b>
      </div>
      <div class="seg-list">
        <div
          v-for="(s, i) in segments"
          :key="i"
          class="seg"
          :class="{ active: activeSeg === i }"
        >
          <span class="seg-idx mono">{{ i + 1 }}</span>
          <div class="seg-body">
            <div class="seg-name">
              {{ s.label }}<span v-if="s.slot" class="seg-slot">{{ slotCN(s.slot) }}</span>
              <span class="seg-dir">{{ DIR_CN[s.direction] || s.direction }}</span>
            </div>
            <div class="seg-io mono">
              {{ s.input }} <span class="faint">→</span> <span class="amber">{{ s.output }}</span>
            </div>
          </div>
        </div>
      </div>
      <div v-if="trace.step" class="step mono">
        步进 {{ trace.step.before.join('') }} → {{ trace.step.after.join('') }}
        <span class="faint">{{ trace.step.reason }}</span>
      </div>
    </div>

    <!-- 左下：输入 / 输出 -->
    <div class="hud bl">
      <div class="io"><span>输入</span><b class="mono">{{ plain || '—' }}</b></div>
      <div class="io"><span>输出</span><b class="mono amber">{{ cipher || '—' }}</b></div>
      <div class="io dim">按下 3D 键盘或直接敲字母键</div>
    </div>

    <!-- 底部：部件入口 -->
    <div class="hud parts">
      <button
        v-for="p in partList"
        :key="p.id"
        class="part-chip"
        @click="onInspect(p.id)"
      >
        {{ p.title }}
        <span class="arrow">›</span>
      </button>
    </div>

    <PartInspector
      v-if="inspecting"
      :part="inspecting"
      :config="config"
      @close="inspecting = null"
    />
  </div>
</template>

<style scoped>
.lab {
  position: relative;
  height: calc(100vh - 62px);
  overflow: hidden;
  background: #090d10;
}

.hud {
  position: absolute;
  z-index: 10;
  pointer-events: none;
}

.hud > * {
  pointer-events: auto;
}

/* 左上 */
.tl {
  top: 18px;
  left: 22px;
  max-width: 480px;
}

.tl h1 {
  font-size: 19px;
  margin: 0 0 6px;
  letter-spacing: 0.4px;
}

.hint {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 14px;
  font-size: 11.5px;
  color: var(--text-faint);
  margin: 0;
}

.hint b {
  color: var(--text-dim);
  font-weight: 600;
}

/* 右上 */
.tr {
  top: 16px;
  right: 20px;
  display: flex;
  gap: 7px;
  flex-wrap: wrap;
  justify-content: flex-end;
  max-width: 460px;
}

/* 配置抽屉 */
.drawer {
  top: 58px;
  right: 20px;
  width: 292px;
  padding: 14px;
  background: rgba(20, 26, 32, 0.94);
  border: 1px solid var(--line);
  border-radius: 11px;
  box-shadow: 0 16px 44px rgba(0, 0, 0, 0.55);
  backdrop-filter: blur(10px);
  animation: fadeDown 0.18s ease both;
}

@keyframes fadeDown {
  from {
    opacity: 0;
    transform: translateY(-6px);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

.group {
  margin-bottom: 12px;
}

.group-label {
  font-size: 10.5px;
  color: var(--text-faint);
  letter-spacing: 0.6px;
  margin-bottom: 6px;
}

.chip {
  flex: 1;
  min-width: 64px;
  padding: 5px 0;
  font-family: var(--mono);
  font-size: 12px;
  background: #131a20;
}

.chip.on {
  background: rgba(210, 162, 76, 0.16);
  border-color: var(--brass);
  color: var(--amber);
  font-weight: 700;
}

.slot-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.slot {
  display: flex;
  align-items: center;
  gap: 6px;
}

.slot-idx {
  width: 14px;
  font-size: 11px;
  color: var(--text-faint);
  font-family: var(--mono);
}

.slot select {
  flex: 1;
  min-width: 0;
  padding: 6px 8px;
}

.slot .pos {
  width: 36px;
  text-align: center;
  font-family: var(--mono);
  font-weight: 700;
  color: var(--amber);
  padding: 6px 0;
}

/* 右侧路径 */
.seg-panel {
  top: 74px;
  right: 20px;
  width: 250px;
  max-height: calc(100vh - 260px);
  display: flex;
  flex-direction: column;
  padding: 12px;
  background: rgba(18, 24, 30, 0.9);
  border: 1px solid var(--line);
  border-radius: 11px;
  backdrop-filter: blur(10px);
  box-shadow: 0 14px 40px rgba(0, 0, 0, 0.5);
}

.seg-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 11px;
  color: var(--text-faint);
  letter-spacing: 0.5px;
  padding-bottom: 8px;
  border-bottom: 1px solid var(--line-soft);
}

.seg-list {
  overflow-y: auto;
  padding: 6px 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.seg {
  display: flex;
  gap: 7px;
  padding: 4px 6px;
  border-radius: 6px;
  border: 1px solid transparent;
}

.seg.active {
  background: rgba(210, 162, 76, 0.13);
  border-color: rgba(210, 162, 76, 0.4);
}

.seg-idx {
  width: 13px;
  font-size: 10px;
  color: var(--text-faint);
  padding-top: 2px;
}

.seg-body {
  flex: 1;
  min-width: 0;
}

.seg-name {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
}

.seg-slot {
  font-size: 9.5px;
  color: var(--amber);
  border: 1px solid rgba(210, 162, 76, 0.35);
  border-radius: 4px;
  padding: 0 3px;
}

.seg-dir {
  margin-left: auto;
  font-size: 10px;
  color: var(--text-faint);
}

.seg-io {
  font-size: 11px;
  color: var(--text-dim);
}

.step {
  margin-top: 6px;
  padding-top: 8px;
  border-top: 1px solid var(--line-soft);
  font-size: 10.5px;
  color: var(--text-dim);
  display: flex;
  flex-direction: column;
  gap: 2px;
}

/* 左下 */
.bl {
  left: 22px;
  bottom: 76px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  font-size: 12px;
  max-width: 340px;
}

.io {
  display: flex;
  gap: 8px;
  align-items: baseline;
  color: var(--text-dim);
  line-height: 1.5;
  word-break: break-all;
}

.io span {
  flex-shrink: 0;
  font-size: 10.5px;
  color: var(--text-faint);
  width: 24px;
}

.io b {
  letter-spacing: 1.6px;
  color: var(--text);
}

.io.dim {
  font-size: 11px;
  color: var(--text-faint);
}

/* 底部部件入口 */
.parts {
  left: 50%;
  bottom: 20px;
  transform: translateX(-50%);
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
  justify-content: center;
  max-width: min(980px, calc(100vw - 48px));
  padding: 7px 9px;
  border-radius: 12px;
  background: rgba(16, 21, 27, 0.82);
  border: 1px solid var(--line);
  backdrop-filter: blur(10px);
  box-shadow: 0 12px 34px rgba(0, 0, 0, 0.5);
}

.part-chip {
  padding: 6px 11px;
  font-size: 12px;
  border-radius: 8px;
  background: transparent;
  border-color: transparent;
  color: var(--text-dim);
}

.part-chip:hover {
  background: rgba(210, 162, 76, 0.12);
  border-color: rgba(210, 162, 76, 0.35);
  color: var(--amber);
}

.part-chip .arrow {
  margin-left: 3px;
  color: var(--text-faint);
}

.amber {
  color: var(--amber);
}

.faint {
  color: var(--text-faint);
}

.dim {
  color: var(--text-faint);
}

@media (max-width: 1180px) {
  .seg-panel {
    width: 210px;
  }

  .bl {
    bottom: 96px;
  }
}

@media (max-width: 900px) {
  .seg-panel {
    display: none;
  }

  .tl {
    max-width: 60vw;
  }

  .tl .hint {
    display: none;
  }
}
</style>
