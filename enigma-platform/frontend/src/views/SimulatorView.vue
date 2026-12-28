<script setup>
import { computed, ref, watch } from 'vue'
import { useEnigmaStore } from '../stores/enigma'
import RotorWindow from '../components/RotorWindow.vue'
import Keyboard from '../components/Keyboard.vue'
import Lampboard from '../components/Lampboard.vue'
import PlugboardEditor from '../components/PlugboardEditor.vue'
import SignalPathView from '../components/SignalPathView.vue'
import XRayView from '../components/XRayView.vue'
import ConfigPanel from '../components/ConfigPanel.vue'
import api from '../api'

const store = useEnigmaStore()

const pressed = ref('')
const lamp = ref('')
const path = ref([])
const stepInfo = ref(null)
const rotorState = ref([])
const bulkText = ref('')
const bulkMode = ref('encrypt')
const showXray = ref(true)

const SLOTS = ['left', 'middle', 'right']

// 用于 X-Ray 的当前激活转子（默认右转子，也就是信号最先经过的那个）
const xrayRotorIdx = ref(2)
const xrayRotor = computed(() => store.rotors[xrayRotorIdx.value])
const xrayWiring = computed(() => {
  const meta = store.rotorMeta.find((r) => r.name === xrayRotor.value)
  return meta?.wiring || ''
})

// X-Ray 需要的是「信号进入这只转子那一刻的字母」，而不是键盘输入字母；
// 从本次信号路径里取该转子正向段的输入，才与内部接线一致。
const xrayStep = computed(() =>
  (path.value || []).find(
    (p) =>
      p.module === 'rotor' &&
      p.slot === SLOTS[xrayRotorIdx.value] &&
      p.direction === 'forward',
  ),
)

function atNotch(slot) {
  const r = rotorState.value.find((x) => x.slot === slot)
  return !!r?.at_notch
}

async function press(letter) {
  if (letter === 'BACKSPACE') {
    store.plaintext = store.plaintext.slice(0, -1)
    store.ciphertext = store.ciphertext.slice(0, -1)
    return
  }
  if (letter === 'SPACE') return
  if (store.busy) return

  pressed.value = letter
  setTimeout(() => (pressed.value = ''), 130)

  try {
    const res = await store.pressKey(letter)
    if (!res) return
    lamp.value = res.output
    path.value = res.path
    stepInfo.value = res.step
    rotorState.value = res.rotor_state || []

    if (store.ciphertext.length === 1) {
      api.unlock('first_message').catch(() => {})
    }
  } catch (e) {
    store.notify(e.message, 'error')
  }
}

async function runBulk() {
  if (!bulkText.value.trim()) return
  try {
    const cfg = { ...store.config }
    const res =
      bulkMode.value === 'encrypt'
        ? await api.encrypt(cfg, bulkText.value)
        : await api.decrypt(cfg, bulkText.value)
    if (bulkMode.value === 'encrypt') {
      store.plaintext = bulkText.value.toUpperCase().replace(/[^A-Z]/g, '')
      store.ciphertext = res.result
    } else {
      store.ciphertext = bulkText.value.toUpperCase().replace(/[^A-Z]/g, '')
      store.plaintext = res.result
    }
    store.positions = res.positions_after
    path.value = []
    lamp.value = ''
    store.notify(`批量${bulkMode.value === 'encrypt' ? '加密' : '解密'}完成，共 ${res.result.length} 个字母`, 'ok')
  } catch (e) {
    store.notify(e.message, 'error')
  }
}

function clearAll() {
  store.plaintext = ''
  store.ciphertext = ''
  path.value = []
  lamp.value = ''
  stepInfo.value = null
  rotorState.value = []
}

function clearTrace() {
  path.value = []
  lamp.value = ''
  stepInfo.value = null
  rotorState.value = []
}

// 载入另一套配置后，旧的信号路径与高亮一律作废
watch(() => store.configVersion, clearTrace)

function shiftRotor(idx, delta) {
  store.moveRotor(idx, delta)
  store.lastTrace = null
  clearTrace()
}

