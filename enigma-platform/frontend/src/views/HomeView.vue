<script setup>
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import api from '../api'
import { useEnigmaStore } from '../stores/enigma'

const router = useRouter()
const store = useEnigmaStore()
const stats = ref({})
const prog = ref({ solved: 0, total: 3 })

const modules = [
  {
    to: '/simulator',
    title: '可交互密码机',
    desc: '键盘、灯板、插线板，按键即见信号穿行。',
    tag: '操作',
  },
  {
    to: '/teaching',
    title: '实验台',
    desc: '八个实验，带目的、步骤与可导出的记录。',
    tag: '实验',
  },
  {
    to: '/analysis',
    title: '破解工作台',
    desc: '四步攻击，实时看见密钥被逐个排除。',
    tag: '破解',
  },
  {
    to: '/challenge',
    title: '破译挑战',
    desc: '三关递进，记录成绩与成就。',
    tag: '挑战',
  },
]

onMounted(async () => {
  try {
    const s = await api.stats()
    stats.value = s.stats || {}
    prog.value = await api.challengeProgress()
  } catch {
    /* ignore */
  }
})
</script>

<template>
  <div class="page">
    <section class="hero">
      <div class="hero-text">
        <span class="tag brass">信息安全 · 本科毕业设计</span>
        <h1>面向网络安全教学的可交互恩尼格玛密码机仿真与密码分析平台</h1>
        <p>
          它不是又一个“输入明文、输出密文”的在线模拟器。它可以<strong>拆开看</strong>——
          七层结构能摊平，转子能拆成接线芯、字母环、缺口环；可以<strong>自己操作</strong>——
          滚轮拨动转子、拖动插线；可以<strong>做实验</strong>——八个实验都留下可导出的记录；
          还可以<strong>尝试破解</strong>——看着候选密钥被一条条划掉。
        </p>
        <div class="row" style="margin-top: 18px">
          <button class="primary" @click="router.push('/teardown')">把它拆开</button>
          <button @click="router.push('/simulator')">直接上手</button>
        </div>
      </div>
      <div class="hero-figure">
        <div class="dial">
          <div class="dial-ring"></div>
          <span class="dial-letter">A</span>
          <span class="dial-label">转子 I · 窗口 A</span>
        </div>
      </div>
    </section>

    <div class="mods">
      <div class="card featured" @click="router.push('/teardown')">
        <div class="mod-head">
          <span class="tag brass">拆开看</span>
          <span class="arrow">→</span>
        </div>
        <h2>拆解实验室</h2>
        <p>
          把整机按信号流向摊成七层，从键盘一路走到灯板。点开任意一层，看到的不是示意图，
          而是这台机器此刻真实的接线：某只转子的 26 根线怎么连、缺口现在落在哪个字母、
          环设置究竟把哪一层转过去了几格。
        </p>
        <div class="feat-list">
          <span>爆炸视图</span>
          <span>转子三层解剖</span>
          <span>可拖动环设置</span>
          <span>反射器配对</span>
          <span>静态信号剖面</span>
        </div>
      </div>

      <div class="mod-grid">
        <div class="card mini" v-for="m in modules" :key="m.to" @click="router.push(m.to)">
          <div class="mod-head">
            <span class="tag">{{ m.tag }}</span>
            <span class="arrow">→</span>
          </div>
          <h3>{{ m.title }}</h3>
          <p>{{ m.desc }}</p>
        </div>
      </div>
    </div>

    <div class="grid grid-3" style="margin-top: 16px">
      <div class="card stat">
        <span class="stat-num">{{ stats.messages_encrypted || 0 }}</span>
        <span class="stat-label">累计加密次数</span>
      </div>
      <div class="card stat">
        <span class="stat-num">{{ stats.keys_tested || 0 }}</span>
        <span class="stat-label">累计测试密钥数</span>
      </div>
      <div class="card stat">
        <span class="stat-num">{{ prog.solved }} / {{ prog.total }}</span>
        <span class="stat-label">挑战通关</span>
      </div>
    </div>

    <div class="card" style="margin-top: 16px">
      <div class="card-title">它和普通模拟器有什么区别</div>
      <div class="grid grid-3">
        <div>
          <h3>拆得开</h3>
          <p>整机七层、转子三层都能单独拆下来看，环设置转的是哪一层可以指出来。</p>
        </div>
        <div>
          <h3>经得起核对</h3>
          <p>核心引擎与历史测试向量一致：转子 I II III、环 AAA、反射器 B 下，AAAAA 必得 BDZGO。</p>
        </div>
        <div>
          <h3>破得开</h3>
          <p>实时扫描 17576 个起始位置，语言模型把正确明文顶到第一位，全过程可见。</p>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.hero {
  display: grid;
  grid-template-columns: minmax(0, 1.5fr) minmax(0, 0.8fr);
  gap: 30px;
  align-items: center;
  padding: 34px 32px;
  border-radius: 14px;
  border: 1px solid var(--line);
  background:
    radial-gradient(700px 320px at 8% 0%, rgba(210, 162, 76, 0.12), transparent 62%),
    linear-gradient(180deg, #1b2229, #151b21);
}

@media (max-width: 900px) {
  .hero {
    grid-template-columns: 1fr;
  }
}

.hero h1 {
  font-size: 25px;
  line-height: 1.5;
  margin: 12px 0 14px;
}

.hero p {
  font-size: 13.5px;
  max-width: 620px;
}

.hero p strong {
  color: var(--amber);
  font-weight: 600;
}

.hero-figure {
  display: grid;
  place-items: center;
}

.dial {
  position: relative;
  width: 168px;
  height: 168px;
  border-radius: 50%;
  border: 2px solid var(--line);
  background: radial-gradient(circle at 50% 35%, #2a343d, #151b21);
  display: grid;
  place-items: center;
  box-shadow: 0 0 50px rgba(210, 162, 76, 0.14);
}

.dial-ring {
  position: absolute;
  inset: 14px;
  border-radius: 50%;
  border: 1px dashed rgba(210, 162, 76, 0.35);
  animation: spin 26s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.dial-letter {
  font-family: var(--mono);
  font-size: 58px;
  font-weight: 700;
  color: var(--amber);
  text-shadow: 0 0 26px rgba(255, 200, 97, 0.45);
  line-height: 1;
}

.dial-label {
  position: absolute;
  bottom: 26px;
  font-size: 10.5px;
  color: var(--text-faint);
  letter-spacing: 0.6px;
}

.mods {
  display: grid;
  grid-template-columns: minmax(0, 1.12fr) minmax(0, 1fr);
  gap: 16px;
  margin-top: 22px;
}

@media (max-width: 980px) {
  .mods {
    grid-template-columns: minmax(0, 1fr);
  }
}

.featured {
  display: flex;
  flex-direction: column;
  gap: 10px;
  cursor: pointer;
  background:
    radial-gradient(420px 220px at 10% 0%, rgba(210, 162, 76, 0.14), transparent 65%),
    linear-gradient(180deg, #1f282f, #161d23);
  border-color: rgba(210, 162, 76, 0.3);
  transition: transform 0.18s, border-color 0.18s;
}

.featured:hover {
  transform: translateY(-2px);
  border-color: rgba(210, 162, 76, 0.55);
}

.featured h2 {
  font-size: 19px;
  margin: 0;
}

.featured p {
  max-width: 480px;
}

.feat-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: auto;
  padding-top: 8px;
}

.feat-list span {
  font-size: 11px;
  color: var(--brass);
  border: 1px solid rgba(210, 162, 76, 0.3);
  background: rgba(210, 162, 76, 0.07);
  padding: 2px 9px;
  border-radius: 20px;
}

.mod-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  align-content: space-between;
}

.mini {
  cursor: pointer;
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 14px;
  transition: transform 0.18s, border-color 0.18s;
}

.mini:hover {
  transform: translateY(-2px);
  border-color: rgba(210, 162, 76, 0.4);
}

.mini .mod-head {
  margin-bottom: 2px;
}

.mini h3 {
  font-size: 14px;
  margin: 2px 0 0;
}

.mini p {
  font-size: 12px;
  line-height: 1.65;
}

.mod-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 8px;
}

.arrow {
  color: var(--text-faint);
  transition: transform 0.18s, color 0.18s;
}

.mini:hover .arrow,
.featured:hover .arrow {
  transform: translateX(3px);
  color: var(--brass);
}

.stat {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.stat-num {
  font-family: var(--mono);
  font-size: 26px;
  font-weight: 700;
  color: var(--brass);
}

.stat-label {
  font-size: 12px;
  color: var(--text-faint);
}

h3 {
  font-size: 13.5px;
  color: var(--text);
}

p {
  font-size: 12.5px;
  margin: 0;
}
</style>
