<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useEnigmaStore } from '../stores/enigma'
import api from '../api'

const store = useEnigmaStore()

const STEPS = [
  { n: 1, key: 'recon', title: '侦察', sub: '先看这段密文是什么形状' },
  { n: 2, key: 'assume', title: '假设', sub: '确定转子、环与反射器' },
  { n: 3, key: 'search', title: '搜索', sub: '跑完 17576 个起始位置' },
  { n: 4, key: 'verify', title: '验证', sub: '排名、回代与报告' },
]

const step = ref(1)
const ciphertext = ref('')
const crib = ref('WEATHER')

const cfg = ref({
  rotors: ['I', 'II', 'III'],
  rings: ['A', 'A', 'A'],
  reflector: 'B',
  plugboard: '',
})

const reconResult = ref(null)
const reconLoading = ref(false)

const preview = ref('')
const previewLoading = ref(false)

const taskId = ref('')
const progress = ref(null)
const searching = ref(false)
const pace = ref('fast')
let timer = null

const finalResult = ref(null)
const reportLoading = ref(false)

const prune = ref(null)
const pruneLoading = ref(false)
const cribResult = ref(null)
const cribLoading = ref(false)
const cribOffset = ref(0)

const manualPlain = ref('')

// ---- Bombe 完整版（菜单 + 插线板推导） ----
const bombeCrib = ref('ATTACKATDAWN')
const bombeOffset = ref('')
const bombeSearchOrders = ref(false)
const bombeMenu = ref(null)
const menuLoading = ref(false)
const bombeTaskId = ref('')
const bombeProgress = ref(null)
const bombeRunning = ref(false)
const bombeResult = ref(null)
let bombeTimer = null

const bombeMenuVerdict = computed(() => {
  if (!bombeMenu.value) return null
  if (!bombeMenu.value.viable) {
    return { cls: 'bad', text: '该位置存在「明密同字母」冲突，恩尼格玛不可能产生，直接排除' }
  }
  if (bombeMenu.value.length < 8 || bombeMenu.value.loops === 0) {
    return { cls: 'warn', text: '菜单偏薄：起始位置仍可能与已知词自洽，候选会很多（这正是「已知词要够长」的原因）' }
  }
  return { cls: 'info', text: '菜单约束足够密，错误起始位置大多会在传播途中出现矛盾' }
})

async function loadBombeMenu() {
  if (cleanLength.value < 5) {
    store.notify('先填入至少 5 个字母的密文', 'error')
    return
  }
  if (!bombeCrib.value.trim()) {
    store.notify('请输入猜测的明文片段', 'error')
    return
  }
  menuLoading.value = true
  try {
    const offset = bombeOffset.value === '' ? 0 : Number(bombeOffset.value)
    bombeMenu.value = await api.bombeMenu(activeCipher.value, bombeCrib.value, offset)
  } catch (e) {
    store.notify(e.message, 'error')
  } finally {
    menuLoading.value = false
  }
}

async function startBombeFull() {
  if (cleanLength.value < 10) {
    store.notify('Bombe 至少需要 10 个字母的密文', 'error')
    return
  }
  if (bombeCrib.value.trim().length < 4) {
    store.notify('已知词至少 4 个字母，太短无法约束', 'error')
    return
  }
  stopBombePolling()
  bombeResult.value = null
  bombeProgress.value = null
  bombeRunning.value = true
  try {
    const r = await api.bombeFull({
      ciphertext: activeCipher.value,
      crib: bombeCrib.value,
      offset: bombeOffset.value === '' ? null : Number(bombeOffset.value),
      config: cfg.value,
      search_orders: bombeSearchOrders.value,
      max_candidates: 10,
      time_limit: bombeSearchOrders.value ? 120 : 30,
    })
    bombeTaskId.value = r.task_id
    bombeTimer = setInterval(pollBombeFull, 300)
  } catch (e) {
    bombeRunning.value = false
    store.notify(e.message, 'error')
  }
}

async function pollBombeFull() {
  if (!bombeTaskId.value) return
  try {
    const p = await api.bombeFullProgress(bombeTaskId.value)
    bombeProgress.value = p
    if (p.status === 'done') {
      stopBombePolling()
      bombeRunning.value = false
      bombeResult.value = p.result
      if ((p.candidates || []).length && p.candidates.length <= 3) {
        api.unlock('bombe_operator').catch(() => {})
      }
    } else if (p.status === 'error') {
      stopBombePolling()
      bombeRunning.value = false
      store.notify(p.error || 'Bombe 运行失败', 'error')
    }
  } catch (e) {
    stopBombePolling()
    bombeRunning.value = false
    store.notify(e.message, 'error')
  }
}

function stopBombePolling() {
  if (bombeTimer) {
    clearInterval(bombeTimer)
    bombeTimer = null
  }
}

const cleanLength = computed(
  () => ciphertext.value.toUpperCase().replace(/[^A-Z]/g, '').length,
)

const icVerdict = computed(() => {
  if (!reconResult.value) return null
  const ic = reconResult.value.ic
  if (ic < 0.045) return { label: '接近随机', cls: 'bad', text: '字母分布被摊平了，这是多表替换的典型特征' }
  if (ic < 0.058) return { label: '居中', cls: 'warn', text: '样本可能偏短，或插线板与转子把频率打散了' }
  return { label: '接近自然语言', cls: 'ok', text: '频率结构还在，说明替换表相对固定' }
})

