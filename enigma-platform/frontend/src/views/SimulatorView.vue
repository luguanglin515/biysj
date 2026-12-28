<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import api from '../api'
import { useEnigmaStore } from '../stores/enigma'
import PlugboardEditor from '../components/PlugboardEditor.vue'
import XRayView from '../components/XRayView.vue'

const store = useEnigmaStore()
const frame = ref(null)
const ready = ref(false)
const tab = ref('control')

// 机器设置
const model = ref('M3')
const rotorL = ref('I')
const rotorM = ref('II')
const rotorR = ref('III')
const greek = ref('BETA')
const reflector = ref('B')
const rings = ref('AAA')
const positions = ref('AAA')
const plugs = ref('')

// 报文与状态
const message = ref('THE WEATHER REPORT FOR TODAY SHOWS HEAVY RAIN')
const state = ref({ text: '', out: '', k: 0, windows: [], error: '' })

let timer = null

const rotorOptions = computed(() =>
  model.value === 'M4'
    ? ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII']
    : ['I', 'II', 'III', 'IV', 'V'],
)
const reflectorOptions = computed(() =>
  model.value === 'M4'
    ? [
        { value: 'BTHIN', label: 'B · 薄反射器' },
        { value: 'CTHIN', label: 'C · 薄反射器' },
      ]
    : [
        { value: 'A', label: 'A' },
        { value: 'B', label: 'B' },
        { value: 'C', label: 'C' },
      ],
)
const rotorNames = computed(() => (model.value === 'M4' ? [greek.value, rotorL.value, rotorM.value, rotorR.value] : [rotorL.value, rotorM.value, rotorR.value]))

const outText = computed(() => group(state.value.out || ''))
const progress = computed(() => (state.value.text ? `${state.value.k} / ${state.value.text.length}` : '0 / 0'))

function group(text) {
  return (text.match(/.{1,5}/g) || []).join(' ')
}

// ---------- 插线板编辑器 ----------
const plugModel = ref({})

function onPlugEdit(value) {
  plugModel.value = value
  const seen = new Set()
  const pairs = []
  for (const [a, b] of Object.entries(value)) {
    if (seen.has(a) || seen.has(b)) continue
    seen.add(a)
    seen.add(b)
    pairs.push(a + b)
  }
  plugs.value = pairs.join(' ')
  applyConfig()
}

function onPlugsInput() {
  const model = {}
  for (const token of (plugs.value || '').toUpperCase().split(/[\s,]+/)) {
    if (token.length === 2) {
      model[token[0]] = token[1]
      model[token[1]] = token[0]
    }
  }
  plugModel.value = model
  applyConfig()
}

// ---------- X-Ray 接线图 ----------
const xrayPick = ref('I')
const xrayWiring = computed(() => {
  const meta = (store.rotorMeta || []).find((r) => r.name === xrayPick.value)
  return meta ? meta.wiring : ''
})
const xrayIndex = computed(() => rotorNames.value.indexOf(xrayPick.value))
const xrayPos = computed(() => (positions.value || 'A')[Math.max(0, xrayIndex.value)] || 'A')
const xrayRing = computed(() => (rings.value || 'A')[Math.max(0, xrayIndex.value)] || 'A')

function api3d() {
  const win = frame.value?.contentWindow
  return win && win.__enigmaEmbed ? win.__enigmaEmbed : null
}

function readState() {
  const a = api3d()
  if (a) state.value = a.state()
}

function config() {
  return {
    rotors: [...rotorNames.value],
    reflector: reflector.value,
    rings: (rings.value || 'AAA').toUpperCase(),
    pos: (positions.value || 'AAA').toUpperCase(),
    plugs: plugs.value.trim().toUpperCase(),
  }
}

function applyConfig() {
  const a = api3d()
  if (!a) return
  a.apply(config())
  state.value = a.message(message.value)
}

async function run() {
  const a = api3d()
  if (!a) {
    store.notify('3D 场景还在载入，请稍等', 'error')
    return
  }
  applyConfig()
  if (state.value.error) {
    store.notify(state.value.error, 'error')
    return
  }
  rotorNames.value.forEach((r) => store.trackRotor(r))
  api.unlock('first_message').catch(() => {})
  api.unlock('rotor_master').catch(() => {})
}

