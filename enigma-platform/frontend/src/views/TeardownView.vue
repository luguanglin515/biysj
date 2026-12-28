<script setup>
import { computed, onMounted, ref } from 'vue'
import api from '../api'
import { useEnigmaStore } from '../stores/enigma'

const store = useEnigmaStore()
const frame = ref(null)
const ready = ref(false)
const tab = ref('views')

// 3D 视图预设（对应模型页自带的七个机位）
const views = [
  { key: 'machine', label: '整机', note: '盖板画成玻璃，能看到里面的转子与接线。' },
  { key: 'board', label: '键与灯', note: '按下一个键，只有对应的那盏灯会亮。' },
  { key: 'wheels', label: '转子', note: '拖动带齿的拨轮就能直接转动转子。' },
  { key: 'plugs', label: '插线板', note: '点两个插孔连成一对，点已插线的字母可以拔掉。' },
  { key: 'current', label: '电流', note: '琥珀色是去程，蓝色是回程；转子内是真实接线。' },
  { key: 'pawls', label: '步进棘爪', note: '从机后看：棘爪落下缺口，才推动左边那只转子。' },
  { key: 'apart', label: '转子拆解', note: '爆炸视图：三只转子分开展示，每只露出 26 根接线。' },
]
const activeView = ref('machine')
const activeNote = computed(() => views.find((v) => v.key === activeView.value)?.note || '')

// 机壳开合
const cover = ref('glass')
const lid = ref('on')

// 转子解剖
const rotorName = ref('I')
const rotorPos = ref('A')
const rotorRing = ref('A')
const anatomy = ref(null)

// 反射器
const reflector = ref('B')
const refPairs = ref([])

// 整机分层
const layers = ref([])

function api3d() {
  const win = frame.value?.contentWindow
  return win && win.__enigmaEmbed ? win.__enigmaEmbed : null
}

function goView(key) {
  activeView.value = key
  api3d()?.goView(key)
}

function applyOpen() {
  api3d()?.setOpen({ cover: cover.value, lid: lid.value })
}

async function loadAnatomy() {
  try {
    anatomy.value = await api.teardownRotor(
      rotorName.value,
      (rotorPos.value || 'A').toUpperCase(),
      (rotorRing.value || 'A').toUpperCase(),
    )
  } catch (e) {
    store.notify(e.message, 'error')
  }
}

async function loadReflector() {
  try {
    const r = await api.teardownReflector(reflector.value)
    refPairs.value = r.pairs
  } catch (e) {
    store.notify(e.message, 'error')
  }
}

async function loadLayers() {
  try {
    const r = await api.teardown({
      rotors: ['I', 'II', 'III'],
      positions: ['A', 'A', 'A'],
      rings: ['A', 'A', 'A'],
      reflector: 'B',
      plugboard: {},
    })
    layers.value = r.layers
  } catch (e) {
    store.notify(e.message, 'error')
  }
}

function onFrameLoad() {
  ready.value = true
  api3d()?.goView('machine')
  applyOpen()
}

onMounted(() => {
  loadAnatomy()
  loadReflector()
  loadLayers()
})
</script>

