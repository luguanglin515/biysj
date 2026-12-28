<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import api from '../api'
import { useEnigmaStore } from '../stores/enigma'

const store = useEnigmaStore()
const challenges = ref([])
const progress = ref({ items: [], solved: 0, total: 3 })
const achievements = ref([])
const active = ref(null)
const answers = ref({})
const feedback = ref({})
const startedAt = ref({})
const loading = ref(true)
const now = ref(Date.now())
let ticker = null

async function load() {
  loading.value = true
  try {
    const [list, prog, ach] = await Promise.all([
      api.challenges(),
      api.challengeProgress(),
      api.achievements(),
    ])
    challenges.value = list
    progress.value = prog
    achievements.value = ach
    if (!active.value && list.length) {
      active.value = list[0].id
      startedAt.value[list[0].id] = Date.now()
    }
  } finally {
    loading.value = false
  }
}

function open(id) {
  active.value = active.value === id ? null : id
  if (!startedAt.value[id]) startedAt.value[id] = Date.now()
}

// ---------- Time Trial 计时 ----------
function fmtMs(ms) {
  if (!ms || ms < 0) return '00:00.0'
  const total = ms / 1000
  const m = Math.floor(total / 60)
  const s = (total % 60).toFixed(1)
  return `${String(m).padStart(2, '0')}:${s.padStart(4, '0')}`
}

function elapsedOf(id) {
  const fb = feedback.value[id]
  if (fb?.correct) return fb.elapsed_ms // 已通过：冻结在提交时的用时
  const st = startedAt.value[id]
  return st ? now.value - st : 0
}

function pct(ch) {
  return Math.min(100, Math.round((elapsedOf(ch.id) / ch.target_ms) * 100))
}

function trialState(ch) {
  const t = elapsedOf(ch.id)
  if (!t) return ''
  return t <= ch.target_ms ? 'ok' : 'over'
}

function resetTimer(id) {
  startedAt.value[id] = Date.now()
  now.value = Date.now()
}

async function submit(ch) {
  const ans = (answers.value[ch.id] || '').trim().toUpperCase()
  if (!ans) {
    store.notify('请输入三个字母的位置', 'error')
    return
  }
  const elapsed = startedAt.value[ch.id] ? Date.now() - startedAt.value[ch.id] : 0
  try {
    const r = await api.verifyChallenge(ch.id, ans, elapsed)
    feedback.value[ch.id] = r
    if (r.correct) {
      store.notify('正确！', 'ok')
      api.unlock('first_break').catch(() => {})
      await load()
    } else {
      store.notify('还不对，再看看提示', 'error')
    }
  } catch (e) {
    store.notify(e.message, 'error')
  }
}

const solvedMap = computed(() => {
  const m = {}
  for (const it of progress.value.items) m[it.id] = it
  return m
})

const unlockedCount = computed(() => achievements.value.filter((a) => a.unlocked).length)

onMounted(() => {
  load()
  ticker = setInterval(() => {
    now.value = Date.now()
  }, 100)
})