function clearText() {
  message.value = ''
  const a = api3d()
  if (a) state.value = a.message('')
}

function stepBy(d) {
  api3d()?.step(d)
  readState()
}

function play() {
  api3d()?.play()
}

function backToStart() {
  api3d()?.show(0)
  readState()
}

function onModelChange() {
  reflector.value = model.value === 'M4' ? 'BTHIN' : 'B'
  if (model.value === 'M4' && rotorL.value === rotorM.value) rotorM.value = 'II'
  applyConfig()
}

onMounted(() => {
  timer = setInterval(readState, 400)
})

onBeforeUnmount(() => {
  if (timer) clearInterval(timer)
})

function onFrameLoad() {
  ready.value = true
  applyConfig()
}
</script>

<template>
  <div class="sim">
    <div class="stage">
      <iframe
        ref="frame"
        class="frame"
        src="/enigma/index.html?embed=1"
        title="3D 恩尼格玛密码机"
        allow="fullscreen"
        @load="onFrameLoad"
      />
      <div v-if="!ready" class="loading">3D 场景载入中…</div>
    </div>

    <aside class="panel">
      <div class="tabs">
        <button :class="{ on: tab === 'control' }" @click="tab = 'control'">控制</button>
        <button :class="{ on: tab === 'plugs' }" @click="tab = 'plugs'">插线板</button>
        <button :class="{ on: tab === 'xray' }" @click="tab = 'xray'">接线图</button>
      </div>

      <template v-if="tab === 'control'">
      <div class="card">
        <div class="card-title">机器设置</div>

        <label class="field">
          <span>型号</span>
          <select v-model="model" @change="onModelChange">
            <option value="M3">恩尼格玛 I / M3 · 三转子</option>
            <option value="M4">海军 M4 · 四转子</option>
          </select>
        </label>

        <label v-if="model === 'M4'" class="field">
          <span>固定转子（最左）</span>
          <select v-model="greek" @change="applyConfig">
            <option value="BETA">Beta</option>
            <option value="GAMMA">Gamma</option>
          </select>
        </label>

        <div class="field">
          <span>步进转子 · 左 → 右</span>
          <div class="three">
            <select v-model="rotorL" @change="applyConfig">
              <option v-for="r in rotorOptions" :key="'l' + r" :value="r">{{ r }}</option>
            </select>
            <select v-model="rotorM" @change="applyConfig">
              <option v-for="r in rotorOptions" :key="'m' + r" :value="r">{{ r }}</option>
            </select>
            <select v-model="rotorR" @change="applyConfig">
              <option v-for="r in rotorOptions" :key="'r' + r" :value="r">{{ r }}</option>
            </select>
          </div>
        </div>

        <label class="field">
          <span>反射器</span>
          <select v-model="reflector" @change="applyConfig">
            <option v-for="o in reflectorOptions" :key="o.value" :value="o.value">{{ o.label }}</option>
          </select>
        </label>

        <div class="two">
          <label class="field">
            <span>环设置</span>
            <input v-model="rings" maxlength="4" class="mono" style="text-align: center; letter-spacing: 2px" @change="applyConfig" />
          </label>
          <label class="field">
            <span>起始窗口</span>
            <input v-model="positions" maxlength="4" class="mono" style="text-align: center; letter-spacing: 2px" @change="applyConfig" />
          </label>
        </div>

        <label class="field">
          <span>插线板（如 AM FI，可留空）</span>
          <input v-model="plugs" class="mono" placeholder="AM FI" @change="onPlugsInput" />
        </label>
      </div>

      <div class="card">
        <div class="card-title">报文台</div>
        <label class="field">
          <span>输入</span>
          <textarea v-model="message" rows="3" class="mono" />
        </label>
        <div class="row" style="margin: 10px 0">
          <button class="primary" @click="run">转换 / 运行</button>
          <button class="ghost sm" @click="clearText">清空</button>
        </div>

        <div class="out mono">{{ outText || '—' }}</div>

        <div class="meta">
          <span>窗口位置 <b class="mono">{{ (state.windows || []).join(' ') || '—' }}</b></span>
          <span>进度 <b class="mono">{{ progress }}</b></span>
        </div>

        <div class="row" style="margin-top: 8px">
          <button class="ghost sm" @click="backToStart">回到开头</button>
          <button class="ghost sm" @click="stepBy(-1)">‹ 上一步</button>
          <button class="ghost sm" @click="stepBy(1)">下一步 ›</button>
          <button class="primary sm" @click="play">播放</button>
        </div>

        <p v-if="state.error" class="err">{{ state.error }}</p>
      </div>
      </template>

      <div v-else-if="tab === 'plugs'" class="card">
        <div class="card-title">插线板编辑器</div>
        <p class="tip" style="margin: 0 0 8px">把左边字母拖到右边字母上建立连线，点连线可删除；改动立即同步到 3D 机器。</p>
        <PlugboardEditor :model-value="plugModel" @update:model-value="onPlugEdit" />
        <div class="meta">
          <span>当前插线 <b class="mono">{{ plugs || '无' }}</b></span>
        </div>
      </div>

      <div v-else class="card">
        <div class="card-title">X-Ray 转子接线</div>
        <label class="field" style="margin-bottom: 8px">
          <span>查看哪只转子</span>
          <select v-model="xrayPick">
            <option v-for="r in rotorNames" :key="'x' + r" :value="r">{{ r }}</option>
          </select>
        </label>
        <div class="xray">
          <XRayView
            :rotor-name="xrayPick"
            :wiring="xrayWiring"
            :position="xrayPos"
            :ring="xrayRing"
          />
        </div>
        <p class="tip" style="margin: 8px 0 0">
          26 根接线全部画出，金色那一根是当前窗口字母真正经过的线路；高位图按环设置与窗口位置做了旋转。
        </p>
      </div>

      <p class="tip">
        3D 机器可直接用键盘打字，鼠标拖动环视、滚轮缩放；上面板与它共用同一套引擎。
        机械结构与渲染来自 neoneye/vibe-coding-lab（MIT）。
      </p>
    </aside>
  </div>
