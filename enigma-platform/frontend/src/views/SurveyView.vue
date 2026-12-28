<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useEnigmaStore } from '../stores/enigma'
import api from '../api'

const store = useEnigmaStore()

const items = ref([])
const susItems = ref([])
const roles = ref(['学生', '教师', '其他'])

const role = ref('学生')
const pre = reactive({})
const post = reactive({})
const sus = ref([])
const overall = ref(4)
const comment = ref('')

const submitting = ref(false)
const submitted = ref(false)
const summary = ref(null)
const loading = ref(false)
const exporting = ref(false)

const scaleLabels = ['完全不同意', '不同意', '一般', '同意', '完全同意']

function initAnswers() {
  for (const item of items.value) {
    pre[item.key] = 3
    post[item.key] = 3
  }
  sus.value = new Array(susItems.value.length).fill(3)
  if (!susItems.value.length) sus.value = new Array(10).fill(3)
}

async function loadQuestions() {
  try {
    const data = await api.surveyQuestions()
    items.value = data.items
    susItems.value = data.sus_items
    roles.value = data.roles
    initAnswers()
  } catch (e) {
    store.notify(e.message, 'error')
  }
}

async function loadSummary() {
  loading.value = true
  try {
    summary.value = await api.surveySummary()
  } catch (e) {
    store.notify(e.message, 'error')
  } finally {
    loading.value = false
  }
}

async function submit() {
  submitting.value = true
  try {
    await api.submitSurvey({
      role: role.value,
      pre: { ...pre },
      post: { ...post },
      sus: [...sus.value],
      overall: overall.value,
      comment: comment.value,
    })
    submitted.value = true
    store.notify('问卷已提交，感谢反馈', 'ok')
    await loadSummary()
  } catch (e) {
    store.notify(e.message, 'error')
  } finally {
    submitting.value = false
  }
}

function resetForm() {
  initAnswers()
  comment.value = ''
  overall.value = 4
  submitted.value = false
}

async function exportReport() {
  exporting.value = true
  try {
    const r = await api.exportSurvey()
    download(r.markdown, 'enigma-survey-report.md')
    store.notify('调查报告已下载', 'ok')
  } catch (e) {
    store.notify(e.message, 'error')
  } finally {
    exporting.value = false
  }
}

async function clearAll() {
  if (!window.confirm('确定清空全部问卷数据？此操作不可撤销。')) return
  try {
    await api.clearSurvey()
    await loadSummary()
    store.notify('问卷数据已清空', 'ok')
  } catch (e) {
    store.notify(e.message, 'error')
  }
}

