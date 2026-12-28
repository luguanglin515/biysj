<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import api from '../api'
import { useEnigmaStore } from '../stores/enigma'

const store = useEnigmaStore()
const frame = ref(null)
const ready = ref(false)

// 四转子：最左希腊转子（无缺口、不步进）+ 三只步进转子 + 薄反射器
const greek = ref('Beta')
const rotorL = ref('I')
const rotorM = ref('II')
const rotorR = ref('III')
const positions = ref('AAAA')
const rings = ref('AAAA')
const reflector = ref('B-Thin')
const plugs = ref('')

const text = ref('THEWEATHERREPORTFORTHENORTHSECTOR')
const message = ref('')
const state = ref({ text: '', out: '', windows: [], error: '' })
const check = ref(null)

let timer = null

const greekOptions = computed(() => store.rotorMeta.filter((r) => r.greek).map((r) => r.name))
const steppingOptions = computed(() => store.rotorMeta.filter((r) => !r.greek).map((r) => r.name))
const reflectorOptions = computed(() => store.reflectorMeta.filter((r) => r.thin))

const outText = computed(() => group(state.value.out || ''))
const windowsText = computed(() => (state.value.windows || []).join(' ') || '—')

function group(s) {
  return (s.match(/.{1,5}/g) || []).join(' ')
}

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
    rotors: [greek.value.toUpperCase(), rotorL.value, rotorM.value, rotorR.value],
    reflector: reflector.value === 'C-Thin' ? 'CTHIN' : 'BTHIN',
    rings: (rings.value || 'AAAA').toUpperCase(),
    pos: (positions.value || 'AAAA').toUpperCase(),
    plugs: plugs.value.trim().toUpperCase(),
  }
}

function applyConfig() {
  const a = api3d()
  if (!a) return
  a.apply(config())
  state.value = a.message(message.value)
}

function run() {
  const a = api3d()
  if (!a) {
    store.notify('3D 场景还在载入，请稍等', 'error')
    return
  }
  message.value = text.value
  applyConfig()
  if (state.value.error) {
    store.notify(state.value.error, 'error')
    return
  }
  ;[greek.value, rotorL.value, rotorM.value, rotorR.value].forEach((r) => store.trackRotor(r))
  api.unlock('first_message').catch(() => {})
  check.value = null
}

// 连续按 30 次键，验证希腊转子不参与步进
function verifyGreekFixed() {
  const a = api3d()
  if (!a) return
  a.apply(config())
  const start = a.message('').windows[0]
  const after = a.message('A'.repeat(30))
  message.value = 'A'.repeat(30)
  state.value = after
  check.value = {
    before: start,
    after: after.windows[0],
    stepping: after.windows.slice(1).join(' '),
    stable: start === after.windows[0],
    out: after.out,
  }
}

function reset() {
  greek.value = 'Beta'
  rotorL.value = 'I'
  rotorM.value = 'II'
  rotorR.value = 'III'
  positions.value = 'AAAA'
  rings.value = 'AAAA'
  reflector.value = 'B-Thin'
  plugs.value = ''
  message.value = text.value
  check.value = null
  applyConfig()
}

function onFrameLoad() {
  ready.value = true
  applyConfig()
}

onMounted(() => {
  timer = setInterval(readState, 500)
  if (!store.rotorMeta.length) {
    store.loadMeta().catch(() => store.notify('后端未启动，无法读取转子数据', 'error'))
  }
})

onBeforeUnmount(() => {
  if (timer) clearInterval(timer)
})
</script>

