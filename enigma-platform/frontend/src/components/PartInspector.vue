<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import api from '../api'
import RotorAnatomy from './RotorAnatomy.vue'
import ReflectorWiring from './ReflectorWiring.vue'

const props = defineProps({
  part: { type: Object, required: true },
  config: { type: Object, required: true },
})
const emit = defineEmits(['close'])

const ALPHA = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split('')
const KEY_ROWS = ['QWERTZUIO', 'ASDFGHJK', 'PYXCVBNML']

const anatomy = ref(null)
const reflectorData = ref(null)
const loading = ref(false)
const err = ref('')
const activeShell = ref(-1)
const pos = ref('A')
const ring = ref('A')
const highlight = ref('')
const pickedKey = ref('')

const kind = computed(() => props.part.kind)

const rotorName = computed(() => props.part.rotorName || props.config.rotors[props.part.index] || 'I')

const plugPairs = computed(() => {
  const raw = props.config.plugboard
  const letterPairs = []
  if (Array.isArray(raw)) {
    for (const s of raw) letterPairs.push(String(s).toUpperCase().replace(/[^A-Z]/g, '').slice(0, 2))
  } else if (typeof raw === 'string') {
    const s = raw.toUpperCase().replace(/[^A-Z]/g, '')
    for (let i = 0; i + 1 < s.length; i += 2) letterPairs.push(s.slice(i, i + 2))
  } else if (raw && typeof raw === 'object') {
    const seen = new Set()
    for (const [a, b] of Object.entries(raw)) {
      if (seen.has(a) || seen.has(b)) continue
      seen.add(a)
      seen.add(b)
      letterPairs.push(a + b)
    }
  }
  return letterPairs.filter((p) => p.length === 2)
})

const usedLetters = computed(() => new Set(plugPairs.value.join('').split('')))

const PRINCIPLE = {
  keyboard: [
    '键盘是整台机器唯一由人直接驱动的部分：按下某个键，只是把该字母对应的那一条触点闭合，让电流开始流动。',
    '键盘本身不含任何密钥信息，也不参与替换。换句话说，无论你怎么敲，键盘都只是「接通某一条线」。',
    '因为电流要经过反射器折返，最终的灯绝不可能是你按下的那个字母——键盘按 A 而 A 灯亮在物理上不可能发生。',
  ],
  lampboard: [
    '灯板只负责显示结果，它和键盘之间没有任何电气连接，两者是靠转子与反射器间接耦合的。',
    '26 盏灯对应 26 个输出字母，一次按键只会亮一盏，这也是当时操作员唯一能看到加密结果的地方。',
    '灯板同时暴露了恩尼格玛最大的弱点：任何字母都不会加密成它自己，这让盟军可以用「推测明文」反过来排除大量密钥。',
  ],
  plugboard: [
    '插线板（Steckerbrett）把 26 个字母两两短路交换，信号去程经过一次、回程再经过一次，因此是「自反」的。',
    '插线板不改变转子的机械行为，却把密钥空间放大了约 1.5×10¹⁴ 倍，是二战后期德军加强保密最有效的一招。',
    '每根连线都是对称交换：接上 A–M，A 会变成 M，M 也会变成 A；同一个字母不能接两根线。',
  ],
  reflector: [
    '反射器（Umkehrwalze）把去程的信号原路折返，这让同一套设置既能加密也能解密——加解密完全对称。',
    '代价是它把 26 个字母固定配成 13 对，任何字母都不会映射到自身，这条「无固定点」的性质后来成了图灵 Bombe 的突破口。',
    'M4 海军型为了容纳第四只转子，改用更薄的 B-Thin / C-Thin 反射器，配对逻辑与三转子机完全一致。',
  ],
  cover: [
    '木质与金属外壳除了防尘防潮，还起到电气屏蔽作用：转子和接线都裸露在外时，机器极易受干扰且难以保密。',
    '更换转子、调整环设置都需要先打开盖板——这也意味着密钥的物理更换必须由专人完成。',
    '在实验室里把盖板抬起来，是为了看清转子组与反射器之间的相对位置关系。',
  ],
  rotor: [
    '每只转子由三层同轴部件咬合而成：接线芯决定固定的 26 组映射，字母环决定窗口里显示什么，缺口环决定什么时候带动左边那只转子。',
    '信号从右侧的外壳触点进入，穿过接线芯被替换一次，再从左侧外壳触点出去；回程则沿着同一条线反向走一遍。',
    '转子每按一次键就转过一格（右转子每次都转，中、左转子在缺口位置时才转），所以同一个字母连续按下也会得到不同的密文。',
  ],
}

