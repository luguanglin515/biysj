<script setup>
import { computed, ref } from 'vue'
import { useEnigmaStore } from '../stores/enigma'
import api from '../api'

const store = useEnigmaStore()
const saved = ref([])
const showSaved = ref(false)
const saveName = ref('')
const showSave = ref(false)

const slots = [
  { key: 'left', label: '左转子', idx: 0 },
  { key: 'middle', label: '中转子', idx: 1 },
  { key: 'right', label: '右转子', idx: 2 },
]

// 机器页固定三转子：希腊转子（Beta / Gamma）只用于 M4，见「四转子」页
const rotorOptions = computed(() =>
  store.rotorMeta.filter((r) => !r.greek).map((r) => r.name),
)
// B-Thin / C-Thin 属于四转子 M4，本平台的机器页固定三转子，不在此展示
const reflectorOptions = computed(() =>
  store.reflectorMeta.map((r) => r.name).filter((n) => !n.includes('Thin')),
)

function setRotor(idx, val) {
  const next = [...store.rotors]
  next[idx] = val
  store.rotors = next
  store.trackRotor(val)
}

function setPos(idx, e) {
  const v = (e.target.value || '').toUpperCase().replace(/[^A-Z]/g, '').slice(-1)
  if (!v) return
  store.positions[idx] = v
  e.target.value = v
}

function setRing(idx, e) {
  const v = (e.target.value || '').toUpperCase().replace(/[^A-Z]/g, '').slice(-1)
  if (!v) return
  store.rings[idx] = v
  e.target.value = v
}

async function loadSaved() {
  const data = await api.listConfigs()
  saved.value = data.items
}

async function openSaved() {
  await loadSaved()
  showSaved.value = !showSaved.value
}

function applySaved(item) {
  store.applyConfig(item)
  showSaved.value = false
  store.notify(`已载入配置「${item.name}」`, 'ok')
}

async function removeSaved(id) {
  await api.deleteConfig(id)
  await loadSaved()
}

async function saveCurrent() {
  if (!saveName.value.trim()) {
    store.notify('请填写配置名称', 'error')
    return
  }
  await api.saveConfig({
    name: saveName.value.trim(),
    rotors: store.rotors,
    positions: store.positions,
    rings: store.rings,
    reflector: store.reflector,
    plugboard: store.plugPairs,
    note: '',
  })
  saveName.value = ''
  showSave.value = false
  store.notify('配置已保存到数据库', 'ok')
}

function resetAll() {
  store.rotors = ['I', 'II', 'III']
  store.rings = ['A', 'A', 'A']
  store.positions = ['A', 'A', 'A']
  store.initialPositions = ['A', 'A', 'A']
  store.reflector = 'B'
  store.plugboard = {}
  store.plaintext = ''
  store.ciphertext = ''
  store.lastTrace = null
  store.configVersion += 1
}
</script>