function cycleRing(idx, delta = 1) {
  const c = store.rings[idx].charCodeAt(0) - 65
  store.rings[idx] = String.fromCharCode(65 + ((c + delta + 26) % 26))
  store.lastTrace = null
  clearTrace()
}
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>可交互密码机</h1>
        <p>按下键盘上的字母，观察转子转动、信号穿行与灯板点亮。加密与解密使用同一套配置。</p>
      </div>
      <div class="row">
        <button class="sm ghost" @click="clearAll">清空</button>
      </div>
    </div>

    <div class="grid grid-side">
      <!-- 左侧配置 -->
      <div class="side">
        <div class="card">
          <ConfigPanel />
        </div>
        <div class="card">
          <div class="card-title">插线板</div>
          <PlugboardEditor v-model="store.plugboard" />
        </div>
      </div>

      <!-- 右侧机器 -->
      <div class="main">
        <!-- 转子 -->
        <div class="card">
          <div class="card-title">转子窗口</div>
          <div class="rotors">
            <RotorWindow
              v-for="(name, i) in [...store.rotors].reverse()"
              :key="name + i"
              :name="name"
              :slot="['right', 'middle', 'left'][i]"
              :position="store.positions[2 - i]"
              :ring="store.rings[2 - i]"
              :at-notch="atNotch(['right', 'middle', 'left'][i])"
              @shift="(d) => shiftRotor(2 - i, d)"
              @cycle-ring="(d) => cycleRing(2 - i, d)"
            />
            <div class="reflector-box">
              <span class="rb-label">反射器</span>
              <span class="rb-value">{{ store.reflector }}</span>
            </div>
          </div>
          <div v-if="stepInfo" class="step-note">
            <span class="tag brass">本次步进</span>
            <span>{{ stepInfo.reason }}</span>
            <span class="mono dim">{{ stepInfo.before.join('') }} → {{ stepInfo.after.join('') }}</span>
          </div>
        </div>

        <!-- 文本 -->
        <div class="grid grid-2">
          <div class="card">
            <div class="card-title">明文</div>
            <div class="text-box mono">{{ store.plaintext || '—' }}</div>
          </div>
          <div class="card">
            <div class="card-title">密文</div>
            <div class="text-box mono out">{{ store.ciphertext || '—' }}</div>
          </div>
        </div>

        <!-- 灯板 + 键盘 -->
        <div class="card">
          <div class="card-title">灯板与键盘</div>
          <Lampboard :lit="lamp" />
          <div class="kb-wrap">
            <Keyboard :pressed="pressed" :disabled="store.busy" @press="press" />
          </div>
        </div>

        <!-- 信号路径 -->
        <div class="card">
          <div class="card-title">信号路径</div>
          <SignalPathView :path="path" />
        </div>

        <!-- X-Ray -->
        <div class="card">
          <div class="card-title">
            X-Ray 内部接线
            <button class="sm ghost" style="margin-left: auto" @click="showXray = !showXray">
              {{ showXray ? '收起' : '展开' }}
            </button>
          </div>
          <div class="row" style="margin-bottom: 10px">
            <button
              v-for="(name, i) in store.rotors"
              :key="'x' + name"
              class="chip"
              :class="{ on: xrayRotorIdx === i }"
              @click="xrayRotorIdx = i"
            >
              {{ ['左', '中', '右'][i] }} {{ name }}
            </button>
          </div>
          <XRayView
            v-if="showXray"
            :rotor-name="xrayRotor"
            :wiring="xrayWiring"
            :position="store.positions[xrayRotorIdx]"
            :ring="store.rings[xrayRotorIdx]"
            :highlight-input="xrayStep?.input || ''"
            :highlight-output="xrayStep?.output || ''"
          />
        </div>

        <!-- 批量 -->
        <div class="card">
          <div class="card-title">整段文本</div>
          <textarea v-model="bulkText" rows="3" placeholder="粘贴一段英文，整段加密或解密"></textarea>
          <div class="row" style="margin-top: 10px">
            <select v-model="bulkMode" style="width: 110px">
              <option value="encrypt">加密</option>
              <option value="decrypt">解密</option>
            </select>
            <button class="primary" @click="runBulk">执行</button>
            <span class="dim" style="font-size: 12px">
              非字母字符会被忽略；结果按转子当前状态连续计算
            </span>
          </div>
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

.rotors {
  display: flex;
  gap: 14px;
  align-items: center;
  flex-wrap: wrap;
}

.reflector-box {
  margin-left: 8px;
  padding: 12px 16px;
  border-radius: 9px;
  border: 1px dashed var(--line);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  background: #131a20;
}

.rb-label {
  font-size: 10px;
  color: var(--text-faint);
}

.rb-value {
  font-family: var(--mono);
  font-size: 20px;
  font-weight: 700;
  color: var(--blue);
}

.step-note {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--line-soft);
  font-size: 12.5px;
  color: var(--text-dim);
  flex-wrap: wrap;
}

.dim {
  color: var(--text-faint);
}

.text-box {
  min-height: 66px;
  padding: 10px 12px;
  border-radius: 7px;
  background: #0f1418;
  border: 1px solid var(--line-soft);
  font-size: 15px;
  letter-spacing: 2.2px;
  color: var(--text);
  word-break: break-all;
  line-height: 1.7;
}

.text-box.out {
  color: var(--amber);
}

.kb-wrap {
  margin-top: 12px;
}

.chip {
  padding: 5px 14px;
  font-family: var(--mono);
  font-size: 12px;
  background: #131a20;
}

.chip.on {
  background: rgba(210, 162, 76, 0.16);
  border-color: var(--brass);
  color: var(--amber);
}
</style>