function shiftLetter(ch, delta) {
  const i = ch.charCodeAt(0) - 65
  return String.fromCharCode(65 + ((i + delta + 26) % 26))
}

async function load() {
  err.value = ''
  loading.value = true
  try {
    if (kind.value === 'rotor') {
      anatomy.value = await api.teardownRotor(rotorName.value, pos.value, ring.value)
    } else if (kind.value === 'reflector') {
      reflectorData.value = await api.teardownReflector(props.config.reflector)
    }
  } catch (e) {
    err.value = e.message || '读取失败'
  } finally {
    loading.value = false
  }
}

function rotatePosition(delta) {
  pos.value = shiftLetter(pos.value, delta)
  load()
}

function rotateRing(delta) {
  ring.value = shiftLetter(ring.value, delta)
  load()
}

function onKey(e) {
  if (e.key === 'Escape') emit('close')
}

watch(
  () => props.part.id,
  () => {
    anatomy.value = null
    reflectorData.value = null
    activeShell.value = -1
    highlight.value = ''
    pickedKey.value = ''
    if (kind.value === 'rotor') {
      pos.value = props.config.positions[props.part.index] || 'A'
      ring.value = props.config.rings[props.part.index] || 'A'
    }
    render()
  },
)

function render() {
  if (kind.value === 'rotor') {
    if (!pos.value) pos.value = props.config.positions[0] || 'A'
  }
  load()
}

onMounted(() => {
  window.addEventListener('keydown', onKey)
  if (kind.value === 'rotor') {
    pos.value = props.config.positions[props.part.index] || 'A'
    ring.value = props.config.rings[props.part.index] || 'A'
  }
  load()
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKey)
})
</script>

