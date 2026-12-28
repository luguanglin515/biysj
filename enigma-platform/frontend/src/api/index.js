import axios from 'axios'

const http = axios.create({
  baseURL: '/api',
  timeout: 120000,
})

http.interceptors.response.use(
  (res) => res.data,
  (err) => {
    const detail = err?.response?.data?.detail || err.message || '请求失败'
    return Promise.reject(new Error(detail))
  },
)

export const api = {
  // 基础
  health: () => http.get('/health'),
  meta: () => http.get('/enigma/meta'),

  // 密码机
  encrypt: (config, text, trace = false) =>
    http.post('/enigma/encrypt', { config, text, trace }),
  decrypt: (config, text, trace = false) =>
    http.post('/enigma/decrypt', { config, text, trace }),
  step: (config, steps = 1) => http.post('/enigma/step', { config, steps }),
  traceOne: (config, text) => http.post('/enigma/trace-one', { config, text }),

  // 分析
  bruteForce: (ciphertext, config, topK = 10) =>
    http.post('/analysis/brute-force', { ciphertext, config, top_k: topK }),
  pollBrute: (taskId) => http.get(`/analysis/brute-force/${taskId}`),
  bruteSync: (ciphertext, config, topK = 10) =>
    http.post('/analysis/brute-force/sync', { ciphertext, config, top_k: topK }),
  cribPlacements: (ciphertext, crib, config) =>
    http.post('/analysis/crib/placements', { ciphertext, crib, config }),
  cribSearch: (ciphertext, crib, offset, config) =>
    http.post('/analysis/crib/search', { ciphertext, crib, offset, config }),
  bombe: (ciphertext, crib, config) =>
    http.post('/analysis/bombe', { ciphertext, crib, config }),
  bombeMenu: (ciphertext, crib, offset = 0) =>
    http.post('/analysis/bombe/menu', { ciphertext, crib, offset }),
  bombeFull: (payload) => http.post('/analysis/bombe/full', payload),
  bombeFullProgress: (taskId) => http.get(`/analysis/bombe/full/${taskId}`),
  keyspace: (payload) => http.post('/analysis/keyspace', payload),
  ic: (text) => http.post('/analysis/ic', { text }),

  // 教学
  caesar: (text, shift, mode) => http.post('/teaching/caesar', { text, shift, mode }),
  frequency: (text) => http.post('/teaching/frequency', { text }),
  rotorMap: (rotor, position, ring) =>
    http.post('/teaching/rotor-map', { rotor, position, ring }),
  reflectorPairs: (name) => http.post('/teaching/reflector-pairs', { name }),
  reflectorCompare: (payload) => http.post('/teaching/reflector-compare', payload),

  // 挑战与成就
  challenges: () => http.get('/challenges'),
  verifyChallenge: (id, answer, elapsedMs) =>
    http.post(`/challenges/${id}/verify`, { answer, elapsed_ms: elapsedMs }),
  challengeProgress: () => http.get('/challenges/progress'),
  achievements: () => http.get('/achievements'),
  unlock: (code) => http.post('/achievements/unlock', { code }),
  stats: () => http.get('/stats'),

  // 配置
  saveConfig: (payload) => http.post('/configs', payload),
  listConfigs: () => http.get('/configs'),
  deleteConfig: (id) => http.delete(`/configs/${id}`),

  // 拆解实验室
  teardown: (config) => http.post('/teardown/machine', { config }),
  teardownRotor: (name, position, ring) =>
    http.post('/teardown/rotor', { name, position, ring }),
  teardownReflector: (name) => http.get(`/teardown/reflector/${name}`),
  teardownTrace: (config, letter) => http.post('/teardown/trace', { config, letter }),
  rotorIndex: () => http.get('/teardown/rotors'),

  // 破解工作台
  attackRecon: (ciphertext) => http.post('/attack/recon', { ciphertext }),
  attackPrune: (ciphertext, crib) =>
    http.post('/attack/crib/prune', { ciphertext, crib }),
  attackCribCandidates: (ciphertext, crib, config, maxOffsets = 8) =>
    http.post('/attack/crib/candidates', {
      ciphertext,
      crib,
      config,
      max_offsets: maxOffsets,
    }),
  attackStart: (ciphertext, config, topK = 10, pace = 'fast') =>
    http.post('/attack/start', { ciphertext, config, top_k: topK, pace }),
  attackProgress: (taskId) => http.get(`/attack/progress/${taskId}`),
  attackReport: (payload) => http.post('/attack/report', payload),

  // 实验记录
  saveLabRecord: (payload) => http.post('/lab/records', payload),
  listLabRecords: (expId) =>
    http.get('/lab/records', { params: expId ? { exp_id: expId } : {} }),
  deleteLabRecord: (id) => http.delete(`/lab/records/${id}`),
  exportLabReport: () => http.get('/lab/export'),

  // 教学效果与可用性调查
  surveyQuestions: () => http.get('/survey/questions'),
  submitSurvey: (payload) => http.post('/survey/responses', payload),
  surveyResponses: () => http.get('/survey/responses'),
  surveySummary: () => http.get('/survey/summary'),
  exportSurvey: () => http.get('/survey/export'),
  clearSurvey: () => http.delete('/survey/responses'),
}

export default api
