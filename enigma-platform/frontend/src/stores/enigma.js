import { defineStore } from 'pinia'
import api from '../api'

// 后端保存的插线板是 ["AM", "FI"]，内存里用双向字典 { A:'M', M:'A' }
function normalizePlug(raw) {
  const out = {}
  if (!raw) return out
  if (Array.isArray(raw)) {
    for (const pair of raw) {
      const s = String(pair).toUpperCase().replace(/[^A-Z]/g, '')
      for (let i = 0; i + 1 < s.length; i += 2) {
        out[s[i]] = s[i + 1]
        out[s[i + 1]] = s[i]
      }
    }
    return out
  }
  if (typeof raw === 'string') {
    const s = raw.toUpperCase().replace(/[^A-Z]/g, '')
    for (let i = 0; i + 1 < s.length; i += 2) {
      out[s[i]] = s[i + 1]
      out[s[i + 1]] = s[i]
    }
    return out
  }
  return { ...raw }
}

export const useEnigmaStore = defineStore('enigma', {
  state: () => ({
    // 机器配置
    rotors: ['I', 'II', 'III'],       // 左、中、右
    positions: ['A', 'A', 'A'],
    initialPositions: ['A', 'A', 'A'],
    rings: ['A', 'A', 'A'],
    reflector: 'B',
    plugboard: {},                     // { A: 'M', M: 'A' }

    // 元数据
    rotorMeta: [],
    reflectorMeta: [],
    alphabet: 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'.split(''),

    // 运行状态
    plaintext: '',
    ciphertext: '',
    lastTrace: null,
    busy: false,
    toast: null,
    solvedCount: 0,
    usedRotors: [],
    configVersion: 0,
  }),

  getters: {
    plugPairs(state) {
      const seen = new Set()
      const pairs = []
      for (const [a, b] of Object.entries(state.plugboard)) {
        if (seen.has(a) || seen.has(b)) continue
        seen.add(a)
        seen.add(b)
        pairs.push(a + b)
      }
      return pairs
    },
    config(state) {
      return {
        rotors: state.rotors,
        positions: state.positions,
        rings: state.rings,
        reflector: state.reflector,
        plugboard: state.plugboard,
      }
    },
  },

  actions: {
    async loadMeta() {
      const data = await api.meta()
      this.rotorMeta = data.rotors
      this.reflectorMeta = data.reflectors
      this.alphabet = data.alphabet
      this.rotors.forEach((r) => this.trackRotor(r))
    },

    // 记录用户用过哪些转子，集齐 5 种解锁「转子行家」
    trackRotor(name) {
      if (!name || this.usedRotors.includes(name)) return
      this.usedRotors.push(name)
      if (this.usedRotors.length >= 5) {
        api.unlock('rotor_master').catch(() => {})
      }
    },

    setPosition(index, letter) {
      this.positions[index] = letter
    },

    setRing(index, letter) {
      this.rings[index] = letter
    },

    moveRotor(index, delta) {
      const code = this.positions[index].charCodeAt(0) - 65
      const next = (code + delta + 26) % 26
      this.positions[index] = String.fromCharCode(65 + next)
    },

    togglePlug(letter) {
      const cur = this.plugboard[letter]
      if (cur) {
        delete this.plugboard[letter]
        delete this.plugboard[cur]
        return
      }
      // 找下一个可用的字母
      const used = new Set(Object.keys(this.plugboard))
      used.add(letter)
      const free = this.alphabet.find((c) => !used.has(c))
      if (!free) return
      this.plugboard[letter] = free
      this.plugboard[free] = letter
    },

    connectPlug(a, b) {
      if (a === b) return
      const oldA = this.plugboard[a]
      const oldB = this.plugboard[b]
      if (oldA) delete this.plugboard[oldA]
      if (oldB) delete this.plugboard[oldB]
      delete this.plugboard[a]
      delete this.plugboard[b]
      this.plugboard[a] = b
      this.plugboard[b] = a
    },

    clearPlugboard() {
      this.plugboard = {}
    },

    applyConfig(cfg) {
      this.rotors = [...cfg.rotors]
      this.positions = [...cfg.positions]
      this.initialPositions = [...cfg.positions]
      this.rings = [...cfg.rings]
      this.reflector = cfg.reflector
      this.plugboard = normalizePlug(cfg.plugboard)
      // 换了配置就是一台新机器，旧的明文/密文不能继续拼接
      this.plaintext = ''
      this.ciphertext = ''
      this.lastTrace = null
      this.configVersion += 1
    },

    resetMachine() {
      this.positions = [...this.initialPositions]
      this.plaintext = ''
      this.ciphertext = ''
      this.lastTrace = null
    },

    async encryptText(text) {
      this.busy = true
      try {
        const res = await api.encrypt(this.config, text, false)
        this.ciphertext = res.result
        this.positions = res.positions_after
        this.plaintext = text.toUpperCase()
        return res
      } finally {
        this.busy = false
      }
    },

    async decryptText(text) {
      this.busy = true
      try {
        const res = await api.decrypt(this.config, text, false)
        this.plaintext = res.result
        this.ciphertext = text.toUpperCase()
        this.positions = res.positions_after
        return res
      } finally {
        this.busy = false
      }
    },

    async pressKey(letter) {
      if (this.busy) return null
      this.busy = true
      try {
        const res = await api.traceOne(this.config, letter)
        this.positions = res.positions_after
        this.lastTrace = res
        this.plaintext += letter
        this.ciphertext += res.output
        return res
      } finally {
        this.busy = false
      }
    },

    notify(msg, type = 'info') {
      this.toast = { msg, type, id: Date.now() }
      setTimeout(() => {
        if (this.toast && this.toast.msg === msg) this.toast = null
      }, 3200)
    },
  },
})