<template>
  <div class="lab">
    <div class="stage">
      <iframe
        ref="frame"
        class="frame"
        src="/enigma/index.html?embed=1"
        title="3D 拆解实验室"
        allow="fullscreen"
        @load="onFrameLoad"
      />
      <div v-if="!ready" class="loading">3D 场景载入中…</div>
    </div>

    <aside class="panel">
      <div class="tabs">
        <button :class="{ on: tab === 'views' }" @click="tab = 'views'">视图</button>
        <button :class="{ on: tab === 'rotor' }" @click="tab = 'rotor'">转子</button>
        <button :class="{ on: tab === 'reflector' }" @click="tab = 'reflector'">反射器</button>
        <button :class="{ on: tab === 'layers' }" @click="tab = 'layers'">分层</button>
      </div>

      <template v-if="tab === 'views'">
        <div class="card">
          <div class="card-title">部件视图</div>
          <div class="view-grid">
            <button
              v-for="v in views"
              :key="v.key"
              class="view-btn"
              :class="{ on: activeView === v.key }"
              @click="goView(v.key)"
            >
              {{ v.label }}
            </button>
          </div>
          <p class="tip" style="margin-top: 10px">{{ activeNote }}</p>
        </div>

        <div class="card">
          <div class="card-title">机壳开合</div>
          <label class="field">
            <span>机盖</span>
            <select v-model="cover" @change="applyOpen">
              <option value="glass">玻璃（看得见内部）</option>
              <option value="metal">金属（真机样式）</option>
              <option value="off">移除</option>
            </select>
          </label>
          <label class="field">
            <span>箱盖</span>
            <select v-model="lid" @change="applyOpen">
              <option value="on">合上</option>
              <option value="off">打开</option>
            </select>
          </label>
          <p class="tip">拆解时先选「转子拆解」机位，再把机盖移除，能看到三层结构。</p>
        </div>
      </template>

      <template v-else-if="tab === 'rotor'">
        <div class="card">
          <div class="card-title">转子解剖</div>
          <div class="two">
            <label class="field">
              <span>转子</span>
              <select v-model="rotorName" @change="loadAnatomy">
                <option>I</option><option>II</option><option>III</option>
                <option>IV</option><option>V</option>
              </select>
            </label>
            <label class="field">
              <span>窗口</span>
              <input v-model="rotorPos" maxlength="1" class="mono" style="text-align: center" @change="loadAnatomy" />
            </label>
            <label class="field">
              <span>环</span>
              <input v-model="rotorRing" maxlength="1" class="mono" style="text-align: center" @change="loadAnatomy" />
            </label>
          </div>

          <div v-if="anatomy" class="facts">
            <div><span>有效偏移</span><b class="mono">{{ anatomy.shift }}</b></div>
            <div><span>窗口字母对应的芯触点</span><b class="mono">{{ anatomy.window_core_letter }}</b></div>
            <div><span>缺口字母</span><b class="mono">{{ anatomy.notch_letters.join(' / ') }}</b></div>
            <div><span>当前是否在缺口</span><b class="mono">{{ anatomy.at_notch ? '是' : '否' }}</b></div>
          </div>
        </div>

        <div v-if="anatomy" class="card">
          <div class="card-title">三层结构</div>
          <div v-for="l in anatomy.layers" :key="l.id" class="layer">
            <div class="layer-head">
              <b>{{ l.title }}</b>
              <span class="mono dim">偏移 {{ l.offset }}</span>
            </div>
            <p class="tip" style="margin: 2px 0 0">{{ l.subtitle }}</p>
          </div>
        </div>

        <div v-if="anatomy" class="card">
          <div class="card-title">芯接线（26 组）</div>
          <div class="pairs">
            <span v-for="p in anatomy.core_wiring" :key="p.in" class="pair mono">{{ p.in }}→{{ p.out }}</span>
          </div>
          <p class="tip" style="margin-top: 8px">
            这张表永远不变；改变窗口位置或环设置，只是把它整体旋转了一个角度。
          </p>
        </div>
      </template>

      <template v-else-if="tab === 'reflector'">
        <div class="card">
          <div class="card-title">反射器配对</div>
          <label class="field">
            <span>型号</span>
            <select v-model="reflector" @change="loadReflector">
              <option>A</option><option>B</option><option>C</option>
            </select>
          </label>
          <div class="pairs">
            <span v-for="p in refPairs" :key="p.a" class="pair mono">{{ p.a }} ↔ {{ p.b }}</span>
          </div>
          <p class="tip" style="margin-top: 10px">
            13 对固定短接，信号在这里折返。因此同一配置再输一遍就回到明文，
            也保证任何字母都不会被加密成自身。
          </p>
        </div>
      </template>

      <div v-else class="card">
        <div class="card-title">整机分层 · 信号经过的顺序</div>
        <div v-for="l in layers" :key="l.id" class="layer">
          <div class="layer-head">
            <b>{{ l.index + 1 }}. {{ l.title }}</b>
            <span v-if="l.slot" class="mono dim">{{ l.slot }}</span>
          </div>
          <p class="tip" style="margin: 2px 0 0">{{ l.subtitle }}</p>
        </div>
        <p class="tip" style="margin-top: 10px">
          键盘 → 插线板 → 转子（右到左）→ 反射器 → 转子（左到右）→ 插线板 → 灯板。
        </p>
      </div>
    </aside>
  </div>
</template>

<style scoped>
.lab {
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

.view-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px;
}

.view-btn {
  padding: 9px 0;
  border-radius: 8px;
  border: 1px solid var(--line-soft);
  background: #131a20;
  color: var(--text-dim);
  font-size: 12.5px;
  cursor: pointer;
}

.view-btn.on {
  border-color: var(--brass);
  color: var(--amber);
  background: rgba(210, 162, 76, 0.08);
}

.two {
  display: grid;
  grid-template-columns: 90px 1fr 1fr;
  gap: 8px;
}

.facts {
  display: flex;
  flex-direction: column;
  gap: 5px;
  margin-top: 10px;
}

.facts div {
  display: flex;
  justify-content: space-between;
  padding: 6px 9px;
  border-radius: 6px;
  background: #131a20;
  font-size: 12px;
  color: var(--text-dim);
}

.facts b {
  color: var(--amber);
}

.layer {
  padding: 8px 10px;
  border-radius: 7px;
  background: #131a20;
  margin-bottom: 6px;
}

.layer-head {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  font-size: 12.5px;
  color: var(--text);
}

.pairs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}

.pair {
  padding: 3px 8px;
  border-radius: 6px;
  background: #131a20;
  border: 1px solid var(--line-soft);
  font-size: 11.5px;
  color: var(--blue);
}

.dim {
  color: var(--text-faint);
}

.tip {
  margin: 0;
  font-size: 11.5px;
  color: var(--text-faint);
  line-height: 1.8;
}

@media (max-width: 1024px) {
  .lab {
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