const maxCount = computed(() => {
  if (!reconResult.value) return 1
  return Math.max(...reconResult.value.distribution.map((d) => d.count), 1)
})

const placements = computed(() => prune.value?.placements || [])

const currentPlacement = computed(
  () => placements.value.find((p) => p.offset === cribOffset.value) || null,
)

const covered = computed(() => {
  const k = (prune.value?.crib || '').length
  const out = {}
  for (let i = 0; i < k; i++) out[cribOffset.value + i] = true
  return out
})

const activeCipher = computed(() =>
  ciphertext.value.toUpperCase().replace(/[^A-Z]/g, ''),
)

async function runRecon() {
  if (cleanLength.value < 5) {
    store.notify('至少需要 5 个字母的密文', 'error')
    return
  }
  reconLoading.value = true
  try {
    reconResult.value = await api.attackRecon(ciphertext.value)
    step.value = 1
  } catch (e) {
    store.notify(e.message, 'error')
  } finally {
    reconLoading.value = false
  }
}

async function runPreview() {
  if (!ciphertext.value.trim()) {
    store.notify('先填入密文', 'error')
    return
  }
  previewLoading.value = true
  try {
    const r = await api.decrypt({ ...cfg.value, positions: ['A', 'A', 'A'] }, ciphertext.value)
    preview.value = r.result.slice(0, 120)
  } catch (e) {
    store.notify(e.message, 'error')
  } finally {
    previewLoading.value = false
  }
}

async function startSearch() {
  if (cleanLength.value < 5) {
    store.notify('至少需要 5 个字母的密文', 'error')
    return
  }
  stopPolling()
  finalResult.value = null
  progress.value = null
  searching.value = true
  step.value = 3
  try {
    const r = await api.attackStart(ciphertext.value, cfg.value, 10, pace.value)
    taskId.value = r.task_id
    timer = setInterval(poll, 160)
  } catch (e) {
    searching.value = false
    store.notify(e.message, 'error')
  }
}

async function poll() {
  if (!taskId.value) return
  try {
    const p = await api.attackProgress(taskId.value)
    progress.value = p
    if (p.status === 'done') {
      stopPolling()
      searching.value = false
      finalResult.value = p
      step.value = 4
      api.unlock('first_break').catch(() => {})
    } else if (p.status === 'error') {
      stopPolling()
      searching.value = false
      store.notify(p.error || '搜索失败', 'error')
    }
  } catch (e) {
    stopPolling()
    searching.value = false
    store.notify(e.message, 'error')
  }
}

function stopPolling() {
  if (timer) {
    clearInterval(timer)
    timer = null
  }
}

async function runPrune() {
  if (!crib.value.trim()) {
    store.notify('请输入猜测的明文片段', 'error')
    return
  }
  if (!ciphertext.value.trim()) {
    store.notify('先填入密文', 'error')
    return
  }
  pruneLoading.value = true
  cribResult.value = null
  try {
    prune.value = await api.attackPrune(ciphertext.value, crib.value)
    const first = prune.value.placements.find((p) => p.possible)
    cribOffset.value = first ? first.offset : 0
  } catch (e) {
    store.notify(e.message, 'error')
  } finally {
    pruneLoading.value = false
  }
}

async function runCribSearch() {
  cribLoading.value = true
  try {
    cribResult.value = await api.attackCribCandidates(
      ciphertext.value,
      crib.value,
      cfg.value,
      8,
    )
  } catch (e) {
    store.notify(e.message, 'error')
  } finally {
    cribLoading.value = false
  }
}

async function useKey(positions) {
  try {
    const r = await api.decrypt({ ...cfg.value, positions: positions.split('') }, ciphertext.value)
    manualPlain.value = r.result
  } catch (e) {
    store.notify(e.message, 'error')
  }
}

