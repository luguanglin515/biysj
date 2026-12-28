<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useEnigmaStore } from '../stores/enigma'
import api from '../api'

const store = useEnigmaStore()

// M4（四转子海军型）：最左侧为不步进的希腊转子 Beta / Gamma，
// 其余三只从 I~VIII 中选，反射器使用薄反射器 B-Thin / C-Thin。
const greek = ref('Beta')
const stepping = reactive(['I', 'II', 'III'])
const positions = reactive(['A', 'A', 'A', 'A'])
const rings = reactive(['A', 'A', 'A', 'A'])
const reflector = ref('B-Thin')
const plugboard = ref('')
const text = ref('THEWEATHERREPORTFORTHENORTHSECTOR')
const result = ref('')
const detail = ref(null)
const loading = ref(false)
const mode = ref('encrypt')

const greekOptions = computed(() =>
  store.rotorMeta.filter((r) => r.greek).map((r) => r.name),
)
const steppingOptions = computed(() =>
  store.rotorMeta.filter((r) => !r.greek).map((r) => r.name),
)
const reflectorOptions = computed(() =>
  store.reflectorMeta.filter((r) => r.thin).map((r) => r.name),
)

const config = computed(() => ({
  rotors: [greek.value, ...stepping],
  positions: [...positions],
  rings: [...rings],
  reflector: reflector.value,
  plugboard: plugboard.value,
}))

const pathCount = computed(() => detail.value?.details?.[0]?.path?.length || 0)
const stepInfo = computed(() => {
  const items = detail.value?.details || []
  return items.length ? items[items.length - 1].step : null
})

function letterInput(e) {
  const v = (e.target.value || '').toUpperCase().replace(/[^A-Z]/g, '').slice(-1)
  e.target.value = v || e.target.value
  return v
}

function setPosition(i, e) {
  const v = letterInput(e)
  if (v) positions[i] = v
}

function setRing(i, e) {
  const v = letterInput(e)
  if (v) rings[i] = v
}

async function run() {
  if (!text.value.trim()) {
    store.notify('请先输入文本', 'error')
    return
  }
  loading.value = true
  try {
    const payload = { config: config.value, text: text.value, trace: true }
    const r =
      mode.value === 'encrypt' ? await api.encrypt(payload.config, payload.text, true)
        : await api.decrypt(payload.config, payload.text, true)
    result.value = r.result
    detail.value = r
  } catch (e) {
    store.notify(e.message, 'error')
  } finally {
    loading.value = false
  }
}

function reset() {
  greek.value = 'Beta'
  stepping.splice(0, 3, 'I', 'II', 'III')
  positions.splice(0, 4, 'A', 'A', 'A', 'A')
  rings.splice(0, 4, 'A', 'A', 'A', 'A')
  reflector.value = 'B-Thin'
  plugboard.value = ''
  result.value = ''
  detail.value = null
}