function download(text, filename) {
  const blob = new Blob([text], { type: 'text/markdown;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

const pct = (value) => `${((Number(value || 0) / 5) * 100).toFixed(0)}%`

const gainClass = (gain) => {
  if (gain === null || gain === undefined) return ''
  if (gain >= 1) return 'ok'
  if (gain > 0) return 'warn'
  return 'bad'
}

onMounted(async () => {
  await loadQuestions()
  await loadSummary()
})

const canSubmit = computed(
  () => items.value.length && sus.value.length === susItems.value.length,
)
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>教学效果与可用性调查</h1>
        <p>
          这一页对应毕业设计方案里的「教学效果测试」：同一组理解度题项在使用平台前后各答一次，
          差值反映平台对概念理解的即时影响；可用性部分采用 SUS 量表，10 题换算成 0~100 分。
          问卷只做描述统计，用于评估教学辅助效果，不做严格的教育学实验。
        </p>
      </div>
    </div>

    <div class="card">
      <div class="card-title">填写问卷<span class="hint">1 分 = 完全不同意，5 分 = 完全同意</span></div>

      <div class="row" style="margin-bottom: 14px">
        <label class="field" style="width: 160px">
          <span>填写人身份</span>
          <select v-model="role">
            <option v-for="r in roles" :key="r" :value="r">{{ r }}</option>
          </select>
        </label>
        <span class="dim">建议由同一批同学在课堂实验前后各填写一次</span>
      </div>

      <table class="data">
        <thead>
          <tr>
            <th>概念理解（自评）</th>
            <th style="width: 220px">使用平台之前</th>
            <th style="width: 220px">使用平台之后</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="item in items" :key="item.key">
            <td>{{ item.question }}</td>
            <td>
              <div class="chips">
                <button
                  v-for="v in 5"
                  :key="'pre' + item.key + v"
                  class="chip"
                  :class="{ on: pre[item.key] === v }"
                  @click="pre[item.key] = v"
                >{{ v }}</button>
              </div>
            </td>
            <td>
              <div class="chips">
                <button
                  v-for="v in 5"
                  :key="'post' + item.key + v"
                  class="chip"
                  :class="{ on: post[item.key] === v }"
                  @click="post[item.key] = v"
                >{{ v }}</button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>

      <div class="card-title" style="margin-top: 22px">
        系统可用性（SUS）
        <span class="hint">奇数题正向计分，偶数题反向计分</span>
      </div>
      <div class="sus-list">
        <div v-for="(text, i) in susItems" :key="'sus' + i" class="sus-item">
          <span class="sus-text">{{ i + 1 }}. {{ text }}</span>
          <div class="chips">
            <button
              v-for="v in 5"
              :key="'sus' + i + v"
              class="chip"
              :class="{ on: sus[i] === v }"
              :title="scaleLabels[v - 1]"
              @click="sus[i] = v"
            >{{ v }}</button>
          </div>
        </div>
      </div>

      <div class="row" style="margin-top: 18px; align-items: flex-end">
        <label class="field" style="width: 150px">
          <span>总体评价（1~5）</span>
          <select v-model.number="overall">
            <option v-for="v in 5" :key="'ov' + v" :value="v">{{ v }} 分</option>
          </select>
        </label>
        <label class="field" style="flex: 1; min-width: 260px">
          <span>意见与建议（可选）</span>
          <input v-model="comment" placeholder="例如：信号路径动画很有帮助；希望能导出实验报告" />
        </label>
      </div>

      <div class="row" style="margin-top: 16px">
        <button class="primary" :disabled="submitting || !canSubmit" @click="submit">
          {{ submitting ? '提交中…' : '提交问卷' }}
        </button>
        <button class="ghost" @click="resetForm">重填</button>
        <span v-if="submitted" class="tag ok">已提交，可继续填写下一份</span>
      </div>
    </div>

    <div class="card" style="margin-top: 16px">
      <div class="card-title">
        统计结果
        <span class="hint mono">{{ summary ? summary.n : 0 }} 份有效问卷</span>
      </div>

      <div v-if="!summary || summary.n === 0" class="empty">
        还没有问卷数据。先在上方提交一份，这里就会给出前后测均值与 SUS 得分。
      </div>

      <template v-else>
        <div class="stat-grid">
          <div class="stat">
            <span class="dim">使用前均值</span>
            <b class="mono">{{ summary.pre_mean }}</b>
          </div>
          <div class="stat">
            <span class="dim">使用后均值</span>
            <b class="mono">{{ summary.post_mean }}</b>
          </div>
          <div class="stat">
            <span class="dim">平均提升</span>
            <b class="mono" :class="gainClass(summary.gain)">+{{ summary.gain }}</b>
          </div>
          <div class="stat">
            <span class="dim">SUS 得分</span>
            <b class="mono">{{ summary.sus.mean }}<em>{{ summary.sus.grade }}</em></b>
          </div>
          <div class="stat">
            <span class="dim">总体评价</span>
            <b class="mono">{{ summary.overall_mean }} / 5</b>
          </div>
        </div>

        <table class="data" style="margin-top: 16px">
          <thead>
            <tr>
              <th>题项</th>
              <th style="width: 90px">使用前</th>
              <th style="width: 90px">使用后</th>
              <th style="width: 70px">提升</th>
              <th style="width: 260px">对比</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in summary.items" :key="item.key">
              <td>{{ item.question }}</td>
              <td class="mono dim">{{ item.pre_mean }}</td>
              <td class="mono">{{ item.post_mean }}</td>
              <td class="mono" :class="gainClass(item.gain)">+{{ item.gain }}</td>
              <td>
                <div class="dual-bar">
                  <div class="db-pre" :style="{ width: pct(item.pre_mean) }"></div>
                  <div class="db-post" :style="{ width: pct(item.post_mean) }"></div>
                </div>
              </td>
            </tr>
          </tbody>
        </table>

        <div v-if="Object.keys(summary.by_role).length" class="role-row">
          <span v-for="(data, name) in summary.by_role" :key="name" class="tag brass">
            {{ name }}：{{ data.n }} 人 · 后测 {{ data.post_mean }} · SUS {{ data.sus_mean }}
          </span>
        </div>

        <div v-if="summary.comments.length" class="comments">
          <div class="comments-title dim">开放建议</div>
          <div v-for="(c, i) in summary.comments" :key="i" class="comment-item">
            <span class="tag">{{ c.role }}</span>
            <span>{{ c.comment }}</span>
          </div>
        </div>

        <div class="row" style="margin-top: 16px">
          <button class="primary" :disabled="exporting" @click="exportReport">
            {{ exporting ? '生成中…' : '导出调查报告（Markdown）' }}
          </button>
          <button class="ghost danger" @click="clearAll">清空问卷数据</button>
          <span class="dim">SUS 评价：≥85 优秀 · 72~85 良好 · 51~72 尚可</span>
        </div>
      </template>
    </div>
  </div>
</template>

<style scoped>
.page-head {
  margin-bottom: 18px;
}

.dim {
  color: var(--text-faint);
}

.hint {
  margin-left: auto;
  font-size: 11px;
  color: var(--text-faint);
  text-transform: none;
  letter-spacing: 0;
}

.chips {
  display: flex;
  gap: 5px;
}

.chip {
  width: 34px;
  padding: 4px 0;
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

.sus-list {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.sus-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 6px 10px;
  border-radius: 7px;
  background: #131a20;
  border: 1px solid var(--line-soft);
  font-size: 12.5px;
  color: var(--text-dim);
}

.sus-text {
  min-width: 0;
}

.stat-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 10px;
}

.stat {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 10px 12px;
  border-radius: 8px;
  background: #131a20;
  border: 1px solid var(--line-soft);
  font-size: 11px;
}

.stat b {
  font-size: 19px;
  color: var(--text);
}

.stat em {
  margin-left: 6px;
  font-style: normal;
  font-size: 11px;
  color: var(--brass);
}

.dual-bar {
  position: relative;
  height: 16px;
  border-radius: 4px;
  background: #0f1418;
}

.db-pre,
.db-post {
  position: absolute;
  left: 0;
  height: 7px;
  border-radius: 4px;
}

.db-pre {
  top: 1px;
  background: #3f4d5a;
}

.db-post {
  bottom: 1px;
  background: linear-gradient(90deg, #b8893a, #e0b25a);
}

.role-row {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-top: 14px;
}

.comments {
  margin-top: 16px;
}

.comments-title {
  font-size: 11.5px;
  margin-bottom: 8px;
}

.comment-item {
  display: flex;
  gap: 8px;
  align-items: baseline;
  font-size: 12.5px;
  color: var(--text-dim);
  padding: 4px 0;
  border-bottom: 1px solid var(--line-soft);
}

.empty {
  font-size: 12.5px;
  color: var(--text-faint);
  padding: 10px 0;
}

.ok {
  color: var(--ok) !important;
}

.warn {
  color: var(--warn) !important;
}

.bad {
  color: var(--bad) !important;
}

@media (max-width: 980px) {
  .stat-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