</template>

<style scoped>
.sim {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 372px;
  height: calc(100vh - 62px);
}

.stage {
  position: relative;
  background: #0b0d10;
  overflow: hidden;
}

.frame {
  display: block;
  width: 100%;
  height: 100%;
  border: 0;
}

.loading {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  color: var(--text-faint);
  font-size: 13px;
  background: #0b0d10;
}

.panel {
  padding: 14px 14px 24px;
  overflow-y: auto;
  border-left: 1px solid var(--line);
  background: var(--bg-soft);
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.three {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 6px;
}

.tabs {
  display: flex;
  gap: 6px;
}

.tabs button {
  flex: 1;
  padding: 7px 0;
  border-radius: 8px;
  border: 1px solid var(--line);
  background: var(--panel);
  color: var(--text-dim);
  font-size: 12.5px;
  cursor: pointer;
}

.tabs button.on {
  border-color: var(--brass);
  background: rgba(210, 162, 76, 0.1);
  color: var(--amber);
  font-weight: 600;
}

.xray {
  overflow-x: auto;
}

.two {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.out {
  margin-top: 4px;
  padding: 10px 12px;
  min-height: 54px;
  border-radius: 8px;
  background: #0f1418;
  border: 1px solid var(--line-soft);
  color: var(--amber);
  font-size: 13px;
  letter-spacing: 2px;
  word-break: break-all;
  line-height: 1.8;
}

.meta {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  margin-top: 10px;
  font-size: 11.5px;
  color: var(--text-faint);
}

.meta b {
  color: var(--text-dim);
}

.err {
  margin: 10px 0 0;
  font-size: 12px;
  color: #f87171;
}

.tip {
  margin: 0;
  font-size: 11px;
  color: var(--text-faint);
  line-height: 1.8;
}

@media (max-width: 1024px) {
  .sim {
    grid-template-columns: minmax(0, 1fr);
    height: auto;
  }

  .stage {
    height: 56vh;
  }

  .panel {
    border-left: 0;
    border-top: 1px solid var(--line);
  }
}
</style>