onUnmounted(() => {
  if (ticker) clearInterval(ticker)
})
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>破译挑战</h1>
        <p>三关由浅入深。前两关给你足够的情报，第三关只剩下密文本身。</p>
      </div>
      <div class="score-pill">
        <span class="mono">{{ progress.solved }}/{{ progress.total }}</span>
        <span class="lbl">通关</span>
      </div>
    </div>

    <div v-if="loading" class="card">载入中…</div>

    <div v-else class="grid grid-side challenge-layout">
      <div class="challenge-list">
        <div
          v-for="ch in challenges"
          :key="ch.id"
          class="ch-card"
          :class="{ open: active === ch.id, solved: solvedMap[ch.id]?.solved }"
          @click="open(ch.id)"
        >
          <div class="ch-head">
            <span class="diff">
              <i v-for="n in 3" :key="n" :class="{ on: n <= ch.difficulty }"></i>
            </span>
            <span v-if="solvedMap[ch.id]?.solved" class="tag ok">已通过</span>
            <span v-else class="tag">{{ solvedMap[ch.id]?.attempts || 0 }} 次尝试</span>
          </div>
          <h3>{{ ch.title }}</h3>
          <p class="ch-brief">{{ ch.brief }}</p>
          <div class="cipher mono">{{ ch.ciphertext.slice(0, 72) }}…</div>

          <div v-if="active === ch.id" class="ch-detail fade-up" @click.stop>
            <div class="known">
              <div class="kv"><span>转子</span><b class="mono">{{ ch.known.rotors.join(' ') }}</b></div>
              <div class="kv"><span>环</span><b class="mono">{{ ch.known.rings.join(' ') }}</b></div>
              <div class="kv"><span>反射器</span><b class="mono">{{ ch.known.reflector }}</b></div>
              <div class="kv"><span>插线板</span><b class="mono">{{ ch.known.plugboard || '无' }}</b></div>
              <div v-if="ch.crib" class="kv"><span>已知词</span><b class="mono">{{ ch.crib }}</b></div>
            </div>

            <div class="note info" style="margin: 12px 0">
              <strong>提示</strong>
              <p style="margin: 4px 0 0">{{ ch.hint }}</p>
            </div>

            <div class="trial" :class="trialState(ch)">
              <div class="trial-head">
                <span class="trial-label">TIME TRIAL</span>
                <span class="trial-clock mono">{{ fmtMs(elapsedOf(ch.id)) }}</span>
                <span class="trial-target mono">目标 {{ fmtMs(ch.target_ms) }}</span>
                <button class="ghost sm" @click.stop="resetTimer(ch.id)">重新计时</button>
              </div>
              <div class="trial-bar"><i :style="{ width: pct(ch) + '%' }"></i></div>
              <div v-if="feedback[ch.id]?.tier" class="trial-result">
                本次用时 {{ fmtMs(feedback[ch.id].elapsed_ms) }} ·
                <b :class="'tier-' + feedback[ch.id].tier">{{ feedback[ch.id].tier }}牌</b>
              </div>
            </div>

            <div class="row">
              <label class="field" style="width: 150px">
                <span>起始位置（三个字母）</span>
                <input
                  v-model="answers[ch.id]"
                  type="text"
                  maxlength="3"
                  class="mono"
                  style="text-align: center; letter-spacing: 6px; font-size: 17px"
                  placeholder="AAA"
                  @input="answers[ch.id] = (answers[ch.id] || '').toUpperCase()"
                />
              </label>
              <button class="primary" @click="submit(ch)">提交</button>
              <button class="ghost sm" @click="$router.push('/analysis')">去分析工具</button>
            </div>

            <div v-if="feedback[ch.id]" class="note" :class="feedback[ch.id].correct ? 'info' : 'bad'" style="margin-top: 12px">
              <template v-if="feedback[ch.id].correct">
                正确。这一段密文的真实明文是：
                <p class="mono" style="color: var(--amber); margin: 8px 0 0; line-height: 1.8; letter-spacing: 1px">
                  {{ feedback[ch.id].plaintext }}
                </p>
              </template>
              <template v-else>答案不对。{{ feedback[ch.id].explanation }}</template>
            </div>
          </div>
        </div>
      </div>

      <div class="side-panel">
        <div class="card">
          <div class="card-title">成就</div>
          <div class="ach-list">
            <div
              v-for="a in achievements"
              :key="a.code"
              class="ach"
              :class="{ unlocked: a.unlocked }"
            >
              <span class="ach-dot"></span>
              <div class="ach-body">
                <span class="ach-name">{{ a.name }}</span>
                <span class="ach-desc">{{ a.description }}</span>
              </div>
            </div>
          </div>
          <div class="ach-foot">已解锁 {{ unlockedCount }} / {{ achievements.length }}</div>
        </div>

        <div class="card">
          <div class="card-title">通关记录 · 最佳用时</div>
          <div v-for="it in progress.items" :key="it.id" class="rec">
            <span class="rec-name">{{ it.title }}</span>
            <span class="rec-state" :class="{ ok: it.solved }">
              <template v-if="it.solved">
                {{ fmtMs(it.best_ms) }}
                <b v-if="it.best_tier" :class="'tier-' + it.best_tier">{{ it.best_tier }}</b>
              </template>
              <template v-else>目标 {{ fmtMs(it.target_ms) }}</template>
            </span>
          </div>
          <p class="trial-rule">
            目标用时内完成为金牌，两倍以内银牌，其余铜牌；任意一关 60 秒内通过可解锁「疾风破译」。
          </p>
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
  margin-bottom: 18px;
}

.score-pill {
  display: flex;
  align-items: baseline;
  gap: 7px;
  padding: 7px 16px;
  border-radius: 20px;
  border: 1px solid var(--line);
  background: var(--panel);
}

.score-pill .mono {
  font-size: 19px;
  font-weight: 700;
  color: var(--brass);
}

.score-pill .lbl {
  font-size: 11px;
  color: var(--text-faint);
}

.challenge-layout {
  grid-template-columns: 380px minmax(0, 1fr);
}

@media (max-width: 1100px) {
  .challenge-layout {
    grid-template-columns: minmax(0, 1fr);
  }
}

.challenge-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.ch-card {
  padding: 16px 18px;
  border-radius: 10px;
  border: 1px solid var(--line);
  background: linear-gradient(180deg, var(--panel), var(--bg-soft));
  cursor: pointer;
  transition: border-color 0.18s;
}