async function makeReport() {
  if (!finalResult.value) return
  reportLoading.value = true
  try {
    const r = await api.attackReport({
      ciphertext: ciphertext.value,
      config: cfg.value,
      recon: reconResult.value || {},
      result: finalResult.value,
    })
    download(r.markdown, 'enigma-break-report.md')
    store.notify('报告已下载', 'ok')
  } catch (e) {
    store.notify(e.message, 'error')
  } finally {
    reportLoading.value = false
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

function fillFromSimulator() {
  if (!store.ciphertext) {
    store.notify('密码机上还没有密文', 'error')
    return
  }
  ciphertext.value = store.ciphertext
}

function pickOffset(offset) {
  cribOffset.value = offset
}

const fmt = (n) => (typeof n === 'number' ? n.toLocaleString('en-US') : n)

onMounted(() => {
  if (store.ciphertext) ciphertext.value = store.ciphertext
})

onBeforeUnmount(() => {
  stopPolling()
  stopBombePolling()
})
</script>

<template>
  <div class="page">
    <div class="page-head">
      <div>
        <h1>破解工作台</h1>
        <p>
          不是一键出答案。这里把一次真实的密钥恢复拆成侦察、假设、搜索、验证四步，
          每一步都能看见中间结果。
        </p>
      </div>
    </div>

    <div class="steps">
      <button
        v-for="s in STEPS"
        :key="s.key"
        class="step"
        :class="{ on: step === s.n, done: step > s.n }"
        @click="step = s.n"
      >
        <span class="step-n mono">{{ String(s.n).padStart(2, '0') }}</span>
        <span class="step-body">
          <span class="step-title">{{ s.title }}</span>
          <span class="step-sub">{{ s.sub }}</span>
        </span>
      </button>
    </div>

    <div class="grid grid-2">
      <div class="card">
        <div class="card-title">
          密文
          <span class="hint mono">{{ cleanLength }} 字母</span>
        </div>
        <textarea
          v-model="ciphertext"
          rows="4"
          placeholder="粘贴截获的密文，例如 PDQCBZEUQVINXKHZVTGLMK..."
        ></textarea>
        <div class="row" style="margin-top: 10px">
          <button class="sm ghost" @click="fillFromSimulator">取密码机上的密文</button>
          <button class="sm ghost" @click="ciphertext = ''">清空</button>
        </div>
      </div>

      <div class="card">
        <div class="card-title">已知配置</div>
        <div class="cfg-grid">
          <span class="cg-label">转子（左→右）</span>
          <div class="cg-inputs">
            <input v-model="cfg.rotors[0]" maxlength="4" />
            <input v-model="cfg.rotors[1]" maxlength="4" />
            <input v-model="cfg.rotors[2]" maxlength="4" />
          </div>

          <span class="cg-label">环设置</span>
          <div class="cg-inputs">
            <input v-model="cfg.rings[0]" maxlength="1" />
            <input v-model="cfg.rings[1]" maxlength="1" />
            <input v-model="cfg.rings[2]" maxlength="1" />
          </div>

          <span class="cg-label">反射器</span>
          <div class="cg-inputs">
            <input v-model="cfg.reflector" maxlength="6" style="flex: 0 0 76px" />
            <span class="cg-sep">插线板</span>
            <input v-model="cfg.plugboard" placeholder="AM FI" />
          </div>
        </div>
        <p class="tip">起始位置是未知量，由搜索去试；其余参数默认已知。</p>
      </div>
    </div>

    <div v-if="step === 1" class="card fade-up">
      <div class="card-title">第一步 · 侦察</div>
      <p>
        在动转子之前，先做不要钱的统计。重合指数（IC）衡量「随手抽两个字母恰好相同」的概率：
        英文约 0.0667，完全随机的 26 字母表约 0.0385。恩尼格玛每按一键就换一张替换表，
        所以它的 IC 会被压到接近随机——这本身就说明不能靠频率硬猜。
      </p>
      <div class="row" style="margin: 14px 0">
        <button class="primary" :disabled="reconLoading" @click="runRecon">
          {{ reconLoading ? '统计中…' : '开始侦察' }}
        </button>
        <span v-if="!reconResult" class="dim">需要至少 5 个字母</span>
      </div>

      <div v-if="reconResult" class="recon">
        <div class="ic-box">
          <div class="ic-head">
            <span class="dim">重合指数 IC</span>
            <span class="ic-val mono">{{ reconResult.ic }}</span>
            <span class="tag" :class="icVerdict.cls">{{ icVerdict.label }}</span>
          </div>
          <div class="ic-scale">
            <div class="ic-fill" :style="{ width: Math.min(100, (reconResult.ic / 0.08) * 100) + '%' }"></div>
            <span class="mark random" style="left: 48%">随机 0.0385</span>
            <span class="mark english" style="left: 83%">英文 0.0667</span>
          </div>
          <p class="ic-text">{{ icVerdict.text }}</p>
        </div>

        <div class="dist">
          <div class="dist-title dim">字母分布</div>
          <div class="bars">
            <div v-for="d in reconResult.distribution" :key="d.letter" class="bar-cell">
              <div class="bar-wrap">
                <div class="bar" :style="{ height: (d.count / maxCount) * 100 + '%' }"></div>
              </div>
              <span class="bar-lbl mono">{{ d.letter }}</span>
            </div>
          </div>
        </div>

        <div class="recon-facts">
          <div><span class="dim">长度</span><b class="mono">{{ reconResult.length }}</b></div>
          <div>
            <span class="dim">高频字母</span>
            <b class="mono">{{ reconResult.top_letters.slice(0, 5).map((x) => x.letter + x.count).join(' ') }}</b>
          </div>
          <div><span class="dim">重复三连</span><b class="mono">{{ reconResult.repeats.length }} 处</b></div>
        </div>

        <div class="note" style="margin-top: 14px">
          侦察给出的不是答案，而是「该用哪种攻击」。IC 接近随机并不代表无法破解，
          只说明必须利用结构——已知明文、自反性、或者穷举 17576 个起始位置。
        </div>
      </div>

      <div class="foot-row">
        <button class="primary" @click="step = 2">下一步：确定假设 →</button>
      </div>
    </div>

    <div v-if="step === 2" class="card fade-up">
      <div class="card-title">第二步 · 假设</div>
      <p>
        真实的密码分析很少从零开始。密钥本可能泄露了转子顺序与环设置，
        或者从一段已知报文里能推断出这些参数。上面填写的配置就是这一步的产物。
      </p>

      <div class="assume-grid">
        <div class="assume-item">
          <div class="a-title">转子顺序</div>
          <div class="a-val mono">{{ cfg.rotors.join('-') }}</div>
          <div class="a-note">决定每只转子的接线与缺口位置</div>
        </div>
        <div class="assume-item">
          <div class="a-title">环设置</div>
          <div class="a-val mono">{{ cfg.rings.join('') }}</div>
          <div class="a-note">决定字母环相对接线芯的偏移</div>
        </div>
        <div class="assume-item">
          <div class="a-title">反射器</div>
          <div class="a-val mono">{{ cfg.reflector }}</div>
          <div class="a-note">决定折返配对，同时排除固定点</div>
        </div>
        <div class="assume-item">
          <div class="a-title">插线板</div>
          <div class="a-val mono">{{ cfg.plugboard || '无' }}</div>
          <div class="a-note">本实验默认已知，真实场景通常未知</div>
        </div>
      </div>

      <div class="row" style="margin-top: 16px">
        <button class="ghost" :disabled="previewLoading" @click="runPreview">
          {{ previewLoading ? '试解中…' : '用这套配置试解一段' }}
        </button>
        <span class="dim">起始位置固定为 AAA，只用来判断配置方向对不对</span>
      </div>

      <div v-if="preview" class="preview mono">{{ preview }}</div>

      <div class="foot-row">
        <button class="ghost" @click="step = 1">← 返回侦察</button>
        <button class="primary" @click="step = 3">下一步：开始搜索 →</button>
      </div>
    </div>

    <div v-if="step === 3" class="card fade-up">
      <div class="card-title">第三步 · 搜索</div>
      <p>
        固定配置之后，未知量只剩三个转子的起始位置，一共 26³ = 17576 种。
        每试一个就用语言模型给解出的明文打分，分数最高的留在榜首。
      </p>

      <div class="row" style="margin: 14px 0">
        <button class="primary" :disabled="searching" @click="startSearch">
          {{ searching ? '扫描中…' : '启动 17576 密钥扫描' }}
        </button>
        <select v-model="pace" :disabled="searching" style="width: 148px">
          <option value="fast">极速（真实性能）</option>
          <option value="demo">演示 · 约 3 秒</option>
          <option value="slow">慢速 · 约 8 秒</option>
        </select>
        <span v-if="progress" class="dim mono">
          {{ fmt(progress.scanned) }} / {{ fmt(progress.total) }}
        </span>
      </div>

      <div v-if="progress" class="live">
        <div class="live-bar">
          <div class="live-fill" :style="{ width: progress.percent + '%' }"></div>
        </div>

        <div class="live-grid">
          <div class="live-item">
            <span class="dim">进度</span>
            <b class="mono">{{ progress.percent }}%</b>
          </div>
          <div class="live-item">
            <span class="dim">当前密钥</span>
            <b class="mono">{{ progress.current_key }}</b>
          </div>
          <div class="live-item">
            <span class="dim">最高得分</span>
            <b class="mono">{{ progress.best_score }}</b>
          </div>
          <div class="live-item">
            <span class="dim">速度 / 预计剩余</span>
            <b class="mono">
              {{ progress.pure_elapsed ? Math.round(progress.scanned / progress.pure_elapsed) : 0 }} /s ·
              {{ progress.eta }}s
            </b>
          </div>
        </div>

        <div class="live-best">
          <div class="lb-head">
            <span class="dim">当前最佳明文</span>
            <span class="mono gold">{{ progress.best_key }}</span>
          </div>
          <div class="lb-text mono">{{ progress.best_plaintext || '（还没有候选）' }}</div>
        </div>

        <div v-if="progress.status === 'done'" class="done-note">
          扫描完成，墙钟 {{ progress.elapsed }} 秒；纯计算
          {{ progress.pure_elapsed }} 秒，吞吐
          {{ fmt(progress.keys_per_second) }} 密钥/秒。
        </div>
      </div>

      <div class="foot-row">
        <button class="ghost" @click="step = 2">← 返回假设</button>
        <button class="primary" :disabled="!finalResult" @click="step = 4">查看验证结果 →</button>
      </div>
    </div>

    <div v-if="step === 4" class="card fade-up">
      <div class="card-title">第四步 · 验证</div>

      <div v-if="!finalResult" class="empty">
        还没有搜索结果。先回到第三步跑完 17576 个起始位置。
        <div class="row" style="margin-top: 12px">
          <button class="primary" @click="step = 3">去搜索</button>
        </div>
      </div>

      <template v-else>
        <div class="verdict">
          <div class="v-left">
            <span class="dim">最优密钥</span>
            <div class="v-key mono">{{ finalResult.best_key }}</div>
          </div>
          <div class="v-right">
            <div class="v-metric">
              <span class="dim">得分</span><b class="mono">{{ finalResult.best_score }}</b>
            </div>
            <div class="v-metric">
              <span class="dim">与次优差距</span>
              <b class="mono">
                {{
                  finalResult.candidates.length > 1
                    ? (finalResult.candidates[0].score - finalResult.candidates[1].score).toFixed(3)
                    : '—'
                }}
              </b>
            </div>
            <div class="v-metric">
              <span class="dim">耗时</span><b class="mono">{{ finalResult.elapsed }}s</b>
            </div>
          </div>
        </div>

        <div class="plain-box">
          <div class="pb-head">
            <span class="dim">还原明文</span>
            <button class="sm ghost" @click="download(finalResult.best_plaintext, 'plaintext.txt')">
              导出
            </button>
          </div>
          <div class="pb-text mono">{{ finalResult.best_plaintext }}</div>
        </div>

        <div class="card-title" style="margin-top: 22px">候选排名</div>
        <table class="data">
          <thead>
            <tr>
              <th style="width: 44px">#</th>
              <th style="width: 100px">起始位置</th>
              <th style="width: 100px">得分</th>
              <th>候选明文</th>
              <th style="width: 76px"></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(c, i) in finalResult.candidates" :key="c.positions + i">
              <td class="mono dim">{{ i + 1 }}</td>
              <td class="mono">{{ c.positions }}</td>
              <td class="mono">{{ c.score }}</td>
              <td class="mono clip">{{ c.plaintext.slice(0, 80) }}</td>
              <td>
                <button class="sm ghost" @click="useKey(c.positions)">回代</button>
              </td>
            </tr>
          </tbody>
        </table>

        <div v-if="manualPlain" class="manual">
          <div class="pb-head">
            <span class="dim">回代结果（使用该候选密钥）</span>
          </div>
          <div class="pb-text mono">{{ manualPlain }}</div>
        </div>

        <div class="row" style="margin-top: 16px">
          <button class="primary" :disabled="reportLoading" @click="makeReport">
            {{ reportLoading ? '生成中…' : '下载破解报告（Markdown）' }}
          </button>
          <button class="ghost" @click="startSearch">再跑一次</button>
        </div>
      </template>

      <div class="foot-row">
        <button class="ghost" @click="step = 3">← 返回搜索</button>
      </div>
    </div>

    <div class="card">
      <div class="card-title">
        Crib 尺 · 已知明文定位
        <span class="hint">恩尼格玛永远不会把字母加密成它自己</span>
      </div>
      <p>
        猜一个可能出现在明文里的词，把它在密文上滑动。只要某位置上「明文与密文出现同一字母」，
        这个位置就必然不成立——一次滑完就能砍掉一大半候选。
      </p>

      <div class="row" style="margin: 12px 0">
        <label class="field" style="width: 220px">
          <span>猜测的明文片段</span>
          <input v-model="crib" maxlength="20" placeholder="WEATHER" />
        </label>
        <button class="primary" :disabled="pruneLoading" @click="runPrune">
          {{ pruneLoading ? '计算中…' : '滑动检查' }}
        </button>
      </div>

      <div v-if="prune" class="crib-tool">
        <div class="crib-summary">
          <div><span class="dim">总偏移</span><b class="mono">{{ prune.total_offsets }}</b></div>
          <div><span class="dim">仍然可能</span><b class="mono ok">{{ prune.viable_offsets }}</b></div>
          <div><span class="dim">被排除</span><b class="mono bad">{{ prune.eliminated }}</b></div>
          <div><span class="dim">剪枝率</span><b class="mono">{{ (prune.elimination_ratio * 100).toFixed(1) }}%</b></div>
        </div>

        <div class="crib-band">
          <button
            v-for="p in placements"
            :key="p.offset"
            class="band-cell"
            :class="{ ok: p.possible, bad: !p.possible, on: cribOffset === p.offset }"
            :title="`偏移 ${p.offset}${p.possible ? ' · 可能' : ' · 冲突'}`"
            @click="pickOffset(p.offset)"
          ></button>
        </div>

        <div class="crib-view">
          <div class="cv-label dim">密文与尺子</div>
          <div class="cv-text mono">
            <span
              v-for="(ch, i) in activeCipher.split('')"
              :key="i"
              class="cv-ch"
              :class="{
                cover: covered[i],
                clash:
                  covered[i] &&
                  currentPlacement &&
                  currentPlacement.clashes.some((c) => c.index === i - cribOffset),
              }"
            >{{ ch }}</span>
          </div>
          <div class="cv-rule">
            偏移 <b class="mono">{{ cribOffset }}</b>
            <template v-if="currentPlacement">
              <span v-if="currentPlacement.possible" class="tag ok">这个位置可行</span>
              <span v-else class="tag bad">
                {{ currentPlacement.clashes.length }} 处冲突：{{
                  currentPlacement.clashes.map((c) => `${c.letter}@${c.index}`).join(' ')
                }}
              </span>
            </template>
          </div>
        </div>

        <div class="row" style="margin-top: 12px">
          <button class="ghost" :disabled="cribLoading" @click="runCribSearch">
            {{ cribLoading ? '筛选中…' : '在这个词的全部可行位置上筛密钥' }}
          </button>
          <span class="dim">每个偏移都要跑一遍 17576，稍慢</span>
        </div>

        <div v-if="cribResult" class="crib-result">
          <div class="card-title" style="margin-top: 16px">剪枝过程</div>
          <table class="data">
            <thead>
              <tr>
                <th>偏移</th>
                <th>该位置的密文片段</th>
                <th>检查密钥数</th>
                <th>存活候选</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="s in cribResult.steps" :key="s.offset">
                <td class="mono">{{ s.offset }}</td>
                <td class="mono">{{ s.match_text }}</td>
                <td class="mono dim">{{ fmt(s.checked) }}</td>
                <td class="mono" :class="s.survivors ? 'ok' : 'dim'">{{ s.survivors }}</td>
              </tr>
            </tbody>
          </table>
          <div class="note" style="margin-top: 12px">
            全部偏移合计只剩 <b>{{ cribResult.candidate_count }}</b> 个候选密钥。
            <template v-if="cribResult.candidates.length">
              其中一个解出的明文是：
              <span class="mono">{{ cribResult.candidates[0].plaintext.slice(0, 90) }}</span>
            </template>
          </div>
        </div>
      </div>
    </div>

    <div class="card">
      <div class="card-title">
        Bombe 完整版 · 未知插线板
        <span class="hint">菜单 + 环路传播，由结构反推插线板</span>
      </div>
      <p>
        Bombe Lite 假设插线板已知；真实破译时插线板恰恰是未知的。图灵的做法是把已知词
        与密文的字母对应连成一张「菜单」，再沿环路传递「某字母一定插到某字母」的结论：
        一旦出现矛盾，该起始位置立刻被排除。下面的实现正是这一过程——它不依赖语言模型，
        而是靠结构自洽筛选，并顺手把菜单涉及的插线板接线推导出来。
      </p>

      <div class="row" style="margin: 12px 0">
        <label class="field" style="width: 220px">
          <span>已知词（越长越好）</span>
          <input v-model="bombeCrib" maxlength="20" placeholder="ATTACKATDAWN" />
        </label>
        <label class="field" style="width: 170px">
          <span>起始位置（空 = 全部可行位置）</span>
          <input v-model="bombeOffset" type="number" min="0" placeholder="自动" />
        </label>
        <label class="row" style="gap: 6px; align-items: center">
          <input v-model="bombeSearchOrders" type="checkbox" style="width: 15px; height: 15px" />
          <span class="dim">同时搜索 60 种转子顺序（慢）</span>
        </label>
      </div>

      <div class="row">
        <button class="ghost" :disabled="menuLoading" @click="loadBombeMenu">
          {{ menuLoading ? '构造中…' : '先看菜单' }}
        </button>
        <button class="primary" :disabled="bombeRunning" @click="startBombeFull">
          {{ bombeRunning ? '推导中…' : '启动 Bombe' }}
        </button>
        <span v-if="bombeProgress" class="dim mono">
          {{ fmt(bombeProgress.scanned) }} / {{ fmt(bombeProgress.total) }} ·
          已排除 {{ fmt(bombeProgress.contradictions) }} · 候选 {{ bombeProgress.found }}
        </span>
      </div>

      <div v-if="bombeMenu" class="bombe-menu" style="margin-top: 14px">
        <div class="bm-facts">
          <div><span class="dim">已知词</span><b class="mono">{{ bombeMenu.crib }} @ {{ bombeMenu.offset }}</b></div>
          <div><span class="dim">对应边</span><b class="mono">{{ bombeMenu.edges.length }}</b></div>
          <div><span class="dim">涉及字母</span><b class="mono">{{ bombeMenu.letter_count }}</b></div>
          <div><span class="dim">独立环</span><b class="mono">{{ bombeMenu.loops }}</b></div>
          <div><span class="dim">自环冲突</span><b class="mono" :class="bombeMenu.clashes ? 'bad' : 'ok'">{{ bombeMenu.clashes }}</b></div>
        </div>
        <div v-if="bombeMenuVerdict" class="note" :class="bombeMenuVerdict.cls" style="margin-top: 10px">
          {{ bombeMenuVerdict.text }}
        </div>
        <div class="bm-edges mono">
          <span v-for="(e, i) in bombeMenu.edges" :key="i" class="bm-edge">
            {{ e.letters[0] }}–{{ e.letters[1] }}<em>{{ e.positions.join(',') }}</em>
          </span>
        </div>
      </div>

      <div v-if="bombeProgress" class="live" style="margin-top: 14px">
        <div class="live-bar">
          <div class="live-fill" :style="{ width: bombeProgress.percent + '%' }"></div>
        </div>
        <div class="live-grid">
          <div class="live-item">
            <span class="dim">进度</span><b class="mono">{{ bombeProgress.percent }}%</b>
          </div>
          <div class="live-item">
            <span class="dim">当前密钥</span><b class="mono">{{ bombeProgress.current_key || '—' }}</b>
          </div>
          <div class="live-item">
            <span class="dim">已排除位置</span><b class="mono">{{ fmt(bombeProgress.contradictions) }}</b>
          </div>
          <div class="live-item">
            <span class="dim">耗时</span><b class="mono">{{ bombeProgress.elapsed }}s</b>
          </div>
        </div>
      </div>

      <div v-if="bombeResult" class="bombe-result">
        <div class="note info" style="margin-top: 12px">
          扫描 {{ fmt(bombeResult.scanned) }} 个起始位置，其中
          <b>{{ fmt(bombeResult.contradictions) }}</b> 个因结构矛盾被排除，
          剩下 <b>{{ bombeResult.candidate_count }}</b> 个候选（已按 n-gram 得分排序）。
          耗时 {{ bombeResult.elapsed }} 秒。
        </div>

        <table class="data" style="margin-top: 12px">
          <thead>
            <tr>
              <th style="width: 44px">#</th>
              <th style="width: 96px">起始位置</th>
              <th style="width: 210px">推导出的插线板</th>
              <th style="width: 80px">得分</th>
              <th>明文预览</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(c, i) in bombeResult.candidates" :key="c.positions + i">
              <td class="mono dim">{{ i + 1 }}</td>
              <td class="mono">{{ c.positions }}</td>
              <td class="mono">{{ c.plugboard }}</td>
              <td class="mono">{{ c.score }}</td>
              <td class="mono clip">{{ c.plaintext.slice(0, 70) }}</td>
            </tr>
          </tbody>
        </table>

        <div v-if="!bombeResult.candidates.length" class="empty">
          没有候选存活。检查已知词是否真的出现在密文中，或转子 / 环 / 反射器是否填错。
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

.steps {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 16px;
}

.step {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 11px 13px;
  border-radius: 9px;
  border: 1px solid var(--line);
  background: linear-gradient(180deg, #1b242b, #161d23);
  text-align: left;
  transition: all 0.16s;
}

.step-n {
  font-size: 15px;
  color: var(--text-faint);
  font-weight: 700;
}

.step-body {
  display: flex;
  flex-direction: column;
  line-height: 1.3;
  min-width: 0;
}

.step-title {
  font-size: 13px;
  color: var(--text);
}

.step-sub {
  font-size: 10.5px;
  color: var(--text-faint);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.step.on {
  border-color: var(--brass);
  background: rgba(210, 162, 76, 0.1);
}

.step.on .step-n,
.step.on .step-title {
  color: var(--amber);
}

.step.done .step-n {
  color: var(--ok);
}

.tip {
  margin: 10px 0 0;
  font-size: 11.5px;
  color: var(--text-faint);
}

.cfg-grid {
  display: grid;
  grid-template-columns: 92px minmax(0, 1fr);
  gap: 10px 12px;
  align-items: center;
}

.cg-label {
  font-size: 11.5px;
  color: var(--text-faint);
}

.cg-inputs {
  display: flex;
  gap: 6px;
  min-width: 0;
  align-items: center;
}

.cg-inputs input {
  flex: 1 1 0;
  width: 0;
  min-width: 0;
  text-align: center;
  font-family: var(--mono);
  font-weight: 700;
  color: var(--amber);
  text-transform: uppercase;
}

.cg-sep {
  font-size: 11px;
  color: var(--text-faint);
  white-space: nowrap;
}

.foot-row {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  margin-top: 20px;
  padding-top: 14px;
  border-top: 1px solid var(--line-soft);
}

.recon {
  display: grid;
  gap: 16px;
}

.ic-box {
  padding: 14px;
  border-radius: 9px;
  background: #131a20;
  border: 1px solid var(--line-soft);
}

.ic-head {
  display: flex;
  align-items: baseline;
  gap: 10px;
}

.ic-val {
  font-size: 24px;
  color: var(--amber);
  font-weight: 700;
}

.ic-scale {
  position: relative;
  height: 8px;
  border-radius: 4px;
  background: #0e1317;
  margin: 14px 0 20px;
}

.ic-fill {
  height: 100%;
  border-radius: 4px;
  background: linear-gradient(90deg, #4ade80, #fbbf24, #f87171);
  transition: width 0.4s;
}

.mark {
  position: absolute;
  top: 12px;
  font-size: 9.5px;
  color: var(--text-faint);
  transform: translateX(-50%);
  white-space: nowrap;
}

.ic-text {
  margin: 8px 0 0;
  font-size: 12.5px;
}

.dist-title {
  font-size: 11.5px;
  margin-bottom: 8px;
}

.bars {
  display: flex;
  gap: 2px;
  align-items: flex-end;
  height: 90px;
}

.bar-cell {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  height: 100%;
}

.bar-wrap {
  flex: 1;
  width: 100%;
  display: flex;
  align-items: flex-end;
  background: #10161b;
  border-radius: 2px;
  overflow: hidden;
}

.bar {
  width: 100%;
  background: linear-gradient(180deg, var(--brass), #8a6526);
  min-height: 1px;
  transition: height 0.3s;
}

.bar-lbl {
  font-size: 7px;
  color: var(--text-faint);
}

.recon-facts {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}

.recon-facts div {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 9px 12px;
  border-radius: 7px;
  background: #131a20;
  border: 1px solid var(--line-soft);
  font-size: 12px;
}

.assume-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 12px;
  margin-top: 16px;
}

.assume-item {
  padding: 12px;
  border-radius: 8px;
  background: #131a20;
  border: 1px solid var(--line-soft);
}

.a-title {
  font-size: 11px;
  color: var(--text-faint);
}

.a-val {
  font-size: 18px;
  color: var(--amber);
  margin: 3px 0 5px;
}

.a-note {
  font-size: 10.5px;
  color: var(--text-faint);
  line-height: 1.5;
}

.preview {
  margin-top: 12px;
  padding: 12px;
  border-radius: 8px;
  background: #0f1418;
  border: 1px solid var(--line-soft);
  font-size: 13px;
  letter-spacing: 1.6px;
  color: var(--text-dim);
  word-break: break-all;
  line-height: 1.8;
}

.live {
  margin-top: 16px;
  padding: 14px;
  border-radius: 9px;
  background: #131a20;
  border: 1px solid var(--line-soft);
}

.live-bar {
  height: 6px;
  border-radius: 3px;
  background: #0e1317;
  overflow: hidden;
}

.live-fill {
  height: 100%;
  background: linear-gradient(90deg, var(--brass-soft), var(--amber));
  transition: width 0.16s linear;
}

.live-grid {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 10px;
  margin: 14px 0;
}

.live-item {
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 11.5px;
}

.live-item b {
  color: var(--amber);
  font-size: 14px;
}

.live-best {
  padding: 11px 13px;
  border-radius: 8px;
  background: #0f1418;
  border: 1px dashed var(--line);
}

.lb-head {
  display: flex;
  justify-content: space-between;
  font-size: 11px;
  margin-bottom: 5px;
}

.lb-text {
  font-size: 13px;
  letter-spacing: 1.4px;
  color: var(--text);
  word-break: break-all;
  line-height: 1.8;
  min-height: 24px;
}

.gold {
  color: var(--amber);
}

.done-note {
  margin-top: 12px;
  font-size: 12px;
  color: var(--ok);
}

.empty {
  padding: 30px 0;
  text-align: center;
  color: var(--text-faint);
}

.verdict {
  display: flex;
  justify-content: space-between;
  gap: 20px;
  padding: 16px;
  border-radius: 9px;
  background: linear-gradient(120deg, rgba(210, 162, 76, 0.12), rgba(210, 162, 76, 0.02));
  border: 1px solid rgba(210, 162, 76, 0.35);
  flex-wrap: wrap;
}

.v-key {
  font-size: 30px;
  color: var(--amber);
  font-weight: 700;
  letter-spacing: 4px;
}

.v-right {
  display: flex;
  gap: 26px;
  align-items: center;
}

.v-metric {
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 11px;
}

.v-metric b {
  font-size: 16px;
  color: var(--text);
}

.plain-box,
.manual {
  margin-top: 14px;
  padding: 12px 14px;
  border-radius: 8px;
  background: #0f1418;
  border: 1px solid var(--line-soft);
}

.pb-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 11px;
  margin-bottom: 6px;
}

.pb-text {
  font-size: 13px;
  letter-spacing: 1.8px;
  color: var(--text);
  word-break: break-all;
  line-height: 1.9;
}

.clip {
  max-width: 320px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: var(--text-dim);
}

.crib-tool {
  margin-top: 10px;
}

.bombe-menu {
  padding: 12px 14px;
  border-radius: 9px;
  background: #131a20;
  border: 1px solid var(--line-soft);
}

.bm-facts {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 10px;
}

.bm-facts div {
  display: flex;
  flex-direction: column;
  gap: 2px;
  font-size: 11px;
}

.bm-facts b {
  font-size: 15px;
  color: var(--text);
}

.bm-edges {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 10px;
}

.bm-edge {
  padding: 2px 7px;
  border-radius: 5px;
  border: 1px solid var(--line-soft);
  background: #0f1418;
  font-size: 11.5px;
  color: var(--text-dim);
}

.bm-edge em {
  margin-left: 5px;
  font-style: normal;
  color: var(--text-faint);
}

@media (max-width: 980px) {
  .bm-facts {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

.crib-summary {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 10px;
  margin-bottom: 12px;
}

.crib-summary div {
  display: flex;
  flex-direction: column;
  gap: 1px;
  padding: 8px 11px;
  border-radius: 7px;
  background: #131a20;
  border: 1px solid var(--line-soft);
  font-size: 11px;
}

.crib-summary b {
  font-size: 16px;
  color: var(--text);
}

.ok {
  color: var(--ok) !important;
}

.bad {
  color: var(--bad) !important;
}

.crib-band {
  display: flex;
  gap: 1px;
  height: 16px;
  margin-bottom: 12px;
}

.band-cell {
  flex: 1;
  padding: 0;
  border: none;
  border-radius: 1px;
  background: #24303a;
  cursor: pointer;
  min-width: 2px;
}

.band-cell.ok {
  background: rgba(74, 222, 128, 0.4);
}

.band-cell.bad {
  background: rgba(248, 113, 113, 0.3);
}

.band-cell.on {
  outline: 1px solid var(--amber);
  outline-offset: 1px;
}

.crib-view {
  padding: 12px;
  border-radius: 8px;
  background: #0f1418;
  border: 1px solid var(--line-soft);
}

.cv-label {
  font-size: 10.5px;
  margin-bottom: 6px;
}

.cv-text {
  font-size: 13px;
  letter-spacing: 2px;
  word-break: break-all;
  line-height: 2;
}

.cv-ch {
  color: var(--text-faint);
  padding: 1px 0;
}

.cv-ch.cover {
  color: var(--amber);
  background: rgba(210, 162, 76, 0.13);
}

.cv-ch.clash {
  color: var(--bad);
  background: rgba(248, 113, 113, 0.18);
  text-decoration: underline;
}

.cv-rule {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 8px;
  font-size: 12px;
  color: var(--text-dim);
}

.cv-rule b {
  color: var(--amber);
}

.crib-result {
  margin-top: 6px;
}

.fade-up {
  animation: fadeUp 0.26s ease both;
}
</style>
