<script setup>
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useEnigmaStore } from './stores/enigma'
import api from './api'

const store = useEnigmaStore()
const route = useRoute()

const nav = [
  { to: '/', label: '3D 密码机' },
  { to: '/simulator', label: '密码机' },
  { to: '/m4', label: '四转子' },
  { to: '/teardown', label: '拆解' },
  { to: '/teaching', label: '实验' },
  { to: '/analysis', label: '分析' },
  { to: '/challenge', label: '挑战' },
  { to: '/survey', label: '调查' },
]

const ready = ref(false)
const failed = ref(false)

onMounted(async () => {
  try {
    await store.loadMeta()
    const prog = await api.challengeProgress()
    store.solvedCount = prog.solved
    ready.value = true
  } catch (e) {
    failed.value = true
    console.error(e)
  }
})
</script>

<template>
  <div class="shell">
    <header class="topbar">
      <router-link class="brand" to="/">
        <span class="brand-mark">E</span>
        <div class="brand-text">
          <strong>恩尼格玛虚拟实验平台</strong>
          <span>Enigma Virtual Lab</span>
        </div>
      </router-link>
      <nav class="nav">
        <router-link
          v-for="item in nav"
          :key="item.to"
          :to="item.to"
          class="nav-link"
          :class="{ active: route.path === item.to }"
        >
          {{ item.label }}
        </router-link>
      </nav>
    </header>

    <main>
      <div v-if="failed && route.path !== '/'" class="page">
        <div class="card">
          <h2>无法连接后端服务</h2>
          <p>请先在 <code>backend</code> 目录下启动服务：</p>
          <pre class="cmd">uvicorn app.main:app --reload --port 8000</pre>
        </div>
      </div>
      <router-view v-else-if="ready || route.path === '/'" />
    </main>

    <Transition name="toast">
      <div v-if="store.toast" class="toast" :class="store.toast.type">
        {{ store.toast.msg }}
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.shell {
  min-height: 100vh;
}

.topbar {
  position: sticky;
  top: 0;
  z-index: 50;
  display: flex;
  align-items: center;
  gap: 28px;
  padding: 0 24px;
  height: 62px;
  background: rgba(18, 22, 26, 0.92);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--line);
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
  flex-shrink: 1;
}

.brand-mark {
  width: 34px;
  height: 34px;
  display: grid;
  place-items: center;
  border-radius: 9px;
  background: linear-gradient(160deg, #e0b25a, #a97a2c);
  color: #1a1205;
  font-weight: 800;
  font-size: 18px;
  font-family: var(--mono);
  box-shadow: 0 0 16px rgba(210, 162, 76, 0.25);
}

.brand-text {
  display: flex;
  flex-direction: column;
  line-height: 1.25;
  min-width: 0;
}

.brand-text strong {
  font-size: 14px;
  letter-spacing: 0.3px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.brand-text span {
  font-size: 10.5px;
  color: var(--text-faint);
  letter-spacing: 1px;
  text-transform: uppercase;
}

.nav {
  display: flex;
  gap: 4px;
  margin-left: auto;
  flex-shrink: 1;
  overflow-x: auto;
  scrollbar-width: none;
}

.nav::-webkit-scrollbar {
  display: none;
}

.nav-link {
  padding: 7px 15px;
  border-radius: 7px;
  color: var(--text-dim);
  font-size: 13px;
  white-space: nowrap;
  transition: all 0.16s;
}

.nav-link:hover {
  color: var(--text);
  background: rgba(255, 255, 255, 0.04);
}

.nav-link.active {
  color: var(--brass);
  background: rgba(210, 162, 76, 0.1);
}

.cmd {
  background: #0d1216;
  border: 1px solid var(--line);
  border-radius: 7px;
  padding: 11px 14px;
  font-family: var(--mono);
  font-size: 13px;
  color: var(--amber);
}

.toast {
  position: fixed;
  bottom: 26px;
  left: 50%;
  transform: translateX(-50%);
  padding: 10px 22px;
  border-radius: 9px;
  background: var(--panel-2);
  border: 1px solid var(--brass-soft);
  color: var(--text);
  font-size: 13px;
  box-shadow: 0 8px 30px rgba(0, 0, 0, 0.5);
  z-index: 100;
}

.toast.error {
  border-color: #7a3535;
  color: #f3b0b0;
}

.toast.ok {
  border-color: #2f6b45;
  color: #a4e9c1;
}

.toast-enter-active,
.toast-leave-active {
  transition: all 0.24s ease;
}

.toast-enter-from,
.toast-leave-to {
  opacity: 0;
  transform: translate(-50%, 12px);
}
</style>