.ch-card:hover {
  border-color: rgba(210, 162, 76, 0.35);
}

.ch-card.open {
  border-color: var(--brass);
}

.ch-card.solved {
  background: linear-gradient(180deg, rgba(74, 222, 128, 0.05), var(--bg-soft));
}

.ch-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 7px;
}

.diff {
  display: flex;
  gap: 3px;
}

.diff i {
  width: 16px;
  height: 3px;
  border-radius: 2px;
  background: #33404b;
}

.diff i.on {
  background: var(--brass);
}

.ch-card h3 {
  margin: 0 0 6px;
  font-size: 15px;
}

.ch-brief {
  font-size: 12.5px;
  margin: 0 0 10px;
  line-height: 1.7;
}

.cipher {
  font-size: 11px;
  color: var(--text-faint);
  letter-spacing: 2px;
  padding: 7px 10px;
  background: #0f1418;
  border-radius: 6px;
  word-break: break-all;
}

.ch-detail {
  margin-top: 14px;
  padding-top: 14px;
  border-top: 1px solid var(--line-soft);
}

.known {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(110px, 1fr));
  gap: 8px;
}

.kv {
  display: flex;
  flex-direction: column;
  gap: 1px;
  padding: 7px 10px;
  background: #131a20;
  border-radius: 6px;
}

.kv span {
  font-size: 10.5px;
  color: var(--text-faint);
}

.kv b {
  font-size: 12.5px;
  color: var(--text);
}

.side-panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.ach-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.ach {
  display: flex;
  gap: 9px;
  align-items: flex-start;
  padding: 7px 9px;
  border-radius: 7px;
  opacity: 0.45;
  background: #131a20;
}

.ach.unlocked {
  opacity: 1;
  background: rgba(210, 162, 76, 0.08);
}

.ach-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: #3a4753;
  margin-top: 5px;
  flex-shrink: 0;
}

.ach.unlocked .ach-dot {
  background: var(--brass);
  box-shadow: 0 0 9px rgba(210, 162, 76, 0.7);
}

.ach-body {
  display: flex;
  flex-direction: column;
}

.ach-name {
  font-size: 12.5px;
  color: var(--text);
}

.ach.unlocked .ach-name {
  color: var(--amber);
}

.ach-desc {
  font-size: 11px;
  color: var(--text-faint);
}

.ach-foot {
  margin-top: 10px;
  font-size: 11px;
  color: var(--text-faint);
  text-align: right;
}

.rec {
  display: flex;
  justify-content: space-between;
  padding: 6px 0;
  border-bottom: 1px solid var(--line-soft);
  font-size: 12px;
}

.rec-name {
  color: var(--text-dim);
}

.rec-state {
  color: var(--text-faint);
  font-family: var(--mono);
}

.rec-state.ok {
  color: var(--ok);
}

/* ---------- Time Trial ---------- */
.trial {
  margin: 4px 0 14px;
  padding: 10px 12px;
  border-radius: 8px;
  background: #0f1418;
  border: 1px solid var(--line-soft);
}

.trial.ok {
  border-color: rgba(74, 222, 128, 0.35);
}

.trial.over {
  border-color: rgba(248, 113, 113, 0.4);
}

.trial-head {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-wrap: wrap;
}

.trial-label {
  font-size: 10px;
  letter-spacing: 1.6px;
  color: var(--text-faint);
}

.trial-clock {
  font-size: 20px;
  font-weight: 700;
  color: var(--amber);
  font-variant-numeric: tabular-nums;
}

.trial.over .trial-clock {
  color: #f87171;
}

.trial-target {
  font-size: 11.5px;
  color: var(--text-faint);
  margin-left: auto;
}

.trial-bar {
  margin-top: 8px;
  height: 4px;
  border-radius: 3px;
  background: #232c34;
  overflow: hidden;
}

.trial-bar i {
  display: block;
  height: 100%;
  width: 0;
  border-radius: 3px;
  background: linear-gradient(90deg, var(--brass), var(--amber));
  transition: width 0.12s linear;
}

.trial.over .trial-bar i {
  background: linear-gradient(90deg, #b91c1c, #f87171);
}

.trial-result {
  margin-top: 8px;
  font-size: 12px;
  color: var(--text-dim);
}

.tier-金 {
  color: #f0c860;
}

.tier-银 {
  color: #b9c8d4;
}

.tier-铜 {
  color: #c08a5e;
}

.trial-rule {
  margin: 10px 0 0;
  padding-top: 8px;
  border-top: 1px solid var(--line-soft);
  font-size: 11px;
  color: var(--text-faint);
  line-height: 1.8;
}
</style>