<template>
  <div class="inspector">
    <div class="insp-backdrop" @click="emit('close')"></div>

    <div class="insp-panel">
      <header class="insp-head">
        <div class="insp-title">
          <span class="kicker">{{ part.kindLabel || '部件原理' }}</span>
          <h2>{{ part.title }}</h2>
          <p v-if="part.subtitle">{{ part.subtitle }}</p>
        </div>
        <button class="close" @click="emit('close')">返回 3D</button>
      </header>

      <div class="insp-body">
        <div class="insp-visual">
          <div v-if="loading" class="state">读取中…</div>
          <div v-else-if="err" class="state err">{{ err }}</div>

          <template v-else>
            <RotorAnatomy
              v-if="kind === 'rotor' && anatomy"
              :anatomy="anatomy"
              :active-shell="activeShell"
              @pick="(s) => (activeShell = s)"
              @rotate-position="rotatePosition"
              @rotate-ring="rotateRing"
            />

            <ReflectorWiring
              v-else-if="kind === 'reflector' && reflectorData"
              :reflector="reflectorData"
              :highlight="highlight"
            />

            <div v-else-if="kind === 'plugboard'" class="plug">
              <div class="plug-head">
                <span class="tag brass">插线板</span>
                <span class="meta mono">{{ plugPairs.length }} 对 · 已用 {{ usedLetters.size }} / 26</span>
              </div>
              <div class="plug-grid">
                <span
                  v-for="ch in ALPHA"
                  :key="ch"
                  class="socket"
                  :class="{ linked: usedLetters.has(ch) }"
                >{{ ch }}</span>
              </div>
              <div class="pair-list">
                <span v-for="p in plugPairs" :key="p" class="pair mono">
                  {{ p[0] }} ⇄ {{ p[1] }}
                </span>
                <span v-if="!plugPairs.length" class="dim">当前没有插线（直通）</span>
              </div>
            </div>

            <div v-else-if="kind === 'keyboard'" class="board">
              <div class="board-head">
                <span class="tag brass">键盘</span>
                <span class="meta mono">26 键 · 3 排</span>
              </div>
              <div class="rows">
                <div v-for="(row, ri) in KEY_ROWS" :key="ri" class="row-keys">
                  <button
                    v-for="ch in row"
                    :key="ch"
                    class="keycap"
                    :class="{ on: pickedKey === ch }"
                    @click="pickedKey = ch"
                  >{{ ch }}</button>
                </div>
              </div>
              <div class="readout mono">
                <template v-if="pickedKey">
                  按下 <b>{{ pickedKey }}</b> → 闭合 {{ pickedKey }} 的触点 → 电流进入插线板
                </template>
                <template v-else>点一个键，看看它接通了什么</template>
              </div>
            </div>

            <div v-else-if="kind === 'lampboard'" class="board">
              <div class="board-head">
                <span class="tag brass">灯板</span>
                <span class="meta mono">26 盏 · 一次只亮一盏</span>
              </div>
              <div class="rows">
                <div v-for="(row, ri) in KEY_ROWS" :key="ri" class="row-keys">
                  <button
                    v-for="ch in row"
                    :key="ch"
                    class="lampcap"
                    :class="{ lit: pickedKey === ch }"
                    @click="pickedKey = ch"
                  >{{ ch }}</button>
                </div>
              </div>
              <div class="readout mono">
                <template v-if="pickedKey">
                  <b>{{ pickedKey }}</b> 灯亮 = 本次按键的输出字母是 {{ pickedKey }}
                </template>
                <template v-else>点一盏灯，它就是某次按键的结果</template>
              </div>
            </div>

            <div v-else class="board">
              <div class="board-head">
                <span class="tag brass">外壳盖板</span>
                <span class="meta mono">木质 + 金属屏蔽</span>
              </div>
              <div class="cover-art">
                <div class="lid"></div>
                <div class="lid-shadow"></div>
              </div>
              <div class="readout">打开盖板 → 更换转子 / 调节环设置 / 检查接线</div>
            </div>
          </template>
        </div>

        <aside class="insp-text">
          <h3>它是怎么工作的</h3>
          <p v-for="(t, i) in PRINCIPLE[kind] || []" :key="i" class="para">{{ t }}</p>

          <div v-if="kind === 'rotor' && anatomy" class="facts">
            <div class="fact"><span>窗口字母</span><b class="mono">{{ anatomy.position }}</b></div>
            <div class="fact"><span>环设置</span><b class="mono">{{ anatomy.ring }}</b></div>
            <div class="fact"><span>偏移 shift</span><b class="mono">{{ anatomy.shift }}</b></div>
            <div class="fact">
              <span>缺口</span><b class="mono">{{ anatomy.notch_letters.join('/') }}</b>
            </div>
            <div class="fact">
              <span>是否在缺口上</span>
              <b class="mono" :class="anatomy.at_notch ? 'warn' : ''">
                {{ anatomy.at_notch ? '是（下次会带动左边）' : '否' }}
              </b>
            </div>
          </div>

          <div v-if="kind === 'reflector' && reflectorData" class="facts">
            <div class="fact"><span>配对数量</span><b class="mono">{{ reflectorData.pairs.length }}</b></div>
            <div class="fact"><span>固定点</span><b class="mono">{{ reflectorData.has_fixed_point ? '有' : '无' }}</b></div>
            <div class="pair-wrap">
              <span v-for="p in reflectorData.pairs" :key="p.a + p.b" class="pair mono">{{ p.a }}⇄{{ p.b }}</span>
            </div>
          </div>

          <div v-if="kind === 'plugboard'" class="facts">
            <div class="fact"><span>插线对数</span><b class="mono">{{ plugPairs.length }}</b></div>
            <div class="fact">
              <span>密钥空间放大</span><b class="mono">×{{ plugPairs.length ? (plugPairs.length + 1) * 100 : 1 }} 量级</b>
            </div>
          </div>

          <p class="hint">
            提示：回到 3D 视图后，按住部件拖动即可把它拆下来；双击部件可以让它复位。
          </p>
        </aside>
      </div>
    </div>
  </div>
</template>

<style scoped>
.inspector {
  position: fixed;
  inset: 0;
  z-index: 80;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 26px;
}

.insp-backdrop {
  position: absolute;
  inset: 0;
  background: rgba(6, 9, 12, 0.66);
  backdrop-filter: blur(6px);
}

.insp-panel {
  position: relative;
  width: min(1180px, 100%);
  max-height: calc(100vh - 52px);
  display: flex;
  flex-direction: column;
  background: linear-gradient(180deg, #1b232a, #12181d);
  border: 1px solid var(--line);
  border-radius: 14px;
  box-shadow: 0 24px 70px rgba(0, 0, 0, 0.6);
  overflow: hidden;
  animation: pop 0.22s ease both;
}

@keyframes pop {
  from {
    opacity: 0;
    transform: translateY(12px) scale(0.99);
  }
  to {
    opacity: 1;
    transform: none;
  }
}

.insp-head {
  display: flex;
  align-items: flex-start;
  gap: 16px;
  padding: 18px 22px;
  border-bottom: 1px solid var(--line-soft);
}

.kicker {
  font-size: 10.5px;
  letter-spacing: 1.6px;
  color: var(--brass);
  text-transform: uppercase;
}

.insp-title h2 {
  margin: 3px 0 4px;
  font-size: 20px;
}

.insp-title p {
  margin: 0;
  font-size: 12.5px;
  color: var(--text-faint);
}

.close {
  margin-left: auto;
  flex-shrink: 0;
}

.insp-body {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 1fr);
  gap: 22px;
  padding: 20px 22px 24px;
  overflow-y: auto;
}