onMounted(async () => {
  if (!store.rotorMeta.length) {
    try {
      await store.loadMeta()
    } catch (e) {
      store.notify('后端未启动，无法读取转子数据', 'error')
    }
  }
})
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>四转子 M4</h1>
        <p>
          海军型 M4 在三个步进转子左侧加了一只「希腊转子」Beta / Gamma。它没有缺口，
          所以永远不参与步进；为了容纳第四只转子，反射器换成了更薄的 B-Thin / C-Thin。
          这一页用来验证四转子配置下的加解密与步进行为。
        </p>
      </div>
    </div>

    <div class="grid grid-side">
      <div class="card">
        <div class="card-title">M4 配置</div>

        <div class="group">
          <div class="group-label">希腊转子（最左，不步进）</div>
          <select v-model="greek" style="width: 100%">
            <option v-for="r in greekOptions" :key="r" :value="r">{{ r }}</option>
          </select>
        </div>

        <div class="group">
          <div class="group-label">步进转子（左 → 右）</div>
          <div class="triple">
            <select v-for="(_, i) in stepping" :key="'r' + i" v-model="stepping[i]">
              <option v-for="r in steppingOptions" :key="r + i" :value="r">{{ r }}</option>
            </select>
          </div>
        </div>

        <div class="group">
          <div class="group-label">窗口位置</div>
          <div class="quad">
            <input
              v-for="(_, i) in positions"
              :key="'p' + i"
              type="text"
              maxlength="1"
              :value="positions[i]"
              @change="setPosition(i, $event)"
            />
          </div>
        </div>

        <div class="group">
          <div class="group-label">环设置</div>
          <div class="quad">
            <input
              v-for="(_, i) in rings"
              :key="'g' + i"
              type="text"
              maxlength="1"
              :value="rings[i]"
              @change="setRing(i, $event)"
            />
          </div>
        </div>

        <div class="group">
          <div class="group-label">薄反射器</div>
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

        <div class="row" style="margin-top: 14px">
          <button class="sm" @click="reset">重置</button>
          <span class="dim mono">{{ config.rotors.join('-') }}</span>
        </div>
      </div>

      <div class="card">
        <div class="card-title">
          加解密
          <span class="hint">四转子：插线板 + 4 去程 + 反射器 + 4 回程 + 插线板 + 灯板</span>
        </div>

        <textarea v-model="text" rows="4" placeholder="输入要加密或解密的文本"></textarea>

        <div class="row" style="margin-top: 12px">
          <select v-model="mode" style="width: 120px">
            <option value="encrypt">加密</option>
            <option value="decrypt">解密</option>
          </select>
          <button class="primary" :disabled="loading" @click="run">
            {{ loading ? '计算中…' : '执行' }}
          </button>
          <span v-if="pathCount" class="dim">信号路径 {{ pathCount }} 段</span>
        </div>

        <div v-if="result" class="result">
          <div class="res-label dim">结果</div>
          <div class="res-text mono">{{ result }}</div>

          <div v-if="detail?.positions_after" class="res-meta">
            <span class="dim">结束位置</span>
            <b class="mono">{{ detail.positions_after.join(' ') }}</b>
          </div>

          <div v-if="stepInfo" class="note" style="margin-top: 12px">
            最后一次按键的步进：{{ stepInfo.before.join('') }} → {{ stepInfo.after.join('') }}，
            {{ stepInfo.reason }}
          </div>
        </div>

        <div class="note info" style="margin-top: 16px">
          希腊转子没有缺口，因此即使连续按键几十次，它的窗口字母也始终不变；
          这正是四转子机与三转子机在步进机构上的唯一区别。
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.page-head {
  margin-bottom: 18px;
}

.hint {
  margin-left: auto;
  font-size: 11px;
  color: var(--text-faint);
  text-transform: none;
  letter-spacing: 0;
}

.group {
  margin-bottom: 14px;
}

.group-label {
  font-size: 11px;
  color: var(--text-faint);
  letter-spacing: 0.6px;
  margin-bottom: 6px;
}

.triple,
.quad {
  display: grid;
  gap: 7px;
}

.triple {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.quad {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.quad input {
  text-align: center;
  font-family: var(--mono);
  font-weight: 700;
  color: var(--amber);
}

.chip {
  flex: 1;
  min-width: 74px;
  padding: 6px 0;
  font-family: var(--mono);
  font-size: 12.5px;
  background: #131a20;
}

.chip.on {
  background: rgba(210, 162, 76, 0.16);
  border-color: var(--brass);
  color: var(--amber);
  font-weight: 700;
}

.result {
  margin-top: 16px;
  padding: 12px 14px;
  border-radius: 9px;
  background: #131a20;
  border: 1px solid var(--line-soft);
}

.res-label {
  font-size: 11px;
  margin-bottom: 6px;
}

.res-text {
  font-size: 13px;
  letter-spacing: 1.6px;
  word-break: break-all;
  line-height: 1.9;
}

.res-meta {
  display: flex;
  gap: 10px;
  align-items: baseline;
  margin-top: 10px;
  font-size: 12px;
}

.dim {
  color: var(--text-faint);
}
</style>