<template>
  <div class="m4">
    <div class="stage">
      <iframe
        ref="frame"
        class="frame"
        src="/enigma/index.html?embed=1"
        title="3D 四转子 M4"
        allow="fullscreen"
        @load="onFrameLoad"
      />
      <div v-if="!ready" class="loading">3D 场景载入中…</div>
    </div>

    <aside class="panel">
      <div class="card">
        <div class="card-title">M4 配置</div>

        <label class="field">
          <span>希腊转子（最左，永不步进）</span>
          <select v-model="greek" @change="applyConfig">
            <option v-for="r in greekOptions" :key="r" :value="r">{{ r }}</option>
          </select>
        </label>

        <div class="field">
          <span>步进转子 · 左 → 右</span>
          <div class="three">
            <select v-model="rotorL" @change="applyConfig">
              <option v-for="r in steppingOptions" :key="'l' + r" :value="r">{{ r }}</option>
            </select>
            <select v-model="rotorM" @change="applyConfig">
              <option v-for="r in steppingOptions" :key="'m' + r" :value="r">{{ r }}</option>
            </select>
            <select v-model="rotorR" @change="applyConfig">
              <option v-for="r in steppingOptions" :key="'r' + r" :value="r">{{ r }}</option>
            </select>
          </div>
        </div>

        <div class="two">
          <label class="field">
            <span>起始窗口（四只）</span>
            <input v-model="positions" maxlength="4" class="mono" style="text-align: center; letter-spacing: 3px" @change="applyConfig" />
          </label>
          <label class="field">
            <span>环设置（四只）</span>
            <input v-model="rings" maxlength="4" class="mono" style="text-align: center; letter-spacing: 3px" @change="applyConfig" />
          </label>
        </div>

        <div class="field">
          <span>反射器（薄型）</span>
          <div class="row">
            <button
              v-for="r in reflectorOptions"
              :key="r.name"
              class="chip"
              :class="{ on: reflector === r.name }"
              @click="reflector = r.name; applyConfig()"
            >{{ r.name }}</button>
          </div>
        </div>

        <label class="field">
          <span>插线板（如 AM FI）</span>
          <input v-model="plugs" class="mono" placeholder="AM FI" @change="applyConfig" />
        </label>
      </div>

      <div class="card">
        <div class="card-title">加解密</div>
        <label class="field">
          <span>输入</span>
          <textarea v-model="text" rows="3" class="mono" />
        </label>
        <div class="row" style="margin: 10px 0">
          <button class="primary" @click="run">执行</button>
          <button class="ghost sm" @click="reset">重置</button>
        </div>

        <div class="out mono">{{ outText || '—' }}</div>

        <div class="meta">
          <span>窗口（四只）<b class="mono">{{ windowsText }}</b></span>
          <span>信号路径 <b class="mono">12 段</b></span>
        </div>

        <p v-if="state.error" class="err">{{ state.error }}</p>
      </div>

      <div class="card">
        <div class="card-title">实验：希腊转子不步进</div>
        <p class="tip" style="margin: 0 0 8px">
          连续按 30 次 A，观察四只窗口：只有右侧三只变化，最左的希腊转子始终停在起始字母。
        </p>
        <div class="row">
          <button class="primary sm" @click="verifyGreekFixed">连续按 30 次</button>
        </div>
        <div v-if="check" class="check mono">
          <div>按前最左窗口：{{ check.before }}</div>
          <div>按后最左窗口：{{ check.after }} · {{ check.stable ? '未变化（符合预期）' : '发生了变化（异常）' }}</div>
          <div>三只步进转子：{{ check.stepping }}</div>
          <div>30 个 A 的密文：{{ check.out }}</div>
        </div>
      </div>

      <p class="tip">
        M4 = 希腊转子 + 三只步进转子 + 薄反射器；因为多了一只转子，信号路径从 10 段变成 12 段。
      </p>
    </aside>
  </div>
</template>

<style scoped>
.m4 {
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

.two {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 8px;
}

.chip {
  flex: 1;
  padding: 7px 0;
  border-radius: 8px;
  border: 1px solid var(--line-soft);
  background: #131a20;
  color: var(--text-dim);
  font-family: var(--mono);
  font-size: 12.5px;
  cursor: pointer;
}

.chip.on {
  border-color: var(--brass);
  background: rgba(210, 162, 76, 0.12);
  color: var(--amber);
  font-weight: 700;
}

.out {
  padding: 10px 12px;
  min-height: 52px;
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

.check {
  margin-top: 10px;
  padding: 10px 12px;
  border-radius: 8px;
  background: #131a20;
  font-size: 11.5px;
  color: var(--text-dim);
  line-height: 2;
  word-break: break-all;
}

.err {
  margin: 10px 0 0;
  font-size: 12px;
  color: #f87171;
}

.tip {
  margin: 0;
  font-size: 11.5px;
  color: var(--text-faint);
  line-height: 1.8;
}

@media (max-width: 1024px) {
  .m4 {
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