@media (max-width: 900px) {
  .insp-body {
    grid-template-columns: minmax(0, 1fr);
  }
}

.insp-visual {
  min-width: 0;
}

.insp-text h3 {
  font-size: 14px;
  margin-bottom: 10px;
}

.para {
  font-size: 13px;
  line-height: 1.85;
  color: var(--text-dim);
  margin-bottom: 10px;
}

.state {
  padding: 40px 0;
  text-align: center;
  color: var(--text-faint);
  font-size: 13px;
}

.state.err {
  color: #f3b0b0;
}

.facts {
  margin-top: 14px;
  padding: 12px 14px;
  border-radius: 9px;
  background: #131a20;
  border: 1px solid var(--line-soft);
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.fact {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  font-size: 12.5px;
  color: var(--text-dim);
}

.fact b {
  color: var(--amber);
  font-weight: 600;
}

.fact b.warn {
  color: var(--warn);
}

.pair-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 4px;
}

.pair {
  font-size: 11.5px;
  color: var(--amber);
  background: rgba(210, 162, 76, 0.1);
  border: 1px solid rgba(210, 162, 76, 0.3);
  border-radius: 5px;
  padding: 1px 6px;
}

.hint {
  margin-top: 16px;
  font-size: 11.5px;
  color: var(--text-faint);
  border-left: 2px solid var(--line);
  padding-left: 10px;
}

/* 插线板 */
.plug-head,
.board-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
}

.meta {
  font-size: 11.5px;
  color: var(--text-faint);
}

.plug-grid {
  display: grid;
  grid-template-columns: repeat(13, minmax(0, 1fr));
  gap: 6px;
}

.socket {
  aspect-ratio: 1;
  display: grid;
  place-items: center;
  border-radius: 50%;
  border: 1px solid var(--line);
  background: #0c1216;
  font-family: var(--mono);
  font-size: 12px;
  color: var(--text-faint);
}

.socket.linked {
  border-color: rgba(210, 162, 76, 0.6);
  color: var(--amber);
  box-shadow: 0 0 10px rgba(210, 162, 76, 0.15);
}

.pair-list {
  margin-top: 14px;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

/* 键盘 / 灯板 */
.rows {
  display: flex;
  flex-direction: column;
  gap: 7px;
  align-items: center;
}

.row-keys {
  display: flex;
  gap: 6px;
}

.keycap {
  width: 42px;
  height: 42px;
  border-radius: 7px;
  font-family: var(--mono);
  font-size: 13px;
  padding: 0;
  background: #10171c;
  color: var(--text-dim);
}

.keycap.on {
  background: rgba(210, 162, 76, 0.18);
  border-color: var(--brass);
  color: var(--amber);
  box-shadow: 0 0 14px rgba(210, 162, 76, 0.3);
}

.lampcap {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  padding: 0;
  font-family: var(--mono);
  font-size: 11.5px;
  background: #0e1418;
  color: var(--text-faint);
}

.lampcap.lit {
  background: radial-gradient(circle at 50% 40%, #ffd98a, #c07a1b);
  border-color: #ffca6a;
  color: #241503;
  font-weight: 700;
  box-shadow: 0 0 20px rgba(255, 190, 90, 0.55);
}

.readout {
  margin-top: 14px;
  padding: 9px 12px;
  border-radius: 7px;
  background: #131a20;
  border: 1px solid var(--line-soft);
  font-size: 12px;
  color: var(--text-dim);
  min-height: 36px;
}

.readout b {
  color: var(--amber);
}

/* 盖板示意 */
.cover-art {
  height: 190px;
  border-radius: 10px;
  background: #0d1216;
  border: 1px solid var(--line-soft);
  display: grid;
  place-items: center;
  position: relative;
  overflow: hidden;
}

.lid {
  width: 78%;
  height: 54%;
  border-radius: 10px;
  border: 1px solid rgba(210, 162, 76, 0.55);
  background: linear-gradient(160deg, rgba(210, 162, 76, 0.16), rgba(210, 162, 76, 0.03));
  transform: perspective(620px) rotateX(52deg) translateY(-12px);
  box-shadow: 0 20px 40px rgba(0, 0, 0, 0.5);
}

.lid-shadow {
  position: absolute;
  bottom: 18px;
  width: 62%;
  height: 26px;
  border-radius: 50%;
  background: radial-gradient(closest-side, rgba(0, 0, 0, 0.6), transparent);
}

.dim {
  color: var(--text-faint);
  font-size: 12px;
}
</style>
