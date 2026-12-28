import { createRouter, createWebHashHistory } from 'vue-router'

const routes = [
  { path: '/', name: 'home', component: () => import('../views/ModelView.vue'), meta: { title: '3D 密码机' } },
  { path: '/simulator', name: 'simulator', component: () => import('../views/SimulatorView.vue'), meta: { title: '密码机' } },
  { path: '/m4', name: 'm4', component: () => import('../views/M4View.vue'), meta: { title: '四转子' } },
  { path: '/teardown', name: 'teardown', component: () => import('../views/TeardownView.vue'), meta: { title: '拆解实验室' } },
  { path: '/teaching', name: 'teaching', component: () => import('../views/TeachingView.vue'), meta: { title: '教学实验' } },
  { path: '/analysis', name: 'analysis', component: () => import('../views/AnalysisView.vue'), meta: { title: '密码分析' } },
  { path: '/challenge', name: 'challenge', component: () => import('../views/ChallengeView.vue'), meta: { title: '挑战' } },
  { path: '/survey', name: 'survey', component: () => import('../views/SurveyView.vue'), meta: { title: '教学效果调查' } },
  // 旧地址（例如 /lab3d）一律回到首页的 3D 密码机
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

export default createRouter({
  history: createWebHashHistory(),
  routes,
  scrollBehavior: () => ({ top: 0 }),
})