<template>
  <div class="config">
    <div class="card-title">机器配置</div>

    <!-- 转子 -->
    <div class="group">
      <div class="group-label">转子顺序</div>
      <div class="rotor-selects">
        <label v-for="s in slots" :key="s.key" class="field">
          <span>{{ s.label }}</span>
          <select :value="store.rotors[s.idx]" @change="setRotor(s.idx, $event.target.value)">
            <option v-for="r in rotorOptions" :key="r" :value="r">{{ r }}</option>
          </select>
        </label>
      </div>
    </div>

    <!-- 反射器 -->
    <div class="group">
      <div class="group-label">反射器</div>
      <div class="reflector-row">
        <button
          v-for="r in reflectorOptions"
          :key="r"
          class="chip"
          :class="{ on: store.reflector === r }"
          @click="store.reflector = r"
        >
          {{ r }}
        </button>
      </div>
    </div>

    <!-- 位置与环 -->
    <div class="group">
      <div class="group-label">窗口位置 / 环设置</div>
      <div class="pos-row">
        <label v-for="s in slots" :key="'p' + s.key" class="field pos-field">
          <span>{{ s.label.replace('转子', '') }}</span>
          <input type="text" :value="store.positions[s.idx]" maxlength="1" @change="setPos(s.idx, $event)" />
        </label>
      </div>
      <div class="pos-row">
        <label v-for="s in slots" :key="'r' + s.key" class="field pos-field">
          <span>{{ s.label.replace('转子', '') }}环</span>
          <input type="text" :value="store.rings[s.idx]" maxlength="1" @change="setRing(s.idx, $event)" />
        </label>
      </div>
      <div class="pos-tip">上行窗口位置，下行环设置（Ringstellung）</div>
    </div>

    <!-- 快捷操作 -->
    <div class="actions">
      <button class="sm" @click="resetAll">重置全部</button>
      <button class="sm" @click="showSave = !showSave">保存配置</button>
      <button class="sm" @click="openSaved">载入配置</button>
    </div>

    <div v-if="showSave" class="inline-form fade-up">
      <input v-model="saveName" type="text" placeholder="配置名称，如「每日密钥 6 月 3 日」" @keyup.enter="saveCurrent" />
      <button class="sm primary" @click="saveCurrent">保存</button>
    </div>

    <div v-if="showSaved" class="saved-list fade-up">
      <div v-if="!saved.length" class="empty">还没有保存过配置</div>
      <div v-for="item in saved" :key="item.id" class="saved-item">
        <div class="saved-main" @click="applySaved(item)">
          <div class="saved-name">{{ item.name }}</div>
          <div class="saved-meta mono">
            {{ item.rotors.join(' ') }} · {{ item.positions.join('') }} · 环 {{ item.rings.join('') }} · {{ item.reflector }}
          </div>
        </div>
        <button class="sm ghost danger" @click.stop="removeSaved(item.id)">删</button>
      </div>
    </div>
  </div>
</template>

<style scoped>
.config {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.group-label {
  font-size: 11px;
  color: var(--text-faint);
  letter-spacing: 0.6px;
  margin-bottom: 6px;
}

.rotor-selects {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.rotor-selects select {
  width: 100%;
  min-width: 0;
  padding: 5px 4px;
  font-size: 12px;
}

.reflector-row {
  display: flex;
  gap: 7px;
  flex-wrap: wrap;
}

.chip {
  flex: 1;
  min-width: 52px;
  padding: 6px 0;
  font-family: var(--mono);
  font-size: 13px;
  background: #131a20;
}

.chip.on {
  background: rgba(210, 162, 76, 0.16);
  border-color: var(--brass);
  color: var(--amber);
  font-weight: 700;
}

.pos-row {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  margin-bottom: 8px;
}

.pos-field {
  min-width: 0;
}

.pos-field span {
  font-size: 10.5px;
  color: var(--text-faint);
  text-align: center;
}

.pos-grid input,
.pos-field input {
  width: 100%;
  min-width: 0;
  text-align: center;
  font-family: var(--mono);
  font-size: 15px;
  font-weight: 700;
  color: var(--amber);
  padding: 6px 0;
  text-transform: uppercase;
}

.pos-tip {
  font-size: 10.5px;
  color: var(--text-faint);
}

.actions {
  display: flex;
  gap: 7px;
  flex-wrap: wrap;
  padding-top: 4px;
  border-top: 1px solid var(--line-soft);
}

.inline-form {
  display: flex;
  gap: 7px;
}

.inline-form input {
  flex: 1;
}

.saved-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
  max-height: 260px;
  overflow-y: auto;
}

.empty {
  font-size: 12px;
  color: var(--text-faint);
  padding: 8px 0;
}

.saved-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 9px;
  border-radius: 7px;
  background: #131a20;
  border: 1px solid var(--line-soft);
}

.saved-main {
  flex: 1;
  cursor: pointer;
}

.saved-name {
  font-size: 12.5px;
  color: var(--text);
}

.saved-meta {
  font-size: 10.5px;
  color: var(--text-faint);
}
</style>
